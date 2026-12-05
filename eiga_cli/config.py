"""Validated core configuration with extension directory support."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .logger import Logger

USER_AGENT = "eiga-cli/0.6.9"

DEFAULT_CONFIG = {
    "schema_version": 2,
    "extensions_dir": "../eiga-extensions",
    "download_path": "~/Downloads/",
    "headers": {"User-Agent": USER_AGENT},
    "cache_ttl_seconds": 900,
    "extensions": {},
}


class ConfigError(ValueError):
    pass


def _default_config_path() -> Path:
    config_root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    if os.name == "nt":
        config_root = Path(os.environ.get("APPDATA", config_root))
    repo_path = Path(__file__).resolve().parents[1] / "config/config.json"
    if not getattr(sys, "frozen", False) and repo_path.exists():
        return repo_path
    return config_root / "eiga-cli/config.json"


def _default_cache_dir() -> Path:
    cache_root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    if os.name == "nt":
        cache_root = Path(os.environ.get("LOCALAPPDATA", cache_root))
    return cache_root / "eiga-cli"


def _default_extensions_dir() -> Path:
    data_root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    if os.name == "nt":
        data_root = Path(os.environ.get("LOCALAPPDATA", data_root))
    return data_root / "eiga-cli/extensions"


@dataclass
class CoreConfig:
    config_path: Path
    cache_dir: Path
    extensions_dir: Path | None
    download_path: str
    headers: dict[str, str]
    cache_ttl_seconds: int
    extensions: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def download_dir(self) -> Path:
        return Path(self.download_path).expanduser()


def _clean_headers(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return dict(DEFAULT_CONFIG["headers"])
    headers = {str(key): val for key, val in value.items()
               if isinstance(key, str) and isinstance(val, str)
               and "\r" not in key + val and "\n" not in key + val}
    return headers or dict(DEFAULT_CONFIG["headers"])


def _resolve_extensions_dir(raw: Any, config_path: Path) -> Path | None:
    env = os.environ.get("EIGA_EXTENSIONS_DIR")
    if env:
        return Path(env).expanduser()
    if isinstance(raw, str) and raw.strip():
        path = Path(raw).expanduser()
        if not path.is_absolute():
            base = config_path.parent
            # For the in-repo config, resolve relative to the repo root.
            if config_path.name == "config.json" and config_path.parent.name == "config":
                base = config_path.parent.parent
            path = (base / path).resolve()
        return path
    # Dev convenience: repo-local extensions dir.
    repo_ext = Path(__file__).resolve().parents[1] / "extensions"
    if repo_ext.is_dir():
        return repo_ext
    return _default_extensions_dir()


class Config:
    def __init__(self, config_path: Path | None = None, cache_dir: Path | None = None):
        self.config_path = config_path or _default_config_path()
        self.cache_dir = cache_dir or _default_cache_dir()
        self.load()

    def load(self) -> None:
        data = dict(DEFAULT_CONFIG)
        try:
            local = json.loads(self.config_path.read_text(encoding="utf-8"))
            if not isinstance(local, dict):
                raise ConfigError("Local config must be an object")
            for key in ("schema_version", "extensions_dir", "download_path", "headers",
                        "cache_ttl_seconds", "extensions"):
                if key in local:
                    data[key] = local[key]
            legacy = [key for key in ("domains", "endpoints", "junk_titles") if key in local]
            if legacy:
                Logger.log(f"Ignoring legacy core config keys: {', '.join(legacy)}")
        except FileNotFoundError:
            pass
        except (OSError, ValueError, ConfigError) as exc:
            Logger.log(f"Ignoring invalid local config: {exc}")
            data = dict(DEFAULT_CONFIG)

        extensions_dir = _resolve_extensions_dir(data.get("extensions_dir"), self.config_path)
        download_path = data.get("download_path")
        if not isinstance(download_path, str) or not download_path:
            download_path = DEFAULT_CONFIG["download_path"]
        cache_ttl = data.get("cache_ttl_seconds")
        if not isinstance(cache_ttl, int) or cache_ttl <= 0:
            cache_ttl = DEFAULT_CONFIG["cache_ttl_seconds"]
        ext_settings = data.get("extensions")
        if not isinstance(ext_settings, dict):
            ext_settings = {}
        clean_ext = {str(k): v for k, v in ext_settings.items() if isinstance(k, str) and isinstance(v, dict)}

        self.core = CoreConfig(
            config_path=self.config_path,
            cache_dir=self.cache_dir,
            extensions_dir=extensions_dir,
            download_path=download_path,
            headers=_clean_headers(data.get("headers")),
            cache_ttl_seconds=cache_ttl,
            extensions=clean_ext,
        )
        # compatibility aliases used by existing code/tests
        self.download_path = self.core.download_path
        self.headers = self.core.headers
        self.cache_path = self.core.cache_dir / "config.json"

    def extension_settings(self, extension_id: str) -> dict[str, Any]:
        defaults = self.core.extensions.get(extension_id, {})
        return dict(defaults) if isinstance(defaults, dict) else {}
