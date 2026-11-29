# Architecture

Source of truth: `main.py`, `src/*.py`, `src/providers/**`, `pyproject.toml`.

## Entry point

`pyproject.toml` registers `eiga-cli = "main:main"`. `main.py` also calls `main()`
under `if __name__ == "__main__"`.

`main()` does the following, in order:

0. If `sys.argv[1]` is `--_yt-dlp` or `--_play`, it calls
   `src.player.player_main(sys.argv[1:])` and exits. These internal flags are how
   the embedded player's mpv shim invokes the bundled `yt_dlp` module and how its
   detached playback child re-enters the frozen binary; both bypass CLI parsing.
1. `ArgParse().parse()` — parsing/validation happens before any network access
   (`--help` and `--player-version` exit here).
2. `Config()` — loads local/cached settings.
3. `config.fetch_config()` — optional remote domain refresh; a failure prints
   `Remote config unavailable; using saved domains.` and continues.
4. `asyncio.run(run(args, config))`.
5. It catches `KeyboardInterrupt` (returns 130) and `(ScrapeError, ValueError)`
   (prints in red, returns 1).

`run()` builds the provider through
`get_provider(config, dubbed=args.dubbed, english=args.english, yts=args.yts)`,
creates `ProviderRequest(query=args.query, year=args.year, latest=args.latest,
english=args.english, yts=args.yts, download=args.download)` so providers can
honor download intent (the default) versus play mode,
and opens one `httpx.AsyncClient(follow_redirects=True, timeout=30,
headers=config.headers)` for the whole resolution. It then calls
`await provider.resolve(client, request)`.

After resolution, `run()` copies `config.headers`, adds `Referer` from
`ResolvedLink.referer` when present, and adds `Cookie` from the client's cookie
jar when one matches the final URL. It constructs
`Media(resolved.url, resolved.title, config.download_path, headers,
kind=resolved.kind)` and returns `0` or `1` from `media.process(args.download)`.
`Media` delegates playback to `src/player.py`, which calls the embedded
`eiga_player.cli.main()` in-process. Since 0.2.4 the player detaches playback by
default: it spawns a child (the same frozen binary re-entered with `--_play`) that
owns the stream and window, while `main()` returns as soon as launch succeeds.
`kind="stream"` (set by `YtsProvider` for
watch-only episodes) becomes `--kind stream`. In play mode magnets become
`--kind magnet` and the player streams them locally through its bundled
`libtorrent` engine (falling back to the OS torrent handler only if local
streaming fails), never to VLC/mpv/yt-dlp/ffmpeg. In download mode the player is
not started at all: `Media.download()` hands the magnet straight to the OS
torrent handler. Downloads of ordinary media files still use the external
`yt-dlp`/`ffmpeg`/browser choice in `Media.download()`.

## Request flow

```mermaid
flowchart TD
    A[CLI flags] --> B[ArgParse.parse]
    B --> C[Config: local + cached domains]
    C --> D[get_provider]
    D -->|dubbed| D2[DubbedProvider]
    D2 --> D3[Moviesda dubbed + Isaidub, in parallel]
    D -->|english| D4[IsaidubProvider English catalogue]
    D4 --> E
    D -->|plain tamil| E[Provider.resolve]
    D3 --> E
    D -->|yts| D5[YtsProvider.resolve override]
    D5 --> F2[YTS search cards: movies + series]
    F2 --> G2[choose movie/series, then packs or episodes]
    G2 --> I2[ResolvedLink: raw magnet or stream URL, kind]
    I2 --> J2[Media: play = player torrent stream; download = OS torrent handler]
    E --> F[Provider.list_movies: source-specific catalogue]
    F --> G[choose_link: movie selection]
    G --> H[resolve_link: release/quality/server hops]
    H --> I[ResolvedLink: url, title, referer]
    I --> J[Media: filename, play/download]
    J -->|play| K[src/player: embedded eiga-player]
    J -->|download| L[yt-dlp / ffmpeg / browser]
```

The provider boundary is the final media URL. Everything up to and including
the interactive selection lives in `src/providers/`; everything after it lives
in `src/media.py` and `src/player.py`.

## Module map

