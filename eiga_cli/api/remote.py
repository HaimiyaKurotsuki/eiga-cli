from __future__ import annotations

import json
from typing import Any, Callable

from ..logger import Logger
from .errors import ExtensionError


async def fetch_remote_json(ctx, url: str, *, validator: Callable[[Any], Any],
                            cache_key: str, ttl_seconds: int = 24 * 60 * 60) -> Any:
    """Fetch JSON over HTTPS with a per-extension last-known-good cache.

    `ctx` is an ExtensionContext; typed loosely to avoid import cycles.

    ``ttl_seconds`` is accepted for API compatibility but not yet enforced; the
    cached copy is used whenever a fresh fetch fails.
    """
    cache_path = ctx.cache_dir / f"{cache_key}.json"
    try:
        response = await ctx.http.get(url, timeout=8)
        response.raise_for_status()
        data = validator(response.json())
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(data), encoding="utf-8")
        return data
    except Exception as exc:
        if cache_path.exists():
            try:
                return validator(json.loads(cache_path.read_text(encoding="utf-8")))
            except Exception:
                pass
        Logger.log(f"Remote JSON fetch failed for {url}: {exc}")
        raise ExtensionError(f"Could not fetch remote config: {exc}") from exc
