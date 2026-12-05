# Legacy `src` compatibility shims

**Status:** deprecated, kept for one release, **removed in 0.8.0**.

The runtime lives in [`eiga_cli/`](../eiga_cli). `src/` no longer contains
implementation code; every module either re-exports the current object or, in
the case of `src.argparser`, explains why the old parser cannot be preserved.

| Legacy import | Current import |
|---|---|
| `src.cache.CatalogueCache` | `eiga_cli.api.cache.CatalogueCache` |
| `src.config` | `eiga_cli.config` |
| `src.logger.Logger` | `eiga_cli.logger.Logger` |
| `src.media.Media` | `eiga_cli.media.Media` |
| `src.player` | `eiga_cli.player` |
| `src.scraper` (`Link`, `Page`, `ScrapeError`, `Scraper`) | `eiga_cli.api` |
| `src.utils` | `eiga_cli.utils` |
| `src.version` | `eiga_cli.version` |
| `src.argparser.ArgParse` | extension commands (`eiga-cli <command> ...`) |

Extension authors should import only from `eiga_cli.api`; core internals such
as `eiga_cli.extensions.loader` are not public.

`src.providers` is an intentionally empty package so old imports do not fail.
There are no provider classes to migrate: source logic belongs in external
extensions.

### Names that are gone, not re-exported

Some provider-era names have no neutral equivalent and are **not** available
through the shims:

- `src.config.REMOTE_CONFIG_URL`, `validate_domain`, `validate_domains` — core
  no longer fetches or validates provider domains. Extension authors should use
  `eiga_cli.api.fetch_remote_json` and validate their own data.
- `src.argparser.ArgParse` — only the class name remains; `parse()` exits with a
  migration hint instead of parsing legacy flags.
- `src.providers.*` classes — removed with the provider packages.

Anything else in the table above resolves to the same object as the core, so
there is never a divergent second implementation.

The shim boundary is enforced by `scripts/verify.py` and CI: no module under
`eiga_cli/` and not `main.py` may import `src.*`.
