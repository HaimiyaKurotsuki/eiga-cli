# Task: Add dedicated player
- **Status:** DONE (implemented via task 006; one binary, no separate player executable)
- **Created:** 2026-11-28

## Objective
Add a new didicated player for eiga-cli called eiga-player by combining vlc, mpv, browser streaming

## Why:
VLC provides the fast buffering than mpv, but sometimes fails
MPV works well,even works with youtube videos with the help of yt-dlp
YTS streaming require dedicated browser.

to solve this all problem: eiga player support all, if link fails in vlc fallback to mpv, if yt link then directly use mpv, if both cant do then that means yts streaming.

## The problem
vlc and mpv can pack together, but the main problem is browser streaming, we cant pack entire browsers for just yts
also we cant build from the scratch. so need proper and best plan

## Task:
you have to plan for what need to solve this problem
once done show the implementation plan
once confirmed then we can build the bundled binary eiga-player for support all.

## Implementation record

The owner confirmed the merged approach in task 006, so no standalone
`eiga-player` executable is shipped. The pinned PyPI package
`eiga-player==0.1.9` is called in-process from `src/player.py`:

- YouTube → mpv (bundled yt-dlp shim via the binary's `--_yt-dlp` flag).
- Other media → VLC → mpv → native WebKitGTK/WebView2 window → browser proxy.
- Embed/watch pages → player window → browser; magnets → OS torrent handler.
- Termux/aarch64 → `EIGA_NO_WEBVIEW=1`, so VLC/mpv fall back to the browser.

See task 006 for the build, CI, test and documentation changes.
