"""Offline tests for the built-in extension installer."""

import io
import itertools
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from eiga_cli.api.errors import ExtensionError
from eiga_cli.app import main
from eiga_cli.extensions.loader import load_extensions
from eiga_cli.extensions.manager import install, list_extensions, remove, update

_COUNTER = itertools.count()


def _write_extension(root: Path, ext_id: str = "demo", *, version: str = "0.1.0",
                     api: str = ">=1.0,<2.0", extra: dict | None = None) -> Path:
    module = f"eiga_ext_{ext_id}_{next(_COUNTER)}"
    extension = root / ext_id
    module_dir = extension / module
    module_dir.mkdir(parents=True)
    manifest = {
        "schema_version": 1,
        "id": ext_id,
        "name": ext_id.title(),
        "version": version,
        "api": api,
        "description": f"{ext_id} test extension",
        "module": module,
    }
    manifest.update(extra or {})
    (extension / "eiga-extension.json").write_text(json.dumps(manifest), encoding="utf-8")
    (module_dir / "__init__.py").write_text(
        "from eiga_cli.api import MediaRequest\n"
        "async def run(ctx, args):\n"
        f"    return MediaRequest(url='https://example.invalid/{ext_id}.mp4', title='{ext_id}')\n"
        "def configure(parser):\n"
        "    pass\n"
        "def register(registry):\n"
        f"    registry.add_command(name='{ext_id}', help='{ext_id}', configure=configure, handler=run)\n",
        encoding="utf-8",
    )
    return extension


def _set_manifest(extension: Path, **changes) -> None:
    path = extension / "eiga-extension.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(changes)
    path.write_text(json.dumps(data), encoding="utf-8")


