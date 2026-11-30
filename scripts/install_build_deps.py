"""Install build dependencies without the Linux-only native webview stack.

The browser-only release targets must not resolve eiga-player's
``PyGObject`` dependency: it needs cairo/WebKit headers that are absent from
the manylinux and Termux images. Read the requirements from pyproject.toml so
the workflow cannot drift from the pinned player version.
"""

from __future__ import annotations

import os
import subprocess
import sys
from importlib.metadata import requires
from pathlib import Path

def _tomllib():
    """Import TOML support without doing network work at module import time."""
    try:
        import tomllib
        return tomllib
    except ModuleNotFoundError:  # Python 3.10
        subprocess.run([sys.executable, "-m", "pip", "install", "tomli"], check=True)
        import tomli as tomllib  # type: ignore[no-redef]
        return tomllib


def main(root: Path | None = None) -> int:
    root = root or Path.cwd()
    tomllib = _tomllib()
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    deps = project["dependencies"]
    player = [dep for dep in deps if dep.startswith("eiga-player")]
    if len(player) != 1:
        raise SystemExit(f"Expected exactly one eiga-player requirement, found {len(player)}")

    python = sys.executable
    termux = bool(os.environ.get("PREFIX")) or Path("/data/data/com.termux").exists()
    subprocess.run([python, "-m", "pip", "install", *(dep for dep in deps if dep not in player)],
                   check=True)
    player_install = [python, "-m", "pip", "install", "--no-deps"]
    if termux:
        # The player is pure Python; its <3.14 metadata only reflects the
        # missing libtorrent wheel. Termux skips that engine and uses the OS
        # torrent handler, so the player itself is still safe to bundle.
        player_install.append("--ignore-requires-python")
    subprocess.run(player_install + player, check=True)

    # eiga-player 0.2.4 streams magnets through libtorrent. Install it on every
    # target with a compatible wheel; Termux has none and keeps the OS fallback.
    if not termux:
        torrent = [req for req in (requires("eiga-player") or [])
                   if req.lower().startswith("libtorrent")]
        if torrent:
            subprocess.run([python, "-m", "pip", "install", *torrent], check=True)

    project_install = [python, "-m", "pip", "install", "--no-deps"]
    if termux:
        project_install.append("--ignore-requires-python")
    subprocess.run(project_install + ["."], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
