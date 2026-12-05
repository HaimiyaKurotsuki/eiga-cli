# eiga-cli Extension Runtime — Architecture Refactor Plan

> **Historical document — implemented, not current instructions.**
> This file is the planning and decision record for the extension-runtime
> refactor. The "current state" sections below describe the repository
> **before** the refactor and are intentionally left unchanged for history.
> For current behavior start at [README.md](README.md), then read
> [architecture.md](architecture.md), [extensions.md](extensions.md),
> [extension-api.md](extension-api.md), and [migration.md](migration.md).

- **Status:** Historical — implemented (retained for design history)
- **Date:** 2026-12-04
- **Scope:** Turn `eiga-cli` into a source-agnostic runtime/SDK. Move every site-specific provider, domain, selector and provider flag into the separate `eiga-extensions` repository.
- **Review file:** retained as a decision record; implementation has landed. Do not use it as setup or usage documentation.

---

## 0. Verified current-state analysis

This plan was checked against the actual repository, not written from assumptions. Audit date: **2026-12-04**, HEAD `bb593c4`. The working tree contained only the task-manager changes for Task 016. `python -m unittest discover -s tests` reported **129 tests, all OK**, in ~2.36 s.

### 0.1 Code inventory

| Area | Files | Lines | Share of Python/JSON |
| --- | ---: | ---: | ---: |
| Provider packages (`src/providers/**`) | 10 | 924 | 45.9% |
| Site config (`config/config.json`) | 1 | 47 | 2.3% |
| Core runtime (`main.py` + `src/*.py`) | 11 | 1,041 | 51.8% |
| **Total** | **22** | **2,012** | **100%** |

Provider breakdown: `base.py` 263, `yts/provider.py` 455, `dubbed/provider.py` 71, `isaidub/provider.py` 50, `moviesda/provider.py` 38, `providers/__init__.py` 35, package `__init__.py` files 12.

The important result is that **just under half of the current code is provider/site logic**, and a meaningful part of the remaining "core" is still source-shaped:

- `src/config.py` contains 3 domains, 10 endpoint keys, and `validate_domains()` requires the exact names `moviesda`, `isaidub`, `yts`.
- `src/argparser.py` (128 lines) defines 5 source flags (`--tamil`, `--english`, `--yts`, `--dubbed`, `--latest`) plus `-s`/`-y` and a 13-branch validation matrix.
- `src/scraper.py` hardcodes site selector groups: `.f`, `.folder`, `.pagination`, `.pagecontent`, `rel=next`, `.dlink`, `a.coral`, `div.latest`.
- `src/utils.py::is_valid()` hardcodes a Tamil title regex: `Tamil \d{4}(?: Dubbed)? Movies`.
- `src/providers/base.py::validate_search()` hardcodes the "Tamil letter" year requirement and message; `_same_listing()` documents a TamizhFlix rule.
- `src/providers/yts/provider.py` hardcodes `/ajax/series/...` (line 336), `https://data.vidsrc.sh/api.php` (line 205), the `VidSrc VIP` preference (line 188), the `lightserv` exclusion (line 163), and all YTS selectors (`qbox-*`, `srvMixin`, `li[data-src]`, `a.magnet-link`).
- `src/media.py` derives filenames from `?path=` and base64-encoded `?dl=` query parameters (lines 66–81), which is a source-shaped convention.
- `main.py` selects a provider directly from the provider flags (lines 21–25).
- `src/config.py` performs the remote domain refresh from a GitHub URL (`REMOTE_CONFIG_URL`, `fetch_config()`), which is source-specific by nature.

### 0.2 Test and documentation coupling

| Test file | Tests | Coupled to site logic? |
| --- | ---: | --- |
| `tests/test_providers.py` | 29 | Yes — moviesda/isaidub/dubbed |
| `tests/test_providers_yts.py` | 18 | Yes — YTS |
| `tests/test_argparser.py` | 10 | Mostly — provider flags |
| `tests/test_main.py` | 6 | Partly — provider selection |
| `tests/test_config.py` | 7 | Partly — domains/endpoints |
| `tests/test_scraper.py` | 12 | Partly — selectors |
| `tests/test_media.py` | 12 | Mostly reusable; two URLs use source-shaped patterns |
| `tests/test_player.py` | 14 | No |
| `tests/test_scripts.py` | 14 | No |
| `tests/test_utils.py` | 7 | `is_valid` Tamil regex |
| **Total** | **129** | **47 provider tests + ~23 flag/config tests** |

Note: `tests/test_providers.py` contains 30 `def test_*` symbols but runs 29 tests; the extra symbol is the module-level `test_config()` helper, not a test case.

`rg -i 'moviesda|isaidub|yts|tamil|dubbed|english'` hits 8 test files and, in the docs, `docs/providers.md` (63 hits), `docs/cli.md` (39), `docs/configuration.md` (23), `docs/open-questions.md` (21), `docs/architecture.md` (16), and `README.md` (11). `lab/` (YTS analysis/prototype) and `manual_checks.md` are entirely site-specific.

### 0.3 Build/release coupling

The package rename and provider extraction touch:

- `pyproject.toml`: `packages.find.include = ["src*"]`.
- `eiga-cli.spec`: `pathex=[str(root / 'src')]`.
- `scripts/verify.py`: `compileall main.py src scripts`.
- `scripts/bump_version.py`: tracks `src/config.py` for the User-Agent version.
- `.github/workflows/ci.yml`: `compileall -q main.py src scripts`.
- `.github/workflows/release.yml`: commits `pyproject.toml src/config.py PKGBUILD uv.lock`.
- `install.sh`/`install.ps1`: smoke-test the binary but assume the current flag UX.

### 0.4 Audit conclusions

1. The proposed boundary is correct: provider packages, site config, provider flags, site docs and provider tests are the parts that move. Fetching, crawling, prompts, caching, media and player stay.
2. The first draft missed three couplings that are now added to the migration map:
   - `src/utils.py::is_valid()` Tamil regex.
   - `src/media.py` `?path=`/`?dl=` filename heuristics.
   - YTS hardcoded AJAX/VidSrc endpoints and vendor names.
3. The core-neutrality CI check is feasible: after migration, a ripgrep over `eiga_cli/` and `config/` should return no site terms.
4. `/home/karthi/Projects/eiga-extensions` already exists but is **empty and not initialised**. The implementation plan includes creating its skeleton, not just moving files into it.

### 0.5 What was not verified

- Live source-site behaviour. The suite is offline and mocked; this audit did not make live requests.
- Extension import isolation across Linux, Windows, macOS and frozen binaries.
- Whether extension authors prefer subcommands or dynamic flags. This remains an approval decision.
- Legal review. This plan is an engineering separation, not legal advice.

### 0.6 How the audit was reproduced

```bash
cd /home/karthi/Projects/eiga-cli
git rev-parse --short HEAD                         # bb593c4
find src main.py config -type f \( -name '*.py' -o -name '*.json' \) -print0 \
  | xargs -0 wc -l | sort -n                       # code inventory
rg -n -i 'moviesda|isaidub|yts|tamil|dubbed|english' src main.py config
rg -n -i 'moviesda|isaidub|yts|tamil|dubbed|english' tests docs README.md AGENT.md
rg -c 'def test_' tests                            # per-file test counts
for f in tests/test_*.py; do \
  .venv/bin/python -m unittest discover -s tests -p "$(basename "$f")"; \
done                                               # per-file run counts
.venv/bin/python -m unittest discover -s tests     # Ran 129 tests ... OK
.venv/bin/python scripts/bump_version.py --check   # version consistent (0.6.9)
```

