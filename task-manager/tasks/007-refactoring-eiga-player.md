# Task: Refactoring the eiga-player access
- **Status:** DONE
- **Created:** 2026-11-29

## Objective
removing the "In Project eiga-player source code" and make access from "import eiga_player"

## Why:
the official eiga-player is added in the pypi project
so we can simply add with "uv add eiga-player"
and it can able to import and use in this project.

## The problem
using the direct source create the two project maintainable problem
so now the official codes added in the pypi org,
whenever that got update we can simply update here
so this refactoring solve mantainablity

## Task:
you have to plan for what need to solve this problem
once done show the implementation plan
once confirmed then we can start the implementation of the refactoring

u can ask question if u have any doubts.

## Implementation record

- `src/eiga_player/` was removed; the CLI imports `eiga_player` from the pinned
  PyPI dependency `eiga-player==0.1.9`.
- `src/player.py` no longer adds `src/` to `sys.path`; argv mapping, browser-only
  targets and exit-code mapping are unchanged.
- `src/version.py` reads `eiga_player.__version__`, so `--player-version`
  reports the installed package (0.1.9 with the current pin).
- `eiga-cli.spec` collects `hls.min.js` from the installed package and includes
  `eiga_player.main` in its hidden imports; `scripts/check_bundle.py` checks the
  installed module set.
- Tests, README, `docs/`, `AGENT.md` and the earlier task notes were updated,
  and `uv.lock` was refreshed for the exact pin.
