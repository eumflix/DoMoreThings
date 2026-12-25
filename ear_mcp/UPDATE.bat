@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "UV_CACHE_DIR=%~dp0.cache"
set UV_LINK_MODE=copy
set UV_NATIVE_TLS=1
echo Updating the YouTube part...
"bin\uv.exe" pip install --python ".venv\Scripts\python.exe" --only-binary :all: --upgrade "yt-dlp[default]" || goto fail
rmdir /s /q ".cache" 2>nul
echo DONE. Restart the Claude app.
if not defined EAR_NOPAUSE pause
exit /b 0
:fail
echo UPDATE FAILED. Close the Claude app and try again.
if not defined EAR_NOPAUSE pause
exit /b 1
