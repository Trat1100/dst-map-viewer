@echo off
REM Starts the local DST Map Viewer server and opens it in your browser.
REM The site listens on 127.0.0.1 only (not reachable from other computers).
cd /d "%~dp0"
title DST Map Viewer
if not exist .venv\Scripts\python.exe (
  echo First run: installing...
  call Install.bat || exit /b 1
)
if not exist data\current_db.txt (
  echo No world imported yet - importing now...
  .venv\Scripts\python -m atlas.build || (pause & exit /b 1)
)
echo Starting DST Map Viewer at http://localhost:8765  (close this window to stop)
.venv\Scripts\python -m atlas
pause
