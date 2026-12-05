# Architecture

## Runtime flow

1. `main.py` delegates to `eiga_cli.app.main()`.
2. Core loads config (`eiga_cli/config.py`) and resolves extension dir.
3. `eiga_cli.extensions.loader` discovers manifests, validates API/deps, imports modules, and registers commands.
4. `eiga_cli.cli` parses global args + selected extension command.
5. Core builds an `ExtensionContext` (http client, scraper, cache, prompts, settings, console/log).
6. Extension handler runs and returns a `MediaRequest`.
7. Core (`eiga_cli.media.Media`) performs play/download handoff (embedded player / yt-dlp / ffmpeg / browser / OS magnet handler).

## Modules

- `eiga_cli/app.py` — bootstrap, extension listing/info, dispatch, result handling.
- `eiga_cli/cli.py` — global args and dynamic command placeholders.
- `eiga_cli/config.py` — core config v2 (`extensions_dir`, download path, headers, cache TTL, per-extension settings).
- `eiga_cli/extensions/` — manifest validation, loader, registry, context.
- `eiga_cli/api/` — public extension SDK (`types`, `fetch`, `crawl`, `resolve`, `prompts`, `cache`, `errors`).
- `eiga_cli/media.py` — filename safety, download tool selection, player delegation.
- `eiga_cli/player.py` — embedded `eiga-player` argv mapping and status handling.

## Boundaries

- Core is source-neutral: no site selectors/domains/endpoints.
- Extensions own source discovery and URL resolution.
- Extensions return `MediaRequest`; they do not call download/player internals directly.
