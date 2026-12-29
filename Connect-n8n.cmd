@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Open this file inside the installed JARVIS folder.
) else (
 ".venv\Scripts\python.exe" connect_n8n.py
)
pause
