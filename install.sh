#!/usr/bin/env bash

set -e
cd "$(dirname "${BASH_SOURCE[0]}")"

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m'

echo "Building eiga-cli binary..."

# Ensure uv is installed
if ! command -v uv &> /dev/null; then
    echo -e "${RED}Error: 'uv' is required but not installed.${NC}"
    exit 1
fi

# Sync dependencies and build using the merged eiga-cli + eiga-player spec.
# Pass --with-webview on full Linux systems with WebKitGTK/PyGObject installed
# to include the native player window; other targets use the browser fallback.
# Termux has no libtorrent wheel; the player falls back to the OS torrent
# handler there, so skip installing the engine instead of failing the sync.
SYNC_ARGS=()
if [[ -n "${PREFIX:-}" ]] || [[ -d /data/data/com.termux ]]; then
    SYNC_ARGS=(--no-install-package libtorrent)
fi
if [[ "${1:-}" == "--with-webview" ]]; then
    uv sync --extra player-webview "${SYNC_ARGS[@]}"
else
    uv sync "${SYNC_ARGS[@]}"
fi
echo "Running PyInstaller..."
uv run pyinstaller --clean --noconfirm eiga-cli.spec

# Reject a broken binary before it reaches ~/.local/bin.
BIN="dist/eiga-cli"
if [ ! -x "$BIN" ]; then
    echo -e "${RED}Error: PyInstaller did not produce $BIN.${NC}"
    exit 1
fi
case "$(uname -m)" in
    x86_64|amd64) TARGET="linux-x86_64" ;;
    aarch64|arm64) TARGET="linux-aarch64" ;;
    *) TARGET="linux-x86_64" ;;
esac
if [[ -n "${PREFIX:-}" ]] || [[ -d /data/data/com.termux ]]; then
    # Termux has no libtorrent wheel, so the archive guard's libtorrent check
    # does not apply to this source build.
    echo -e "${YELLOW}Skipping archive guard on Termux (no libtorrent wheel).${NC}"
else
    uv run python scripts/check_bundle.py "$BIN" "$TARGET"
fi
"$BIN" --help > /dev/null
"$BIN" --player-version
"$BIN" --_yt-dlp --version

# Define install directory
INSTALL_DIR="$HOME/.local/bin"
mkdir -p "$INSTALL_DIR"

# Move the compiled binary
echo "Installing to $INSTALL_DIR..."
cp dist/eiga-cli "$INSTALL_DIR/eiga-cli"
chmod +x "$INSTALL_DIR/eiga-cli"

# Check PATH
if [[ ":$PATH:" != *":$INSTALL_DIR:"* ]]; then
    echo -e "${RED}Warning: $INSTALL_DIR is not in your PATH.${NC}"
    echo "Add 'export PATH=\"$INSTALL_DIR:\$PATH\"' to your ~/.bashrc or ~/.zshrc"
fi

# Ensure default extensions dir exists (core is source-neutral).
EXT_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/eiga-cli/extensions"
mkdir -p "$EXT_DIR"
echo "Extensions directory: $EXT_DIR"
echo "Install extensions with: eiga-cli extensions install <path-or-git-url>"
echo "Or point config at an existing checkout, or set extensions_dir in ~/.config/eiga-cli/config.json."

echo -e "${GREEN}Installation complete! Run 'eiga-cli --list-extensions' after installing extensions.${NC}"
