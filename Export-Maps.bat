@echo off
REM Renders full-world PNG maps (8K and 16K) into the exports folder.
cd /d "%~dp0"
.venv\Scripts\python -m atlas.export %*
pause
