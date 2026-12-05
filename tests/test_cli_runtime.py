import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from eiga_cli.app import main
from support import write_demo_extension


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

if __name__ == "__main__":
    unittest.main()
