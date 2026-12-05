# Task: Prebuilt catalogue index for fast moviesda/isaidub search
- **Status:** TODO
- **Created:** 2026-11-30

## Objective
Build a static, self-contained search index in GitHub Actions for **moviesda**
and **isaidub** only, then let the CLI answer `--tamil -s ...` /
`--tamil --dubbed -s ...` / `--english -s ...` from that local index instead of
crawling catalogue and release pages per user. Store title, year, detail URL and
**all** resolved final download URLs (every quality/server, unfiltered). The
owner tested that these final URLs stay valid for months. Goal: near-instant
search; existing live scraping remains the fallback, and YTS is out of scope.

## Context for a fresh session (read this instead of the whole repo)
- Entry: `main.py` → `ArgParse` → `Config` → `get_provider()` →
  `Provider.resolve(client, ProviderRequest)` → `Media`.
- `src/providers/base.py`: `Provider.list_movies()` returns `Link(title, url,
  referer)`; shared `resolve_link()` walks release/quality/server pages and
  **prompts interactively** via `choose_link()` when there is more than one
  choice. `collect()` walks catalogue pages (max 80) and title-filters.
- `MoviesdaProvider` (`--tamil`, `--latest`, `dubbed_movies()`) and
  `IsaidubProvider` (`--english`, dubbed catalogue) get every catalogue path
  from `Config.endpoint(name, first=..., year=...)`; defaults are in
  `src/config.py::DEFAULT_CONFIG`. No path may be hardcoded.
- `src/scraper.py` is HTTPS-only, validates redirects, caps pages at 2 MB, and
  exposes `fetch_page()`, `entries()`, `pages()`, `choices()`. It can be reused
  by an indexer; `InquirerPy` prompts cannot.
- `ResolvedLink(url, title, referer, kind, fallbacks)` is the provider boundary;
  `Media` then plays or downloads. Stored index entries must fit this shape.
- Config is loaded from repository `config/config.json` in source checkouts,
  otherwise XDG/APPDATA; cache is under `~/.cache/eiga-cli/` (`LOCALAPPDATA` on
  Windows). Remote GitHub config supplies **domains only** and is built into
  `Config.REMOTE_CONFIG_URL`; follow that pattern for the index URL.
- `CatalogueCache` (15 min, JSON) exists but is session-local; this task needs a
  shipped dataset with a much longer lifetime and its own manifest/version.
- Existing workflows: `.github/workflows/ci.yml` (offline tests) and
  `release.yml` (version bump + three PyInstaller binaries). Add a **separate**
  index workflow; release bumps commit with `[skip ci]`, so avoid loops.

## Proposed design (fast plan)
1. **Spike in `lab/` first** (per `AGENT.md`): prove that enumerating A–Z letter
   pages and year pages covers the catalogue, that titles/years can be extracted
   reliably, and that a non-interactive crawl can reach every final link.
   Record page counts and runtime before committing to CI cadence.
2. **Non-interactive resolver**: add a `resolve_all()`/collect-leaves mode that
   reuses `Scraper` but walks *all* choices (BFS, visited set, hop cap, no
   prompts) and emits `{quality/server label, final URL, referer}` for
   moviesda/isaidub. Keep `resolve_link()` untouched for interactive fallback.
3. **Index record schema** (JSONL, gzipped): one row per title with
   `source` (`moviesda`/`isaidub`), `category` (tamil/dubbed/english),
   `title`, `year`, `detail_url`, `finals: [{label, url, referer}]`,
   `updated_at`. Keep raw site labels; no ad/server filtering, no magnets.
   Include `normalized_title` for exact lookup (same `normalized()` from
   `src/utils.py`) plus a prefix/fuzzy fallback for short queries.
4. **Manifest** (small JSON, stable URL): `{schema_version, generated_at,
   domains: {moviesda, isaidub}, counts, index_file, sha256, size}`. The CLI
   rejects a manifest whose domains differ from the current `Config`, so a
   remote domain change invalidates the index automatically.
