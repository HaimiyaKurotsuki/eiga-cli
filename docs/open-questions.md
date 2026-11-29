# Resolved decisions

This file records what the project owner has confirmed. Every item below is
also reflected in the relevant documents. There are no unresolved questions at
this point.

1. `--tamil` is mandatory; there is no default provider.
2. `--latest` with `--search`/`--year` stays rejected: the latest list is very
   small, so search/year are not useful there.
3. `ResolvedLink(url, title, referer)` is the right provider return value; the
   extra fields are needed by the media layer.
4. The sources still use the paths and selectors in the code, although site
   features may have changed. No live check was done here.
5. The automatic release build works without problems. Whether the
   `RELEASE_TOKEN` secret is configured is still unknown, but no change is
   needed based on the owner's report.
6. `--tamil --dubbed` requires `-s`; bare `--dubbed` is rejected. `-y` stays
   optional beside `-s`.
7. `--dubbed` must search **both** dubbed catalogues, not just isaidub. Moviesda
   holds Indian-language dubs (malayalam, bollywood, ...); isaidub holds overseas
   dubs (hollywood, china, japan, ...). The old `list-dubbed` showed movies from
   both, so combined results restore what disappeared.
8. Combined results go into **one** picker, with `[Moviesda]` / `[Isaidub]` tags.
   Duplicate titles from both sources are kept so either can be chosen.
9. If one source fails to load, show the other source's results with a warning.
10. Keep the configured isaidub domain as-is; the remote GitHub config supplies
    current domains at startup. (The `isaidub.green` in the example was just an
    example.)
11. The shared scraping logic is fine — no per-site strategy is needed now. The
    owner considers the question resolved because the current implementation
    works.
12. VLC/yt-dlp/ffmpeg playback and downloads have been manually tested by the
    owner and work fine. Repository tests only use mocks; no live playback test
    was added here.
13. Docs stay in `docs/` and are linked from `README.md`.
14. More language flags follow the current `--tamil` model. `--english` is
    implemented for native English movies via isaidub's English catalogue, with
    the year used as a title filter. `--english --dubbed` for English dubbed
    movies, and further languages, are still planned and not implemented.
15. The built-in GitHub config URL stays authoritative; the remote file is the
    source of truth for domains and the local file/cache is the fallback. The
    unused `config_url` field was removed from `config/config.json`.
16. All catalogue paths were moved to the `endpoints` object in config, with
    defaults preserved and per-key fallback for older config files. This was
    done without breaking existing behavior; tests cover custom, missing and
    invalid endpoints.
17. `headers` is kept as-is. It is used by the HTTP client and the media layer,
    and the owner accepted the recommendation to leave it in place.
18. The YTSRS provider is built in the lab first, then ported into `src/`; the
    lab prototype and its 10 passing offline tests remain in `lab/` for
    reference.
19. `--yts` output is the **raw `magnet:` link** from `a.magnet-link[href]`, not
    a `.torrent` URL and not a stream URL.
20. YTS is search-only: `--yts` requires `--search`, `--latest` is unsupported,
    and `-y/--year` is appended to the query unless the title already ends in
    that year. Movies and series are both included.
21. Series selection is two-stage: "Season / whole-show packs" versus
    "Individual episodes". Packs come from `#episodes div.fold[id]` qboxes;
    episodes use the season strip JSON (`f` marks standalone files) and the
    episode page `#torrents`; an episode with a file asks Magnet stream or Web
    stream only in play mode, while a watch-only episode goes straight to Web
    stream and is labelled `[watch only]`. Other picker entries keep plain
    titles.
