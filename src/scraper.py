"""Deprecated shim -> :mod:`eiga_cli.api.fetch` (removed in 0.8.0)."""

from eiga_cli.api.errors import ScrapeError  # noqa: F401
from eiga_cli.api.fetch import Scraper  # noqa: F401
from eiga_cli.api.types import Link, Page  # noqa: F401

__all__ = ["Link", "Page", "ScrapeError", "Scraper"]