The remainder of this document is the design that follows from those measurements.

---

## 1. Why this refactor

The current repository mixes two different concerns:

1. **A reusable runtime** — HTTP fetching, scraping primitives, pagination, crawling, interactive pickers, caching, media selection, download/play handoff, player integration.
2. **Site-specific catalogue logic** — domains, endpoints, selectors, provider flags, language/source behaviour, release/quality/server walking, YTS magnet handling.

The second concern is where the legal/copyright exposure lives. It also makes the core brittle: every site change touches the core repository, and every new source requires editing `argparser.py`, `config.py`, `providers/__init__.py`, docs and tests.

**Target:** `eiga-cli` becomes a neutral runtime. It knows how to fetch, crawl, prompt, cache, play and download. It does **not** know any site, domain, selector, language or provider flag. All of that moves to user-managed extensions.

This gives us:

- A smaller, auditable core with no catalogue-specific code.
- Extensions that can be developed, versioned, licensed and distributed independently.
- A stable public API for scraping/crawling that extension authors can rely on.
- The ability to install extensions from a configurable directory at runtime, or ship none at all.

---

## 2. Goals and non-goals

### Goals

- Extract a clean, documented **extension API** and runtime from the current code.
- Move `moviesda`, `isaidub`, `dubbed` and `yts` logic out of `eiga-cli` into `/home/karthi/Projects/eiga-extensions`.
- Move provider-specific CLI flags out of `src/argparser.py`. Core parses only global/runtime flags; extensions declare their own commands and flags.
- Keep playback/download decisions in the core: an extension returns a final `MediaRequest`, and `eiga-cli` decides whether to play or download, where, and how.
- Provide reusable, documented scraping/crawling/pagination/prompt/cache helpers.
- Support runtime discovery of extensions from a configurable directory, with a sensible default.
- Keep the existing behaviour available through the migrated extensions.
- Document everything an extension author or reader needs.

### Non-goals (for this refactor)

- No sandboxing of extension code in v1. Extensions are trusted Python code (see §14).
- No remote extension installation or auto-update of extension code.
- No change to the `eiga-player` integration, playback backends or download tools.
- No new media sources. The four existing providers are ported, not rewritten.
- No YTS/magnet indexing in the core. YTS stays an extension concern.
- No attempt to make the core legally bulletproof. The core becomes source-neutral; extension operators remain responsible for what they install and use.

---

## 3. Target architecture

```text
┌──────────────────────────────────────────────────────────────────────┐
│ eiga-cli core                                                        │
│                                                                      │
│  main.py / eiga_cli.app                                              │
│    ├── global CLI parser + extension command registry               │
│    ├── config loader (extensions_dir, download_path, headers, ...)   │
│    ├── extension discovery + loader                                  │
│    ├── HTTP client + cookie/referer assembly                         │
│    ├── scraper / crawler / pagination SDK                            │
│    ├── prompt + cache + logging SDK                                  │
│    └── Media layer                                                   │
│          ├── play  → src/player.py → eiga_player                    │
│          └── download → yt-dlp / ffmpeg / browser / torrent handler │
└──────────────────────────────────────────────────────────────────────┘
                              │  loads commands from
                              ▼
┌──────────────────────────────────────────────────────────────────────┐
│ /home/karthi/Projects/eiga-extensions (separate repo/folder)         │
│                                                                      │
│  moviesda/     eiga-extension.json + eiga_ext_moviesda/              │
│  isaidub/      eiga-extension.json + eiga_ext_isaidub/               │
│  dubbed/       eiga-extension.json + eiga_ext_dubbed/                │
│  yts/          eiga-extension.json + eiga_ext_yts/                   │
│  ...           user/third-party extensions                           │
└──────────────────────────────────────────────────────────────────────┘
```

### The boundary

An extension owns everything up to this point:

```text
CLI command args → catalogue search → interactive movie/release/quality/server selection
                 → final media URL
```

The core owns everything after it:

```text
MediaRequest(url, title, referer, kind, fallbacks, headers)
  → resolve play vs download intent
  → assemble headers/cookies
  → play via eiga-player, or download via yt-dlp/ffmpeg/browser/torrent handler
```

An extension **must not** start the player, call `yt-dlp`, open a browser or download bytes. It returns `MediaRequest` and lets the core decide. This is the rule that keeps `eiga-cli` useful and source-neutral.

---

## 4. Responsibility split

| Concern | Core | Extension |
| --- | --- | --- |
| Global CLI flags (`--play`, `--download`, `--list-extensions`, ...) | ✅ | ❌ |
| Provider-specific flags (`--tamil`, `--english`, `--yts`, `--dubbed`, `-y`, `-s`) | ❌ | ✅ declared in the extension |
| Command names and aliases (`moviesda`, `tamil`, `yts`, ...) | Registry only | ✅ declares them |
| Source domains, endpoints, selectors | ❌ | ✅ |
| Catalogue crawling and title filtering | ✅ generic primitives | ✅ policy/selectors |
| Release/quality/server resolution | ✅ generic resolver | ✅ policy/selectors |
| Interactive prompts | ✅ reusable helpers | ✅ calls them |
| Cache storage | ✅ namespaced by extension | ✅ chooses keys |
| Headers/cookies/referer assembly | ✅ | ✅ may add source headers |
| Play/download decision | ✅ | ❌ |
| Player/download implementation | ✅ | ❌ |
| Logging, config paths, HTTP client | ✅ | ❌ |

---

## 5. Proposed repository layouts

### 5.1 Core `eiga-cli`

Rename the importable package from `src/` to a stable public package. `src/` is not a good SDK name and is not importable by extension authors without knowing internals.

```text
eiga-cli/
  main.py                         # thin launcher: from eiga_cli.app import main
  eiga_cli/
    __init__.py                   # version, public exports
    app.py                        # main(), dispatch, error handling
    cli.py                        # global argparse + dynamic extension commands
    config.py                     # core config v2
    extensions/
      __init__.py
      loader.py                   # discovery, manifest validation, import
      registry.py                 # command registry
      context.py                  # ExtensionContext
      manifest.py                 # manifest dataclass + validation
    api/
      __init__.py                 # stable public SDK exports
      types.py                    # Link, Page, MediaRequest, RequestOptions
      errors.py                   # EigaError, ScrapeError, ExtensionError, ...
      fetch.py                    # Scraper.fetch_page / Page helpers
      crawl.py                    # collect, pagination, choice walking, resolve_all
      resolve.py                  # generic release/quality/server resolver
      prompts.py                  # choose_link, select, confirm, text
      cache.py                    # namespaced CatalogueCache
      source.py                   # optional SourceProfile/CatalogueSource helper
      remote.py                   # optional remote JSON config helper
    media.py                      # play/download handoff
    player.py                     # eiga-player bridge
    logger.py
    utils.py
    version.py
  config/
    config.json                   # core runtime config only
  docs/
    extensions.md                 # extension author guide
    extension-api.md              # SDK reference
    extension-manifest.md         # manifest schema
    migration.md                  # old flags → new commands
    architecture.md
    cli.md
    configuration.md
    verification.md
  tests/
    fixtures/extensions/demo/     # fixture extension for contract tests
    ...
```

