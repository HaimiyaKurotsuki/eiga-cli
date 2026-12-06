# CLI behavior

Source of truth: `eiga_cli/cli.py`, `eiga_cli/app.py`, extension `register()`/`configure_parser()` functions.

## Core model

`eiga-cli` is a source-neutral runtime. Core parses global flags and loads extensions; extensions register subcommands.

## Global flags

| Flag | Effect |
|---|---|
| `--help` | Show global help and discovered extension commands |
| `--player-version` | Print embedded `eiga-player` version and exit |
| `-p`, `--play` | Resolve then play/stream via embedded player |
| `-d`, `--download` | Resolve then download (default) |
| `--print-url` | Resolve and print the final URL, then exit (no download/play) |
| `--extensions-dir PATH` | Override extension directory for this run |
| `--list-extensions` | List discovered extensions and status |
| `--extension-info ID` | Show one extension's manifest/command details |
| `--no-extensions` | Skip extension loading |
| `--log-level {error,warning,info,debug}` | Logging verbosity (reserved/minimal) |

`-p` and `-d` are mutually exclusive.

## Built-in extension management

`extensions` is owned by core and cannot be registered by an extension:

| Command | Effect |
|---|---|
| `eiga-cli extensions list [--json]` | List installed/discovered extensions and manifest-level status (does not load extension code) |
| `eiga-cli extensions install SOURCE [--id ID]... [--ref REF] [--force]` | Install from a local directory or git URL into the extensions dir |
| `eiga-cli extensions update ID` / `--all` | Reinstall from the recorded source |
| `eiga-cli extensions remove ID [--force]` | Remove an installed extension |

`SOURCE` may be one extension directory or a root containing several. Install
validates manifests and API ranges before copying, and records the source in
`<extensions_dir>/.eiga-installed.json` for `update`. See
[extension-distribution.md](extension-distribution.md).

## Extension commands

Commands are registered by extensions at startup. Example (from `eiga-extensions`):

- `moviesda` (alias `tamil`) — `-s/--search`, `-y/--year`, `--latest`
- `isaidub` (alias `english`) — `-s/--search`, `-y/--year`, `--english/--dubbed`
- `dubbed` — `-s/--search`, `-y/--year`
- `yts` — `-s/--search`, `-y/--year`

Command-specific flags are owned by the extension parser.

## Exit behavior

- `0` success / help / info commands
- `1` runtime/extension/selection/media error
- `2` invalid CLI usage / unknown command/extension id
- `130` interrupted/cancelled

The internal flags `--_yt-dlp` and `--_play` are reserved for the embedded player/bundled shim and bypass normal CLI parsing.
