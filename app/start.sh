#!/usr/bin/env sh
# SongForge app: Suno and Mozart in your browser.
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install --quiet -r requirements.txt
fi
if [ ! -f web/dist/index.html ] && command -v npm >/dev/null; then
  (cd web && npm install && npm run build)
fi
exec .venv/bin/python -m songforge_app "$@"