A short compatibility shim can keep `src.*` importable for one release if needed, but the public contract is `eiga_cli.api`. Do not let extensions import `eiga_cli.extensions.loader` or other internals.

### 5.2 Extensions `eiga-extensions`

All existing extension code moves here. Each extension is a self-contained directory at the repository root.

```text
/home/karthi/Projects/eiga-extensions/
  README.md
  CONTRIBUTING.md
  extensions/                    # optional nesting; loader can scan root too
    moviesda/
      eiga-extension.json        # manifest
      eiga_ext_moviesda/
        __init__.py              # register(registry)
        extension.py             # command handler(s)
        config.json              # source domains/endpoints/selectors
        scrape.py                # site-specific selectors/helpers
        tests/
    isaidub/
      eiga-extension.json
      eiga_ext_isaidub/
      ...
    dubbed/
      eiga-extension.json
      eiga_ext_dubbed/
      ...
    yts/
      eiga-extension.json
      eiga_ext_yts/
      ...
```

Recommended loader rule: scan configured directory children, plus an optional `extensions/` child. Any directory containing `eiga-extension.json` is an extension. This supports both flat and nested layouts.

`dubbed` needs `moviesda` + `isaidub`. Two supported options:

1. **Declared dependency:** manifest `"requires": ["moviesda", "isaidub"]`; loader exposes loaded extension modules through `ctx.extensions.get("moviesda")`.
2. **Direct Python import:** `eiga_ext_dubbed` imports `eiga_ext_moviesda` and `eiga_ext_isaidub` because the extensions directory is on `sys.path`.

Recommendation: support both, document (1) as the preferred contract, and use it for `dubbed`. It keeps the dependency explicit without requiring a package index.

---

## 6. Extension contract

### 6.1 Manifest: `eiga-extension.json`

Use JSON rather than TOML so Python 3.10 works without adding `tomli`. The file must be small, validated and side-effect free.

```json
{
  "schema_version": 1,
  "id": "moviesda",
  "name": "Moviesda",
  "version": "0.1.0",
  "api": ">=1.0,<2.0",
  "description": "Tamil movie catalogue extension for eiga-cli.",
  "module": "eiga_ext_moviesda",
  "entrypoint": "register",
  "requires": [],
  "homepage": "https://example.invalid/eiga-extensions"
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `schema_version` | ✅ | Manifest schema. Start at `1`. |
| `id` | ✅ | Unique extension id, `[a-z0-9][a-z0-9_-]*`. Used for config namespacing/cache. |
| `name` | ✅ | Human display name. |
| `version` | ✅ | Extension version (semver). |
| `api` | ✅ | Required core API range. Loader rejects incompatible extensions. |
| `description` | ✅ | One-line summary for `--list-extensions`. |
| `module` | ✅ | Importable module name. |
| `entrypoint` | ❌ | Function to call; default `register`. |
| `requires` | ❌ | Other extension ids that must load first. |
| `homepage` | ❌ | Documentation/source link. |
| `defaults` | ❌ | Optional default settings merged under `ctx.settings`. |

Manifest validation rules:

- File must be a JSON object, ≤ 64 KB.
- `id`, `version`, `module` must match safe patterns; no path separators, no `..`.
- Duplicate ids across directories are an error for the second extension; the first wins and the conflict is reported.
- `api` is checked against `eiga_cli.api.API_VERSION`. Mismatch is a load failure, not a crash.
- `requires` must resolve after all extensions are discovered; missing dependencies put the extension in `blocked` state with a clear error.
- Unknown fields are ignored with a warning (forward compatibility).

### 6.2 Registration API

`eiga_ext_moviesda/__init__.py`:

```python
from eiga_cli.api import Registry


def register(registry: Registry) -> None:
    registry.add_command(
        name="moviesda",
        aliases=("tamil",),
        help="Search the Moviesda Tamil catalogue",
        configure=configure_parser,
        handler=run,
        description="Search, resolve and play/download Moviesda releases.",
    )
```

```python
import argparse
from eiga_cli.api import ExtensionContext, MediaRequest, add_search_args


def configure_parser(parser: argparse.ArgumentParser) -> None:
    add_search_args(parser)              # optional convenience helper: -s/--search, -y/--year
    parser.add_argument("--latest", action="store_true", help="Show latest releases")


async def run(ctx: ExtensionContext, args: argparse.Namespace) -> MediaRequest:
    ...
    return MediaRequest(
        url=resolved.url,
        title=resolved.title,
        referer=resolved.referer,
        kind=resolved.kind,
        fallbacks=resolved.fallbacks,
    )
```

Why a command callback instead of a static manifest of flags:

- Provider flag sets differ (`--latest` only on moviesda, `--english` on isaidub, magnet-only choices on yts).
- It uses standard `argparse`, so extension authors already know the API.
- Core never inspects extension-specific flags.
- `eiga-cli <command> --help` shows extension-owned help automatically.

### 6.3 Extensions must not own play/download

Handlers return `MediaRequest` or raise an extension error. They never call `player.play()`, `Media.download()`, `webbrowser`, `subprocess`, or `yt-dlp`. The core applies the user's global intent (`--play`/`--download`, default download) and the `kind` field.

Allowed `kind` values:

- `"media"` — direct media URL. Core plays or downloads per intent.
- `"stream"` — embed/watch page. Core always plays it in the embedded player (browser fallback), matching current behaviour.
- `"magnet"` — raw magnet. Play mode streams locally in the player; download mode hands it to the OS torrent handler.

---

## 7. Public SDK (`eiga_cli.api`)

This is the documented, stable surface. Everything else is internal.

### 7.1 Types

```python
@dataclass(frozen=True)
class Link:
    title: str
    url: str
    referer: str = ""

@dataclass
class Page:
    url: str
    soup: BeautifulSoup | None
    media_type: str = ""
    disposition: str = ""

    @property
    def is_media(self) -> bool: ...
    @property
    def is_hls(self) -> bool: ...

@dataclass(frozen=True)
class MediaRequest:
    url: str
    title: str
    referer: str = ""
    kind: Literal["media", "stream", "magnet"] = "media"
    fallbacks: tuple[str, ...] = ()
    headers: Mapping[str, str] = field(default_factory=dict)
    # Optional clean filename hint. The core sanitizes it and still falls back
    # to URL-derived naming when it is absent or unsafe.
    filename: str | None = None

@dataclass(frozen=True)
class RequestOptions:
    """Optional generic search values an extension can reuse."""
    query: str | None = None
    year: str | None = None
    latest: bool = False
    download: bool = True
```

`RequestOptions` is convenience only. Extensions are free to define their own dataclasses and flag names. The core's `download` intent is passed to the handler through `ctx.download` (and `RequestOptions.download` if the extension uses it).

### 7.2 `ExtensionContext`

```python
@dataclass
class ExtensionContext:
    extension: ExtensionInfo         # id, name, version, path, manifest
    config: CoreConfig               # read-only runtime config
    settings: Mapping[str, Any]      # merged extension settings
    http: httpx.AsyncClient          # shared client, configured headers
    scraper: Scraper
    cache: CatalogueCache            # already namespaced to this extension
    prompts: Prompts                 # choose_link / select / confirm / text
    log: Logger
    console: Console
    download: bool                   # global intent: False means --play
    data_dir: Path                   # per-extension writable data dir
    cache_dir: Path                  # per-extension cache dir
    extensions: ExtensionAccess      # .get(id) -> loaded extension handle
