# Task: Support eiga-player 0.2.4 detached playback
- **Status:** DONE
- **Created:** 2026-11-29
- **Completed:** 2026-11-29

## Objective
`eiga-player 0.2.4` keeps the 0.2.3 local magnet streaming but changes the CLI
default: playback runs in a detached child so the calling terminal returns as
soon as launch succeeds. Adopt the new default without breaking the merged
one-file binary, where that child re-enters `sys.executable` with the internal
`--_play` flag.

## Implementation
- `pyproject.toml` / `uv.lock`: pin `eiga-player==0.2.4`. The Python range stays
  `>=3.10,<3.14` because 0.2.4 still pins `libtorrent==2.0.14`.
- `main.py`: dispatch both `--_yt-dlp` and `--_play` to
  `src.player.player_main()` before `ArgParse().parse()`. Without the new
  dispatch, the frozen binary's detached child would fail on eiga-cli's parser.
- `src/player.py`: document that a status of 0 now means the background child
  started, not that playback finished; no `--no-detach` is forced, so the
  player's new default is preserved.
- `eiga-cli.spec` / `scripts/check_bundle.py`: collect and verify the new
  `eiga_player.detach` module; bump the build-script/CI comments to 0.2.4.
- `tests/test_main.py`: the `--_play` child bypasses config and argparse.
- `tests/test_player.py`: generated argv keeps the player's default detached
  mode (no `--no-detach`).
- Docs updated: `README.md`, `AGENT.md`, `docs/README.md`,
  `docs/architecture.md`, `docs/cli.md`, `docs/manual-verification.md`,
  `docs/open-questions.md` (decision 30), `docs/verification.md` (115 tests).

## Verification
`.venv/bin/python -m unittest discover -s tests` — 115 tests, OK, on CPython
3.13.18 with `eiga-player 0.2.4` and `libtorrent 2.0.14`. A one-file build was
rebuilt; `check_bundle.py` passes with `eiga_player.detach` in the PYZ.
