# Extension API (v1)

Public imports come from `eiga_cli.api`.

## Core types

- `Link(title, url, referer="")`
- `Page(url, soup, media_type="", disposition="")` (`.is_media`, `.is_hls`)
- `MediaRequest(url, title="Movie", referer="", kind="media"|"stream"|"magnet", fallbacks=(), headers={}, filename=None)`
- `RequestOptions` (convenience only)

## Context (`ctx`)

Handlers receive `ctx` and `args`:

- `ctx.http` — shared `httpx.AsyncClient`
- `ctx.scraper` — `Scraper` (fetch/parse/select helpers)
- `ctx.prompts` — prompt helpers (`choose_link`, `select`, `confirm`, `text`)
- `ctx.cache` — namespaced `CatalogueCache`
- `ctx.console` / `ctx.log`
- `ctx.settings` — merged extension settings (manifest defaults + core config `extensions.<id>`)
- `ctx.download` — global intent (`False` means `--play`)
- `ctx.data_dir` / `ctx.cache_dir`
- `ctx.extensions.get(id)` — loaded extension module (for dependencies)

## Helpers

- Scraping: `Scraper.fetch_page`, `links`, `entries`, `pages`, `choices`, `latest`
- Crawling: `collect_catalogue(...)`, `walk_choices(...)`
- Resolution: `resolve_chain(...)`, `resolve_all(...)` (non-interactive BFS)
- Prompts: `choose_link`, `select`, `confirm`, `text`, `add_search_args`
- Remote JSON (optional): `fetch_remote_json(ctx, url, validator=..., cache_key=...)`
- Errors: `EigaError`, `ScrapeError`, `NoResultsError`, `ExtensionError`, `ManifestError`, `ApiMismatchError`, `SelectionCancelled`

## Rules

- Return `MediaRequest`; do not call player/download tools directly.
- Use HTTPS URLs.
- Keep selectors/site rules in the extension, not core.

## Intentionally kept for API v1

These names are part of the stable `eiga_cli.api` surface even when this repo
does not call them. Do not remove them in a cleanup pass; they are candidates
for the next deliberate API break, not for incidental deletion.

- `RequestOptions` — convenience type; never constructed in core, kept for v1.
- `resolve_all` — documented non-interactive resolution helper.
- `is_secure_url` — kept as part of public v1; reassess at the next deliberate API break.
- `LatestSelectors` / `Scraper.latest` — public scraper surface.
- `ApiMismatchError` — raised when an extension's declared API is incompatible.
- `NoResultsError` — useful SDK error type for extensions.

`fetch_remote_json(...)` accepts `ttl_seconds` for API compatibility but does not
enforce it yet; callers should not rely on expiry.
