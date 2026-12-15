@echo off
REM DST Map Viewer - double-click to start. The first run sets everything up by itself.
REM The site listens on 127.0.0.1 only (not reachable from other computers). Your saves are only read.
setlocal
cd /d "%~dp0"
title DST Map Viewer
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto deps

echo.
echo  === DST Map Viewer - first-time setup (only once, 1-3 minutes) ===
echo.
call :findpython
if not defined SYSPY (
  where winget >nul 2>nul
  if not errorlevel 1 (
    echo  Python 3.10+ is needed. Installing Python 3.12 for your user account...
    winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
    call :findpython
  )
)
if not defined SYSPY (
  echo  Python could not be installed automatically.
  echo  Please install it from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^),
  echo  then double-click this file again.
  start "" https://www.python.org/downloads/
  pause
  exit /b 1
)
echo  Creating a private Python environment in this folder...
"%SYSPY%" -m venv .venv || goto fail

:deps
fc /b requirements.txt .venv\requirements.installed >nul 2>nul
if errorlevel 1 (
  echo  Installing packages...
  "%PY%" -m pip install -q --disable-pip-version-check -r requirements.txt || goto fail
  copy /y requirements.txt .venv\requirements.installed >nul
)
"%PY%" -m atlas.setup || goto fail
echo.
echo  DST Map Viewer is running - your browser opens by itself. Close this window to stop it.
"%PY%" -m atlas %*
pause
exit /b 0

:fail
echo.
echo  Setup did not finish - see the message above. Run this file again after fixing it.
pause
exit /b 1

:findpython
set "SYSPY="
for %%P in (py python python3) do (
  if not defined SYSPY (
    %%P -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && for /f "delims=" %%X in ('%%P -c "import sys; print(sys.executable)"') do set "SYSPY=%%X"
  )
)
if not defined SYSPY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "SYSPY=%%D\python.exe"
exit /b 0
