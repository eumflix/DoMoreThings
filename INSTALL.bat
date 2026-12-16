@echo off
setlocal
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
title Studio MCP - install

call :findpy
if defined PY goto run
echo Python not found. Installing Python 3.12 with winget...
winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
call :findpy
if defined PY goto run
echo.
echo [ERROR] Python could not be installed automatically.
echo Install it from https://www.python.org/downloads/ (check "Add python.exe to PATH") and run INSTALL.bat again.
pause
exit /b 1

:run
"%PY%" install.py
echo.
pause
exit /b 0

:findpy
set PY=
for %%P in ("%LOCALAPPDATA%\Programs\Python\Python313\python.exe" "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" "%LOCALAPPDATA%\Programs\Python\Python310\python.exe") do if not defined PY if exist %%P set "PY=%%~P"
if defined PY exit /b 0
for /f "delims=" %%I in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%I"
if defined PY exit /b 0
for /f "delims=" %%I in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%I"
exit /b 0
