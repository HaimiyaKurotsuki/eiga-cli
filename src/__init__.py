"""Deprecated compatibility package for pre-0.7 imports.

New code must import from :mod:`eiga_cli` (runtime) or :mod:`eiga_cli.api`
(extension SDK). The modules in this package only re-export those names so
older checkouts and third-party snippets keep working. They carry no logic of
their own and are scheduled for removal in **0.8.0**.
"""

from eiga_cli.version import API_VERSION, EMBEDDED_PLAYER_VERSION

__all__ = ["API_VERSION", "EMBEDDED_PLAYER_VERSION"]
