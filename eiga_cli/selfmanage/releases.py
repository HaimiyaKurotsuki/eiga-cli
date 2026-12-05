"""GitHub release lookup, stable-tag selection, and checksum verification."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

import httpx

from .errors import SelfManageError
from .paths import asset_filename, api_base, platform_name, arch_name, release_base, repo_slug

USER_AGENT = "eiga-cli-self-update"
STABLE_TAG_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
CHECKSUMS_ASSET = "SHA256SUMS"
SUPPORTED_BINARY_OS = frozenset({"linux", "windows"})


def parse_version(text: str) -> tuple[int, int, int] | None:
    match = STABLE_TAG_RE.fullmatch(str(text).strip())
    if match is None:
        return None
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def normalize_tag(version_or_tag: str) -> str:
    text = str(version_or_tag).strip()
    return text if text.startswith("v") else f"v{text}"


def tag_version(tag: str) -> str:
    return tag[1:] if tag.startswith("v") else tag


def is_stable_tag(tag: str) -> bool:
    return parse_version(tag) is not None


def compare_versions(left: str, right: str) -> int:
    """Return -1/0/1 for two semver strings (pre-release strings sort below)."""
    a = parse_version(left)
    b = parse_version(right)
    if a is None or b is None:
        # Non-semver refs cannot be ordered; treat them as equal rather than
        # guessing (the caller refuses explicit refs as downgrade checks).
        return 0 if str(left).strip("v") == str(right).strip("v") else 0
    return (a > b) - (a < b)


def is_newer(candidate: str, current: str) -> bool:
    return compare_versions(candidate, current) > 0


@dataclass(frozen=True)
class Release:
    tag: str
    version: str
    html_url: str = ""
    prerelease: bool = False
    assets: dict[str, str] = field(default_factory=dict)

    def asset_url(self, name: str) -> str:
        url = self.assets.get(name)
        if url:
            return url
        return f"{release_base()}/{self.tag}/{name}"


def _client_or_default(client: httpx.Client | None) -> tuple[httpx.Client, bool]:
    if client is not None:
        return client, False
    return httpx.Client(
        follow_redirects=True,
        timeout=httpx.Timeout(30.0, connect=10.0),
        headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
    ), True


def _request_json(client: httpx.Client, url: str) -> Any:
    try:
        response = client.get(url)
    except httpx.HTTPError as exc:
        raise SelfManageError(f"Cannot reach {url}: {exc}") from exc
    if response.status_code == 403 and "rate limit" in response.text.lower():
        raise SelfManageError(
            "GitHub API rate limit reached. Pin a version instead, e.g. "
            "'eiga-cli self update --version 0.8.0', or retry later."
        )
    if response.status_code == 404:
        raise SelfManageError(f"Not found: {url}")
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise SelfManageError(f"GitHub returned {response.status_code} for {url}") from exc
    try:
        return response.json()
    except ValueError as exc:
        raise SelfManageError(f"Invalid JSON from {url}: {exc}") from exc


def releases_from_payload(payload: Iterable[dict[str, Any]]) -> list[Release]:
    releases: list[Release] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        tag = str(item.get("tag_name") or "")
        if not is_stable_tag(tag):
            continue
        assets = {
            str(asset.get("name")): str(asset.get("browser_download_url"))
            for asset in item.get("assets") or []
            if isinstance(asset, dict) and asset.get("name") and asset.get("browser_download_url")
        }
        releases.append(Release(
            tag=tag,
            version=tag_version(tag),
            html_url=str(item.get("html_url") or ""),
            prerelease=bool(item.get("prerelease")),
            assets=assets,
        ))
    releases.sort(key=lambda release: parse_version(release.tag) or (0, 0, 0), reverse=True)
    return releases


def fetch_releases(
    *,
    include_prerelease: bool = False,
    limit: int = 30,
    client: httpx.Client | None = None,
) -> list[Release]:
    """List releases, newest first. Stable tags only unless asked otherwise."""
    http, owned = _client_or_default(client)
    try:
        payload = _request_json(
            http, f"{api_base()}/repos/{repo_slug()}/releases?per_page={int(limit)}"
        )
        releases = releases_from_payload(payload if isinstance(payload, list) else [])
        if include_prerelease:
            # The list endpoint includes prereleases; keep them ordered by API
            # order (newest first) and synthesize their version from the tag.
            extra: list[Release] = []
            for item in payload if isinstance(payload, list) else []:
                if not isinstance(item, dict):
                    continue
                tag = str(item.get("tag_name") or "")
                if is_stable_tag(tag) or not tag:
                    continue
                extra.append(Release(
                    tag=tag,
                    version=tag.lstrip("v"),
                    html_url=str(item.get("html_url") or ""),
                    prerelease=True,
                    assets={
                        str(asset.get("name")): str(asset.get("browser_download_url"))
                        for asset in item.get("assets") or []
                        if isinstance(asset, dict) and asset.get("name")
                    },
                ))
            merged = {release.tag: release for release in releases + extra}
            return list(merged.values())
        return releases
    finally:
        if owned:
            http.close()


def resolve_release(
    *,
    version: str | None = None,
    tag: str | None = None,
    include_prerelease: bool = False,
    client: httpx.Client | None = None,
) -> Release:
    """Resolve a pinned version without the network when possible."""
    pinned = tag or version
    if pinned:
        pinned_tag = normalize_tag(pinned)
        parsed = parse_version(pinned_tag)
        if parsed is None:
            raise SelfManageError(f"Not a release version: {pinned!r} (expected X.Y.Z or vX.Y.Z)")
        version_text = ".".join(str(part) for part in parsed)
        return Release(tag=pinned_tag, version=version_text)

    releases = fetch_releases(include_prerelease=include_prerelease, client=client)
    if not releases:
        raise SelfManageError("No stable eiga-cli releases were found.")
    return releases[0]


def select_asset(release: Release, os_name: str | None = None, arch: str | None = None) -> tuple[str, str]:
    """Return ``(asset_name, url)`` for this platform."""
    os_name = (os_name or platform_name()).lower()
    arch = arch or arch_name()
    if os_name not in SUPPORTED_BINARY_OS:
        raise SelfManageError(
            f"No binary release is published for {os_name}. "
            "Install or update from source instead: "
            "'install.sh --channel source' (managed clone), then 'eiga-cli self update'."
        )
    name = asset_filename(release.version, os_name, arch)
    if release.assets and name not in release.assets:
        # Releases may rename assets; fall back to a platform match so a
        # checksum-verified install still works after a naming tweak.
        suffix = f"-{os_name}-{arch}"
        candidates = [
            asset for asset in release.assets
            if suffix in asset and asset != CHECKSUMS_ASSET and asset.endswith((".exe", "") if os_name == "windows" else "")
        ]
        if not candidates:
            available = ", ".join(sorted(release.assets)) or "none"
            raise SelfManageError(
                f"Release {release.tag} has no asset for {os_name}/{arch}. Available: {available}"
            )
        name = sorted(candidates)[0]
    return name, release.asset_url(name)


def parse_checksums(text: str) -> dict[str, str]:
    checksums: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        digest, name = parts[0].lower(), parts[-1].lstrip("*")
        if re.fullmatch(r"[0-9a-f]{64}", digest):
            checksums[name] = digest
    return checksums


def fetch_checksums(
    release: Release,
    *,
    client: httpx.Client | None = None,
) -> dict[str, str]:
    http, owned = _client_or_default(client)
    try:
        url = release.asset_url(CHECKSUMS_ASSET)
        try:
            response = http.get(url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SelfManageError(
                f"Cannot download {CHECKSUMS_ASSET} for {release.tag}: {exc}. "
                "Refusing to install without checksum verification."
            ) from exc
        checksums = parse_checksums(response.text)
        if not checksums:
            raise SelfManageError(f"{CHECKSUMS_ASSET} for {release.tag} is empty or malformed.")
        return checksums
    finally:
        if owned:
            http.close()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_checksum(path: Path, expected: str, name: str) -> None:
    actual = sha256_file(path)
    if actual.lower() != expected.lower():
        raise SelfManageError(
            f"Checksum mismatch for {name}:\n  expected {expected}\n  actual   {actual}\n"
            "Delete nothing; the current install was not changed. Retry or download manually."
        )


def download_file(
    url: str,
    destination: Path,
    *,
    client: httpx.Client | None = None,
    expected_sha256: str | None = None,
    expected_name: str = "",
    progress: Callable[[int], None] | None = None,
) -> Path:
    """Stream ``url`` to ``destination``; remove partial files on any failure."""
    http, owned = _client_or_default(client)
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    downloaded = 0
    try:
        with http.stream("GET", url) as response:
            if response.status_code == 404:
                raise SelfManageError(f"Download not found: {url}")
            response.raise_for_status()
            with destination.open("wb") as handle:
                for chunk in response.iter_bytes(256 * 1024):
                    if not chunk:
                        continue
                    handle.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                    if progress is not None:
                        progress(downloaded)
        if expected_sha256 and digest.hexdigest().lower() != expected_sha256.lower():
            raise SelfManageError(
                f"Checksum mismatch for {expected_name or destination.name}: "
                f"expected {expected_sha256}, got {digest.hexdigest()}"
            )
        return destination
    except SelfManageError:
        destination.unlink(missing_ok=True)
        raise
    except (httpx.HTTPError, OSError) as exc:
        destination.unlink(missing_ok=True)
        raise SelfManageError(f"Download failed for {url}: {exc}") from exc
    finally:
        if owned:
            http.close()
