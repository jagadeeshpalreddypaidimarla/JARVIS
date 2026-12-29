@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
 echo Run Install-and-Start.cmd first.
 pause
 exit /b 1
)
"%PY%" add_app.py
:end
pause