```

`ExtensionsContext` is constructed by the runtime after the command is selected. It must be safe for a handler to use without touching loader internals.

### 7.3 Scraper and fetch helpers

Keep the strong parts of `src/scraper.py`, but make site-specific selectors the caller's responsibility.

```python
class Scraper:
    async def fetch_page(client, url, referer="") -> Page: ...
    def links(page, selector, junk_titles=()) -> list[Link]: ...
    def entries(page, selector, junk_titles=()) -> list[Link]: ...
    def pages(page, selector, same_host=True) -> list[str]: ...
    def choices(page, spec: ChoiceSelectors, junk_titles=()) -> list[Link]: ...
    def latest(page, spec: LatestSelectors) -> list[Link]: ...
```

`ChoiceSelectors` / `LatestSelectors` are small dataclasses so an extension passes its own CSS selectors, label filters and fallback heuristics. The current behaviour (`.dlink`, `a.coral`, `.f`, `.folder`, `div.latest`, `.pagination`, etc.) moves into the moviesda/isaidub extensions.

### 7.4 Crawl helpers

```python
class CrawlSpec:
    entry_selector: str
    pagination_selector: str | None = None
    junk_titles: Sequence[str] = ()
    max_pages: int = 80
    same_host: bool = True
    cache_key: str | None = None

async def collect_catalogue(
    ctx: ExtensionContext,
    start: str,
    query: str | None = None,
    spec: CrawlSpec = ...,
) -> list[Link]: ...
```

```python
class ChoiceWalkSpec:
    choice_selectors: ChoiceSelectors
    pagination_selector: str | None
    max_pages: int = 50
    same_listing: bool = True
    unavailable_label: str = "Open episode page {page}"

async def walk_choices(
    ctx: ExtensionContext,
    first_page: Page,
    first_choices: list[Link],
    spec: ChoiceWalkSpec,
) -> list[Link]: ...
```

```python
class ResolveSpec:
    choice_selectors: ChoiceSelectors
    pagination_selector: str | None
    server_label_pattern: str | None
    max_hops: int = 25
    hls_policy: Literal["error", "allow"] = "error"

async def resolve_chain(
    ctx: ExtensionContext,
    initial: Link,
    spec: ResolveSpec,
) -> Link: ...
```

For future index builders and non-interactive tools, expose a generic BFS:

```python
async def resolve_all(
    ctx: ExtensionContext,
    initial: Link,
    spec: ResolveSpec,
    max_results: int = 500,
) -> list[Link]: ...
```

This is the primitive Task 016 (prebuilt catalogue index) will need, and it belongs in the runtime rather than in each extension.

### 7.5 Prompt helpers

Keep the current `InquirerPy` behaviour, hide the recursion workaround:

```python
async def choose_link(message, links, labels=None) -> Link: ...
async def select(message, choices, default=None) -> Any: ...
async def confirm(message, default=False) -> bool: ...
async def text(message, default="") -> str: ...
```

All helpers raise a core `SelectionCancelled` on Ctrl-C/EOF so the app can return a clean exit code.

### 7.6 Cache

`CatalogueCache` is constructed for the extension and namespaced:

```text
~/.cache/eiga-cli/extensions/<extension-id>/catalogue/<sha256>.json
```

- TTL stays 15 minutes by default, overridable per extension.
- Magnets/non-HTTPS URLs still fail `secure_url()` and are never written.
- Cache keys are arbitrary strings; the extension chooses them.
- `ctx.cache.load(key)` / `save(key, links)` only accept `list[Link]`.

### 7.7 Remote config helper (optional, recommended for domains)

The current core fetches a remote domain file. In the new architecture the core must not know any source URL. Provide a generic helper instead:

```python
async def fetch_remote_json(
    ctx: ExtensionContext,
    url: str,
    *,
    validator: Callable[[Any], Any],
    cache_key: str,
    ttl_seconds: int = 24 * 60 * 60,
) -> Any: ...
```

- Uses HTTPS, size cap, timeout, last-known-good cache under the extension's cache dir.
- Only stores data, never executes remote code.
- The extension supplies its own URL and validator.
- A failure returns the last-known-good value or raises a normal `ScrapeError`; core never shows a new user-facing error just because an extension's optional refresh failed.

This preserves the current "remote domains can change without a release" behaviour without coupling the core to moviesda/isaidub.

### 7.8 Errors and exit behaviour

```python
class EigaError(Exception): ...
class ScrapeError(EigaError): ...
class NoResultsError(EigaError): ...
class ExtensionError(EigaError): ...
class ManifestError(ExtensionError): ...
class ApiMismatchError(ExtensionError): ...
class SelectionCancelled(EigaError): ...
```

Core maps errors to exit codes:

- `0` success (play launched/download started).
- `1` user-facing resolution/scrape error.
- `2` extension manifest/load/CLI error.
- `130` interrupt/cancel.

A single extension load failure must not prevent other extensions from loading; `--list-extensions` shows the failed entry and reason.

---

## 8. CLI design

### 8.1 New UX: commands, not provider flags

The core should not accumulate `--tamil`, `--english`, `--yts`, `--dubbed`, `--latest`. Extensions declare commands and their own flags.

Proposed examples:

```bash
eiga-cli --list-extensions
eiga-cli --extensions-dir /path/to/extensions moviesda -s leo -y 2023
eiga-cli music                      # hypothetical third-party extension command
eiga-cli moviesda --latest
eiga-cli isaidub --dubbed -s "Spider Man"
eiga-cli dubbed -s "Spider Man"
eiga-cli yts -s "spider man 2026"
eiga-cli yts -s jjk -y 2020 --play
eiga-cli moviesda -s vikram --play
```

Old → new mapping:

| Old | New |
| --- | --- |
| `eiga-cli --tamil -s leo -y 2023` | `eiga-cli moviesda -s leo -y 2023` (or alias `eiga-cli tamil -s leo -y 2023`) |
| `eiga-cli --tamil --latest` | `eiga-cli moviesda --latest` |
| `eiga-cli --tamil --dubbed -s "Spider Man"` | `eiga-cli dubbed -s "Spider Man"` |
| `eiga-cli --english -s "Spider Man"` | `eiga-cli isaidub --english -s "Spider Man"` |
| `eiga-cli --yts -s "spider man 2026"` | `eiga-cli yts -s "spider man 2026"` |
| `eiga-cli --tamil -s vikram --play` | `eiga-cli moviesda -s vikram --play` |

Aliases are declared by the extension (`tamil` for `moviesda`, etc.). This lets the old vocabulary remain without the core knowing what "Tamil" means.

### 8.2 Global flags (core)

| Flag | Purpose |
| --- | --- |
| `-p`, `--play` | Play instead of download. |
| `-d`, `--download` | Download (default). |
| `--extensions-dir PATH` | Override the configured extension directory for this run. |
| `--list-extensions` | Print loaded extensions, commands, versions, paths and load errors. |
| `--extension-info ID` | Show one extension's manifest, commands and settings. |
| `--no-extensions` | Start without loading extensions (debug/help). |
| `--version` | Core version. |
| `--player-version` | Embedded `eiga-player` version. |
| `--log-level` | `error`, `warning`, `info`, `debug`. |
| `--help` | Global help + dynamically listed commands. |

Internal flags must still be dispatched before normal parsing:

- `--_play` — detached player child re-entry.
- `--_yt-dlp` — mpv's yt-dlp shim.

### 8.3 Flag placement

`-p/--play` and `-d/--download` should work before or after the command. A small `argv` pre-scan extracts core global flags, then the remaining args go to the selected extension subparser. This avoids argparse's "global options must precede subcommands" limitation and keeps extension parsers simple.

Rules:

- Extension flags are only valid after their command: `eiga-cli moviesda -s leo`.
- Unknown flags produce a normal argparse error naming the active command.
- `eiga-cli --help` lists commands from loaded extensions; with no extensions it explains how to set `extensions_dir`.
- `eiga-cli <command> --help` shows extension-owned args.
- If an extension command has an alias that conflicts with another command or alias, the second registration fails with a clear `ExtensionError`.

### 8.4 Optional legacy compatibility

Do **not** put old provider flags back into the core. If compatibility is needed, add it in `eiga-extensions` as an optional `legacy` extension that registers a command (e.g. `eiga-cli legacy --tamil -s leo ...`) or as a shell alias/wrapper. The core only provides the generic command registry.

Recommendation: ship a major version (`0.7.0` or `1.0.0`) with the new UX, keep the old release installable, and include a migration table in `docs/migration.md`. Add the optional legacy wrapper after the main migration if users need it.

---

## 9. Extension discovery and loading

### 9.1 Directory precedence

Resolve the extension directory once at startup:

1. `--extensions-dir PATH` (CLI).
2. `EIGA_EXTENSIONS_DIR` environment variable.
3. `extensions_dir` in the core config file.
4. Repo-local `./extensions/` if it exists (development convenience).
5. Platform default:
   - Linux/macOS: `$XDG_DATA_HOME/eiga-cli/extensions` or `~/.local/share/eiga-cli/extensions`.
   - Windows: `%LOCALAPPDATA%\eiga-cli\extensions`.

For this workspace, `config/config.json` will set:

```json
"extensions_dir": "../eiga-extensions"
```

which resolves to `/home/karthi/Projects/eiga-extensions` for a source checkout. The installed binary uses the XDG default unless the user config overrides it.

If the directory is missing:

- Do not fail startup.
- Load zero extensions.
- `--help` still works and prints a short hint.
- `--list-extensions` prints the resolved path and "directory not found".

### 9.2 Discovery algorithm

```text
root = resolve_extensions_dir()
candidates = []
for child in sorted(root.iterdir()):
    if child is dir and contains eiga-extension.json: candidates.append(child)
    if child.name == "extensions" and dir:
        for grandchild with manifest: candidates.append(grandchild)
