# YTSRS (`en.ytsrs.bz`) site analysis

Analysis of the saved home page (`lab/output/ytsrs.html`) plus live dumps of
search, listing and detail pages saved under `lab/output/`. No `src/` changes
were made. Throwaway scripts: `lab/analyze_yts.py`, `lab/analyze_yts_detail.py`.

## 1. Page inventory

| File | Source | Notes |
| --- | --- | --- |
| `ytsrs.html` | `/` | Home page. 150 `div.card.group` items, ranked/trending rows. |
| `search.html` | `/search?q=avatar` | 24 results, mixes movies and series. |
| `movies_query.html` | `/movies?query=avatar` | 40 results, paginated `?page=N`, sorted newest-first. |
| `detail.html` | `/movies/the-mosquito-bowl-2026` | 15 magnet links across 3 quality sections. |
| `series_detail.html` | `/series/avatar-the-last-airbender-2024` | 48 magnets across 16 per-season/episode quality sections. |
| `instant.js`, `app.js`, `player.js`, `header.js` | `/js/*`, `/build/assets/*` | Revealed AJAX search and player behaviour. |

## 2. Search / listing

### Endpoints

* Full search: `GET /search?q=<query>` — ranked, max 24 results, no pagination.
  * JSON-LD on the site declares this as the canonical search action.
  * Appending the year to the query works well: `?q=avatar+2009` puts
    `Avatar (2009)` first (6 results) vs 24 fuzzy results for `?q=avatar`.
* Instant/typeahead AJAX: `GET /ajax/search?query=<query>` with
  `Accept: application/json`. Returns:
  ```json
  {"status":"ok","data":[
    {"url":"https://en.ytsrs.bz/movies/avatar-2009",
     "img":"...","title":"Avatar (2009)","year":2009,"type":"Movie"}
  ]}
  ```
  Capped at ~9 results; useful for suggestions, but `/search?q=` is better as
  the authoritative listing (more results, server-rendered HTML).
* Movie listing: `GET /movies?keyword=<text>&year=<year>` plus filters
  (`genre`, `quality`, `rating`, `order_by`, …). 40 per page, `?page=N`
  pagination. Sorted by newest additions, so relevance is poor for title
  searches; best used for `--latest`-style browsing.
* Other curated roots: `/movies`, `/series`, `/trending/movies`, `/latest`,
  `/released`, `/complete-packs`, `/movies?show=today`,
  `/movies?order_by=rating&quality=2160p`.

### Card markup (identical on home, `/search`, `/movies`)

```html
<div class="card group" data-id="454" data-kind="movies" data-lang="en">
  <a class="block" href="https://en.ytsrs.bz/movies/avatar-2009"
     title="Avatar (2009) · Movie">
    <div class="poster …">…<img alt="Avatar (2009)" …></div>
    <h3 class="…">Avatar</h3>
    <p class="…"><span>2009</span><span>Sci-Fi</span></p>
  </a>
  <button …>♡</button>
  <a href="…/movies/avatar-2009#watch">▶</a>
  <button …>⇣</button>
</div>
```

Selector notes:

* `div.card.group` — one result. `data-kind` is `movies` or `series`; both are
  in scope, so no filter is needed. The `a.block[title]` label already includes
  the kind (`"Avatar (2009) · Movie"` / `"… · TV series"`).
* `a.block` — the detail-page URL. Prefer the `title` attribute for the label
  because it includes the year and kind; the `h3` text alone drops both.
* Quality pills `q-4k`, `q-1080`, `q-720`, `q-other`; rating pill `r-high` etc.
  All are cosmetic for selection.
* Pagination on `/movies`: anchors with `?page=` inside a pagination area.
  `Scraper.pages()` already handles `?page=` links, so a YTS listing path can
  reuse it **if** we feed it cards via a YTS-specific entry extractor.
  `/search` has no pagination.

## 3. Detail page

Example: `https://en.ytsrs.bz/movies/the-mosquito-bowl-2026`.

### Metadata

* `<meta property="og:title">`: `The Mosquito Bowl (2026) torrent magnet · 4K 1080p 720p - YTSRS`.
* `<meta name="description">`: `The Mosquito Bowl (2026) - History, Drama, War. …`.
* JSON-LD `@type=Movie`: `name`, `datePublished` (year), `image`, `description`.
* `<h1>`: `The Mosquito Bowl`.
* Canonical: `https://en.ytsrs.bz/movies/the-mosquito-bowl-2026`.

### Torrent sections

