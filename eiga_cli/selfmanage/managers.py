"""Detect externally-managed installs and tell the user how to upgrade them."""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .metadata import InstallMetadata, read_metadata
from .paths import install_paths, is_termux


@dataclass(frozen=True)
class ManagerInfo:
    name: str
    upgrade_command: str
    reason: str = ""


def _running_executable() -> Path:
    # For PyInstaller one-file builds, sys.executable is the extracted runtime;
    # the real binary is argv[0] or the EXE itself. Prefer argv[0] when it
    # points at an existing file.
    for candidate in (sys.argv[0], sys.executable):
        if not candidate:
            continue
        path = Path(candidate).expanduser()
        if path.name and (path.exists() or path.is_file()):
            try:
                return path.resolve()
            except OSError:
                return path
    return Path(sys.executable).resolve()


def _path_is_under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except Exception:
        return False


def detect_package_manager(
    exe: Path | None = None,
    *,
    metadata: InstallMetadata | None = None,
    env: dict[str, str] | None = None,
) -> ManagerInfo | None:
    """Return a manager description when this install should not self-mutate."""
    env = dict(os.environ) if env is None else env
    paths = install_paths(env=env)
    exe = (exe or _running_executable()).resolve()
    metadata = metadata if metadata is not None else read_metadata(paths.metadata)

    if metadata and metadata.channel == "package-manager":
        cmd = manager_upgrade_command(metadata.managed_by, exe)
        return ManagerInfo(metadata.managed_by or "package-manager", cmd)

    # Explicit marker written by package builds (e.g. /usr/share/eiga-cli/managed-by).
    marker = exe.parent.parent / "share/eiga-cli/managed-by"
    if marker.is_file():
        name = marker.read_text(encoding="utf-8", errors="replace").strip() or "package-manager"
        return ManagerInfo(name, manager_upgrade_command(name, exe), reason=str(marker))

    s = str(exe)
    if s.startswith("/usr/bin/") or s.startswith("/usr/local/bin/"):
        # pacman/dpkg-managed system path; detect common managers.
        if shutil.which("pacman") and Path("/var/lib/pacman/local").is_dir():
            return ManagerInfo("pacman", "sudo pacman -Syu eiga-cli-bin", reason=s)
        if shutil.which("dpkg"):
            return ManagerInfo("dpkg", "sudo apt install --only-upgrade eiga-cli", reason=s)
        return ManagerInfo("system", "upgrade eiga-cli with your system package manager", reason=s)

    if "/Cellar/" in s or "/homebrew/" in s:
        return ManagerInfo("homebrew", "brew upgrade eiga-cli", reason=s)

    if is_termux() or env.get("PREFIX", "").startswith("/data/data/com.termux"):
        # Termux is source-only, but if it's running from $PREFIX/bin it is a
        # manual/managed prefix install rather than our self-managed layout.
        prefix_bin = Path(env.get("PREFIX", "/data/data/com.termux/files/usr")) / "bin"
        if _path_is_under(exe, prefix_bin) and not _path_is_under(exe, paths.root):
            return ManagerInfo(
                "termux",
                "reinstall from source: bash install.sh --channel source",
                reason=s,
            )

    if "pipx/venvs" in s:
        return ManagerInfo("pipx", "pipx upgrade eiga-cli", reason=s)

    if "/uv/tools/" in s or "\\uv\\tools\\" in s:
        return ManagerInfo("uv", "uv tool upgrade eiga-cli", reason=s)

    # Site-packages / venv without our metadata: not self-managed.
    if not metadata and ("site-packages" in s or "/venv/" in s or "\\venv\\" in s):
        return ManagerInfo("python-environment", "reinstall/update eiga-cli in that Python environment", reason=s)

    return None


def manager_upgrade_command(manager: str, exe: Path | None = None) -> str:
    name = (manager or "").lower()
    if name == "pacman":
        return "sudo pacman -Syu eiga-cli-bin"
    if name in ("dpkg", "apt"):
        return "sudo apt install --only-upgrade eiga-cli"
    if name == "homebrew":
        return "brew upgrade eiga-cli"
    if name == "pipx":
        return "pipx upgrade eiga-cli"
    if name == "uv":
        return "uv tool upgrade eiga-cli"
    if name == "termux":
        return "bash install.sh --channel source"
    return "upgrade eiga-cli with the same tool that installed it"
