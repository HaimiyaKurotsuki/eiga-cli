"""Update or verify every place that carries the eiga-cli version.

Usage:
    python scripts/bump_version.py --set 0.6.9
    python scripts/bump_version.py --check
    python scripts/bump_version.py --pin-checksum <sha256>

The release workflow calls ``--set`` after computing the next version, and CI
calls ``--check`` so a missed file fails before a release is attempted.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERSION_PATTERN = re.compile(r"\d+\.\d+\.\d+")

# Each entry is (file, search pattern, replacement template). A missing or
# duplicate match is an error: silently skipping a file would publish an
# inconsistent release.
PATTERNS = {
    "pyproject.toml": (
        r'^(\s*version\s*=\s*")[^"]+(")',
        lambda version: rf"\g<1>{version}\g<2>",
    ),
    "eiga_cli/version.py": (
        r'^(__version__\s*=\s*")[^"]+(")',
        lambda version: rf"\g<1>{version}\g<2>",
    ),
    "eiga_cli/config.py": (
        r'eiga-cli/\d+\.\d+\.\d+',
        lambda version: f"eiga-cli/{version}",
    ),
    "PKGBUILD": (
        r"^(pkgver=)\S+",
        lambda version: rf"\g<1>{version}",
    ),
    # The root package entry in the lockfile must match pyproject.toml or
    # `uv sync --frozen` rewrites it during a supposedly reproducible build.
    "uv.lock": (
        r'^name = "eiga-cli"\nversion = "[^"]+"',
        lambda version: f'name = "eiga-cli"\nversion = "{version}"',
    ),
}

PKGBUILD_CHECKSUM = r"^sha256sums=\([^\n]*\)"
CHECKSUM_PLACEHOLDER = "sha256sums=('SKIP')"

EXTRACTORS = {
    "pyproject.toml": r'^version\s*=\s*"([^"]+)"',
    "eiga_cli/version.py": r'^__version__\s*=\s*"([^"]+)"',
    "eiga_cli/config.py": r"eiga-cli/(\d+\.\d+\.\d+)",
    "PKGBUILD": r"^pkgver=(\S+)",
    "uv.lock": r'^name = "eiga-cli"\nversion = "([^"]+)"',
}


def current_versions(root: Path = ROOT) -> dict[str, str]:
    """Read the version recorded in each tracked file."""
    versions: dict[str, str] = {}
    for name, pattern in EXTRACTORS.items():
        text = (root / name).read_text(encoding="utf-8")
        match = re.search(pattern, text, re.MULTILINE)
        if match is None:
            raise SystemExit(f"Could not read version from {name}")
        versions[name] = match.group(1)
    return versions


def set_version(version: str, root: Path = ROOT) -> None:
    """Write ``version`` to every tracked file, failing on unexpected shapes."""
    if VERSION_PATTERN.fullmatch(version) is None:
        raise SystemExit(f"Invalid version: {version!r}")
    for name, (pattern, replacement) in PATTERNS.items():
        path = root / name
        text = path.read_text(encoding="utf-8")
        updated, count = re.subn(
            pattern, replacement(version), text, count=1, flags=re.MULTILINE
        )
        if count != 1:
            raise SystemExit(f"Could not update version in {name}; pattern no longer matches")
        if updated != text:
            path.write_text(updated, encoding="utf-8")

    # A bump invalidates the previous source archive hash. Reset it so a stale
    # checksum can never be published with a new version; the release job pins
    # the real hash after the tag exists.
    pkgbuild = root / "PKGBUILD"
    text = pkgbuild.read_text(encoding="utf-8")
    updated, count = re.subn(
        PKGBUILD_CHECKSUM, CHECKSUM_PLACEHOLDER, text, count=1, flags=re.MULTILINE
    )
    if count != 1:
        raise SystemExit("Could not reset sha256sums in PKGBUILD")
    if updated != text:
        pkgbuild.write_text(updated, encoding="utf-8")


def pin_checksum(checksum: str, root: Path = ROOT) -> None:
    """Write a verified release tarball hash into PKGBUILD."""
    if re.fullmatch(r"[0-9a-f]{64}", checksum) is None:
        raise SystemExit(f"Invalid SHA-256 checksum: {checksum!r}")
    pkgbuild = root / "PKGBUILD"
    text = pkgbuild.read_text(encoding="utf-8")
    updated, count = re.subn(
        PKGBUILD_CHECKSUM, f"sha256sums=('{checksum}')", text, count=1,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise SystemExit("Could not update sha256sums in PKGBUILD")
    if updated != text:
        pkgbuild.write_text(updated, encoding="utf-8")


def check_versions(root: Path = ROOT, *, quiet: bool = False) -> int:
    """Return 0 when all version locations agree, 1 otherwise."""
    versions = current_versions(root)
    if len(set(versions.values())) == 1:
        if not quiet:
            print(f"Version consistent across {len(versions)} files: "
                  f"{next(iter(versions.values()))}")
        return 0
    if not quiet:
        for name, version in versions.items():
            print(f"{name}: {version}", file=sys.stderr)
        print("Version mismatch; run scripts/bump_version.py --set VERSION", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--set", metavar="VERSION", help="write VERSION to every tracked file")
    group.add_argument("--check", action="store_true", help="verify all tracked files agree")
    group.add_argument("--pin-checksum", metavar="SHA256",
                       help="write a verified source checksum to PKGBUILD")
    args = parser.parse_args(argv)

    if args.check:
        return check_versions()
    if args.pin_checksum:
        pin_checksum(args.pin_checksum)
        return check_versions()
    set_version(args.set)
    return check_versions()


if __name__ == "__main__":
    raise SystemExit(main())
