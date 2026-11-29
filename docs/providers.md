# Providers

Source of truth: `src/providers/base.py`, `src/providers/moviesda/provider.py`,
`src/providers/isaidub/provider.py`, `src/providers/dubbed/provider.py`,
`src/providers/yts/provider.py`, `src/providers/__init__.py`,
`tests/test_providers.py`, `tests/test_providers_yts.py`.

## Contract

`src/providers/base.py` defines:

- `ProviderRequest(query=None, year=None, latest=False, english=False, yts=False,
  download=True)` — the same input shape for all providers; isaidub reads
  `english`, YTS reads `yts` and `download` (play mode passes `download=False`).
- `ResolvedLink(url, title, referer="", kind="media")` — the final media URL plus
  the metadata `main.py` needs. `kind="stream"` means an embed/watch page
  (used by YTSRS watch-only episodes), not a direct media file; it becomes
  `--kind stream` for the embedded player.
- `Provider`, an abstract class whose only required method is
  `async list_movies(client, request) -> list[Link]`.
- `Provider.resolve(client, request)`, implemented once in the base class: list
  movies, raise `ValueError("No movies found. Try another title, year or source.")`
  on an empty list, prompt with `choose_link()` using `Provider.label()` for each
  choice name, call `resolve_link()`, and return a `ResolvedLink`.
- `choose_link(message, links, labels=None)` wraps `inquirer.fuzzy()` with
  integer-valued `Choice` objects; the comment in the code says this avoids
  InquirerPy recursively converting `Link` objects. `labels` lets a provider
  show extra text (such as a source tag) without changing the chosen `Link`.
- `Provider.label(link)` defaults to `link.title`; `DubbedProvider` overrides it
  to prefix `[Moviesda]` or `[Isaidub]`.

`get_provider(config, *, dubbed=False, english=False, yts=False)` in
`src/providers/__init__.py` returns `YtsProvider(config)` when `yts` is true,
`IsaidubProvider(config)` when `english` is true, `DubbedProvider(config)` when
`dubbed` is true, otherwise `MoviesdaProvider(config)`. Combining `yts` with
`dubbed`/`english`, or combining `dubbed` with `english`, raises `ValueError`;
the CLI rejects those combinations first. `DubbedProvider` owns a
`MoviesdaProvider` and an `IsaidubProvider` and delegates the two catalogue
queries to them.

## Shared steps in `Provider`

- `validate_search(query, year)` requires a non-empty normalized query, a
  four-digit `(19|20)\d{2}` year when given, and a year for titles whose first
  normalized character is not an ASCII lowercase letter.
- `catalogue_root(client, home_url, category)` fetches the home page and follows
  an anchor whose path equals `category`; otherwise it uses the fetched page URL.
- `collect(client, start, query, referer)` walks catalogue pages up to 80 visited
  pages, collects `.f`/`.folder` entries, follows pagination from the same host,
  filters titles by the normalized query, and caches only complete listings.
- `_paginated_choices()` walks later pages of one release listing up to 50
  visited pages. `_same_listing()` keeps the walk on the same host and on the
  same path or a numeric/`page/N` suffix of that path. Failed or unvisited pages
  become `Open episode page N` choices.
- `resolve_link(client, initial)` walks up to 25 hops: detects loops, rejects HLS
  pages, canonicalizes a media URL with `canonical_url()`, asks for a
  release/quality/server choice when there is more than one option, and keeps
  backup servers when all choices look like servers/mirrors. `ScrapeError` from
  a server falls back to a backup if one exists.

The four providers use the same `ProviderRequest`; they differ in catalogue
paths and in whether `latest` is supported. `YtsProvider` overrides `resolve()`
instead of `resolve_link()`, because its final links are raw `magnet:` URLs that
`Scraper.links()`/`secure_url()` deliberately reject. All catalogue paths now come from
`config/config.json` via `Config.endpoint()`; the defaults are listed in
[configuration.md](configuration.md). No source path is hardcoded in a provider.

## Moviesda (`--tamil`, `--tamil --latest`)

`list_movies()`:

- `latest=True`: fetch `config.moviesda_home_endpoint` and return
  `scraper.latest(page)`; no query or year is used.
- otherwise: validate the search, find the root via
  `catalogue_root(..., config.moviesda_atoz_path)`, then use
  `config.endpoint("moviesda_by_year", year=...)` when a year is given, or
  `config.endpoint("moviesda_by_letter", first=...)` where `first` is the first
  normalized query character. It calls `collect()` with the query as a title
  filter.

