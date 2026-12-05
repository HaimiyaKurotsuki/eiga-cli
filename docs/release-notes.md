# Release notes draft (0.8.0, extension-runtime refactor)

> Draft for **0.8.0**. Validate live/manual behavior before publishing.

## Breaking changes

- **Source-specific CLI flags removed from core.** Old flags such as `--tamil`, `--english`, `--dubbed`, `--yts`, and provider-coupled `-s/-y/--latest` top-level usage are no longer part of the core parser. Use extension commands instead (see migration).
- **Core is source-neutral.** `eiga_cli/` and `config/config.json` contain no site/provider-specific domains, selectors, or endpoints. Source logic lives in extensions.
- **Config schema is v2.** Core config now uses `schema_version`, `extensions_dir`, `download_path`, `headers`, `cache_ttl_seconds`, and `extensions.<id>`. Old provider keys (`domains`, `endpoints`, `junk_titles`) are ignored by core.
- **Provider implementations and legacy `src/` shims removed from core.** `src/providers/*` provider classes are gone, and the remaining `src/*` re-export shims were removed in **0.8.0**. Import from `eiga_cli` / `eiga_cli.api` (see the mapping in [migration.md](migration.md#legacy-import-shims-removed-in-080)).

## Added

- Extension runtime: manifest discovery/validation, command registration, dependency ordering, and `ExtensionContext`.
- Public extension SDK: `eiga_cli.api` (`MediaRequest`, `Link/Page`, `Scraper`, prompt/cache/resolve helpers, errors).
- Built-in extension manager command: `eiga-cli extensions install|list|update|remove`.
- New extension-focused docs: architecture, CLI, API, manifest, starter, distribution, migration, verification.
- Reference extensions are ported to `eiga-extensions` (`moviesda`, `isaidub`, `dubbed`, `yts`).

## Migration summary

| Old | New |
|---|---|
| `eiga-cli --tamil -s leo -y 2023` | `eiga-cli moviesda -s leo -y 2023` |
| `eiga-cli --tamil --latest` | `eiga-cli moviesda --latest` |
| `eiga-cli --english -s "avatar" -y 2009` | `eiga-cli isaidub --english -s "avatar" -y 2009` |
| `eiga-cli --tamil --dubbed -s "spider man"` | `eiga-cli dubbed -s "spider man"` |
| `eiga-cli --yts -s "jjk" --play` | `eiga-cli yts -s "jjk" --play` |

Install extensions into the configured extensions dir:

```bash
eiga-cli extensions install https://github.com/HaimiyaKurotsuki/eiga-extensions.git
eiga-cli --list-extensions
```

See [migration.md](migration.md) and [extension-distribution.md](extension-distribution.md).

## Compatibility / deprecations

- Supported Python: 3.10–3.13.
- `src/*` imports were removed in 0.8.0; use `eiga_cli` / `eiga_cli.api` (see the [migration mapping](migration.md#legacy-import-shims-removed-in-080)).
- The old `src.argparser.ArgParse` and `src.providers` shims are gone in 0.8.0 as well.
- Live/manual playback and real-site verification remain maintainer-run before release.
