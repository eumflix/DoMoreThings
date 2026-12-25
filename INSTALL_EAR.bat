@echo off
setlocal
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
title Ear MCP - install
set PY=
for /f "delims=" %%I in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%I"
if not defined PY for /f "delims=" %%I in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%I"
if not defined PY (echo Python not found. Run INSTALL.bat first. & pause & exit /b 1)
"%PY%" install_ear.py
echo.
pause
