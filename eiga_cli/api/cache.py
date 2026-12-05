"""Short-lived, best-effort cache for complete catalogue listings."""

import hashlib
import json
import tempfile
import time
from pathlib import Path

from .types import Link
from ..utils import secure_url


class CatalogueCache:
    TTL_SECONDS = 15 * 60
    MAX_BYTES = 2_000_000

    def __init__(self, directory: Path, ttl_seconds: int | None = None):
        self.directory = directory
        if ttl_seconds is not None:
            self.TTL_SECONDS = ttl_seconds

    def _path(self, key: str) -> Path:
        return self.directory / f"{hashlib.sha256(key.encode()).hexdigest()}.json"

    def load(self, key: str) -> list[Link] | None:
        try:
            path = self._path(key)
            if path.stat().st_size > self.MAX_BYTES:
                return None
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["url"] != key or not 0 <= time.time() - data["saved_at"] < self.TTL_SECONDS:
                return None
            links = []
            for item in data["links"]:
                url = secure_url(item["url"], item["url"])
                referer = secure_url(item["referer"], item["referer"]) if item.get("referer") else ""
                if url is None or referer is None:
                    return None
                links.append(Link(item["title"], url, referer))
            return links
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def save(self, key: str, links: list[Link]) -> None:
        temporary = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            payload = json.dumps({"url": key, "saved_at": time.time(),
                                  "links": [link.__dict__ for link in links]})
            if len(payload.encode("utf-8")) > self.MAX_BYTES:
                return
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=self.directory,
                                             delete=False) as stream:
                stream.write(payload)
                temporary = Path(stream.name)
            temporary.replace(self._path(key))
        except OSError:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
