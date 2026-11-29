# CLI behavior

Source of truth: `src/argparser.py`, `main.py`, `README.md`,
`tests/test_argparser.py`, `tests/test_main.py`.

## Flags as implemented

| Flag | Effect |
| --- | --- |
| `--player-version` | Prints `eiga-player <embedded version>` and exits before config/network setup |
| `--tamil` | Selects the moviesda provider; required unless `--english` is given (confirmed by the project owner: mandatory, no default) |
| `--english` | Selects the isaidub English movie catalogue; requires `--search` |
| `--yts` | Selects the YTSRS movie/series magnet catalogue; requires `--search`; release picker is grouped by quality (best-seeded first) |
| `--tamil --dubbed -s MOVIE` | Searches **both** dubbed catalogues (moviesda + isaidub) and merges the results; `-y` is optional |
| `--tamil --latest` | Uses the moviesda home endpoint's latest-release cards |
| `-s`, `--search MOVIE...` | Search words joined with spaces into one query |
| `-y`, `--year YEAR` | Passed to the provider; requires `--search` |
| `-p`, `--play` | Play via the embedded eiga-player (VLC → mpv → player window → browser); YTS magnets go to the torrent handler |
| `-d`, `--download` | Download via `Media.download()` (default when neither is given) |

`-p` and `-d` are in one `argparse` mutually exclusive group. The positional
`list-latest` / `list-dubbed` commands no longer exist.

## `--yts` interactive flow

1. Pick a movie or series from search results.
2. If the movie has both a torrent and a playable embed, pick **Magnet stream**
   or **Web stream**; watch-only movies open the player directly.
3. For a series, pick **Season / whole-show packs** or **Individual episodes**.
4. For an episode with a standalone file, pick **Magnet stream** or **Web
   stream**. `[watch only]` episodes skip this prompt and go straight to the
   embedded player; unavailable (`a:false`) and streamless episodes offer the
   pack magnets. Web stream uses the dedicated embed player from the page's
   server list (with a best-effort dead-server check), falling back to packs or
   an explicit ad-backed server choice; Magnet stream hands the site's raw
   `magnet:` link to the OS torrent handler.
5. If several torrent files exist, pick a quality group (with counts) and then a
   release, sorted by seed count.

Picker choices show the site's original titles without added bracketed tags;
the stream choice and quality groups are handled by the prompts above.

## Validation in `ArgParse.parse()`

Each condition calls `self.parser.error(...)`:

1. Neither `--tamil`, `--english` nor `--yts` →
   `Choose a source with --tamil, --english or --yts (add --dubbed with --tamil for isaidub).`
2. `--yts` with `--tamil`, `--english`, `--dubbed` or `--latest` → rejected as an
   unsupported combination.
4. `--english` and `--tamil` together → `--english cannot be combined with --tamil.`
5. `--english` and `--dubbed` together → `--english cannot be combined with --dubbed.`
6. `--english` and `--latest` together → `--english --latest is not supported yet.`
7. `--dubbed` and `--latest` together → `--tamil --dubbed --latest is not supported yet.`
8. `--latest` with `--search` or `--year` → `--latest cannot be combined with --search or --year.`
   Confirmed by the project owner: the latest list is very small, so search/year
   are not useful there.
9. `--year` without `--search` → `--year requires --search.`
10. `--english` without `--search` → `--english requires --search.`
11. `--dubbed` without `--search` → `--dubbed requires --search.`
12. `--yts` without `--search` → `--yts requires --search.`
13. No `--search` and no `--latest` →
    `Enter --tamil/--english/--yts --search MOVIE or --tamil --latest.`

A bare `--tamil --dubbed` is rejected, per the project owner. `--dubbed` requires
a query, while `-y` stays optional beside it. `--english` is an alternative
source flag, not an extra filter: it must be used alone, and `-y` is optional
beside its required query.

`--tamil --dubbed -s MOVIE` uses `DubbedProvider`, which queries the moviesda
dubbed catalogue and the isaidub catalogue in parallel and returns one merged
list. Choices are tagged `[Moviesda]` / `[Isaidub]`. Duplicate titles from the
two sources are both kept. If one source raises `ScrapeError`, a warning is
printed and results from the other source are used.

## Examples from `README.md`

```bash
eiga-cli --tamil -s leo -y 2023
eiga-cli --tamil --dubbed -s "Spider Man"
eiga-cli --tamil --dubbed -s virus -y 2026
eiga-cli --english -s "Spider Man"
eiga-cli --english -s avatar -y 2009
eiga-cli --yts -s "spider man 2026"
eiga-cli --yts -s jjk -y 2020
eiga-cli --tamil -s vikram --play
eiga-cli --tamil --latest
```

## Exit codes from `main.py`

- `0` — `run()` returned success, i.e. `Media.process()` returned `True`.
- `1` — `Media.process()` returned `False`, or a `ScrapeError`/`ValueError`
  reached `main()` and was printed in red.
- `130` — `KeyboardInterrupt`.

`--help` and `--player-version` exit during `ArgParse().parse()`, before
`Config()` and before any network request (also noted in `main.py`).

Player exit statuses are mapped inside `src/player.py` to the booleans that
produce these codes: `0` → success; `1` (no playback path worked), `2` (bad
player arguments) and `130` (interrupt) → error/interrupt handling in `main()`.

## Embedded player

There is no companion player executable. `Media` hands the final URL to
`src/player.play()`, which calls `eiga_player.cli.main()` in-process with
`--kind media|stream|magnet`. Stream URLs keep their fragment (YTS passes a
dedicated embed URL, not a `#watch` page);
Referer/Cookie are passed as dedicated player flags and other headers as
`--header`. Ordered alternates from the provider become repeatable `--fallback`
URLs; the player tries them only after a detectable failure, and the last
candidate still gets the system-browser handoff.
On Termux, aarch64 and Linux hosts without a usable
GTK/WebKit2/Soup backend the bridge sets `EIGA_NO_WEBVIEW=1`, so the player skips
the native webview and uses its browser fallback without pywebview import
tracebacks. The binary also
accepts the internal `--_yt-dlp` flag before normal parsing; it runs the bundled
`yt_dlp` module for mpv's shim and is not a source-selection flag.

## Language flags

`--tamil`, `--english` and `--yts` are the implemented provider flags; YTSRS is a
movie/series magnet catalogue rather than a language catalogue. `--english`
searches native English movies in the isaidub catalogue; the project owner also
plans `--english --dubbed` for English dubbed movies and further languages in the
same pattern. `--english --dubbed` is deliberately rejected for now; see
[providers.md](providers.md).