```html
<section class="reveal" id="torrents">
  <h2>Download this movie</h2>
  <a href="#dl-2160p" class="chip q-4k">4K 2160p 5</a>
  <a href="#dl-1080p" class="chip q-1080">1080p 8</a>
  <a href="#dl-720p"  class="chip q-720">720p 2</a>

  <section class="panel qbox qbox-4k" id="dl-2160p"> … 5 rows … </section>
  <section class="panel qbox qbox-1080" id="dl-1080p"> … 8 rows … </section>
  <section class="panel qbox qbox-720" id="dl-720p"> … 2 rows … </section>
</section>
```

Each release row:

```html
<li class="px-4 py-3" data-i="0" data-src="web" data-codec="x265"
    data-lang="multi" data-ch="surround" data-size="l">
  <p class="rname" title="Release name">
    The.Mosquito.Bowl.2026.2160p.NF.WEB-DL.DV.HDR.MULTi.DDP5.1.Atmos.H265.MP4-BTM
    <span title="Verified: …">✓ Verified</span> <span>HEVC</span> …
  </p>
  <div class="grid …">
    <div><span class="font-semibold">WEB</span>
         <span>3840×2160</span> <span>★ Best seeded</span></div>
    <div><span class="rsize">24.2 GB</span>
         <span title="2026-11-26 02:03:09">added 2 days ago</span></div>
    <div title="226 people sharing …"><span>● Excellent</span>
         <span><b>226</b> seeds · <b>298</b> peers</span></div>
    <div>
      <button class="btn btn-play" @click="$dispatch('watch', {})">▶</button>
      <a class="btn magnet-link btn-accent" data-movie="83098"
         href="magnet:?xt=urn:btih:D232…&dn=The%20Mosquito%20Bowl%20%282026%29&tr=…">⇣ Magnet</a>
      <button @click="copy('magnet:?xt=…')">Copy</button>
      <a class="btn" download href="https://en.ytsrs.bz/torrent/D232….torrent">⇣ .torrent</a>
      <button>⚑ Report</button>
    </div>
  </div>
</li>
```

Key facts:

* **Precise selector rule for a page's own downloadable files:**
  * Movie detail pages: `#torrents section.qbox li[data-src] a.magnet-link`.
  * Series detail pages have **no** `#torrents`; all their magnets are packs in
    `#episodes div.fold[id] section.qbox li[data-src] a.magnet-link`.
  * Episode pages have both: `#torrents` holds standalone files for that
    episode (0 if none), while `#episodes div.fold[id]` holds packs.
  Verified counts: `detail.html` → #torrents 3 qbox / 0 folds; `jjk.html` →
  no #torrents / 9 qbox all in 2 folds; `jjk_ep0.html` → #torrents empty /
  3 qbox in 1 fold; `jjk_ep2.html` → #torrents 1 qbox / 9 qbox in 2 folds.
* **All rows have a `magnet:` link.** Only some also have a `.torrent` file
  link (`a[href$=".torrent"]`). Magnet is the reliable universal output.
* Quality group from the parent `section.qbox` — the `qbox-4k`, `qbox-1080`,
  `qbox-720`, `qbox-other` class is stable; the `id` is not:
  * movie pages use `dl-2160p`, `dl-1080p`, `dl-720p`;
  * series pages use per-pack ids like `q1a5a0f-1080p`, `q471ab0-2160p`
    (one qbox per season/episode pack). Group by class, and use the section
    header text for the label.
* Useful label parts: release name from `p.rname` (strip pills), source
  (`WEB`/`BLURAY`), resolution, size from `span.rsize`, seeds and peers from the
  `<div title="… seeds …">`, `data-*` filters, `✓ Verified`, `★ Best seeded`.
* Magnet `dn` is just `Title (Year)`; the release name is only in `p.rname`.
  For a useful picker label we should compose e.g.
  `[1080p] The.Mosquito.Bowl.2026.1080p.WEB.H264-CUPCAKES · 2.4 GB · 226 seeds`.

### Series detail pages

Saved examples: `series_detail.html` (Avatar: TLA 2024), `jjk.html`
(Jujutsu Kaisen 2020), `jjk_ep0.html` (S00E01, no standalone file),
`jjk_ep2.html` (S02E01, has a standalone file).

`li[data-src]` + `a.magnet-link[href]` is the same row structure as movies, so
one extractor can serve both. Differences to account for:

* The series page itself contains pack magnets (whole show / season packs):
  JJK has 20 magnets in 9 qbox sections; Avatar TLA has 48 in 16.
* `section.qbox[id]` is a pack id (`q1a5a0f-1080p`) rather than `dl-<quality>`;
  the `qbox-<quality>` class is the reliable quality signal.
