@echo off
setlocal
cd /d "%~dp0"
py -3.12 -c "import tkinter" >nul 2>&1
if errorlevel 1 goto other
py -3.12 update_v4.py
goto done
:other
python update_v4.py
:done
pause