| File | Responsibility (as implemented) |
| --- | --- |
| `main.py` | Entry point, provider selection, header/cookie assembly, exit codes |
| `src/argparser.py` | `argparse` definition and flag-combination validation |
| `src/config.py` | Defaults, local/remote config loading, domain validation, path derivation |
| `src/cache.py` | Short-lived catalogue and release-choice cache (best effort) |
| `src/logger.py` | Timestamped append-only log of config/fetch failures |
| `src/media.py` | Safe filenames, external download tools, direct magnet-to-torrent-handler downloads, playback delegation to the embedded player |
| `src/player.py` | `src/` path bootstrap, `eiga-player` argv mapping, browser-only targets, exit-code mapping |
| `src/version.py` | `EMBEDDED_PLAYER_VERSION` reported by `--player-version` |
| `eiga-player` (PyPI, pinned `==0.2.4`) | Installed player package providing playback backends, detached playback, local `libtorrent` magnet streaming and the `hls.min.js` asset |
| `src/scraper.py` | Bounded HTTPS fetch, HTML parsing, link/choice discovery, `Link`/`Page` |
| `src/utils.py` | URL canonicalization and text filters |
| `src/providers/base.py` | Shared provider contract and shared resolution flow |
| `src/providers/moviesda/provider.py` | Moviesda catalogue, latest releases and dubbed catalogue |
| `src/providers/isaidub/provider.py` | Isaidub dubbed and English catalogue listing/search |
| `src/providers/dubbed/provider.py` | `--dubbed`: merges moviesda + isaidub into one tagged list |
| `src/providers/yts/provider.py` | `--yts`: YTSRS movie/series search, packs/episodes, raw magnets |

## Embedded player handoff

`src/player.py` imports the installed `eiga_player` package directly (its browser
proxy resolves the HLS asset via `files("eiga_player")`). It builds the player argv as
`[url, --title, --headers…, --referer, --cookies, --kind, --fallback…]`;
`Referer` and `Cookie` get dedicated flags, other headers use repeatable
`--header`, and CR/LF-bearing values are dropped. Providers can attach ordered
alternates to a `ResolvedLink`; `Media` canonicalizes them and the player tries
them only after a detectable stream-page failure.

`play()` sets `EIGA_NO_WEBVIEW=1` on Termux, aarch64 and any Linux host where
the player reports no usable GTK/WebKit2/Soup backend before calling
`eiga_player.cli.main()`. That avoids pywebview importing GTK/Qt and printing
tracebacks when a native window cannot exist. Player status `0` becomes success; `1`, `2` and `130`
are reported and mapped to CLI failure. The player itself decides the playback
chain: YouTube → mpv with the bundled yt-dlp shim; media → VLC → mpv → player
window → browser; watch pages → player window → browser; magnets → local
`libtorrent` stream → normal playback chain (OS torrent handler only as the
player's last-resort fallback). The PyInstaller spec collects `hls.min.js` and
the `libtorrent` extension from the installed packages, plus (where available)
the WebKitGTK/WebView2 backend. All three release binaries include `libtorrent`;
Termux has no published binary and uses the OS handler from a source install.

## Fetching and security rules in `src/scraper.py`

- `Scraper.fetch_page()` rejects non-HTTPS input via `secure_url(url, url)`.
- It makes at most two attempts. Transport errors and HTTP statuses
  `429, 500, 502, 503, 504, 520, 521, 522, 523, 524` are retried once after a
  0.4 s sleep; other failures raise `ScrapeError`.
- `_fetch_once()` follows redirects manually, up to `REDIRECT_LIMIT = 10`, and
  validates each target with `secure_url()`. Redirects whose target is already
  a media file return immediately without opening the large response.
- HTML bodies are capped at `PAGE_LIMIT = 2_000_000` bytes.
- `Page.is_hls` checks `mpegurl` in the content type or a `.m3u8` path;
  `Page.is_media` excludes HTML, HLS and `text/plain`, then accepts video media
  types or common media file suffixes.
- `Link` is the small data carrier used throughout: `title`, `url`, `referer`.
- `YtsProvider` deliberately bypasses this HTTPS-only resolver for final links:
  magnets fail `secure_url()` / `Scraper.links()` and are returned directly by
  its `resolve()` override. Only search/detail pages go through `fetch_page()`.

## Link discovery helpers

`Scraper.links()` filters anchors through `secure_url()` and `is_valid()`.
On top of it:

- `entries()` reads `.f`/`.folder` anchors and drops social/share titles.
- `pages()` reads `.pagination`/`.pagecontent`/`rel=next` anchors from the same
  host and recognizes numeric or `page=` links.
- `choices()` tries, in order: `.dlink`/`a.coral` download links, folder
  entries, then broader button/anchor/media/meta/form/script/iframe heuristics.
- `latest()` reads `div.latest` cards on the moviesda home page.

## Caching (`src/cache.py`)

`CatalogueCache` stores `list[Link]` as JSON under a SHA-256 filename derived
from the key. Keys used by the providers are the catalogue `start` URL and
`first_page.url + "#release-choices"`, plus the YTSRS search URL. Magnet links
are never cached. Entries expire after 15 minutes; files
over 2 MB, mismatched URLs, bad JSON and partial listings are not used or saved.
All cache I/O is wrapped so failures are ignored.

## Logging (`src/logger.py`)

`Logger.log()` appends `[YYYY-MM-DD HH:MM:SS] message` to
`$XDG_CACHE_HOME/eiga-cli/logs.txt` (default `~/.cache/eiga-cli/logs.txt`),
creating directories as needed and ignoring write errors. This path uses
`XDG_CACHE_HOME` on all platforms; it does not use `LOCALAPPDATA` (unlike
`Config`, see [configuration.md](configuration.md)).
