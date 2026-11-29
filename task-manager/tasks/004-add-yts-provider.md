# Task: Add YTSRS (`--yts`) Provider
- **Status:** DONE
- **Created:** 2026-11-28

## Objective
Add a new `yts` provider for `https://en.ytsrs.bz/` that searches both movies
and TV series and resolves a chosen release to a raw `magnet:` link.

## Analysis
Complete site analysis and integration map are in `lab/yts_analysis.md` and
`lab/yts_implementation_plan.md`. The standalone lab prototype is
`lab/yts_cli.py` (wrapper `lab/yts`, offline tests `lab/test_yts_cli.py`):
all 10 offline tests pass and live movie / packs / watch-only / standalone-episode
flows were verified. The proven logic was ported into `src/providers/yts/`.

## Confirmed decisions
1. Output is the **raw `magnet:` link** from `a.magnet-link[href]`.
2. Search only: `--yts` requires `--search`; `--latest` is not supported in v1.
   `-y/--year` is optional and is appended to the search query.
3. Results include **both movies and TV series** (`data-kind` not filtered).
4. Series picker is **two-stage**: first choose "Packs" or "Episodes".
   - Packs: magnets inside `#episodes div.fold[id] section.qbox` on the series page.
   - Episodes: season strip JSON (`f` flag) + episode page `#torrents` magnets.
5. Watch-only episodes (`f:false`) open a **dedicated embed player** from the
   page's `srvMixin` server list (preferring the ad-free `VidSrc VIP` embed), as
   an explicitly labelled **browser-stream fallback** (not a torrent). The raw
   `lightserv/tv/...` `data-watch` URL was tried first but is an iframe handover
   page: opened directly it only says "Pick another server above." and never
   plays. The YTS page + `#watch` remains only a last resort.
6. Magnet `URL`s must not go into `CatalogueCache` (it rejects non-HTTPS URLs).
7. Config requires all three domains (`moviesda`, `isaidub`, `yts`) in
   `validate_domains()`. The GitHub remote config must also be updated to add
   `yts`; until then startup logs a refresh failure, prints a warning and uses
   the local defaults. Owner accepted this.
8. The deferred `--play` decision was implemented rather than rejected: magnets
   go to the OS torrent handler from both `Media.download()` and
   `Media.stream()`, while `kind="stream"` links open directly in the browser.

## Steps / Checklist
- [x] Resolve the `--play`/magnet handling decision (see 8 above).
- [x] Create `src/providers/yts/` (`__init__.py`, `provider.py`) with:
      - [x] `list_movies()` — parse `div.card.group` from `/search?q=…`.
      - [x] `resolve()` override — movie/series picker, pack/episode branch,
            `a.magnet-link[href]` extraction, `ResolvedLink(magnet, title, referer, kind)`.
      - [x] `label()` — include `[YTS]` tag; choices include quality, size and seeds.
- [x] Config: add `yts` domain + `yts_search` endpoint (`/search?q={query}`).
- [x] CLI: add `--yts` flag and validation; update `get_provider()`.
- [x] `main.py`: pass `yts=args.yts` and `kind=resolved.kind` to `Media`.
- [x] Tests: mocked search HTML, movie/series detail HTML, season strip JSON,
      episode pages, two-stage picker, magnet output; update existing
      argparser/config/main/provider tests. Full suite: 81 tests, all OK.
- [x] Docs: `README.md`, `docs/providers.md`, `docs/cli.md`,
      `docs/configuration.md`, `docs/architecture.md`, `docs/README.md`,
      `docs/verification.md`, `docs/open-questions.md`.
- [x] Manual check with `--yts -s "spider man 2026"` (movie magnet), `--yts -s jjk`
      (packs magnet and watch-only stream), with menus simulated and no browser
      actually launched.

## Follow-up improvement (same task)
The flat release picker was hard to use with 80+ rows. `Release(Link)` now
carries quality and numeric seeds; `_choose_release()` shows a quality menu with
counts (`2160p (6)`, `1080p (26)`, `All qualities (45)`), lists only that group,
and sorts it by seeds descending. Single-quality/single-stream cases skip the
extra prompt. Covered by `tests/test_providers_yts.py` (82 tests total).

## Follow-up fix: watch-only playback
Live check of One Piece S01E24 (`one-piece-1999-season-1-episode-24`) confirmed
the episode page has no torrent rows. Opening the whole YTS page with `#watch`
was rejected by the user ("it just returns the entire site"). The provider now
parses the page's `srvMixin(JSON.parse('…'))` server list and returns the first
clean, ad-free, working embed player — live that is
`https://embed.vidsrc.si/embed/tv/37854/1/24?autoplay=1&ds_lang=en`, a dedicated
player page with no YTS catalogue chrome. `LightServ` is excluded (iframe
handover), and direct HLS URLs were found to be decrypted from a WASM token API
bound to the browser's IP, so no stable direct media URL can be handed out.
`Media` still preserves `#watch` for the rare no-server fallback. Covered by
three dedicated tests (85 tests total).

## Follow-up: watch choice for `[file]` episodes
An episode marked `[file]` now prompts **Magnet stream** or **Web stream**
(labels later renamed from "Download (magnet)" / "Watch in browser") after it is
chosen. Web stream uses the same `srvMixin` dedicated-player path as
`[watch only]`, so no magnet is opened; Magnet stream keeps the raw magnet.
Live-checked with JJK S01E14 (`f:true`): Download handed the real magnet to the
torrent handler, Watch opened
`https://embed.vidsrc.si/embed/tv/95479/1/14?autoplay=1&ds_lang=en`. Covered by
one new test (86 tests total).

## Outstanding external action
- Add the `yts` domain to `config/config.json` in the GitHub `main` branch so
  remote refreshes keep succeeding. This repository's local config already has
  the key; until the remote file is updated the CLI warns and uses local defaults.
