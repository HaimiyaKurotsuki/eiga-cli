"""Version of the PyPI eiga-player package used by eiga-cli.

The CLI reports the installed package's version, so upgrading ``eiga-player``
keeps ``--player-version`` accurate without a second edit here.
"""
from importlib.metadata import PackageNotFoundError, version

API_VERSION = "1.0"

try:
    from eiga_player import __version__ as EMBEDDED_PLAYER_VERSION
except (ImportError, AttributeError):
    try:
        EMBEDDED_PLAYER_VERSION = version("eiga-player")
    except PackageNotFoundError:
        EMBEDDED_PLAYER_VERSION = "unknown"