5. **Publisher**: `scripts/build_index.py` (uses existing `httpx`/`Scraper`,
   bounded concurrency, retries, rate limiting, `--limit` for smoke runs) plus
   `.github/workflows/index.yml`. Publish to a stable, unauthenticated URL —
   recommended: a GitHub Release asset with a fixed tag (e.g.
   `catalogue-index`) plus a stable `index-latest.json.gz` name, or a dedicated
   `data` branch. Do **not** commit generated data into `main`.
6. **CLI read path**: new `src/catalogue_index.py` downloads manifest + index
   with HTTPS/size/checksum validation, stores them under the cache dir,
   refreshes on TTL/ETag (start with 24 h), and answers lookups in memory.
   `MoviesdaProvider.list_movies()` and `IsaidubProvider.list_movies()` try the
   index first for their category; on a hit they return `Link`s without any
   catalogue request, and a fast `resolve()` path uses stored `finals` to show
   the existing quality/server picker offline. On miss/stale/checksum failure,
   fall through to today's live scraping with no behavior change.
7. **Staleness handling**: if a stored final URL fails when handed to `Media`,
   mark that record locally as suspect and re-resolve that title live once;
   optional lightweight HEAD preflight for the chosen URL before playback.
   Never surface an error to the user solely because the index is unavailable.
8. **Tests/docs**: mocked manifest/index download, checksum and domain
   mismatch, TTL, normalized lookup, fast path, miss → live fallback, failed
   URL → live re-resolve, and indexer leaf-walk with `httpx.MockTransport`.
   Update `README.md`, `docs/architecture.md`, `docs/providers.md`,
   `docs/configuration.md`, `docs/verification.md`, `AGENT.md`, and test counts.

## Steps / Checklist
- [ ] Lab spike: enumerate letter + year seeds, measure coverage/runtime; note findings here.
- [ ] Decide publication channel and refresh cadence (see Open decisions).
- [ ] Add non-interactive `resolve_all()` + index schema and unit tests.
- [ ] Add `scripts/build_index.py` and `.github/workflows/index.yml` (dry-run mode first).
- [ ] Publish a first real index; verify download URL, checksum and size.
- [ ] Add `src/catalogue_index.py` (manifest, cache, TTL, lookup, validation).
- [ ] Wire moviesda + isaidub providers to the index with live fallback.
- [ ] Add staleness re-resolve and quality/server picker from stored finals.
- [ ] Docs + full verification; confirm YTS is unchanged.

## Open decisions to settle in the implementing session
1. Cadence: on every push (as proposed) vs daily schedule + manual dispatch.
   A full crawl may be slow/rate-limited; path-filtered pushes are a middle ground.
2. Publication: release asset with fixed tag vs dedicated `data` branch.
3. Year range to enumerate (e.g. 1990–current) and whether letter-only pages
   already include older titles; use the spike results.
4. Store only final URLs (fastest) vs also keeping intermediate detail pages
   for re-resolution; recommended: store both `detail_url` and `finals`.
5. Index size/TTL: check compressed size from the first build before fixing TTL.

## Acceptance criteria
- `--tamil -s "<known title>" -y <year>` opens the release picker from the local
  index with **no catalogue HTTP requests**; timing is sub-second.
- `--tamil --dubbed -s ...` and `--english -s ...` use the index for both
  moviesda and isaidub categories.
- Missing/stale index, mismatched domains, bad checksum or failed final URL
  degrade to the current live scraping path with no new user-facing error.
- `--yts` behavior is untouched; offline suite + `bump_version.py --check` pass.
- Generated data is never committed to `main`; the index workflow cannot
  trigger the release workflow.

## Out of scope
- YTS/magnet indexing (raw magnets must never enter `CatalogueCache`/index).
- Replacing `eiga-player`, changing the CLI flags, or removing live scraping.
