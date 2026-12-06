# -*- mode: python ; coding: utf-8 -*-
"""One-file build for eiga-cli plus the pinned PyPI eiga-player package.

Based on eiga-player.spec: one Python runtime, one executable, no companion
player binary. ``EIGA_PLAYER_WEBVIEW=0`` builds the browser-only variant used on
aarch64 and by local overrides; otherwise the native backend is included when
its build dependencies are present.
"""

import importlib.util
import os
import re
import subprocess
import sys
from importlib.resources import files
from pathlib import Path

from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.hooks.gi import get_gi_typelibs


root = Path(SPECPATH)
is_windows = sys.platform.startswith('win')
webview_flag = os.environ.get('EIGA_PLAYER_WEBVIEW', '').strip().lower()


def _native_webview_buildable() -> bool:
    """True when pywebview and (on Linux) its GTK/WebKit2 backend are usable."""
    if importlib.util.find_spec('webview') is None:
        return False
    if is_windows:
        return True  # WebView2 is part of Windows
    if importlib.util.find_spec('gi') is None:
        return False
    try:
        import gi
        gi.require_version('Gtk', '3.0')
        gi.require_version('Gdk', '3.0')
        try:
            gi.require_version('WebKit2', '4.1')
            gi.require_version('Soup', '3.0')
            return True
        except ValueError:
            gi.require_version('WebKit2', '4.0')
            gi.require_version('Soup', '2.4')
            return True
    except Exception:
        return False


_native_webview = _native_webview_buildable()
if webview_flag == '1':
    if not _native_webview:
        raise SystemExit(
            "EIGA_PLAYER_WEBVIEW=1 but the native webview backend is not buildable "
            "(need pywebview + PyGObject/GTK/WebKit2 typelibs).")
    webview_enabled = True
elif webview_flag == '0':
    webview_enabled = False
else:
    webview_enabled = _native_webview

print(f"[eiga-cli.spec] webview_enabled={webview_enabled} "
      f"(EIGA_PLAYER_WEBVIEW={webview_flag or 'auto'}, buildable={_native_webview})")

if webview_enabled:
    webview_datas, webview_binaries, webview_hidden = collect_all('webview')
else:
    webview_datas, webview_binaries, webview_hidden = [], [], []

# pywebview ships backends for every OS. Keep only the ones this build can use.
all_platforms = {
    'cef', 'cocoa', 'qt', 'gtk', 'edgechromium', 'winforms', 'win32', 'mshtml',
}
if webview_enabled:
    platforms = ({'edgechromium', 'winforms', 'win32', 'mshtml'}
                 if is_windows else {'gtk'})
    unused_platforms = all_platforms - platforms
else:
    platforms = set()
    unused_platforms = all_platforms


def keep_hidden(name):
    if not name.startswith('webview.platforms.'):
        return True
    return name.split('.')[2] in platforms


webview_hidden = [name for name in webview_hidden if keep_hidden(name)]

excludes = ['tkinter', 'unittest', 'test', 'tests', 'pydoc']
excludes += [f'webview.platforms.{name}' for name in sorted(unused_platforms)]

# The player's modules are imported dynamically in places, so list them all.
# eiga_player.__main__ is intentionally omitted: importing it raises SystemExit.
player_modules = [
    'eiga_player',
    'eiga_player.backends',
    'eiga_player.browser',
    'eiga_player.browser_page',
    'eiga_player.cli',
    'eiga_player.detach',
    'eiga_player.main',
    'eiga_player.models',
    'eiga_player.preflight',
    'eiga_player.router',
    'eiga_player.webview_player',
    'eiga_player.torrent',
    'eiga_player.torrent.config',
    'eiga_player.torrent.errors',
    'eiga_player.torrent.reader',
    'eiga_player.torrent.selection',
    'eiga_player.torrent.server',
    'eiga_player.torrent.session',
    'eiga_player.torrent.stream',
]
player_asset = files("eiga_player").joinpath("assets/hls.min.js")

