#!/usr/bin/env bash
# Managed uninstaller for eiga-cli.
set -euo pipefail

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m'

PURGE=0
DRY_RUN=0
YES=0
PREFIX=""

usage() {
  cat <<'EOF'
Usage: uninstall.sh [--purge] [--yes] [--dry-run] [--prefix DIR]

Removes a managed eiga-cli install (binary/shim + app payload + metadata).
By default keeps config, cache, and extensions.

Options:
  --purge      Also remove config, cache, and extensions
  --yes        Accepted for scripted use (no prompt)
  --dry-run    Show what would be removed
  --prefix DIR Use DIR/data/eiga-cli and DIR/bin (matches install.sh --prefix)
  -h, --help   Show this help
EOF
}

err() { printf '%b\n' "${RED}error:${NC} $*" >&2; }
warn() { printf '%b\n' "${YELLOW}warning:${NC} $*" >&2; }
log() { printf '%b\n' "$*"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --purge) PURGE=1; shift ;;
    --yes) YES=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --prefix) PREFIX="${2:-}"; shift 2 ;;
    --prefix=*) PREFIX="${1#*=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) err "unknown argument: $1"; exit 2 ;;
  esac
done

if [[ -n "$PREFIX" ]]; then
  ROOT="$PREFIX/data/eiga-cli"
  BIN_DIR="$PREFIX/bin"
else
  ROOT="${EIGA_INSTALL_ROOT:-${XDG_DATA_HOME:-$HOME/.local/share}/eiga-cli}"
  BIN_DIR="${EIGA_BIN_DIR:-$HOME/.local/bin}"
fi
APP_DIR="$ROOT/app"
EXE="$BIN_DIR/eiga-cli"
METADATA="$ROOT/install.json"
BACKUP="$APP_DIR/eiga-cli.old"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/eiga-cli"
CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/eiga-cli"
EXTENSIONS_DIR="$ROOT/extensions"

remove_path() {
  local p="$1"
  if [[ -e "$p" || -L "$p" ]]; then
    log "remove $p"
    if [[ $DRY_RUN -eq 0 ]]; then
      rm -rf -- "$p"
    fi
  fi
}

if [[ ! -f "$METADATA" && ! -e "$EXE" && ! -d "$APP_DIR" ]]; then
  warn "No managed install metadata found at $METADATA."
  warn "If this was a legacy/manual install, removing $EXE only."
fi

remove_path "$EXE"
remove_path "$BACKUP"
remove_path "$APP_DIR"
remove_path "$METADATA"
remove_path "$ROOT/.update.lock"

# Clean legacy direct binary in bin dir (same path as EXE) is already handled.

if [[ $PURGE -eq 1 ]]; then
  remove_path "$CONFIG_DIR"
  remove_path "$CACHE_DIR"
  remove_path "$EXTENSIONS_DIR"
  remove_path "$ROOT"
else
  log "kept: $CONFIG_DIR"
  log "kept: $CACHE_DIR"
  log "kept: $EXTENSIONS_DIR"
fi

if [[ $DRY_RUN -eq 0 && -d "$ROOT" ]]; then
  rmdir "$ROOT" 2>/dev/null || true
fi

log "${GREEN}eiga-cli uninstall complete.${NC}"
if [[ $PURGE -eq 0 ]]; then
  log "Reinstall later with install.sh; your config/extensions will be reused."
fi
