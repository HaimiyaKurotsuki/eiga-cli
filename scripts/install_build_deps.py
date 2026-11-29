"""Install build dependencies without the Linux-only native webview stack.

The browser-only release targets must not resolve eiga-player's
``PyGObject`` dependency: it needs cairo/WebKit headers that are absent from
the manylinux and Termux images. Read the requirements from pyproject.toml so
the workflow cannot drift from the pinned player version.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    subprocess.run([sys.executable, "-m", "pip", "install", "tomli"], check=True)
    import tomli as tomllib  # type: ignore[no-redef]


def main() -> int:
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
    deps = project["dependencies"]
    player = [dep for dep in deps if dep.startswith("eiga-player")]
    if len(player) != 1:
        raise SystemExit(f"Expected exactly one eiga-player requirement, found {len(player)}")

    python = sys.executable
    subprocess.run([python, "-m", "pip", "install", *(dep for dep in deps if dep not in player)],
                   check=True)
    subprocess.run([python, "-m", "pip", "install", "--no-deps", *player], check=True)
    subprocess.run([python, "-m", "pip", "install", "--no-deps", "."], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