22. Watch-only episodes open a dedicated embed player URL from the page's
    `srvMixin` server list (preferring the ad-free `VidSrc VIP` embed); the link
    stays a stream page, never a torrent. A best-effort VidSrc metadata
    check filters out known-dead embeds; if none survive, the CLI offers pack
    magnets or an explicit opt-in to ad-backed servers. The YTS catalogue page
    with `#watch` is no longer used — it opened the site with ads instead of a
    player. The raw `lightserv/tv/...` `data-watch` URL was tried first, but it is
    an iframe handover page and fails when opened directly. Direct HLS URLs are
    protected by short-lived, IP-bound tokens inside the embeds, so they cannot
    be offered as stable links.
23. Magnets are never written to `CatalogueCache` because `secure_url()`
    rejects non-HTTPS URLs. Only YTS search results are cached by exact URL.
24. All three domains (`moviesda`, `isaidub`, `yts`) are required by
    `validate_domains()`. The remote GitHub config still needs the `yts` key;
    until it is added, startup logs a refresh failure and uses local defaults
    (accepted by the owner).
25. Magnet handling follows the play/download intent. Play mode passes the
    magnet to the embedded player, which streams it locally through its bundled
    `libtorrent` engine and uses the OS torrent handler only as a failure
    fallback. Download mode never starts the player: `Media.download()` opens
    the magnet directly in the OS torrent handler. Browser-stream links carry
    `kind="stream"` so the embedded player opens them without a tool prompt.
    `--yts --play` is therefore accepted rather than rejected.
26. The embedded player is consumed from PyPI as pinned dependency
    `eiga-player==0.2.4`, not from a vendored source copy. `--player-version`
    reports the installed package version automatically; upgrading the player
    means bumping the pin and refreshing `uv.lock`. Because 0.2.4 still pins
    `libtorrent==2.0.14` (wheels only up to CPython 3.13), the project requires
    Python `>=3.10,<3.14`.
27. Stream failover is a player contract: the provider passes ordered ad-free
    embeds as repeatable `--fallback URL` values, all candidates inherit the
    primary request's title/referer/headers/cookies, and the player advances only
    on a detectable failure (`MEDIA_NOT_FOUND`, backend error). A normal close is
    success and the system-browser handoff is reserved for the last candidate.
    The Spider-Man WebKit internal error is external to YTS scraping: upstream
    metadata is valid, so the documented fallback is `EIGA_NO_WEBVIEW=1` to open
    the same embed in the system browser.
28. A YTS movie with both a torrent and a playable dedicated embed offers the
   same **Magnet stream** / **Web stream** choice as a series episode with a
   standalone file, but only in play mode. Download (the default, also
   `--download/-d`) takes the magnet with no question and no stream preflight;
   titles with no download are announced as `[watch only]` and open Web stream
   directly. `ProviderRequest` carries the `download` flag from `main.run()` so
   providers can honor that intent.
29. `eiga-player 0.2.3` added local magnet streaming. **Magnet stream** now means
   the player streams the magnet itself, not that it launches the OS torrent
   app. Download remains a torrent-client operation and bypasses the player
   completely. The standalone builds collect `libtorrent` on Linux and Windows;
   Termux has no compatible wheel, so its binary skips the engine and falls back
   to the OS torrent handler for play-mode magnets.
30. `eiga-player 0.2.4` made detached playback the default. eiga-cli keeps that
   default instead of forcing `--no-detach`: the terminal returns once the
   player launches, while a detached child owns the stream and window and logs
   later failures. The frozen binary must dispatch the internal `--_play` flag
   in `main.py` before argparse, because the player re-enters `sys.executable`
   with that flag; the bundle checker therefore requires `eiga_player.detach` in
   the archive. `--_yt-dlp` stays a separate internal dispatcher.
 31. The release matrix no longer publishes `termux-aarch64`. Its `pkg`-based
    build rotated to random community mirrors; a stale one served conflicting
    `ncurses` versions and blocked v0.6.9. The three remaining targets
    (`linux-x86_64`, `linux-aarch64`, `windows-x86_64`) all bundle `libtorrent`;
    Termux remains supported only as a source install with the OS torrent
    handler.
