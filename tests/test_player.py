import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import eiga_player

from eiga_cli.player import (
    EMBEDDED_PLAYER_VERSION,
    browser_only_target,
    build_player_argv,
    play,
)


class PlayerBridgeTests(unittest.TestCase):
    def test_argv_maps_kind_referer_cookies_and_headers(self):
        argv = build_player_argv(
            "https://cdn.example/movie.mp4", "Movie",
            {"User-Agent": "Agent/1", "Referer": "https://site.example/page",
             "Cookie": "a=1", "X-Bad": "line\r\ninjected", 42: "ignored"},
            "media",
        )
        self.assertEqual([
            "https://cdn.example/movie.mp4",
            "--title", "Movie",
            "--header", "User-Agent: Agent/1",
            "--referer", "https://site.example/page",
            "--cookies", "a=1",
            "--kind", "media",
        ], argv)

    def test_argv_defaults_to_media_kind_and_movie_title(self):
        self.assertEqual(["https://cdn.example/f.mp4", "--title", "Movie",
                          "--kind", "media"],
                         build_player_argv("https://cdn.example/f.mp4"))

    def test_argv_keeps_the_players_default_detached_playback(self):
        argv = build_player_argv("https://cdn.example/f.mp4")
        self.assertNotIn("--no-detach", argv)
        self.assertNotIn("--detach", argv)

    def test_argv_passes_fallback_candidates_in_order(self):
        argv = build_player_argv(
            "https://one.example/embed", "Episode", kind="stream",
            fallbacks=("https://two.example/embed", "https://three.example/embed"))
        self.assertEqual([
            "https://one.example/embed", "--title", "Episode",
            "--kind", "stream",
            "--fallback", "https://two.example/embed",
            "--fallback", "https://three.example/embed",
        ], argv)

    def test_installed_player_accepts_generated_fallback_argv(self):
        from eiga_player.cli import build_request

        argv = build_player_argv(
            "https://one.example/embed", "Episode", kind="stream",
            fallbacks=("https://two.example/embed",))
        request = build_request(argv)
        self.assertEqual("https://one.example/embed", request.url)
        self.assertEqual(("https://two.example/embed",), request.fallbacks)
        self.assertEqual("stream", request.kind)

    def test_play_forwards_fallback_candidates(self):
        with patch.dict(os.environ, {}, clear=True), \
             patch("eiga_cli.player.player_webview_available", return_value=True), \
             patch("eiga_cli.player.player_main", return_value=0) as player:
            self.assertTrue(play("https://one.example/embed", "Episode",
                                 kind="stream",
                                 fallbacks=("https://two.example/embed",)))
        self.assertIn("--fallback", player.call_args.args[0])

    def test_browser_only_target_detects_aarch64_and_termux(self):
        with patch("eiga_cli.player.platform.system", return_value="Linux"), \
             patch("eiga_cli.player.platform.machine", return_value="aarch64"), \
             patch.dict(os.environ, {}, clear=True):
            self.assertTrue(browser_only_target())
        with patch("eiga_cli.player.platform.system", return_value="Linux"), \
             patch("eiga_cli.player.platform.machine", return_value="x86_64"), \
             patch.dict(os.environ, {"PREFIX": "/data/data/com.termux/files/usr"}, clear=True):
            self.assertTrue(browser_only_target())
        with patch("eiga_cli.player.platform.system", return_value="Linux"), \
             patch("eiga_cli.player.platform.machine", return_value="x86_64"), \
             patch("eiga_cli.player.player_webview_available", return_value=True), \
             patch.dict(os.environ, {}, clear=True):
            self.assertFalse(browser_only_target())

    def test_browser_only_target_when_linux_native_backend_is_unusable(self):
        with patch("eiga_cli.player.platform.system", return_value="Linux"), \
             patch("eiga_cli.player.platform.machine", return_value="x86_64"), \
             patch("eiga_cli.player.player_webview_available", return_value=False), \
             patch.dict(os.environ, {}, clear=True):
            self.assertTrue(browser_only_target())

    def test_play_forces_browser_only_mode_on_aarch64(self):
        with patch("eiga_cli.player.platform.system", return_value="Linux"), \
             patch("eiga_cli.player.platform.machine", return_value="aarch64"), \
             patch.dict(os.environ, {}, clear=True), \
             patch("eiga_cli.player.player_main", return_value=0) as player:
            self.assertTrue(play("https://cdn.example/f.mp4", "Movie"))
            self.assertEqual("1", os.environ["EIGA_NO_WEBVIEW"])
        argv = player.call_args.args[0]
        self.assertEqual("https://cdn.example/f.mp4", argv[0])
        self.assertEqual("media", argv[-1])
        with patch("eiga_cli.player.platform.system", return_value="Linux"), \
             patch("eiga_cli.player.platform.machine", return_value="aarch64"), \
             patch.dict(os.environ, {"EIGA_NO_WEBVIEW": "0"}, clear=True), \
             patch("eiga_cli.player.player_main", return_value=0):
            self.assertTrue(play("https://cdn.example/f.mp4", "Movie"))
            self.assertEqual("1", os.environ["EIGA_NO_WEBVIEW"])

    def test_play_forces_browser_only_mode_without_native_backend(self):
        with patch("eiga_cli.player.platform.system", return_value="Linux"), \
             patch("eiga_cli.player.platform.machine", return_value="x86_64"), \
             patch("eiga_cli.player.player_webview_available", return_value=False), \
             patch.dict(os.environ, {}, clear=True), \
             patch("eiga_cli.player.player_main", return_value=0):
            self.assertTrue(play("https://cdn.example/f.mp4", "Movie"))
            self.assertEqual("1", os.environ["EIGA_NO_WEBVIEW"])

    def test_play_maps_every_player_exit_status(self):
        url = "https://cdn.example/f.mp4"
        for status, expected in ((0, True), (1, False), (2, False), (130, False)):
            with self.subTest(status=status), \
                 patch.dict(os.environ, {}, clear=True), \
                 patch("eiga_cli.player.player_webview_available", return_value=True), \
                 patch("eiga_cli.player.player_main", return_value=status), \
                 patch("eiga_cli.player.console.print") as printed:
                self.assertEqual(expected, play(url, "Movie"))
            if status == 0:
                printed.assert_not_called()
            else:
                printed.assert_called()

    def test_backend_check_uses_webkit2_typelibs(self):
        from eiga_player import webview_player

        def require_version(name, version=None):
            return None

        gi = SimpleNamespace(require_version=MagicMock(side_effect=require_version))
        with patch.object(webview_player.sys, "platform", "linux"), \
             patch.object(webview_player.importlib.util, "find_spec", return_value=object()), \
             patch.dict(sys.modules, {"gi": gi, "webview": SimpleNamespace()}):
            self.assertTrue(webview_player._native_backend_available())
        calls = gi.require_version.call_args_list
        self.assertIn(call("Gtk", "3.0"), calls)
        self.assertIn(call("Gdk", "3.0"), calls)
        self.assertIn(call("WebKit2", "4.1"), calls)
        self.assertIn(call("Soup", "3.0"), calls)

    def test_player_version_comes_from_installed_package(self):
        self.assertEqual(eiga_player.__version__, EMBEDDED_PLAYER_VERSION)

    def test_player_is_loaded_from_installed_package(self):
        player_path = Path(eiga_player.__file__).resolve()
        self.assertNotIn("src/eiga_player", player_path.as_posix())
        vendored = Path(__file__).resolve().parents[1] / "src" / "eiga_player"
        self.assertFalse(vendored.exists())


if __name__ == "__main__":
    unittest.main()
