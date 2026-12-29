@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Install JARVIS first.
 pause
 exit /b 1
)
choice /C YN /M "Install optional PowerPoint support from PyPI in this JARVIS folder"
if errorlevel 2 exit /b
".venv\Scripts\python.exe" -m pip --isolated install --index-url https://pypi.org/simple "python-pptx>=1.0.2,<2"
if errorlevel 1 goto end
".venv\Scripts\python.exe" -m pip check
:end
pause
