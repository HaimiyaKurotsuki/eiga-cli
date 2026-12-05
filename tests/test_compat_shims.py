"""Contract tests for the deprecated ``src.*`` compatibility shims.

These imports are intentionally kept for one release. Each shim must resolve
to the same object as the core package so old callers cannot drift onto a
stale copy of the implementation.
"""

import unittest

import eiga_cli
import eiga_cli.api
import eiga_cli.api.cache
import eiga_cli.config
import eiga_cli.logger
import eiga_cli.media
import eiga_cli.player
import eiga_cli.utils

import src
import src.argparser
import src.cache
import src.config
import src.logger
import src.media
import src.player
import src.providers
import src.scraper
import src.utils
import src.version


class CompatibilityShimTests(unittest.TestCase):
    def test_runtime_shims_reexport_core_objects(self):
        self.assertIs(src.media.Media, eiga_cli.media.Media)
        self.assertIs(src.player.play, eiga_cli.player.play)
        self.assertIs(src.player.build_player_argv, eiga_cli.player.build_player_argv)
        self.assertIs(src.scraper.Scraper, eiga_cli.api.Scraper)
        self.assertIs(src.scraper.Link, eiga_cli.api.Link)
        self.assertIs(src.utils.canonical_url, eiga_cli.utils.canonical_url)
        self.assertIs(src.config.Config, eiga_cli.config.Config)
        self.assertIs(src.cache.CatalogueCache, eiga_cli.api.CatalogueCache)
        self.assertIs(src.logger.Logger, eiga_cli.logger.Logger)

    def test_version_shims_match_the_core(self):
        self.assertEqual(src.API_VERSION, eiga_cli.API_VERSION)
        self.assertEqual(src.version.API_VERSION, eiga_cli.API_VERSION)
        self.assertEqual(
            src.version.EMBEDDED_PLAYER_VERSION,
            eiga_cli.EMBEDDED_PLAYER_VERSION,
        )

    def test_removed_provider_package_still_imports(self):
        self.assertEqual([], [name for name in dir(src.providers) if not name.startswith("_")])

    def test_legacy_parser_fails_with_a_migration_hint(self):
        with self.assertRaisesRegex(SystemExit, "eiga-cli <extension-command>"):
            src.argparser.ArgParse().parse()


if __name__ == "__main__":
    unittest.main()
