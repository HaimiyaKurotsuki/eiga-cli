# Task: Codebase cleanup and organization pass
- **Status:** DONE (Phases 1–5)
- **Created:** 2026-12-06
- **Priority:** P2 (refactor/cleanup, no behavior change)
- **Baseline:** 87 tests pass; `scripts/verify.py --skip-bundle` passes on 2026-12-06.

## Objective
Remove dead/unused code, duplicated test fixtures, stale research output, and
superseded docs — then reorganize what remains — without changing CLI, runtime,
packaging, or public extension-SDK behavior.

The work is split into safe phases. Phases 1–3 are zero/near-zero behavior risk.
Phases 4–5 are decisions or version-gated and must not be mixed into the safe
cleanup commits.

## Context (fresh-session)
- Runtime/core package: `eiga_cli/` (25 Python files, ~2,509 lines).
- Deprecated compatibility package: `src/` (~109 lines) — documented for removal
  in **0.8.0**, current package version is **0.6.9**.
- Tests: `tests/` (~1,292 lines, 87 tests, `unittest`, offline only).
- Source extensions live in the separate repo `../eiga-extensions`; current
  in-repo extensions import only `eiga_cli.api` names:
  `Link`, `MediaRequest`, `Scraper`, `CatalogueCache`, `CrawlSpec`,
  `collect_catalogue`, `ResolveSpec`, `resolve_chain`, `resolve_all`,
  `add_search_args`, `choose_link`, `ChoiceSelectors`.
- `lab/` is tracked research (22 files, ~2.9 MB, 1,159 lines) for the old YTS
  scraper. The implementation now lives in `eiga-extensions/yts`.
- Historical docs currently shipped: `docs/extension-runtime-refactor-plan.md`
  (1,228 lines), `docs/providers.md`, root `manual_checks.md`.
- Generated untracked artifacts in the working tree: `build/` (~65 MB),
  `dist/` (~39 MB), `eiga_cli.egg-info/`, `__pycache__/`, `.pytest_cache/`.

## Guardrails
- Do not change user-visible behavior, flag semantics, output text, or exit codes.
- Do not remove public `eiga_cli.api` names in this task. SDK v1 compatibility is
  a separate version/API-break decision.
- Keep core source-neutral (no site names/domains/selectors in `eiga_cli/` or
  `config/config.json`).
- Keep `src/*` shims until the 0.8.0 decision (Phase 5).
- Do not delete or rewrite historical `task-manager/tasks/*` files.
- One logical cleanup per commit so any regression can be reverted cheaply.

---

## Phase 1 — Zero-risk code hygiene (safe now)

### 1A. Remove unused imports
Verified unused by AST/reference scan; no call sites exist.

| File | Remove | Evidence |
|---|---|---|
| `eiga_cli/app.py` | `EMBEDDED_PLAYER_VERSION` | only imported, never referenced |
| `eiga_cli/cli.py` | `sys` | only imported, never referenced |
| `eiga_cli/api/fetch.py` | `unquote` | only imported, never referenced |
| `eiga_cli/api/remote.py` | `Path` | only imported, never referenced |
| `eiga_cli/api/source.py` | `field` | only imported, never referenced |
| `eiga_cli/extensions/loader.py` | `ApiMismatchError` | only imported; see Phase 2 (either use it or drop it) |
| `tests/test_scraper.py` | `Link` | only imported, never asserted directly |

### 1B. Remove dead internal aliases/fields
Verified there are no readers outside their definition.

| Item | Location | Action |
|---|---|---|
| `_api_compatible = api_compatible` | `eiga_cli/extensions/loader.py` | delete alias (nothing imports it) |
| `GlobalArgs.command`, `GlobalArgs.command_argv` | `eiga_cli/cli.py` | delete fields; always set to `None`/`[]` and never read |
| `Config.cache_path` | `eiga_cli/config.py` | delete unused compatibility alias |
| `from eiga_cli.version import *` | `src/version.py` | delete wildcard import; explicit imports below already cover it |
| `source_type` loop variable | `eiga_cli/extensions/manager.py` (`update`) | discard/rename to `_source_type`; value is never read |
| `ttl_seconds` parameter | `eiga_cli/api/remote.py` | dead parameter. Decide: implement TTL check (preferred, internal-only) or remove only at an API-break release. Do not silently keep an unused public param. |

### 1C. Clean generated working-tree artifacts
These are already covered by `.gitignore`; removing them only cleans the local
checkout and reclaims space.

```bash
rm -rf build dist eiga_cli.egg-info .pytest_cache __pycache__ lab/__pycache__
find . -name '__pycache__' -type d -not -path './.venv/*' -not -path './.git/*' -prune -exec rm -rf {} +
```

