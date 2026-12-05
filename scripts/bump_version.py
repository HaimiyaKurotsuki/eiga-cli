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

PKGBUILD_CHECKSUMS = {
    "sha256sums": r"^sha256sums=\([^\n]*\)",
    "sha256sums_x86_64": r"^sha256sums_x86_64=\([^\n]*\)",
    "sha256sums_aarch64": r"^sha256sums_aarch64=\([^\n]*\)",
}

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


def _reset_pkgbuild_checksums(text: str) -> str:
    """Reset every sha256sums* line in PKGBUILD to SKIP."""
    updated = text
    replaced = 0
    for name, pattern in PKGBUILD_CHECKSUMS.items():
        updated, count = re.subn(
            pattern, f"{name}=('SKIP')", updated, count=1, flags=re.MULTILINE
        )
        replaced += count
    if replaced == 0:
        raise SystemExit("Could not reset sha256sums in PKGBUILD")
    return updated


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

    # A bump invalidates previous release checksums. Reset them so stale values
    # can never be published with a new version; the release job pins the real
    # hashes after the tag exists.
    pkgbuild = root / "PKGBUILD"
    text = pkgbuild.read_text(encoding="utf-8")
    updated = _reset_pkgbuild_checksums(text)
    if updated != text:
        pkgbuild.write_text(updated, encoding="utf-8")


def pin_checksum(checksum: str, root: Path = ROOT) -> None:
    """Write a verified source-tarball hash into PKGBUILD (legacy/single-hash)."""
    if re.fullmatch(r"[0-9a-f]{64}", checksum) is None:
        raise SystemExit(f"Invalid SHA-256 checksum: {checksum!r}")
    pkgbuild = root / "PKGBUILD"
    text = pkgbuild.read_text(encoding="utf-8")
    updated, count = re.subn(
        PKGBUILD_CHECKSUMS["sha256sums"], f"sha256sums=('{checksum}')", text,
        count=1, flags=re.MULTILINE,
    )
    if count != 1:
        raise SystemExit("Could not update sha256sums in PKGBUILD")
    if updated != text:
        pkgbuild.write_text(updated, encoding="utf-8")


def pin_checksums(
    *,
    source: str | None = None,
    x86_64: str | None = None,
    aarch64: str | None = None,
    root: Path = ROOT,
) -> None:
    """Write verified release hashes into PKGBUILD (source + per-arch binaries)."""
    values = {
        "sha256sums": source,
        "sha256sums_x86_64": x86_64,
        "sha256sums_aarch64": aarch64,
    }
    pkgbuild = root / "PKGBUILD"
    text = pkgbuild.read_text(encoding="utf-8")
    updated = text
    for name, checksum in values.items():
        if checksum is None:
            continue
        if re.fullmatch(r"[0-9a-f]{64}", checksum) is None:
            raise SystemExit(f"Invalid SHA-256 checksum for {name}: {checksum!r}")
        updated, count = re.subn(
            PKGBUILD_CHECKSUMS[name], f"{name}=('{checksum}')", updated,
            count=1, flags=re.MULTILINE,
        )
        if count != 1:
            raise SystemExit(f"Could not update {name} in PKGBUILD")
    if updated != text:
        pkgbuild.write_text(updated, encoding="utf-8")


def pin_checksums_from_file(path: Path, root: Path = ROOT) -> None:
    """Pin PKGBUILD checksums from a release SHA256SUMS file.

    The file is expected to contain lines like ``<sha256>  <filename>`` for the
    Linux binary assets. The source tarball hash is left to ``--pin-checksum``
    or ``--source-sha256`` (the release workflow computes it separately).
    """
    checksums = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        digest, name = parts[0].lower(), parts[-1].lstrip("*")
        if re.fullmatch(r"[0-9a-f]{64}", digest):
            checksums[name] = digest
    x86_64 = next((d for n, d in checksums.items() if n.endswith("linux-x86_64")), None)
    aarch64 = next((d for n, d in checksums.items() if n.endswith("linux-aarch64")), None)
    if not x86_64 or not aarch64:
        raise SystemExit(
            f"Could not find linux-x86_64/linux-aarch64 checksums in {path}")
    pin_checksums(x86_64=x86_64, aarch64=aarch64, root=root)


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
                       help="write a verified source tarball checksum to PKGBUILD")
    group.add_argument("--pin-checksums-from", metavar="FILE",
                       help="pin per-arch binary checksums from a SHA256SUMS file")
    parser.add_argument("--source-sha256", metavar="SHA256",
                        help="with --pin-checksums-from: also pin the source tarball checksum")
    args = parser.parse_args(argv)

    if args.check:
        return check_versions()
    if args.pin_checksum:
        pin_checksum(args.pin_checksum)
        return check_versions()
    if args.pin_checksums_from:
        pin_checksums_from_file(Path(args.pin_checksums_from))
        if args.source_sha256:
            pin_checksum(args.source_sha256)
        return check_versions()
    set_version(args.set)
    return check_versions()


if __name__ == "__main__":
    raise SystemExit(main())
