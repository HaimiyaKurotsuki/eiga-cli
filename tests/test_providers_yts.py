import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from src.config import Config
from src.providers import ProviderRequest, YtsProvider, get_provider
from src.scraper import Link


SEARCH_HTML = """
<div class="card group" data-kind="series">
  <a class="block" title="JUJUTSU KAISEN (2020) · TV series"
     href="https://en.ytsrs.bz/series/jujutsu-kaisen-2020"></a>
</div>
<div class="card group" data-kind="movies">
  <a class="block" title="Brand New Day (2026) · Movie"
     href="https://en.ytsrs.bz/movies/brand-new-day-2026"></a>
</div>
"""

MOVIE_HTML = """
<section id="torrents"><div><section class="qbox qbox-1080">
<li data-src>
  <p class="rname">Brand.New.Day.2026.1080p.WEB <span>✓ Verified</span></p>
  <span class="rsize">1.2 GB</span>
  <div title="40 people sharing (seeds), 2 downloading (peers). More seeds = faster"></div>
  <a class="magnet-link" href="magnet:?xt=urn:btih:AAA&dn=brand">⇣ Magnet</a>
</li></section></div></section>
"""

GROUPED_MOVIE_HTML = """
<section id="torrents"><div>
  <section class="qbox qbox-4k"><li data-src>
    <p class="rname">Brand.New.Day.2026.2160p.HIGH.SEEDS</p>
    <span class="rsize">20 GB</span>
    <div title="2000 people sharing (seeds), 1 downloading (peers)"></div>
    <a class="magnet-link" href="magnet:?xt=urn:btih:UHD&dn=uhd">Magnet</a>
  </li></section>
  <section class="qbox qbox-1080"><li data-src>
    <p class="rname">Brand.New.Day.2026.1080p.FEW.SEEDS</p>
    <span class="rsize">2 GB</span>
    <div title="5 people sharing (seeds), 1 downloading (peers)"></div>
    <a class="magnet-link" href="magnet:?xt=urn:btih:LOW&dn=low">Magnet</a>
  </li><li data-src>
    <p class="rname">Brand.New.Day.2026.1080p.MOST.SEEDS</p>
    <span class="rsize">3 GB</span>
    <div title="1,405 people sharing (seeds), 1 downloading (peers)"></div>
    <a class="magnet-link" href="magnet:?xt=urn:btih:HIGH&dn=high">Magnet</a>
  </li></section>
</div></section>
"""

TORRENT_ROW = """
<section class="qbox qbox-1080"><li data-src>
  <p class="rname">Jujutsu Kaisen S01 1080p Batch <span>✓ Verified</span></p>
  <span class="rsize">6.4 GB</span>
  <div title="22 people sharing (seeds), 3 downloading (peers)"></div>
  <a class="magnet-link" href="magnet:?xt=urn:btih:PACK&dn=pack">⇣ Magnet</a>
</li></section>
"""


def alpine_json_literal(value) -> str:
    """Quote JSON like the site does: \\u0022 keeps HTML attributes intact."""
    return json.dumps(value).replace('"', "\\u0022")


def alpine(key: str, value) -> str:
    """Render the site's `key: JSON.parse('...')` Alpine expression."""
    return f"{key}: JSON.parse('{alpine_json_literal(value)}')"


SERIES_HTML = f"""
<div x-data="{{
  sid: 1031, ss: 1, cs: 1, ce: 1,
  {alpine('seasons', [[1, 'Season 1 · 2 ep']])},
  {alpine('eps', [{'e': 1, 'n': 'Pilot', 'a': True, 'f': False,
                   'u': 'https://en.ytsrs.bz/episodes/jjk-season-1-episode-1'},
                  {'e': 2, 'n': 'Second', 'a': True, 'f': True,
                   'u': 'https://en.ytsrs.bz/episodes/jjk-season-1-episode-2'}])}
}}"></div>
<section id="episodes">
  <div id="season-pack-files-1" class="fold">{TORRENT_ROW}</div>
</section>
"""

