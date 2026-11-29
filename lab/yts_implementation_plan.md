# YTS provider — exact implementation plan

Companion to `lab/yts_analysis.md`. This is the complete, line-level plan derived
from the site dumps and a full codebase audit. **Historical analysis:** the
provider is now implemented in `src/providers/yts/`; the notes below record the
original lab prototype. Correction after live testing: the `lightserv/tv/...`
`data-watch` URL is an iframe handover page and does not play when opened
standalone — the shipped provider instead opens a dedicated embed player from
the page's `srvMixin` list (the ad-free `VidSrc VIP` embed), not the whole YTS
page. The page plus `#watch` used to be a last resort but was removed in task
008 after it opened the catalogue with ads instead of a player; the fallback is
now pack magnets or an explicit ad-backed server choice. Direct HLS URLs are
behind short-lived, IP-bound tokens in the embeds and cannot be extracted reliably.

## A. Site facts (final, verified)

| Item | Exact value |
| --- | --- |
| Search | `GET /search?q=<query>` (`+`-encoded). Ranked, no pagination; 0 cards on no match. Do not append `--year` if the title already ends in that year. |
| Cards | `div.card.group`; URL `a.block[href]`; label `a.block[title]` (`"Avatar (2009) · Movie"`). Both `data-kind=movies` and `series`. |
| Movie detail | `#torrents section.qbox li[data-src]` → `a.magnet-link[href]`. |
| Series detail | No `#torrents`; **packs only** in `#episodes div.fold[id] section.qbox li[data-src]` (13 rows for JJK, 4 for Avatar). `#episodes ol` holds single-episode rows in other `li` elements — not packs. |
| Episode detail | `#torrents` = standalone files for that episode (empty if none); `#episodes div.fold[id]` = packs. |
| Quality | From `section.qbox` class: `qbox-4k`, `qbox-1080`, `qbox-720`, `qbox-other` (id is unstable). |
| Row label | `p.rname` with `<span>` children removed; size `span.rsize`; seeds/peers from `<div title="N people sharing (seeds), M downloading (peers) …">`. |
| Seasons | `sid`, `seasons: JSON.parse('…')`, `eps: JSON.parse('…')` in page `x-data`. Other seasons: `GET /ajax/series/<sid>/season/<n>/strip` → `[{e,n,a,f,u}]` (`f` = standalone file available). |
| Watch-only episode | `data-watch="https://en.ytsrs.bz/lightserv/tv/<tmdb>/<s>/<e>"` is a JS handover page, **not** a magnet or direct media URL. Other 40 servers are JS embeds. No static stream URL is extractable. Server-rendered buttons can hardcode season 1 for specials; prefer the LightServ template from `srvMixin(JSON.parse('…'))` with the page's `cs`/`ce`, falling back to `data-watch` filtered by `data-s`/`data-e`. |
| Output | Raw `magnet:?xt=urn:btih:…` from `a.magnet-link[href]` on every row. |

## B. Codebase integration points (exact)

### 1. `src/providers/yts/__init__.py` (new)
Mirror `moviesda/__init__.py`:
```python
from src.providers.yts.provider import YtsProvider

__all__ = ["YtsProvider"]
```

### 2. `src/providers/__init__.py`
- Import `YtsProvider`.
- `get_provider(config, *, dubbed=False, english=False, yts=False)`.
- Put `yts` conflict check **before** the `english` branch; return `YtsProvider(config)`.
- Add `"YtsProvider"` to `__all__`.
- `tests/test_providers.py:242-248` registry test needs a `yts=True` case.

### 3. `main.py:21`
`get_provider(config, dubbed=args.dubbed, english=args.english, yts=args.yts)`.
`tests/test_main.py:26,50` assert exact kwargs → must include `yts=...`.

### 4. `src/argparser.py`
- Add `--yts` flag in the provider block.
- Line 71: `if not args.tamil and not args.english and not args.yts:` + update message.
- Add conflict checks (before "requires --search" checks):
  `yts+tamil`, `yts+english`, `yts+dubbed`, `yts+latest`.
- Add `if args.yts and not args.search: error("--yts requires --search.")`.
- Update line 90 message; add `self.yts = args.yts`.
- `-y` stays optional (appended to search query).
- `tests/test_argparser.py`: add accepted/rejected cases.

### 5. `src/config.py` + `config/config.json`
- `DEFAULT_CONFIG["domains"]` += `"yts": "https://en.ytsrs.bz"`.
- `DEFAULT_CONFIG["endpoints"]` += `"yts_search": "/search?q={query}"`.
- `validate_domains()` tuple += `"yts"`.
- `_apply()`: `self.yts = self.domains["yts"]`, `self.yts_search_path = path("yts_search")`.
- Provider calls `config.endpoint("yts_search", query=quote_plus(...))` to build the URL.
- **Decision: require all three domains.** `validate_domains()` must include
  `yts` in its whitelist. The GitHub remote config must also be updated; until
  then `fetch_config()` fails with a warning and local defaults are used.
