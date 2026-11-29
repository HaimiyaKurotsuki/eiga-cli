"""Offline regression tests for the lab YTSRS prototype.

Run: .venv/bin/python -m unittest lab.test_yts_cli -v
"""

import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bs4 import BeautifulSoup

import yts_cli


OUTPUT = Path(__file__).resolve().parent / "output"


def saved(name: str) -> str:
    return (OUTPUT / name).read_text(encoding="utf-8", errors="replace")


def soup(name: str) -> BeautifulSoup:
    return BeautifulSoup(saved(name), "lxml")


class ExtractionTests(unittest.TestCase):
    def test_movie_releases(self):
        releases = yts_cli.releases_from(soup("detail.html"), "#torrents", "https://x")
        self.assertEqual(15, len(releases))
        self.assertTrue(releases[0].url.startswith("magnet:"))
        self.assertIn("2160p", releases[0].label)
        self.assertIn("seeds", releases[0].label)

    def test_series_packs_are_fold_qboxes_only(self):
        releases = yts_cli.releases_from(soup("jjk.html"), "#episodes div.fold[id]", "https://x")
        self.assertEqual(13, len(releases))
        self.assertTrue(all(r.url.startswith("magnet:") for r in releases))

    def test_episode_without_file_has_no_torrents(self):
        releases = yts_cli.releases_from(soup("jjk_ep0.html"), "#torrents", "https://x")
        self.assertEqual([], releases)

    def test_episode_with_file_has_standalone_magnet(self):
        releases = yts_cli.releases_from(soup("jjk_ep2.html"), "#torrents", "https://x")
        self.assertEqual(1, len(releases))
        self.assertIn("S02E01", releases[0].label)

    def test_watch_fallback_is_filtered_to_current_episode(self):
        page = soup("jjk_ep0.html")
        self.assertEqual(10, len(yts_cli.watch_fallback(page, "https://x")))
        only = yts_cli.watch_fallback(page, "https://x", 0, 1)
        self.assertEqual(1, len(only))
        self.assertTrue(only[0].is_stream)
        self.assertIn("[stream]", only[0].label)
        # The saved fixture has the site's hardcoded season-1 URL; the live
        # flow prefers the page's srvMixin template, which yields /0/1.
        self.assertEqual("https://en.ytsrs.bz/lightserv/tv/95479/1/1", only[0].url)

    def test_watch_template_for_non_rendered_season(self):
        self.assertEqual(
            "https://en.ytsrs.bz/lightserv/tv/95479/2/1",
            yts_cli.watch_url_from_template(saved("jjk_ep2.html"), 2, 1),
        )

    def test_alpine_json_extraction(self):
        text = saved("jjk.html")
        self.assertEqual(1031, int(__import__("re").search(r"\bsid:\s*(\d+)", text).group(1)))
        self.assertEqual(4, len(yts_cli.js_json(text, "seasons")))
        self.assertEqual(59, len(yts_cli.js_json(text, "eps")))

    def test_search_cards_include_both_kinds(self):
        page = soup("search_jjk.html")
        cards = page.select("div.card.group")
        self.assertEqual(2, len(cards))
        self.assertTrue(any(c.get("data-kind") == "series" for c in cards))
        self.assertTrue(any(c.get("data-kind") == "movies" for c in cards))


class FlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_builds_query_and_parses_cards(self):
        handler = httpx.MockTransport(lambda request: httpx.Response(
            200, text=saved("search_spider.html")))
        async with httpx.AsyncClient(transport=handler) as client:
            with patch.object(yts_cli.console, "print"):
                found = await yts_cli.search(client, "spider man 2026", "2026")
        self.assertEqual(3, len(found))
        self.assertEqual("https://en.ytsrs.bz/search?q=spider+man+2026",
                         found[0].referer)

    async def test_series_pack_flow_outputs_raw_magnet(self):
        search_html = saved("search_jjk.html")
        detail_html = saved("jjk.html")

        def handler(request: httpx.Request) -> httpx.Response:
            if "/search?" in request.url.path or request.url.path == "/search":
                return httpx.Response(200, text=search_html)
            return httpx.Response(200, text=detail_html)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch.object(yts_cli.inquirer, "fuzzy") as fuzzy, \
                 patch.object(yts_cli.inquirer, "select") as select, \
                 patch.object(yts_cli.console, "input", return_value="n"):
                fuzzy.return_value.execute_async = AsyncMock(side_effect=[0, 0])
                select.return_value.execute_async = AsyncMock(return_value="packs")
                code = await yts_cli.run("jjk", "2020")
        self.assertEqual(0, code)


if __name__ == "__main__":
    unittest.main()
