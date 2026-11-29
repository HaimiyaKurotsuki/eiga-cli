"""YTSRS provider: search movies and series, resolve raw magnet links."""

import copy
import html
import json
import re
from dataclasses import dataclass
from urllib.parse import quote_plus, urlsplit

import httpx
from bs4 import BeautifulSoup
from InquirerPy import inquirer
from InquirerPy.base import Choice

from src.providers.base import (
    Provider,
    ProviderRequest,
    ResolvedLink,
    choose_link,
    console,
)
from src.scraper import Link, ScrapeError


QUALITY_LABELS = {"qbox-4k": "2160p", "qbox-1080": "1080p", "qbox-720": "720p"}


@dataclass(frozen=True)
class Release(Link):
    """A YTSRS torrent row, tagged so releases can be grouped before picking."""

    quality: str = ""
    seeds: int = 0


@dataclass(frozen=True)
class Episode(Link):
    """A season-strip episode; `has_file` decides whether Download is offered."""

    has_file: bool = False


class YtsProvider(Provider):
    """Handles `--yts --search`, including series packs and episodes."""

    def label(self, link: Link) -> str:
        return f"[YTS] {link.title}"

    async def list_movies(self, client: httpx.AsyncClient,
                          request: ProviderRequest) -> list[Link]:
        needle = self.validate_search(request.query, request.year)
        if request.year and not re.search(rf"\b{re.escape(request.year)}\s*$", needle, re.I):
            needle = f"{needle} {request.year}"
        start = self.config.yts + self.config.endpoint("yts_search", query=quote_plus(needle))
        cached = self.cache.load(start)
        if cached is not None:
            return cached
        page = await self.scraper.fetch_page(client, start)
        if page.soup is None:
            raise ScrapeError(page.url, "search page has no HTML")
        found: dict[str, Link] = {}
        for card in page.soup.select("div.card.group"):
            anchor = card.select_one("a.block[href][title]")
            if anchor is None:
                continue
            title = f"{anchor['title']}"
            found.setdefault(anchor["href"], Link(title, anchor["href"], page.url))
        result = list(found.values())
        self.cache.save(start, result)
        return result

    async def resolve(self, client: httpx.AsyncClient,
                      request: ProviderRequest) -> ResolvedLink:
        movies = await self.list_movies(client, request)
        if not movies:
            raise ValueError("No YTSRS results. Try another title or year.")
        chosen = await choose_link("Select a movie or series:", movies,
                                   labels=[self.label(link) for link in movies])
        page = await self.scraper.fetch_page(client, chosen.url, chosen.referer)
        if page.soup is None:
            raise ScrapeError(page.url, "detail page has no HTML")
        text = str(page.soup)

        if self._alpine_json(text, "seasons") is not None:
            releases = await self._series_releases(client, page, text)
        else:
            releases = self._torrent_links(page.soup, "#torrents", page.url)
            if not releases:
                releases = self._stream_fallback(page.soup, page.url)
        if not releases:
            raise ValueError("No download or stream option found on that page.")

        selected = await self._choose_release(releases)
        kind = "stream" if selected.title.startswith("[stream]") else "media"
        if kind == "stream":
            console.print("[yellow]This opens a stream page in the player, not a torrent download.[/yellow]")
        return ResolvedLink(selected.url, chosen.title, selected.referer or page.url, kind)

    @staticmethod
    def _browser_link(page_url: str, label: str) -> Link:
        """Last-resort fallback: open the site's own player on `#watch`."""
        return Link(f"[stream] {label} (browser only)",
                    page_url.split("#", 1)[0] + "#watch", page_url)

    @staticmethod
    def _srv_servers(text: str) -> list[dict]:
        """Read the site's `srvMixin(JSON.parse('…'))` server list."""
        prefix = "srvMixin(JSON.parse('"
        start = text.find(prefix)
        if start < 0:
            return []
        start += len(prefix)
        end = text.find("}]')", start)
        if end < 0:
            return []
        try:
            raw = html.unescape(text[start:end + 2])
            servers = json.loads(json.loads('"' + raw + '"'))
        except (TypeError, ValueError):
            return []
        return servers if isinstance(servers, list) else []

    @classmethod
    def _player_url(cls, text: str, page_url: str,
                    season: int | None = None,
                    episode: int | None = None) -> tuple[str, str] | None:
        """Pick a real player page from the site's server list.

        These are dedicated embed players, not the YTS catalogue page. The
        `lightserv/tv/...` entry is excluded: it is an iframe handover page that
        only works when the site's player is its parent. The actual HLS URLs
        live behind short-lived, IP-bound tokens in the embed players, so a
        direct media URL cannot be extracted reliably here.
        """
        candidates: list[tuple[tuple[int, int, int], str, str]] = []
        own_host = urlsplit(page_url).hostname
        for server in cls._srv_servers(text):
            raw = server.get("t") or server.get("u") or ""
            if not isinstance(raw, str) or not raw.startswith("https://"):
                continue
            if urlsplit(raw).hostname == own_host:
                continue  # LightServ handover, not a player
            if "{season}" in raw or "{episode}" in raw:
                if season is None or episode is None:
                    continue
                raw = raw.replace("{season}", str(season)).replace("{episode}", str(episode))
            if "{" in raw or "}" in raw:
                continue
            name = str(server.get("n") or "Browser player")
            ads = server.get("ads") is True or str(server.get("ads")).lower() == "true"
            rank = (1 if ads else 0,
                    0 if server.get("st") == "ok" else 1,
                    0 if name == "VidSrc VIP" else 1)
            candidates.append((rank, name, raw))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        _, name, url = candidates[0]
        return name, url

    @classmethod
    def _stream_fallback(cls, soup, page_url: str,
                         season: int | None = None,
                         episode: int | None = None) -> list[Link]:
        player = cls._player_url(str(soup), page_url, season, episode)
        if player:
            name, url = player
            return [Link(f"[stream] {name} player (browser only)", url, page_url)]
        label = "Watch in browser"
        if season is not None and episode is not None:
            label = f"S{season:02d}E{episode:02d} — opens the player"
        return [cls._browser_link(page_url, label)]

    @staticmethod
    def _group_releases(releases: list[Link]) -> dict[str, list[Link]]:
        """Bucket releases by quality, best-seeded first in every bucket."""
        groups: dict[str, list[Link]] = {}
        for release in releases:
            quality = release.quality if isinstance(release, Release) else "Stream"
            groups.setdefault(quality, []).append(release)
        for items in groups.values():
            items.sort(key=lambda item: getattr(item, "seeds", 0), reverse=True)
        return groups

    async def _choose_release(self, releases: list[Link]) -> Link:
        """Pick a quality first so a large release list stays navigable."""
        if len(releases) <= 1:
            return releases[0]
        groups = self._group_releases(releases)
        if len(groups) > 1:
            choice = await inquirer.select(
                message="Choose a quality:",
                choices=[Choice(value=quality, name=f"{quality} ({len(items)})")
                         for quality, items in groups.items()]
                        + [Choice(value="", name=f"All qualities ({len(releases)})")],
            ).execute_async()
            releases = groups.get(choice, releases)
        return await choose_link("Choose a release:", releases)

    async def _series_releases(self, client: httpx.AsyncClient, page,
                               text: str) -> list[Link]:
        mode = await inquirer.select(
            message="This is a series. What do you want?",
            choices=[Choice(value="packs", name="Season / whole-show packs"),
                     Choice(value="episodes", name="Individual episodes")],
        ).execute_async()
        if mode == "packs":
            packs = self._torrent_links(page.soup, "#episodes div.fold[id]", page.url)
            if not packs:
                raise ValueError("No season or whole-show packs found for this series.")
            return packs

        sid = re.search(r"\bsid:\s*(\d+)", text)
        seasons = self._alpine_json(text, "seasons") or []
        if not sid or not seasons:
            raise ValueError("Could not read the season list for this series.")
        current = re.search(r"\bss:\s*(\d+)", text)
        embedded = self._alpine_json(text, "eps")

        episodes: list[Link] = []
        for number, name in seasons:
            strip = embedded if int(number) == (int(current.group(1)) if current else None) else None
            if strip is None:
                url = f"{self.config.yts}/ajax/series/{sid.group(1)}/season/{number}/strip"
                response = await client.get(url, headers={"Accept": "application/json"})
                if response.is_success:
                    try:
                        strip = response.json()
                    except ValueError:
                        strip = None
            for item in strip or []:
                episode_no = item.get("e")
                title = item.get("n") or f"Episode {episode_no}"
                has_file = bool(item.get("f"))
                flag = "file" if has_file else "watch only"
                label = f"S{int(number):02d}E{int(episode_no):02d} · {title} [{flag}]"
                episodes.append(Episode(label, item.get("u", ""), page.url, has_file))
        if not episodes:
            raise ValueError("No episodes found for this series.")
        chosen = await choose_link("Choose an episode:", episodes)
        if not chosen.url:
            raise ValueError("That episode has no page link.")

        episode_page = await self.scraper.fetch_page(client, chosen.url, page.url)
        if episode_page.soup is None:
            raise ScrapeError(episode_page.url, "episode page has no HTML")
        episode_text = str(episode_page.soup)
        cs = re.search(r"\bcs:\s*(\d+)", episode_text)
        ce = re.search(r"\bce:\s*(\d+)", episode_text)
        season = int(cs.group(1)) if cs else None
        episode_no = int(ce.group(1)) if ce else None

        watch = False
        if getattr(chosen, "has_file", False):
            action = await inquirer.select(
                message="Download the file or watch in the browser?",
                choices=[Choice(value="download", name="Download (magnet)"),
                         Choice(value="watch", name="Watch in browser")],
            ).execute_async()
            watch = action == "watch"
        if watch:
            return self._stream_fallback(
                episode_page.soup, episode_page.url, season, episode_no)

        releases = self._torrent_links(episode_page.soup, "#torrents", episode_page.url)
        if not releases:
            releases = self._stream_fallback(
                episode_page.soup, episode_page.url, season, episode_no)
        return releases

    @staticmethod
    def _alpine_json(text: str, key: str):
        match = re.search(rf"\b{re.escape(key)}:\s*JSON\.parse\('(.*?)'\)", text, re.S)
        if not match:
            return None
        try:
            return json.loads(json.loads('"' + match.group(1) + '"'))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _release_name(row) -> str:
        paragraph = row.select_one("p.rname")
        if paragraph is None:
            return "Release"
        clone = copy.copy(paragraph)
        for span in clone.select("span"):
            span.decompose()
        return " ".join(clone.get_text(" ", strip=True).split())

    @staticmethod
    def _row_size(row) -> str:
        size = row.select_one("span.rsize")
        return size.get_text(" ", strip=True) if size else ""

    @staticmethod
    def _row_seeds(row) -> str:
        for div in row.select("div[title]"):
            match = re.search(r"([\d,]+)[^\d]{0,40}\(seeds\)", div.get("title", ""), re.I)
            if match:
                return match.group(1)
        return ""

    @staticmethod
    def _seed_count(text: str) -> int:
        try:
            return int(text.replace(",", ""))
        except ValueError:
            return 0

    @staticmethod
    def _quality(qbox) -> str:
        for cls in qbox.get("class", []):
            if cls.startswith("qbox-"):
                return QUALITY_LABELS.get(cls, cls[5:])
        return "?"

    @classmethod
    def _torrent_links(cls, soup: BeautifulSoup, scope: str, page_url: str) -> list[Release]:
        roots = soup.select(scope) if scope else [soup]
        found: dict[str, Release] = {}
        for qbox in (q for root in roots for q in root.select("section.qbox[class*=qbox-]")):
            quality = cls._quality(qbox)
            for row in qbox.select("li[data-src]"):
                magnet = row.select_one('a.magnet-link[href^="magnet:"]')
                if magnet is None:
                    continue
                seeds = cls._row_seeds(row)
                extras = " · ".join(part for part in (
                    cls._row_size(row),
                    f"{seeds} seeds" if seeds else "",
                ) if part)
                label = f"[{quality}] {cls._release_name(row)}"
                if extras:
                    label += f"  ({extras})"
                found.setdefault(magnet["href"], Release(
                    label, magnet["href"], page_url, quality, cls._seed_count(seeds)))
        return list(found.values())

