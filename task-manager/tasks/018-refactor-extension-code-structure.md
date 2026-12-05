# Task: Refactor extension code structure for readability
- **Status:** DONE
- **Created:** 2026-12-04
- **Completed:** 2026-12-04
- **Priority:** P1 (after 017)

## Objective
Split the currently compact single-file extension implementations into small, readable modules without changing behavior.

## Context (fresh-session)
- Extensions were ported quickly during the runtime refactor and currently live mostly in one file each:
  - `/home/karthi/Projects/eiga-extensions/moviesda/eiga_ext_moviesda/__init__.py` (107 lines)
  - `/home/karthi/Projects/eiga-extensions/isaidub/eiga_ext_isaidub/__init__.py` (110 lines)
  - `/home/karthi/Projects/eiga-extensions/dubbed/eiga_ext_dubbed/__init__.py` (61 lines)
  - `/home/karthi/Projects/eiga-extensions/yts/eiga_ext_yts/__init__.py` (436 lines, densest)
- Manifests point to module + `register` entrypoint (`eiga-extension.json`).
- Task 017 should land first so behavior is locked by tests.

## Scope
- Refactor internal layout per extension (keep public entrypoint working):
  - `moviesda`: split into e.g. `provider.py`/`search.py`/`resolve.py` (names flexible) + thin `__init__.py` exporting `register`.
  - `isaidub`: similar split.
  - `dubbed`: small split only if it improves clarity (may stay mostly small).
  - `yts`: split by responsibility (search, parsing, series/episode flow, stream selection, torrent links, entrypoint).
- Preserve command names/aliases/flags and returned `MediaRequest` behavior.
- Keep manifests valid (or update module/entrypoint only if needed).

## Out of scope
- Feature changes, new sources, or live-site fixes.
- Live/manual playback verification (maintainer-handled).

## Acceptance criteria
- [x] Each extension has readable module structure; no 400-line monolith for YTS.
- [x] `register()` entrypoints still load via manifests.
- [x] `cd /home/karthi/Projects/eiga-extensions && PYTHONPATH=/home/karthi/Projects/eiga-cli /home/karthi/Projects/eiga-cli/.venv/bin/python -m unittest discover -s tests -v` passes.
- [x] `cd /home/karthi/Projects/eiga-cli && PYTHONPATH=. .venv/bin/python main.py --list-extensions` shows all 4 commands.

## Notes
- Favor small pure helpers for parsing/selection decisions to make tests easy.

## Implementation
- `moviesda`: split into `settings.py` (domain/endpoint/catalogue root) and
  `search.py` (validation + catalogue listing); `__init__.py` keeps `run`,
  parser configuration and `register`.
- `isaidub`: same split with `settings.py` and `search.py`; entrypoint keeps
  `run`, `list_dubbed_for_dependency`, parser configuration and `register`.
- `dubbed`: small split into `models.py` (`TaggedLink`) and `search.py`
  (validation + combined source gathering); entrypoint keeps `run`/`register`.
- `yts`: split into `models.py`, `settings.py`, `search.py`, `parsing.py`,
  `selection.py`, `streams.py`, `series.py`, and a thin `__init__.py` that
  orchestrates the flow. The largest module is 123 lines; the entrypoint is
  108 lines.
- Package-level names used by existing tests and by the `dubbed` dependency
  remain re-exported, and interactive helpers are still resolved through the
  package namespace where tests patch them.
- No command names, aliases, flags, manifests, or `MediaRequest` behavior
  changed; all 55 extension tests still pass.
