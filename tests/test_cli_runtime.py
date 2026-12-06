import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from eiga_cli.app import main
from eiga_cli.cli import _extract_globals
from support import write_demo_extension


class GlobalParsingTests(unittest.TestCase):
    def test_self_update_version_flag_is_not_global(self):
        globals_, rest = _extract_globals(["self", "update", "--version", "0.8.2"])
        self.assertFalse(globals_.show_version)
        self.assertEqual(rest, ["self", "update", "--version", "0.8.2"])

    def test_self_update_tag_flag_is_not_global(self):
        globals_, rest = _extract_globals(["self", "check-update", "--tag", "v0.8.2"])
        self.assertFalse(globals_.show_version)
        self.assertEqual(rest, ["self", "check-update", "--tag", "v0.8.2"])

    def test_global_version_flag_still_works(self):
        globals_, rest = _extract_globals(["--version"])
        self.assertTrue(globals_.show_version)
        self.assertEqual(rest, [])

    def test_global_flags_before_self_are_still_extracted(self):
        globals_, rest = _extract_globals(["--log-level", "debug", "self", "info"])
        self.assertEqual(globals_.log_level, "debug")
        self.assertEqual(rest, ["self", "info"])

    def test_self_dispatch_forwards_version_flag(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(root / "missing")}), encoding="utf-8")
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.self_cmd.cli_main", return_value=0) as self_cli:
                code = main(["self", "update", "--version", "0.8.2"])
        self.assertEqual(0, code)
        self_cli.assert_called_once_with(["update", "--version", "0.8.2"])


class CliRuntimeTests(unittest.TestCase):
    def test_help_works_with_no_extensions(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(root / "missing")}), encoding="utf-8")
            out = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 redirect_stdout(out):
                code = main(["--help"])
            self.assertEqual(0, code)
            text = out.getvalue()
            self.assertIn("eiga-cli", text)
            self.assertIn("--list-extensions", text)

    def test_list_extensions_loads_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_demo_extension(ext_root)
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(ext_root)}), encoding="utf-8")
            out = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 redirect_stdout(out):
                code = main(["--list-extensions"])
            self.assertEqual(0, code)
            self.assertIn("demo", out.getvalue())

    def test_command_dispatch_calls_media_process(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_demo_extension(ext_root, referer="https://example.invalid/")
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(ext_root)}), encoding="utf-8")
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls:
                media_cls.return_value.process.return_value = True
                media_cls._safe_name.side_effect = lambda v: v
                media_cls._available_path.side_effect = lambda p: p
                code = main(["demo", "-s", "hello"])
            self.assertEqual(0, code)
            media_cls.assert_called_once()
            media_cls.return_value.process.assert_called_once_with(True)

    def test_print_url_prints_resolved_url_and_skips_action(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext_root = root / "exts"
            write_demo_extension(ext_root, referer="https://example.invalid/")
            cfg = root / "config.json"
            cfg.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(ext_root)}), encoding="utf-8")
            out = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=cfg), \
                 patch("eiga_cli.config._default_cache_dir", return_value=root / "cache"), \
                 patch("eiga_cli.app.Media") as media_cls, \
                 redirect_stdout(out):
                media_cls.return_value.process.return_value = True
                media_cls.return_value.url = "https://example.invalid/video.mp4"
                media_cls._safe_name.side_effect = lambda v: v
                media_cls._available_path.side_effect = lambda p: p
                code = main(["--print-url", "demo", "-s", "hello"])
            self.assertEqual(0, code)
            media_cls.return_value.process.assert_not_called()
            self.assertIn("https://example.invalid/video.mp4", out.getvalue())

if __name__ == "__main__":
    unittest.main()
