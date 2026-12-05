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

## Legacy import shims

`src/` is a **deprecated compatibility package**, not a second implementation.
Its modules re-export the current core objects and are scheduled for removal in
**0.8.0**. New code must import from `eiga_cli` or `eiga_cli.api`.

| Legacy import | Current import |
|---|---|
| `src.cache` | `eiga_cli.api.cache` |
| `src.config` | `eiga_cli.config` |
| `src.logger` | `eiga_cli.logger` |
| `src.media` | `eiga_cli.media` |
| `src.player` | `eiga_cli.player` |
| `src.scraper` | `eiga_cli.api` |
| `src.utils` | `eiga_cli.utils` |
| `src.version` | `eiga_cli.version` |

`src.providers` is an empty deprecated package; there are no provider classes
left to import. `src.argparser.ArgParse` is also removed and exits with a
pointer to extension commands. Provider-era names with no neutral equivalent
(`REMOTE_CONFIG_URL`, `validate_domain`, `validate_domains`) are not
re-exported; see [`src/README.md`](../src/README.md#names-that-are-gone-not-re-exported)
for the full list. Core code and `main.py` must never import `src.*`;
`scripts/verify.py` and CI enforce that boundary.
