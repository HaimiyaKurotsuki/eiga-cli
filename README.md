# eiga-cli

A terminal app for finding Tamil, Tamil dubbed, English and YTSRS movie/series releases on supported public sources. It lets you choose a release, quality and server, then play the media URL with the embedded `eiga-player`, download it with `yt-dlp` or `ffmpeg`, open it in a browser, stream a YTSRS `magnet:` link in the player, or hand that magnet to your torrent app for download. The standalone executable contains both tools in one binary.

## Install

Python 3.10 to 3.13 is required (the pinned player's libtorrent engine has no Python 3.14 wheel yet). From a checkout:

```bash
git clone https://github.com/HaimiyaKurotsuki/eiga-cli.git
cd eiga-cli
python -m pip install .
eiga-cli --help
```

With [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run eiga-cli --help
```

For the native player window on Linux desktops, install PyGObject into the `uv` venv first with `uv sync --extra player-webview`; a plain `uv sync`/`uv run` isolates `gi` and uses the browser fallback instead. The aarch64 release build and Termux source installs always use the browser fallback.

No Termux binary is published; install from source on Termux. A source install needs Python and the native libraries for `lxml`; because libtorrent has no Termux wheel, install the player without its dependencies and let magnets use the OS torrent handler:

```bash
pkg install python clang libxml2 libxslt
python -m pip install . --no-deps
python -m pip install beautifulsoup4 certifi "httpx[http2]" inquirerpy lxml pywebview rich yt-dlp
python -m pip install --no-deps --ignore-requires-python "eiga-player==0.2.4"
```

`vlc` and `mpv` are optional external players: the embedded player uses them first when present, then a player window (where supported), then the browser. On Linux, the native window is used only when PyGObject and WebKitGTK typelibs are actually installed; otherwise it goes straight to the browser fallback without pywebview import tracebacks. `ffmpeg` is optional for downloads. The binary bundles `yt-dlp` for its internal player shim; it can also use a system `yt-dlp` for downloads. Browser handoff is available without any of them, though some servers require the source's referer or cookies and may not work in a separate browser.

To build a standalone executable on Linux or Windows, run `uv sync` followed by:

```bash
uv run pyinstaller --clean --noconfirm eiga-cli.spec
```

The executable is written to `dist/`. `install.sh` and `install.ps1` build and install it on their respective platforms; `uninstall.sh` and `uninstall.ps1` remove the installed binary and local build directories.

## Use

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

`--tamil` selects the moviesda provider. `--english -s MOVIE` searches isaidub's Hollywood-in-English catalogue with the same scraping and resolution flow; it requires `--search` and cannot be combined with `--tamil`, `--dubbed` or `--latest`. `--yts -s MOVIE` searches the YTSRS movie **and** series catalogue; it requires `--search`, does not support `--latest`, and cannot be combined with `--tamil`, `--english` or `--dubbed`. The optional `--year` is appended to the query unless the title already ends with it. Results are tagged `[YTS]`; releases are grouped by quality (with counts) before the final picker, and each group is sorted by seed count so the healthiest copies are first. Download is the default: a movie or file episode with a magnet goes straight to the magnet (and its release picker), with no stream question. `--play` instead offers **Magnet stream** or **Web stream** when both are available; **Magnet stream** is streamed locally by the embedded player, while download mode never starts the player and hands the magnet straight to the OS torrent handler. Titles with no download are marked `[watch only]` in the picker and open Web stream directly when chosen; episodes with no stream available offer the series packs instead. For series you first choose between packs (season / whole-show) and individual episodes. Other picker choices show plain titles. Every download is the site's raw `magnet:` link, opened in your default torrent app; episodes without a standalone file open a dedicated browser player (the ad-free `VidSrc VIP` embed where available), checked against the embed's metadata when possible, not the whole catalogue page. If no clean stream works, you are offered the series' pack magnets or an explicit opt-in to ad-backed servers — never the whole YTS site with ads; direct HLS URLs are token/IP-bound in those embeds and cannot be offered as stable links. Extra working ad-free embeds are passed to the player as ordered fallbacks, so a dead embed advances automatically without another picker. In play mode, magnets and stream pages are handed to the embedded `eiga-player` (local torrent stream or browser/player window); downloads bypass the player and magnets go straight to the OS torrent handler, never to `yt-dlp`/`ffmpeg`/`vlc`. `--tamil --dubbed -s MOVIE` searches **both** dubbed catalogues and shows one combined result list: moviesda for Indian-language dubs (malayalam, bollywood, ...) and isaidub for overseas dubs (hollywood, china, japan, ...). Results are tagged `[Moviesda]` or `[Isaidub]`; a title present on both sites appears twice so either source can be chosen. Each catalogue is queried independently — if one fails, the other source's results are still shown with a warning. `--dubbed` requires `--search`. `--tamil --latest` uses the moviesda latest-releases endpoint; `--tamil --dubbed --latest` is not supported yet. The old `list-latest` and `list-dubbed` commands are gone. Searches are case-insensitive. A four-digit year narrows the catalogue; it is required for titles that start with a number or Tamil letter. The English catalogue has no year-based URL, so `--english -y YEAR` keeps only results whose title contains that year. Download is the default action, and `--play` uses the embedded `eiga-player` for ordinary media links; for YTS it offers Magnet stream (local torrent streaming in the player) or Web stream (embedded player). Downloads never start the player: magnets go to the OS torrent handler and media files use `yt-dlp`/`ffmpeg`/the browser. Each provider owns discovery and the interactive movie, quality, episode and server selection, and returns only the final media link to the playback/download layer. Providers collect every episode/file page in a listing before prompting; if some pages fail, they remain available as `Open episode page N` choices instead of disappearing. Resolved media URLs are canonicalized (spaces encoded, existing escapes and query tokens preserved) before being handed to the embedded player, `yt-dlp`, `ffmpeg` or the browser. The embedded player passes the user agent and referer to VLC/mpv using each tool's own flags and carries cookies into its player window and browser proxy. `eiga-cli --help` lists all options without accessing the network.

## Embedded player

`eiga-cli --play` calls the pinned `eiga-player` package in-process; there is no companion executable. Since 0.2.4 the player detaches playback by default: it starts a background child which owns the stream and player window, prints its PID and log path, and lets the terminal return immediately (the frozen binary re-enters itself with the internal `--_play` flag for that child). Ordinary media links go **VLC → mpv → native player window → browser player**; YouTube links go straight to mpv with the bundled `yt-dlp`; embed/watch pages load in the player window (or the browser on Termux/aarch64); magnets are streamed locally through the bundled libtorrent engine, with the OS torrent handler used only if local streaming fails (always the case on Termux, where no compatible libtorrent wheel exists). A stream page that reports `MEDIA_NOT_FOUND` advances to the next supplied candidate before the final browser handoff. The player window includes a signed loopback proxy so referer/cookie-protected media and HLS playlists still work in a browser. Set `EIGA_NO_WEBVIEW=1` to force the browser fallback, or `EIGA_VLC`/`EIGA_MPV` to point at a specific player executable.

`eiga-cli --player-version` reports the installed player version (currently `eiga-player 0.2.4`, pinned in `pyproject.toml`). The binary also accepts the internal `--_yt-dlp` flag used by mpv's bundled-`yt-dlp` shim and `--_play` for the detached playback child; neither is part of the normal search flow.

## Source configuration

At startup, the CLI fetches the `domains` from [this repository's config](https://github.com/HaimiyaKurotsuki/eiga-cli/blob/main/config/config.json). The request has an eight-second timeout. A valid response is saved as the last known good set of three domains under `~/.cache/eiga-cli/config.json` (or `%LOCALAPPDATA%\eiga-cli\config.json` on Windows); the local config file itself is not rewritten. If the request fails, the saved domains are used; if there is no cache, the local config or built-in defaults are used. The remote file can change the three source domains without a CLI release. Other settings, including download path, remain local. The CLI deliberately uses its built-in repository URL as the update source, so a remote file cannot redirect future configuration requests.

When running from a source checkout, edit `config/config.json` for `download_path`, `headers`, `junk_titles`, or `endpoints`. All catalogue paths are in `endpoints` — including the `{first}` and `{year}` templates — so no source path is hardcoded in the providers. Missing or invalid endpoint values fall back to built-in defaults, so older config files keep working. A standalone executable reads local settings from `~/.config/eiga-cli/config.json` (or `%APPDATA%\eiga-cli\config.json` on Windows) if that file exists. The file may contain the same fields as the repository config. An invalid domain update never replaces the last known good domains.

The source websites may change their HTML or links independently of their domains. A domain update cannot repair those changes; the matching provider under `src/providers/` may then need a code update. Providers check paginated catalogue pages and report source errors rather than showing an empty result for a failed first page. Complete catalogue and episode lists are cached for 15 minutes under the same cache directory. Partial results from failed pages are never cached.

## Verify changes

Run all source checks with one command: `python scripts/verify.py --skip-bundle`.
Without that flag, the script also checks a binary in `dist/` when one exists.

Full local sequence:

```bash
python -m unittest discover -s tests -v
python -m compileall -q main.py src scripts
python scripts/bump_version.py --check
uv run pyinstaller --clean --noconfirm eiga-cli.spec
dist/eiga-cli --help
dist/eiga-cli --player-version
dist/eiga-cli --_yt-dlp --version
python scripts/check_bundle.py dist/eiga-cli linux-x86_64
```

Pull requests run the offline suite and the version check on Python 3.10 and
3.13 through `.github/workflows/ci.yml`.

## Project docs

Internal design notes derived from the source and confirmed by the maintainer are indexed in [docs/README.md](docs/README.md):

- [Architecture](docs/architecture.md) — entry point, module map, request flow
- [CLI behavior](docs/cli.md) — flags, validation, exit codes
- [Providers](docs/providers.md) — provider contract and each source's behavior
- [Configuration](docs/configuration.md) — config fields, refresh, cache paths
- [Verification](docs/verification.md) — tests and build/release workflow
- [Manual verification](docs/manual-verification.md) — GUI playback and target-specific fallback checklist
- [Open questions](docs/open-questions.md) — confirmed decisions and remaining items

## Disclaimer

This project does not host media. Use it only for content you are allowed to access and download, and follow the terms of the source websites. Availability depends on those third-party sites.

Licensed under the [MIT License](LICENSE).
