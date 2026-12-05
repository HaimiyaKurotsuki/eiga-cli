"""Deprecated shim -> :mod:`eiga_cli.version` (removed in 0.8.0)."""

from eiga_cli.version import *  # noqa: F401,F403
from eiga_cli.version import API_VERSION, EMBEDDED_PLAYER_VERSION

__all__ = ["API_VERSION", "EMBEDDED_PLAYER_VERSION"]
