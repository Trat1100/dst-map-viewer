@echo off
REM Re-reads the newest saved snapshot of the configured world and re-indexes it.
REM Your save files are only read (a copy is parsed). Custom markers are kept.
REM Map tiles are only re-rendered when the terrain changed. Add --force to always re-render.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Run Start-Map-Viewer.bat once first. & pause & exit /b 1)
.venv\Scripts\python -m atlas.build %*
echo.
echo If the map viewer is open in your browser it picks up the new data automatically.
pause
