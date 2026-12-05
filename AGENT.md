# Agent notes

Python 3.10–3.13 source-neutral terminal CLI runtime (`main.py` → `eiga_cli.app`). Site/source logic lives in external extensions (default dev path: `../eiga-extensions`).

## Layout
- `eiga_cli/` — runtime/core package (`app.py`, `cli.py`, `config.py`, `media.py`, `player.py`, `extensions/`, `api/`).
- `eiga_cli/api/` — public extension SDK (types, errors, fetch/crawl/resolve/prompts/cache helpers).
- `eiga_cli/extensions/` — manifest loading, registry, context, dependency/order handling, and `install/list/update/remove` manager.
- `config/config.json` — core config v2 (`extensions_dir`, download/headers/cache, per-extension settings). No site domains/endpoints.
- `src/` — deprecated compatibility shims for older imports (removed in 0.8.0); re-exports only, no logic.
- `tests/` — offline runtime/SDK tests (`unittest`, mock transports).

## Rules
- Keep core source-neutral (no site names/selectors/endpoints in `eiga_cli/` or core config).
- Extensions return `MediaRequest`; core owns play/download decisions and player handoff.
- Prove site scraping changes in extension repos/lab first, then port to extension code.
- Don’t overwrite unrelated uncommitted files (`docs/extension-runtime-refactor-plan.md`, task-manager files may be user-owned).
- Update docs/tests when behavior changes.
- Version bumps go through `scripts/bump_version.py --set`; `--check` must pass.

## Verify
```bash
.venv/bin/python scripts/verify.py --skip-bundle
.venv/bin/python -m unittest discover -s tests
.venv/bin/python scripts/bump_version.py --check
```

Extension smoke (from this repo):
```bash
.venv/bin/python main.py --list-extensions
```