Verify `git status --short` stays clean (no tracked file is removed by this step).

---

## Phase 2 — Readability / de-duplication (no behavior change)

### 2A. Centralize header sanitization
The same CR/LF + string-type check is copy-pasted in:
- `eiga_cli/config.py` → `_clean_headers`
- `eiga_cli/app.py` → extension defaults + final `MediaRequest` headers
- `eiga_cli/media.py` → `_header_lines`
- `eiga_cli/player.py` → `build_player_argv`

Plan: add one internal helper in `eiga_cli/utils.py` (for example
`safe_header_items(headers) -> list[tuple[str, str]]`) and call it from those
four places. Keep the current filtering rules identical.

### 2B. Formalize extension manifests
`eiga_cli/app.py` currently attaches a dynamic attribute
(`load_result.registry.manifests = ...`) and guards it with `hasattr(...)`.
Plan: make the manifest map a real field (on `ExtensionRegistry` or
`ExtensionLoadResult`) populated by the loader, and remove the `hasattr` guard.

### 2C. Make `ApiMismatchError` meaningful
`ApiMismatchError` is exported but never raised; API mismatches currently raise
plain `ExtensionError`. Because `ApiMismatchError` subclasses `ExtensionError`,
raising it in `extensions/loader.py` and `extensions/manager.py` keeps existing
`except ExtensionError` behavior while making the public error class useful.

### 2D. Consolidate duplicated test fixtures
`tests/test_cli_runtime.py` and `tests/test_extensions.py` create nearly
identical demo-extension trees; `tests/test_extension_installer.py` has a third
variant. Plan: add a non-test helper module (for example `tests/support.py`) with
a `write_demo_extension(...)` helper and reuse it. Keep the installer's
counter-based module naming where it is needed.

### 2E. Remove redundant pre-scan in `app.main` (optional, low priority)
`app.main` scans `argv` for `--extensions-dir` / `--no-extensions`, then calls
`_extract_globals(argv)` which already does the same extraction. Plan: reuse the
first `_extract_globals` result. Confirm the early `extensions ...` subcommand
path still behaves identically for `--play`/`--download` combinations.

### 2F. Optional organization (do only if tests stay unchanged)
- Split `eiga_cli/extensions/manager.py` (603 lines) into focused modules
  (state file I/O, source preparation/copy, install/update/remove, CLI) if the
  result stays easy to follow. This is optional and should be a separate commit.
- De-duplicate the player module list in `eiga-cli.spec` and
  `scripts/check_bundle.py` via a shared `scripts/player_modules.py`. The current
  duplication is intentional and contract-tested; only do this if the shared
  import works under PyInstaller spec execution.
- `eiga_cli/extensions/__init__.py` currently eagerly re-exports internals that
  nothing imports. Either keep it as a convenience surface or reduce it to a
  docstring; do not treat it as public API.

---

## Phase 3 — Repo and documentation cleanup

### 3A. Remove obsolete research directory
`lab/` is not imported by the package, tests, scripts, spec, or CI. The YTS work
it documents is implemented in `../eiga-extensions/yts`.

Recommended:
```bash
git rm -r lab
```
If the analysis note must be kept, move only `lab/yts_analysis.md` to
`docs/archive/yts-analysis.md` first, then delete the rest. Do not keep the
captured `lab/output/*.html`/`*.js` files — they are large, stale, and
reproducible from the source site.

### 3B. Remove/archive historical docs
Recommended deletion (git history preserves them):
- `docs/extension-runtime-refactor-plan.md` — 1,228-line implemented plan.
- `docs/providers.md` — legacy naming note superseded by `extensions.md`.
- `manual_checks.md` — pre-extension console-transcript.

Before deleting, move any still-open decisions into `docs/open-questions.md`.
If the maintainer wants a visible design record, use `docs/archive/` instead and
update links — but do not leave them mixed into the current docs index.

### 3C. De-duplicate manual checklists
`docs/manual-verification.md` (204 lines) and
`docs/maintainer-live-test-checklist.md` (61 lines) overlap heavily.

Plan: keep `docs/manual-verification.md` as the single maintainer checklist and
fold in the small core/extension-specific items from the post-refactor checklist.
Delete `maintainer-live-test-checklist.md` and update every link.

### 3D. Prune and re-index docs
- Remove the "Completed in this refactor pass" section from
  `docs/open-questions.md`; keep only remaining/deferred work.
- Collapse the duplicate "Read this first" + "Runtime docs" link lists in
  `docs/README.md` into one current-docs list plus one historical list.
- Update `README.md`, `AGENT.md`, `CONTRIBUTING.md`, `docs/README.md`, and
  `docs/migration.md` links for deleted/archived files.
