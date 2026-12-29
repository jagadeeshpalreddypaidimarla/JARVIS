@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run Install-and-Start.cmd first.
 pause
 exit /b 1
)
echo Close JARVIS using Quit in the tray before repairing the model.
".venv\Scripts\python.exe" setup_auto.py --models
pause
