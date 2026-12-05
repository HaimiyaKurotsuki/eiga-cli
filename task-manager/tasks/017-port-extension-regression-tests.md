# Task: Port provider regression tests to eiga-extensions
- **Status:** DONE
- **Created:** 2026-12-04
- **Completed:** 2026-12-04
- **Priority:** P0 (do first)

## Objective
Port the old core provider regression coverage into `eiga-extensions/tests` so extension behavior is locked before further refactors. The old tests were removed from core during the extension-runtime migration; only small smoke tests exist now.

## Context (fresh-session)
- Core runtime is now source-neutral in `eiga-cli` (`eiga_cli/`). Source logic lives in `/home/karthi/Projects/eiga-extensions`.
- Extensions and modules:
  - `moviesda/eiga_ext_moviesda/__init__.py` (command `moviesda`, alias `tamil`, `--latest`)
  - `isaidub/eiga_ext_isaidub/__init__.py` (command `isaidub`, alias `english`)
  - `dubbed/eiga_ext_dubbed/__init__.py` (depends on moviesda + isaidub)
  - `yts/eiga_ext_yts/__init__.py` (YTSRS search/series/episode/stream/magnet flow)
- Current extension tests: `eiga-extensions/tests/test_extensions_smoke.py`, `test_moviesda_extension.py`, `test_isaidub_extension.py`, `test_dubbed_extension.py`, `test_yts_extension.py` (11 tests total).
- Old removed core tests (reference for what to port): `tests/test_providers.py`, `tests/test_providers_yts.py`, and provider-related cases formerly in `tests/test_argparser.py`/`tests/test_main.py` (see git history).
- Core SDK helpers used by extensions: `eiga_cli.api` (`collect_catalogue`, `resolve_chain`, `choose_link`, `Scraper`, `Link/Page/MediaRequest`, errors).

## Scope
- Add regression tests in `eiga-extensions/tests/` (unittest, offline/mocked; no live sites).
- Cover:
  - **moviesda**: search validation, year/letter path selection, latest listing, catalogue crawl/pagination behavior, resolve chain returns `MediaRequest`.
  - **isaidub**: dubbed default, `--english` mode, year filtering behavior, invalid/missing query cases.
  - **dubbed**: merges both sources, labels `[Moviesda]/[Isaidub]`, partial-source failure still returns other source, no results error.
  - **yts**: search query/year handling, release grouping/sorting by seeds, magnet selection path, stream fallback selection behavior, series pack-vs-episodes path, “watch only”/no-download cases (mocked).
- Keep tests deterministic (mock `httpx`/scraper/prompts/cache as needed).

## Out of scope
- Live/manual playback or real-site checks (maintainer-handled).
- Changing extension behavior except tiny testability hooks if absolutely needed.

## Acceptance criteria
- [x] `eiga-extensions` tests cover the key behaviors from old provider tests.
- [x] `cd /home/karthi/Projects/eiga-extensions && PYTHONPATH=/home/karthi/Projects/eiga-cli /home/karthi/Projects/eiga-cli/.venv/bin/python -m unittest discover -s tests -v` passes.
- [x] Core tests still pass: `cd /home/karthi/Projects/eiga-cli && PYTHONPATH=. .venv/bin/python scripts/verify.py --skip-bundle`.

## Notes
- Prefer adapting old assertions to the new extension API (`run(ctx,args) -> MediaRequest`) rather than copying old provider class structure.

## Implementation
- Added `regression_support.py` plus per-source regression suites in `eiga-extensions/tests/`:
  `test_moviesda_regression.py`, `test_isaidub_regression.py`,
  `test_dubbed_regression.py`, and `test_yts_regression.py`.
- Ported the old provider assertions to `ctx`/`run(...) -> MediaRequest` coverage:
  search validation, catalogue path selection, pagination/cache, latest listings,
  dubbed English/year filtering, source merging/failure handling, YTS release
  grouping/seeds, magnet vs web-stream choices, series packs/episodes, and
  watch-only fallback paths.
- All network access uses `httpx.MockTransport`; prompts, player probes, and
  caches are mocked or use temporary directories. No live-site checks were added.
- Removed an accidental duplicate dubbed partial-failure test while extending
  that suite.
