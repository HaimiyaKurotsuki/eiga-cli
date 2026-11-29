"""Bridge from eiga-cli's resolved link to the installed eiga-player.

``eiga-player`` is a pinned PyPI dependency and is imported as the normal
top-level ``eiga_player`` package. Its browser fallback loads the HLS asset
through ``importlib.resources.files("eiga_player")``, so the PyInstaller spec
collects that asset from the installed package.

This module owns the argv mapping, platform-specific browser-only mode and the
player status mapping. ``src/media.py`` only hands over the final URL.

Since eiga-player 0.2.4 the CLI detaches playback by default: the player spawns a
child that owns the stream and window, then returns. The child re-enters the
frozen binary with ``--_play``, which ``main.py`` dispatches here before parsing
eiga-cli's own flags.
"""

from __future__ import annotations

import os
import platform
from pathlib import Path

from eiga_player.cli import main as player_main
from eiga_player.webview_player import webview_available as player_webview_available
from rich.console import Console

from src.version import EMBEDDED_PLAYER_VERSION


console = Console()

# Targets without a reliable WebKitGTK/PyGObject stack. The player code is still
# bundled, but it goes straight from VLC/mpv to the browser fallback.
_BROWSER_ONLY_MACHINES = frozenset({"aarch64", "arm64"})


def browser_only_target() -> bool:
    """Whether this target should skip the native webview window."""
    if os.environ.get("EIGA_NO_WEBVIEW"):
        return True  # explicit override, already honored by the player
    if platform.system() != "Linux":
        return False
    termux = bool(os.environ.get("PREFIX")) or Path("/data/data/com.termux").exists()
    if termux or platform.machine().lower() in _BROWSER_ONLY_MACHINES:
        return True
    # Importing pywebview succeeds even when its GTK/Qt backend is unusable.
    # Let the player's own backend check decide, so a desktop without WebKitGTK
    # skips the native window instead of printing import tracebacks.
    return not player_webview_available()


def build_player_argv(url: str, title: str | None = None,
                      headers: dict | None = None, kind: str = "media",
                      fallbacks: tuple[str, ...] = ()) -> list[str]:
    """Translate a resolved link into eiga-player arguments.

    Referer and Cookie get dedicated player flags; every other header is passed
    through ``--header``. Header lines with CR/LF are dropped, matching the
    validation in both ``Config`` and the player's ``PlayRequest``.
    """
    argv = [url, "--title", title or "Movie"]
    referer = ""
    cookies = ""
    for key, value in (headers or {}).items():
        if not isinstance(key, str) or not isinstance(value, str):
            continue
        if "\r" in key + value or "\n" in key + value:
            continue
        name = key.casefold()
        if name == "referer":
            referer = value
        elif name == "cookie":
            cookies = value
        else:
            argv.extend(["--header", f"{key}: {value}"])
    if referer:
        argv.extend(["--referer", referer])
    if cookies:
        argv.extend(["--cookies", cookies])
    argv.extend(["--kind", kind])
    for fallback in fallbacks:
        argv.extend(["--fallback", fallback])
    return argv


def play(url: str, title: str | None = None, headers: dict | None = None,
         kind: str = "media", fallbacks: tuple[str, ...] = ()) -> bool:
    """Launch the embedded player and map its launch status to a boolean.

    With the 0.2.4 default, status 0 means the detached child started; playback
    continues after eiga-cli exits. Explicit ``--no-detach`` requests (not used
    by this bridge) would instead wait for the player and report its exit code.
    """
    if browser_only_target():
        os.environ["EIGA_NO_WEBVIEW"] = "1"
    argv = build_player_argv(url, title, headers, kind, fallbacks)
    try:
        status = player_main(argv)
    except Exception as exc:  # defensive: a broken handoff must not crash the CLI
        console.print(f"[red]Playback failed:[/red] {exc}")
        return False
    if status == 0:
        return True
    if status == 2:
        console.print("[red]The player rejected the link options.[/red]")
    elif status == 130:
        console.print("[yellow]Playback interrupted.[/yellow]")
    else:
        console.print("[red]No playback path worked. Copy this link into a player:[/red]")
        console.print(url, markup=False, soft_wrap=True)
    return False


__all__ = [
    "EMBEDDED_PLAYER_VERSION",
    "browser_only_target",
    "build_player_argv",
    "play",
    "player_main",
]
