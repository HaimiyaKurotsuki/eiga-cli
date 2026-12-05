> Historical console transcripts from the pre-extension CLI (old `--tamil`,
> `--english` and `--yts` flags). Current commands are extension subcommands;
> see [docs/manual-verification.md](docs/manual-verification.md).
> The stream picker labels were also later renamed: "Download (magnet)" →
> "Magnet stream" and "Watch in browser" → "Web stream". Older prompts below
> show the previous wording.

 uv run main.py --yts --search "angel"
? Select a movie or series: [YTS] Angel (1999) · TV series
? This is a series. What do you want? Individual episodes
? Choose an episode: S01E01 · City Of [watch only]
This opens a stream page in the player, not a torrent download.
[eiga-player] Embed/stream page: starting the player window.
[eiga-player] Webview player closed. //WORKS

uv run main.py --yts --search "boys"
? Select a movie or series: [YTS] The Boys (2019) · TV series
? This is a series. What do you want? Individual episodes
? Choose an episode: S00E01 · Starlight: WISH [watch only]
This opens a stream page in the player, not a torrent download.
[eiga-player] Embed/stream page: starting the player window.
[eiga-player] Webview player closed. //WORKS

uv run main.py --yts --search "chain"
? Select a movie or series: [YTS] Chainsmoker Cat (2026) · TV series
? This is a series. What do you want? Individual episodes
? Choose an episode: S00E01 · Episode 1 [watch only]
This opens a stream page in the player, not a torrent download.
[eiga-player] Embed/stream page: starting the player window.
[eiga-player] Webview player closed.//works

 uv run main.py --yts --search 'd' -y 2026
? Select a movie or series: [YTS] Honey (2026) · TV series
? This is a series. What do you want? Individual episodes
? Choose an episode: S01E05 · Episode 5 [watch only]
This opens a stream page in the player, not a torrent download.
[eiga-player] Embed/stream page: starting the player window.
[eiga-player] Webview player closed. // failed: opens and shows entire website instead of only player ,also ads showing up
//FIXED

uv run main.py --yts --search "blue box"
? Select a movie or series: [YTS] Blue Box (2024) · TV series
? This is a series. What do you want? Individual episodes
? Choose an episode: S01E01 · Chinatsu Senpai [file]
? Download the file or watch in the browser? Watch in browser
This opens a stream page in the player, not a torrent download.
[eiga-player] Embed/stream page: starting the player window.
[eiga-player] Webview player closed.//works

uv run main.py --yts --search "torn apart"
? Select a movie or series: [YTS] Torn Apart (2026) · TV series
? This is a series. What do you want? Individual episodes
? Choose an episode: S01E01 · Episode 1 [watch only]
This opens a stream page in the player, not a torrent download.
[eiga-player] Embed/stream page: starting the player window.
[eiga-player] Webview player closed. // failed: shows media not found.
// after fixed: its very hard to try one by one server, because I tried more than 6 servers , all are failed.

uv run main.py --yts --search "spiderman"
? Select a movie or series: [YTS] Spider-Man (1994) · TV series
? This is a series. What do you want? Individual episodes
? Choose an episode: S01E01 · Night of the Lizard [file]
? Download the file or watch in the browser? Watch in browser
This opens a stream page in the player, not a torrent download.
[eiga-player] Embed/stream page: starting the player window.
[eiga-player] Webview player closed.
󰪢 18s 󰉋 → .../eiga-cli 󰜥 󰘬 main
    ERROR: WebKit encountered an internal error. This is a WebKit bug.
/usr/src/debug/webkit2gtk-4.1/webkitgtk-2.54.3/Source/WebKit/WebProcess/Network/WebLoaderStrategy.cpp(679) : void WebKit::WebLoaderStrategy::internallyFailedLoadTimerFired()
ERROR: WebKit encountered an internal error. This is a WebKit bug.
/usr/src/debug/webkit2gtk-4.1/webkitgtk-2.54.3/Source/WebKit/WebProcess/Network/WebLoaderStrategy.cpp(679) : void WebKit::WebLoaderStrategy::internallyFailedLoadTimerFired().

 uv run main.py --yts --search "substitute"
? Select a movie or series: [YTS] The Substitute (2026) · TV series
? This is a series. What do you want? Individual episodes
? Choose an episode: S01E01 · Episode 1 [file]
? Download the file or watch in the browser? Watch in browser
This opens a stream page in the player, not a torrent download.
[eiga-player] Embed/stream page: starting the player window.
[eiga-player] Webview player closed. //failed: media not found.
