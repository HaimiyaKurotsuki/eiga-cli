"""Small source-independent validation helpers."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

import httpx


def safe_header_items(headers: Any) -> list[tuple[str, str]]:
    """Return header pairs that are safe to forward to a player/subprocess.

    Non-string keys/values and values containing CR/LF are dropped so headers
    can never smuggle extra lines into a command or HTTP request.
    """
    if not isinstance(headers, dict):
        return []
    cleaned: list[tuple[str, str]] = []
    for key, value in headers.items():
        if not (isinstance(key, str) and isinstance(value, str)):
            continue
        if "\r" in key + value or "\n" in key + value or "\x00" in key + value:
            continue
        key = key.strip()
        if not key or not re.fullmatch(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+", key):
            continue
        cleaned.append((key, value.strip()))
    return cleaned


def _sanitize_component(value: str, *, safe: str) -> str:
    # Preserve valid percent escapes; normalize everything else to safe bytes.
    def repl(match: re.Match[str]) -> str:
        return match.group(0).upper()
    value = re.sub(r"%(?![0-9A-Fa-f]{2})", "%25", value)
    value = re.sub(r"%[0-9A-Fa-f]{2}", repl, value)
    return quote(value, safe=safe + "%")


def canonical_url(value: str) -> str | None:
    if not isinstance(value, str) or not value or any(ord(c) < 32 or c == "\x7f" for c in value):
        return None
    raw = value.strip()
    if not raw:
        return None
    try:
        parts = urlsplit(raw)
        if parts.scheme.lower() != "https" or not parts.hostname or parts.username or parts.password:
            return None
        # Validate port/host formatting.
        port = parts.port
        hostname = parts.hostname.lower()
        if port is None and ":" in parts.netloc and not parts.netloc.startswith("["):
            return None
        netloc = hostname
        if port is not None:
            netloc = f"[{hostname}]" if ":" in hostname else hostname
            netloc = f"{netloc}:{port}"
        path = _sanitize_component(parts.path or "/", safe="/:@!$&'()*+,;=-.~")
        query = _sanitize_component(parts.query, safe="/?:@!$&'()*+,;=-.~")
        normalized = urlunsplit(("https", netloc, path, query, ""))
        return str(httpx.URL(normalized))
    except (ValueError, httpx.InvalidURL):
        return None


def is_secure_url(url: str) -> bool:
    return canonical_url(url) is not None


def secure_url(base: str, href: str) -> str | None:
    if not isinstance(href, str) or not href or href.startswith("#") or any(ord(char) < 32 for char in href):
        return None
    try:
        return canonical_url(urljoin(base, href))
    except ValueError:
        return None


def normalized(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", text.casefold(), re.UNICODE))


def is_valid(text: str, href: str, junk_titles=()) -> bool:
    """Generic title/link filter. Extensions may supply stricter filters."""
    if not text.strip() or href in {"", "/", "#"} or text.strip() in junk_titles:
        return False
    # Keep only a generic "single letter / pure number" guard in core.
    if re.fullmatch(r"[A-Za-z]|\d+", text.strip(), re.I):
        return False
    return True