`dubbed_movies()` (used by `DubbedProvider`) validates the search, finds the root
with `catalogue_root(..., config.moviesda_atoz_path)`, then opens
`config.dubbed_movies_path` on that root and runs `collect()` with the query.

## Isaidub (`--tamil --dubbed` and `--english`)

`list_movies()`:

- `latest=True`: raises `ValueError("--latest is only supported by the moviesda
  provider.")`. This is also rejected by `ArgParse.parse()`.
- otherwise: find the root via
  `catalogue_root(config.isaidub + "/", config.isaidub_atoz_dubbed_path)`.
- with a query: validate it, then use
  `config.endpoint("isaidub_by_year_dubbed", year=...)` when a year is given, or
  `config.endpoint("isaidub_by_letter_dubbed", first=...)` otherwise.
- without a query: use `config.dubbed_movies_path`. Direct callers can still do
  this, but the CLI rejects `--dubbed` without `--search`.
- In both cases it calls `collect()` with the query (if any).

`english_movies()` (reached when `request.english` is true):

- validates the search and optional year the same way as the dubbed path;
- finds the root with
  `catalogue_root(config.isaidub + "/", config.isaidub_english_movies_path)`
  and opens `config.isaidub_english_movies_path` on that root;
- calls the shared `collect()` for entries, pagination and title filtering;
- because the catalogue has no year-based URL, applies `request.year` as a
  strict filter on result titles containing that four-digit year.

No new provider was added for English movies: the same scraper, catalogue walk
and `resolve_link()` chain produce the final URL. The configured domain supplies
the host; the `isaidub.green` URL in task 003 was an example, not a hardcoded host.

## Dubbed (`--tamil --dubbed -s MOVIE`)

`src/providers/dubbed/provider.py` defines `DubbedProvider`, which replaces the
old isaidub-only behavior. The project owner reported that the old `list-dubbed`
showed movies from both sites: moviesda covers Indian-language dubs
(malayalam/bollywood etc.), isaidub covers overseas dubs (hollywood/china/japan
etc.). The flag now has to cover both.

`list_movies()`:

- `latest=True`: raises the same "only supported by the moviesda provider" error
  as isaidub; the CLI rejects it earlier.
- otherwise: validates the search once, then calls `moviesda.dubbed_movies()` and
  `isaidub.list_movies()` concurrently with `asyncio.gather(..., return_exceptions=True)`.
- results are combined in order (moviesda first, then isaidub) without deduping,
  so the same title on both sites appears twice.
- each link is wrapped in `TaggedLink(Link)` with a `source` field; `label()`
  renders it as `[Moviesda] Title` or `[Isaidub] Title`. The source tag is only
  for the picker — `resolve()` passes `chosen.title` (without the tag) to the
  media layer, so filenames are unaffected.
- a `ScrapeError` from either source is logged and shown as a yellow warning;
  results from the other source are still returned. Other exceptions are
  re-raised. `self.warnings` collects the warning text for tests.

## YTS (`--yts -s MOVIE`)

`YtsProvider` in `src/providers/yts/provider.py` covers movies and TV series from
`https://en.ytsrs.bz/`. It overrides `resolve()` so magnets never pass through
the generic HTTPS-only resolver:

- `list_movies()` searches `config.endpoint("yts_search", query=quote_plus(...))`
  and parses `div.card.group > a.block[title]`; both `data-kind=movies` and
  `series` are accepted. `--year` is appended unless the query already ends in
  that year. Search links are cached under the exact search URL.
- Movie detail pages: `#torrents section.qbox li[data-src] a.magnet-link[href]`.
  Quality comes from the `qbox-*` class; labels include the cleaned `p.rname`,
  `span.rsize` and seed count. Each row is a `Release(Link)` carrying its quality
  and numeric seed count. Before the final fuzzy picker, `_choose_release()`
  groups rows by quality and shows counts (e.g. `2160p (6)`, `1080p (26)`,
  `All qualities (45)`); only the chosen group is listed, sorted by seeds
  descending. With a single quality, or a single watch-only stream, the quality
  step is skipped.
- A movie page with both magnets and a standalone embed from `srvMixin` offers
  **Magnet stream** or **Web stream** only when `download=False` (play mode),
  mirroring a series episode with a standalone file. Magnet stream goes straight
  to the existing quality/release picker with no stream preflight, and the media
  layer streams that magnet locally in the embedded player; download mode returns
  the same magnet without asking and hands it to the OS torrent handler instead
  of starting the player. Web stream calls `_stream_fallback()` for that
  movie page, so the same dead-server check, ordered ad-free fallbacks and
  pack/ad opt-in apply; if no stream survives, the magnets are offered with a
  warning. A movie with no magnets is announced as `[watch only]` and opens Web
  stream directly.
