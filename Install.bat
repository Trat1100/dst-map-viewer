@echo off
REM One-time setup: Python virtual environment, Python packages, web app build, first import.
cd /d "%~dp0"
echo === DST Map Viewer setup ===
where python >nul 2>nul || (echo Python 3.10+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
if not exist .venv\Scripts\python.exe (
  echo Creating Python environment...
  python -m venv .venv || (pause & exit /b 1)
)
.venv\Scripts\python -m pip install -q --upgrade pip
.venv\Scripts\python -m pip install -q -r requirements.txt || (pause & exit /b 1)
where npm >nul 2>nul
if %errorlevel%==0 (
  if not exist web\dist\index.html (
    echo Building web app...
    pushd web & call npm install --no-audit --no-fund & call npm run build & popd
  )
) else (
  if not exist web\dist\index.html echo Node.js is needed once to build the web app: https://nodejs.org/
)
if not exist config.json copy config.example.json config.json >nul
if not exist data\gamedb.json (
  echo Extracting game assets ^(read-only^)...
  .venv\Scripts\python -m atlas.gamedata || (pause & exit /b 1)
)
echo Importing world...
.venv\Scripts\python -m atlas.build || (pause & exit /b 1)
echo.
echo Setup complete. Run Start-Atlas.bat to open the map viewer.
pause
