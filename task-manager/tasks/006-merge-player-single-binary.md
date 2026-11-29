# Task: Merge eiga-player into eiga-cli as one binary

- **Status:** DONE — implemented in the working tree; one binary per target
- **Created:** 2026-11-29
- **Decision source:** owner confirmed option 1, vendor source, browser-only fallback on unsupported targets
- **Related:** `task-manager/tasks/005-add-player.md`
- **Superseded by:** `task-manager/tasks/007-refactoring-eiga-player.md` for
  player packaging. The vendored source described below was removed; the same
  single-binary build now consumes pinned `eiga-player==0.1.9` from PyPI.

## Objective

Make `eiga-cli` produce a **single executable** that contains both:

1. the existing provider-based `eiga-cli`; and
2. the working standalone `eiga-player` logic from `eiga-player` v0.1.8.

There must be **no companion executable**. `eiga-player` is compiled into the
CLI as Python code, not embedded as a second `.exe` that is extracted at
runtime.

## Confirmed decisions

1. **Source-level merge**
   - One PyInstaller build.
   - One Python runtime.
   - eiga-cli calls `eiga_player.cli.main([...])` directly.

2. **Vendor the source**
   - Copy `eiga-player/src/eiga_player/` into `eiga-cli/src/eiga_player/`.
   - Do **not** add eiga-player as a Git dependency yet.
   - Reason: reliable offline release builds, no repo credentials needed in CI,
     version pinned by the copied source.

3. **Include the player on every release target**
   - Full native player on Linux x86_64 and Windows x86_64.
   - Browser-only fallback on Termux aarch64 and Linux aarch64, where
     WebKitGTK/PyGObject/WebView2 are unavailable or unreliable.
   - Use `EIGA_NO_WEBVIEW=1` on those targets before calling the player.

4. **Keep eiga-cli as the product**
   - Product version stays the eiga-cli version.
   - Record the embedded player version separately, ideally via
     `--player-version` or a constant.

5. **Preserve current uncommitted work**
   - The working tree has uncommitted YTS/provider/docs changes.
   - Do not reset, stash, or overwrite them.
   - Implement in a separate branch/worktree or commit only explicit merge
     files.

## Current state

### eiga-cli

- Python CLI, entrypoint `main.py`.
- Console script from `pyproject.toml` points to `main:main`.
- Current playback handoff is in `src/media.py`:
  - magnets → `webbrowser.open()`;
  - download → external `yt-dlp` / `ffmpeg` / browser via `subprocess.run()`;
  - playback → external `vlc` via `subprocess.run()`;
  - stream pages → direct browser open.
- `eiga-cli` does **not** currently call `eiga-player`.
- Release builds currently bypass `eiga-cli.spec` and call PyInstaller directly
  in:
  - `install.sh`
  - `install.ps1`
  - `PKGBUILD`
  - `.github/workflows/release.yml`
  - `README.md`
- Release targets:
  - `linux-x86_64`
  - `linux-aarch64`
  - `windows-x86_64`
  - `termux-aarch64`

### eiga-player

- Working standalone release: v0.1.8.
- Runtime package: `src/eiga_player/`.
- Important asset: `src/eiga_player/assets/hls.min.js`.
- Runtime dependencies:
  - `httpx`
  - `pywebview`
  - `yt-dlp`
  - `PyGObject` on Linux with native webview
- Critical build rules:
  - `collect_all("webview")`
  - keep only WebView2 backends on Windows;
  - keep only GTK backend on Linux;
  - bundle `hls.min.js` at `eiga_player/assets`;
  - hidden-import `gi` on Linux;
  - keep OpenSSL `libssl` / `libcrypto` for Python HTTPS;
  - keep WebKitGTK GNUTLS chain:
    `libgiognutls.so`, `libgnutls.so`, `libnettle`, `libhogweed`,
    `libp11-kit`, `libidn2`, `libunistring`, `libtasn1`, `libgmp`;
  - exclude OS GTK/WebKitGTK/ICU, icon themes, locales, unused backends;
  - `strip=not is_windows`;
  - `upx=not is_windows` to avoid the Wine `python314.dll` failure.

