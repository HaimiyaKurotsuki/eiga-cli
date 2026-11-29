"""Standalone YTSRS prototype — works like eiga-cli but only for en.ytsrs.bz.

Run with:  .venv/bin/python lab/yts_cli.py -s "spider man 2026"
      or:  ./lab/yts -s jjk

This file is a lab experiment. Once it behaves correctly, port the logic into
src/providers/yts/ and the real CLI.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import webbrowser
from dataclasses import dataclass
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup
from InquirerPy import inquirer
from InquirerPy.base import Choice
from rich.console import Console

DOMAIN = "https://en.ytsrs.bz"
console = Console()


@dataclass(frozen=True)
class Candidate:
    """A movie/series card from search results."""

    title: str
    url: str
    referer: str
    kind: str = ""


@dataclass(frozen=True)
class Release:
    """A magnet (or browser-stream fallback) from a detail page."""

    label: str
    url: str
    referer: str
    is_stream: bool = False


def js_json(text: str, key: str):
    """Read a `key: JSON.parse('...')` value embedded in Alpine x-data."""
    match = re.search(rf"\b{re.escape(key)}:\s*JSON\.parse\('(.*?)'\)", text, re.S)
    if not match:
        return None
    try:
        return json.loads(json.loads('"' + match.group(1) + '"'))
    except (ValueError, TypeError):
        return None


def clean_rname(row) -> str:
    """Release name without the trailing pill spans."""
    import copy

    paragraph = row.select_one("p.rname")
    if paragraph is None:
        return "Release"
    clone = copy.copy(paragraph)
    for span in clone.select("span"):
        span.decompose()
    return " ".join(clone.get_text(" ", strip=True).split())


def row_details(row) -> tuple[str, str]:
    """Return (size, seed count) from a torrent row."""
    size_tag = row.select_one("span.rsize")
    size = size_tag.get_text(" ", strip=True) if size_tag else ""
    seeds = ""
    for div in row.select("div[title]"):
        match = re.search(r"([\d,]+)[^\d]{0,40}\(seeds\)", div.get("title", ""), re.I)
        if match:
            seeds = match.group(1)
            break
    return size, seeds


def quality_of(qbox) -> str:
    for cls in qbox.get("class", []):
        if cls.startswith("qbox-"):
            return {"qbox-4k": "2160p", "qbox-1080": "1080p",
                    "qbox-720": "720p"}.get(cls, cls[5:])
    return "?"


def releases_from(soup: BeautifulSoup, scope: str, page_url: str) -> list[Release]:
    """Extract magnet links from qboxes inside every node matching `scope`."""
    roots = soup.select(scope) if scope else [soup]
    found: dict[str, Release] = {}
    for qbox in (q for root in roots for q in root.select("section.qbox[class*=qbox-]")):
        quality = quality_of(qbox)
        for row in qbox.select("li[data-src]"):
            magnet = row.select_one('a.magnet-link[href^="magnet:"]')
            if magnet is None:
                continue
            name = clean_rname(row)
            size, seeds = row_details(row)
            label = f"[{quality}] {name}"
            extras = " · ".join(part for part in (size, f"{seeds} seeds" if seeds else "") if part)
            if extras:
                label += f"  ({extras})"
            found.setdefault(magnet["href"], Release(label, magnet["href"], page_url))
    return list(found.values())


def watch_fallback(soup: BeautifulSoup, page_url: str,
                   season: int | None = None, episode: int | None = None) -> list[Release]:
    """Collect data-watch URLs as clearly-labelled browser stream options.

    On episode pages the season strip lists every episode, so restrict to the
    episode being viewed when `season`/`episode` are supplied.
    """
    found: dict[str, Release] = {}
    for button in soup.select("button[data-watch]"):
        if season is not None and button.get("data-s") != str(season):
            continue
        if episode is not None and button.get("data-e") != str(episode):
            continue
        url = button.get("data-watch", "")
        if not url.startswith("https://"):
            continue
        label = button.get("data-watch-label") or "Watch in browser"
        found.setdefault(url, Release(f"[stream] {label} (browser only)", url, page_url, True))
    return list(found.values())


def watch_url_from_template(text: str, season: int, episode: int) -> str | None:
    """Build the LightServ URL from the page's own `srvMixin` server template.

    Used when the static season strip does not contain a button for the
    selected season (the page renders one season server-side).
    """
    prefix = "srvMixin(JSON.parse('"
    start = text.find(prefix)
    if start < 0:
        return None
    start += len(prefix)
    end = text.find("}]')", start)
    if end < 0:
        return None
    try:
        servers = json.loads(json.loads('"' + text[start:end + 2] + '"'))
    except (ValueError, TypeError):
        return None
    for server in servers:
        if server.get("n") == "LightServ":
            template = server.get("t") or server.get("u") or ""
            if "{season}" in template and "{episode}" in template:
                return template.replace("{season}", str(season)).replace("{episode}", str(episode))
    return None


async def choose(message: str, labels: list[str]) -> int:
    selected = await inquirer.fuzzy(
        message=message,
        choices=[Choice(value=index, name=label) for index, label in enumerate(labels)],
    ).execute_async()
    if not isinstance(selected, int) or not 0 <= selected < len(labels):
        raise ValueError("Nothing selected.")
    return selected


async def search(client: httpx.AsyncClient, query: str, year: str | None) -> list[Candidate]:
    needle = " ".join(query.split())
    if not needle:
        raise ValueError("Enter a title.")
    if year and not re.fullmatch(r"(?:19|20)\d{2}", year):
        raise ValueError("Enter a four-digit year.")
    # Avoid "spider man 2026 2026" when the title already ends with the year.
    if year and not re.search(rf"\b{re.escape(year)}\s*$", needle):
        needle = f"{needle} {year}"
    term = needle
    url = f"{DOMAIN}/search?q={quote_plus(term)}"
    console.print(f"[dim]Searching {url}[/dim]")
    response = await client.get(url)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "lxml")
    results = []
    for card in soup.select("div.card.group"):
        anchor = card.select_one("a.block[href][title]")
        if anchor:
            results.append(Candidate(anchor["title"], anchor["href"], url,
                                     card.get("data-kind", "")))
    return results


async def series_choices(client: httpx.AsyncClient, soup: BeautifulSoup,
                         page_url: str) -> list[Release]:
    """Two-stage series picker: packs first, then episodes."""
    text = str(soup)
    mode = await inquirer.select(
        message="This is a series. What do you want?",
        choices=[Choice(value="packs", name="Season / whole-show packs"),
                 Choice(value="episodes", name="Individual episodes")],
    ).execute_async()

    if mode == "packs":
        packs = releases_from(soup, "#episodes div.fold[id]", page_url)
        if not packs:
            raise ValueError("No packs found for this series.")
        return packs

    sid_match = re.search(r"\bsid:\s*(\d+)", text)
    if not sid_match:
        raise ValueError("Could not find the series id for episode lookup.")
    sid = sid_match.group(1)
    seasons = js_json(text, "seasons") or []
    if not seasons:
        raise ValueError("No seasons found for this series.")
    current = re.search(r"\bss:\s*(\d+)", text)
    current_season = int(current.group(1)) if current else None

    episodes: list[tuple[str, str, bool]] = []
    for number, name in seasons:
        strip = None
        if number == current_season:
            strip = js_json(text, "eps")
        if strip is None:
            url = f"{DOMAIN}/ajax/series/{sid}/season/{number}/strip"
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
            episodes.append((f"S{number:02d}E{episode_no:02d} · {title} [{flag}]",
                             item.get("u", ""), has_file))

    if not episodes:
        raise ValueError("No episodes found for this series.")
    index = await choose("Choose an episode:", [ep[0] for ep in episodes])
    _, episode_url, has_file = episodes[index]
    if not episode_url:
        raise ValueError("That episode has no page link.")
    console.print(f"[dim]Opening {episode_url}[/dim]")
    response = await client.get(episode_url)
    response.raise_for_status()
    episode_soup = BeautifulSoup(response.text, "lxml")
    options = releases_from(episode_soup, "#torrents", episode_url)
    if not options:
        episode_text = str(episode_soup)
        cs = re.search(r"\bcs:\s*(\d+)", episode_text)
        ce = re.search(r"\bce:\s*(\d+)", episode_text)
        # Prefer the page's own LightServ template: server-rendered data-watch
        # buttons can hardcode season 1 even for specials (season 0).
        if cs and ce:
            template_url = watch_url_from_template(episode_text,
                                                  int(cs.group(1)), int(ce.group(1)))
            if template_url:
                label = f"[stream] S{int(cs.group(1)):02d}E{int(ce.group(1)):02d} (browser only)"
                options = [Release(label, template_url, episode_url, True)]
        if not options:
            options = watch_fallback(
                episode_soup, episode_url,
                int(cs.group(1)) if cs else None,
                int(ce.group(1)) if ce else None,
            )
    if not options:
        raise ValueError("That episode has no download or stream option yet.")
    return options


async def run(query: str, year: str | None) -> int:
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
    async with httpx.AsyncClient(follow_redirects=True, timeout=30, headers=headers) as client:
        candidates = await search(client, query, year)
        if not candidates:
            console.print("[yellow]No results. Try a different title or year.[/yellow]")
            return 1
        index = await choose("Select a movie or series:",
                             [f"{item.title}  [{item.kind}]" for item in candidates])
        chosen = candidates[index]
        console.print(f"[dim]Opening {chosen.url}[/dim]")
        response = await client.get(chosen.url, headers={"Referer": chosen.referer})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "lxml")

        if soup.select_one("#season-pack-1") or js_json(str(soup), "seasons"):
            options = await series_choices(client, soup, chosen.url)
        else:
            options = releases_from(soup, "#torrents", chosen.url)
            if not options:
                options = watch_fallback(soup, chosen.url)
        if not options:
            console.print("[yellow]No download options found on that page.[/yellow]")
            return 1

        release_index = await choose("Choose a release:", [item.label for item in options])
        release = options[release_index]

    console.print(chosen.title, style="bold", markup=False)
    console.print(release.label, markup=False)
    console.print(release.url, markup=False, soft_wrap=True)
    if release.is_stream:
        console.print("[yellow]This opens a browser stream page, not a torrent download.[/yellow]")
    answer = console.input("Open it now? [y/N]: ").strip().lower()
    if answer in {"y", "yes"}:
        if webbrowser.open(release.url):
            console.print("[green]Opened link in your default app.[/green]")
            return 0
        console.print("[red]Could not open a handler. Copy the URL above.[/red]")
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="yts", description="YTSRS magnet browser (lab prototype)")
    parser.add_argument("-s", "--search", nargs="+", metavar="TITLE", help="Title to search")
    parser.add_argument("-y", "--year", metavar="YEAR", help="Release year")
    args = parser.parse_args()
    if not args.search:
        parser.error("Enter a title with -s / --search.")
    try:
        return asyncio.run(run(" ".join(args.search), args.year))
    except (httpx.HTTPError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        return 1
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted.[/yellow]")
        return 130


if __name__ == "__main__":
    sys.exit(main())
