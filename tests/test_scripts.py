"""Offline tests for the release helper scripts."""

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from scripts import bump_version, install_build_deps, release_version

try:
    from scripts import check_bundle
except Exception:  # PyInstaller is only required for release builds
    check_bundle = None


SAMPLE_FILES = {
    "pyproject.toml": '[project]\nversion = "1.2.3"\n',
    "eiga_cli/version.py": '__version__ = "1.2.3"\n',
    "eiga_cli/config.py": 'USER_AGENT = "eiga-cli/1.2.3"\n',
    "PKGBUILD": "pkgver=1.2.3\nsha256sums=('SKIP')\n",
    "uv.lock": '[[package]]\nname = "eiga-cli"\nversion = "1.2.3"\n',
}

DEPS_PROJECT = '[project]\ndependencies = ["beautifulsoup4", "eiga-player==0.2.4", "httpx"]\n'


def _write_samples(root: Path) -> None:
    for name, text in SAMPLE_FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _module_names(text: str, start: str) -> set[str]:
    block = re.search(rf"{start}\s*=\s*[(\[](.*?)[)\]]", text, re.S)
    if block is None:
        raise AssertionError(f"missing {start} list")
    return set(re.findall(r"['\"](eiga_player[\w.]*)['\"]", block.group(1)))