SERVERS = [
    {"n": "LightServ", "st": "ok", "ads": False,
     "t": "https://en.ytsrs.bz/lightserv/tv/95479/{season}/{episode}"},
    {"n": "VidSrc VIP", "st": "ok", "ads": False,
     "t": "https://embed.vidsrc.si/embed/tv/95479/{season}/{episode}?autoplay=1&ds_lang=en"},
]
SERVER_JS = "srvMixin(JSON.parse('" + alpine_json_literal(SERVERS) + "'))"

MOVIE_SERVERS = [
    {"n": "LightServ", "st": "ok", "ads": False,
     "t": "https://en.ytsrs.bz/lightserv/movie/1458300"},
    {"n": "VidSrc VIP", "st": "ok", "ads": False,
     "t": "https://embed.vidsrc.si/embed/movie/1458300?autoplay=1&ds_lang=en"},
]
MOVIE_SERVER_JS = "srvMixin(JSON.parse('" + alpine_json_literal(MOVIE_SERVERS) + "'))"
MOVIE_WATCH_ONLY_HTML = f"""
<section id="torrents"></section>
<div x-data="{{ {MOVIE_SERVER_JS} }}"></div>
"""

MOVIE_FALLBACK_HTML = f"""
<section id="torrents"></section>
<div x-data="{{ srvMixin(JSON.parse('{alpine_json_literal([
    {"n": "VidSrc", "st": "ok", "ads": False,
     "t": "https://embed.vidsrc.to/embed/movie/1458300"},
    MOVIE_SERVERS[1],
])}')) }}"></div>
"""

MOVIE_WITH_FILE_HTML = MOVIE_HTML + f"""
<div x-data="{{ {MOVIE_SERVER_JS} }}"></div>
"""

GROUPED_MOVIE_WITH_FILE_HTML = GROUPED_MOVIE_HTML + f"""
<div x-data="{{ {MOVIE_SERVER_JS} }}"></div>
"""

MOVIE_DEAD_SERVER_HTML = MOVIE_HTML + f"""
<div x-data="{{ srvMixin(JSON.parse('{alpine_json_literal([
    MOVIE_SERVERS[1],
    {"n": "Clean player", "st": "ok", "ads": False,
     "t": "https://embed.example/movie/1458300"},
])}')) }}"></div>
"""

MOVIE_DEAD_ONLY_HTML = MOVIE_HTML + f"""
<div x-data="{{ srvMixin(JSON.parse('{alpine_json_literal([MOVIE_SERVERS[1]])}')) }}"></div>
"""

EPISODE_WATCH_ONLY_HTML = f"""
<div x-data="{{ cs: 1, ce: 1, {SERVER_JS} }}"></div>
<section id="torrents"></section>
"""

EPISODE_NO_SERVERS_HTML = """
<div x-data="{ cs: 1, ce: 1 }"></div>
<section id="torrents"></section>
"""

EPISODE_WITH_FILE_HTML = f"""
<div x-data="{{ cs: 1, ce: 2, {SERVER_JS} }}"></div>
<section id="torrents"><div>{TORRENT_ROW.replace('PACK', 'FILE')}</div></section>
"""

DEAD_SERVERS = [
    {"n": "LightServ", "st": "ok", "ads": False,
     "t": "https://en.ytsrs.bz/lightserv/tv/95479/{season}/{episode}"},
    {"n": "VidSrc VIP", "st": "ok", "ads": False,
     "t": "https://embed.vidsrc.si/embed/tv/95479/{season}/{episode}?autoplay=1&ds_lang=en"},
    {"n": "111movies", "st": "ok", "ads": True,
     "t": "https://111movies.net/tv/95479/{season}/{episode}"},
    {"n": "Hidden test", "st": "ok", "ads": True, "test": True,
     "t": "https://test.example/tv/95479/{season}/{episode}"},
]
DEAD_SERVER_JS = "srvMixin(JSON.parse('" + alpine_json_literal(DEAD_SERVERS) + "'))"
EPISODE_DEAD_SERVER_HTML = f"""
<div x-data="{{ cs: 1, ce: 1, {DEAD_SERVER_JS} }}"></div>
<section id="torrents"></section>
"""

