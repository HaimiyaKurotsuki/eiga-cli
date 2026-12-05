# Task: Add extension starter template and authoring guide
- **Status:** DONE
- **Created:** 2026-12-04
- **Completed:** 2026-12-05
- **Priority:** P1

## Objective
Make it easy for a new contributor (or AI agent) to create a working extension without reading core internals.

## Context (fresh-session)
- Core docs exist (`docs/extensions.md`, `docs/extension-api.md`, `docs/extension-manifest.md`) but are brief.
- Working reference extensions exist in `/home/karthi/Projects/eiga-extensions` (`moviesda` simplest, `yts` most complex).
- Current runtime contract:
  - manifest: `eiga-extension.json`
  - entrypoint: `register(registry)`
  - handler: `async def run(ctx, args) -> MediaRequest`
  - SDK: `from eiga_cli.api import ...`

## Scope
- Add a minimal **starter extension template** (copy-paste) in docs and/or a template folder (decide location; keep it simple).
- Write a step-by-step "hello extension" guide:
  1. create folder + manifest
  2. register command + args
  3. use `ctx.http/scraper/prompts/cache`
  4. return `MediaRequest`
  5. load via `--extensions-dir` / `--list-extensions`
- Document common patterns and pitfalls:
  - command/alias naming, config defaults (`ctx.settings`), caching keys
  - errors (`NoResultsError`, `ScrapeError`)
  - safe headers/referer, `kind` values (`media`/`stream`/`magnet`)
  - "do not call player/download directly"
- Add a "read this first" path for contributors/AI in docs index.

## Out of scope
- Building a full extension marketplace/installer (separate task).

## Acceptance criteria
- [x] A new contributor can follow docs to create a basic extension that appears in `eiga-cli --list-extensions` and runs.
- [x] Docs include one minimal working example and point to real reference extensions.
- [x] `docs/README.md` links the starter guide clearly.

## Notes
- Keep docs aligned with actual code (API names/signatures).

## Implementation
- Added a copy-paste starter template at `docs/examples/hello/` (`eiga-extension.json` + `eiga_ext_hello/__init__.py`).
- Added `docs/extension-starter.md` with the step-by-step "hello extension" flow, `ctx` usage, common patterns/pitfalls, and pointers to real reference extensions (`moviesda` simplest, `yts` most complex).
- Linked the starter guide prominently from `docs/README.md` and `docs/extensions.md` as the "read this first" path for extension authors.