- Series detail pages have no `#torrents`. A two-stage prompt first offers
  "Season / whole-show packs" (`#episodes div.fold[id]` qboxes) or "Individual
  episodes". Episodes come from the embedded `sid`/`seasons`/`eps` Alpine data
  and `/ajax/series/<sid>/season/<n>/strip` (`a` marks availability, `f` marks
  standalone files). An episode page's `#torrents` contains its standalone
  magnets. An episode with a file asks **Magnet stream** or **Web stream** only
  in play mode; download mode takes the magnet without asking. Choosing Web
  stream uses the same dedicated player path as a watch-only episode. An episode
  marked `a:false` goes straight to the pack magnets without fetching its page.
  Episodes without a standalone file are labelled `[watch only]` in the picker
  and go straight to Web stream; other picker entries keep the site's plain
  titles.
  When a file episode has no magnets (or the episode is watch-only),
  `_stream_fallback()` ranks the page's `srvMixin(JSON.parse('…'))` server list:
  ad-free servers first, `st:"ok"` next, `VidSrc VIP` preferred, with the
  site-host `lightserv/tv/...` handover page, `test:true` servers and unresolved
  URL templates excluded. The best candidate is returned as `kind="stream"`,
  shown under the server's own name (e.g.
  `https://embed.vidsrc.si/embed/tv/<tmdb>/<season>/<episode>?autoplay=1&ds_lang=en`).
  Any remaining ad-free embeds ride along as `ResolvedLink.fallbacks`; they stay
  out of the picker and become repeatable `--fallback` arguments for the player.
  For VidSrc-family embeds a best-effort metadata preflight rejects a known-dead
  item (`status_code != 200` from `data.vidsrc.sh/api.php`); network/format errors
  are inconclusive and never block playback. If no ad-free player survives, the
  CLI offers the series' pack magnets, an explicit **Try other servers (may
  contain ads)** choice, or Cancel. The whole-page `#watch` fallback was removed:
  it opened the catalogue site with ads instead of a player. The actual HLS URLs
  are behind short-lived, IP-bound tokens inside the embeds, so no reliable
  direct media URL can be extracted by the CLI.
- The final `ResolvedLink` carries the raw `magnet:` URL and the detail page as
  referer. In play mode `Media` maps magnets to `--kind magnet` and the embedded
  player streams them locally through its bundled `libtorrent` engine (the OS
  torrent handler is only its failure fallback), skipping
  `yt-dlp`/`ffmpeg`/`vlc`. In download mode `Media` bypasses the player entirely
  and opens the magnet in the OS torrent handler. `kind="stream"` becomes
  `--kind stream` and loads the page in the embedded player (or its browser
  fallback). Repeatable `--fallback` URLs let the player
  detect an in-page `MEDIA_NOT_FOUND` error and advance to the next candidate;
  magnets and YouTube links keep their single-URL behavior.

## Site markup status

The project owner confirms that the sources still use the paths and selectors
the code relies on (`div.latest`, `.f`, `.dlink`, `a.coral`, pagination classes),
but notes that site features may have changed. This documentation was written
from the source and mocked tests, not from a live check of either site.

**Shared scraping logic is an implementation fact, not a verified property of
the two websites.** `MoviesdaProvider` and `IsaidubProvider` both inherit the
same `collect()`/`resolve_link()` flow and both use the same `Scraper` class for
`.f`/`.folder` entries, pagination and `.dlink`/server choices. Each provider
instance constructs its own `Scraper` in `Provider.__init__`, so a future
per-site scraper override can be added without changing the `DubbedProvider`
merge logic. The project owner raised the possibility that the sites differ;
that has not been verified against live pages, and no per-site scraper strategy
exists yet. See [open-questions.md](open-questions.md).

## Adding another source

The current structure is: one package under `src/providers/`, one `Provider`
subclass implementing `list_movies()`, and one branch in `get_provider()` to
select it. `DubbedProvider` is a special case: it is a `Provider` that composes
two other providers instead of scraping a site itself. This is an observation
of how moviesda, isaidub and dubbed are wired, not a published extension API;
`YtsProvider` is the fourth source and is the only one that overrides `resolve()`
and emits raw magnets.

## Language flags

`--english` is implemented as above: the CLI passes it through
`ProviderRequest.english` to the existing `IsaidubProvider`, whose English
catalogue path comes from config. The project owner also intends
`--english --dubbed` for English dubbed movies and further languages following
the same pattern; those are not implemented, and `--english --dubbed` is
rejected by the parser and by `get_provider()`.
