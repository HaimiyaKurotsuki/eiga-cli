import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from main import main
from src.argparser import ArgParse
from src.config import Config
from src.providers import ProviderRequest, ResolvedLink


class RunTests(unittest.IsolatedAsyncioTestCase):
    async def test_run_passes_selected_provider_result_to_media_layer(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config(Path(directory) / "missing", Path(directory) / "cache")
            with patch("sys.argv", ["eiga-cli", "--tamil", "--dubbed", "-s", "leo", "-y", "2023"]):
                args = ArgParse().parse()
            provider = AsyncMock()
            provider.resolve.return_value = ResolvedLink(
                "https://cdn.example/movie.mp4", "Leo", "https://site.example/page")
            with patch("main.get_provider", return_value=provider) as get_provider, \
                 patch("main.Media") as media_class:
                media_class.return_value.process.return_value = True
                from main import run
                self.assertEqual(0, await run(args, config))

        get_provider.assert_called_once_with(config, dubbed=True, english=False, yts=False)
        provider.resolve.assert_awaited_once()
        client, request = provider.resolve.await_args.args
        self.assertIsNotNone(client)
        self.assertEqual(ProviderRequest("leo", "2023", False), request)
        media_class.assert_called_once()
        self.assertEqual("https://cdn.example/movie.mp4", media_class.call_args.args[0])
        self.assertEqual("Leo", media_class.call_args.args[1])
        self.assertEqual("https://site.example/page", media_class.call_args.args[3]["Referer"])

    async def test_run_passes_stream_fallbacks_to_media_layer(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config(Path(directory) / "missing", Path(directory) / "cache")
            with patch("sys.argv", ["eiga-cli", "--yts", "-s", "jjk"]):
                args = ArgParse().parse()
            provider = AsyncMock()
            provider.resolve.return_value = ResolvedLink(
                "https://one.example/embed", "Episode", "https://site.example/page",
                "stream", ("https://two.example/embed",))
            with patch("main.get_provider", return_value=provider), \
                 patch("main.Media") as media_class:
                media_class.return_value.process.return_value = True
                from main import run
                self.assertEqual(0, await run(args, config))
        self.assertEqual("stream", media_class.call_args.kwargs["kind"])
        self.assertEqual(("https://two.example/embed",),
                         media_class.call_args.kwargs["fallbacks"])

    async def test_run_passes_play_intent_to_provider_request(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config(Path(directory) / "missing", Path(directory) / "cache")
            with patch("sys.argv", ["eiga-cli", "--yts", "-s", "jjk", "--play"]):
                args = ArgParse().parse()
            provider = AsyncMock()
            provider.resolve.return_value = ResolvedLink(
                "https://site.example/embed", "Episode", "https://site.example/page")
            with patch("main.get_provider", return_value=provider), \
                 patch("main.Media") as media_class:
                media_class.return_value.process.return_value = True
                from main import run
                self.assertEqual(0, await run(args, config))
        client, request = provider.resolve.await_args.args
        self.assertFalse(request.download)
        media_class.return_value.process.assert_called_once_with(False)

    async def test_run_passes_english_flag_to_provider_and_request(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config(Path(directory) / "missing", Path(directory) / "cache")
            with patch("sys.argv", ["eiga-cli", "--english", "-s", "avatar", "-y", "2009"]):
                args = ArgParse().parse()
            provider = AsyncMock()
            provider.resolve.return_value = ResolvedLink(
                "https://cdn.example/avatar.mp4", "Avatar (2009)", "https://site.example/page")
            with patch("main.get_provider", return_value=provider) as get_provider, \
                 patch("main.Media") as media_class:
                media_class.return_value.process.return_value = True
                from main import run
                self.assertEqual(0, await run(args, config))

        get_provider.assert_called_once_with(config, dubbed=False, english=True, yts=False)
        client, request = provider.resolve.await_args.args
        self.assertIsNotNone(client)
        self.assertEqual(ProviderRequest("avatar", "2009", False, True), request)


class MainDispatchTests(unittest.TestCase):
    def test_yt_dlp_flag_is_dispatched_before_cli_parsing(self):
        argv = ["eiga-cli", "--_yt-dlp", "--version"]
        with patch("sys.argv", argv), \
             patch("src.player.player_main", return_value=0) as player, \
             patch("main.Config") as config_class, \
             patch("main.ArgParse") as parser_class:
            self.assertEqual(0, main())
        player.assert_called_once_with(argv[1:])
        config_class.assert_not_called()
        parser_class.assert_not_called()

    def test_play_flag_is_dispatched_for_detached_child(self):
        argv = ["eiga-cli", "--_play"]
        with patch("sys.argv", argv), \
             patch("src.player.player_main", return_value=0) as player, \
             patch("main.Config") as config_class, \
             patch("main.ArgParse") as parser_class:
            self.assertEqual(0, main())
        player.assert_called_once_with(["--_play"])
        config_class.assert_not_called()
        parser_class.assert_not_called()


if __name__ == "__main__":
    unittest.main()
