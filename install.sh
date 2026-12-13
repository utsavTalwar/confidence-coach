#!/usr/bin/env bash
# Confidence Coach setup for macOS and Linux.
#
#   ./install.sh                 install (or update) and start the app
#   ./install.sh --no-run        install (or update) only
#   ./install.sh --port 9000     any other options are passed to confidence-coach
#
# Or without cloning:
#   curl -fsSL https://raw.githubusercontent.com/utsavTalwar/confidence-coach/main/install.sh | bash
#
# It finds Python 3.10 or newer, installs Confidence Coach into its own folder
# (~/.confidence-coach-app), adds a `confidence-coach` command to ~/.local/bin,
# and starts it. Nothing is installed system-wide.

set -euo pipefail

REPO_URL="https://github.com/utsavTalwar/confidence-coach.git"
APP_DIR="${CONFIDENCE_COACH_HOME:-$HOME/.confidence-coach-app}"
BIN_DIR="${CONFIDENCE_COACH_BIN:-$HOME/.local/bin}"

say()  { printf '\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\033[31mError:\033[0m %s\n' "$*" >&2; exit 1; }

RUN=1
ARGS=()
for a in "$@"; do
  if [ "$a" = "--no-run" ]; then RUN=0; else ARGS+=("$a"); fi
done

# --- 1. Python 3.10 or newer ---------------------------------------------------
python_ok() { "$1" -c 'import sys, venv; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; }

PY=""
for c in python3.12 python3.13 python3.11 python3.14 python3.10 \
         /opt/homebrew/bin/python3 /usr/local/bin/python3 \
         /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
         python3 python; do
  if command -v "$c" >/dev/null 2>&1 && python_ok "$c"; then PY="$(command -v "$c")"; break; fi
done

if [ -z "$PY" ]; then
  found="$(python3 --version 2>/dev/null || echo "no python3")"
  msg="Confidence Coach needs Python 3.10 or newer (found: $found)."
  if [ "$(uname)" = "Darwin" ]; then
    if command -v brew >/dev/null 2>&1; then msg="$msg Install it with: brew install python"
    else msg="$msg Download it from https://www.python.org/downloads/"; fi
  else
    msg="$msg Install python3 (3.10+) and python3-venv with your package manager."
  fi
  fail "$msg Then run this script again."
fi
say "Using $("$PY" --version) at $PY"

# --- 2. Where to install from --------------------------------------------------
# Run from a clone: install that copy. Otherwise install from GitHub.
SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi
if [ -n "$SCRIPT_DIR" ] && grep -q '^name = "confidence-coach"' "$SCRIPT_DIR/pyproject.toml" 2>/dev/null; then
  SOURCE="$SCRIPT_DIR"
  say "Installing from this folder: $SOURCE"
else
  command -v git >/dev/null 2>&1 && git --version >/dev/null 2>&1 \
    || fail "Git is needed to download Confidence Coach. Install it from https://git-scm.com/downloads (on a Mac: xcode-select --install), then run this script again."
  SOURCE="git+$REPO_URL"
  say "Installing from $REPO_URL"
fi

# --- 3. Its own virtual environment ---------------------------------------------
if [ -x "$APP_DIR/bin/python" ] && python_ok "$APP_DIR/bin/python"; then
  say "Updating the existing install in $APP_DIR"
else
  rm -rf "$APP_DIR"
  say "Creating $APP_DIR"
  "$PY" -m venv "$APP_DIR" || fail "Couldn't create a virtual environment. On Debian or Ubuntu, install python3-venv first."
fi
"$APP_DIR/bin/python" -m pip install --quiet --disable-pip-version-check --upgrade pip
say "Installing Confidence Coach and its dependencies (a few minutes the first time)…"
"$APP_DIR/bin/python" -m pip install --quiet --disable-pip-version-check --upgrade "$SOURCE"

# --- 4. A `confidence-coach` command ---------------------------------------------
mkdir -p "$BIN_DIR"
ln -sf "$APP_DIR/bin/confidence-coach" "$BIN_DIR/confidence-coach"
VERSION="$("$APP_DIR/bin/confidence-coach" --version)"
say "Installed $VERSION"

case ":$PATH:" in
  *":$BIN_DIR:"*) say "Start it any time with: confidence-coach" ;;
  *) say "Start it any time with: $BIN_DIR/confidence-coach"
     echo "  (Add $BIN_DIR to your PATH to type just 'confidence-coach'.)" ;;
esac
echo "  To uninstall: rm -rf \"$APP_DIR\" \"$BIN_DIR/confidence-coach\" ~/.confidence-coach"

# --- 5. Start it -----------------------------------------------------------------
if [ "$RUN" = 1 ]; then
  say "Starting Confidence Coach. Press Ctrl+C to stop."
  exec "$APP_DIR/bin/confidence-coach" ${ARGS[@]+"${ARGS[@]}"}
fi
