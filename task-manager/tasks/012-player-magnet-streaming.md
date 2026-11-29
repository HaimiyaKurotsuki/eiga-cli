# Task: Stream magnets in eiga-player and keep downloads out of it
- **Status:** DONE
- **Created:** 2026-11-29
- **Completed:** 2026-11-29

## Objective
`eiga-player 0.2.3` added local magnet streaming through a bundled `libtorrent`
engine. Adopt it and split the two intents:

- `--play/-p`: a chosen **Magnet stream** is passed to `eiga-player`, which
  streams it locally. The OS torrent app is no longer the normal path.
- `--download/-d`: the magnet is opened directly in the default system torrent
  app. `eiga-player` is a playback tool and must not be started for downloads.

## Implementation
- `pyproject.toml`: pin `eiga-player==0.2.3`; require Python `>=3.10,<3.14`
  because 0.2.3 pins `libtorrent==2.0.14`, which has wheels only up to CPython
  3.13. `.python-version` moved to `3.13`; `uv.lock` refreshed.
- `src/media.py`:
  - `process()` routes a magnet to `download()` in download mode and to
    `_play("magnet")` in play mode.
  - `download()` sends magnets to the new `_open_torrent()` helper, which uses
    `webbrowser.open()` (the OS handler) and reports a copyable link if no
    handler is registered. `eiga-player` is never invoked.
  - Play mode keeps `--kind magnet`, so 0.2.3 streams it locally and only falls
    back to the OS handler on its own failure.
- `eiga-cli.spec`: collect the new `eiga_player.browser_page` and
  `eiga_player.torrent.*` modules plus the `libtorrent` extension. Termux builds
  skip the engine and use the OS handler.
- `scripts/install_build_deps.py`: install the player without dependencies as
  before, then install its `libtorrent` requirement on targets with a compatible
  wheel; Termux uses `--ignore-requires-python` and skips the engine.
- `scripts/check_bundle.py`: verify the new player/torrent modules and require
  `libtorrent/` in every target except Termux.
- `.github/workflows/release.yml`: build the manylinux binaries with CPython
  3.13 instead of 3.14.
- `install.sh`: skip `libtorrent` on Termux via
  `uv sync --no-install-package libtorrent`.
- `tests/test_media.py`: play-mode magnet goes to the player as `--kind magnet`;
  download-mode magnet goes to `webbrowser.open` without touching the player;
  a missing handler returns `False` and prints the magnet.
- Docs updated: `README.md`, `AGENT.md`, `CONTRIBUTING.md`, `docs/README.md`,
  `docs/architecture.md`, `docs/cli.md`, `docs/providers.md`,
  `docs/open-questions.md` (decisions 25/26/29), `docs/verification.md`
  (113 tests).

## Verification
`.venv/bin/python -m unittest discover -s tests` — 113 tests, OK, on CPython
3.13.18 with `eiga-player 0.2.3` and `libtorrent 2.0.14`.
