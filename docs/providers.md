# Providers (legacy name: now extensions)

> **Historical naming note.** Current core has no providers or provider flags.
> This page only maps the old vocabulary to the extension model.

Provider-specific source logic was removed from core.

The equivalent unit is now an **extension**:

- discovered by manifest (`eiga-extension.json`)
- loaded by `eiga_cli.extensions.loader`
- registers command(s)
- resolves a title to a `MediaRequest`

See:
- [extensions.md](extensions.md)
- [extension-api.md](extension-api.md)
- [extension-manifest.md](extension-manifest.md)

The ported reference extensions live in `/home/karthi/Projects/eiga-extensions` (`moviesda`, `isaidub`, `dubbed`, `yts`).
