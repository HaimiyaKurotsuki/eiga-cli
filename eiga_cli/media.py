"""Safe filenames, downloads and embedded eiga-player handoff for playback.

Playback always goes through the embedded player. Downloads stay outside it:
media files use yt-dlp/ffmpeg/browser, and magnets are handed straight to the
OS torrent handler instead of starting the player.
"""

from __future__ import annotations

import base64
import binascii
import re
import shutil
import subprocess
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import player as player_bridge
from .ui import console, error, info, success, warn
from .utils import canonical_url, safe_header_items


class Media:
    """Turn a resolved link into a download or an embedded-player request."""

    def __init__(self, url: str, title: str | None = None,
                 download_dir: str = "~/Downloads/", headers: dict | None = None,
                 kind: str = "media", fallbacks: tuple[str, ...] = ()):
        self.is_stream_link = kind == "stream"
        self.url = self._final_url(url)
        primary_base = canonical_url(url) or url
        alternates: list[str] = []
        for item in fallbacks:
            if (canonical_url(item) or item) == primary_base:
                continue  # never retry the same URL we just tried
            final = self._final_url(item)
            if final not in alternates:
                alternates.append(final)
        self.fallbacks = tuple(alternates)
        self.title = title or "Movie"
        self.download_dir = Path(download_dir).expanduser()
        self.headers = headers or {}
        self.filename = self._generate_filename()
        self.output_path = self._available_path(self.download_dir / self.filename)

    def _final_url(self, value: str) -> str:
        canonical = canonical_url(value) or value
        if self.is_stream_link:
            # Site players use fragments such as #watch to auto-start; keep them.
            fragment = urlsplit(value).fragment
            if fragment and re.fullmatch(r"[\w-]+", fragment):
                canonical = f"{canonical}#{fragment}"
        return canonical

    @property
    def is_magnet(self) -> bool:
        return urlsplit(self.url).scheme == "magnet"

    @staticmethod
    def _safe_name(value: str) -> str:
        name = "".join(char if char.isalnum() or char in " ._-()" else "_" for char in value)
        return name.strip(" ._")[:120] or "Movie"

    def _generate_filename(self) -> str:
        url = urlsplit(self.url)
        query = parse_qs(url.query)
        candidate = query.get("path", [None])[0]
        if not candidate and query.get("dl"):
            try:
                raw = query["dl"][0]
                decoded = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8")
                candidate = parse_qs(decoded).get("path", [None])[0]
            except (ValueError, UnicodeError, binascii.Error):
                pass
        candidate = candidate or unquote(Path(url.path).name)
        suffix = Path(candidate).suffix.lower()
        if suffix not in {".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v"}:
            candidate = self._safe_name(self.title) + ".mp4"
        return self._safe_name(Path(candidate).stem) + Path(candidate).suffix.lower()

    @staticmethod
    def _available_path(path: Path) -> Path:
        number = 2
        original = path
        while path.exists():
            path = original.with_name(f"{original.stem} ({number}){original.suffix}")
            number += 1
        return path

    def _header_lines(self) -> list[str]:
        return [f"{key}: {value}" for key, value in safe_header_items(self.headers)]

    def _play(self, kind: str) -> bool:
        """Hand the final link to the embedded player, which routes by kind."""
        return player_bridge.play(self.url, self.title, self.headers, kind,
                                  self.fallbacks)

    def _open_torrent(self) -> bool:
        """Hand a magnet to the OS torrent handler; the player is not involved."""
        if urlsplit(self.url).scheme.lower() != "magnet":
            console.print("[red]Refusing to open a non-magnet torrent link.[/red]")
            return False
        try:
            opened = webbrowser.open(self.url)
        except (OSError, webbrowser.Error):
            opened = False
        if opened:
            success("Opened the magnet in your default torrent app.")
            return True
        error("No torrent handler opened. Copy this magnet link:")
        console.print(self.url, markup=False, soft_wrap=True)
        return False

    def download(self) -> bool:
        if self.is_magnet:
            return self._open_torrent()
        options = [
            ("yt-dlp", "yt-dlp"),
            ("ffmpeg", "ffmpeg"),
            ("Browser", None),
            ("Print URL", None),
        ]
        # Task 027: use styled prompt
        try:
            from InquirerPy import inquirer
            from InquirerPy.base import Choice
            try:
                selected = inquirer.select(
                    message="Download with",
                    choices=[
                        Choice(value="1", name="yt-dlp"),
                        Choice(value="2", name="ffmpeg"),
                        Choice(value="3", name="Browser"),
                        Choice(value="4", name="Print URL"),
                    ],
                ).execute()
            except KeyboardInterrupt:
                warn("Cancelled.")
                return False
            except EOFError:
                # Non-interactive stdin: fall back to the plain prompt below.
                raise
        except Exception:
            # Fallback to simple prompt if InquirerPy is unavailable/non-interactive
            info("Download with: 1) yt-dlp  2) ffmpeg  3) Browser  4) Print URL")
            selected = console.input("Choose 1–4: ").strip()
        selection = str(selected).strip()
        if selection not in {"1", "2", "3", "4"}:
            warn("Invalid choice; no download started.")
            return False
        if selection == "4":
            console.print(self.url, markup=False, soft_wrap=True)
            return True
        if selection == "3":
            if webbrowser.open(self.url):
                success("Opened the media link in your browser.")
                return True
            error("Could not open a browser. Copy this URL instead:")
            console.print(self.url, markup=False, soft_wrap=True)
            return False
        tool = options[int(selection) - 1][1]
        if not shutil.which(tool):
            error(f"{tool} is not installed. Choose another method.")
            return False
        self.download_dir.mkdir(parents=True, exist_ok=True)
        if tool == "yt-dlp":
            command = [tool, self.url, "-o", str(self.output_path)]
            for header in self._header_lines():
                command.extend(["--add-header", header])
        else:
            command = [tool]
            if self.headers:
                command.extend(["-headers", "\r\n".join(self._header_lines()) + "\r\n"])
            command.extend(["-i", self.url, "-c", "copy", str(self.output_path)])
        try:
            subprocess.run(command, check=True)
            success(f"Saved: {self.output_path}")
            return True
        except (OSError, subprocess.CalledProcessError) as exc:
            error(f"Download failed: {exc}")
            return False

    def stream(self) -> bool:
        return self._play("magnet" if self.is_magnet else "media")

    def process(self, should_download: bool) -> bool:
        if self.is_stream_link:
            return self._play("stream")
        if self.is_magnet:
            return self.download() if should_download else self._play("magnet")
        return self.download() if should_download else self.stream()
