from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from ..logger import Logger
from ..utils import canonical_url
from .errors import ExtensionError

_SAFE_KEY = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_cache_path(cache_dir: Path, cache_key: str) -> Path:
    # Never trust cache_key as a path component.
    name = _SAFE_KEY.sub("_", cache_key).strip("._") or "remote"
    if len(name) > 120:
        name = name[:120]
    return cache_dir / f"{name}.json"


async def fetch_remote_json(ctx, url: str, *, validator: Callable[[Any], Any],
                            cache_key: str, ttl_seconds: int = 24 * 60 * 60) -> Any:
    """Fetch JSON over HTTPS with a per-extension last-known-good cache.

    `ctx` is an ExtensionContext; typed loosely to avoid import cycles.

    ``ttl_seconds`` is accepted for API compatibility and used as a freshness
    window for the local cache; a stale or missing cache still allows a network
    fetch, and any valid cached copy remains a last-known-good fallback.
    """
    safe_url = canonical_url(url)
    if safe_url is None:
        raise ExtensionError("Remote JSON URL must be a valid HTTPS URL")
    cache_path = _safe_cache_path(ctx.cache_dir, cache_key)
    now = time.time()
    if ttl_seconds > 0 and cache_path.exists():
        try:
            age = now - cache_path.stat().st_mtime
            if 0 <= age < ttl_seconds:
                return validator(json.loads(cache_path.read_text(encoding="utf-8")))
        except Exception:
            pass
    try:
        response = await ctx.http.get(safe_url, timeout=8)
        response.raise_for_status()
        data = validator(response.json())
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_path.with_name(f".{cache_path.name}.tmp-{uuid.uuid4().hex}")
        try:
            tmp.write_text(json.dumps(data), encoding="utf-8")
            os.replace(tmp, cache_path)
        finally:
            tmp.unlink(missing_ok=True)
        return data
    except Exception as exc:
        if cache_path.exists():
            try:
                return validator(json.loads(cache_path.read_text(encoding="utf-8")))
            except Exception:
                pass
        Logger.log(f"Remote JSON fetch failed for {safe_url}: {exc}")
        raise ExtensionError(f"Could not fetch remote config: {exc}") from exc
