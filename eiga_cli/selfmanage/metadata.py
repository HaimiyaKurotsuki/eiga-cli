"""Read and write ``install.json`` without making normal runs depend on it."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .errors import SelfManageError

SCHEMA_VERSION = 1
METADATA_FILENAME = "install.json"

# Channels understood by the updater. Package-manager installs are recorded
# only so `self info`/`self update` can print the right upgrade command.
CHANNELS = frozenset({"binary", "source", "package-manager"})


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass
class InstallMetadata:
    schema_version: int = SCHEMA_VERSION
    channel: str = ""
    version: str = ""
    tag: str = ""
    commit: str = ""
    ref: str = ""
    source_url: str = ""
    app_path: str = ""
    exe_path: str = ""
    os: str = ""
    arch: str = ""
    managed_by: str = ""
    installed_at: str = ""
    previous: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "InstallMetadata":
        if not isinstance(raw, dict):
            raise SelfManageError("install.json must contain a JSON object")
        schema = raw.get("schema_version", SCHEMA_VERSION)
        if schema != SCHEMA_VERSION:
            raise SelfManageError(
                f"Unsupported install.json schema_version {schema!r}; "
                "reinstall with the current installer."
            )
        meta = cls()
        for key in meta.to_dict():
            if key in raw and raw[key] is not None:
                setattr(meta, key, raw[key])
        if not isinstance(meta.previous, dict):
            meta.previous = {}
        if meta.channel and meta.channel not in CHANNELS:
            # Unknown future channel: keep it readable rather than rejecting.
            pass
        return meta

    @property
    def managed(self) -> bool:
        return self.channel in ("binary", "source")


def read_metadata(path: Path) -> InstallMetadata | None:
    """Return metadata, or ``None`` when missing or unreadable."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return None
    try:
        return InstallMetadata.from_dict(raw)
    except SelfManageError:
        return None


def read_metadata_strict(path: Path) -> InstallMetadata | None:
    """Like :func:`read_metadata` but surfaces malformed files."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise SelfManageError(f"Invalid install metadata {path}: {exc}") from exc
    return InstallMetadata.from_dict(raw)


def write_metadata(path: Path, metadata: InstallMetadata) -> None:
    """Atomically replace ``install.json`` (never leaves a partial file)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{uuid.uuid4().hex}")
    try:
        temporary.write_text(
            json.dumps(metadata.to_dict(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, path)
    except OSError as exc:
        raise SelfManageError(f"Cannot write install metadata {path}: {exc}") from exc
    finally:
        temporary.unlink(missing_ok=True)


def remove_metadata(path: Path) -> None:
    path.unlink(missing_ok=True)
