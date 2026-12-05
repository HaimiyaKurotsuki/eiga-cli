from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence


@dataclass(frozen=True)
class ChoiceSelectors:
    """Selectors used by the generic release/quality/server resolver."""
    downloads: str = ".dlink a[href], a.coral[href]"
    entries: str = ".f a[href], .folder a[href]"
    generic_links: str = ("a[download][href], a.download[href], a[class*='download'][href], "
                          "a[class*='server'][href], .download a[href], .server a[href], "
                          "a.btn[href], a.button[href]")
    junk_titles: Sequence[str] = ()
    watch_title_pattern: str = r"watch|play online"


@dataclass(frozen=True)
class LatestSelectors:
    card: str = "div.latest"
    title: str = "strong"
    link: str = "a.green, a"
    link_text: str = "Download Now"
