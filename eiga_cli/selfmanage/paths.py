"""Canonical install paths and platform detection.

The installers use the same layout; this module is the single source of truth
for the Python side. Paths are computed from the environment so tests and
``--prefix`` installs can override them without touching ``$HOME``.
"""

from __future__ import annotations

import os
import platform
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REPO = "HaimiyaKurotsuki/eiga-cli"
DEFAULT_RELEASE_BASE = "https://github.com/{repo}/releases/download"
DEFAULT_API_BASE = "https://api.github.com"

BINARY_OS = frozenset({"linux", "windows"})

_ARCH_ALIASES = {
    "amd64": "x86_64",
    "x86_64": "x86_64",
    "x86-64": "x86_64",
    "aarch64": "aarch64",
    "arm64": "aarch64",
}


def repo_slug() -> str:
    return os.environ.get("EIGA_REPO") or DEFAULT_REPO


def repo_url() -> str:
    return f"https://github.com/{repo_slug()}"


def release_base() -> str:
    base = os.environ.get("EIGA_RELEASE_BASE") or DEFAULT_RELEASE_BASE.format(repo=repo_slug())
    return base.rstrip("/")


def api_base() -> str:
    return (os.environ.get("EIGA_API_BASE") or DEFAULT_API_BASE).rstrip("/")


def is_termux() -> bool:
    prefix = os.environ.get("PREFIX", "")
    if "com.termux" in prefix:
        return True
    return Path("/data/data/com.termux/files/usr").exists()


def platform_name() -> str:
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "darwin":
        return "macos"
    if os.name == "nt" or sys.platform == "win32":
        return "windows"
    return sys.platform


def arch_name() -> str:
    machine = platform.machine().lower()
    return _ARCH_ALIASES.get(machine, machine)


@dataclass(frozen=True)
class InstallPaths:
    """Where an eiga-cli install lives on this machine."""

    os_name: str
    arch: str
    root: Path
    app_dir: Path
    bin_dir: Path
    exe: Path
    payload: Path
    backup: Path
    metadata: Path
    config_dir: Path
    cache_dir: Path
    data_dir: Path
    extensions_dir: Path
    lock: Path

    @property
    def is_windows(self) -> bool:
        return self.os_name == "windows"

    @property
    def source_shim(self) -> Path:
        """PATH entry used by managed source installs."""
        return self.root / "eiga-cli.cmd" if self.is_windows else self.exe

    @property
    def binary_supported(self) -> bool:
        return self.os_name in BINARY_OS


def install_paths(
    os_name: str | None = None,
    arch: str | None = None,
    home: Path | str | None = None,
    env: dict[str, str] | None = None,
) -> InstallPaths:
    """Build the canonical paths, honouring XDG and EIGA_* overrides."""
    env = dict(os.environ) if env is None else env
    os_name = (os_name or platform_name()).lower()
    arch = arch or arch_name()
    home_path = Path(home) if home is not None else Path.home()

    if os_name == "windows":
        local = Path(env.get("LOCALAPPDATA") or home_path / "AppData/Local")
        roaming = Path(env.get("APPDATA") or home_path / "AppData/Roaming")
        root = Path(env.get("EIGA_INSTALL_ROOT") or local / "Programs/eiga-cli")
        data_dir = Path(env.get("EIGA_DATA_DIR") or local / "eiga-cli")
        exe = root / "eiga-cli.exe"
        return InstallPaths(
            os_name=os_name,
            arch=arch,
            root=root,
            app_dir=root / "app",
            bin_dir=root,
            exe=exe,
            # Windows keeps one binary in the PATH directory; `app` is only
            # used by managed source installs.
            payload=exe,
            backup=root / "eiga-cli.old.exe",
            metadata=root / "install.json",
            config_dir=roaming / "eiga-cli",
            cache_dir=data_dir,
            data_dir=data_dir,
            extensions_dir=data_dir / "extensions",
            lock=root / ".update.lock",
        )

    data_home = Path(env.get("XDG_DATA_HOME") or home_path / ".local/share")
    config_home = Path(env.get("XDG_CONFIG_HOME") or home_path / ".config")
    cache_home = Path(env.get("XDG_CACHE_HOME") or home_path / ".cache")
    root = Path(env.get("EIGA_INSTALL_ROOT") or data_home / "eiga-cli")
    exe = Path(env.get("EIGA_BIN_DIR") or home_path / ".local/bin") / "eiga-cli"
    return InstallPaths(
        os_name=os_name,
        arch=arch,
        root=root,
        app_dir=root / "app",
        bin_dir=exe.parent,
        exe=exe,
        payload=root / "app/eiga-cli",
        backup=root / "app/eiga-cli.old",
        metadata=root / "install.json",
        config_dir=config_home / "eiga-cli",
        cache_dir=cache_home / "eiga-cli",
        data_dir=root,
        extensions_dir=root / "extensions",
        lock=root / ".update.lock",
    )


def target_suffix(os_name: str, arch: str) -> str:
    """Release asset target, e.g. ``linux-x86_64`` or ``windows-x86_64``."""
    return f"{os_name}-{arch}"


def asset_filename(version: str, os_name: str, arch: str) -> str:
    suffix = ".exe" if os_name == "windows" else ""
    return f"eiga-cli-{version}-{target_suffix(os_name, arch)}{suffix}"
