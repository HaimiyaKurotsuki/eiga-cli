#!/usr/bin/env bash

set -e
cd "$(dirname "${BASH_SOURCE[0]}")"

GREEN='\033[0;32m'
RED='\033[0;31m'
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

echo -e "${GREEN}Installation complete! You can now run 'eiga-cli'.${NC}"
