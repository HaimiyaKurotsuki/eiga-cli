"""Offline archive guard for the merged eiga-cli/eiga-player release binaries.

Usage:
    python scripts/check_bundle.py dist/eiga-cli linux-x86_64
    python scripts/check_bundle.py dist/eiga-cli linux-x86_64 --allow-browser-only

The target selects the platform-specific TLS checks. PyInstaller must be
installed; no network access and no target execution is performed here.

``--allow-browser-only`` relaxes only the Linux x86_64 native-webview checks so
local maintainers can intentionally build a browser-only binary. Release builds
must not use it.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PyInstaller.archive.readers import CArchiveReader


PLAYER_MODULES = (
    "eiga_player",
    "eiga_player.backends",
    "eiga_player.browser",
    "eiga_player.browser_page",
    "eiga_player.cli",
    "eiga_player.detach",
    "eiga_player.main",
    "eiga_player.models",
    "eiga_player.preflight",
    "eiga_player.router",
    "eiga_player.webview_player",
    "eiga_player.torrent",
    "eiga_player.torrent.config",
    "eiga_player.torrent.errors",
    "eiga_player.torrent.reader",
    "eiga_player.torrent.selection",
    "eiga_player.torrent.server",
    "eiga_player.torrent.session",
    "eiga_player.torrent.stream",
)

TARGETS = frozenset({
    "linux-x86_64",
    "linux-aarch64",
    "windows-x86_64",
})

# Names are prefixes because shared-library version suffixes vary by distro.
GNUTLS_LIBS = (
    "gio_modules/libgiognutls.so",
    "libgnutls.so",
    "libhogweed.so",
    "libnettle.so",
    "libp11-kit.so",
    "libidn2.so",
    "libunistring.so",
    "libtasn1.so",
    "libgmp.so",
)


def require_prefix(names: set[str], prefix: str, label: str) -> None:
    if not any(name.startswith(prefix) for name in names):
        raise SystemExit(f"Missing bundled {label}: {prefix}*")


def main(argv: list[str]) -> int:
    args = list(argv[1:])
    allow_browser_only = "--allow-browser-only" in args
    args = [arg for arg in args if arg != "--allow-browser-only"]
    if len(args) != 2:
        raise SystemExit("Usage: check_bundle.py ARCHIVE TARGET [--allow-browser-only]")
    path, target = args
    if target not in TARGETS:
        raise SystemExit(f"Unknown target {target!r}; expected one of {sorted(TARGETS)}")
    if not Path(path).is_file():
        raise SystemExit(f"Archive does not exist: {path}")

    archive = CArchiveReader(path)
    names = set(archive.toc)

    if not any(name.endswith("hls.min.js") for name in names):
        raise SystemExit("Missing installed eiga_player/assets/hls.min.js")

    pyz = archive.open_embedded_archive("PYZ.pyz")
    missing_modules = [name for name in PLAYER_MODULES if name not in pyz.toc]
    if missing_modules:
        raise SystemExit(f"Missing installed player modules: {', '.join(missing_modules)}")

    # eiga-player 0.2.4 streams magnets locally with libtorrent.
    require_prefix(names, "libtorrent/", "libtorrent engine")

    if target == "windows-x86_64":
        require_prefix(names, "libssl-3", "OpenSSL library")
        require_prefix(names, "libcrypto-3", "OpenSSL library")
        python_dlls = [name for name in names
                       if name.lower().startswith("python3") and name.lower().endswith(".dll")]
        if not python_dlls:
            raise SystemExit("Missing bundled Python DLL")
        for dll in python_dlls:
            if b"UPX!" in archive.extract(dll)[:4096]:
                raise SystemExit(f"{dll} is UPX-compressed; Wine cannot load it")
    else:
        require_prefix(names, "libssl.so", "OpenSSL library")
        require_prefix(names, "libcrypto.so", "OpenSSL library")
        if target == "linux-x86_64":
            # The x86_64 release binary must include the native webview backend;
            # a browser-only x86_64 build is a packaging regression. Local
            # maintainers can opt into that explicitly with --allow-browser-only.
            if allow_browser_only:
                print("note: --allow-browser-only set; skipping linux-x86_64 webview checks")
            else:
                if "webview.platforms.gtk" not in pyz.toc:
                    raise SystemExit(
                        "Missing bundled webview GTK backend (webview.platforms.gtk); "
                        "linux-x86_64 builds must include the native player window")
                for prefix in GNUTLS_LIBS:
                    require_prefix(names, prefix, "WebKit TLS library")
                require_prefix(names, "gi_typelibs/WebKit2-", "WebKit2 typelib")
                require_prefix(names, "gi_typelibs/Soup-", "Soup typelib")

    print(f"{path}: player asset, modules and {target} TLS checks OK "
          f"({len(names)} archive entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
