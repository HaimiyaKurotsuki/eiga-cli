"""Deprecated shim -> :mod:`eiga_cli.player` (removed in 0.8.0).

The embedded-player bridge lives in :mod:`eiga_cli.player`. Keeping this
module as a thin re-export means ``from src.player import play`` and older
test patches still resolve to the core implementation.
"""

from eiga_cli.player import (  # noqa: F401
    EMBEDDED_PLAYER_VERSION,
    browser_only_target,
    build_player_argv,
    console,
    play,
    player_main,
    player_webview_available,
)

__all__ = [
    "EMBEDDED_PLAYER_VERSION",
    "browser_only_target",
    "build_player_argv",
    "console",
    "play",
    "player_main",
    "player_webview_available",
]
