# Task: Drop the Termux release build
- **Status:** DONE
- **Created:** 2026-11-30
- **Completed:** 2026-11-30

## Objective
Publish v0.6.9 without the flaky `termux-aarch64` artifact. Keep Termux usable
as a source install, but build and release only for `linux-x86_64`,
`linux-aarch64` and `windows-x86_64`.

## Root cause
The failed v0.6.9 run (GitHub Actions run 46293719694) died in the Termux job
before PyInstaller: `pkg update` picked a random community mirror, and `apt`
aborted with `ncurses-ui-libs` requiring an older `ncurses` than the mirror's
index offered (exit code 100). Since `build` is a required job, the `release`
job was skipped even though the other three binaries were fine. A first retry
also exposed a quoting bug in the attempted mirror pin: single quotes inside
the workflow's `bash -c '...'` ended the outer string, so the container did
nothing and the upload step found no binary.

## Implementation
- `.github/workflows/release.yml`: removed the `termux-aarch64` matrix entry,
  its Docker build step and the mirror workaround; the artifact step now
  downloads three binaries.
- `scripts/check_bundle.py`: only the three release targets remain; every one
  must contain the `libtorrent` engine.
- `eiga-cli.spec`, `README.md`, `AGENT.md`, `docs/architecture.md`,
  `docs/manual-verification.md`, `docs/verification.md` and
  `docs/open-questions.md` (decision 31): describe three published binaries and
  Termux as a source install only. Runtime support for Termux (browser
  fallback, OS torrent handler) is unchanged.

## Verification
- `.venv/bin/python -m unittest discover -s tests` — 115 tests, OK.
- `.venv/bin/python scripts/check_bundle.py dist/eiga-cli linux-x86_64` — OK.
- GitHub Actions run 46296005355 (resumed tag `v0.6.9`) — all three builds and
  the release job passed; `gh release view v0.6.9` shows exactly the three
  versioned assets.
