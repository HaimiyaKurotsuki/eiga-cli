"""Stable public SDK for eiga-cli extensions."""

from ..version import API_VERSION
from .errors import (ApiMismatchError, EigaError, ExtensionError, ManifestError,
                     NoResultsError, ScrapeError, SelectionCancelled)
from .types import Link, MediaRequest, Page, RequestOptions
from .prompts import Prompts, add_search_args, choose_link, confirm, select, text
from .cache import CatalogueCache
from .fetch import Scraper
from .crawl import CrawlSpec, ChoiceWalkSpec, collect_catalogue, walk_choices
from .resolve import ResolveSpec, resolve_all, resolve_chain
from .remote import fetch_remote_json
from .source import ChoiceSelectors, LatestSelectors

__all__ = [
    "API_VERSION",
    "ApiMismatchError", "EigaError", "ExtensionError", "ManifestError",
    "NoResultsError", "ScrapeError", "SelectionCancelled",
    "Link", "MediaRequest", "Page", "RequestOptions",
    "Prompts", "add_search_args", "choose_link", "confirm", "select", "text",
    "CatalogueCache", "Scraper",
    "CrawlSpec", "ChoiceWalkSpec", "collect_catalogue", "walk_choices",
    "ResolveSpec", "resolve_all", "resolve_chain",
    "fetch_remote_json", "ChoiceSelectors", "LatestSelectors",
]