class ExtensionInstallTests(unittest.TestCase):
    def test_install_local_directory_is_discoverable(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = _write_extension(base / "source")
            target = base / "installed"
            records = install(str(source), target)
            self.assertEqual(["installed"], [record.status for record in records])
            self.assertTrue((target / "demo" / "eiga-extension.json").is_file())
            result = load_extensions(target)
            self.assertEqual(["ok"], [extension.status for extension in result.extensions])
            self.assertIn("demo", result.registry.commands)

    def test_install_all_or_only_selected_ids(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = base / "source"
            _write_extension(source, "alpha")
            _write_extension(source, "beta")
            all_target = base / "all"
            install(str(source), all_target)
            self.assertTrue((all_target / "alpha").is_dir())
            self.assertTrue((all_target / "beta").is_dir())

            one_target = base / "one"
            install(str(source), one_target, ids=["alpha"])
            self.assertTrue((one_target / "alpha").is_dir())
            self.assertFalse((one_target / "beta").exists())

    def test_install_rejects_incompatible_api(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = _write_extension(base / "source", api=">=2.0,<3.0")
            target = base / "installed"
            with self.assertRaises(ExtensionError) as caught:
                install(str(source), target)
            self.assertIn("API", str(caught.exception))
            self.assertFalse((target / "demo").exists())

    def test_install_rejects_invalid_manifest_without_partial_copy(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = base / "source"
            _write_extension(source, "good")
            broken = source / "broken"
            broken.mkdir()
            (broken / "eiga-extension.json").write_text("{}", encoding="utf-8")
            target = base / "installed"
            with self.assertRaises(ExtensionError) as caught:
                install(str(source), target)
            self.assertIn("manifest", str(caught.exception).lower())
            self.assertFalse((target / "good").exists())

    def test_install_requires_force_to_replace(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = _write_extension(base / "source")
            target = base / "installed"
            install(str(source), target)
            _set_manifest(source, version="0.2.0")
            with self.assertRaises(ExtensionError) as caught:
                install(str(source), target)
            self.assertIn("force", str(caught.exception).lower())
            records = install(str(source), target, force=True)
            self.assertEqual("updated", records[0].status)
            listed = {record.id: record for record in list_extensions(target)}
            self.assertEqual("0.2.0", listed["demo"].version)

    def test_update_refreshes_from_recorded_local_source(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = _write_extension(base / "source")
            target = base / "installed"
            install(str(source), target)
            _set_manifest(source, version="0.3.0")
            records = update(target, "demo")
            self.assertEqual("0.3.0", records[0].version)
            self.assertEqual("updated", records[0].status)
            self.assertEqual("0.3.0", list_extensions(target)[0].version)

    def test_update_requires_a_selection(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "installed"
            with self.assertRaises(ExtensionError):
                update(target)

    def test_remove_deletes_only_requested_extension(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = base / "source"
            _write_extension(source, "alpha")
            _write_extension(source, "beta")
            target = base / "installed"
            install(str(source), target)
            self.assertEqual("alpha", remove(target, "alpha"))
            self.assertFalse((target / "alpha").exists())
            self.assertTrue((target / "beta").is_dir())
            self.assertEqual(["beta"], [record.id for record in list_extensions(target)])

    def test_remove_rejects_path_traversal_and_unknown_ids(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "installed"
            target.mkdir()
            with self.assertRaises(ExtensionError):
                remove(target, "../escape")
            with self.assertRaises(ExtensionError):
                remove(target, "missing")


class ExtensionListTests(unittest.TestCase):
    def test_list_reports_manual_invalid_mismatch_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            target = base / "installed"
            _write_extension(target, "manual")
            broken = target / "broken"
            broken.mkdir()
            (broken / "eiga-extension.json").write_text("{}", encoding="utf-8")
            source = _write_extension(base / "source", "old")
            install(str(source), target)
            shutil.rmtree(target / "old")

            source_mismatch = _write_extension(base / "other", "future", api=">=2.0,<3.0")
            shutil.copytree(source_mismatch, target / "future")

            records = {record.id: record for record in list_extensions(target)}
            self.assertEqual("ok", records["manual"].status)
            self.assertEqual("", records["manual"].source)
            self.assertEqual("invalid", records["broken"].status)
            self.assertEqual("api-mismatch", records["future"].status)
            self.assertIn("API", records["future"].error)
            self.assertEqual("missing", records["old"].status)

    def test_list_without_directory_is_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual([], list_extensions(Path(d) / "absent"))


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class GitInstallTests(unittest.TestCase):
    @staticmethod
    def _git(repo: Path, *args: str) -> None:
        subprocess.run(
            ["git", "-C", str(repo), "-c", "user.name=Test",
             "-c", "user.email=test@example.invalid", *args],
            check=True, capture_output=True, text=True,
        )

    def test_install_and_update_from_git_repository(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            repo = base / "repo"
            repo.mkdir()
            _write_extension(repo)
            self._git(repo, "init", "-q")
            self._git(repo, "add", ".")
            self._git(repo, "commit", "-qm", "initial")

            target = base / "installed"
            records = install(repo.as_uri(), target)
            self.assertEqual("git", records[0].source_type)
            self.assertTrue((target / "demo" / "eiga-extension.json").is_file())

            _set_manifest(repo / "demo", version="0.2.0")
            self._git(repo, "add", ".")
            self._git(repo, "commit", "-qm", "bump")
            records = update(target, "demo")
            self.assertEqual("0.2.0", records[0].version)


class ExtensionCliTests(unittest.TestCase):
    def test_cli_install_list_and_remove(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            source = _write_extension(base / "source")
            target = base / "installed"
            config = base / "config.json"
            config.write_text(json.dumps({"schema_version": 2, "extensions_dir": str(target)}),
                              encoding="utf-8")
            output = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=config), \
                    patch("eiga_cli.config._default_cache_dir", return_value=base / "cache"), \
                    redirect_stdout(output):
                code = main(["extensions", "install", str(source),
                             "--extensions-dir", str(target)])
                self.assertEqual(0, code)
                self.assertIn("Installed demo", output.getvalue())

                output.seek(0)
                output.truncate(0)
                code = main(["--extensions-dir", str(target), "--list-extensions"])
                self.assertEqual(0, code)
                self.assertIn("demo", output.getvalue())

                output.seek(0)
                output.truncate(0)
                code = main(["--extensions-dir", str(target), "extensions", "list"])
                self.assertEqual(0, code)
                self.assertIn("demo", output.getvalue())

                output.seek(0)
                output.truncate(0)
                code = main(["--extensions-dir", str(target), "extensions", "remove", "demo"])
                self.assertEqual(0, code)
                self.assertIn("Removed demo", output.getvalue())
            self.assertFalse((target / "demo").exists())

    def test_cli_install_error_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            config = base / "config.json"
            config.write_text(json.dumps({"schema_version": 2}), encoding="utf-8")
            output = io.StringIO()
            with patch("eiga_cli.config._default_config_path", return_value=config), \
                    patch("eiga_cli.config._default_cache_dir", return_value=base / "cache"), \
                    redirect_stdout(output):
                code = main(["extensions", "install", str(base / "missing"),
                             "--extensions-dir", str(base / "installed")])
            self.assertEqual(1, code)
            self.assertIn("not found", output.getvalue())


if __name__ == "__main__":
    unittest.main()
