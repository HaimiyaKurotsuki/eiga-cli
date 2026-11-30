# Verification and build

Source of truth: `README.md`, `CONTRIBUTING.md`, `pyproject.toml`,
`.github/workflows/release.yml`, `install.sh`, `install.ps1`, `PKGBUILD`,
`tests/*`.

## Local commands (from README / CONTRIBUTING)

```bash
python -m unittest discover -s tests -v
python -m compileall -q main.py src scripts
python scripts/bump_version.py --check
python scripts/verify.py --skip-bundle
```

With `uv`, the same commands are prefixed with `uv run`, and `uv sync` sets up
the environment. `uv run eiga-cli --help` checks the installed console script
without network access.

At the time these notes were written, the full suite reported 129 tests, all OK,
and `compileall` produced no output. CI repeats the offline suite on Python 3.10
and 3.13 for every pull request. A local one-file build was smoke-tested with
`--help`, `--player-version` and `--_yt-dlp --version`; the archive contains
`eiga_player/assets/hls.min.js`, the `eiga_player.detach` module, the `libtorrent`
engine and the OpenSSL libraries.

## Test layout

| File | Covers |
| --- | --- |
| `tests/test_argparser.py` | Provider flag combinations, `--player-version`, including `--english` and `--yts`, and rejected combinations |
| `tests/test_config.py` | Domain refresh, last-known-good cache, SSL context, local settings, custom/missing/invalid endpoints (including English and YTS search), built-in update URL |
| `tests/test_main.py` | `run()` wiring from `ProviderRequest` through `Media`, including the English/YTS flags, play/download intent, stream fallback passing, and the `--_yt-dlp` / `--_play` early dispatchers |
| `tests/test_media.py` | Filename safety, embedded-player argv for media/stream links, play-mode magnet streaming through the player, download-mode magnet handoff to the OS handler without the player, `#watch` fragment preservation, canonicalized/deduplicated stream fallbacks, header handling, external yt-dlp downloads |
| `tests/test_player.py` | Player argv mapping and `--fallback` contract, default detached playback (no `--no-detach`), installed-player parsing of generated argv, browser-only target detection (including a Linux desktop without WebKitGTK), `EIGA_NO_WEBVIEW` setup, player status mapping, embedded version constant |
| `tests/test_providers.py` | Moviesda, isaidub and dubbed providers, movie/server selection, pagination, caching, HLS fallback, combined dubbed merge and source tags, English search and year filtering |
| `tests/test_providers_yts.py` | YTSRS search cards, movie magnets, quality grouping and seed sorting, series packs/episodes branch, season strip (including `a:false`), play-only Magnet/Web stream choice, `[watch only]` labels, plain picker labels, dedicated-player ranking, dead-VidSrc preflight, ordered embed fallbacks, pack/ad-server choices, registry conflicts |
| `tests/test_scraper.py` | HTTPS/redirect checks, media detection, link discovery |
| `tests/test_utils.py` | URL canonicalization and rejected URLs |
| `tests/test_scripts.py` | Version bump/check and PKGBUILD checksum handling, the spec/bundle-guard module-list contract, mocked archive-guard outcomes, and mocked dependency-install commands (normal and Termux) |

Async tests use `unittest.IsolatedAsyncioTestCase`. HTTP behavior is simulated
with `httpx.MockTransport` and `unittest.mock.AsyncMock`/`patch`; the suite does
not make live source-site requests.

The project owner reports manually testing VLC/yt-dlp/ffmpeg playback and
downloads with real media and that they work fine. No live playback test was
added to this repository; the automated tests remain mocked.

## Packaging

- `pyproject.toml` requires Python `>=3.10,<3.14` (the pinned player's
  `libtorrent` has no 3.14 wheel), declares the runtime dependencies,
  uses setuptools with `py-modules = ["main"]` and package discovery `src*`,
  and registers the `eiga-cli` console script.
- `install.sh`, `install.ps1` and `PKGBUILD` build the one-file binary from
  `eiga-cli.spec`, not from a bare PyInstaller command. `install.sh` requires
  `uv`, installs to `~/.local/bin` and accepts `--with-webview` to install the
  `player-webview` extra. `install.ps1` requires `uv` and installs to
  `%LOCALAPPDATA%\Programs\eiga-cli`. Both scripts run `check_bundle.py` and the
  three smoke flags before copying the binary; the Termux source path skips only
  the libtorrent-dependent archive check. `uninstall.sh` and `uninstall.ps1`
  remove the installed binary and the local `dist/`/`build/` directories.
- `eiga-cli.spec` is based on eiga-player's spec: `main.py` entry, `src/` on
  `pathex`, the `hls.min.js` asset collected from the installed package,
  `collect_all("webview")` with only the usable backend, hidden imports for
  every installed `eiga_player` module, `gi` hidden import on full Linux builds,
  explicit collection of the `WebKit2` and
  `Soup` typelibs that PyInstaller's `gi` hooks do not cover, pruning of
  duplicate GTK/WebKitGTK/ICU payload, and the OpenSSL/GNUTLS libraries needed
  for TLS. All pywebview backends are excluded in browser-only mode.
  `EIGA_PLAYER_WEBVIEW=0` produces the browser-only variant used on aarch64 and
  by local overrides; Termux source installs use that fallback too, and the
  spec auto-detects when native dependencies are missing.
