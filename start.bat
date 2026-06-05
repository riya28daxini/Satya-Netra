@echo off
setlocal

cd /d "%~dp0"

echo =========================================
echo Gov Fraud Detection - Quick Start
echo =========================================

if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Creating virtual environment...
  python -m venv .venv
)

set "PY=.venv\Scripts\python.exe"

echo [2/4] Installing/updating dependencies...
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Failed to install dependencies.
  pause
  exit /b 1
)

echo [3/4] Starting backend on http://127.0.0.1:8001 ...
start "Gov Fraud Backend" cmd /k ""%PY%" -m uvicorn app.api:app --reload --port 8001"

echo [4/4] Starting frontend on http://127.0.0.1:5501 ...
start "Gov Fraud Frontend" cmd /k "cd /d "%~dp0frontend" && "..\.venv\Scripts\python.exe" -m http.server 5501"

timeout /t 2 >nul
start "" "http://127.0.0.1:5501"

echo.
echo App launch complete.
echo Backend docs: http://127.0.0.1:8001/docs
echo Frontend:     http://127.0.0.1:5501
echo.
pause
