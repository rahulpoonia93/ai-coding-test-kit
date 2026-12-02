@echo off
cd /d "%~dp0api"
if exist "..\.venv\Scripts\python.exe" (set PY=..\.venv\Scripts\python.exe) else (set PY=python)
echo Product API on http://localhost:8000  (close this window to stop)
%PY% -m uvicorn main:app --port 8000 --log-level warning