class BumpVersionTests(unittest.TestCase):
    def test_repository_versions_agree(self):
        self.assertEqual(bump_version.check_versions(bump_version.ROOT), 0)

    def test_set_updates_every_tracked_file(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            _write_samples(root)
            bump_version.set_version("2.0.0", root)
            self.assertEqual(bump_version.check_versions(root, quiet=True), 0)
            self.assertIn('version = "2.0.0"', (root / "pyproject.toml").read_text())
            self.assertIn('__version__ = "2.0.0"', (root / "eiga_cli/version.py").read_text())
            self.assertIn("eiga-cli/2.0.0", (root / "eiga_cli/config.py").read_text())
            self.assertIn("pkgver=2.0.0", (root / "PKGBUILD").read_text())
            self.assertIn('version = "2.0.0"', (root / "uv.lock").read_text())

    def test_check_rejects_drift(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            _write_samples(root)
            lock = root / "uv.lock"
            lock.write_text(lock.read_text().replace("1.2.3", "1.2.4"), encoding="utf-8")
            self.assertEqual(bump_version.check_versions(root, quiet=True), 1)

    def test_check_rejects_invalid_version(self):
        with TemporaryDirectory() as directory:
            with self.assertRaises(SystemExit):
                bump_version.set_version("latest", Path(directory))

    def test_set_resets_stale_source_checksum(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            _write_samples(root)
            pkgbuild = root / "PKGBUILD"
            pkgbuild.write_text(pkgbuild.read_text().replace("SKIP", "a" * 64),
                                encoding="utf-8")
            bump_version.set_version("2.0.0", root)
            self.assertIn("sha256sums=('SKIP')", pkgbuild.read_text())

    def test_pin_checksum(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            _write_samples(root)
            checksum = "b" * 64
            bump_version.pin_checksum(checksum, root)
            self.assertIn(f"sha256sums=('{checksum}')", (root / "PKGBUILD").read_text())
            with self.assertRaises(SystemExit):
                bump_version.pin_checksum("not-a-hash", root)


class BundleGuardContractTests(unittest.TestCase):
    def test_spec_and_guard_share_the_same_player_modules(self):
        spec = (bump_version.ROOT / "eiga-cli.spec").read_text(encoding="utf-8")
        guard = (bump_version.ROOT / "scripts/check_bundle.py").read_text(encoding="utf-8")
        self.assertEqual(_module_names(spec, "player_modules"),
                         _module_names(guard, "PLAYER_MODULES"))


@unittest.skipIf(check_bundle is None, "PyInstaller is not installed")
class BundleGuardTests(unittest.TestCase):
    @staticmethod
    def _archive(target: str, *, missing: tuple[str, ...] = (), upx: bool = False):
        names = {"hls.min.js", "libtorrent/libtorrent.so"}
        if target == "windows-x86_64":
            names |= {"libssl-3.dll", "libcrypto-3.dll", "python313.dll"}
        else:
            names |= {"libssl.so.3", "libcrypto.so.3"}
        names -= set(missing)

        class FakePyz:
            toc = set(check_bundle.PLAYER_MODULES) - set(missing)

        class FakeArchive:
            toc = names

            def open_embedded_archive(self, name):
                return FakePyz()

            def extract(self, name):
                return b"UPX!" + b"0" * 128 if upx else b"MZ" + b"0" * 128

        return FakeArchive()

    def _run_guard(self, target: str, *, missing=(), upx=False):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "binary"
            path.touch()
            archive = self._archive(target, missing=missing, upx=upx)
            with mock.patch.object(check_bundle, "CArchiveReader", lambda _: archive):
                return check_bundle.main(["check_bundle.py", str(path), target])

    def test_all_targets_pass_with_expected_contents(self):
        for target in sorted(check_bundle.TARGETS):
            with self.subTest(target=target):
                self.assertEqual(self._run_guard(target), 0)

    def test_missing_asset_module_or_engine_fails(self):
        for missing in (("hls.min.js",), (check_bundle.PLAYER_MODULES[0],),
                        ("libtorrent/libtorrent.so",)):
            with self.subTest(missing=missing):
                with self.assertRaises(SystemExit):
                    self._run_guard("linux-x86_64", missing=missing)

    def test_windows_upx_python_dll_fails(self):
        with self.assertRaises(SystemExit):
            self._run_guard("windows-x86_64", upx=True)

    def test_unknown_target_fails(self):
        with self.assertRaises(SystemExit):
            self._run_guard("termux-aarch64")


@unittest.skipIf(sys.version_info < (3, 11), "tomllib is required for these tests")
class InstallBuildDepsTests(unittest.TestCase):
    @staticmethod
    def _project(root: Path, text: str = DEPS_PROJECT) -> None:
        (root / "pyproject.toml").write_text(text, encoding="utf-8")

    def _run(self, root: Path, *, termux: bool = False):
        commands = []

        def fake_run(command, **_):
            commands.append(command)
            return mock.Mock()

        environment = {"PREFIX": "/data/data/com.termux"} if termux else {}
        with mock.patch.object(install_build_deps.subprocess, "run", fake_run), \
                mock.patch.object(install_build_deps, "requires",
                                  return_value=["libtorrent==2.0.14"]), \
                mock.patch("pathlib.Path.exists", return_value=False), \
                mock.patch.dict(os.environ, environment, clear=True):
            install_build_deps.main(root)
        return commands

    def test_non_termux_installs_player_and_libtorrent(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self._project(root)
            commands = self._run(root)
            self.assertFalse(any("eiga-player" in command for command in commands[0]))
            self.assertIn("--no-deps", commands[1])
            self.assertIn("eiga-player==0.2.4", commands[1])
            self.assertIn("libtorrent==2.0.14", commands[2])
            self.assertEqual(commands[-1][-1], ".")

    def test_termux_skips_libtorrent_and_relaxes_python_pin(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self._project(root)
            commands = self._run(root, termux=True)
            self.assertFalse(any("libtorrent" in command for command in commands))
            self.assertIn("--ignore-requires-python", commands[1])
            self.assertIn("--ignore-requires-python", commands[-1])

    def test_missing_player_requirement_fails(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self._project(root, '[project]\ndependencies = ["httpx"]\n')
            with self.assertRaises(SystemExit):
                self._run(root)


if __name__ == "__main__":
    unittest.main()

class ReleaseVersionTests(unittest.TestCase):
    def test_resolve_patch_bump(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            _write_samples(root)
            (root / "scripts").mkdir()
            (root / "scripts/bump_version.py").write_text(
                Path(bump_version.__file__).read_text(encoding="utf-8"), encoding="utf-8"
            )
            real_run = subprocess.run

            def run_side_effect(cmd, **kw):
                if isinstance(cmd, list) and cmd[:3] == ["git", "ls-remote", "--tags"]:
                    return subprocess.CompletedProcess(cmd, 0, "", "")
                if isinstance(cmd, list) and cmd[:3] == ["git", "log", "-1"]:
                    return subprocess.CompletedProcess(cmd, 0, "fix: thing\n", "")
                return real_run(cmd, **kw)

            with mock.patch("scripts.release_version.subprocess.run", side_effect=run_side_effect):
                result = release_version.resolve_release(root, release_tag="", bump_commit_message="fix: thing")

            self.assertEqual(result["version"], "1.2.4")
            self.assertEqual(result["tag"], "v1.2.4")
            self.assertEqual(result["bump"], "patch")
            self.assertEqual(result["resume"], "false")
            self.assertIn('version = "1.2.4"', (root / "pyproject.toml").read_text(encoding="utf-8"))

    def test_resume_requires_matching_version(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            _write_samples(root)
            (root / "scripts").mkdir()
            (root / "scripts/bump_version.py").write_text(
                Path(bump_version.__file__).read_text(encoding="utf-8"), encoding="utf-8"
            )
            with self.assertRaises(SystemExit):
                release_version.resolve_release(root, release_tag="v9.9.9")
