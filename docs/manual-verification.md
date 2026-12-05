# Manual verification checklist

This checklist covers behavior that cannot be proven by the offline test suite:
GUI playback, external player installation, WebView2/WebKitGTK, torrent handoff,
TLS inside the player window, and target-specific browser fallback. Run it on a
clean build from `eiga-cli.spec`, record the results, and keep this file updated
when behavior changes.

Source of truth for the automated/build checks:
[verification.md](verification.md). The exact stream URL used during
eiga-player development is:

```text
https://zokoanime.video/stream/mal/64340/1/sub?autostart=true&asi=0&autonext=0
```

Use only streams you are allowed to access. For repeatable failure-path tests,
prefer a local HTTP server or a small test file over a live third-party site.

## 0. Record the environment

- [ ] Date and tester: `______________________________`
- [ ] OS, architecture and version: `______________________________`
- [ ] Binary artifact path and SHA-256: `______________________________`
- [ ] eiga-cli version from `pyproject.toml` / artifact name: `______________`
- [ ] Python version used to build: `______________________________`
- [ ] VLC version/path: `______________________________`
- [ ] mpv version/path: `______________________________`
- [ ] Native webview available: `WebView2` / `WebKitGTK` / `none`
- [ ] Default browser: `______________________________`
- [ ] Extensions directory used (`--extensions-dir` / config / `EIGA_EXTENSIONS_DIR`): `______________`
- [ ] `eiga-cli --list-extensions` shows the expected extensions (`moviesda`, `isaidub`, `dubbed`, `yts`)

## 1. Fresh build and binary-level checks

Run on the machine that will execute the binary. Replace `<target>` with one of
`linux-x86_64`, `linux-aarch64`, `windows-x86_64`.

- [ ] Build from the spec, not from `main.py`:
      `uv run pyinstaller --clean --noconfirm eiga-cli.spec`
- [ ] Browser-only variant built with `EIGA_PLAYER_WEBVIEW=0` on Linux aarch64;
      full native backend attempted on Linux x86_64 (with
      `uv sync --extra player-webview`) and Windows x86_64.
- [ ] `dist/` contains one executable (`eiga-cli` or `eiga-cli.exe`) and no
      companion `eiga-player` binary.
- [ ] `<binary> --help` exits 0 and lists `--player-version` but no `--mode`.
- [ ] `<binary> --player-version` prints the installed player version (pinned: `eiga-player 0.2.4`).
- [ ] `<binary> --list-extensions` works with the configured extensions dir.
- [ ] `<binary> --_yt-dlp --version` prints the bundled yt-dlp version and does
      **not** show an eiga-cli argparse error.
- [ ] Archive guard passes:
      `python scripts/check_bundle.py <artifact> <target>`.
- [ ] No UPX-compressed `python3*.dll` on Windows (covered by the guard).

Linux shell:

```bash
BIN=dist/eiga-cli
"$BIN" --help
"$BIN" --player-version
"$BIN" --_yt-dlp --version
python scripts/check_bundle.py "$BIN" linux-x86_64
```

Windows PowerShell:

```powershell
$bin = "dist\eiga-cli.exe"
& $bin --help
& $bin --player-version
& $bin --_yt-dlp --version
python scripts\check_bundle.py $bin windows-x86_64
```

## 2. CLI source-selection smoke checks

These need network access to the configured sources/extensions and legal test titles.

- [ ] `eiga-cli moviesda -s <title> --play` reaches the extension, lets you choose a
      release/server, and hands the final link to the embedded player.
- [ ] `eiga-cli isaidub --english -s <title> --play` does the same for isaidub.
- [ ] `eiga-cli isaidub -s <title> -y <year>` (dubbed default) works.
- [ ] `eiga-cli dubbed -s <title> --play` merges both dubbed sources and hands
      over the chosen link.
- [ ] `eiga-cli dubbed -s <title>` labels the merged results by source, and a
      partial source failure still shows the other source's results.
- [ ] `eiga-cli moviesda --latest --play` still works without `--search`.
- [ ] `eiga-cli yts -s <title> --play` reaches YTSRS and uses the embedded
      player only at the final handoff.
- [ ] Download remains unchanged: `eiga-cli moviesda -s <title>` still offers the
      `yt-dlp` / `ffmpeg` / browser choice rather than starting the player.

## 3. Native player targets: Linux x86_64 and Windows x86_64

Run with a VLC and/or mpv installed. For the exact URL, start with the Zoko URL
above; also test one ordinary direct media file URL if available.

- [ ] Linux source checkout was prepared with `uv sync --extra player-webview`;
      `uv run python -c "import gi"` succeeds and the player reports a usable
      native backend. A plain `uv sync`/`uv run` isolates `gi` and forces the
      browser fallback.
- [ ] Direct media → VLC starts first and plays audio/video.
- [ ] VLC fails or is unavailable → `[eiga-player] VLC could not play it;
      trying mpv.` appears and mpv plays the link.
- [ ] YouTube URL → `[eiga-player] YouTube link: using mpv directly.`
      appears; mpv plays through the bundled yt-dlp shim, with no separate
      `yt-dlp` install required.
- [ ] When VLC and mpv are both unavailable/failing → a WebKitGTK or WebView2
      window opens; no regular browser tab is used.
- [ ] If PyGObject/WebKitGTK is absent, the log says
      `Native player window unavailable; using browser fallback.` with **no**
      `[pywebview] GTK cannot be loaded` / `QT cannot be loaded` tracebacks.
