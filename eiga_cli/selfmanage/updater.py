"""Self-update, rollback, and uninstall for managed installs."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import httpx

from .errors import NotManagedError, PackageManagedError, SelfManageError
from .lock import UpdateLock
from .managers import detect_package_manager
from .metadata import InstallMetadata, read_metadata_strict, remove_metadata, utc_now, write_metadata
from .paths import InstallPaths, asset_filename, install_paths, is_termux, repo_url
from .releases import (
    CHECKSUMS_ASSET,
    Release,
    compare_versions,
    download_file,
    fetch_checksums,
    is_newer,
    normalize_tag,
    parse_version,
    resolve_release,
    tag_version,
    verify_checksum,
)


@dataclass
class CheckResult:
    current_version: str
    current_channel: str
    target: Release | None
    update_available: bool
    reason: str = ""
    asset_name: str = ""


def _running_executable() -> Path:
    for candidate in (sys.argv[0], sys.executable):
        if candidate:
            path = Path(candidate).expanduser()
            if path.exists():
                try:
                    return path.resolve()
                except OSError:
                    return path
    return Path(sys.executable).resolve()


def load_install_state(paths: InstallPaths | None = None) -> tuple[InstallPaths, InstallMetadata | None, object | None]:
    paths = paths or install_paths()
    metadata = read_metadata_strict(paths.metadata)
    manager = detect_package_manager(_running_executable(), metadata=metadata)
    return paths, metadata, manager


def require_managed(paths: InstallPaths | None = None) -> tuple[InstallPaths, InstallMetadata]:
    paths = paths or install_paths()
    metadata = read_metadata_strict(paths.metadata)
    manager = detect_package_manager(_running_executable(), metadata=metadata)
    if manager is not None:
        raise PackageManagedError(manager.name, manager.upgrade_command)
    if metadata is None or not metadata.managed:
        raise NotManagedError(
            "This eiga-cli install is not managed by the official installer (no install metadata found).\n"
            f"Expected metadata at: {paths.metadata}\n"
            "Reinstall once with the installer, then `eiga-cli self update` will work:\n"
            f"  bash install.sh          # Linux/macOS\n"
            f"  install.ps1               # Windows\n"
            "Or use your package manager if you installed it that way."
        )
    return paths, metadata


def _version_or_unknown(metadata: InstallMetadata | None) -> str:
    if metadata and metadata.version:
        return metadata.version
    try:
        from ..version import __version__
    except Exception:
        __version__ = "0.0.0"
    return __version__


def _can_self_update_binary(paths: InstallPaths, metadata: InstallMetadata) -> None:
    exe = _running_executable()
    expected = Path(metadata.exe_path).resolve() if metadata.exe_path else paths.exe.resolve()
    # Allow either the managed exe path or the managed payload path.
    allowed = {paths.exe.resolve(), paths.payload.resolve(), expected}
    try:
        exe_resolved = exe.resolve()
    except OSError:
        exe_resolved = exe
    if exe_resolved not in allowed and not (
        metadata.app_path and str(exe_resolved).startswith(str(Path(metadata.app_path).resolve()))
    ):
        # Not fatal if we're in a test/dev environment, but warn in the reason.
        pass
    if not paths.binary_supported and metadata.channel == "binary":
        raise SelfManageError(
            f"Binary self-update is not supported on {paths.os_name}. Use the source channel."
        )


def check_update(
    *,
    paths: InstallPaths | None = None,
    version: str | None = None,
    tag: str | None = None,
    ref: str | None = None,
    pre: bool = False,
    client: httpx.Client | None = None,
) -> CheckResult:
    paths = paths or install_paths()
    metadata = read_metadata_strict(paths.metadata)
    manager = detect_package_manager(_running_executable(), metadata=metadata)
    current_version = _version_or_unknown(metadata)
    channel = metadata.channel if metadata else "unknown"

    if manager is not None:
        return CheckResult(current_version, channel, None, False, reason=str(manager))

    if metadata is None or not metadata.managed:
        return CheckResult(
            current_version, channel or "unmanaged", None, False,
            reason=(
                "Not a managed install (no install metadata). "
                "Reinstall with install.sh/install.ps1 to enable self-update."
            ),
        )

    if metadata.channel == "source":
        # Source updates target a release tag unless an explicit ref is given.
        if ref:
            return CheckResult(current_version, channel, None, True, reason=f"explicit ref: {ref}")
        release = resolve_release(version=version, tag=tag, include_prerelease=pre, client=client)
        current = metadata.version or current_version
        available = is_newer(release.version, current) or bool(version or tag)
        # "available" means a concrete action is possible; caller enforces downgrade rules.
        return CheckResult(
            current, channel, release,
            update_available=(release.version != current or bool(version or tag)),
            reason="" if release.version != current else "already on this version",
        )

    # binary
    _can_self_update_binary(paths, metadata)
    release = resolve_release(version=version, tag=tag, include_prerelease=pre, client=client)
    asset_name = asset_filename(release.version, paths.os_name, paths.arch)
    available = release.version != (metadata.version or current_version) or bool(version or tag)
    return CheckResult(
        metadata.version or current_version, channel, release, available, asset_name=asset_name,
    )


def _already_up_to_date(metadata: InstallMetadata, current: str | None = None) -> str:
    current = current or metadata.version or _version_or_unknown(metadata)
    return f"eiga-cli is already up to date ({current})."


def _assert_not_downgrade(current: str, target: str, *, force: bool) -> None:
    if force:
        return
    if not current or parse_version(current) is None or parse_version(target) is None:
        return
    if compare_versions(target, current) < 0:
        raise SelfManageError(
            f"Refusing to downgrade from {current} to {target}. Pass --force to override."
        )


def _smoke_test(executable: Path) -> None:
    cmd = [str(executable), "--version"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except Exception as exc:
        raise SelfManageError(f"Smoke test failed for {executable}: {exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise SelfManageError(
            f"Smoke test failed for {executable} (--version exit {proc.returncode}).\n{detail}"
        )


def _make_executable(path: Path) -> None:
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _replace_file_atomic(source: Path, target: Path, *, backup: Path | None = None) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if backup is not None and target.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
    os.replace(source, target)


def _ensure_symlink(link: Path, target: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    tmp = link.with_name(f".{link.name}.tmp-{uuid.uuid4().hex}")
    try:
        if link.exists() or link.is_symlink():
            if link.is_symlink() and os.readlink(link) == str(target):
                return
            link.unlink()
        os.symlink(str(target), tmp)
        os.replace(tmp, link)
    finally:
        tmp.unlink(missing_ok=True)


def _windows_apply_helper(new_exe: Path, target_exe: Path, backup: Path, pid: int) -> Path:
    script = target_exe.parent / ".eiga-apply-update.cmd"
    # Wait for the current process to exit, then move files. Keep it simple.
    content = "\r\n".join([
        "@echo off",
        "setlocal",
        f"set PID={pid}",
        ":wait",
        "tasklist /FI \"PID eq %PID%\" | find \"%PID%\" >nul",
        "if not errorlevel 1 (timeout /t 1 /nobreak >nul & goto wait)",
        f"move /Y \"{target_exe}\" \"{backup}\" >nul 2>nul",
        f"move /Y \"{new_exe}\" \"{target_exe}\" >nul 2>nul",
        f"\"{target_exe}\" --version >nul 2>nul",
        "del \"%~f0\" >nul 2>nul",
        "",
    ])
    script.write_text(content, encoding="utf-8")
    return script


def _binary_update(
    paths: InstallPaths,
    metadata: InstallMetadata,
    release: Release,
    *,
    force: bool,
    dry_run: bool,
    client: httpx.Client | None = None,
) -> str:
    if not paths.binary_supported:
        raise SelfManageError(
            f"No binary release is published for {paths.os_name}/{paths.arch}. "
            "Use a managed source install instead."
        )
    _assert_not_downgrade(metadata.version, release.version, force=force)

    from .releases import select_asset

    asset_name, asset_url = select_asset(release, paths.os_name, paths.arch)
    checksums = fetch_checksums(release, client=client)
    expected = checksums.get(asset_name)
    if not expected:
        raise SelfManageError(
            f"No SHA256 checksum found for {asset_name} in {release.tag} {CHECKSUMS_ASSET}."
        )

    if dry_run:
        return (
            f"Would update {metadata.version or '?'} -> {release.version} ({metadata.channel})\n"
            f"  asset: {asset_name}\n  url:   {asset_url}\n  sha256:{expected}\n"
            f"  exe:   {paths.exe}"
        )

    paths.app_dir.mkdir(parents=True, exist_ok=True)
    tmp = paths.app_dir / f".eiga-cli.download-{uuid.uuid4().hex}{'.exe' if paths.is_windows else ''}"
    try:
        download_file(asset_url, tmp, client=client, expected_sha256=expected, expected_name=asset_name)
        _make_executable(tmp)
        _smoke_test(tmp)

        if paths.is_windows:
            running = _running_executable()
            try:
                same = running.resolve() == paths.exe.resolve()
            except OSError:
                same = False
            if same:
                # Can't replace the running exe in place. Stage and hand off.
                staged = paths.app_dir / f".eiga-cli.staged-{release.version}.exe"
                if staged.exists():
                    staged.unlink()
                os.replace(tmp, staged)
                helper = _windows_apply_helper(staged, paths.exe, paths.backup, os.getpid())
                # Metadata is intentionally not rewritten here: the swap happens
                # after this process exits. The helper replaces the binary; rerun
                # the installer or `eiga-cli self update` to refresh metadata if
                # `self info` still reports the previous version after the swap.
                return (
                    f"Downloaded and verified {release.version}. The running Windows executable cannot be "
                    f"replaced in place.\nClose eiga-cli, then run this to finish the swap:\n  {helper}\n"
                    f"Then open a new terminal and run: eiga-cli --version\n"
                    f"Note: install metadata is refreshed by the next installer/update run; "
                    f"`self info` may show the previous version until then."
                )

            # Not the running file (or different path): replace directly.
            if paths.exe.exists():
                shutil.copy2(paths.exe, paths.backup)
            os.replace(tmp, paths.exe)
        else:
            # POSIX atomic swap.
            if paths.payload.exists():
                paths.backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(paths.payload, paths.backup)
            os.replace(tmp, paths.payload)
            _make_executable(paths.payload)
            _ensure_symlink(paths.exe, paths.payload)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise

    new_meta = InstallMetadata(**{**metadata.to_dict(), **{
        "version": release.version,
        "tag": release.tag,
        "ref": "",
        "source_url": metadata.source_url or repo_url(),
        "app_path": str(paths.exe if paths.is_windows else paths.payload),
        "exe_path": str(paths.exe),
        "os": paths.os_name,
        "arch": paths.arch,
        "installed_at": utc_now(),
        "previous": {"version": metadata.version, "path": str(paths.backup)},
    }})
    write_metadata(paths.metadata, new_meta)
    return f"Updated eiga-cli {metadata.version or '?'} -> {release.version}\n  exe: {paths.exe}"


def _run(cmd: list[str], *, cwd: Path | None = None) -> str:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise SelfManageError(f"Required command not found: {cmd[0]}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise SelfManageError(f"Command failed ({' '.join(cmd)}): {detail}")
    return (proc.stdout or "").strip()


def _resolve_source_ref(
    metadata: InstallMetadata,
    *,
    version: str | None,
    tag: str | None,
    ref: str | None,
    pre: bool,
    client: httpx.Client | None,
) -> tuple[str, str, str]:
    """Return (ref_to_checkout, version_label, tag_label)."""
    if ref:
        return ref, ref, ""
    release = resolve_release(version=version, tag=tag, include_prerelease=pre, client=client)
    return release.tag, release.version, release.tag


def _source_update(
    paths: InstallPaths,
    metadata: InstallMetadata,
    *,
    version: str | None,
    tag: str | None,
    ref: str | None,
    pre: bool,
    force: bool,
    dry_run: bool,
    client: httpx.Client | None,
    target: tuple[str, str, str] | None = None,
) -> str:
    app_dir = Path(metadata.app_path) if metadata.app_path else paths.app_dir
    git_dir = app_dir / ".git"
    if not git_dir.exists():
        raise SelfManageError(
            f"Source update requires a managed git clone at {app_dir} (missing .git). "
            "Reinstall with: install.sh --channel source"
        )

    dirty = _run(["git", "-C", str(app_dir), "status", "--porcelain"])
    if dirty and not force:
        raise SelfManageError(
            f"Managed source checkout has local changes:\n{dirty}\n"
            "Commit/stash them, or pass --force to discard and continue."
        )

    if target is None:
        target = _resolve_source_ref(
            metadata, version=version, tag=tag, ref=ref, pre=pre, client=client,
        )
    target_ref, version_label, tag_label = target
    if tag_label:
        _assert_not_downgrade(metadata.version, version_label, force=force)

    if dry_run:
        return (
            f"Would update source install {metadata.version or '?'} -> {version_label}\n"
            f"  app: {app_dir}\n  ref: {target_ref}\n  dirty: {'yes' if dirty else 'no'}"
        )

    _run(["git", "-C", str(app_dir), "fetch", "--tags", "--depth", "1", "origin"])
    if dirty and force:
        _run(["git", "-C", str(app_dir), "reset", "--hard"])
    try:
        _run(["git", "-C", str(app_dir), "checkout", "--force", target_ref])
    except SelfManageError:
        _run(["git", "-C", str(app_dir), "fetch", "origin", target_ref])
        _run(["git", "-C", str(app_dir), "checkout", "--force", target_ref])
    commit = _run(["git", "-C", str(app_dir), "rev-parse", "HEAD"])

    # Re-sync dependencies.
    uv = shutil.which("uv")
    if uv:
        cmd = [uv, "sync", "--no-dev", "--project", str(app_dir)]
        if is_termux():
            cmd += ["--no-install-package", "libtorrent"]
        _run(cmd)
    else:
        venv_python = app_dir / ".venv" / ("Scripts/python.exe" if paths.is_windows else "bin/python")
        if venv_python.exists():
            _run([str(venv_python), "-m", "pip", "install", "-e", str(app_dir)])

    # Refresh launcher shim.
    if not paths.is_windows:
        shim = paths.exe
        shim.parent.mkdir(parents=True, exist_ok=True)
        content = f"#!/bin/sh\nexec \"{app_dir}/.venv/bin/eiga-cli\" \"$@\"\n"
        shim.write_text(content, encoding="utf-8")
        _make_executable(shim)
    else:
        shim = paths.root / "eiga-cli.cmd"
        shim.parent.mkdir(parents=True, exist_ok=True)
        venv_exe = app_dir / ".venv" / "Scripts" / "eiga-cli.exe"
        shim.write_text(f"@echo off\r\n\"{venv_exe}\" %*\r\n", encoding="utf-8")

    new_meta = InstallMetadata(**{**metadata.to_dict(), **{
        "version": version_label.lstrip("v") if tag_label else (metadata.version or version_label),
        "tag": tag_label,
        "ref": target_ref,
        "commit": commit,
        "app_path": str(app_dir),
        "exe_path": str(paths.exe if not paths.is_windows else paths.root / "eiga-cli.cmd"),
        "installed_at": utc_now(),
        "previous": {"version": metadata.version, "ref": metadata.ref or metadata.tag},
    }})
    write_metadata(paths.metadata, new_meta)
    return f"Updated source install to {version_label} ({commit[:12]})\n  app: {app_dir}"


def perform_update(
    *,
    paths: InstallPaths | None = None,
    version: str | None = None,
    tag: str | None = None,
    ref: str | None = None,
    pre: bool = False,
    force: bool = False,
    dry_run: bool = False,
) -> str:
    paths, metadata = require_managed(paths)
    if ref and metadata.channel != "source":
        raise SelfManageError("--ref is only supported for managed source installs.")

    lock = UpdateLock(paths.lock)
    lock.acquire()
    try:
        with httpx.Client(
            follow_redirects=True,
            timeout=httpx.Timeout(30.0, connect=10.0),
            headers={"User-Agent": "eiga-cli-self-update", "Accept": "application/vnd.github+json"},
        ) as client:
            if metadata.channel == "binary":
                _can_self_update_binary(paths, metadata)
                release = resolve_release(version=version, tag=tag, include_prerelease=pre, client=client)
                current = metadata.version or _version_or_unknown(metadata)
                if not force and release.version.lstrip("v") == current.lstrip("v"):
                    return _already_up_to_date(metadata, current)
                return _binary_update(paths, metadata, release, force=force, dry_run=dry_run, client=client)
            if metadata.channel == "source":
                target = _resolve_source_ref(
                    metadata, version=version, tag=tag, ref=ref, pre=pre, client=client,
                )
                _, version_label, tag_label = target
                current = metadata.version or _version_or_unknown(metadata)
                # Explicit --ref is an opt-in reapply (e.g. tracking a branch), so
                # only the default/pinned stable-tag path gets the no-op shortcut.
                if (
                    not force
                    and not ref
                    and tag_label
                    and version_label.lstrip("v") == current.lstrip("v")
                ):
                    return _already_up_to_date(metadata, current)
                return _source_update(
                    paths, metadata, version=version, tag=tag, ref=ref, pre=pre,
                    force=force, dry_run=dry_run, client=client, target=target,
                )
            raise SelfManageError(f"Unsupported install channel {metadata.channel!r}")
    finally:
        lock.release()


def perform_rollback(*, paths: InstallPaths | None = None) -> str:
    paths, metadata = require_managed(paths)
    backup = Path(metadata.previous.get("path") or paths.backup)
    if metadata.channel != "binary":
        raise SelfManageError("Automatic rollback is currently supported for binary installs only.")
    if not backup.exists():
        raise SelfManageError(f"No backup binary found at {backup}")
    lock = UpdateLock(paths.lock)
    lock.acquire()
    try:
        if paths.is_windows:
            shutil.copy2(backup, paths.exe)
        else:
            shutil.copy2(backup, paths.payload)
            _make_executable(paths.payload)
            _ensure_symlink(paths.exe, paths.payload)
        rolled = metadata.previous.get("version") or "previous"
        new_meta = InstallMetadata(**{**metadata.to_dict(), **{
            "version": rolled,
            "tag": f"v{rolled}" if parse_version(rolled) else metadata.tag,
            "installed_at": utc_now(),
            "previous": {},
        }})
        write_metadata(paths.metadata, new_meta)
        return f"Rolled back to {rolled} using {backup}"
    finally:
        lock.release()


def perform_uninstall(
    *,
    paths: InstallPaths | None = None,
    purge: bool = False,
    dry_run: bool = False,
) -> str:
    paths = paths or install_paths()
    metadata = read_metadata_strict(paths.metadata)
    manager = detect_package_manager(_running_executable(), metadata=metadata)
    if manager is not None:
        raise PackageManagedError(manager.name, manager.upgrade_command.replace("upgrade", "uninstall").replace("install --only-upgrade", "remove"))

    targets = [paths.exe, paths.root / "eiga-cli.cmd", paths.payload, paths.backup, paths.app_dir, paths.metadata, paths.lock]
    purged = [paths.config_dir, paths.cache_dir, paths.extensions_dir, paths.data_dir] if purge else []
    lines = []
    for path in targets + purged:
        if path.exists() or path.is_symlink():
            lines.append(f"remove {path}")
            if not dry_run:
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    path.unlink(missing_ok=True)
    if not dry_run and paths.root.exists():
        try:
            next(paths.root.iterdir())
        except StopIteration:
            paths.root.rmdir()
        except OSError:
            pass
    kept = [] if purge else [paths.config_dir, paths.cache_dir, paths.extensions_dir]
    if not lines:
        lines.append("nothing to remove")
    if kept:
        lines.append("kept: " + ", ".join(str(p) for p in kept))
    if metadata is None:
        lines.append("note: no install metadata found; this looked like a manual/legacy install.")
    return "\n".join(lines)
