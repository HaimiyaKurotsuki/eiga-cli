# Task: Core cleanup and deprecation pass
- **Status:** DONE
- **Created:** 2026-12-04
- **Completed:** 2026-12-04
- **Priority:** P2 (after 017-019)

## Objective
Reduce migration leftovers/confusion while keeping the runtime stable.

## Context (fresh-session)
- Runtime refactor is implemented: core is in `eiga_cli/`, old `src/` mostly contains compatibility shims.
- `src/providers/*` implementation was removed; shim package remains.
- Docs were updated, but historical planning docs still exist (`docs/extension-runtime-refactor-plan.md`) and may confuse new readers.

## Scope
- Audit and clean legacy `src/*` shims:
  - decide which shims remain for compatibility
  - add clear deprecation comments/docs (and removal window) or remove safe-unused ones
- Ensure no core code imports `src.*` (except intentional shim modules themselves).
- Docs cleanup:
  - label `docs/extension-runtime-refactor-plan.md` as historical/implemented plan
  - ensure README/docs index point to current docs, not plan
  - remove stale provider-era references where they imply current behavior
- Confirm packaging/build still includes what is needed (`pyproject`, spec, scripts).

## Out of scope
- Live/manual testing.
- Extension feature work.

## Acceptance criteria
- [x] No `from src.`/`import src.` in `eiga_cli/` or `main.py`.
- [x] Legacy shim status is explicit (kept+deprecated or removed) and documented.
- [x] Docs have a clear "current vs historical" distinction.
- [x] `PYTHONPATH=. .venv/bin/python scripts/verify.py --skip-bundle` passes.

## Notes
- Do not break existing tests that intentionally import `src.*` unless those tests are migrated/updated deliberately.

## Implementation
- Kept `src/*` for one compatibility release, but reduced it to re-export-only
  shims: `cache`, `config`, `logger`, `media`, `player`, `scraper`, `utils`,
  `version`; `providers` is an empty deprecated package and `argparser` keeps
  only the migration-error stub. Removal window: **0.8.0**.
- Documented the shim mapping and removal window in `src/README.md`,
  `docs/migration.md`, `docs/README.md`, `AGENT.md`, `docs/open-questions.md`,
  and as a packaging comment in `pyproject.toml`.
- Migrated core tests (`test_media`, `test_player`, `test_scraper`,
  `test_utils`) to import `eiga_cli` directly; added `tests/test_compat_shims.py`
  to lock the deprecated imports to the same core objects.
- Added a core import-boundary check to `scripts/verify.py` and CI (no
  `from src.*` / `import src.*` in `eiga_cli/` or `main.py`).
- Labeled `docs/extension-runtime-refactor-plan.md` as implemented/historical;
  moved legacy `providers.md` and the plan to a "Historical / legacy" docs
  section; fixed stale provider-era commands in manual docs/CI comments.
- Confirmed packaging still includes `eiga_cli*` and the temporary `src*`
  shims; PyInstaller spec and verification scripts already target `eiga_cli`.
- Verification: 72 tests pass; `scripts/verify.py --skip-bundle` passes
  (unittest, compileall, version, neutrality, import boundary).
