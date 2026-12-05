"""Deprecated shim -> :class:`eiga_cli.media.Media` (removed in 0.8.0).

Core owns the implementation; this module exists only so older imports of
``src.media`` keep resolving to the same class.
"""

from eiga_cli.media import Media  # noqa: F401
from eiga_cli.media import console  # noqa: F401

__all__ = ["Media", "console"]
