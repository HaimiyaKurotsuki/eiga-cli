# Task: Fix YTSRS Stream/Player Failures
- **Status:** DONE
- **Created:** 2026-11-29
- **Completed:** 2026-11-29

## Objective
Diagnose and plan fixes for the YTS `kind="stream"` failures recorded in
`manual_checks.md`: some selections open the whole YTS website with ads instead
of a player, and some open a player that says "Media not found". Also triage the
WebKit internal error seen in the Spider-Man watch-in-browser case. Investigation
was done read-only first; the owner subsequently approved implementation of Fix 1
and Fix 2 in this repo. Player-side work remains in task 009.

## Scope / symptoms from `manual_checks.md`

Working controls:

* `angel` → `S01E01 · City Of [watch only]` → works.
* `boys` → `S00E01 · Starlight: WISH [watch only]` → works.
* `chain` → `S00E01 · Episode 1 [watch only]` → works.
* `blue box` → `S01E01 · Chinatsu Senpai [file]` → Web stream (then labelled
  "Watch in browser") → works.

Failures to resolve:

1. `uv run main.py --yts --search 'd' -y 2026` →
   `Honey (2026)` → `S01E05 · Episode 5 [watch only]` →
   "opens and shows entire website instead of only player, also ads showing up".
2. `uv run main.py --yts --search "torn apart"` →
   `Torn Apart (2026)` → `S01E01 · Episode 1 [watch only]` →
   "shows media not found".
