from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..api.errors import ManifestError

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
MODULE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+([.-][0-9A-Za-z.-]+)?$")


@dataclass(frozen=True)
class ExtensionManifest:
    schema_version: int
    id: str
    name: str
    version: str
    api: str
    description: str
    module: str
    entrypoint: str = "register"
    requires: tuple[str, ...] = ()
    homepage: str = ""
    defaults: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None

    @classmethod
    def load(cls, path: Path) -> "ExtensionManifest":
        manifest_path = path / "eiga-extension.json"
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise ManifestError(f"Missing manifest: {manifest_path}") from exc
        except (OSError, ValueError) as exc:
            raise ManifestError(f"Invalid manifest {manifest_path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise ManifestError(f"Manifest must be an object: {manifest_path}")
        if len(json.dumps(raw)) > 64_000:
            raise ManifestError(f"Manifest too large: {manifest_path}")
        required = ("schema_version", "id", "name", "version", "api", "description", "module")
        missing = [name for name in required if name not in raw]
        if missing:
            raise ManifestError(f"Manifest missing {', '.join(missing)}: {manifest_path}")
        schema_version = raw["schema_version"]
        if schema_version != 1:
            raise ManifestError(f"Unsupported manifest schema_version {schema_version!r}")
        ext_id = str(raw["id"])
        if not ID_RE.fullmatch(ext_id):
            raise ManifestError(f"Invalid extension id {ext_id!r}")
        module = str(raw["module"])
        if not MODULE_RE.fullmatch(module) or ".." in module:
            raise ManifestError(f"Invalid extension module {module!r}")
        version = str(raw["version"])
        if not VERSION_RE.fullmatch(version):
            raise ManifestError(f"Invalid extension version {version!r}")
        entrypoint = str(raw.get("entrypoint", "register"))
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", entrypoint):
            raise ManifestError(f"Invalid entrypoint {entrypoint!r}")
        requires = raw.get("requires", [])
        if not isinstance(requires, list) or not all(isinstance(item, str) and ID_RE.fullmatch(item) for item in requires):
            raise ManifestError("requires must be a list of extension ids")
        defaults = raw.get("defaults", {})
        if not isinstance(defaults, dict):
            raise ManifestError("defaults must be an object")
        return cls(schema_version=1, id=ext_id, name=str(raw["name"]), version=version,
                   api=str(raw["api"]), description=str(raw["description"]), module=module,
                   entrypoint=entrypoint, requires=tuple(requires),
                   homepage=str(raw.get("homepage", "")), defaults=defaults, path=path)
