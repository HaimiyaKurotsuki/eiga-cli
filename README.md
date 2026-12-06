# eiga-cli

Source-neutral terminal runtime for discovering and resolving media via extensions.

`eiga-cli` itself no longer contains site-specific source logic. Extensions register commands (for example `moviesda`, `isaidub`, `dubbed`, `yts`) and return a resolved media request; the core handles config, scraping helpers, selection/play/download handoff, and the embedded `eiga-player`.

## Install

Python 3.10 to 3.13 is required (the pinned player's libtorrent engine has no Python 3.14 wheel yet).

Linux/macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.ps1 | iex
```

The default binary channel supports Linux x86_64/aarch64 and Windows x86_64. macOS and Termux install from source (`--channel source`; macOS auto-selects it).

For source installs, version pinning, installer flags, install paths, `self update`/`self uninstall`, package-manager notes, and troubleshooting, see [docs/installation.md](docs/installation.md).

### Development from a checkout

```bash
git clone https://github.com/HaimiyaKurotsuki/eiga-cli.git
cd eiga-cli
python -m pip install .
eiga-cli --help
```

With [uv](https://docs.astral.sh/uv/): `uv sync` then `uv run eiga-cli --help`. For the native player window on Linux desktops, use `uv sync --extra player-webview`; plain `uv sync` may fall back to the browser player.

To build and install the managed binary from a checkout, use `./install.sh --build-from-source`. On Linux x86_64 this requires the native webview backend and fails the bundle guard if it is missing; `--allow-browser-only` is the explicit override for an intentional browser-only local build. Windows uses `install.ps1 -BuildFromSource` (with `-AllowBrowserOnly` as the override).

Termux has no published binary and no libtorrent wheel; see [docs/installation.md](docs/installation.md#development-from-a-checkout) for the source install steps.

## Extensions

Core commands are generic; source commands come from extensions.

```bash
eiga-cli --list-extensions
eiga-cli --extension-info moviesda
```

This repo's `config/config.json` defaults to `../eiga-extensions` for local development. You can also use:

```bash
eiga-cli --extensions-dir /path/to/eiga-extensions --list-extensions
```

Or set `extensions_dir` in config / `EIGA_EXTENSIONS_DIR`.

To install extensions into the default extensions directory instead of pointing
at a checkout:

```bash
eiga-cli extensions install /path/to/eiga-extensions
eiga-cli extensions install https://github.com/HaimiyaKurotsuki/eiga-extensions.git
eiga-cli extensions list
eiga-cli extensions update --all
eiga-cli extensions remove moviesda
```

See [docs/extension-distribution.md](docs/extension-distribution.md) for
version/API compatibility, pinning and update behavior.

Example extension commands (from `eiga-extensions`):

```bash
eiga-cli moviesda -s leo -y 2023
eiga-cli moviesda --latest
eiga-cli isaidub --english -s "avatar" -y 2009
eiga-cli dubbed -s "spider man"
eiga-cli yts -s "jjk" --play
```

If no extensions are installed, core still starts and shows help / extension status.

## Playback and downloads

- Download is the default action.
- `--play` hands the resolved URL to the embedded `eiga-player`.
- Media downloads use `yt-dlp`/`ffmpeg`/browser options (as selected by core).
- Magnet downloads are handed to the OS torrent handler; magnet playback is handled by the embedded player.
- `eiga-cli --player-version` reports the embedded player version.

The binary also accepts internal player shim flags (`--_yt-dlp`, `--_play`) used by the embedded player/runtime.

## Configuration

Config is core-only (v2). Runtime settings:

- `extensions_dir`
- `download_path`
- `headers`
- `cache_ttl_seconds`
- `extensions.<id>` (per-extension settings/default overrides)

Default config locations:

- Source checkout: `config/config.json` (this repo)
- User config: `~/.config/eiga-cli/config.json` (Linux) / `%APPDATA%\eiga-cli\config.json` (Windows)

See [docs/configuration.md](docs/configuration.md).

## Docs

- [docs/README.md](docs/README.md) — docs index
- [docs/extensions.md](docs/extensions.md) — using/writing extensions
- [docs/extension-distribution.md](docs/extension-distribution.md) — installing/updating extensions
- [docs/extension-api.md](docs/extension-api.md) — extension API
- [docs/extension-manifest.md](docs/extension-manifest.md) — manifest schema
- [docs/cli.md](docs/cli.md) — CLI behavior
- [docs/architecture.md](docs/architecture.md) — runtime architecture
- [docs/migration.md](docs/migration.md) — old flags/config -> extension model
- [docs/verification.md](docs/verification.md) — tests/checks

## Disclaimer

This project does not host media. Use it only for content you are allowed to access and download, and follow the terms of third-party sources/extensions.

Licensed under the [MIT License](LICENSE).
