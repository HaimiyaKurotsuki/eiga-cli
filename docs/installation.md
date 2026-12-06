# Installation

This document covers the supported install channels, paths, updates, and uninstall flows for `eiga-cli`.

## Channels

| Channel | What it does | Self-update | Use when |
|---|---|---|---|
| `binary` (default) | Downloads a PyInstaller release asset and verifies `SHA256SUMS` | Yes (`eiga-cli self update`) | Linux/Windows supported releases |
| `source` | Managed git clone + `uv` virtualenv | Yes (`eiga-cli self update`) | Termux, macOS, unsupported arch, contributors |
| package manager | Installed by AUR/pipx/uv tool/system package | No (use the package manager) | You want OS/package-manager ownership |

`eiga-cli self update` tracks **stable release tags** (`vX.Y.Z`) by default. It checks the latest applicable target first and keeps the install unchanged when it is already current. Pre-releases are opt-in (`--pre`). A specific git ref is an explicit source-channel opt-in (`--ref`), never the default.

## Support matrix

| Platform | Binary | Source |
|---|---|---|
| Linux x86_64 | Yes | Yes |
| Linux aarch64 | Yes | Yes |
| Windows x86_64 | Yes | Yes (git + uv) |
| macOS (arm64/x86_64) | No (source only for now) | Yes |
| Termux (aarch64) | No (source only) | Yes (libtorrent skipped) |

The Linux x86_64 release binary is built on Ubuntu 22.04 and requires glibc
2.35+ (Ubuntu 22.04+, Debian 12+, RHEL 9+) plus WebKitGTK 4.1 for the native
player window. Use the source channel on older distributions.

## Quick install

### Linux / macOS

```bash
curl -fsSL https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.sh | bash
```

Pin a release:

```bash
curl -fsSL https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.sh | bash -s -- --version 0.8.0
```

Managed source install (macOS, Termux, unsupported arch, or contributors):

```bash
curl -fsSL https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.sh | bash -s -- --channel source
```

Termux is auto-detected and uses the source channel; the libtorrent engine is skipped because no Termux wheel is published.

### Windows (PowerShell)

```powershell
irm https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.ps1 | iex
```

Pinned / source:

```powershell
# pinned binary
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Version 0.8.0

# managed source
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Channel source
```

### From a checkout (maintainer / contributor)

```bash
./install.sh --build-from-source
# or on Windows
powershell -ExecutionPolicy Bypass -File .\install.ps1 -BuildFromSource
```

`--build-from-source` builds the PyInstaller binary from the current checkout and installs it using the managed binary layout.

On Linux x86_64 the local build requires the native player window: the installer sets `EIGA_PLAYER_WEBVIEW=1`, installs the `player-webview` extra, and refuses to install if PyInstaller cannot build the GTK/WebKit backend or if the bundle guard fails. Pass `--allow-browser-only` only when you intentionally want a browser-only local binary (for example on a machine without GTK/WebKit development packages). Windows `-BuildFromSource` likewise sets `EIGA_PLAYER_WEBVIEW=1`; `-AllowBrowserOnly` is the explicit override.

## Installer options

Linux/macOS (`install.sh`):

```text
--channel binary|source
--version X.Y.Z
--tag vX.Y.Z
--ref REF                 # source channel only
--build-from-source
--with-webview            # source/build: install the Linux native player extra
--allow-browser-only      # --build-from-source only: permit browser-only on linux-x86_64
--prefix DIR              # test/dev install root override
--dry-run
--no-path-hint
--yes
--help
```

Windows (`install.ps1`): `-Channel`, `-Version`, `-Tag`, `-Ref`, `-BuildFromSource`, `-WithWebview`, `-AllowBrowserOnly`, `-Prefix`, `-NoPathHint`, `-DryRun`, `-Yes`, `-Help`.

Environment overrides: `EIGA_REPO`, `EIGA_RELEASE_BASE`, `EIGA_API_BASE`, `EIGA_INSTALL_ROOT`, `EIGA_BIN_DIR` (POSIX), `EIGA_NO_SMOKE=1`.

## Install paths

### Linux / macOS

| Purpose | Path |
|---|---|
| Executable (PATH) | `~/.local/bin/eiga-cli` |
| Binary payload | `~/.local/share/eiga-cli/app/eiga-cli` |
| Source clone (source channel) | `~/.local/share/eiga-cli/app/` |
| Install metadata | `~/.local/share/eiga-cli/install.json` |
| Config | `~/.config/eiga-cli/config.json` (or XDG config root) |
| Cache | `~/.cache/eiga-cli/` |
| Extensions | `~/.local/share/eiga-cli/extensions/` |

### Windows

