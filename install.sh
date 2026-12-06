#!/usr/bin/env bash
# Managed installer for eiga-cli.
# Default: install the latest stable release binary.
# Fallback: --channel source (managed git clone + uv venv) for Termux/macOS/unsupported arch.
set -euo pipefail

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
NC='\033[0m'

REPO="${EIGA_REPO:-HaimiyaKurotsuki/eiga-cli}"
API_BASE="${EIGA_API_BASE:-https://api.github.com}"
RELEASE_BASE="${EIGA_RELEASE_BASE:-https://github.com/${REPO}/releases/download}"

CHANNEL=""
VERSION=""
TAG=""
REF=""
PREFIX=""
BUILD_FROM_SOURCE=0
WITH_WEBVIEW=0
ALLOW_BROWSER_ONLY=0
DRY_RUN=0
NO_PATH_HINT=0
YES=0

usage() {
  cat <<'EOF'
Usage: install.sh [options]

Install or update eiga-cli (managed install).

Channels:
  binary   Download a release binary (default on supported platforms)
  source   Managed git clone + uv venv (Termux/macOS/unsupported arch/contributors)

Options:
  --channel binary|source   Install channel (default: binary)
  --version X.Y.Z           Pin a release version
  --tag vX.Y.Z              Pin a release tag (alias for --version)
  --ref REF                 Git ref for source channel (branch/tag/commit)
  --build-from-source       Maintainer: build PyInstaller binary from this checkout
  --with-webview            Install the Linux native-player extra (source/build)
  --allow-browser-only      --build-from-source only: permit a browser-only build
                            on linux-x86_64 (skips the native-webview bundle guard)
  --prefix DIR              Install under DIR (test/dev). Uses DIR/bin and DIR/data/eiga-cli
  --dry-run                 Resolve and print actions without changing anything
  --no-path-hint            Do not print PATH instructions
  --yes                     Accepted for scripted use (no prompt)
  -h, --help                Show this help

Environment:
  EIGA_REPO, EIGA_RELEASE_BASE, EIGA_API_BASE, EIGA_INSTALL_ROOT, EIGA_BIN_DIR,
  EIGA_NO_SMOKE=1 (skip smoke test)

Examples:
  curl -fsSL https://raw.githubusercontent.com/HaimiyaKurotsuki/eiga-cli/main/install.sh | bash
  bash install.sh --version 0.8.0
  bash install.sh --channel source
  bash install.sh --build-from-source
EOF
}

log() { printf '%b\n' "$*"; }
err() { printf '%b\n' "${RED}error:${NC} $*" >&2; }
warn() { printf '%b\n' "${YELLOW}warning:${NC} $*" >&2; }
die() { err "$*"; exit 1; }

need_cmd() { command -v "$1" >/dev/null 2>&1 || die "required command not found: $1"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --channel) CHANNEL="${2:-}"; shift 2 ;;
    --channel=*) CHANNEL="${1#*=}"; shift ;;
    --version) VERSION="${2:-}"; shift 2 ;;
    --version=*) VERSION="${1#*=}"; shift ;;
    --tag) TAG="${2:-}"; shift 2 ;;
    --tag=*) TAG="${1#*=}"; shift ;;
    --ref) REF="${2:-}"; shift 2 ;;
    --ref=*) REF="${1#*=}"; shift ;;
    --prefix) PREFIX="${2:-}"; shift 2 ;;
    --prefix=*) PREFIX="${1#*=}"; shift ;;
    --build-from-source) BUILD_FROM_SOURCE=1; shift ;;
    --with-webview) WITH_WEBVIEW=1; shift ;;
    --allow-browser-only) ALLOW_BROWSER_ONLY=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --no-path-hint) NO_PATH_HINT=1; shift ;;
    --yes) YES=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1 (use --help)" ;;
  esac
done

if [[ -n "$TAG" && -z "$VERSION" ]]; then VERSION="${TAG#v}"; fi
if [[ -n "$VERSION" ]]; then VERSION="${VERSION#v}"; TAG="v${VERSION}"; fi

uname_s="$(uname -s | tr '[:upper:]' '[:lower:]')"
uname_m="$(uname -m)"
case "$uname_s" in
  linux*) OS="linux" ;;
  darwin*) OS="macos" ;;
  msys*|mingw*|cygwin*) OS="windows" ;;
  *) OS="$uname_s" ;;