* JSON-LD uses `@type=TVSeries` with `startDate` (not `datePublished`).
* Magnet `dn` includes season/episode info; `p.rname` is still the best label.

#### Seasons and episodes

Season tabs are **not** separate pages. The first season is server-rendered;
switching tabs calls:

```
GET /ajax/series/<site_series_id>/season/<n>/strip   (Accept: application/json)
```

For JJK `sid=1031`. Response is an array:

```json
{"e":1, "n":"Ryomen Sukuna", "a":true, "f":false,
 "u":"https://en.ytsrs.bz/episodes/jujutsu-kaisen-2020-season-1-episode-1"}
```

`e`=episode number, `n`=title, `a`=aired, `f`=**has a standalone download**,
`u`=episode page URL. JJK season 0 has `f:false` for all 10 specials; season 1
has `f:false` for 56/59 episodes; season 2 has `f:true` for all 16.

The initial HTML also embeds the current strip and season list in `x-data`,
both reliably extractable:

* `sid: 1031` — site series id (needed for the AJAX URL).
* `seasons: JSON.parse('[[1,"Season 1 · 59 ep"],[2,…],[0,"Specials · 10 ep"]]')`.
* `eps: JSON.parse('[{...},{...}]')` — current season's strip, so no extra
  request is needed for the first season.

Verified on `jjk.html` (sid 1031, 4 seasons, 59 eps) and
`series_detail.html` (sid 9204, 2 seasons, 11 eps). The year appended to the
search query works for series too: `?q=jjk+2020` → JUJUTSU KAISEN (2020) first.

#### Watch-only episodes — answering the open question

An episode row's `▶` button carries a usable HTTPS URL:

```html
<button class="btn btn-play" data-watch="https://en.ytsrs.bz/lightserv/tv/95479/1/1"
        data-s="1" data-e="1" data-watch-label="S01E01 · Ryomen Sukuna"
        @click="$dispatch('watch', { src: …, label: …, s: …, e: … })">▶</button>
```

But that URL is **not** a direct video or magnet: fetching it returns a small
HTML "Switching server…" page whose script hands over to another server in the
parent frame. The other 40 servers in `srvMixin` are template embed URLs like
`https://embed.vidsrc.si/embed/tv/95479/{season}/{episode}?autoplay=1`; their
static HTML contains no `.m3u8`, `.mp4` or `magnet:` link — stream extraction
would require executing JavaScript and is out of scope for this scraper.

Good news: even `f:false` episodes have magnets on their **dedicated episode
page** — but those are related packs, not the single episode. For JJK S00E01
the page has 5 magnets across 3 qbox sections (S3 01-02, S01–S03 + Specials
batch, S1+S2+Movie batch). For `f:true` episodes there is an additional
standalone magnet first, e.g. `Jujutsu Kaisen S02E01 MULTi 1080p WEB x264-AMB3R`.

So the practical options for series are:
1. Pack magnets directly on the series page (works for every episode).
2. Standalone episode magnets via `/episodes/<slug>-season-<s>-episode-<e>`
   when the strip says `f:true` — on that page they are exactly the qboxes
   inside `#torrents` (not the ones inside `#episodes div.fold`).
3. Optional browser-only streaming fallback via the `data-watch` URL for
   watch-only episodes (opens a stream page, **not** a torrent/magnet).

Label extraction from a row (verified): clone `p.rname`, remove its `<span>`
children, then collapse whitespace. Size comes from `span.rsize`; seeds/peers
from the `<div title="N people sharing (seeds), M downloading (peers) …">`.
Search edge cases: unknown/empty queries return HTTP 200 with 0 cards; there
is no search pagination.

### Streaming servers (not torrents)

Detail page also embeds a 41-item server list in
`x-data="{ ...srvMixin(JSON.parse('…')) }"` containing embed URLs like
`https://embed.vidsrc.si/embed/movie/1458300?autoplay=1`. `player.js` handles
server rotation and reports via `/ajax/pev`. These are out of scope for a
torrent provider; `Scraper.choices()` would pick them up as download options
if we let it parse the whole detail page, so the YTS provider must **not** use
the generic choice walker on detail pages.

## 4. Integration constraints in this repo

1. `Scraper.entries()` only matches `.f`/`.folder` anchors and `Scraper.pages()`
   only `.pagination`/`.pagecontent` — YTS cards need a YTS-specific extractor.
   Reuse `Scraper.fetch_page()` for HTML fetching/caching behaviour.
2. `secure_url()` rejects non-HTTPS URLs, so `magnet:?…` cannot go through
   `Scraper.links()`/`Provider.resolve_link()` as-is. A YTS provider needs a
   custom final-step resolver that reads `a.magnet-link[href]` directly and
   returns a `ResolvedLink` with the raw magnet URL.
