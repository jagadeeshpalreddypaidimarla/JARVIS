@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
 call Install-and-Start.cmd
 exit /b
)
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app.py" --tray