esac
case "$uname_m" in
  x86_64|amd64) ARCH="x86_64" ;;
  aarch64|arm64) ARCH="aarch64" ;;
  *) ARCH="$uname_m" ;;
esac

IS_TERMUX=0
if [[ -n "${PREFIX:-}" && "${PREFIX}" == *"com.termux"* ]] || [[ -d /data/data/com.termux/files/usr ]]; then
  IS_TERMUX=1
fi
# Note: do not confuse Android $PREFIX with our --prefix flag; we already consumed --prefix.

if [[ -n "$PREFIX" ]]; then
  ROOT="$PREFIX/data/eiga-cli"
  BIN_DIR="$PREFIX/bin"
else
  ROOT="${EIGA_INSTALL_ROOT:-${XDG_DATA_HOME:-$HOME/.local/share}/eiga-cli}"
  BIN_DIR="${EIGA_BIN_DIR:-$HOME/.local/bin}"
fi
APP_DIR="$ROOT/app"
PAYLOAD="$APP_DIR/eiga-cli"
EXE="$BIN_DIR/eiga-cli"
METADATA="$ROOT/install.json"
BACKUP="$APP_DIR/eiga-cli.old"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/eiga-cli"
CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/eiga-cli"
EXTENSIONS_DIR="$ROOT/extensions"

supports_binary() {
  [[ "$OS" == "linux" || "$OS" == "windows" ]] && [[ "$ARCH" == "x86_64" || "$ARCH" == "aarch64" ]]
}

if [[ -z "$CHANNEL" ]]; then
  if [[ $BUILD_FROM_SOURCE -eq 1 ]]; then
    CHANNEL="binary"
  elif [[ "$OS" == "macos" ]] || [[ $IS_TERMUX -eq 1 ]] || ! supports_binary; then
    CHANNEL="source"
  else
    CHANNEL="binary"
  fi
fi

if [[ "$CHANNEL" != "binary" && "$CHANNEL" != "source" ]]; then
  die "--channel must be 'binary' or 'source'"
fi
if [[ "$CHANNEL" == "binary" ]] && ! supports_binary && [[ $BUILD_FROM_SOURCE -eq 0 ]]; then
  die "no binary release is published for ${OS}/${ARCH}; use --channel source"
fi
if [[ -n "$REF" && "$CHANNEL" != "source" ]]; then
  die "--ref is only supported for --channel source"
fi
if [[ $ALLOW_BROWSER_ONLY -eq 1 && $BUILD_FROM_SOURCE -eq 0 ]]; then
  die "--allow-browser-only is only valid with --build-from-source"
fi
if [[ $ALLOW_BROWSER_ONLY -eq 1 && $WITH_WEBVIEW -eq 1 ]]; then
  die "--allow-browser-only conflicts with --with-webview"
fi

asset_name() {
  local ver="$1"
  local suffix=""
  if [[ "$OS" == "windows" ]]; then suffix=".exe"; fi
  echo "eiga-cli-${ver}-${OS}-${ARCH}${suffix}"
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print $1}'
  else
    die "need sha256sum or shasum to verify downloads"
  fi
}