| Purpose | Path |
|---|---|
| Executable (PATH) | `%LOCALAPPDATA%\Programs\eiga-cli\eiga-cli.exe` (binary) or `eiga-cli.cmd` (source) |
| Install metadata | `%LOCALAPPDATA%\Programs\eiga-cli\install.json` |
| Config | `%APPDATA%\eiga-cli\` |
| Cache/data/extensions | `%LOCALAPPDATA%\eiga-cli\` |

POSIX paths respect XDG variables. The install root/bin can be overridden with `EIGA_INSTALL_ROOT` / `EIGA_BIN_DIR`.

## Install metadata

Managed installs write `install.json` with channel, version/tag/commit, source URL, install paths, OS/arch, manager, and timestamps. It is used only by `eiga-cli self ...` diagnostics/update; normal playback does not depend on it.

## Self-management commands

```bash
eiga-cli --version
eiga-cli self info [--json]
eiga-cli self check-update [--pre] [--json]
eiga-cli self update [--version X.Y.Z | --tag vX.Y.Z] [--ref REF] [--pre] [--force] [--dry-run]
eiga-cli self rollback
eiga-cli self uninstall [--purge] [--yes]
```

Exit codes for `self check-update`: `0` up to date, `10` update available, `1` error.

Behavior:

- `self update` is the normal command: it resolves the latest applicable target, then installs only if an update is needed. On an up-to-date install it prints `eiga-cli is already up to date (X.Y.Z).` and exits `0` without downloading or installing anything (the check itself may contact GitHub).
- `self check-update` remains the scriptable inspection command and does not mutate the install.
- Default update target is the latest **stable** GitHub release tag.
- `--pre` opts into prereleases.
- `--version` / `--tag` pin a target; if it matches the installed version, the update is a no-op unless `--force`.
- `--ref` is source-channel only and is an explicit opt-in; it always reapplies that ref, even when the installed version label matches.
- `--force` explicitly reinstalls/reapplies even when the resolved target is already current.
- `--dry-run` prints `Would update ...` only when an update is needed; otherwise it prints the up-to-date message.
- Downgrades are refused unless `--force`.
- Binary updates download the release asset, verify its SHA-256 against `SHA256SUMS`, smoke-test `--version`, keep the previous binary as `*.old`, then swap atomically.
- Windows: if the running exe cannot be replaced in place, the updater stages the new binary and writes a helper script to finish the swap after exit. Install metadata is not rewritten in that path; `self info`/`self check-update` may report the previous version until the next installer or `self update` run refreshes it.
- Source updates require a managed git checkout (`app/.git`), refuse a dirty tree unless `--force`, fetch tags, checkout the target ref, re-run `uv sync --no-dev` (Termux skips libtorrent), and refresh the launcher.
- Concurrent updates are blocked by a lock file (`.update.lock` in the install root).
- Updates never overwrite user config, extensions, or cache.

### Package-manager installs

If `eiga-cli` was installed by a package manager, `self update` does not mutate the install. It prints the manager-specific command, for example:

- AUR (prebuilt binary): `yay -S eiga-cli-bin` (or `paru -S eiga-cli-bin`); upgrade with `sudo pacman -Syu eiga-cli-bin`
- apt/dpkg: `sudo apt install --only-upgrade eiga-cli`
- Homebrew: `brew upgrade eiga-cli`
- pipx: `pipx upgrade eiga-cli`
- uv tool: `uv tool upgrade eiga-cli`

## Uninstall

```bash
eiga-cli self uninstall --yes          # keeps config/cache/extensions
eiga-cli self uninstall --purge --yes  # removes everything
```

Scripts:

```bash
./uninstall.sh          # keep data
./uninstall.sh --purge  # remove data
```

```powershell
.\uninstall.ps1
.\uninstall.ps1 -Purge
```

Uninstall removes the managed binary/shim/payload/metadata. Config, cache, and extensions are preserved by default. The Windows uninstaller also removes the install directory from the user PATH. On POSIX, remove `~/.local/bin` from your shell profile only if you added it manually and no longer need it.

## Migration from legacy manual installs

Older `install.sh` versions copied a bare binary to `~/.local/bin/eiga-cli` with no metadata. Re-run the new installer once to adopt the managed layout:

```bash
curl -fsSL https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.sh | bash
```

After that, `eiga-cli self info` will show install metadata and `eiga-cli self update` will work. If metadata is missing, `self info` reports `unmanaged` and `self update` tells you how to reinstall.

## Troubleshooting

- **`eiga-cli: command not found`**: open a new terminal; ensure the install bin dir is on `PATH` (`~/.local/bin` on POSIX, `%LOCALAPPDATA%\Programs\eiga-cli` on Windows).
- **Checksum mismatch**: retry; if it persists, check network/proxy interference. The current install is left unchanged.
- **GitHub API rate limit**: pin a version (`--version X.Y.Z`) or retry later.
- **No binary for this platform**: use `--channel source` (macOS/Termux/unsupported arch).
- **Windows "file in use" during update**: close the running `eiga-cli` process; if the updater staged a helper script, run it after exit. The staged-swap path leaves `install.json` at the previous version; run the installer or `eiga-cli self update` once more to refresh metadata.
- **`--build-from-source` fails the webview/bundle check**: install the GTK/WebKit development packages (and `uv`), or pass `--allow-browser-only` only if you intentionally want a browser-only local binary.
- **`self update` says "already up to date" but you want to reinstall**: rerun with `--force` (or reinstall with the installer).
- **Source update says "dirty tree"**: inspect local changes in the managed app dir, then rerun with `--force` only if you want to discard them.
- **Stale update lock**: if no update is running, delete the reported `.update.lock` file.
- **Python version errors (source channel)**: use Python 3.10–3.13.
- **`uv`/`git` missing (source channel)**: install `uv` and `git`, then rerun.
- **AUR / package-manager install**: do not use `self update`; use the package manager command shown by `eiga-cli self info`.

## Security

Release binaries are downloaded over HTTPS from GitHub Releases and verified against the release `SHA256SUMS` before install/swap. For higher assurance, pin `--version` and verify the published checksums manually before installing.

## Release asset contract

The updater expects release assets named:

```text
eiga-cli-<version>-linux-x86_64
eiga-cli-<version>-linux-aarch64
eiga-cli-<version>-windows-x86_64.exe
SHA256SUMS
```

published under tag `v<version>`. `SHA256SUMS` must contain standard `sha256sum` lines (`<hash>  <filename>`).
