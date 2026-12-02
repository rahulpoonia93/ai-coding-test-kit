#!/usr/bin/env sh
cd "$(dirname "$0")/api"
PY=python3; [ -x ../.venv/bin/python ] && PY=../.venv/bin/python
echo "Product API on http://localhost:8000 (Ctrl+C to stop)"
exec $PY -m uvicorn main:app --port 8000 --log-level warning
