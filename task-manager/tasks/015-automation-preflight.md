# Task: Automation preflight and release consistency
- **Status:** DONE
- **Created:** 2026-11-30
- **Completed:** 2026-11-30

## Objective
Add PR CI, make release binaries match the released commit, and stop version
drift across the four files that carry the CLI version.

## Implementation
- `.github/workflows/ci.yml`: offline tests, `compileall` and version checks on
  Python 3.10 and 3.13 for pull requests and pushes; bot and `[skip ci]` commits
  are ignored, as are config-only pushes.
- `scripts/bump_version.py`: single owner of `pyproject.toml`, `src/config.py`,
  `PKGBUILD` and `uv.lock`, with `--set` for releases and `--check` for CI.
  The stale `uv.lock` version (`0.6.8`) is corrected to `0.6.9`.
- `.github/workflows/release.yml`: uses `bump_version.py`, stages `uv.lock`,
  checks out the release tag (or `release_commit` on resume) in build and
  release jobs, and publishes a generated `SHA256SUMS`.
- `install.sh` / `install.ps1`: run `check_bundle.py` and the three smoke flags
  before copying the binary; Termux skips only the libtorrent archive check.
- `scripts/verify.py`: one command for tests, compileall and version checks,
  plus archive/smoke checks when a `dist/` binary exists.
- `.github/dependabot.yml`: weekly pip and GitHub Actions update PRs.
- `uninstall.ps1`: Windows counterpart to `uninstall.sh`.
- Release `pkgbuild` job: verifies the tagged source archive hash and pins it
  in `PKGBUILD` after publishing; bumps reset it to `SKIP` first.
- `tests/test_scripts.py`: verifies bump/check and checksum handling, the
  spec/bundle-guard module list, mocked archive-guard outcomes, and mocked
  dependency installs for normal and Termux targets.
- Docs and `AGENT.md`: record the new checks, 129 tests, `main` as the default
  branch, and the removal of the old Termux binary claims.

## Verification
- `.venv/bin/python -m unittest discover -s tests` — 129 tests, OK.
- `.venv/bin/python -m compileall -q main.py src scripts` — OK.
- `.venv/bin/python scripts/bump_version.py --check` — 0.6.9 in all four files.
- `.venv/bin/python scripts/check_bundle.py dist/eiga-cli linux-x86_64` — OK.
- `.venv/bin/python scripts/verify.py --binary dist/eiga-cli --target linux-x86_64` — OK.
