# Configuration

Core config is v2 and source-neutral.

Source of truth: `eiga_cli/config.py`, `config/config.json`.

## Defaults

```json
{
  "schema_version": 2,
  "extensions_dir": "../eiga-extensions",
  "download_path": "~/Downloads/",
  "headers": {
    "User-Agent": "eiga-cli/<version>"
  },
  "cache_ttl_seconds": 900,
  "extensions": {}
}
```

## Fields

- `schema_version` — config schema version (`2`).
- `extensions_dir` — where to discover extensions. Relative paths resolve from the config location (or repo root for `config/config.json` in this checkout). Can be overridden by `EIGA_EXTENSIONS_DIR` or `--extensions-dir`.
- `download_path` — default download directory.
- `headers` — default HTTP headers used by core requests (extension settings may add/override safe string headers).
- `cache_ttl_seconds` — catalogue cache TTL.
- `extensions` — per-extension settings object, keyed by extension id.

## Locations

- Source checkout (dev): `config/config.json`
- User config: `~/.config/eiga-cli/config.json` (Linux) / `%APPDATA%\eiga-cli\config.json` (Windows)
- Cache/data: `~/.cache/eiga-cli/` (Linux) / `%LOCALAPPDATA%\eiga-cli\` (Windows)
- Installed-extension record: `<extensions_dir>/.eiga-installed.json` (written by
  `eiga-cli extensions install`; optional, safe to delete). See
  [extension-distribution.md](extension-distribution.md).

## Legacy keys

Old provider-specific keys (`domains`, `endpoints`, `junk_titles`) are ignored by core config. Move source-specific settings into the extension's own config/defaults or `extensions.<id>` settings.