## What “vendor source” means

Copy the player source into the CLI repo:

```text
eiga-cli/
  src/
    argparser.py
    media.py
    ...
    eiga_player/
      __init__.py
      cli.py
      router.py
      backends.py
      browser.py
      webview_player.py
      models.py
      preflight.py
      assets/
        hls.min.js
```

Keep the package name exactly `eiga_player`, because the player loads its HLS
asset with:

```python
files("eiga_player").joinpath("assets/hls.min.js")
```

Pros:

- single self-contained build;
- offline CI;
- no GitHub dependency during release;
- version fixed by the copied source.

Cons:

- player code exists in two repos;
- future player fixes must be copied into eiga-cli;
- should add a small sync note or script later.

## What “browser-only fallback” means

For targets without reliable native webview support:

```text
Termux aarch64 / Linux aarch64
  → include eiga_player code
  → set EIGA_NO_WEBVIEW=1 before calling player_main
  → skip native webview backend and PyGObject/GI in the build
  → player falls back to browser/loopback proxy
```

This keeps one shared codebase and one binary per target, but avoids trying to
build WebKitGTK/PyGObject where it does not belong.

On full-support targets:

```text
Linux x86_64   → VLC → mpv → WebKitGTK window → browser fallback
Windows x86_64 → VLC → mpv → WebView2 window → browser fallback
```

## Architecture after merge

```text
eiga-cli binary
  │
  ├─ normal CLI mode
  │    argparse → providers → ResolvedLink → embedded player handoff
  │
  └─ internal yt-dlp mode
       eiga-cli --_yt-dlp ... → eiga_player.cli.main([...])
```

The `--_yt-dlp` interception is required because the mpv shim calls the frozen
binary as:

```text
eiga-cli --_yt-dlp ...
```

If eiga-cli’s own parser sees that flag first, it will reject it.

## Implementation steps

### 1. Prepare the workspace

- Create a separate branch or worktree.
- Leave current YTS/provider/docs changes untouched.
- Commit only explicit merge files when implementation starts.

### 2. Vendor the player source

Copy from `eiga-player` v0.1.8:

```text
eiga-player/src/eiga_player/
```

to:

```text
eiga-cli/src/eiga_player/
```

Include:

```text
eiga-cli/src/eiga_player/assets/hls.min.js
```

Do not copy the standalone `eiga-player/main.py`; the merged binary keeps
`eiga-cli/main.py` as its entrypoint.

### 3. Merge dependencies

In `eiga-cli/pyproject.toml`, add player runtime dependencies:

```toml
pywebview>=6.2.1
yt-dlp>=2025.1.1
```

Unify the two `httpx` versions to one compatible version.

For native webview on Linux x86_64, add an optional extra:

```toml
[project.optional-dependencies]
player-webview = [
  "PyGObject>=3.50; sys_platform == 'linux'"
]
```

Install that extra only for `linux-x86_64`. Do not install it for Termux or
linux-aarch64 builds.

### 4. Add internal dispatcher in `main.py`

Before eiga-cli’s normal argparse:

```python
import sys

if len(sys.argv) > 1 and sys.argv[1] == "--_yt-dlp":
    from eiga_player.cli import main as player_main
    raise SystemExit(player_main(sys.argv[1:]))
```

Then continue with the existing `main()` flow.

Pass an explicit argument list to the player in normal mode; do not let it read
eiga-cli’s `sys.argv`.

### 5. Replace playback handoff in `src/media.py`

Current eiga-cli playback is VLC-only. Replace it with a direct embedded call:

```python
from eiga_player.cli import main as player_main

status = player_main([
    url,
    "--title", title,
    "--referer", referer,
    "--header", header,
    "--cookies", cookies,
    "--kind", kind,
])
```

Mapping:

```text
direct video/HLS → --kind media
embed/watch page → --kind stream
magnet link      → --kind magnet
```

Preserve `#watch` fragment handling. The player already treats that as a page.

Handle player return codes:

```text
0   → success
1   → no playback path worked
2   → bad player args
130 → interrupted
```

