import json
import tempfile
import unittest
from pathlib import Path

from eiga_cli.extensions.loader import load_extensions
from eiga_cli.extensions.manifest import ExtensionManifest
from eiga_cli.extensions.registry import ExtensionRegistry
from eiga_cli.api.errors import ExtensionError, ManifestError


class ExtensionLoaderTests(unittest.TestCase):
    def test_loads_valid_extension(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext = root / "demo" / "eiga_ext_demo"
            ext.mkdir(parents=True)
            (root / "demo" / "eiga-extension.json").write_text(json.dumps({
                "schema_version": 1,
                "id": "demo",
                "name": "Demo",
                "version": "0.1.0",
                "api": ">=1.0,<2.0",
                "description": "Demo",
                "module": "eiga_ext_demo",
                "entrypoint": "register",
            }), encoding="utf-8")
            (ext / "__init__.py").write_text("""
from eiga_cli.api import MediaRequest, add_search_args
def configure_parser(p):
    add_search_args(p)
async def run(ctx, args):
    return MediaRequest(url='https://example.invalid/a.mp4', title='Demo')
def register(registry):
    registry.add_command(name='demo', help='Demo', configure=configure_parser, handler=run)
""", encoding="utf-8")
            result = load_extensions(root)
            self.assertEqual([e.status for e in result.extensions], ["ok"])
            self.assertIn("demo", result.registry.commands)

    def test_invalid_manifest_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            bad = root / "bad"
            bad.mkdir()
            (bad / "eiga-extension.json").write_text("{}", encoding="utf-8")
            result = load_extensions(root)
            self.assertEqual(result.extensions[0].status, "failed")
            self.assertIn("missing", result.extensions[0].error.lower())

    def test_manifest_validation_rejects_bad_id(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "eiga-extension.json").write_text(json.dumps({
                "schema_version": 1, "id": "../bad", "name": "Bad", "version": "0.1.0",
                "api": "1.0", "description": "x", "module": "x"
            }), encoding="utf-8")
            with self.assertRaises(ManifestError):
                ExtensionManifest.load(root)

    def test_api_mismatch_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ext = root / "demo" / "eiga_ext_demo"
            ext.mkdir(parents=True)
            (root / "demo" / "eiga-extension.json").write_text(json.dumps({
                "schema_version": 1,
                "id": "demo",
                "name": "Demo",
                "version": "0.1.0",
                "api": ">=2.0,<3.0",
                "description": "Demo",
                "module": "eiga_ext_demo",
                "entrypoint": "register",
            }), encoding="utf-8")
            (ext / "__init__.py").write_text("def register(registry):\n    pass\n", encoding="utf-8")
            result = load_extensions(root)
            self.assertEqual(result.extensions[0].status, "failed")
            self.assertIn("API mismatch", result.extensions[0].error)

    def test_reserved_core_command_name_is_rejected(self):
        registry = ExtensionRegistry()
        with self.assertRaises(ExtensionError):
            registry.add_command(name="extensions", help="x",
                                 configure=lambda parser: None,
                                 handler=lambda ctx, args: None)


if __name__ == "__main__":
    unittest.main()