- Run a link check: `git grep -n` for each removed filename.

---

## Phase 4 — Public API decisions (do not remove without approval)

These names are unused by this repo and by the current `eiga-extensions`
checkout, but they are exported from `eiga_cli.api` and may be used by
third-party extensions. Keeping them is safer than breaking SDK v1.

| Symbol | Current use | Recommended action |
|---|---|---|
| `RequestOptions` | docs only; never constructed | Keep for v1, mark as candidate for next API break |
| `resolve_all` | docs only; not called | Keep: documented non-interactive helper |
| `is_secure_url` | tests + `src.utils` shim only | Keep until `src/` removal, then reassess |
| `LatestSelectors` / `Scraper.latest` | no in-repo callers | Keep; public scraper surface |
| `ApiMismatchError` | never raised | Use it (Phase 2C), do not remove |
| `NoResultsError` | docs/example extension | Keep; useful SDK error type |

Deliverable for this phase: add a short "intentionally kept for API v1" note to
`docs/extension-api.md` so future cleanup passes do not re-flag these.

---

## Phase 5 — 0.8.0 release: remove legacy `src/` shims (APPROVED)

**Approved 2026-12-06.** This is a deliberate 0.8.0 breaking change and must be
its own release commit, separate from Phases 1–4. Pre-Phase-5 baseline:
version **0.6.9**, **87 tests OK**, last cleanup commit `4e51f0f`.

### 5.0 Preconditions and safety

- [x] Code/docs working tree clean. Only the unrelated `task-manager/` changes
      may be present; they are never staged into the Phase 5 commit.
- [x] Baseline gate green before starting: unittest (87 OK),
      `scripts/verify.py --skip-bundle`, `scripts/bump_version.py --check`.
- [x] Downstream check: the reference `eiga-extensions` repo has **0** `src.*`
      imports (21 files use `eiga_cli.api`), so no reference extension breaks.
- [x] Rollback: Phase 5 is one commit, so `git revert <sha>` restores 0.7-era
      behavior. The untracked/modified `task-manager/` files are untouched by
      that revert.

### 5.1 Version bump to 0.8.0

- Run `python scripts/bump_version.py --set 0.8.0`. It updates exactly:
  `pyproject.toml`, `eiga_cli/config.py` (`USER_AGENT`), `PKGBUILD` (`pkgver`),
  `uv.lock` (root `eiga-cli` entry).
- `scripts/bump_version.py --check` must report consistency across 4 files.
- Do **not** tag, publish, or push a release; that stays maintainer-gated.

### 5.2 Remove the shim package and its contract test

- `git rm -r src` — 12 tracked files: `README.md`, `__init__.py`,
  `argparser.py`, `cache.py`, `config.py`, `logger.py`, `media.py`, `player.py`,
  `scraper.py`, `utils.py`, `version.py`, `providers/__init__.py`.
- `git rm tests/test_compat_shims.py` — 4 tests, so the suite drops
  **87 → 83**.
- Leave `tests/test_player.py` alone: its `src/eiga_player` check asserts a
  vendored dir never exists and still passes after removal.

### 5.3 Packaging

- `pyproject.toml` `[tool.setuptools.packages.find]`: set
  `include = ["eiga_cli*"]`; delete the `src*` compatibility comment.

### 5.4 Remove `src` from verification/CI/docs commands

- `scripts/verify.py`: drop `"src"` from the `compileall` argument list. Keep
  the import-boundary check, but retarget its comment/message from "core must
  not import the deprecated shims" to "no stale legacy `src.*` imports"; it
  still scans `main.py` + `eiga_cli/`.
- `.github/workflows/ci.yml`: drop `src` from `compileall` (line ~48); update
  the boundary step message (line ~60) the same way.
- `CONTRIBUTING.md`: remove `src` from the 4 `compileall` snippets
  (lines ~129, ~134, ~167, ~181).
- `docs/verification.md`: update the `compileall` bullet (line 11), the direct
  command (line 20), and the boundary wording (line 14).

### 5.5 Documentation truth-up

- `docs/migration.md`: rename the section to "Legacy import shims (removed in
  0.8.0)"; keep the old→new table as a migration aid; state that `src.*`
  imports now raise `ModuleNotFoundError` and callers must use `eiga_cli` /
  `eiga_cli.api`; remove the `src/README.md` links.
- `docs/release-notes.md`: say the `src/*` shims were **removed in 0.8.0**
  (not "scheduled"); update the compatibility section to point at the mapping
  table; add a short 0.8.0 breaking-change line.
- `docs/README.md`: historical note stops linking `../src/README.md`; point to
  `migration.md#legacy-import-shims` only.
