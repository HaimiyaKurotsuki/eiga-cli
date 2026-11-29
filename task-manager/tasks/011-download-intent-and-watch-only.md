# Task: Honor download intent and label watch-only YTSRS titles
- **Status:** DONE
- **Created:** 2026-11-29
- **Completed:** 2026-11-29

## Objective
Download is the CLI default. YTSRS movies/episodes with a magnet were asking a
Magnet stream / Web stream question even in download mode, and titles with no
download were not clearly identified. Apply the policy: download goes straight
to the magnet, only `--play` offers both streams, and no-download titles are
labelled `[watch only]` and open Web stream when selected.

## Implementation
- `src/providers/base.py` / `main.py`: `ProviderRequest` gained `download=True`,
  populated from `ArgParse.download`, so providers see the play/download intent.
- `src/providers/yts/provider.py`:
  - Movie and file-episode paths ask `_choose_stream()` only when
    `download=False` and a standalone embed exists; download mode takes the
    magnet with no prompt or stream preflight.
  - Movies/episodes with no magnets print `[watch only] No download available;
    opening Web stream.` and go straight to `_stream_fallback()`.
  - Episodes whose strip has no standalone file (`f:false`) get a `[watch only]`
    suffix in the picker; unavailable (`a:false`) and normal entries keep plain
    titles.
- `tests/test_main.py` / `tests/test_providers_yts.py`: cover play intent
  propagation, download-mode magnet path with no stream prompt, play-mode
  choice, watch-only labels and automatic Web stream.
- Docs updated: `README.md`, `AGENT.md`, `docs/architecture.md`, `docs/cli.md`,
  `docs/providers.md`, `docs/open-questions.md` (decisions 21/28),
  `docs/verification.md` (111 tests).

## Verification
`.venv/bin/python -m unittest discover -s tests` — 111 tests, OK.
