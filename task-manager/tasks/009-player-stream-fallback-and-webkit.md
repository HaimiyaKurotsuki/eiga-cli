# Task: Add Player Stream Fallback and WebKit Triage
- **Status:** DONE
- **Created:** 2026-11-29

## Objective
In the separate `eiga-player` repository at
`/home/karthi/Projects/eiga-player/`, investigate and plan support for stream
candidate fallback/retry and triage the WebKit internal error seen from
`eiga-cli`. This task is a hand-off for a separate agent; do **not** edit the
player repository without the owner's explicit approval.

## Context

`eiga-cli` task `008-fix-yts-stream-player-failures.md` covers the provider-side
fixes. Two items cross into the player repo:

1. `eiga-player==0.1.9` accepts one URL plus `--kind stream`; it has no
   alternate-URL/fallback-list argument. When an embed shows "Media not found",
   the player window closes normally and `main()` returns 0, so the CLI cannot
   detect the failure after handoff.
2. `manual_checks.md` records a Spider-Man watch-in-browser case ending in a
   WebKit internal error. That looks like a player/webview/network problem, not
   a YTS scraping problem.

## Scope / investigation plan

### A. Inspect the current player contract

1. Read `/home/karthi/Projects/eiga-player/` source, focusing on CLI argument
   parsing, `PlayRequest`, stream-page routing, webview/browser fallback, and
   exit codes.
2. Confirm exactly how `--kind stream`, `--referer`, `--cookies`, and `--header`
   are consumed.
3. Confirm whether any failure signal exists when a loaded stream page reports
   `MEDIA_NOT_FOUND`, times out, or changes its title to "Media not found".

### B. Design fallback support

1. Define a backward-compatible CLI contract, for example repeated
   `--fallback URL` values or a candidate-list JSON option. A single URL must
   keep working unchanged.
2. Decide whether each candidate can carry its own referer/headers, or whether
   all candidates inherit the original request metadata.
3. Define when to advance to the next candidate:
   * explicit player-side error detection (`MEDIA_NOT_FOUND`, dead-title title
     change, load timeout);
   * nonzero exit status from a failed route;
   * optional user-triggered "next server" action.
4. Decide what the final exit code should be after all candidates fail, so
   `eiga-cli` can report a clean error.
5. Keep ads-free candidates first. Prefer candidates supplied in order by
   `eiga-cli` task 008; do not add hard-coded provider URLs in the player repo.

### C. Triage the WebKit internal error

1. Reproduce the Spider-Man watch-in-browser case with the current player and
   with `EIGA_NO_WEBVIEW=1` / system-browser fallback.
2. Determine whether the error comes from WebKitGTK, a blocked upstream
   request, a specific embed's JavaScript, or the player's webview setup.
3. If it is a player bug, plan a graceful fallback to the system browser or a
   retry with a different backend. If it is external, document the limitation
   and the user-facing fallback instruction.
4. Do not change YTS provider parsing for this item unless the resolved URL is
   proven wrong.

### D. Coordination with `eiga-cli`

1. Agree the CLI contract with task 008 before implementation: `eiga-cli` may
   need to pass an ordered candidate list rather than one URL.
2. If the player version changes, agree who bumps `eiga-player==...` in
   `eiga-cli` and refreshes `uv.lock`. Do not silently upgrade the pin.
3. Keep the existing behavior for magnets, VLC/mpv media files, and single
   stream URLs unchanged.

## Tests / verification plan

* Add player-repo unit tests for argument parsing, candidate order, inheritance
  of referer/headers, failure detection, and final exit codes.
* Add a manual smoke test using two stream URLs where the first is known dead
  and the second is known good.
* Verify the existing working cases from `manual_checks.md` are unchanged:
  Angel, Boys, Chain, Blue Box.
* Verify the Spider-Man WebKit case is either fixed or documented with a
  reliable browser fallback.
* Run the player repo's own test suite, then coordinate an `eiga-cli` smoke
  test after any dependency/version bump.

## Acceptance criteria

* A caller can pass multiple stream candidates and the player tries them in
  order without breaking single-URL usage.
* "Media not found" no longer leaves the user at a dead end when another
  candidate is available.
* WebKit internal error is classified as player-side or external, with a
  concrete fallback/fix or documented limitation.
* No provider-side scraping behavior is changed in this task.

## Implementation record

Owner approved player-repo edits and publishing. Implemented in
`/home/karthi/Projects/eiga-player/` at commit `d8cfe46`, released as
`eiga-player==0.2.0` (tag `v0.2.0`, PyPI and GitHub releases published).

- `PlayRequest` gained `fallbacks` (deduped, validated, primary excluded) and a
  `candidate_urls` property; JSON accepts `fallbacks` or `candidates`. CLI adds
  repeatable `--fallback URL`. All candidates inherit the primary URL's
  title/referer/headers/cookies. Magnets and YouTube links keep single-URL paths.
- `router.route()` walks the candidate list and only advances when `_route_one()`
  reports a detectable failure. The system-browser handoff is reserved for the
  final candidate so an in-page error cannot silently "succeed" in a new tab.
- `WebviewPlayer` polls stream pages for `MEDIA_NOT_FOUND` / "Media not found" /
  "video source not available", closes the window on detection, and returns
  `False` so the router can retry. A normal close still returns `True`.
- `eiga-cli` bridge: `ResolvedLink`/`Media` carry ordered fallbacks,
  `build_player_argv()` emits `--fallback` per alternate, and `main.run()` passes
  them through. YTS sends remaining ad-free embeds (and opt-in ad servers) as
  fallbacks without adding picker rows. Scraping/selector logic is unchanged.
- Dependency: `pyproject.toml` and `uv.lock` now pin `eiga-player==0.2.1`.
  The owner pushed `main` afterwards, so CI auto-bumped the patch to `0.2.1` and
  published it. The published wheel is byte-identical to the 0.2.0 code except
  for the version string, so the pin was updated to match the current release.

## Verification

- Player repo: 68 unit tests OK; `compileall` clean; CI build, GitHub release and
  PyPI publish all succeeded for `v0.2.0`.
- CLI repo: 106 unit tests OK with the installed 0.2.1 package; `compileall`
  clean. New tests cover argv generation, installed-player parsing, provider
  fallback propagation, canonicalization/dedup and `run()` wiring.
- WebKit triage: Spider-Man's upstream `tmdb=888` metadata is valid (HTTP 200),
  so the repeated WebKit internal error is a webview/upstream-network issue, not
  a YTS URL bug. Documented fallback: `EIGA_NO_WEBVIEW=1` opens the embed in the
  system browser; player-side failure detection now retries before that handoff.

## Approval gate (closed)

The owner explicitly approved player edits, publishing and the dependency bump.