SERIES_UNAVAILABLE_HTML = f"""
<div x-data="{{
  sid: 1031, ss: 1, cs: 1, ce: 1,
  {alpine('seasons', [[1, 'Season 1 · 1 ep']])},
  {alpine('eps', [{'e': 1, 'n': 'Unavailable', 'a': False, 'f': False,
                   'u': 'https://en.ytsrs.bz/episodes/jjk-season-1-episode-1'}])}
}}"></div>
<section id="episodes">
  <div id="season-pack-files-1" class="fold">{TORRENT_ROW}</div>
</section>
"""


def yts_config(directory: str) -> Config:
    root = Path(directory)
    return Config(root / "missing", root / "cache")


def fuzzy(values: list[int]):
    mock = MagicMock()
    mock.execute_async = AsyncMock(side_effect=values)
    return mock


class YtsProviderTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.config = yts_config(self.directory.name)
        self.provider = YtsProvider(self.config)

    def tearDown(self):
        self.directory.cleanup()

    async def test_search_parses_movie_and_series_cards_without_repeating_year(self):
        urls = []

        def handler(request: httpx.Request) -> httpx.Response:
            urls.append(str(request.url))
            return httpx.Response(200, text=SEARCH_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            found = await self.provider.list_movies(
                client, ProviderRequest(query="jjk 2020", year="2020"))
        self.assertEqual(2, len(found))
        self.assertEqual("JUJUTSU KAISEN (2020) · TV series", found[0].title)
        self.assertEqual("https://en.ytsrs.bz/search?q=jjk+2020", urls[0])
        self.assertTrue(all(link.url.startswith("https://") for link in found))

    async def test_movie_resolves_to_raw_magnet(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=MOVIE_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy",
                       return_value=fuzzy([1, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="brand new day", year="2026"))
        self.assertTrue(resolved.url.startswith("magnet:"))
        self.assertEqual("Brand New Day (2026) · Movie", resolved.title)
        self.assertEqual("https://en.ytsrs.bz/movies/brand-new-day-2026", resolved.referer)
        select.assert_not_called()  # one quality only: no extra prompt

    async def test_watch_only_movie_uses_a_dedicated_player(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "data.vidsrc.sh":
                return httpx.Response(200, json={"status_code": "200"})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=MOVIE_WATCH_ONLY_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([1, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="brand new day", year="2026"))
        self.assertEqual(
            "https://embed.vidsrc.si/embed/movie/1458300?autoplay=1&ds_lang=en",
            resolved.url)
        self.assertEqual("stream", resolved.kind)
        self.assertNotIn("en.ytsrs.bz", resolved.url)
        select.assert_not_called()

    async def test_extra_ad_free_embeds_become_player_fallbacks(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "data.vidsrc.sh":
                return httpx.Response(200, json={"status_code": "200"})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=MOVIE_FALLBACK_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([1, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="brand new day", year="2026"))
        self.assertEqual("stream", resolved.kind)
        self.assertEqual(
            "https://embed.vidsrc.si/embed/movie/1458300?autoplay=1&ds_lang=en",
            resolved.url)
        self.assertEqual(("https://embed.vidsrc.to/embed/movie/1458300",),
                         resolved.fallbacks)
        select.assert_not_called()  # alternates stay out of the picker

    async def test_movie_with_file_and_player_offers_magnet_or_web_stream(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "data.vidsrc.sh":
                return httpx.Response(200, json={"status_code": "200"})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=MOVIE_WITH_FILE_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([1, 0])), \
                  patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="web")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="brand new day", year="2026",
                                            download=False))
        self.assertEqual("stream", resolved.kind)
        self.assertEqual(
            "https://embed.vidsrc.si/embed/movie/1458300?autoplay=1&ds_lang=en",
            resolved.url)
        self.assertEqual("Which stream do you want?",
                         select.call_args_list[0].kwargs["message"])
        self.assertEqual(["Magnet stream", "Web stream"],
                         [choice.name for choice in select.call_args_list[0].kwargs["choices"]])

    async def test_movie_with_file_and_player_can_still_download(self):
        api_urls = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "data.vidsrc.sh":
                api_urls.append(str(request.url))
                return httpx.Response(200, json={"status_code": "200"})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=GROUPED_MOVIE_WITH_FILE_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([1, 0])), \
                  patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="1080p")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="brand new day", year="2026"))
        self.assertEqual("media", resolved.kind)
        self.assertIn("btih:HIGH", resolved.url)
        self.assertEqual([], api_urls)  # no stream preflight on the download path
        self.assertEqual("Choose a quality:", select.call_args_list[0].kwargs["message"])
        names = [choice.name for choice in select.call_args_list[0].kwargs["choices"]]
        self.assertEqual(["2160p (1)", "1080p (2)", "All qualities (3)"], names)

    async def test_movie_watch_skips_dead_server_for_next_clean_embed(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "data.vidsrc.sh":
                return httpx.Response(200, json={"status_code": 404})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=MOVIE_DEAD_SERVER_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([1, 0])), \
                  patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="web")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="brand new day", year="2026",
                                            download=False))
        self.assertEqual("https://embed.example/movie/1458300", resolved.url)
        self.assertEqual("stream", resolved.kind)

    async def test_movie_watch_with_no_working_stream_keeps_the_magnet(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "data.vidsrc.sh":
                return httpx.Response(200, json={"status_code": 404})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=MOVIE_DEAD_ONLY_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([1, 0])), \
                  patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="web")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="brand new day", year="2026",
                                            download=False))
        self.assertEqual("media", resolved.kind)
        self.assertTrue(resolved.url.startswith("magnet:"))

    async def test_release_picker_groups_by_quality_and_puts_most_seeded_first(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=GROUPED_MOVIE_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([1, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="1080p")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="brand new day", year="2026"))
        self.assertIn("btih:HIGH", resolved.url)
        names = [choice.name for choice in select.call_args.kwargs["choices"]]
        self.assertEqual(["2160p (1)", "1080p (2)", "All qualities (3)"], names)

    async def test_series_packs_branch_returns_pack_magnet(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=SERIES_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([0, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="packs")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="jjk", year="2020"))
        self.assertTrue(resolved.url.startswith("magnet:?xt=urn:btih:PACK"))

    async def test_watch_only_episode_uses_a_dedicated_player(self):
        paths = []

        def handler(request: httpx.Request) -> httpx.Response:
            paths.append(request.url.path)
            if request.url.host == "data.vidsrc.sh":
                return httpx.Response(200, json={"status_code": "200"})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            if request.url.path == "/series/jujutsu-kaisen-2020":
                return httpx.Response(200, text=SERIES_HTML)
            return httpx.Response(200, text=EPISODE_WATCH_ONLY_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy",
                       return_value=fuzzy([0, 0, 0])) as fuzzy_factory, \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="episodes")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="jjk", year="2020"))
        self.assertEqual(
            "https://embed.vidsrc.si/embed/tv/95479/1/1?autoplay=1&ds_lang=en",
            resolved.url)
        self.assertEqual("stream", resolved.kind)
        self.assertNotIn("en.ytsrs.bz", resolved.url)
        self.assertIn("/episodes/jjk-season-1-episode-1", paths)
        episode_call = next(call for call in fuzzy_factory.call_args_list
                            if call.kwargs["message"] == "Choose an episode:")
        self.assertEqual(["S01E01 · Pilot [watch only]", "S01E02 · Second"],
                         [choice.name for choice in episode_call.kwargs["choices"]])
        self.assertEqual(["This is a series. What do you want?"],
                         [call.kwargs["message"] for call in select.call_args_list])

    async def test_watch_only_episode_without_servers_uses_pack_magnet(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            if request.url.path == "/series/jujutsu-kaisen-2020":
                return httpx.Response(200, text=SERIES_HTML)
            return httpx.Response(200, text=EPISODE_NO_SERVERS_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([0, 0, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="episodes")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="jjk", year="2020"))
        self.assertTrue(resolved.url.startswith("magnet:?xt=urn:btih:PACK"))
        self.assertNotIn("#watch", resolved.url)
        self.assertEqual("media", resolved.kind)

    async def test_unavailable_episode_offers_pack_without_opening_episode_page(self):
        paths = []

        def handler(request: httpx.Request) -> httpx.Response:
            paths.append(request.url.path)
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            return httpx.Response(200, text=SERIES_UNAVAILABLE_HTML)

        fuzzy_mock = MagicMock()
        fuzzy_mock.execute_async = AsyncMock(side_effect=[0, 0])
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy",
                       return_value=fuzzy_mock) as fuzzy_factory, \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(return_value="episodes")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="jjk", year="2020"))
        self.assertTrue(resolved.url.startswith("magnet:?xt=urn:btih:PACK"))
        self.assertNotIn("#watch", resolved.url)
        self.assertFalse(any(path.startswith("/episodes/") for path in paths))
        episode_call = next(call for call in fuzzy_factory.call_args_list
                            if call.kwargs["message"] == "Choose an episode:")
        self.assertEqual(["S01E01 · Unavailable"],
                         [choice.name for choice in episode_call.kwargs["choices"]])

    async def test_dead_vidsrc_server_falls_back_to_pack_magnet(self):
        api_urls = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "data.vidsrc.sh":
                api_urls.append(str(request.url))
                return httpx.Response(200, json={"status_code": 404})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            if request.url.path == "/series/jujutsu-kaisen-2020":
                return httpx.Response(200, text=SERIES_HTML)
            return httpx.Response(200, text=EPISODE_DEAD_SERVER_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([0, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(
                    side_effect=["episodes", "packs"])
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="jjk", year="2020"))
        self.assertTrue(api_urls)
        self.assertIn("tmdb=95479", api_urls[0])
        self.assertTrue(resolved.url.startswith("magnet:?xt=urn:btih:PACK"))
        self.assertNotIn("#watch", resolved.url)

    async def test_dead_vidsrc_server_can_opt_in_to_advertised_server(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "data.vidsrc.sh":
                return httpx.Response(200, json={"status_code": 404})
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            if request.url.path == "/series/jujutsu-kaisen-2020":
                return httpx.Response(200, text=SERIES_HTML)
            return httpx.Response(200, text=EPISODE_DEAD_SERVER_HTML)

        fuzzy_mock = MagicMock()
        fuzzy_mock.execute_async = AsyncMock(side_effect=[0, 0, 0])
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy",
                       return_value=fuzzy_mock) as fuzzy_factory, \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(
                    side_effect=["episodes", "ads"])
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="jjk", year="2020"))
        self.assertEqual("https://111movies.net/tv/95479/1/1", resolved.url)
        self.assertEqual("stream", resolved.kind)
        self.assertNotIn("#watch", resolved.url)
        server_call = next(call for call in fuzzy_factory.call_args_list
                           if call.kwargs["message"] == "Choose another server (may contain ads):")
        server_titles = [choice.name for choice in server_call.kwargs["choices"]]
        self.assertEqual(["111movies"], server_titles)
        self.assertFalse(any("Hidden test" in title for title in server_titles))

    async def test_episode_with_file_returns_standalone_magnet(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            if request.url.path == "/series/jujutsu-kaisen-2020":
                return httpx.Response(200, text=SERIES_HTML)
            return httpx.Response(200, text=EPISODE_WITH_FILE_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([0, 1, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(
                    return_value="episodes")
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="jjk", year="2020"))
        self.assertTrue(resolved.url.startswith("magnet:?xt=urn:btih:FILE"))
        self.assertEqual(["This is a series. What do you want?"],
                         [call.kwargs["message"] for call in select.call_args_list])

    async def test_episode_with_file_can_watch_in_browser(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/search":
                return httpx.Response(200, text=SEARCH_HTML)
            if request.url.path == "/series/jujutsu-kaisen-2020":
                return httpx.Response(200, text=SERIES_HTML)
            return httpx.Response(200, text=EPISODE_WITH_FILE_HTML)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch("src.providers.base.inquirer.fuzzy", return_value=fuzzy([0, 1, 0])), \
                 patch("src.providers.yts.provider.inquirer.select") as select:
                select.return_value.execute_async = AsyncMock(
                    side_effect=["episodes", "web"])
                resolved = await self.provider.resolve(
                    client, ProviderRequest(query="jjk", year="2020", download=False))
        self.assertEqual(
            "https://embed.vidsrc.si/embed/tv/95479/1/2?autoplay=1&ds_lang=en",
            resolved.url)
        self.assertEqual("stream", resolved.kind)

    def test_registry_rejects_yts_combinations(self):
        with self.assertRaises(ValueError):
            get_provider(self.config, yts=True, dubbed=True)


if __name__ == "__main__":
    unittest.main()
