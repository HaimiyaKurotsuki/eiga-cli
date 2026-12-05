# Open questions / remaining work

## Remaining (non-live/manual)

- Tighten extension SDK docs with more examples (caching keys, remote config helpers, error patterns).
- Add a curated extension index/registry (signing, discovery, version resolution); the MVP path is `eiga-cli extensions install` (see `docs/extension-distribution.md`).
- Remove the `src/*` shims in 0.8.0 (and drop `src*` from packaging).
- Run maintainer live/manual playback + packaging smoke before release (see [manual-verification.md](manual-verification.md)).

## Explicitly deferred (maintainer-handled)

- Live site/manual playback verification.
- Real extension endpoint adjustments caused by upstream site changes.
