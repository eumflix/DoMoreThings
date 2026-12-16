@echo off
cd /d "%~dp0"
rem Open the automation Chrome on screen (first-time login to Flow and Typecast).
py -3 -c "import sys; sys.path.insert(0, '.'); from modules import chrome; print(chrome.start(visible=True))"
pause
