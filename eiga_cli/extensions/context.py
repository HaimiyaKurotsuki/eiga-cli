from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import httpx
from rich.console import Console

from ..api.cache import CatalogueCache
from ..api.fetch import Scraper
from ..api.prompts import Prompts
from ..logger import Logger
from .manifest import ExtensionManifest


@dataclass(frozen=True)
class ExtensionInfo:
    id: str
    name: str
    version: str
    api: str
    description: str
    path: Path
    manifest: ExtensionManifest


class ExtensionAccess:
    def __init__(self, modules: dict[str, Any]):
        self._modules = modules

    def get(self, extension_id: str):
        return self._modules.get(extension_id)


@dataclass
class ExtensionContext:
    extension: ExtensionInfo
    config: Any
    settings: Mapping[str, Any]
    http: httpx.AsyncClient
    scraper: Scraper
    cache: CatalogueCache
    prompts: Prompts
    log: Logger
    console: Console
    download: bool
    data_dir: Path
    cache_dir: Path
    extensions: ExtensionAccess = field(default_factory=lambda: ExtensionAccess({}))