validate manifests → detect duplicate ids → resolve requires graph
add root (and nested extensions dirs) to sys.path
import each module in dependency order
call entrypoint(registry)
```

- Skip hidden dirs, `__pycache__`, `node_modules`, `.git`, and names starting with `_`.
- Do not follow symlinks outside the configured root unless `--allow-external-extensions` is added later. For v1, allow symlinks but warn in docs.
- Import errors, syntax errors and registration errors are captured per extension.
- A failed extension is marked `failed` with an error string; it does not stop others.
- A missing `requires` dependency marks the extension `blocked`.
- API mismatch is `failed` with a compatibility message.
- Loading happens once per process. A `--reload-extensions` flag is optional and not needed for v1.

### 9.3 `--list-extensions` output

```text
Extension directory: /home/karthi/Projects/eiga-extensions

ID        NAME       VERSION  API       COMMANDS              STATUS
moviesda  Moviesda   0.1.0    1.x       moviesda, tamil       ok
isaidub   Isaidub    0.1.0    1.x       isaidub, english      ok
dubbed    Dubbed     0.1.0    1.x       dubbed                ok
yts       YTS        0.1.0    1.x       yts                   ok
broken    Broken     0.0.1    1.x       —                     failed: missing dependency 'x'
```

`--extension-info ID` prints the manifest, resolved path, commands, aliases and merged settings (secrets masked if a future settings schema marks them).

### 9.4 Isolation

V1 is in-process. Document clearly:

> Extensions are arbitrary Python code. Installing an extension is equivalent to running its code with your user permissions. Only use extensions you trust. `eiga-cli` does not sandbox, audit or endorse extensions.

Future options (not in this refactor): subprocess-based extension workers, signed manifests, allowlists. Design the `ExtensionContext` boundary so a subprocess transport could be added later without changing extension handlers.

---

## 10. Configuration v2

### 10.1 New core config

`config/config.json` (source checkout) and `$XDG_CONFIG_HOME/eiga-cli/config.json` (installed) share one schema:

```json
{
  "schema_version": 2,
  "extensions_dir": "../eiga-extensions",
  "download_path": "~/Downloads/",
  "headers": {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"
  },
  "cache_ttl_seconds": 900,
  "extensions": {
    "moviesda": {
      "domains": { "site": "https://example.invalid" }
    }
  }
}
```

| Field | Meaning |
| --- | --- |
| `schema_version` | `2`. Used to migrate/ignore old keys. |
| `extensions_dir` | Extension root. Relative paths resolve against the config file's directory (or the repo root in a source checkout). |
| `download_path` | Unchanged. |
| `headers` | Core defaults passed to HTTP, player, yt-dlp/ffmpeg. Extension headers merge on top. |
| `cache_ttl_seconds` | Default catalogue cache TTL. |
| `extensions` | Per-extension settings, keyed by extension id. Passed as `ctx.settings`. |

Removed from core config:

- `domains` (moviesda/isaidub/yts).
- `endpoints` (catalogue paths).
- `junk_titles` (site-specific; moves into extensions).
- `REMOTE_CONFIG_URL` / remote domain refresh. Extensions own their own remote data via `fetch_remote_json`.

A legacy `domains`/`endpoints` block is ignored with a one-time warning and logged. Do not silently forward it to extensions because the shapes differ.

### 10.2 Extension settings

`ctx.settings` is merged in this order (later wins):

1. Manifest `defaults` (optional).
2. Extension package `config.json` (optional).
3. Core config `extensions.<id>` (user override).
4. Environment overrides (optional future; not in v1).

Extensions validate their own settings and raise `ExtensionError` with a clear message on bad values. The core only requires that the merged value is a mapping.

### 10.3 Config path migration

- On first run of v2, if the config file has `domains`/`endpoints`, log a deprecation warning and ignore them.
- Do not rewrite the user's file automatically in v1. Provide a `scripts/migrate_config.py` helper if needed.
- The new default config is created on install if missing.
- The old cached `~/.cache/eiga-cli/config.json` (domains) is no longer read by the core. Extensions may read/migrate their own old values if desired.

---

## 11. Media handoff (core-owned)

`MediaRequest` replaces `ResolvedLink` as the public boundary. Core behaviour is preserved:

```text
MediaRequest
  │
  ├── kind == "stream"  → always play via src/player.py (kind=stream)
  ├── kind == "magnet"  → intent == play ? player local torrent stream
  │                                         : OS torrent handler
  └── kind == "media"   → intent == play ? player.play(kind=media)
                                          : download chooser (yt-dlp/ffmpeg/browser)
