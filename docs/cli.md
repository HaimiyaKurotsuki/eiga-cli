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
| `-p`, `--play` | Play via the embedded eiga-player (VLC → mpv → player window → browser); YTS magnets are streamed locally by the player's bundled libtorrent engine |
| `-d`, `--download` | Download via `Media.download()` (default when neither is given); magnet downloads go to the OS torrent handler without starting the player |

`-p` and `-d` are in one `argparse` mutually exclusive group. The positional
`list-latest` / `list-dubbed` commands no longer exist.

## `--yts` interactive flow

1. Pick a movie or series from search results.
2. Download is the default (also selected with `--download`/`-d`): a movie with
   magnets goes straight to the release picker, with no stream question. With
   `--play`/`-p`, a movie that also has a playable embed asks **Magnet stream**
   or **Web stream**.
3. For a series, pick **Season / whole-show packs** or **Individual episodes**.
4. An episode with a standalone file behaves the same: download mode takes the
   magnet; play mode offers **Magnet stream** or **Web stream**. Titles with no
   download are labelled `[watch only]` and open Web stream directly when picked;
   episodes with no stream available offer the series packs.
   Web stream uses the best dedicated embed from the page's server list (with a
   best-effort dead-server check), falling back to packs or an explicit
   ad-backed server choice; Magnet stream streams the raw `magnet:` link locally
   inside the embedded player. Download mode never starts the player and hands the
   magnet to the OS torrent handler instead.
5. If several torrent files exist, pick a quality group (with counts) and then a
   release, sorted by seed count.

Picker entries otherwise show the site's original titles without bracketed tags;
only `[watch only]` is added when there is no download. Quality groups and the
stream choice are handled by the prompts above.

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

Player statuses are mapped inside `src/player.py` to the booleans that produce
these codes: `0` → playback launched; `1` (launch failed, or no playback path
worked in an explicit foreground run), `2` (bad player arguments) and `130`
(interrupt) → error/interrupt handling in `main()`. With eiga-player 0.2.4's
default detached mode, `0` means the background child started; a later playback
failure is reported in that child's log, not as eiga-cli's exit code.

## Embedded player

There is no companion player executable. `Media` hands the final URL to
`src/player.play()`, which calls `eiga_player.cli.main()` in-process with
`--kind media|stream|magnet`. The player now detaches by default: it starts a
background child that owns the stream and player window, prints its PID and log
path, and lets the terminal return. The frozen binary re-enters itself with the
internal `--_play` flag for that child. Play-mode magnets use `--kind magnet`, which
streams them locally through the player's bundled `libtorrent` engine; download
mode never calls the player and uses the OS torrent handler directly. Stream URLs
keep their fragment (YTS passes a dedicated embed URL, not a `#watch` page);
Referer/Cookie are passed as dedicated player flags and other headers as
`--header`. Ordered alternates from the provider become repeatable `--fallback`
URLs; the player tries them only after a detectable failure, and the last
candidate still gets the system-browser handoff.
On Termux, aarch64 and Linux hosts without a usable
GTK/WebKit2/Soup backend the bridge sets `EIGA_NO_WEBVIEW=1`, so the player skips
the native webview and uses its browser fallback without pywebview import
tracebacks. The binary also accepts the internal `--_yt-dlp` and `--_play` flags before
normal parsing: the former runs the bundled `yt_dlp` module for mpv's shim, the
latter serves the player's detached playback child. Neither is a source-selection
flag.

## Language flags

`--tamil`, `--english` and `--yts` are the implemented provider flags; YTSRS is a
movie/series magnet catalogue rather than a language catalogue. `--english`
searches native English movies in the isaidub catalogue; the project owner also
plans `--english --dubbed` for English dubbed movies and further languages in the
same pattern. `--english --dubbed` is deliberately rejected for now; see
[providers.md](providers.md).
