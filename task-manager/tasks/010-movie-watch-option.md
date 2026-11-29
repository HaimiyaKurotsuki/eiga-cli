# Task: Offer Watch option for YTSRS movies
- **Status:** DONE
- **Created:** 2026-11-29
- **Completed:** 2026-11-29

## Objective
YTSRS movie pages with torrent magnets and a playable `srvMixin` embed only
showed the magnet/release picker, while a series episode with a standalone file
offered a stream choice. Offer the same **Magnet stream** / **Web stream**
choice for movies wherever a playable embed is available.

## Implementation
- `src/providers/yts/provider.py`: extracted the prompt into `_choose_stream()`
  and reused it for movie pages. When a movie has both `#torrents` magnets and
  standalone embed candidates, the user picks Magnet stream or Web stream;
  Magnet stream keeps the existing quality/release flow with no stream
  preflight, and Web stream goes through `_stream_fallback()` (dead-server
  check, ordered ad-free fallbacks, pack/ad opt-in). If no stream survives, the
  magnet is offered with a warning instead of an error. Watch-only movies and
  magnet-only movies keep their direct paths. The picker labels were renamed
  from "Download (magnet)" / "Watch in browser" to "Magnet stream" / "Web stream"
  for both movies and episodes.
- `tests/test_providers_yts.py`: added four offline tests for the movie choice,
  the download path with quality grouping and no preflight request, skipping a
  dead preferred embed on the watch path, and keeping the magnet when no stream
  works.
- Docs updated: `README.md`, `AGENT.md`, `docs/cli.md`, `docs/providers.md`,
  `docs/open-questions.md` (decision 28), `docs/verification.md` (110 tests).

## Verification
`.venv/bin/python -m unittest discover -s tests` — 110 tests, OK.

## Follow-up
Task 011 restricts the stream question to play mode: download is now the
default and goes straight to the magnet, while no-download titles are labelled
`[watch only]` and open Web stream directly.
