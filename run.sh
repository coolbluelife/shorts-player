#!/bin/bash
# Shorts Player - one-click setup + run (macOS / Linux / git-bash)
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv && uv pip install -r requirements.txt
  else
    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt 2>/dev/null || .venv/Scripts/python.exe -m pip install -r requirements.txt
  fi
fi

PY=.venv/bin/python
[ -f .venv/Scripts/python.exe ] && PY=.venv/Scripts/python.exe

echo "⚡ Shorts Player → http://127.0.0.1:8777"
( command -v start >/dev/null && start http://127.0.0.1:8777 || command -v open >/dev/null && open http://127.0.0.1:8777 || command -v xdg-open >/dev/null && xdg-open http://127.0.0.1:8777 ) 2>/dev/null &
exec "$PY" -m uvicorn server:app --host 127.0.0.1 --port 8777
