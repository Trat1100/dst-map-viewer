#!/usr/bin/env sh
# DST Map Viewer for Linux / macOS:  sh start.sh
# The first run sets everything up by itself. Your saves are only read; the site listens on 127.0.0.1 only.
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "=== DST Map Viewer - first-time setup (only once) ==="
  PY=$(command -v python3 || command -v python || true)
  if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "Python 3.10+ is needed: install it with your package manager (or https://www.python.org/downloads/) and run this again."
    exit 1
  fi
  "$PY" -m venv .venv
fi
if ! cmp -s requirements.txt .venv/requirements.installed; then
  echo "Installing packages..."
  .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
  cp requirements.txt .venv/requirements.installed
fi
.venv/bin/python -m atlas.setup
exec .venv/bin/python -m atlas
