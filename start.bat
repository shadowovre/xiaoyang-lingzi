@echo off
cd /d %~dp0
if not exist .env copy .env.example .env >nul
set "PY="
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import fastapi, uvicorn" >nul 2>nul
  if not errorlevel 1 set "PY=.venv\Scripts\python.exe"
)
if not defined PY (
  python -c "import fastapi, uvicorn" >nul 2>nul
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  echo Python dependencies not found.
  echo Please install Python 3.10+ and run: pip install -r requirements.txt
  pause
  exit /b 1
)
echo Starting server: http://127.0.0.1:8000
echo Keep this window open while using the page.
"%PY%" run.py
pause