```

Details to keep from today's implementation:

- Core adds `Referer` from `MediaRequest.referer` if set.
- Core adds `Cookie` from the shared `httpx` cookie jar for the final URL.
- `MediaRequest.headers` merges over core headers; CR/LF-bearing keys/values are dropped.
- `kind="stream"` preserves a safe fragment (e.g. `#watch`) and passes ordered `fallbacks` to the player as `--fallback`.
- Magnets bypass `yt-dlp`/`ffmpeg`/VLC entirely.
- Download mode never starts the player for magnets.
- Filename generation, safe paths, duplicate-name handling and external tool selection stay in `src/media.py`.
- `MediaRequest.filename` is an optional, sanitized hint. The current `?path=`/base64 `?dl=` heuristics can remain as a generic fallback, but source-specific naming should be supplied by the extension through this field. This removes the last source-shaped URL convention from the core.
- Player detection, `EIGA_NO_WEBVIEW`, detached `--_play`, and exit-code mapping stay in `src/player.py`.

`MediaRequest` validation in the core:

- `url` must be a non-empty string.
- `kind` must be one of the three values.
- `fallbacks` must be a tuple/list of strings; canonicalized and deduplicated.
- `headers` must be a mapping of strings; CR/LF values dropped, not fatal.
- `title` defaults to `"Movie"` if empty.

Extensions that need to return a non-URL action (e.g. "open episode page") should use the core prompt helpers to keep the flow interactive and return a real `MediaRequest` at the end. If an extension truly cannot resolve media, raise `NoResultsError`/`ExtensionError`.

---

## 12. File-by-file migration map

| Current file | New home |
| --- | --- |
| `main.py` | Thin launcher; logic moves to `eiga_cli/app.py`. |
| `src/argparser.py` | Split: global flags → `eiga_cli/cli.py`; provider flags → each extension's `configure_parser()`. |
| `src/config.py` | Core config v2 → `eiga_cli/config.py`; site domains/endpoints → extension `config.json` files. |
| `src/providers/__init__.py` | Removed; replaced by `eiga_cli/extensions/registry.py` + loader. |
| `src/providers/base.py` | Generic parts → `eiga_cli/api/types.py`, `crawl.py`, `resolve.py`, `prompts.py`, `source.py`; provider-specific defaults → extensions. |
| `src/providers/moviesda/provider.py` | `eiga-extensions/moviesda/eiga_ext_moviesda/`. |
| `src/providers/isaidub/provider.py` | `eiga-extensions/isaidub/eiga_ext_isaidub/`. |
| `src/providers/dubbed/provider.py` | `eiga-extensions/dubbed/eiga_ext_dubbed/` (depends on moviesda + isaidub). |
| `src/providers/yts/provider.py` | `eiga-extensions/yts/eiga_ext_yts/`. |
| `src/scraper.py` | Generic fetch/parse → `eiga_cli/api/fetch.py`; selector-specific `entries/pages/choices/latest` become configurable SDK helpers. |
| `src/media.py` | `eiga_cli/media.py` (core-owned). Remove the source-shaped `?path=`/base64 `?dl=` filename heuristics or keep them as a generic last resort; extensions supply `MediaRequest.filename` for site-specific naming. |
| `src/player.py` | `eiga_cli/player.py` (core-owned). |
| `src/cache.py` | `eiga_cli/api/cache.py` (namespaced). |
| `src/logger.py` | `eiga_cli/logger.py`. |
| `src/utils.py` | `eiga_cli/utils.py`; re-export public helpers from `eiga_cli.api`. Remove the hardcoded `Tamil \d{4}(?: Dubbed)? Movies` regex from `is_valid()` and replace it with a generic title predicate or an extension-supplied filter. |
| `src/providers/yts/provider.py` (vendor endpoints) | The `/ajax/series/...` path, `https://data.vidsrc.sh/api.php`, `VidSrc VIP` preference, `lightserv` exclusion and all `qbox-*`/`srvMixin`/`magnet-link` selectors move with the YTS extension; none may remain in `eiga_cli/api`. |
| `src/version.py` | `eiga_cli/version.py` + `API_VERSION` constant. |
| `config/config.json` | Core-only schema v2. |
| `tests/test_argparser.py` | Rewritten as `tests/test_cli.py` for global flags + dynamic commands. |
| `tests/test_config.py` | Rewritten for config v2 + legacy-key handling. |
| `tests/test_main.py` | Rewritten for app bootstrap + extension dispatch. |
| `tests/test_media.py` | Stays in core; update `ResolvedLink` → `MediaRequest`. |
| `tests/test_player.py` | Stays in core. |
| `tests/test_providers.py` | Moves to `eiga-extensions` (moviesda/isaidub/dubbed). |
| `tests/test_providers_yts.py` | Moves to `eiga-extensions/yts`. |
| `tests/test_scraper.py` | Stays in core; update for configurable selectors. |
| `tests/test_utils.py` | Stays in core; drop the Tamil-regex assertion or move it to the moviesda/isaidub extension tests. |
| `tests/test_scripts.py` | Stays in core; update for new package/version paths. |
| `lab/` | Moves to `eiga-extensions/lab/` or an archive branch. Core keeps no site experiments. |
| `manual_checks.md` | Moves to `eiga-extensions` or docs archive; core keeps a generic manual checklist. |
| `eiga-cli.spec` | Update package path/entry; core binary does not bundle site extensions by default. |
| `install.sh` / `install.ps1` | Create config dir + default extension dir; print extension setup instructions. |
| `scripts/bump_version.py` | Update version file paths (`eiga_cli/config.py` instead of `src/config.py`); add `API_VERSION` check. |
| `.github/workflows/ci.yml` | Core tests + fixture extension contract test; no live source tests. |
| `.github/workflows/release.yml` | Build core binary; optionally an `--with-extensions` variant later. |
| `docs/providers.md` | Replaced by `docs/extensions.md`; source-specific docs move to `eiga-extensions`. |
| `README.md`, `AGENT.md` | Rewrite for core/extension split. |

---

## 13. Implementation phases

### Phase 0 — Baseline and guardrails

- [ ] Record current behaviour and test count (129 tests, all pass) as the baseline.
- [ ] Add a core-neutrality CI check: fail if `eiga_cli/` or `config/config.json` contains site names/domains (allow `docs/` and fixtures).
- [ ] Create `tests/fixtures/extensions/demo/` with a minimal working extension.
- [ ] Decide the final version number for the breaking release (suggest `0.7.0` or `1.0.0`).
- [ ] Confirm open decisions in §17 before coding.

### Phase 1 — Extract the SDK without changing behaviour

- [ ] Create the `eiga_cli/` package and move core modules.
- [ ] Split `src/providers/base.py` into `types`, `fetch`, `crawl`, `resolve`, `prompts`, `source`.
- [ ] Add `MediaRequest`, `ExtensionContext`, `Registry`, manifest dataclasses and error types.
- [ ] Add configurable selector specs (`CrawlSpec`, `ChoiceWalkSpec`, `ResolveSpec`, `LatestSelectors`).
- [ ] Keep the existing providers working through an internal adapter while tests still pass.
- [ ] Update `pyproject.toml`, imports, `main.py`, PyInstaller spec and `bump_version.py`.
- [ ] Full offline suite + build/smoke checks pass.

### Phase 2 — Loader, config v2 and dynamic CLI

