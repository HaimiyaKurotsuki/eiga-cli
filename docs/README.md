# Documentation index

These notes describe **the code that is in this repository**, not planned behavior.
Every factual statement is traceable to a checked-in file; the relevant file is
named in each document. Owner-confirmed intent is labeled as such. Confirmed
decisions and the project owner's answers are collected in
[open-questions.md](open-questions.md).

Scope: this tree has the provider-based CLI described in
`task-manager/tasks/001-change-arci.md` (marked DONE), the `--english` support
from `task-manager/tasks/003-add-english-movies.md` (marked DONE), and the
`--yts` movie/series magnet provider from
`task-manager/tasks/004-add-yts-provider.md` (marked DONE), and the embedded
`eiga-player` merge from `task-manager/tasks/005-add-player.md` and
`task-manager/tasks/006-merge-player-single-binary.md` (both marked DONE).
The player is now consumed as pinned PyPI dependency `eiga-player==0.2.4`
(`task-manager/tasks/007-refactoring-eiga-player.md`); no player source is vendored.
The download/play magnet split is recorded in
`task-manager/tasks/012-player-magnet-streaming.md`, and the 0.2.4 detached-playback
support in `task-manager/tasks/013-player-detached-playback.md`. `pyproject.toml`
declares version `0.6.8`.

| Document | What it covers |
| --- | --- |
| [architecture.md](architecture.md) | Entry point, module map, end-to-end request flow, provider boundary |
| [cli.md](cli.md) | Flags, validation rules, exit codes, examples |
| [providers.md](providers.md) | Provider contract, all four providers, resolution steps, magnets and embedded-player streams, language flags |
| [configuration.md](configuration.md) | Config sources, endpoint templates, refresh/load order, cache paths |
| [verification.md](verification.md) | Test layout, commands, build/release workflow |
| [manual-verification.md](manual-verification.md) | Desktop/device checklist for GUI playback and target-specific fallbacks |
| [open-questions.md](open-questions.md) | Owner-confirmed decisions (no unresolved items) |

User-facing install/usage instructions remain in `README.md`, and contributor
workflow in `CONTRIBUTING.md`. This directory holds internal design notes.

Convention used here: when code changes, update the matching note in the same
change; do not record intentions as if they were implemented behavior.
