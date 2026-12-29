@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run Setup.cmd first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip check
".venv\Scripts\python.exe" check_windows.py
".venv\Scripts\python.exe" -m unittest discover -s tests -v
pause