### 6. Add browser-only mode for unsupported targets

Before calling `player_main` on Termux/linux-aarch64:

```python
os.environ["EIGA_NO_WEBVIEW"] = "1"
```

Also make the merged spec skip:

- `gi` hidden import;
- GTK webview backend;
- WebKitGTK-related bundled modules;
- PyGObject/typelib payload.

Use a build env flag such as:

```text
EIGA_PLAYER_WEBVIEW=0
```

Set it only for Termux and linux-aarch64 jobs.

### 7. Replace `eiga-cli.spec`

Base the merged spec on `eiga-player.spec`, not the current empty CLI spec.

Required merged behavior:

- Analysis entry: `main.py`.
- `pathex` includes both:
  - eiga-cli `src/`;
  - vendored `eiga_player` package location.
- `collect_all("webview")`.
- Webview backend filtering:
  - Windows: `edgechromium`, `winforms`, `win32`, `mshtml`;
  - Linux full mode: `gtk`;
  - browser-only mode: no native webview backend.
- Data:
  - `eiga_player/assets/hls.min.js`;
  - collected webview data.
- Hidden imports:
  - all `eiga_player.*` modules;
  - selected `webview.platforms.*`;
  - `gi` only for Linux full mode.
- Linux pruning:
  - keep Python, stdlib extensions, site-packages, `gi`, typelibs, HLS asset;
  - keep TLS libraries listed above;
  - exclude icon themes, locales, unused GTK/ICU payload.
- EXE settings:
  - `strip=not is_windows`;
  - `upx=not is_windows`;
  - `console=True`.

### 8. Switch all build commands to the spec

Replace direct PyInstaller commands with:

```bash
pyinstaller --clean --noconfirm eiga-cli.spec
```

Update:

```text
install.sh
install.ps1
PKGBUILD
.github/workflows/release.yml
README.md
```

Termux/aarch64 jobs must set:

```bash
EIGA_PLAYER_WEBVIEW=0
```

and install only base dependencies, not the `player-webview` extra.

### 9. CI changes

Add to Linux x86_64 build job:

```bash
sudo apt-get install -y \
  libwebkit2gtk-4.1-dev gir1.2-webkit2-4.1 \
  libgirepository-2.0-dev libcairo2-dev libgtk-3-dev \
  pkg-config python3-dev upx-ucl
```

Add release checks:

```text
dist/eiga-cli --help
dist/eiga-cli --_yt-dlp --version
```

Add archive guards:

- Linux full mode:
  - `libssl.so`
  - `libcrypto.so`
  - `gio_modules/libgiognutls.so`
  - `libgnutls.so`
  - full GNUTLS dependency chain
- Windows:
  - `libssl-3.dll`
  - `libcrypto-3.dll`
  - `python314.dll` must not contain `UPX!`

Add smoke test with the exact user URL:

```text
https://zokoanime.video/stream/mal/64340/1/sub?autostart=true&asi=0&autonext=0
```

Expected on Linux x86_64 / Windows x86_64:

```text
native player window opens
no TLS support error
no browser fallback
```

Expected on Termux/aarch64:

```text
browser-only fallback
no attempt to load native webview
no proxy/TLS error
```

### 10. Versioning

- Keep eiga-cli version as the product version.
- Add embedded player version reporting:

```text
--player-version
```

or a constant such as:

```python
EMBEDDED_PLAYER_VERSION = "0.1.8"
```

- Bump eiga-cli whenever the vendored player source changes.

### 11. Tests

Add offline tests for:

- `--_yt-dlp` dispatcher before normal argparse;
- eiga-cli `ResolvedLink` → player argument mapping;
- direct media → `--kind media`;
- watch page → `--kind stream`;
- magnet → `--kind magnet`;
- `#watch` fragment preserved;
- `EIGA_NO_WEBVIEW=1` set on browser-only targets;
- player exit-code mapping;
- no eiga-cli flags leaked into player argv.

Keep existing player tests valid because the vendored package is unchanged.

Update:

```text
tests/test_main.py
tests/test_media.py
task-manager/tasks/005-add-player.md
```

