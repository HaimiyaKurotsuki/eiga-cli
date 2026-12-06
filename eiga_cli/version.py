"""Version of eiga-cli and the embedded eiga-player package.

``__version__`` is the canonical app version (also tracked by
``scripts/bump_version.py``). The embedded player version is reported from the
installed ``eiga-player`` package so upgrades stay accurate.
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

__version__ = "0.8.4"
API_VERSION = "1.0"

try:
    from eiga_player import __version__ as EMBEDDED_PLAYER_VERSION
except (ImportError, AttributeError):
    try:
        EMBEDDED_PLAYER_VERSION = version("eiga-player")
    except PackageNotFoundError:
        EMBEDDED_PLAYER_VERSION = "unknown"