- `tests/test_config.py:19,22,37-38,40`: all domain fixtures need a `yts` key if mandatory; endpoint tests need `yts_search` cases.

### 6. `src/cache.py`
- Cache key = exact URL string, SHA-256, TTL 15 min, 2 MB cap (`src/cache.py:20-48`).
- Search-page links are HTTPS → safe to cache via `Provider.collect()`-style logic.
- **Magnet links cannot be cached**: `CatalogueCache.load()` revalidates with `secure_url()`, which rejects `magnet:`. Do not put release choices in the cache.

### 7. `src/media.py` / `main.py`
- `main.py:30-32`: `Request("magnet:?…")` is accepted; no crash; no Cookie produced.
- `Media.__init__`: raw magnet kept (`canonical_url` rejects it); filename derived from title, e.g. `The Mosquito Bowl (2026).mp4` (harmless but misleading).
- `download()`: only option 3 (`webbrowser.open`) works; options 1/2 (yt-dlp/ffmpeg) fail. Message says "browser" not "torrent app".
- `stream()` (`--play`): `vlc magnet:?…` fails.
- **Decision needed**: (a) reject `--yts --play` in argparse and make magnet downloads go straight to `webbrowser.open` with an accurate message, or (b) add a magnet special case in `Media` for both `download()` and `stream()`.

### 8. Tests
- `tests/test_providers.py`: new `tests/test_providers_yts.py` with `httpx.MockTransport` + patched `inquirer.fuzzy`. Fixtures inline HTML/JSON: search cards (movie+series), movie detail, series detail, season strip JSON, episode page (f:true and f:false).
- Patch `src.providers.base.inquirer.fuzzy` with `AsyncMock(return_value=index)`.
- Do **not** route magnets through `secure_url()`; read href directly from BeautifulSoup.

### 9. Docs
- `README.md`: intro, examples, semantics, domain count, cache note.
- `docs/providers.md`: source list, `get_provider`, new YTS section, site markup status.
- `docs/cli.md`: flag table, validation, examples.
- `docs/configuration.md`: defaults table, `{query}` placeholder, load order.
- `docs/architecture.md`, `docs/README.md`, `docs/verification.md`, `docs/open-questions.md`, `CONTRIBUTING.md`: minor mentions.

### 10. Packaging
- `pyproject.toml` `include = ["src*"]` picks up the new package automatically.
- `eiga-cli.spec` needs no change (no data/hidden imports).

## C. Provider algorithm (exact)

```
list_movies(client, request):
    needle = validate_search(query, year)           # base.py:91-100
    q = needle + (" " + year if year else "")
    start = config.endpoint("yts_search", query=quote_plus(q))
    page = scraper.fetch_page(client, start)
    for card in page.soup.select("div.card.group"):
        a = card.select_one("a.block[href][title]")
        yield Link(a["title"], a["href"], start)
    # optionally filter by normalized title/year
    # cache the HTTPS search links only, keyed by `start`

resolve(client, request):                            # override base.resolve
    movies = list_movies(...)
    chosen = await choose_link("Select a movie or series:", movies,
                               labels=[label(link) for link in movies])
    page = scraper.fetch_page(client, chosen.url, chosen.referer)
    kinds = _torrent_links(page)                     # see below
    if series and user wants episodes:
        sid = re.search(r"\bsid:\s*(\d+)", html)
        seasons = json.loads(json.loads(_extract("seasons: JSON.parse('…')")))
        for season n: fetch /ajax/series/<sid>/season/<n>/strip
        for ep with f: ep_page = fetch(ep["u"])
            add _torrent_links(ep_page, section="#torrents")
    selected = await choose_link("Choose release:", kinds)
    return ResolvedLink(selected.url, chosen.title, page.url)

_torrent_links(page, section=None):
    scope = page.soup.select_one(section) if section else page.soup
    for qbox in scope.select("section.qbox[class*=qbox-]"):
        quality = first matching qbox-* class
        for li in qbox.select("li[data-src]"):
            magnet = li.select_one("a.magnet-link[href^='magnet:']")
            if not magnet: continue
            label = f"[{quality}] {clean_rname} · {size} · {seeds} seeds"
            yield Link(label, magnet["href"], page.url)
```

## D. Decisions (confirmed / open)

Confirmed by owner:
1. **Config**: require all three domains (`moviesda`, `isaidub`, `yts`). The
   GitHub remote config must be updated too; until then a warning is printed and
   local defaults are used.
2. **Series UX**: two-stage picker — first "Packs" vs "Episodes", then the
   specific release. Episode branch uses the season strip JSON + episode pages.
3. **Watch-only episodes**: include the `data-watch` URL as an explicitly
   labelled browser-stream fallback.
4. **Output**: raw magnet link; movies + series; no `--latest`; `--search` required.

Still open (deferred by owner, recorded in `task-manager/tasks/004-add-yts-provider.md`):
5. **`--play` / Media magnet handling** — reject `--yts --play` in argparse with
   a magnet-specific download path, or special-case magnets in `Media` for both
   `download()` and `stream()`?
