# Agent notes

Python 3.10–3.13 terminal CLI (`main.py` → `src/`). Sources: moviesda (`--tamil`), isaidub (`--english`/`--dubbed`), YTSRS (`--yts`). The upper bound exists because the pinned player's `libtorrent` has no 3.14 wheel.

## Layout
- `src/providers/` — one package per provider; shared contract in `src/providers/base.py`.
- `src/argparser.py`, `src/config.py`, `src/scraper.py`, `src/media.py` — flags, domains/endpoints, fetching, handoff.
- `config/config.json` — local domains/endpoints; remote GitHub config supplies **domains only**.
- `lab/` — experiments and site analysis; `tests/` — offline `httpx.MockTransport` tests.
- `scripts/` — build helpers: `install_build_deps.py` (browser-only dependency install), `bump_version.py` (version/checksum owner), `check_bundle.py` (archive guard), and `verify.py` (one-command offline checks).

## Rules
- Prove scraping changes in `lab/` first, then port to `src/`.
- `validate_domains()` requires exactly `moviesda`, `isaidub`, `yts`; never hardcode source paths (use `endpoints`).
- `--yts` requires `--search`; no `--latest`; `--year` is appended only if the title lacks it.
- YTS output is the site's raw `magnet:` link (never `.torrent`); group releases by quality with counts, sort by seeds.
- Series picker is two-stage: packs vs individual episodes. Download is the default: movies with magnets and file episodes go straight to the magnet; only `--play` offers Magnet stream/Web stream when both exist. Titles with no download are tagged `[watch only]` and open Web stream directly; `a:false` episodes offer packs. Other picker choices use plain titles with no bracketed tags. `ProviderRequest.download` carries the intent from `main.run()`.
- Watch fallback ranks `srvMixin` embeds (ad-free first, `VidSrc VIP` preferred), preflights VidSrc metadata, then offers packs or explicit ad-backed servers. Never return `lightserv/...`, a `#watch` page, or the whole catalogue. HLS is token/IP-bound; no stable direct media URL.
- `kind="stream"` becomes `--kind stream` for the embedded player; in play mode magnets become `--kind magnet` and are streamed locally by eiga-player's bundled libtorrent engine (OS torrent handler only as its fallback). Download mode never starts the player: magnets go straight to the OS torrent handler from `Media.download()`. Both bypass `yt-dlp`/`ffmpeg`/`vlc`. YTS stream links are dedicated embeds; the media layer still preserves fragments generically.
- Never cache magnets in `CatalogueCache` (`secure_url()` rejects non-HTTPS).
- Don't overwrite unrelated uncommitted files (e.g. `pyproject.toml`, `uv.lock`, `.vscode/`, `yes u are correct.md`).
- Update `README.md`, `docs/`, task notes and test counts when behavior changes.
- Version updates go through `scripts/bump_version.py --set`; `--check` must pass in CI and locally. A bump resets `PKGBUILD`'s `sha256sums` to `SKIP`; the release workflow pins the verified tag archive hash afterward.

## Player
- `eiga-player` is a pinned PyPI dependency (`==0.2.4`); upgrade by bumping the pin and refreshing `uv.lock`, not by vendoring source. `--player-version` reads the installed package version. The player accepts repeatable `--fallback URL` values; stream providers pass ordered alternates so a dead embed can advance before the browser handoff. Since 0.2.4 it detaches playback by default and reports launch status, not final playback result.
- `src/player.py` owns the argv mapping and exit-code mapping; `src/media.py` delegates playback to it. Downloads still use external `yt-dlp`/`ffmpeg`/browser, and magnet downloads use the OS torrent handler directly without the player. The PyInstaller spec collects `libtorrent` for all three release binaries; no Termux binary is published.
- `--_yt-dlp` and `--_play` must be dispatched in `main.py` before argparse; the latter is how the player's detached child re-enters the frozen binary. `--player-version` reports the embedded player, not the CLI.
- One PyInstaller build from `eiga-cli.spec`; no companion player binary. `EIGA_PLAYER_WEBVIEW=0` builds the browser-only variant (aarch64 and local overrides).
- On Linux, `webview_available()` decides whether a native GTK/WebKitGTK window can exist. `src/player.py` sets `EIGA_NO_WEBVIEW=1` when it cannot, avoiding pywebview import tracebacks.

## Verify
```bash
.venv/bin/python scripts/verify.py --skip-bundle
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m compileall -q main.py src scripts
.venv/bin/python scripts/bump_version.py --check
uv run pyinstaller --clean --noconfirm eiga-cli.spec
dist/eiga-cli --help && dist/eiga-cli --player-version && dist/eiga-cli --_yt-dlp --version
.venv/bin/python scripts/check_bundle.py dist/eiga-cli linux-x86_64
```
