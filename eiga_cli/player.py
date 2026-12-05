"""Bridge from eiga-cli's resolved link to the installed eiga-player."""

from __future__ import annotations

import os
import platform
from pathlib import Path

from eiga_player.cli import main as player_main
from eiga_player.webview_player import webview_available as player_webview_available
from rich.console import Console

from .version import EMBEDDED_PLAYER_VERSION

console = Console()

_BROWSER_ONLY_MACHINES = frozenset({"aarch64", "arm64"})


def browser_only_target() -> bool:
    if os.environ.get("EIGA_NO_WEBVIEW"):
        return True
    if platform.system() != "Linux":
        return False
    termux = bool(os.environ.get("PREFIX")) or Path("/data/data/com.termux").exists()
    if termux or platform.machine().lower() in _BROWSER_ONLY_MACHINES:
        return True
    return not player_webview_available()


def build_player_argv(url: str, title: str | None = None,
                      headers: dict | None = None, kind: str = "media",
                      fallbacks: tuple[str, ...] = ()) -> list[str]:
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
    if browser_only_target():
        os.environ["EIGA_NO_WEBVIEW"] = "1"
    argv = build_player_argv(url, title, headers, kind, fallbacks)
    try:
        status = player_main(argv)
    except Exception as exc:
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
