# Extensions

`eiga-cli` is a source-neutral runtime. Source/catalogue logic lives in external extensions.

## How it works

- Core owns CLI bootstrap, config, HTTP client, scraper/crawler helpers, prompts/cache, and media playback/download handoff.
- Extensions own source-specific search, parsing, selection flow, and final media resolution.
- An extension returns a `MediaRequest`; core decides how to play/download it.

## Extension directory

The runtime resolves extensions from:

1. `--extensions-dir PATH`
2. `EIGA_EXTENSIONS_DIR`
3. `extensions_dir` in config
4. repo-local `./extensions/` (source checkout convenience)
5. platform default data dir (`~/.local/share/eiga-cli/extensions` on Linux)

This repo's default `config/config.json` points to `../eiga-extensions`.

To install extensions into the default extensions directory instead of pointing
config at a checkout, use the built-in manager:

```bash
eiga-cli extensions install /path/to/eiga-extensions
eiga-cli extensions install https://github.com/HaimiyaKurotsuki/eiga-extensions.git
eiga-cli extensions list
eiga-cli extensions update --all
eiga-cli extensions remove moviesda
```

See [extension-distribution.md](extension-distribution.md) for sources, pinning,
version/API compatibility and security notes.

## Commands

```bash
eiga-cli --list-extensions
eiga-cli --extension-info moviesda
eiga-cli moviesda -s leo -y 2023
eiga-cli yts -s "spider man" --play
```

Global flags include `--play/--download`, `--extensions-dir`, `--list-extensions`, `--extension-info`, `--no-extensions`, `--player-version`.

## Writing an extension

**Start with the step-by-step guide:** [extension-starter.md](extension-starter.md) (copy-paste template, ctx usage, common pitfalls).

Minimal shape — a directory with `eiga-extension.json` and a Python module:

```json
{
  "schema_version": 1,
  "id": "demo",
  "name": "Demo",
  "version": "0.1.0",
  "api": ">=1.0,<2.0",
  "description": "Demo extension",
  "module": "eiga_ext_demo",
  "entrypoint": "register"
}
```

```python
from eiga_cli.api import MediaRequest, add_search_args

def configure_parser(parser):
    add_search_args(parser)

async def run(ctx, args):
    # use ctx.http, ctx.scraper, ctx.prompts, ctx.cache
    return MediaRequest(url="https://example.invalid/video.mp4", title="Demo")

def register(registry):
    registry.add_command(name="demo", help="Demo", configure=configure_parser, handler=run)
```

Then verify it loads:

```bash
eiga-cli --extensions-dir /path/to/extensions-root --list-extensions
eiga-cli --extensions-dir /path/to/extensions-root --extension-info demo
```

See [extension-starter.md](extension-starter.md) for the full guide, [extension-api.md](extension-api.md) for the SDK surface, [extension-manifest.md](extension-manifest.md) for the manifest schema, and [extension-distribution.md](extension-distribution.md) for installing/updating. Real reference extensions: `moviesda` (simplest) and `yts` (most complex) in [`eiga-extensions`](https://github.com/HaimiyaKurotsuki/eiga-extensions).