- [ ] Implement manifest parsing/validation, discovery precedence, dependency ordering, duplicate-id detection, per-extension error isolation.
- [ ] Implement `--list-extensions`, `--extension-info`, `--extensions-dir`, `--no-extensions`.
- [ ] Build the global parser + dynamic extension subparsers. Add the argv pre-scan for `-p/-d` anywhere.
- [ ] Implement core config v2 with `extensions_dir`, per-extension settings and legacy-key warnings.
- [ ] Add namespaced cache and per-extension data/cache dirs.
- [ ] Add `fetch_remote_json`.
- [ ] Add tests for discovery, manifests, dynamic help, config precedence, cache namespacing and fixture extension execution.
- [ ] `--help` works with zero, one and several extensions.

### Phase 3 — Port all four providers to `/home/karthi/Projects/eiga-extensions`

- [ ] Create the extension repository/folder with `README.md`, `CONTRIBUTING.md`, `.gitignore`, and a shared dev/test setup.
- [ ] Port `moviesda` (search, latest, dubbed catalogue) with its domains, endpoints, selectors and `--latest`.
- [ ] Port `isaidub` (dubbed and English catalogues) with its domains, endpoints, selectors.
- [ ] Port `dubbed` as a dependent extension that composes moviesda + isaidub.
- [ ] Port `yts` (search, movies, series, packs, episodes, magnets, stream fallbacks, VidSrc preflight).
- [ ] Port `tests/test_providers.py` and `tests/test_providers_yts.py`; keep them offline with `httpx.MockTransport`.
- [ ] Add per-extension docs and example commands.
- [ ] Add a smoke test that loads all four extensions into the core runtime and lists their commands.

### Phase 4 — Remove provider code and old flags from core

- [ ] Delete `src/providers/**` from `eiga-cli`.
- [ ] Remove provider flags/validation from the core parser; keep only global flags.
- [ ] Remove site domains/endpoints/junk titles from core config.
- [ ] Remove the remote domain refresh from the core; extensions use `fetch_remote_json`.
- [ ] Remove site-specific tests, lab artifacts and docs from the core (or archive them).
- [ ] Rewrite `README.md`, `AGENT.md` and `docs/` for the new model.
- [ ] Add the migration table and release notes.
- [ ] Confirm the core contains no provider-specific code via the CI check.

### Phase 5 — Packaging, docs and release

- [ ] Update PyInstaller spec for `eiga_cli` and verify a binary with zero extensions starts and prints help.
- [ ] Update `install.sh`/`install.ps1` to create the config/default extensions directory and print setup instructions.
- [ ] Update `PKGBUILD` if needed.
- [ ] Update `scripts/verify.py`, `scripts/check_bundle.py`, `bump_version.py` and CI.
- [ ] Write `docs/extensions.md`, `docs/extension-api.md`, `docs/extension-manifest.md`, `docs/migration.md`.
- [ ] Run the full verification matrix on Linux/Windows targets.
- [ ] Tag the breaking release and publish migration notes.

### Phase 6 — Optional follow-ups (not required for the first release)

- [ ] Legacy flag compatibility extension.
- [ ] `--with-extensions` bundled build variant.
- [ ] Extension install/list/update helper.
- [ ] Subprocess isolation/signing.
- [ ] Task 016 prebuilt catalogue index built on `resolve_all`.

---

## 14. Documentation plan

The user asked specifically for docs that readers and extension creators can follow. The following docs are part of the deliverable:

| Document | Audience | Contents |
| --- | --- | --- |
| `docs/extensions.md` | Extension authors | What an extension is, repository layout, manifest, registration, context, command lifecycle, a complete example, testing, publishing. |
| `docs/extension-api.md` | Extension authors | Stable API reference: types, `ExtensionContext`, scraper, crawl/resolve helpers, prompts, cache, remote config, errors. Include signatures and examples. |
| `docs/extension-manifest.md` | Extension authors | Full `eiga-extension.json` schema, validation rules, API-version policy, dependencies. |
| `docs/architecture.md` | Contributors | Core/extension boundary, request flow, discovery, media handoff, package layout. |
| `docs/cli.md` | Users | Global flags, command routing, `--list-extensions`, examples, exit codes, old→new mapping. |
| `docs/configuration.md` | Users | Config v2 schema, `extensions_dir` precedence, per-extension settings, legacy migration. |
| `docs/migration.md` | Users | Old flags → new commands; what moved to extensions; how to install the extensions repo. |
| `docs/verification.md` | Contributors | Core tests, fixture extension, build/release checks. |
| `README.md` | Everyone | Short pitch: neutral runtime + external extensions, install, first run, links. |
| `AGENT.md` | AI/contributors | New rules: no site names/domains/selectors in core, API stability, where code belongs. |
| `eiga-extensions/README.md` | Extension users/authors | How to install, enable, configure and test the bundled extensions. |
| `eiga-extensions/<ext>/README.md` | Per-extension | Flags, supported sources, examples, known limitations. |

Documentation rules:

- Every public API item has a signature and a short example.
- The example extension is copy-pasteable and covered by a test.
- Site-specific docs (domains, flags, selectors) live only in `eiga-extensions`.
- The core docs never mention a specific source site except in the migration appendix (clearly marked as historical).
- Document the trust model and the legal disclaimer in both repos.

---

## 15. Testing and verification

### Core test suite

- Manifest parsing: required fields, bad types, oversized file, unsafe ids/modules.
- Discovery: precedence (CLI/env/config/repo/XDG), missing dir, nested `extensions/`, duplicate ids, dependency ordering, missing dependencies, load failure isolation, API mismatch.
- Dynamic CLI: command and alias registration, conflicts, `--help`, `--list-extensions`, `--extension-info`, unknown flags, `-p/-d` before/after the command.
- Handler contract: valid `MediaRequest`, bad `kind`, bad URL, CR/LF headers, fallback deduplication.
- Media handoff: media play/download, stream always plays, magnet play/download split, referer/cookie/header assembly, fallbacks, filename generation, external tool selection (mocked).
- Config: v2 schema, `extensions_dir` resolution, per-extension settings merge, legacy `domains`/`endpoints` ignored with warning, cache TTL.
- Cache: namespacing, TTL, size cap, magnet rejection, corrupt JSON.
- Remote helper: success, failure → last-known-good, checksum/size/HTTPS validation.
- Fixture extension: loads from `tests/fixtures/extensions/demo`, registers a command, returns a fake `MediaRequest`, and runs through the media layer with all subprocess/webbrowser calls mocked.
- Package/version: `bump_version.py --check`, import paths, PyInstaller spec contract.

### Extension test suite (`eiga-extensions`)

- Move and adapt the current provider tests.
- Keep all HTTP mocked; no live source requests in CI.
- Per-extension tests for parsing, pagination, selection, caching and error handling.
- A shared test helper/fixture package so each extension uses the same mock transport style.
- Optional integration job in the core repo: install the extensions repo at a pinned commit and run a load/list smoke test.

### Verification commands

```bash
# Core
.venv/bin/python scripts/verify.py --skip-bundle
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m compileall -q main.py eiga_cli scripts
.venv/bin/python scripts/bump_version.py --check
uv run pyinstaller --clean --noconfirm eiga-cli.spec
dist/eiga-cli --help
dist/eiga-cli --list-extensions
dist/eiga-cli --player-version
dist/eiga-cli --_yt-dlp --version
.venv/bin/python scripts/check_bundle.py dist/eiga-cli linux-x86_64

# Extensions
cd /home/karthi/Projects/eiga-extensions
python -m unittest discover -s tests
```