- [ ] Zoko stream page → native player window opens, video plays, and there is
      **no** `TLS support is not available` message.
- [ ] A played link prints `[eiga-player] Playback started in the background`
      with a PID and log path, and the terminal returns while the window keeps
      playing (closing the terminal does not kill it).
- [ ] Referer/cookie-protected media plays inside the player window (no 403).
- [ ] HLS test stream plays in the player window.
- [ ] Closing the detached player window ends the background child; eiga-cli's
      own exit status was already reported when playback launched.

Useful failure simulation (Linux): make executable wrapper scripts that exit 1
and point the overrides at them. A non-existent override is not enough because
the player then falls back to PATH discovery.

```bash
mkdir -p /tmp/eiga-fail
printf '#!/bin/sh\nexit 1\n' > /tmp/eiga-fail/vlc
printf '#!/bin/sh\nexit 1\n' > /tmp/eiga-fail/mpv
chmod +x /tmp/eiga-fail/vlc /tmp/eiga-fail/mpv
EIGA_VLC=/tmp/eiga-fail/vlc EIGA_MPV=/tmp/eiga-fail/mpv \
  dist/eiga-cli moviesda -s <title> --play
```

## 4. Browser-only target: Linux aarch64

- [ ] Binary runs on the target; `--help`, `--player-version` and
      `--_yt-dlp --version` work there.
- [ ] Starting playback sets `EIGA_NO_WEBVIEW=1`; no GTK/WebKitGTK import or
      native player window is attempted.
- [ ] Direct media with VLC/mpv present still uses those external players.
- [ ] With VLC/mpv absent or failing, the default browser opens the loopback
      player page rather than a blank/error page.
- [ ] Zoko stream page opens the site/embed page or the loopback page in the
      browser with no TLS/proxy error.
- [ ] Referer/cookie-protected media is not rejected with 403 in the browser
      fallback.
- [ ] Exit status is sensible after closing the browser or interrupting.

Optional explicit override on any desktop:

```bash
EIGA_NO_WEBVIEW=1 dist/eiga-cli moviesda -s <title> --play
```

## 5. YTS-specific handoff

- [ ] Movie release → choosing Download opens the OS torrent handler with the
      raw `magnet:` link, not a browser page, and never starts `eiga-player`.
- [ ] Series pack → same magnet handoff.
- [ ] Movie or file episode in `--play` mode → choosing **Magnet stream** starts
      local torrent playback inside the embedded player (VLC/mpv/window), not
      the OS torrent handler. The OS handler appears only if local streaming
      fails.
- [ ] Episode with a file → choosing **Web stream** opens the embedded player
      (or browser fallback), not a torrent download.
- [ ] Watch-only episode → goes straight to the embedded player/browser without
      a download prompt.
- [ ] Episodes, servers and packs appear under their plain titles with no added
      bracketed tags.
- [ ] Unavailable (`a:false`) or streamless episode → pack magnets offered,
      never the whole YTS page with ads and no `#watch` handoff.
- [ ] Dead preferred embed (VidSrc metadata 404) → pack magnets or an explicit
      "other servers (may contain ads)" choice, not a "Media not found" dead end.
- [ ] An embed that opens but reports `MEDIA_NOT_FOUND` → the player advances to
      the next ad-free candidate; no extra picker and no catalogue page.
- [ ] Spider-Man WebKit internal error → upstream metadata is valid, so this is a
      webview/upstream issue; `EIGA_NO_WEBVIEW=1` opens the same embed in the
      system browser as the documented fallback.
- [ ] No `yt-dlp`/`ffmpeg` command is run for magnets or stream pages.

## 6. Failure and interruption checks

- [ ] Ctrl+C during playback prints `Playback interrupted.` and the CLI exits
      with failure (the player's 130 is mapped to eiga-cli failure).
- [ ] A resolved link with no working VLC/mpv/webview/browser path prints the
      "copy this link into a player" message with the raw URL.
- [ ] A resolved link with a malformed header does not crash the CLI; the
      CR/LF-bearing header is dropped before player args (status-2 handling is
      covered by `tests/test_player.py`).
- [ ] An extension's optional remote config outage falls back to its own
      last-known-good data (or reports a normal extension error) without
      breaking core startup or playback for other extensions.

## 7. Core runtime, extension management and installer checks

- [ ] `eiga-cli --help` shows global flags and extension commands (no old provider flags).
- [ ] `eiga-cli --list-extensions` works on a clean setup.
- [ ] `eiga-cli --extension-info moviesda` shows the manifest and commands.
- [ ] A missing/invalid extensions dir shows clear guidance (no crash/traceback).
- [ ] An invalid manifest or API mismatch is reported clearly (use a temp broken extension).
- [ ] `--play` and the default download action both work for at least one resolved result.
- [ ] `eiga-cli extensions install <path-or-git-url>` into a temp dir works and
      the installed extension is discoverable.
- [ ] Linux installer puts extensions under `~/.local/share/eiga-cli/extensions`.
- [ ] Windows installer puts extensions under `%LOCALAPPDATA%\eiga-cli\extensions`.

## 8. Sign-off

- [ ] All applicable boxes checked.
- [ ] Failures recorded below with OS/arch, artifact SHA-256 and console output.
- [ ] Screenshots kept for native-window and browser-fallback results where
      useful.

```text
Target: ____________________________________________________________
Artifact SHA-256: __________________________________________________
Result: PASS / PASS WITH NOTES / FAIL
Notes / console output:
____________________________________________________________________
____________________________________________________________________
```
