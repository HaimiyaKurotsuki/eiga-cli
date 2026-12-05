from __future__ import annotations

import importlib
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..api.errors import ApiMismatchError, ExtensionError, ManifestError
from ..logger import Logger
from ..version import API_VERSION
from .manifest import ExtensionManifest
from .registry import ExtensionRegistry


@dataclass
class LoadedExtension:
    manifest: ExtensionManifest
    module: Any | None = None
    status: str = "ok"
    error: str = ""


@dataclass
class ExtensionLoadResult:
    registry: ExtensionRegistry
    extensions: list[LoadedExtension] = field(default_factory=list)
    modules: dict[str, Any] = field(default_factory=dict)
    root: Path | None = None
    roots: list[Path] = field(default_factory=list)


def api_compatible(required: str, actual: str) -> bool:
    # Minimal range support: ">=1.0,<2.0" or "1.0" / "1".
    req = required.strip()
    major = actual.split(".", 1)[0]
    if req == actual or req == major or req == f"{major}.x":
        return True
    if req.startswith(">=") and "<" in req:
        parts = [p.strip() for p in req.split(",")]
        lower = parts[0].removeprefix(">=").strip()
        upper = parts[1].removeprefix("<").strip() if len(parts) > 1 else None
        ok = _version_tuple(actual) >= _version_tuple(lower)
        if upper:
            ok = ok and _version_tuple(actual) < _version_tuple(upper)
        return ok
    return False


def _version_tuple(value: str) -> tuple[int, ...]:
    out = []
    for part in value.replace("-", ".").split("."):
        if part.isdigit():
            out.append(int(part))
        else:
            break
    return tuple(out or [0])


def discover_extension_dirs(root: Path) -> list[Path]:
    candidates: list[Path] = []
    if not root.exists() or not root.is_dir():
        return candidates

    def add_child(path: Path) -> None:
        try:
            if path.is_dir() and (path / "eiga-extension.json").is_file():
                candidates.append(path)
        except OSError:
            return

    try:
        children = sorted(root.iterdir())
    except OSError:
        return candidates
    for child in children:
        if child.name.startswith(".") or child.name in {"__pycache__", "node_modules"}:
            continue
        add_child(child)
        try:
            if child.is_dir() and child.name == "extensions":
                for grandchild in sorted(child.iterdir()):
                    if grandchild.name.startswith("."):
                        continue
                    add_child(grandchild)
        except OSError:
            continue
    # Deduplicate by resolved manifest path.
    seen = set()
    unique = []
    for item in candidates:
        key = (item / "eiga-extension.json").resolve()
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def discover_extension_dirs_many(roots: list[Path]) -> list[Path]:
    dirs: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        for path in discover_extension_dirs(root):
            key = (path / "eiga-extension.json").resolve()
            if key in seen:
                continue
            seen.add(key)
            dirs.append(path)
    return dirs


def load_extensions(root: Path | None | list[Path]) -> ExtensionLoadResult:
    registry = ExtensionRegistry()
    if root is None:
        roots: list[Path] = []
    elif isinstance(root, list):
        roots = root
    else:
        roots = [root]
    primary = roots[0] if roots else None
    result = ExtensionLoadResult(registry=registry, root=primary, roots=roots)
    if not roots:
        return result
    dirs = discover_extension_dirs_many(roots)
    manifests: list[ExtensionManifest] = []
    seen_ids: dict[str, Path] = {}
    for path in dirs:
        try:
            manifest = ExtensionManifest.load(path)
        except ManifestError as exc:
            result.extensions.append(LoadedExtension(ExtensionManifest(1, path.name, path.name,
                                         "0.0.0", "?", str(exc), "", path=path), status="failed",
                                         error=str(exc)))
            continue
        if manifest.id in seen_ids:
            result.extensions.append(LoadedExtension(manifest, status="duplicate",
                                     error=f"Duplicate extension id {manifest.id!r} (already loaded from {seen_ids[manifest.id]})"))
            continue
        seen_ids[manifest.id] = path
        manifests.append(manifest)

    by_id = {m.id: m for m in manifests}
    registry.manifests = dict(by_id)
    ordered: list[ExtensionManifest] = []
    state: dict[str, str] = {}

    def visit(manifest: ExtensionManifest) -> None:
        mark = state.get(manifest.id)
        if mark == "done":
            return
        if mark == "visiting":
            raise ExtensionError(f"Dependency cycle involving {manifest.id!r}")
        state[manifest.id] = "visiting"
        for dep in manifest.requires:
            dep_manifest = by_id.get(dep)
            if dep_manifest is None:
                raise ExtensionError(f"Missing dependency {dep!r}")
            visit(dep_manifest)
        state[manifest.id] = "done"
        ordered.append(manifest)

    blocked: dict[str, str] = {}
    for manifest in manifests:
        try:
            visit(manifest)
        except ExtensionError as exc:
            blocked[manifest.id] = str(exc)

    # Make extension roots importable.
    for r in roots:
        if str(r) not in sys.path:
            sys.path.insert(0, str(r))
        extensions_root = r / "extensions"
        if extensions_root.is_dir() and str(extensions_root) not in sys.path:
            sys.path.insert(0, str(extensions_root))
    for manifest in manifests:
        if manifest.path and str(manifest.path) not in sys.path:
            sys.path.insert(0, str(manifest.path))

    # Include blocked manifests after dependency-safe ones.
    for manifest in manifests:
        if manifest.id in blocked:
            result.extensions.append(LoadedExtension(manifest, status="blocked", error=blocked[manifest.id]))

    for manifest in ordered:
        if manifest.id in blocked:
            continue
        if not api_compatible(manifest.api, API_VERSION):
            # Reported, not raised: one incompatible extension must not abort the load.
            mismatch = ApiMismatchError(
                f"API mismatch: extension requires {manifest.api}, core provides {API_VERSION}"
            )
            result.extensions.append(LoadedExtension(manifest, status="failed",
                                     error=str(mismatch)))
            continue
        try:
            module = importlib.import_module(manifest.module)
            entrypoint = getattr(module, manifest.entrypoint, None)
            if not callable(entrypoint):
                raise ExtensionError(f"Entrypoint {manifest.entrypoint!r} not found in {manifest.module}")
            registry._current_extension_id = manifest.id
            entrypoint(registry)
            result.modules[manifest.id] = module
            result.extensions.append(LoadedExtension(manifest, module=module, status="ok"))
        except Exception as exc:
            Logger.log(f"Extension load failed ({manifest.id}): {exc}")
            result.extensions.append(LoadedExtension(manifest, status="failed", error=str(exc)))
        finally:
            registry._current_extension_id = ""
    return result