3. `uv run main.py --yts --search "spiderman"` →
   `Spider-Man (1994)` → `S01E01 [file]` → Web stream (then labelled "Watch in
   browser") →
   repeated WebKit internal error. Classify separately: provider link bug vs
   embedded player/webview/network bug.

## Evidence gathered so far

### Lab / codebase patterns

* `lab/yts_analysis.md` and `lab/yts_implementation_plan.md` establish the
  current decision: return a dedicated embed URL from
  `srvMixin(JSON.parse('…'))`, prefer the ad-free `VidSrc VIP` embed, never
  return the raw `lightserv/tv/...` handover page, and do not try to extract
  direct HLS URLs (short-lived, IP-bound tokens).
* `lab/output/player.js` shows the site's own rotation logic:
  `srvMixin` puts `LightServ` first, hands over to `VidSrc VIP` when LightServ
  has no file, treats `MEDIA_NOT_FOUND` as a failed server, and advances to the
  next server (lines 16–96). The CLI currently picks one server statically.
* `src/providers/yts/provider.py`:
  * `_srv_servers()` reads the 41-item server list.
  * `_player_url()` excludes the site's own host, ranks ad-free + `st:"ok"` +
    `VidSrc VIP` first, and returns one URL.
  * `_stream_fallback()` returns that single embed, or, when no embed is found,
    `_browser_link(...)`, which appends `#watch` to the YTS episode page. That
    last resort is the shape of the Honey failure.
* `tests/test_providers_yts.py` currently locks in both behaviors:
  `test_watch_only_episode_uses_a_dedicated_player` and
  `test_watch_only_episode_without_servers_falls_back_to_site_player`.
* Installed `eiga-player==0.1.9` accepts a single URL plus `--kind stream`; it
  has no alternate-URL/fallback-list argument. Any failover must therefore be
  done before handoff, via a user server choice, or by a separately approved
  dependency/player change.

### Live captures (diagnostic copies under `/tmp/opencode/`, not repo artifacts)

* Honey S01E05 (`/tmp/opencode/yts_honey_ep5.html`):
  * episode page title and watch strip are present, but there is **no**
    `srvMixin`, no `cs`/`ce`, no `#torrents` magnets, and the visible
    `data-watch` buttons are for episodes 1–4.
  * series strip marks S01E05 as `a:false, f:false`; episodes 1–4 are `a:true`.
  * VidSrc metadata for `tmdb=287296&season=1&episode=5` returns
    `{"status_code":404}`; episodes 1 and 4 return 200 with stream metadata.
  * Conclusion: this episode has no playable stream upstream. The CLI should
    not turn "no server list" into a full-page `#watch` link.
* Torn Apart S01E01 (`/tmp/opencode/yts_torn_ep1.html`):
  * episode page has `cs:1`, `ce:1`, 41 servers, and no `#torrents` magnets.
  * `_player_url()` selects
    `https://embed.vidsrc.si/embed/tv/317883/1/1?autoplay=1&ds_lang=en`.
  * That embed loads `/vs_src.php?...`, which points to
    `stellarconductornexus.com/embed/tv/317883/1/1?vs=...`; that page calls
    `https://data.vidsrc.sh/api.php?type=tv&tmdb=317883&season=1&episode=1`
    and receives `{"status_code":404}`. It posts `MEDIA_NOT_FOUND`, producing
    the observed message.
  * Same chain for working `Angel` (`tmdb=2426`) returns metadata 200.
  * Conclusion: the preferred server is marked `st:"ok"` by YTS but is dead
    for this title; the CLI has no failover.
* Static fetches of other Torn servers returned pages, but static HTML alone
  does not prove playback; their runtime behavior still needs verification.

## Root-cause hypotheses

1. **No player / full site + ads:** the selected episode is unavailable
   upstream (`a:false`), its episode page has no server list, and
   `_stream_fallback()` falls through to the `#watch` whole-page link.
2. **"Media not found":** a valid-looking embed URL is selected from a stale
   server list; the embed's upstream data API returns 404, and the CLI does not
   emulate the site's `MEDIA_NOT_FOUND` → next-server rotation.
3. **WebKit internal error:** likely an embedded-player/webview/network issue
   rather than an invalid YTS URL; needs reproduction and separation from 1/2.

## Investigation plan

### A. Reproduce and capture exact handoffs

1. For all seven `manual_checks.md` cases, record the `ResolvedLink`
   (`url`, `kind`, `referer`, title) and which provider branch produced it.
   Use a temporary debug print or an offline helper; do not commit debug code.
2. Save live search, series detail, season-strip JSON, episode page, and the
   final opened URL for each case. Confirm whether the player opened an embed
   host, the YTS page with `#watch`, or a browser fallback.
3. Note the exact error text/title shown in the webview, including whether
   `MEDIA_NOT_FOUND` is posted by the embed.

### B. Confirm availability signals before choosing a stream

1. Compare season-strip flags (`a`, `f`) against episode-page contents for
   every episode in Honey, Torn Apart, Angel, Boys, Chain, Blue Box, and
   Spider-Man. Determine whether `a:false` reliably means "no stream servers".
2. Check whether the series detail page's `srvMixin` template can be used for
   an episode whose own page has no server list. For Honey S01E05 it should
   still be rejected because upstream metadata is 404, but confirm with more
   samples.
3. Decide how to treat `[watch only]` rows with `a:false`: skip, label
   unavailable, or offer season/whole-show pack magnets instead.

### C. Map server health and failover

1. Enumerate all 41 servers with `name`, `ads`, `st`, `test`, host, and URL
   template from working and failing episode pages; compare order and flags.
2. For Torn Apart, test the top ad-free candidates at runtime (VidSrc VIP,
   then any other non-ads server) and record which actually plays. Static
   `error` strings in provider pages are generic and are not sufficient proof.
3. Determine whether a lightweight, reliable preflight is possible:
   * `embed.vidsrc.si` → `/vs_src.php` → upstream metadata API status.
   * other embeds' equivalent status endpoints, if any.
   Treat tokenized `src` URLs as one-shot/advisory only; never promote them to
   stable CLI output (decision 22).
4. If no reliable universal preflight exists, design an explicit server picker
   or a CLI-side retry that starts with the ad-free candidates and only offers
   ad-backed servers on request.

### D. Inspect the player handoff boundary

1. Confirm `ResolvedLink` → `Media.process()` → `src/player.py` →
   `eiga_player` preserves `kind="stream"` and the referer/headers as intended.
2. Confirm whether a failed embed returns a nonzero exit code that
   `src/player.py` could use for retry. `eiga-player==0.1.9` returns 0 when the
   player window closes normally, even if the page showed an error, so do not
   assume failure is observable after handoff.
3. Decide whether any change belongs in this repo or requires a separate
   `eiga-player` dependency bump/upstream issue.

### E. Triage the WebKit error

1. Reproduce Spider-Man S01E01 with the webview and with
   `EIGA_NO_WEBVIEW=1` / browser fallback.
2. If only the webview path fails, record it as an embedded-player issue and
   propose either an upstream fix, a dependency bump, or a documented fallback
   instruction. Do not change YTS parsing for this unless the resolved URL is
   wrong.

## Implementation plan (choose/confirm before coding)

### Fix 1 — Stop handing back the whole YTS page as a stream

* Remove or gate the unconditional `_browser_link(...#watch)` last resort in
  `_stream_fallback()`. When no usable embed exists, return "no stream
  available for this episode" with the pack magnets already available on the
  series/episode page, or require an explicit user opt-in for `#watch`.
* Use the season-strip `a`/`f` flags and the episode page's server list to
  distinguish "watch only but playable" from "unavailable".
* Update `test_watch_only_episode_without_servers_falls_back_to_site_player`
  to assert the new behavior.
* Keep the established rule: never return `lightserv/tv/...` as a standalone
  stream URL.

### Fix 2 — Add server failover / selection for dead preferred embeds

* Build an ordered candidate list from `srvMixin` (exclude own-host handover,
  `test` servers without the opt-in cookie, unresolved templates, and ad-backed
  servers by default). Preserve the site's preference: `LightServ` handover is
  skipped, `VidSrc VIP` is the first standalone embed, then other clean
  servers.
* Pick the first candidate that passes a reliable availability check; if no
  universal check exists, present a short `inquirer` server picker with the
  clean servers first, or add a CLI-side retry loop that relaunches the player
  with the next candidate when failure is detectable.
* For VidSrc-family embeds, a metadata API 404 can be used as a negative
  signal (as with Torn), but treat it as vendor-specific and best-effort.
* Do not attempt direct HLS extraction.

### Fix 3 — Align with the site's failure semantics

* Mirror `player.js`: `MEDIA_NOT_FOUND`, 20s timeout, and explicit "next
  server" should advance to the next candidate rather than leaving a dead
  player open.
* Preserve ads-free preference; only fall back to `ads:true` servers if the
  owner approves or the user explicitly selects them.

### Fix 4 — Handle WebKit/internal player errors separately

* If the Spider-Man failure is not caused by a bad URL, keep provider behavior
  unchanged and either document the browser fallback or hand off to
  `009-player-stream-fallback-and-webkit.md`. Avoid mixing this into YTS
  scraping changes.
* Any work inside `/home/<user>/Projects/eiga-player/` requires explicit owner
  approval or a separate task for another agent. Do not touch that repository
  from this task.

## Tests / verification plan

* Add offline fixtures for:
  * unavailable episode (`a:false`, no `srvMixin`) → no `#watch` handoff;
  * watch-only episode with dead preferred server → next clean candidate or
    explicit server choice;
  * server parsing/ranking with `ads`, `st`, `test`, and template placeholders;
  * `#torrents` pack fallback when a stream is unavailable.
* Keep all tests network-free; use captured HTML/JSON fixtures in
  `tests/` or focused fixtures under `lab/` if larger captures are needed.
* Manual acceptance:
  * Honey S01E05: no whole-site/ads page; either a real player or a clear
    "stream unavailable" message with pack alternative.
  * Torn Apart S01E01: plays a working embed or offers another clean server;
    "Media not found" is not a dead end.
  * Angel, Boys, Chain, Blue Box: unchanged success.
  * Spider-Man WebKit error: classified and either fixed or documented.
* Run `.venv/bin/python -m unittest discover -s tests` after implementation.

## Files likely involved in implementation (not to touch yet)

* `src/providers/yts/provider.py` — availability detection, server candidates,
  fallback policy.
* `tests/test_providers_yts.py` and new fixtures — lock in new behavior.
* `src/player.py` / `ResolvedLink` / `Media` only if a retry/candidate-list
  contract is approved.
* `/home/<user>/Projects/eiga-player/` — **not touched here**; player-side work
  belongs to `009-player-stream-fallback-and-webkit.md` and needs approval.
* `docs/providers.md`, `docs/open-questions.md`, `README.md` — document any
  decision change (especially decision 22 and the `#watch` last resort).

## Implementation record (2026-11-29)

Owner approved Fix 1 + Fix 2 in this repo; no player-repo changes were made.

- `src/providers/yts/provider.py`:
  - `Episode` gained `available` (from the strip's `a` flag); `a:false` rows go
    straight to packs without fetching the page.
  - `StreamCandidate` + `_player_candidates()` rank `srvMixin` embeds: ad-free
    first, `st:"ok"` next, `VidSrc VIP` preferred; own-host handover, `test:true`
    and unresolved templates are excluded.
  - `_vidsrc_api()` / `_vidsrc_dead()` add a best-effort preflight for VidSrc
    embeds. Only a positive `status_code != 200` rejects a candidate; transport
    and JSON errors are inconclusive and do not block playback.
  - `_stream_fallback()` no longer returns the whole page with `#watch`. It
    returns the first surviving clean embed, else pack magnets, else an explicit
    choice of packs / ad-backed servers / cancel, else a clear error.
  - `_pack_releases()` returns season magnets under their site titles; series
    flows pass packs into every stream fallback.
  - Picker entries use plain titles. `StreamLink` carries the stream kind in its
    type instead of a `[stream]` label, and no `[file]` / `[watch only]` tags are
    appended to episodes. Quality tags on torrent rows are unchanged.
- `tests/test_providers_yts.py`: replaced the site-player test with a pack
  fallback test and added unavailable-episode, dead-VidSrc preflight,
  ad-server opt-in and plain-picker-label tests. Full suite: 100 tests, OK.
- Docs updated: `README.md`, `AGENT.md`, `docs/providers.md`, `docs/cli.md`,
  `docs/manual-verification.md`, `docs/verification.md`, `docs/open-questions.md`
  (decision 22), `lab/yts_implementation_plan.md`.

### Outcome by reported case

- Honey S01E05: no whole-site/ads page; pack magnets are offered instead.
- Torn Apart S01E01 / The Substitute S01E01: dead VidSrc embed is detected and
  pack magnets or an explicit ad-backed choice replace the "Media not found"
  dead end.
- Angel / Boys / Chain / Blue Box: clean VidSrc path unchanged (metadata 200).
- Spider-Man S01E01: VidSrc metadata returns 200 and the resolved URL is correct,
  so the WebKit error is player/webview-side — handed off to task 009, no
  provider change.

## Out of scope / handoff

Player-side fallback candidates, webview error detection and WebKit triage stay
in `009-player-stream-fallback-and-webkit.md`. `/home/<user>/Projects/eiga-player/`
was inspected read-only and was not modified.
