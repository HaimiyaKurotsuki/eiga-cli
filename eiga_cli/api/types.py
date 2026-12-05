from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Mapping
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup


@dataclass(frozen=True)
class Link:
    title: str
    url: str
    referer: str = ""


@dataclass
class Page:
    url: str
    soup: BeautifulSoup | None
    media_type: str = ""
    disposition: str = ""

    @property
    def is_hls(self) -> bool:
        return "mpegurl" in self.media_type or urlsplit(self.url).path.lower().endswith(".m3u8")

    @property
    def is_media(self) -> bool:
        if self.is_hls or self.media_type == "text/plain":
            return False
        if self.media_type in {"text/html", "application/xhtml+xml"}:
            return False
        path = unquote(urlsplit(self.url).path).lower()
        return self.media_type.startswith("video/") or self.media_type in {
            "application/octet-stream", "application/mp4", "application/vnd.apple.mpegurl",
            "application/x-mpegurl",
        } or path.endswith((".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".m3u8"))


@dataclass(frozen=True)
class MediaRequest:
    url: str
    title: str = "Movie"
    referer: str = ""
    kind: Literal["media", "stream", "magnet"] = "media"
    fallbacks: tuple[str, ...] = ()
    headers: Mapping[str, str] = field(default_factory=dict)
    filename: str | None = None


@dataclass(frozen=True)
class RequestOptions:
    query: str | None = None
    year: str | None = None
    latest: bool = False
    download: bool = True
