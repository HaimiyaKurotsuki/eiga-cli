"""Small source-independent validation helpers."""

import re
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx


def safe_header_items(headers: Any) -> list[tuple[str, str]]:
    """Return header pairs that are safe to forward to a player/subprocess.

    Non-string keys/values and values containing CR/LF are dropped so headers
    can never smuggle extra lines into a command or HTTP request.
    """
    if not isinstance(headers, dict):
        return []
    return [
        (key, value)
        for key, value in headers.items()
        if isinstance(key, str) and isinstance(value, str)
        and "\r" not in key + value and "\n" not in key + value
    ]


def canonical_url(value: str) -> str | None:
    if not isinstance(value, str) or not value or any(ord(c) < 32 for c in value):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
            return None
        _ = parts.port
        path_query = re.sub(r"%(?![0-9A-Fa-f]{2})", "%25", parts.path + ("?" + parts.query if "?" in value.split("#",1)[0] else ""))
        return str(httpx.URL(parts._replace(path=path_query.split("?",1)[0], query=path_query.split("?",1)[1] if "?" in path_query else "", fragment="").geturl()))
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
