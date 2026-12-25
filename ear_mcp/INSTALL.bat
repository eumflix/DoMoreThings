@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "UV_PYTHON_INSTALL_DIR=%~dp0python"
set "UV_CACHE_DIR=%~dp0.cache"
set UV_LINK_MODE=copy
set UV_NATIVE_TLS=1
set PYTHONUTF8=1
echo [1/4] Python 3.12 (this folder only)...
if not exist ".venv\Scripts\python.exe" "bin\uv.exe" venv --python 3.12 --python-preference only-managed .venv || goto fail
echo [2/4] Packages...
"bin\uv.exe" pip install --python ".venv\Scripts\python.exe" --only-binary :all: -r requirements.txt || goto fail
".venv\Scripts\python.exe" setup_ear.py %* || goto fail
rmdir /s /q ".cache" 2>nul
if not defined EAR_NOPAUSE pause
exit /b 0
:fail
echo.
echo INSTALL FAILED. Show this window to Claude.
if not defined EAR_NOPAUSE pause
exit /b 1