3. `Media.__init__` keeps the raw URL when `canonical_url()` rejects it, so a
   magnet works with the existing Browser download path (`webbrowser.open`)
   and with a filename derived from the title. But **`-p/--play` is a real
   problem**: `args.download = not args.play`, so `--play` calls
   `Media.stream()` → `vlc magnet:?…` which cannot work. Likewise yt-dlp and
   ffmpeg cannot download magnets. Need either a CLI rejection of `--yts --play`
   or a magnet special case in `Media` that opens the browser instead.
4. `Config.validate_domains()` currently only accepts `moviesda`/`isaidub`.
   Adding `yts` requires updates in `src/config.py`, `config/config.json` and
   the remote config file (the latter is outside this repo).
5. `ArgParse` requires `--tamil` or `--english`. A new `--yts` flag (and its
   validation combinations) is needed in `src/argparser.py`, plus a branch in
   `get_provider()`.
6. `Provider.catalogue_root()` is built around A–Z category paths; YTS does
   not need it — the domain is static and `/search` is the entry point.
7. Cache keys: `Provider.collect()` caches by start URL; a YTS list path can
   reuse that if it builds a canonical `/search?q=…` start URL.

## 5. Proposed provider shape (for approval, not implemented)

New package `src/providers/yts/` with `YtsProvider`:

* `list_movies(client, request)`:
  * Validate a query is present (YTS has no useful year-only browse mode).
  * Start URL: `config.yts + "/search?q=" + quote(query + (" " + year if year else ""))`.
  * Fetch page with `self.scraper.fetch_page`; parse all `div.card.group`
    (both `data-kind="movies"` and `data-kind="series"`), label from
    `a.block[title]`, URL from `a.block[href]`.
  * Optional client-side title/year filter to drop near misses.
* `resolve(client, request)` override (or `resolve_link` override):
  1. Run `list_movies`, present the shared `choose_link` picker.
  2. Fetch the chosen detail page (movie **or** series).
  3. Extract `li[data-src]` rows grouped by `section.qbox[class*=qbox-]`; build
     labels containing quality + release name + size + seeds. For series these
     are the whole-show / season pack magnets — enough to cover every episode.
  4. For series, additionally offer an "Episodes" branch: call
     `/ajax/series/<sid>/season/<n>/strip` for each season, list episodes with
     `f:true`, and fetch the episode page for its standalone magnet. Episodes
     with `f:false` can still be covered by the packs from step 3; optionally
     expose the `data-watch` URL as a browser-only stream option.
  5. `choose_link("Choose release:", torrent_links)` using `a.magnet-link[href]`.
  6. Return `ResolvedLink(magnet_url, chosen_title, detail_page_url)`.
* `label(link)` can tag `[YTS]` if combined with other providers later.
* Config additions: domain `yts`, endpoint `yts_search` (`/search?q={query}`).
* CLI: `--yts` flag requiring `--search`; `-y` optional; incompatible with
  `--tamil`, `--english`, `--dubbed`, `--latest` (confirmed: no `--latest` in
  the first version).
* Docs: `docs/providers.md`, `docs/cli.md`, `docs/configuration.md`, README.
* Tests: mocked HTML/JSON fixtures for a search page, a movie detail page, a
  series detail page, a season strip response and an episode page — verifying
  card extraction (both kinds), quality grouping, `f:true`/`f:false` handling,
  magnet selection and `ResolvedLink`.

### Decisions confirmed by the owner

1. Final URL: **raw `magnet:` link** (present on every torrent row).
2. Scope: **both movies and TV series** — the shared `li[data-src]` /
   `a.magnet-link` structure works for both detail-page types.
3. `--latest` is **not** supported in the first version; `--search` is required.
   `/search?q=spider+man+2026` → 3 cards, e.g. `spider-man-brand-new-day-2026`.
4. No implementation yet — this pass is analysis only.

### Watch-only episodes — owner question, answered

* The `▶` button does expose a URL (`data-watch`), but it is a
  `lightserv/tv/<tmdb>/<s>/<e>` **stream handover page**, not a magnet or direct
  media file; the other servers are JS embed pages with no static stream URL.
* However, `f:false` episodes are still covered by the pack magnets on the
  series/episode page (season packs, whole-show batches). Standalone episode
  magnets exist when the strip flag is `f:true`.
* Recommendation: treat pack magnets as the primary series output; offer
  standalone episode magnets when available, and only offer the watch URL as
  an explicitly labelled browser-stream fallback.
