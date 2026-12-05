# Task: Post-refactor wrap-up, release notes, and manual/live validation plan
- **Status:** DONE
- **Created:** 2026-12-05
- **Completed:** 2026-12-05
- **Priority:** P1 (do after 017-021)

## Objective
Finish the post-refactor wrap-up: run offline verification, do a final consistency audit, produce release/migration notes, and prepare a maintainer-run manual/live test checklist. Manual/live testing is performed by the maintainer (not the agent).

## Context (fresh-session)
- Extension-runtime refactor is implemented.
- Core repo: `/home/karthi/Projects/eiga-cli` (source-neutral runtime/SDK, extension loader, core config v2).
- Extensions repo: `/home/karthi/Projects/eiga-extensions` (`moviesda`, `isaidub`, `dubbed`, `yts`).
- Expected completed tasks before this: 017-021.
- Do **not** run live-site/manual playback/download tests in automation.

## Scope (agent does)
1. **Offline verification (both repos)**
   - `eiga-cli`:
     - `PYTHONPATH=. .venv/bin/python -m compileall -q main.py eiga_cli src scripts`
     - `PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v`
     - `PYTHONPATH=. .venv/bin/python scripts/verify.py --skip-bundle`
     - `PYTHONPATH=. .venv/bin/python scripts/bump_version.py --check`
     - smoke: `--help`, `--list-extensions`, `--extension-info moviesda`, `moviesda --help`, `isaidub --help`, `dubbed --help`, `yts --help`
   - `eiga-extensions`:
     - `PYTHONPATH=/home/karthi/Projects/eiga-cli /home/karthi/Projects/eiga-cli/.venv/bin/python -m unittest discover -s tests -v`

2. **Final audit**
   - Confirm core is source-neutral (no site/provider-specific selectors/domains/endpoints in `eiga_cli/` or `config/config.json`).
   - Find stale old-flag/provider-era references in README/AGENT/docs/scripts/CI/install text.
   - Confirm docs match actual CLI/config behavior and extension workflow.
   - Confirm task-manager statuses for 017-021 and INDEX are accurate.

3. **Produce wrap-up artifacts (docs/notes)**
   - Release notes / changelog draft (breaking changes + migration summary).
   - Migration notes (old flags/config -> extension commands + `extensions_dir` + extension install path).
   - Final status report: completed, verified, risks, deferred items.
   - Maintainer manual/live test checklist (see below).

## Manual/live tests (maintainer does)
Prepare a checklist with commands/cases; maintainer executes:

### Core/runtime
- [ ] `eiga-cli --help` / `--list-extensions` / `--extension-info <id>` work on a clean setup.
- [ ] Missing/invalid extensions dir shows clear guidance (no crash).
- [ ] `--play` and download default both work for at least one extension result.

### moviesda
- [ ] `eiga-cli moviesda -s <known title> -y <year>` search/select/resolve works.
- [ ] `eiga-cli moviesda --latest` works.
- [ ] Download works (yt-dlp/ffmpeg/browser path as applicable).

### isaidub
- [ ] `eiga-cli isaidub -s <title> -y <year>` (dubbed default) works.
- [ ] `eiga-cli isaidub --english -s <title> -y <year>` works.

### dubbed
- [ ] `eiga-cli dubbed -s <title>` merges sources and selected source resolves.
- [ ] Partial source failure still shows other source results.

### yts
- [ ] `eiga-cli yts -s "<movie>" -y <year>` movie flow works.
- [ ] Series flow: packs vs episodes selection works.
- [ ] Magnet download handoff works (no player started).
- [ ] `--play` magnet stream/web stream choices work as expected.

### Packaging/smoke (optional but recommended)
- [ ] Built binary: `--help`, `--player-version`, `--list-extensions`.
- [ ] Windows/Linux install script paths make sense for extensions dir.

## Acceptance criteria
- [x] Offline verification commands pass in both repos.
- [x] No stale user-facing old-flag docs remain (except clearly marked historical/migration notes).
- [x] Release notes + migration notes + maintainer live-test checklist are written.
- [x] Final status report lists risks/deferred items (live checks deferred to maintainer).

## Implementation / report
- Offline verification (eiga-cli): `compileall`, `unittest -v` (87 passed), `scripts/verify.py --skip-bundle` (passed: unittest/compileall/version/neutrality/import-boundary), `scripts/bump_version.py --check` (0.6.9 consistent). Smoke: `--help`, `--list-extensions`, `--extension-info moviesda`, and `moviesda/isaidub/dubbed/yts --help` all behaved as expected.
- Offline verification (eiga-extensions): `PYTHONPATH=/home/karthi/Projects/eiga-cli /home/karthi/Projects/eiga-cli/.venv/bin/python -m unittest discover -s tests -v` (55 passed).
- Audit: core remains source-neutral (`eiga_cli/` + `config/config.json` contain no site/provider terms; verify neutrality check passes). No `from src`/`import src` in `eiga_cli/` or `main.py`. No stale `eiga-search-py`/`#eiga` references found.
- Docs/UX fixes: added `docs/release-notes.md` (breaking changes draft). Updated `docs/open-questions.md` to mark release/migration notes done and point to the docs. Labeled `manual_checks.md` as historical pre-extension transcript (already present) and kept command-mapping docs (`docs/migration.md`, `docs/extension-runtime-refactor-plan.md`) clearly labeled as migration/historical.
- Task-manager: marked 019 and 022 DONE; INDEX updated (017-022 now DONE).

## Risks / deferred (maintainer-run)
- No live site/manual playback/download/packaging smoke was run (explicitly deferred). Real site behavior (moviesda/isaidub/yts layout changes, selectors, stream availability) may drift.
- Bundled binary/build smoke (`dist/eiga-cli --help/--player-version/--list-extensions`) and install-script end-to-end were not executed here; checklist below covers them.
- Windows/Termux install paths and WebView2/WebKit/browser fallback are environment-specific and need manual confirmation.

## Suggested new-chat prompt
Use this prompt in a fresh chat:

```text
Post-refactor wrap-up for eiga-cli extension runtime (tasks 017-021 are done). Do NOT run live/manual site or playback/download tests.

Repos:
- /home/karthi/Projects/eiga-cli
- /home/karthi/Projects/eiga-extensions

1) Offline verification
- In eiga-cli: run compileall, unittest, scripts/verify.py --skip-bundle, scripts/bump_version.py --check, and smoke CLI commands (--help, --list-extensions, --extension-info moviesda, moviesda/isaidub/dubbed/yts --help).
- In eiga-extensions: run unittest suite with PYTHONPATH=/home/karthi/Projects/eiga-cli.

2) Final audit
- Confirm core is source-neutral (no site/provider-specific logic in eiga_cli/ or config/config.json).
- Find/fix stale old-flag/provider-era references in docs/scripts/CI/install/user-facing text (keep migration/historical notes clearly labeled).
- Confirm README/AGENT/docs match actual behavior.
- Confirm task-manager 017-021 statuses and INDEX are accurate.

3) Deliverables
- Add/update release notes draft (breaking changes).
- Add/update migration notes (old flags/config -> extension commands + extensions_dir).
- Add a maintainer manual/live test checklist (core, moviesda, isaidub, dubbed, yts, packaging smoke).
- Report: what passed, what changed, risks, deferred items.

Keep changes minimal; don’t touch unrelated files.
```
