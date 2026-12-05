# Maintainer live/manual test checklist (post-refactor)

> **Maintainer-run only.** Do not run these as automated CI/live tests. They require real sites, real playback/download tools, and human judgment. Record results when run.

Run after offline verification passes (`scripts/verify.py --skip-bundle`, core+extension unit tests). Use a clean environment when possible.

## 0. Environment record

- [ ] Date / tester / OS+arch / Python / install method (source/uv/binary)
- [ ] `eiga-cli --player-version` output
- [ ] Extensions dir used (`--extensions-dir` / config / `EIGA_EXTENSIONS_DIR`)
- [ ] `eiga-cli --list-extensions` shows expected extensions (`moviesda`, `isaidub`, `dubbed`, `yts`)

## 1. Core/runtime

- [ ] `eiga-cli --help` shows global flags and extension commands (no old provider flags).
- [ ] `eiga-cli --list-extensions` works on a clean setup.
- [ ] `eiga-cli --extension-info moviesda` shows manifest/commands.
- [ ] Missing/invalid extensions dir shows clear guidance (no crash/traceback).
- [ ] Invalid extension manifest/API mismatch is reported clearly (can use a temp broken extension).
- [ ] `--play` and default download action both work for at least one resolved extension result.

## 2. moviesda

- [ ] `eiga-cli moviesda -s <known title> -y <year>` search/select/resolve works.
- [ ] `eiga-cli moviesda --latest` lists/releases resolve.
- [ ] Download works (yt-dlp/ffmpeg/browser path as applicable).
- [ ] `--play` hands off to embedded player / expected fallback.

## 3. isaidub

- [ ] `eiga-cli isaidub -s <title> -y <year>` (dubbed default) works.
- [ ] `eiga-cli isaidub --english -s <title> -y <year>` works.
- [ ] `--play` and download both work for one resolved result.

## 4. dubbed

- [ ] `eiga-cli dubbed -s <title>` merges sources and labels results.
- [ ] Selected source resolves to a playable/downloadable media request.
- [ ] Partial source failure still shows other source results (observe or simulate).

## 5. yts

- [ ] `eiga-cli yts -s "<movie>" -y <year>` movie flow works.
- [ ] Series flow: packs vs episodes selection works.
- [ ] Magnet download handoff opens OS torrent handler (no player started).
- [ ] `--play` magnet stream choice works as expected (or fails gracefully to OS handler where designed).
- [ ] Web-stream/watch-only choices work as expected (player/browser fallback, no dead-end when alternatives exist).

## 6. Packaging / install smoke (optional but recommended)

- [ ] Built binary: `dist/eiga-cli --help`, `--player-version`, `--list-extensions`.
- [ ] Bundled shim: `dist/eiga-cli --_yt-dlp --version` (target-appropriate).
- [ ] Linux install script path makes sense for extensions dir (`~/.local/share/eiga-cli/extensions`).
- [ ] Windows install script path makes sense for extensions dir (`%LOCALAPPDATA%\eiga-cli\extensions`).
- [ ] `eiga-cli extensions install <path-or-git-url>` into temp dir works; installed extensions are discoverable.

## Notes

- Use only content/streams you are allowed to access.
- For detailed player/backend/WebView fallback checks, also use [manual-verification.md](manual-verification.md).
