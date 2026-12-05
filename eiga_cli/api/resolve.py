from __future__ import annotations

import re
from dataclasses import dataclass, field

import httpx

from ..utils import canonical_url
from .crawl import ChoiceWalkSpec, walk_choices
from .errors import ScrapeError
from .fetch import Scraper
from .prompts import choose_link
from .source import ChoiceSelectors
from .types import Link


@dataclass(frozen=True)
class ResolveSpec:
    choice_selectors: ChoiceSelectors = field(default_factory=ChoiceSelectors)
    pagination_selector: str = ".pagination a[href], .pagecontent a[href], a[rel=next]"
    server_label_pattern: str = r"\b(?:server|mirror)\b"
    max_hops: int = 25
    hls_policy: str = "error"


async def resolve_chain(client: httpx.AsyncClient, scraper: Scraper, cache, initial: Link,
                        spec: ResolveSpec | None = None) -> Link:
    spec = spec or ResolveSpec()
    current = initial
    visited = set()
    server_backups: list[Link] = []
    for _ in range(spec.max_hops):
        try:
            if current.url in visited:
                raise ScrapeError(current.url, "download links form a loop")
            visited.add(current.url)
            page = await scraper.fetch_page(client, current.url, current.referer)
            if page.is_hls and spec.hls_policy != "allow":
                raise ScrapeError(page.url,
                                  "This server offers HLS streaming only. Choose a regular movie file.")
            if page.is_media:
                media_url = canonical_url(page.url) or page.url
                return Link(current.title, media_url, current.referer)
            choices = scraper.choices(page, spec.choice_selectors, spec.choice_selectors.junk_titles)
            pages = scraper.pages(page, spec.pagination_selector)
            if pages and choices:
                choices = await walk_choices(client, scraper, cache, page, choices,
                                             ChoiceWalkSpec(spec.choice_selectors,
                                                            spec.pagination_selector))
            choices = [link for link in choices if link.url not in visited]
            if not choices:
                raise ScrapeError(page.url, "no release, quality, or server links found")
            if len(choices) == 1:
                current = choices[0]
            else:
                selected = await choose_link("Choose release, quality or server:", choices)
                if spec.server_label_pattern and all(re.search(spec.server_label_pattern, link.title, re.I)
                                                     for link in choices):
                    server_backups.extend(reversed([link for link in choices
                                                    if link.url != selected.url]))
                current = selected
        except ScrapeError:
            while server_backups and server_backups[-1].url in visited:
                server_backups.pop()
            if not server_backups:
                raise
    raise ScrapeError(initial.url, "too many resolution steps")


async def resolve_all(client: httpx.AsyncClient, scraper: Scraper, initial: Link,
                      spec: ResolveSpec | None = None, max_results: int = 500) -> list[Link]:
    """Non-interactive BFS over choices; useful for future index builders."""
    spec = spec or ResolveSpec()
    pending = [initial]
    visited = set()
    found = []
    while pending and len(found) < max_results:
        current = pending.pop(0)
        if current.url in visited:
            continue
        visited.add(current.url)
        page = await scraper.fetch_page(client, current.url, current.referer)
        if page.is_media and (not page.is_hls or spec.hls_policy == "allow"):
            media_url = canonical_url(page.url) or page.url
            found.append(Link(current.title, media_url, current.referer))
            continue
        for link in scraper.choices(page, spec.choice_selectors, spec.choice_selectors.junk_titles):
            if link.url not in visited:
                pending.append(link)
    return found
