import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from eiga_cli.selfmanage.metadata import InstallMetadata, read_metadata, write_metadata
from eiga_cli.selfmanage.paths import asset_filename, install_paths, target_suffix
from eiga_cli.selfmanage.releases import (
    compare_versions,
    is_newer,
    normalize_tag,
    parse_checksums,
    parse_version,
    select_asset,
    Release,
)
from eiga_cli.selfmanage.managers import detect_package_manager


class PathsTests(unittest.TestCase):
    def test_linux_paths(self):
        paths = install_paths("linux", "x86_64", home="/home/alice", env={})
        self.assertEqual(paths.exe, Path("/home/alice/.local/bin/eiga-cli"))
        self.assertEqual(paths.payload, Path("/home/alice/.local/share/eiga-cli/app/eiga-cli"))
        self.assertEqual(paths.metadata, Path("/home/alice/.local/share/eiga-cli/install.json"))
        self.assertEqual(paths.extensions_dir, Path("/home/alice/.local/share/eiga-cli/extensions"))
        self.assertTrue(paths.binary_supported)

    def test_linux_paths_respect_xdg_and_overrides(self):
        env = {
            "XDG_DATA_HOME": "/xdg/data",
            "XDG_CONFIG_HOME": "/xdg/config",
            "XDG_CACHE_HOME": "/xdg/cache",
            "EIGA_BIN_DIR": "/custom/bin",
        }
        paths = install_paths("linux", "aarch64", home="/home/alice", env=env)
        self.assertEqual(paths.exe, Path("/custom/bin/eiga-cli"))
        self.assertEqual(paths.root, Path("/xdg/data/eiga-cli"))
        self.assertEqual(paths.config_dir, Path("/xdg/config/eiga-cli"))
        self.assertEqual(paths.cache_dir, Path("/xdg/cache/eiga-cli"))

    def test_windows_paths(self):
        env = {"LOCALAPPDATA": "C:/Users/Alice/AppData/Local", "APPDATA": "C:/Users/Alice/AppData/Roaming"}
        paths = install_paths("windows", "x86_64", home="C:/Users/Alice", env=env)
        self.assertEqual(paths.exe, Path("C:/Users/Alice/AppData/Local/Programs/eiga-cli/eiga-cli.exe"))
        self.assertEqual(paths.metadata, Path("C:/Users/Alice/AppData/Local/Programs/eiga-cli/install.json"))
        self.assertEqual(paths.extensions_dir, Path("C:/Users/Alice/AppData/Local/eiga-cli/extensions"))
        self.assertTrue(paths.binary_supported)

    def test_macos_binary_not_supported(self):
        paths = install_paths("macos", "aarch64", home="/Users/alice", env={})
        self.assertFalse(paths.binary_supported)

    def test_asset_names(self):
        self.assertEqual(asset_filename("0.8.0", "linux", "x86_64"), "eiga-cli-0.8.0-linux-x86_64")
        self.assertEqual(asset_filename("0.8.0", "linux", "aarch64"), "eiga-cli-0.8.0-linux-aarch64")
        self.assertEqual(asset_filename("0.8.0", "windows", "x86_64"), "eiga-cli-0.8.0-windows-x86_64.exe")
        self.assertEqual(target_suffix("linux", "x86_64"), "linux-x86_64")


class MetadataTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "install.json"
            meta = InstallMetadata(
                channel="binary", version="0.8.0", tag="v0.8.0",
                source_url="https://github.com/HaimiyaKurotsuki/eiga-cli",
                app_path="/a/b", exe_path="/c/d", os="linux", arch="x86_64",
                managed_by="install.sh", installed_at="2026-12-06T00:00:00Z",
            )
            write_metadata(path, meta)
            loaded = read_metadata(path)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded.channel, "binary")
            self.assertEqual(loaded.version, "0.8.0")
            self.assertTrue(loaded.managed)

    def test_missing_returns_none(self):
        self.assertIsNone(read_metadata(Path("/nope/install.json")))

    def test_invalid_returns_none(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "install.json"
            path.write_text("{not json", encoding="utf-8")
            self.assertIsNone(read_metadata(path))


class ReleaseTests(unittest.TestCase):
    def test_parse_version(self):
        self.assertEqual(parse_version("v0.8.1"), (0, 8, 1))
        self.assertEqual(parse_version("0.8.1"), (0, 8, 1))
        self.assertIsNone(parse_version("main"))
        self.assertIsNone(parse_version("v0.8.1-rc1"))

    def test_compare_and_newer(self):
        self.assertEqual(compare_versions("0.8.1", "0.8.0"), 1)
        self.assertEqual(compare_versions("0.8.0", "0.8.0"), 0)
        self.assertEqual(compare_versions("0.7.9", "0.8.0"), -1)
        self.assertTrue(is_newer("0.8.1", "0.8.0"))
        self.assertFalse(is_newer("0.8.0", "0.8.1"))

    def test_normalize_tag(self):
        self.assertEqual(normalize_tag("0.8.0"), "v0.8.0")
        self.assertEqual(normalize_tag("v0.8.0"), "v0.8.0")

    def test_parse_checksums(self):
        text = """
        # comment
        abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789  eiga-cli-0.8.0-linux-x86_64
        00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff *eiga-cli-0.8.0-windows-x86_64.exe
        """
        checksums = parse_checksums(text)
        self.assertIn("eiga-cli-0.8.0-linux-x86_64", checksums)
        self.assertEqual(
            checksums["eiga-cli-0.8.0-windows-x86_64.exe"],
            "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff",
        )

    def test_select_asset(self):
        release = Release(tag="v0.8.0", version="0.8.0")
        name, url = select_asset(release, "linux", "x86_64")
        self.assertEqual(name, "eiga-cli-0.8.0-linux-x86_64")
        self.assertTrue(url.endswith("/v0.8.0/eiga-cli-0.8.0-linux-x86_64"))

        name, url = select_asset(release, "windows", "x86_64")
        self.assertEqual(name, "eiga-cli-0.8.0-windows-x86_64.exe")

    def test_select_asset_rejects_unsupported_os(self):
        release = Release(tag="v0.8.0", version="0.8.0")
        with self.assertRaises(Exception) as ctx:
            select_asset(release, "macos", "arm64")
        self.assertIn("source", str(ctx.exception).lower())


class ManagerDetectionTests(unittest.TestCase):
    def test_pacman_usr_bin(self):
        with mock.patch("eiga_cli.selfmanage.managers.shutil.which", return_value="/usr/bin/pacman"), \
             mock.patch("eiga_cli.selfmanage.managers.Path.is_dir", return_value=True), \
             mock.patch("eiga_cli.selfmanage.managers.Path.is_file", return_value=False):
            info = detect_package_manager(Path("/usr/bin/eiga-cli"), metadata=None, env={})
        self.assertIsNotNone(info)
        assert info is not None
        self.assertEqual(info.name, "pacman")
        self.assertIn("pacman", info.upgrade_command)

    def test_pipx_path(self):
        with mock.patch("eiga_cli.selfmanage.managers.Path.is_file", return_value=False):
            info = detect_package_manager(Path("/home/u/.local/pipx/venvs/eiga-cli/bin/eiga-cli"), metadata=None, env={})
        self.assertIsNotNone(info)
        assert info is not None
        self.assertEqual(info.name, "pipx")

    def test_uv_tool_path(self):
        with mock.patch("eiga_cli.selfmanage.managers.Path.is_file", return_value=False):
            info = detect_package_manager(Path("/home/u/.local/share/uv/tools/eiga-cli/bin/eiga-cli"), metadata=None, env={})
        self.assertIsNotNone(info)
        assert info is not None
        self.assertEqual(info.name, "uv")

    def test_managed_metadata_not_package_manager(self):
        meta = InstallMetadata(channel="binary", version="0.8.0")
        with mock.patch("eiga_cli.selfmanage.managers.Path.is_file", return_value=False):
            info = detect_package_manager(Path("/home/u/.local/bin/eiga-cli"), metadata=meta, env={})
        self.assertIsNone(info)

    def test_package_manager_metadata(self):
        meta = InstallMetadata(channel="package-manager", managed_by="pacman")
        with mock.patch("eiga_cli.selfmanage.managers.Path.is_file", return_value=False):
            info = detect_package_manager(Path("/usr/bin/eiga-cli"), metadata=meta, env={})
        self.assertIsNotNone(info)
        assert info is not None
        self.assertEqual(info.name, "pacman")


class SelfCommandTests(unittest.TestCase):
    def test_version_format_contains_version(self):
        from eiga_cli.self_cmd import format_version_line
        from eiga_cli.version import __version__
        line = format_version_line()
        self.assertIn("eiga-cli", line)
        self.assertIn(__version__, line)


if __name__ == "__main__":
    unittest.main()
