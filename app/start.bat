@echo off
rem SongForge app: Suno and Mozart in your browser. Double-click to start.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First start: setting up Python packages...
  where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
  if errorlevel 1 (
    echo Could not create a Python environment. Install Python 3.10 or newer from python.org.
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
  ".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
)
if not exist "web\dist\index.html" (
  where npm >nul 2>nul && (pushd web && call npm install && call npm run build && popd)
)
".venv\Scripts\python.exe" -m songforge_app %*
pause