# eiga-player 0.2.4 streams magnets locally through libtorrent. It is a binary
# extension imported lazily inside the player, so collect it explicitly. The
# try/except keeps builds working when no compatible wheel is installed.
try:
    libtorrent_datas, libtorrent_binaries, libtorrent_hidden = collect_all('libtorrent')
except Exception:
    libtorrent_datas, libtorrent_binaries, libtorrent_hidden = [], [], []

hiddenimports = (player_modules + libtorrent_hidden + webview_hidden
                 + [f'webview.platforms.{p}' for p in sorted(platforms)])
if not is_windows and webview_enabled:
    hiddenimports.append('gi')

# PyInstaller has gi hooks for Gtk/Gdk but not for WebKit2 or Soup. Collect only
# their typelib data and dynamic imports; the OS shared libraries stay external.
gi_typelib_datas = []
if not is_windows and webview_enabled:
    for namespace, version in (('WebKit2', '4.1'), ('Soup', '3.0'),
                               ('WebKit2', '4.0'), ('Soup', '2.4')):
        try:
            _, datas, hidden = get_gi_typelibs(namespace, version)
        except Exception:
            continue
        for item in datas:
            if item not in gi_typelib_datas:
                gi_typelib_datas.append(item)
        for name in hidden:
            if name not in hiddenimports:
                hiddenimports.append(name)

a = Analysis(
    ['main.py'],
    pathex=[str(root)],
    binaries=webview_binaries + libtorrent_binaries,
    datas=[(str(player_asset), 'eiga_player/assets')]
           + webview_datas + libtorrent_datas + gi_typelib_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

if not is_windows:
    # Keep only the OpenSSL libraries this Python actually links against.
    needed_ssl_libs = set()
    for dest, src, _ in a.binaries:
        if not Path(str(dest)).name.startswith('_ssl'):
            continue
        try:
            output = subprocess.check_output(
                ['ldd', str(src)], text=True, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            continue
        for line in output.splitlines():
            match = re.match(r'\s*(\S+)\s*=>', line)
            if match:
                lib = Path(match.group(1)).name
                if lib.startswith(('libssl.so', 'libcrypto.so')):
                    needed_ssl_libs.add(lib)
    if not needed_ssl_libs:
        needed_ssl_libs = {
            'libssl.so.3', 'libcrypto.so.3', 'libssl.so.4', 'libcrypto.so.4',
        }

    # GTK/WebKitGTK, ICU and icon themes are OS dependencies already installed
    # for the native window. Shipping them again duplicates tens of MB.
    def keep_data(item):
        dest = str(item[0]).replace('\\', '/')
        if dest.startswith(('share/icons/', 'share/themes/', 'share/locale/')):
            return False
        if dest.startswith('webview/lib/'):  # Windows WebView2 DLL, useless on Linux
            return False
        return True

    def keep_binary(item):
        dest, src, _ = item
        name = str(dest)
        source = str(src).replace('\\', '/')
        if name.startswith('libpython'):
            return True
        # Python's _ssl extension and yt-dlp need these at runtime.
        if name.startswith(('libssl.so', 'libcrypto.so')):
            return name in needed_ssl_libs
        # WebKitGTK's network process gets HTTPS from GIO's GNUTLS module.
        if name.startswith((
            'gio_modules/', 'libgnutls.so', 'libhogweed.so', 'libnettle.so',
            'libp11-kit.so', 'libidn2.so', 'libunistring.so', 'libtasn1.so',
            'libgmp.so',
        )):
            return True
        if '/site-packages/' in source or 'lib-dynload' in source or '/lib/python3.' in source:
            return keep_data((name, src, None))
        return name.startswith('gi/')

    a.binaries = [item for item in a.binaries if keep_binary(item)]
    a.datas = [item for item in a.datas if keep_data(item)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='eiga-cli',
    debug=False,
    bootloader_ignore_signals=False,
    strip=not is_windows,
    # UPX-compressing the Python DLL makes Wine fail to initialize it.
    upx=not is_windows,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