### Acceptance criteria

1. Core contains no site-specific names, domains, endpoints, selectors or provider flags in code/config.
2. `eiga-cli --list-extensions` loads all four extensions from the configured directory.
3. `eiga-cli moviesda -s ...`, `isaidub --english -s ...`, `dubbed -s ...` and `yts -s ...` reproduce today's flows.
4. Extensions return `MediaRequest`; only core plays/downloads.
5. Play/download/magnet/stream behaviour matches the current implementation.
6. A missing/broken extension does not prevent the others from loading.
7. `--extensions-dir` and config/env overrides work.
8. No extension code is required for `--help`, `--version`, `--player-version` or the internal flags.
9. Offline tests and build/release checks pass.
10. Docs are complete enough for a new extension author to build, load and test an extension without reading core source.

---

## 16. Build, packaging and release changes

- **Package rename:** `src/` → `eiga_cli/`. Public imports are `eiga_cli.api`. Keep a one-release `src` shim only if necessary.
- **Entry point:** `pyproject.toml` `[project.scripts] eiga-cli = "eiga_cli.app:main"`.
- **PyInstaller spec:** collect `eiga_cli` and `eiga_player`; remove `src` from `pathex`/hidden imports. The binary loads extensions from the filesystem, not from the bundle.
- **Default binary:** ships with zero site extensions. This is deliberate: the core release is neutral. Users install/point at `eiga-extensions`.
- **Optional bundled build:** later, `EIGA_BUNDLE_EXTENSIONS=/path` can collect a directory into the binary for convenience. Not part of the first release.
- **Install scripts:** create `$XDG_CONFIG_HOME/eiga-cli` and the default extension directory; print a short "install extensions" message. Do not fetch code automatically.
- **Versioning:** bump `pyproject.toml`, `eiga_cli/config.py` (User-Agent), `PKGBUILD`, `uv.lock`. Add `eiga_cli/api/__init__.py::API_VERSION` and check it in `bump_version.py`/CI.
- **Release notes:** call out the breaking CLI change, the new extensions repo and the migration table.
- **CI:** core tests + fixture contract test on Python 3.10 and 3.13. Extension repo has its own CI. Add the core-neutrality check.
- **PKGBUILD:** core package only; do not depend on a specific extension repo.

---

## 17. Risks and open decisions

| # | Decision / risk | Recommendation |
| --- | --- | --- |
| 1 | Manifest format: JSON vs TOML | **JSON** (`eiga-extension.json`) for Python 3.10 with no new dependency. |
| 2 | CLI UX: subcommands vs dynamic flags | **Subcommands** (`eiga-cli moviesda ...`) with extension-declared aliases. Cleaner and collision-free. |
| 3 | Extension execution isolation | **In-process v1**, documented trust model. Design the context boundary for future subprocess isolation. |
| 4 | Legacy flags | **Clean break** in the first extension release; optional `legacy` wrapper extension later. |
| 5 | Cross-extension dependency (`dubbed`) | **Manifest `requires` + `ctx.extensions.get(id)`**; allow direct imports as a fallback. |
| 6 | Remote domain updates | Move to **`fetch_remote_json` per extension**; remove remote config from core. |
| 7 | Extension settings location | **Core config `extensions.<id>`** merged over extension defaults. |
| 8 | Default extensions dir | Workspace config: `../eiga-extensions`. Installed default: XDG data dir. CLI/env override wins. |
| 9 | Bundling extensions in the binary | **No** by default. Optional later. |
| 10 | Package rename scope | Do it now; `src` is not a public API. Provide a short shim only if migration friction is high. |
| 11 | API compatibility policy | Semver `API_VERSION`; manifest range check; deprecate for one minor release before removal. |
| 12 | Extension dependencies (pip packages) | Document that users install dependencies into the same environment; do not auto-install. |
| 13 | Index/Task 016 | Keep it out of the core; build on `resolve_all` in the extension repo or a separate index tool. |
| 14 | Legal review | The core becomes source-neutral, but extensions still scrape third-party sites. Both repos need clear disclaimers. This plan is an engineering separation, not legal advice. |

---

## 18. Appendix A — Example extension

`/home/karthi/Projects/eiga-extensions/demo/eiga-extension.json`:

```json
{
  "schema_version": 1,
  "id": "demo",
  "name": "Demo",
  "version": "0.1.0",
  "api": ">=1.0,<2.0",
  "description": "Minimal example extension for eiga-cli.",
  "module": "eiga_ext_demo",
  "entrypoint": "register"
}
```

`/home/karthi/Projects/eiga-extensions/demo/eiga_ext_demo/__init__.py`:

```python
import argparse

from eiga_cli.api import ExtensionContext, Link, MediaRequest, add_search_args


def configure_parser(parser: argparse.ArgumentParser) -> None:
    add_search_args(parser)
    parser.add_argument("--demo", action="store_true", help="Use the demo path")


async def run(ctx: ExtensionContext, args: argparse.Namespace) -> MediaRequest:
    query = " ".join(args.search)
    ctx.console.print(f"Searching demo catalogue for: {query}")

    # Extensions provide their own selectors and crawl policy.
    page = await ctx.scraper.fetch_page(ctx.http, "https://example.invalid/catalogue")
    links = ctx.scraper.entries(page, ".item a[href]")
    if not links:
        raise ValueError("No demo results found.")

    chosen = await ctx.prompts.choose_link("Select a demo item:", links)
    return MediaRequest(
        url=chosen.url,
        title=chosen.title,
        referer=chosen.referer,
        kind="media",
    )


def register(registry) -> None:
    registry.add_command(
        name="demo",
        aliases=(),
        help="Run the demo extension",
        configure=configure_parser,
        handler=run,
    )
```

`eiga-cli demo -s hello --play` would load the extension, run the handler, and let the core play the returned URL.

---

## 19. Appendix B — Core-neutrality rule

After the migration, this should be true:

```bash
# No site names/domains/selectors in core code or core config.
rg -i "moviesda|isaidub|yts|tamil|dubbed|english" eiga_cli/ config/
# Expected: no matches (docs/tests/fixtures excluded).
```

If a future feature needs site-specific knowledge, it belongs in an extension or in the generic SDK as a configurable option. The core must remain a runtime.

---

## 20. Approval checklist

Please confirm or change these before implementation:

- [ ] Approve the **subcommand CLI UX** (`eiga-cli moviesda ...`) and aliases.
- [ ] Approve **JSON manifests** (`eiga-extension.json`).
- [ ] Approve the **package rename** from `src/` to `eiga_cli/`.
- [ ] Approve the **default extension directory** behavior (`../eiga-extensions` in the source checkout, XDG default for installed binaries).
- [ ] Approve **removing `domains`/`endpoints`/remote domain refresh** from the core.
- [ ] Approve the **clean break** for old provider flags (with an optional legacy wrapper later).
- [ ] Approve the **migration order** (Phases 0–5) and the target breaking version.
- [ ] Confirm `/home/karthi/Projects/eiga-extensions` is the correct target for the migrated extensions.

Once approved, implementation starts with Phase 0/1 and the extension repository skeleton.
