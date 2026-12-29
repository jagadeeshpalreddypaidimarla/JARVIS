@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run Install-and-Start.cmd first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" shortcuts.py
pause