- `scripts/verify.py` runs the offline suite, `compileall` and version check in
  one command, adding the archive guard and smoke flags when a `dist/` binary is
  present. `--skip-bundle` runs only the source checks.
- `scripts/bump_version.py` is the single owner of the four version locations
  (`pyproject.toml`, `src/config.py`, `PKGBUILD`, `uv.lock`). The release
  workflow calls `--set`; CI and local verification call `--check`.
- `scripts/install_build_deps.py` installs the pinned dependencies for the
  browser-only CI targets from `pyproject.toml`, skipping `PyGObject`, installing
  `eiga-player` with `--no-deps`, then installing its `libtorrent` requirement on
  targets with a compatible wheel (all except Termux).
- `scripts/check_bundle.py` is the offline archive guard: it checks the HLS
  asset, the installed player, `eiga_player.detach` and torrent modules in the
  PYZ, the bundled `libtorrent` engine on all three release targets, platform TLS libraries,
  the GNUTLS chain and `WebKit2`/`Soup` typelibs when a native GTK backend is
  bundled, and that the Windows Python DLL is not UPX-compressed.
- The embedded player is the pinned PyPI dependency `eiga-player==0.2.4`; no
  player source is vendored here. `--player-version` reports the installed
  package version, and upstream player behavior is tested in the eiga-player
  repository, not duplicated here. The player's 0.2.4 default detached mode is
  supported by dispatching its internal `--_play` flag in `main.py` before
  argparse; an explicit `--no-detach` is not used by this bridge.

## Release workflow (`.github/workflows/release.yml`)

- Triggers on pushes to `main`/`master` (ignoring config-only changes) and on
  `workflow_dispatch`. Bot commits and `[skip ci]` commits do not trigger a run.
- The `version` job bumps the patch version by default, or major/minor when the
  commit message contains `[major]`/`[minor]`. It calls
  `scripts/bump_version.py --set` to update `pyproject.toml`, `src/config.py`
  (the User-Agent version), `PKGBUILD` and `uv.lock`, commits the bump, and
  creates or verifies a tag. Resume runs call `--check` first. A bump resets
  `PKGBUILD`'s source checksum to `SKIP`; after publishing, the `pkgbuild` job
  downloads the tagged archive, verifies its SHA-256, pins it in `PKGBUILD`,
  and commits that change with `[skip ci]`.
- The `build` job produces three one-file binaries: `linux-x86_64`,
  `linux-aarch64` and `windows-x86_64`. Linux builds run in manylinux_2_28
  shared CPython images (CPython 3.13, because `libtorrent` has no 3.14 wheel);
  `linux-aarch64` runs on a native aarch64 runner. All three build from
  `eiga-cli.spec`, check out the release tag (or `release_commit` when
  resuming), and rename `dist/eiga-cli` to the versioned artifact name.
  There is no `termux-aarch64` artifact: Termux users install from source.
- Linux uses `scripts/install_build_deps.py` to install the runtime
  requirements and the pinned `eiga-player` without resolving its Linux-only
  `PyGObject` dependency, which needs cairo/WebKit headers those images lack.
  The helper then installs the player's `libtorrent` requirement. Native player
  dependencies are attempted for `linux-x86_64` (cairo/GTK/WebKitGTK headers
  plus `player-webview`); when unavailable, the spec falls back to the
  browser-only player automatically. `linux-aarch64` sets
  `EIGA_PLAYER_WEBVIEW=0` unconditionally. Windows uses WebView2 via pywebview.
- Every artifact is checked inside the environment that built it (so a Windows
  binary is never executed on a Linux host): `--help`, `--player-version`,
  `--_yt-dlp --version`, and `scripts/check_bundle.py`. The latter checks
  `hls.min.js`, the installed player and torrent modules, `libtorrent`,
  `libssl`/`libcrypto`, the GNUTLS chain when a native GTK backend is bundled,
  and an uncompressed Python DLL on Windows.
- The `release` job publishes a GitHub release with the three artifacts and a
  generated `SHA256SUMS` file.
- CI (`.github/workflows/ci.yml`) runs the offline suite, `compileall` and the
  version check on Python 3.10 and 3.13 for pull requests and pushes, skipping
  bot/`[skip ci]` commits and config-only changes.
- Dependabot (`.github/dependabot.yml`) proposes weekly pip and GitHub Actions
  updates; `eiga-player` pin changes still follow the normal reviewed bump flow.
- The workflow comments describe the `RELEASE_TOKEN` secret for cases where
  `GITHUB_TOKEN` lacks workflow scope. The project owner reports that the
  automatic release build works without problems; whether that secret is
  configured is not visible in the repository files.

## Manual player smoke test

GUI playback cannot be asserted in headless CI. Use the detailed
[manual verification checklist](manual-verification.md) for binary, source,
native-player, browser-fallback, YTS and failure-path checks. Record the target,
artifact SHA-256 and console output there.

The URL used by the owner during eiga-player development was
`https://zokoanime.video/stream/mal/64340/1/sub?autostart=true&asi=0&autonext=0`.
Keep this as a manual check; the automated suite stays offline and mocks all
subprocess, webbrowser and HTTP calls.
