# Open questions / remaining work

## Completed in this refactor pass

- Source-neutral runtime package (`eiga_cli/`) with extension loader/registry/context.
- Public SDK surface (`eiga_cli.api`).
- Core config v2 (`extensions_dir`, no provider domains/endpoints).
- Dynamic CLI commands registered by extensions.
- Ported extensions in `../eiga-extensions`: `moviesda`, `isaidub`, `dubbed`, `yts`.
- Core offline verification + extension repo smoke tests pass.
- Legacy `src/*` imports kept as documented re-export shims through 0.7.x; removal
  is scheduled for 0.8.0.

## Remaining (non-live/manual)

- Tighten extension SDK docs with more examples (caching keys, remote config helpers, error patterns).
- Add a curated extension index/registry (signing, discovery, version resolution); the MVP path is `eiga-cli extensions install` (see `docs/extension-distribution.md`).
- Remove the `src/*` shims in 0.8.0 (and drop `src*` from packaging).
- Run maintainer live/manual playback + packaging smoke before release (see checklist).

## Wrap-up artifacts (this pass)

- Release notes draft: [release-notes.md](release-notes.md).
- Migration notes: [migration.md](migration.md).
- Maintainer live/manual checklist: [maintainer-live-test-checklist.md](maintainer-live-test-checklist.md).
- Old provider-flag -> extension-command mapping is documented in migration/release notes; historical planning docs remain labeled.

## Explicitly deferred (maintainer-handled)

- Live site/manual playback verification.
- Real extension endpoint adjustments caused by upstream site changes.
