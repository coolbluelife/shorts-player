@echo off
REM ============================================
REM  Shorts Player - one-click setup + run
REM  First run: creates venv + installs deps.
REM  After that: just starts the server.
REM ============================================
cd /d "%~dp0"

where uv >nul 2>nul
if %errorlevel%==0 (
    if not exist .venv ( uv venv && uv pip install -r requirements.txt )
    set PY=.venv\Scripts\python.exe
) else (
    if not exist .venv ( python -m venv .venv && .venv\Scripts\python.exe -m pip install -r requirements.txt )
    set PY=.venv\Scripts\python.exe
)

echo.
echo  Shorts Player running at  http://127.0.0.1:8777
echo  Press Ctrl+C to stop.
echo.
start "" http://127.0.0.1:8777
%PY% -m uvicorn server:app --host 127.0.0.1 --port 8777