resolve_latest_stable_tag() {
  need_cmd curl
  local latest_url="https://github.com/${REPO}/releases/latest"
  local location
  location="$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$latest_url" 2>/dev/null || true)"
  if [[ -z "$location" ]]; then
    location="$(curl -sSI "$latest_url" 2>/dev/null | awk -F': ' 'tolower($1)=="location"{print $2}' | tr -d '\r' | tail -n1)"
  fi
  local tag
  tag="$(printf '%s\n' "$location" | sed -n 's#.*/tag/\(v[0-9][0-9.]*\)$#\1#p' | tail -n1)"
  if [[ -z "$tag" ]]; then
    # Fallback to API.
    local json
    json="$(curl -fsSL -H 'Accept: application/vnd.github+json' "${API_BASE}/repos/${REPO}/releases?per_page=30" 2>/dev/null || true)"
    tag="$(printf '%s\n' "$json" | grep -oE '"tag_name"[[:space:]]*:[[:space:]]*"v[0-9]+\.[0-9]+\.[0-9]+"' | head -n1 | sed -E 's/.*"(v[^"]+)"/\1/')"
  fi
  [[ -n "$tag" ]] || die "could not resolve latest stable release tag (set --version X.Y.Z or EIGA_REPO)"
  printf '%s\n' "$tag"
}

write_metadata() {
  local channel="$1" version="$2" tag="$3" ref="$4" commit="$5" app_path="$6" exe_path="$7" prev_json="$8"
  local tmp="${METADATA}.tmp.$$"
  mkdir -p "$(dirname "$METADATA")"
  cat > "$tmp" <<JSON
{
  "schema_version": 1,
  "channel": "$channel",
  "version": "$version",
  "tag": "$tag",
  "commit": "$commit",
  "ref": "$ref",
  "source_url": "https://github.com/${REPO}",
  "app_path": "$app_path",
  "exe_path": "$exe_path",
  "os": "$OS",
  "arch": "$ARCH",
  "managed_by": "install.sh",
  "installed_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "previous": $prev_json
}
JSON
  mv -f "$tmp" "$METADATA"
}

smoke() {
  local bin="$1"
  if [[ "${EIGA_NO_SMOKE:-0}" == "1" ]]; then return 0; fi
  "$bin" --version >/dev/null
}

install_binary_release() {
  need_cmd curl
  local ver="$VERSION" tag="$TAG"
  if [[ -z "$tag" ]]; then
    tag="$(resolve_latest_stable_tag)"
    ver="${tag#v}"
  fi
  local asset url sum_url
  asset="$(asset_name "$ver")"
  url="${RELEASE_BASE}/${tag}/${asset}"
  sum_url="${RELEASE_BASE}/${tag}/SHA256SUMS"

  log "channel:  binary"
  log "release:  ${tag}"
  log "asset:    ${asset}"
  log "target:   ${EXE}"
  if [[ $DRY_RUN -eq 1 ]]; then
    log "dry-run:  would download ${url} and verify against ${sum_url}"
    return 0
  fi

  mkdir -p "$APP_DIR" "$BIN_DIR" "$EXTENSIONS_DIR"
  local tmp="${PAYLOAD}.download.$$"
  local sums_tmp="${APP_DIR}/.SHA256SUMS.$$"
  trap 'rm -f "$tmp" "$sums_tmp"' RETURN
  log "Downloading ${url}"
  curl -fL --retry 3 --retry-delay 1 -o "$tmp" "$url" || die "download failed: $url"
  curl -fL --retry 3 --retry-delay 1 -o "$sums_tmp" "$sum_url" || { rm -f "$tmp"; die "could not download SHA256SUMS: $sum_url"; }

  local expected actual
  expected="$(awk -v n="$asset" '$2==n || $2=="*"n {print $1; exit}' "$sums_tmp")"
  [[ -n "$expected" ]] || { rm -f "$tmp"; die "no checksum entry for $asset in SHA256SUMS"; }
  actual="$(sha256_of "$tmp")"
  if [[ "$actual" != "$expected" ]]; then
    rm -f "$tmp"
    die "checksum mismatch for $asset
  expected: $expected
  actual:   $actual
The current install was not changed."
  fi

  chmod +x "$tmp"
  smoke "$tmp" || { rm -f "$tmp"; die "downloaded binary failed smoke test (--version)"; }

  local prev_json="{}"
  if [[ -f "$PAYLOAD" ]]; then
    rm -f "$BACKUP"
    mv -f "$PAYLOAD" "$BACKUP"
    prev_json="{\"version\":\"\",\"path\":\"$BACKUP\"}"
  fi
  mv -f "$tmp" "$PAYLOAD"
  chmod +x "$PAYLOAD"
  ln -sfn "$PAYLOAD" "$EXE" 2>/dev/null || { rm -f "$EXE"; ln -s "$PAYLOAD" "$EXE"; }

  write_metadata "binary" "$ver" "$tag" "" "" "$PAYLOAD" "$EXE" "$prev_json"
  trap - RETURN
  rm -f "$sums_tmp"

  log "${GREEN}Installed eiga-cli ${ver}${NC}"
  log "exe:        $EXE"
  log "extensions: $EXTENSIONS_DIR"
  print_path_hint
}

install_source() {
  need_cmd git
  local ver="$VERSION" tag="$TAG" ref="$REF"
  if [[ -z "$ref" ]]; then
    if [[ -n "$tag" ]]; then ref="$tag"; else ref="$(resolve_latest_stable_tag)"; tag="$ref"; ver="${ref#v}"; fi
  fi
  if [[ -z "$ver" && "$ref" == v* ]]; then ver="${ref#v}"; tag="$ref"; fi
  if [[ -z "$ver" ]]; then ver="$ref"; fi

  log "channel:  source"
  log "ref:      ${ref}"
  log "target:   ${APP_DIR}"
  if [[ $DRY_RUN -eq 1 ]]; then
    log "dry-run:  would clone/update https://github.com/${REPO}.git and sync dependencies"
    return 0
  fi

  mkdir -p "$ROOT" "$BIN_DIR" "$EXTENSIONS_DIR"
  if [[ -d "$APP_DIR/.git" ]]; then
    git -C "$APP_DIR" fetch --tags --depth 1 origin || git -C "$APP_DIR" fetch origin
    git -C "$APP_DIR" checkout --force "$ref" || {
      git -C "$APP_DIR" fetch origin "$ref" --depth 1 || true
      git -C "$APP_DIR" checkout --force "$ref"
    }
  else
    rm -rf "$APP_DIR"
    if git clone --depth 1 --branch "$ref" "https://github.com/${REPO}.git" "$APP_DIR" 2>/dev/null; then
      :
    else
      git clone "https://github.com/${REPO}.git" "$APP_DIR"
      git -C "$APP_DIR" checkout --force "$ref"
    fi
  fi
  local commit
  commit="$(git -C "$APP_DIR" rev-parse HEAD)"

  if command -v uv >/dev/null 2>&1; then
    local sync_args=(sync --no-dev --project "$APP_DIR")
    if [[ $IS_TERMUX -eq 1 ]]; then sync_args+=(--no-install-package libtorrent); fi
    if [[ $WITH_WEBVIEW -eq 1 ]]; then sync_args+=(--extra player-webview); fi
    uv "${sync_args[@]}"
  else
    warn "uv not found; falling back to python venv + pip (uv is strongly recommended)"
    if [[ $IS_TERMUX -eq 1 ]]; then
      warn "Termux pip fallback cannot skip libtorrent; install uv for a working Termux source install"
    fi
    command -v python3 >/dev/null 2>&1 || die "python3 is required for source installs"
    python3 - "$APP_DIR" <<'PY'
import sys
raise SystemExit(0 if (3,10) <= sys.version_info[:2] < (3,14) else 1)
PY
    [[ $? -eq 0 ]] || die "Python 3.10-3.13 is required (found: $(python3 --version 2>&1))"
    python3 -m venv "$APP_DIR/.venv"
    "$APP_DIR/.venv/bin/pip" install --upgrade pip
    if [[ $WITH_WEBVIEW -eq 1 ]]; then
      "$APP_DIR/.venv/bin/pip" install "${APP_DIR}[player-webview]" \
        || die "pip install with player-webview extra failed; system GTK/WebKit dev packages may be missing"
    else
      "$APP_DIR/.venv/bin/pip" install "$APP_DIR"
    fi
  fi

  mkdir -p "$BIN_DIR"
  cat > "$EXE" <<SH
#!/bin/sh
exec "$APP_DIR/.venv/bin/eiga-cli" "\$@"
SH
  chmod +x "$EXE"

  smoke "$EXE" || die "source install smoke test failed (--version)"
  write_metadata "source" "$ver" "${tag}" "$ref" "$commit" "$APP_DIR" "$EXE" "{}"

  log "${GREEN}Installed eiga-cli ${ver} (source, ${commit:0:12})${NC}"
  log "exe:        $EXE"
  log "app:        $APP_DIR"
  log "extensions: $EXTENSIONS_DIR"
  print_path_hint
}

install_build_from_source() {
  need_cmd uv
  [[ -f "pyproject.toml" && -f "eiga-cli.spec" ]] || die "--build-from-source must be run from the eiga-cli checkout (pyproject.toml not found)"
  local ver
  ver="$(python3 -c "import pathlib,re; t=pathlib.Path('pyproject.toml').read_text(); m=re.search(r'^version\s*=\s*\"([^\"]+)\"',t,re.M); print(m.group(1) if m else '')")"
  [[ -n "$ver" ]] || die "could not read version from pyproject.toml"
  local tag="v${ver}"
  log "channel:  binary (built from local source)"
  log "version:  ${ver}"

  # linux-x86_64 releases must ship the native player window. Local builds get
  # the same requirement unless the maintainer explicitly opts into browser-only.
  local webview_mode="auto"
  if [[ "$OS" == "linux" && "$ARCH" == "x86_64" && $IS_TERMUX -eq 0 ]]; then
    if [[ $ALLOW_BROWSER_ONLY -eq 1 ]]; then webview_mode="0"; else webview_mode="1"; fi
  elif [[ $WITH_WEBVIEW -eq 1 ]]; then
    webview_mode="1"
  elif [[ $ALLOW_BROWSER_ONLY -eq 1 ]]; then
    webview_mode="0"
  fi
  if [[ "$webview_mode" != "auto" ]]; then
    export EIGA_PLAYER_WEBVIEW="$webview_mode"
  fi
  log "webview:  ${webview_mode} (EIGA_PLAYER_WEBVIEW=${EIGA_PLAYER_WEBVIEW:-auto})"
  if [[ $DRY_RUN -eq 1 ]]; then
    log "dry-run:  would run uv sync + pyinstaller and install to $EXE"
    return 0
  fi

  local sync_args=()
  if [[ $IS_TERMUX -eq 1 ]]; then sync_args+=(--no-install-package libtorrent); fi
  if [[ "$webview_mode" == "1" ]]; then sync_args+=(--extra player-webview); fi
  uv sync "${sync_args[@]}"
  uv run pyinstaller --clean --noconfirm eiga-cli.spec

  local bin="dist/eiga-cli"
  [[ -x "$bin" ]] || die "PyInstaller did not produce $bin"
  if [[ $IS_TERMUX -eq 0 && -f scripts/check_bundle.py ]]; then
    local target="${OS}-${ARCH}"
    local check_args=("$bin" "$target")
    if [[ "$webview_mode" == "0" ]]; then check_args+=(--allow-browser-only); fi
    if ! uv run python scripts/check_bundle.py "${check_args[@]}"; then
      die "bundle check failed for ${target}; refusing to install a broken binary. Use --allow-browser-only only for an intentional browser-only local build."
    fi
  fi
  "$bin" --help >/dev/null
  "$bin" --version >/dev/null || "$bin" --player-version >/dev/null

  mkdir -p "$APP_DIR" "$BIN_DIR" "$EXTENSIONS_DIR"
  local prev_json="{}"
  if [[ -f "$PAYLOAD" ]]; then rm -f "$BACKUP"; mv -f "$PAYLOAD" "$BACKUP"; prev_json="{\"version\":\"\",\"path\":\"$BACKUP\"}"; fi
  cp -f "$bin" "$PAYLOAD"
  chmod +x "$PAYLOAD"
  ln -sfn "$PAYLOAD" "$EXE" 2>/dev/null || { rm -f "$EXE"; ln -s "$PAYLOAD" "$EXE"; }

  local commit=""
  if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    commit="$(git rev-parse HEAD 2>/dev/null || true)"
  fi
  write_metadata "binary" "$ver" "$tag" "" "$commit" "$PAYLOAD" "$EXE" "$prev_json"
  log "${GREEN}Installed eiga-cli ${ver} (local build)${NC}"
  log "exe:        $EXE"
  print_path_hint
}

print_path_hint() {
  if [[ $NO_PATH_HINT -eq 1 ]]; then return 0; fi
  case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) warn "$BIN_DIR is not on PATH. Add it, e.g.: export PATH=\"$BIN_DIR:\$PATH\"" ;;
  esac
}

if [[ $BUILD_FROM_SOURCE -eq 1 ]]; then
  install_build_from_source
elif [[ "$CHANNEL" == "source" ]]; then
  install_source
else
  install_binary_release
fi