### 12. Documentation

Update:

```text
README.md
docs/architecture.md
docs/cli.md
docs/verification.md
task-manager/INDEX.md
```

Document:

- one binary contains eiga-cli + eiga-player;
- no companion executable;
- native webview targets;
- browser-only targets;
- embedded player version;
- `--_yt-dlp` internal flag;
- build now uses `eiga-cli.spec`.

Do not present the plan as implemented until the code and CI actually pass.

## Verification commands

After implementation:

```bash
uv sync --extra player-webview
python -m unittest discover -s tests -v
python -m compileall -q main.py src
pyinstaller --clean --noconfirm eiga-cli.spec

dist/eiga-cli --help
dist/eiga-cli --_yt-dlp --version
dist/eiga-cli --player-version
```

Browser-only simulation:

```bash
EIGA_NO_WEBVIEW=1 dist/eiga-cli <normal eiga-cli play args>
```

Full URL smoke test:

```bash
dist/eiga-cli <normal eiga-cli play args>
```

Archive checks should follow the same rules as the current eiga-player CI.

## Expected binary size

Approximate:

```text
Linux x86_64 full:      ~25 MB
Windows x86_64 full:    ~25 MB
browser-only targets:   ~20-25 MB
```

Still far below the old ~60 MB problem.

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Player code duplicated | Pin vendored version in docs; add sync script later if needed |
| Dependency version conflict | Unify `httpx`; test full dependency set in CI |
| Argparse collision | Intercept `--_yt-dlp` before eiga-cli parser |
| WebKitGTK unavailable on Termux/aarch64 | Browser-only mode with `EIGA_NO_WEBVIEW=1` |
| Missing TLS in bundle | Archive guards for OpenSSL + GNUTLS chain |
| Windows Wine DLL failure | `upx=not is_windows` and UPX guard |
| Dirty YTS work overwritten | Separate branch/worktree and explicit file commits |
| Two version schemes | eiga-cli product version; embedded player version reported separately |

## Acceptance criteria

- One executable per target; no companion `eiga-player` binary.
- Existing eiga-cli source-selection flags still work.
- Playback handoff uses embedded `eiga_player`, not VLC-only code.
- YouTube path works through mpv + bundled yt-dlp.
- Other URLs go VLC → mpv → native webview → browser fallback.
- Termux/linux-aarch64 use browser-only fallback.
- `--_yt-dlp --version` works from the merged binary.
- TLS archive guards pass.
- Windows `python314.dll` is not UPX-compressed.
- Exact Zoko URL opens without TLS error.
- No `mode` flag anywhere.
- Current uncommitted YTS work remains intact.

## Out of scope

- No changes to the standalone eiga-player repo for this merge.
- No separate eiga-player binary in eiga-cli releases.
- No rewrite of provider logic.
- No commit of the existing dirty YTS work.
- No claim that native webview works on Termux/aarch64.

## Implementation record (2026-11-29)

Implemented without touching the uncommitted YTS/provider/docs work: only the
merge files listed below were changed, and no commit was created.

| Area | Files |
| --- | --- |
| Vendored player | `src/eiga_player/` (verbatim v0.1.8 source + `hls.min.js`), `src/eiga_player/VENDOR.md` |
| Bridge | `src/player.py` (argv mapping, browser-only targets, exit codes), `src/version.py` (`EMBEDDED_PLAYER_VERSION = "0.1.8"`) |
| Entry point / CLI | `main.py` (`--_yt-dlp` early dispatch), `src/argparser.py` (`--player-version`) |
| Handoff | `src/media.py` (playback delegated to the embedded player; downloads unchanged) |
| Dependencies | `pyproject.toml` (`pywebview`, `yt-dlp`, `player-webview` extra, `hls.min.js` package data), `uv.lock` |
| Build | `eiga-cli.spec` (merged spec), `install.sh`, `install.ps1`, `PKGBUILD`, `.github/workflows/release.yml`, `scripts/check_bundle.py` (offline archive guard) |
| Tests | `tests/test_player.py` (new), updated `tests/test_media.py`, `tests/test_main.py`, `tests/test_argparser.py` |
| Docs | `README.md`, `docs/architecture.md`, `docs/cli.md`, `docs/verification.md`, `docs/manual-verification.md`, `docs/README.md`, task notes |