- `docs/open-questions.md`: delete the "Remove the `src/*` shims in 0.8.0"
  bullet (done).
- `docs/extension-api.md`: change the `is_secure_url` note to "kept as public
  v1; reassess at the next deliberate API break" (the shim trigger is gone).
- `AGENT.md`: delete the `src/` layout bullet.
- `README.md`: update only if the stale-reference audit finds a `src`/version
  reference (currently none).
- Update this task's status/notes when the phase closes.

### 5.6 Stale-reference audit

- `git grep -nE "(^|[^A-Za-z0-9_])src([./*]|\b)"` (excluding
  `task-manager/tasks/`) may only show non-package hits: `eiga-cli.spec`
  loop locals, `src=` HTML attributes in `eiga_cli/api/fetch.py`, and
  `tests/test_player.py`'s negative vendored-path check.
- `git grep -nE "^\s*(from|import)\s+src(\.|\s|$)"` → **no matches**.
- `python -c "import src"` → `ModuleNotFoundError` (expected).

### 5.7 Verification gate (all required)

- `unittest discover` → **83 OK** (87 minus the 4 shim tests).
- `compileall -q main.py eiga_cli scripts` → clean.
- `scripts/verify.py --skip-bundle` → green, including the boundary check.
- `scripts/bump_version.py --check` → **0.8.0** across 4 files.
- Smoke: `--help`, `--list-extensions`, `extensions --help`,
  `--no-extensions --help` all exit 0.
- Cross-repo `eiga-extensions`: **55 tests OK**.
- `git diff --stat` limited to the Phase 5 scope; `task-manager/` not staged.

### 5.8 Commit and close

- One commit: `chore(release): 0.8.0 remove legacy src shims`.
- Expected diff: ~12 deletions (`src/`), 1 test deletion, version files,
  `pyproject.toml`, `scripts/verify.py`, CI, `CONTRIBUTING.md`, and the docs
  listed above.
- Mark this task DONE, tick acceptance criteria, run
  `python3 task-manager/scripts/sync.py` (no drift). Publishing/tagging remains
  a separate maintainer action.

---

## Verification / regression gate

Run after every phase (and always before closing the task):

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
PYTHONPATH=. .venv/bin/python -m compileall -q main.py eiga_cli src scripts
PYTHONPATH=. .venv/bin/python scripts/verify.py --skip-bundle
PYTHONPATH=. .venv/bin/python scripts/bump_version.py --check
```

Smoke checks:

```bash
.venv/bin/python main.py --help
.venv/bin/python main.py --list-extensions
.venv/bin/python main.py extensions --help
```

Cross-repo check (do not change extension code unless required by the SDK):

```bash
cd /home/karthi/Projects/eiga-extensions
PYTHONPATH=/home/karthi/Projects/eiga-cli \
  /home/karthi/Projects/eiga-cli/.venv/bin/python -m unittest discover -s tests -v
```

Static hygiene check (optional if `ruff`/`pyflakes` is available):

```bash
uvx ruff check eiga_cli src tests scripts
# or: uvx pyflakes eiga_cli src tests scripts
```

Task-manager consistency:

```bash
python3 task-manager/scripts/sync.py
```

## Acceptance criteria
- [x] Phase 1 unused imports, dead aliases/fields, and generated artifacts are gone.
- [x] Phase 2 helpers replace duplicated header/manifest/test-fixture logic.
- [x] No behavior, CLI output, exit-code, or extension-API change in Phases 1–3.
- [x] `lab/` and the superseded historical docs are removed (or archived with links fixed).
- [x] One canonical maintainer manual checklist remains.
- [x] All docs links resolve; no references to deleted files.
- [x] `eiga_cli.api` public names are unchanged unless a version/API-break is explicitly approved.
- [x] 87+ tests pass; `scripts/verify.py --skip-bundle` and cross-repo extension tests pass.
- [x] `task-manager/scripts/sync.py` reports no drift for this task.
- [x] `git diff` is limited to cleanup; no unrelated feature changes.

## Out of scope
- New features, behavior changes, selector changes, or live-site testing.
- Version bump or `src/` removal unless Phase 5 is explicitly approved.
- Refactoring the separate `eiga-extensions` repository beyond compatibility fixes.
- Deleting historical `task-manager/tasks/*` files.
- Replacing `unittest` with pytest or adding mandatory new dev tooling.

## Suggested commit sequence
1. `chore: remove unused imports and dead internal aliases`
2. `refactor: centralize header sanitization and manifest lookup`
3. `test: consolidate extension test fixtures`
4. `docs: remove superseded historical docs and merge checklists`
5. `chore: remove stale lab and build artifacts`
6. `chore(release): remove 0.8.0 legacy src shims` (only when approved)
