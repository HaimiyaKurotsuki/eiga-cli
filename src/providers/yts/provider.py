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
    available: bool = True


@dataclass(frozen=True)
class StreamCandidate:
    """A standalone embed URL ranked from the site's server list."""

    name: str
    url: str
    ads: bool


@dataclass(frozen=True)
class StreamLink(Link):
    """A stream choice; the type carries `kind`, so labels stay plain."""

    # Ordered alternates handed to the player when this embed fails.
    fallbacks: tuple[str, ...] = ()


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
            releases = await self._series_releases(client, page, text,
                                                   request.download)
        else:
            releases = self._torrent_links(page.soup, "#torrents", page.url)
            if not releases:
                # Watch-only movie: no magnet to download, so play directly.
                console.print("[yellow]\\[watch only] No download available; opening Web stream.[/yellow]")
                releases = await self._stream_fallback(client, page.soup, page.url)
            elif (not request.download
                  and self._player_candidates(text, page.url)
                  and await self._choose_stream() == "web"):
                # Only play mode offers both paths; download mode takes the magnet.
                try:
                    releases = await self._stream_fallback(client, page.soup, page.url)
                except ValueError as exc:
                    console.print(f"[yellow]{exc} Offering the torrent instead.[/yellow]")
        if not releases:
            raise ValueError("No download or stream option found on that page.")

        selected = await self._choose_release(releases)
        kind = "stream" if isinstance(selected, StreamLink) else "media"
        if kind == "stream":
            console.print("[yellow]This opens a stream page in the player, not a torrent download.[/yellow]")
        fallbacks = selected.fallbacks if kind == "stream" else ()
        return ResolvedLink(selected.url, chosen.title, selected.referer or page.url,
                            kind, fallbacks)

    @staticmethod
    async def _choose_stream() -> str:
        """Ask whether to stream the magnet or open a dedicated web player."""
        return await inquirer.select(
            message="Which stream do you want?",
            choices=[Choice(value="magnet", name="Magnet stream"),
                     Choice(value="web", name="Web stream")],
        ).execute_async()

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
    def _player_candidates(cls, text: str, page_url: str,
                           season: int | None = None,
                           episode: int | None = None) -> list[StreamCandidate]:
        """Rank standalone embed URLs from the site's server list.

        The site-host `lightserv/tv/...` entry is an iframe handover page and is
        excluded, as are unresolved templates and test-only servers. Actual HLS
        URLs live behind short-lived, IP-bound tokens, so only player pages are
        returned here.
        """
        ranked: list[tuple[tuple[int, int, int, int], StreamCandidate]] = []
        own_host = urlsplit(page_url).hostname
        for index, server in enumerate(cls._srv_servers(text)):
            raw = server.get("t") or server.get("u") or ""
            if not isinstance(raw, str) or not raw.startswith("https://"):
                continue
            if urlsplit(raw).hostname == own_host:
                continue  # LightServ handover, not a standalone player
            if server.get("test") is True or str(server.get("test")).lower() == "true":
                continue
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
                    0 if name == "VidSrc VIP" else 1,
                    index)
            ranked.append((rank, StreamCandidate(name, raw, ads)))
        ranked.sort(key=lambda item: item[0])
        return [candidate for _, candidate in ranked]

    @staticmethod
    def _vidsrc_api(url: str, season: int | None,
                    episode: int | None) -> str | None:
        """Vendor-specific metadata endpoint for a VidSrc-family embed."""
        parts = urlsplit(url)
        if "vidsrc" not in (parts.hostname or ""):
            return None
        match = re.search(r"/(movie|tv)/(\d+)", parts.path)
        if match is None:
            return None
        kind, tmdb = match.groups()
        api = f"https://data.vidsrc.sh/api.php?type={kind}&tmdb={tmdb}"
        if kind == "tv" and season is not None and episode is not None:
            api += f"&season={season}&episode={episode}"
        return api

    @classmethod
    async def _vidsrc_dead(cls, client: httpx.AsyncClient, candidate: StreamCandidate,
                           season: int | None, episode: int | None) -> bool:
        """Return True only when the vendor API positively reports a dead item."""
        api = cls._vidsrc_api(candidate.url, season, episode)
        if api is None:
            return False
        try:
            response = await client.get(api)
            if not response.is_success:
                return False
            data = response.json()
        except (ValueError, httpx.HTTPError):
            return False
        status = data.get("status_code") if isinstance(data, dict) else None
        return status is not None and str(status) != "200"

    @staticmethod
    def _stream_link(candidate: StreamCandidate, page_url: str,
                     fallbacks: tuple[str, ...] = ()) -> StreamLink:
        """One picker choice; extras ride along as player-level fallbacks."""
        return StreamLink(candidate.name, candidate.url, page_url, fallbacks)

    @classmethod
    def _pack_releases(cls, soup, page_url: str) -> list[Release]:
        """Season/whole-show magnets, shown with the site's original names."""
        return cls._torrent_links(soup, "#episodes div.fold[id]", page_url)

    @classmethod
    async def _stream_fallback(cls, client: httpx.AsyncClient, soup, page_url: str,
                               packs: list[Release] | None = None,
                               season: int | None = None,
                               episode: int | None = None) -> list[Link]:
        """Return a real embed, pack magnets, or an explicit ad-backed opt-in.

        The old whole-page `#watch` link is deliberately gone: it opened the
        catalogue site with ads instead of a player, and it never hosted a
        stable direct media URL.
        """
        packs = packs or []
        candidates = cls._player_candidates(str(soup), page_url, season, episode)
        clean = [candidate for candidate in candidates if not candidate.ads]
        working: list[StreamCandidate] = []
        for candidate in clean:
            if not await cls._vidsrc_dead(client, candidate, season, episode):
                working.append(candidate)
        if working:
            # Show one plain picker entry, but give the player the remaining
            # ad-free embeds so a dead/in-page error can advance automatically.
            extras = tuple(item.url for item in working[1:])
            return [cls._stream_link(working[0], page_url, extras)]

        console.print("[yellow]No working ad-free stream was found.[/yellow]")
        ads = [candidate for candidate in candidates if candidate.ads]
        if not packs and not ads:
            raise ValueError("No playable stream is available for this title.")
        if packs and not ads:
            return packs

        choices = []
        if packs:
            choices.append(Choice(value="packs", name="Use a season/whole-show pack magnet"))
        choices.append(Choice(value="ads", name="Try other servers (may contain ads)"))
        choices.append(Choice(value="cancel", name="Cancel"))
        action = await inquirer.select(
            message="Which option do you want?", choices=choices).execute_async()
        if action == "packs" and packs:
            return packs
        if action == "ads":
            links = [cls._stream_link(
                candidate, page_url,
                tuple(item.url for item in ads[index + 1:]))
                for index, candidate in enumerate(ads)]
            return [await choose_link("Choose another server (may contain ads):", links)]
        raise ValueError("No playable stream was selected.")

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
                               text: str, download: bool = True) -> list[Link]:
        packs = self._pack_releases(page.soup, page.url)
        mode = await inquirer.select(
            message="This is a series. What do you want?",
            choices=[Choice(value="packs", name="Season / whole-show packs"),
                     Choice(value="episodes", name="Individual episodes")],
        ).execute_async()
        if mode == "packs":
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
                available = bool(item.get("a", True))
                label = f"S{int(number):02d}E{int(episode_no):02d} · {title}"
                if not has_file and available:
                    label += " [watch only]"
                episodes.append(Episode(label, item.get("u", ""), page.url,
                                        has_file, available))
        if not episodes:
            raise ValueError("No episodes found for this series.")
        chosen = await choose_link("Choose an episode:", episodes)
        if not chosen.url:
            raise ValueError("That episode has no page link.")
        if not getattr(chosen, "available", True):
            if not packs:
                raise ValueError("That episode is not available and no pack magnets were found.")
            console.print("[yellow]That episode is not available for streaming; offering pack magnets.[/yellow]")
            return packs

        episode_page = await self.scraper.fetch_page(client, chosen.url, page.url)
        if episode_page.soup is None:
            raise ScrapeError(episode_page.url, "episode page has no HTML")
        episode_text = str(episode_page.soup)
        cs = re.search(r"\bcs:\s*(\d+)", episode_text)
        ce = re.search(r"\bce:\s*(\d+)", episode_text)
        season = int(cs.group(1)) if cs else None
        episode_no = int(ce.group(1)) if ce else None

        if (getattr(chosen, "has_file", False) and not download
                and await self._choose_stream() == "web"):
            return await self._stream_fallback(
                client, episode_page.soup, episode_page.url, packs=packs,
                season=season, episode=episode_no)

        releases = self._torrent_links(episode_page.soup, "#torrents", episode_page.url)
        if not releases:
            console.print("[yellow]\\[watch only] No download available; opening Web stream.[/yellow]")
            return await self._stream_fallback(
                client, episode_page.soup, episode_page.url, packs=packs,
                season=season, episode=episode_no)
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

