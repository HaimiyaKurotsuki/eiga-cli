import tempfile
import unittest
from unittest.mock import patch

from eiga_cli.media import Media


def options(argv: list[str]) -> dict[str, str]:
    """Collect the flag/value pairs passed to eiga-player (argv[0] is the URL)."""
    return {argv[index]: argv[index + 1] for index in range(1, len(argv) - 1, 2)}


class MediaTests(unittest.TestCase):
    def test_filename_is_sanitized_and_never_overwrites_existing(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Media("https://cdn.example/file.php?path=../../danger.mp4", "Title", directory)
            self.assertEqual("danger.mp4", first.filename)
            first.output_path.write_bytes(b"existing")
            second = Media("https://cdn.example/file.php?path=../../danger.mp4", "Title", directory)
            self.assertEqual("danger (2).mp4", second.output_path.name)

    def test_title_fallback_for_hls_and_script_urls(self):
        media = Media("https://cdn.example/stream.m3u8", "A/B: Test")
        self.assertEqual("A_B_ Test.mp4", media.filename)

    def test_percent_encoded_older_movie_filename_is_readable(self):
        media = Media("https://cdn.example/Nanban%20%282012%29.mp4?signature=abc")
        self.assertEqual("Nanban (2012).mp4", media.filename)

    def test_play_options_are_canonical_and_carry_headers_referer_and_cookies(self):
        raw = ("https://open.southbytes.xyz/files/Tamil 2026 Movies/Sshhh (2026)/"
               "Sshhh 2026 Epi 04).mp4?htag=a95b81e&etag=1796050186")
        headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://site.example/page",
                   "Cookie": "a=1, b=2"}
        with patch("eiga_cli.player.player_main", return_value=0) as player:
            media = Media(raw, "Sshhh", headers=headers)
            self.assertTrue(media.stream())
        argv = player.call_args.args[0]
        self.assertEqual(
            "https://open.southbytes.xyz/files/Tamil%202026%20Movies/Sshhh%20(2026)/"
            "Sshhh%202026%20Epi%2004).mp4?htag=a95b81e&etag=1796050186", argv[0])
        self.assertEqual({
            "--title": "Sshhh",
            "--header": "User-Agent: Mozilla/5.0",
            "--referer": "https://site.example/page",
            "--cookies": "a=1, b=2",
            "--kind": "media",
        }, options(argv))

    def test_magnet_play_streams_through_the_embedded_player(self):
        magnet = "magnet:?xt=urn:btih:ABC123&dn=Example"
        media = Media(magnet, "Example")
        self.assertTrue(media.is_magnet)
        with patch("eiga_cli.player.player_main", return_value=0) as player, \
             patch("eiga_cli.media.webbrowser.open") as browser, \
             patch("eiga_cli.media.subprocess.run") as run:
            self.assertTrue(media.process(False))
        player.assert_called_once()
        browser.assert_not_called()
        argv = player.call_args.args[0]
        self.assertEqual(magnet, argv[0])
        self.assertEqual("magnet", options(argv)["--kind"])
        run.assert_not_called()

    def test_magnet_download_goes_to_the_os_torrent_handler_without_the_player(self):
        magnet = "magnet:?xt=urn:btih:ABC123&dn=Example"
        media = Media(magnet, "Example")
        with patch("eiga_cli.player.player_main") as player, \
             patch("eiga_cli.media.webbrowser.open", return_value=True) as browser, \
             patch("eiga_cli.media.subprocess.run") as run:
            self.assertTrue(media.process(True))
        player.assert_not_called()
        browser.assert_called_once_with(magnet)
        run.assert_not_called()

    def test_magnet_download_reports_a_missing_torrent_handler(self):
        magnet = "magnet:?xt=urn:btih:ABC123&dn=Example"
        with patch("eiga_cli.player.player_main") as player, \
             patch("eiga_cli.media.webbrowser.open", return_value=False), \
             patch("eiga_cli.media.console.print") as printed:
            self.assertFalse(Media(magnet, "Example").download())
        player.assert_not_called()
        self.assertIn(magnet, [call.args[0] for call in printed.call_args_list])

    def test_stream_link_uses_stream_kind_without_tool_prompt(self):
        url = "https://embed.example/episodes/one-piece-1999-season-1-episode-24#watch"
        with patch("eiga_cli.player.player_main", return_value=0) as player, \
             patch("eiga_cli.media.console.input") as prompt, \
             patch("eiga_cli.media.subprocess.run") as run:
            self.assertTrue(Media(url, "S01E24", kind="stream").process(True))
        argv = player.call_args.args[0]
        self.assertEqual(url, argv[0])  # the #watch fragment survives
        self.assertEqual("stream", options(argv)["--kind"])
        prompt.assert_not_called()
        run.assert_not_called()

    def test_stream_fallbacks_are_canonical_deduplicated_and_forwarded(self):
        url = "https://one.example/embed#watch"
        fallbacks = ("https://two.example/embed/#watch", "https://one.example/embed",
                     "https://two.example/embed/#watch", "https://three.example/embed")
        with patch("eiga_cli.player.player_main", return_value=0) as player:
            media = Media(url, "Episode", kind="stream", fallbacks=fallbacks)
            self.assertTrue(media.process(False))
        self.assertEqual(("https://two.example/embed/#watch",
                          "https://three.example/embed"), media.fallbacks)
        argv = player.call_args.args[0]
        self.assertEqual(["https://two.example/embed/#watch",
                          "https://three.example/embed"],
                         [argv[index + 1] for index, item in enumerate(argv)
                          if item == "--fallback"])

    def test_ordinary_stream_link_drops_watch_fragment(self):
        url = "https://embed.example/episodes/one-piece-1999-season-1-episode-24#watch"
        self.assertEqual(
            "https://embed.example/episodes/one-piece-1999-season-1-episode-24",
            Media(url, "S01E24").url)

    def test_player_failure_returns_false(self):
        with patch("eiga_cli.player.player_main", return_value=1), \
             patch("eiga_cli.player.console.print"):
            self.assertFalse(Media("https://cdn.example/movie.mp4", "Movie").stream())

    def test_download_still_uses_external_yt_dlp_for_media_files(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("eiga_cli.media.console.input", return_value="1"), \
                 patch("eiga_cli.media.console.print"), \
                 patch("eiga_cli.media.shutil.which", return_value="/usr/bin/yt-dlp"), \
                 patch("eiga_cli.media.subprocess.run") as run:
                media = Media("https://cdn.example/movie.mp4", "Movie", directory)
                self.assertTrue(media.download())
        argv = run.call_args.args[0]
        self.assertEqual("yt-dlp", argv[0])
        self.assertEqual("https://cdn.example/movie.mp4", argv[1])
        self.assertEqual(str(media.output_path), argv[argv.index("-o") + 1])


if __name__ == "__main__":
    unittest.main()
