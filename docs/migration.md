# Migration (provider flags -> extensions)

This refactor makes `eiga-cli` source-neutral.

## What changed

- Core no longer ships site-specific providers/selectors/domains.
- Old provider flags are replaced by extension commands.
- Core config v2 stores runtime settings + `extensions_dir`; provider domains/endpoints moved to extensions.

## Command mapping

| Old | New (with `eiga-extensions`) |
|---|---|
| `eiga-cli --tamil -s leo -y 2023` | `eiga-cli moviesda -s leo -y 2023` |
| `eiga-cli --tamil --latest` | `eiga-cli moviesda --latest` |
| `eiga-cli --english -s "avatar" -y 2009` | `eiga-cli isaidub --english -s "avatar" -y 2009` |
| `eiga-cli --tamil --dubbed -s "spider man"` | `eiga-cli dubbed -s "spider man"` |
| `eiga-cli --yts -s "jjk" --play` | `eiga-cli yts -s "jjk" --play` |

## Config migration

Old:

```json
{ "domains": {...}, "endpoints": {...}, "download_path": "...", "junk_titles": [...] }
```

New core config:

```json
{
  "schema_version": 2,
  "extensions_dir": "../eiga-extensions",
  "download_path": "~/Downloads/",
  "headers": {"User-Agent": "eiga-cli/<version>"},
  "cache_ttl_seconds": 900,
  "extensions": {}
}
```

Put source-specific settings in extension manifests/defaults or `extensions.<id>`.

## For extension authors

See `docs/extensions.md`, `docs/extension-api.md`, and `docs/extension-manifest.md`.

## Legacy import shims (removed in 0.8.0)

The deprecated `src/` compatibility package was **removed in 0.8.0**. Those
imports now raise `ModuleNotFoundError`; there is no second implementation and
no re-export layer. New and updated code must import from `eiga_cli` or
`eiga_cli.api`.

The old→new mapping below remains useful when migrating an old checkout:

| Legacy import (gone) | Current import |
|---|---|
| `src.cache` | `eiga_cli.api.cache` |
| `src.config` | `eiga_cli.config` |
| `src.logger` | `eiga_cli.logger` |
| `src.media` | `eiga_cli.media` |
| `src.player` | `eiga_cli.player` |
| `src.scraper` | `eiga_cli.api` |
| `src.utils` | `eiga_cli.utils` |
| `src.version` | `eiga_cli.version` |

`src.providers` never had replacement classes: source logic lives in external
extensions. `src.argparser.ArgParse` is gone in favor of extension commands.
Provider-era names with no neutral equivalent (`REMOTE_CONFIG_URL`,
`validate_domain`, `validate_domains`) were never re-exported; use
`eiga_cli.api.fetch_remote_json` and validate extension data in the extension.
Core code and `main.py` must never import `src.*`; `scripts/verify.py` and CI
enforce that boundary.

## Managed install layout (0.8.x)

Older `install.sh`/`install.ps1` copied a bare binary into the PATH directory with no install metadata, and updates meant rebuilding from source manually.

The new installers default to the **binary release** channel and write `install.json` so `eiga-cli self update` can verify and swap releases safely. To migrate an existing manual install, rerun the installer once:

```bash
curl -fsSL https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.sh | bash
```

See [installation.md](installation.md) for channels, paths, `self update`/`self rollback`, and uninstall.