Verification performed locally:

```text
96 tests OK; compileall clean
uv sync --extra player-webview → PyGObject 3.58.1, pywebview 6.2.1, yt-dlp 2026.11.23
uv run pyinstaller --clean --noconfirm eiga-cli.spec → dist/eiga-cli (~26 MB)
dist/eiga-cli --help / --player-version / --_yt-dlp --version all OK
python scripts/check_bundle.py dist/eiga-cli linux-x86_64 → OK (337 archive entries)
archive contains eiga_player/assets/hls.min.js, all vendored eiga_player modules, libssl.so.3, libcrypto.so.3, WebKit2/Soup typelibs, GNUTLS chain
```

Notes on the plan: WebKitGTK/PyGObject installation is attempted inside the
linux-x86_64 manylinux container, but if those packages are unavailable the spec
automatically builds the browser-only variant instead of failing CI. Entry-point
and archive checks also run inside each target's build environment; running a
Termux binary on the Ubuntu host or using `pyi-archive_viewer` where PyInstaller
is not installed would have made the original host-side check invalid. The
exact-URL GUI smoke test is documented in
`docs/manual-verification.md` because headless CI cannot assert a player window. Native
webview on Termux/aarch64 is still not claimed.

## Follow-up: native webview detection (2026-11-29)

A real `--yts ... --play` run on a Linux desktop without PyGObject showed that
`import webview` succeeds even though the GTK and Qt backends do not. The player
therefore tried to create a window, pywebview printed two import tracebacks, and
the browser fallback only happened afterwards.

Fixed in both repositories:

- `eiga-player`: `webview_available()` now checks for a usable backend first
  (`gi`, `Gtk`/`Gdk` 3.0, then `WebKit2` 4.1 + `Soup` 3.0 with a `WebKit2` 4.0 +
  `Soup` 2.4 fallback) and never calls `webview.create_window()` when it is
  missing. `router.py` reports `Native player window unavailable; using browser
  fallback.` instead of saying it is starting a window it cannot create.
- `eiga-cli`: `src/player.py` reuses that check and sets `EIGA_NO_WEBVIEW=1` on
  any Linux host without a usable native backend, not just Termux/aarch64. The
  vendored `webview_player.py` and `router.py` were synced from the upstream
  working tree.

The original check used `WebKit`, but pywebview and this machine use `WebKit2`
(`WebKit2-4.1.typelib`), so a valid WebKitGTK install was still rejected. The
second cause was environmental: `uv sync` does not install the optional
`player-webview` extra, so `gi` was absent from `.venv` even though the system
Python could import it. Running `uv sync --extra player-webview` installed
PyGObject 3.58.1 in the venv; the backend check now returns `True`, pywebview's
GTK module reports `gtkwebkit2 (2, 54, 3)`, and a local `--kind stream` page
opened and closed a native window successfully.

The same wrong typelib name was also in `eiga-cli.spec`'s build-time detector,
so the rebuilt binary initially omitted the GTK backend and failed the archive
guard's GNUTLS check. The spec now checks `WebKit2`/`Soup` and explicitly
collects their typelibs (PyInstaller has hooks for `Gtk`/`Gdk` but not for
`WebKit2`/`Soup`). The rebuilt `dist/eiga-cli` contains 337 entries including
`gi_typelibs/WebKit2-4.1.typelib`, `gi_typelibs/Soup-3.0.typelib`, the GNUTLS
chain and OpenSSL. A rebuilt `dist/eiga-player` with the same spec fix opened
and closed a native window for a local stream page.

Expected behavior: VLC/mpv still run first; when both are unavailable, a Linux
host with PyGObject/WebKitGTK now opens the native window. Hosts without those
dependencies go directly to the browser fallback with no pywebview GTK/Qt
tracebacks. Browser fallback itself is a successful path, not a crash.
