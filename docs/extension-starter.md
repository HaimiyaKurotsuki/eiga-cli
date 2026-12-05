# Extension starter / authoring guide

This is the fastest path to a working `eiga-cli` extension. It matches the current runtime (API v1).

**Read this first:** [extensions.md](extensions.md) (model) → this guide → [extension-api.md](extension-api.md) / [extension-manifest.md](extension-manifest.md).  
**Real references:** [`eiga-extensions`](https://github.com/HaimiyaKurotsuki/eiga-extensions) — `moviesda` is the simplest end-to-end catalogue extension; `yts` is the most complex (API parsing, selection, stream/magnet handling).

## What an extension does (and does not do)

- An extension **discovers and resolves** media for a source (search/parse/select) and returns a `MediaRequest`.
- Core handles CLI bootstrap, config, the shared HTTP client, prompts/cache helpers, and the actual play/download handoff.
- **Do not** call the player or download tools directly from an extension. Return `MediaRequest`; core decides how to play/download it.

## 1) Create the folder + manifest

An extension is a directory containing `eiga-extension.json` and an importable Python module.

> Copy-paste template: [`docs/examples/hello/`](examples/hello/) (this folder is a working extension you can load with `--extensions-dir docs/examples`).

```
hello/
  eiga-extension.json
  eiga_ext_hello/__init__.py
```

`hello/eiga-extension.json`:

```json
{
  "schema_version": 1,
  "id": "hello",
  "name": "Hello",
  "version": "0.1.0",
  "api": ">=1.0,<2.0",
  "description": "Minimal hello-world extension",
  "module": "eiga_ext_hello",
  "entrypoint": "register",
  "requires": [],
  "defaults": {
    "base_url": "https://example.invalid"
  }
}
```

Notes (see [extension-manifest.md](extension-manifest.md)):
- `id` must match `[a-z0-9][a-z0-9_-]*` and be unique.
- `module` is the importable Python module name; `entrypoint` is the callable (default `register`).
- `api` is the core API range your extension expects (`>=1.0,<2.0` for v1).
- `defaults` are merged into `ctx.settings` (config overrides win over defaults).

## 2) Register a command + args

`hello/eiga_ext_hello/__init__.py`:

```python
"""Minimal hello-world extension."""

from __future__ import annotations

import argparse

from eiga_cli.api import MediaRequest, NoResultsError, add_search_args, choose_link


def configure_parser(parser: argparse.ArgumentParser) -> None:
    # Adds the standard -s/--search and -y/--year args.
    add_search_args(parser)
    parser.add_argument("--latest", action="store_true", help="Show a demo item")


async def run(ctx, args) -> MediaRequest:
    query = " ".join(args.search) if args.search else None
    base_url = str(ctx.settings.get("base_url", "https://example.invalid")).rstrip("/")

    # Build a tiny "catalogue" (a real extension would fetch/parse a site here).
    items = [
        ("Hello World (2024)", f"{base_url}/hello-2024.mp4"),
        ("Hello Again (2023)", f"{base_url}/hello-2023.mp4"),
    ]
    if query:
        needle = query.casefold()
        items = [(title, url) for title, url in items if needle in title.casefold()]
    if not items:
        raise NoResultsError("No matches. Try a different --search term.")

    # Prompt the user to pick one (returns a Link).
    from eiga_cli.api import Link
    choices = [Link(title=title, url=url, referer=base_url) for title, url in items]
    chosen = await choose_link("Select an item (type to filter):", choices)

    # Return a MediaRequest; core handles play/download.
    return MediaRequest(
        url=chosen.url,
        title=chosen.title,
        referer=chosen.referer,
        kind="media",
    )


def register(registry) -> None:
    registry.add_command(
        name="hello",                 # command: `eiga-cli hello ...`
        aliases=("hi",),              # optional aliases
        help="Minimal hello extension",
        configure=configure_parser,   # adds args to `eiga-cli hello --help`
        handler=run,                  # async (ctx, args) -> MediaRequest
        description="A copy-paste starter extension.",
    )
```

Key points (match the real runtime):
- `register(registry)` is called at load time. Register with `registry.add_command(name=..., help=..., configure=..., handler=..., aliases=..., description=...)`.
- `configure(parser)` receives an `argparse.ArgumentParser` for your subcommand.
- `handler` is `async def run(ctx, args) -> MediaRequest` (sync handlers are not the contract; use `async def`).
- `add_search_args(parser)` adds the conventional `-s/--search` and `-y/--year` flags.

## 3) Use `ctx` (http / scraper / prompts / cache / settings)

The handler receives an `ExtensionContext` (`ctx`) and parsed `args`:

- `ctx.http` — shared `httpx.AsyncClient` (follow redirects, default headers applied). Reuse it; don't create your own client.
- `ctx.scraper` — `Scraper` helpers: `fetch_page`, `links`, `entries`, `pages`, `choices`, `latest`.
- `ctx.prompts` — `choose_link`, `select`, `confirm`, `text` (also available as top-level helpers).
- `ctx.cache` — namespaced `CatalogueCache` (`load`/`save`) for catalogue data you can safely recompute.
- `ctx.settings` — merged settings: manifest `defaults` overlaid by core config `extensions.<id>`.
- `ctx.console` / `ctx.log` — console output and debug logging.
- `ctx.download` — global intent (`False` means the user passed `--play`).
- `ctx.data_dir` / `ctx.cache_dir` — per-extension writable dirs.
- `ctx.extensions.get(id)` — access another loaded extension module (when you declare `requires`).

Real scraping example (the pattern `moviesda` uses):

```python
from eiga_cli.api import CrawlSpec, ResolveSpec, collect_catalogue, resolve_chain, choose_link

# 1) collect a catalogue (cached) and pick an item
movies = await collect_catalogue(ctx.http, ctx.scraper, ctx.cache, start_url, query,
                                 CrawlSpec(junk_titles=junk), referer=root)
chosen = await choose_link("Select a movie:", movies)

# 2) walk the choice chain until a real media URL is found
media = await resolve_chain(ctx.http, ctx.scraper, ctx.cache, chosen, ResolveSpec())
return MediaRequest(url=media.url, title=chosen.title, referer=media.referer, kind="media")
```

## 4) Return a `MediaRequest`

```python
MediaRequest(
    url="https://example.invalid/video.mp4",  # HTTPS media/stream/magnet URL
    title="Demo",
    referer="https://example.invalid/",        # sent as Referer when fetching/playing
    kind="media",   # "media" | "stream" | "magnet"
    fallbacks=(),   # optional alternate URLs (stream fallbacks)
    headers={},     # optional extra headers (Referer/cookies handled by core too)
    filename=None,  # optional download filename hint
)
```

`kind` controls how core hands the result off:
- `media` — a direct media/HLS URL (download via yt-dlp/ffmpeg/browser; play via embedded player).
- `stream` — a web stream/page URL the embedded player should open.
- `magnet` — a `magnet:` link (download -> OS torrent handler; play -> embedded player).

## 5) Load and run it

Point core at the directory that *contains* your extension folder (the extensions root):

```bash
# list discovered extensions
eiga-cli --extensions-dir /path/to/extensions-root --list-extensions

# show details for one extension
eiga-cli --extensions-dir /path/to/extensions-root --extension-info hello

# run it
eiga-cli --extensions-dir /path/to/extensions-root hello -s "hello"
eiga-cli --extensions-dir /path/to/extensions-root hello -s "hello" --play
```

You can also set the default once via config or env instead of passing the flag every time:

```bash
export EIGA_EXTENSIONS_DIR=/path/to/extensions-root
eiga-cli --list-extensions
```

Or in config (`~/.config/eiga-cli/config.json`): `"extensions_dir": "/path/to/extensions-root"` and per-extension settings under `"extensions": { "hello": { ... } }`. See [configuration.md](configuration.md).

To install it into the default extensions directory instead:

```bash
eiga-cli extensions install /path/to/extensions-root
eiga-cli extensions list
```

See [extension-distribution.md](extension-distribution.md) for updates, git sources and version pinning.

> Dev convenience: when running from a source checkout, core also discovers `./extensions/` in the repo and the repo's `config/config.json` may point at a sibling extensions repo.

## Common patterns and pitfalls

- **Naming:** `id`/command names should be simple, lowercase, and stable (`[a-z0-9_-]`). Add aliases for convenience (`moviesda` aliases `tamil`). Conflicting command names fail to register.
- **Config/defaults:** put source defaults in manifest `defaults`; read them via `ctx.settings` (core merges config `extensions.<id>` over defaults). Keep secrets out of manifests.
- **Caching:** `collect_catalogue` / `walk_choices` accept a cache; cache keys should be stable and specific to the data. `ctx.cache` is already namespaced per extension.
- **Errors:** raise `NoResultsError` for empty search results, `ScrapeError` for fetch/parse failures; let `SelectionCancelled` propagate when the user cancels a prompt. Core renders these cleanly.
- **Safe URLs/headers:** use HTTPS URLs. `secure_url`/the scraper reject insecure redirects; only set safe headers (core strips CR/LF). Pass `referer=` on `MediaRequest` when the source requires it.
- **`kind` values:** only `media`, `stream`, `magnet`. Use `stream` for web-player pages, `magnet` for magnet links, `media` for direct file/HLS media URLs.
- **Do not call player/download directly:** never shell out to players/downloaders yourself. Return a `MediaRequest` and let core own playback/download.
- **Return type:** the handler must return a `MediaRequest` (anything else is treated as an extension error).
- **Async + shared client:** handlers are `async`; reuse `ctx.http` / `ctx.scraper`. Avoid blocking work on the event loop.
- **Dependencies between extensions:** declare `requires` in the manifest and access via `ctx.extensions.get("other-id")` (see the `dubbed` extension, which composes `moviesda` + `isaidub`).

## Checklist

- [ ] Folder has `eiga-extension.json` with valid `id/module/entrypoint/api`.
- [ ] Module exposes `register(registry)` and registers a command.
- [ ] Handler is `async def run(ctx, args)` and returns a `MediaRequest`.
- [ ] Uses `ctx.http/scraper/prompts/cache/settings` (no direct player/download calls).
- [ ] `eiga-cli --extensions-dir <root> --list-extensions` shows your extension as `ok`.
- [ ] `eiga-cli --extensions-dir <root> <command> ...` resolves and hands off to core.
