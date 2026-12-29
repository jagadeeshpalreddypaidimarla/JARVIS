@echo off
setlocal
cd /d "%~dp0"
title JARVIS - Voice setup
if not exist ".venv\Scripts\python.exe" goto missing
echo This installs speech packages from PyPI and downloads Whisper base from Hugging Face.
echo It does not start the microphone.
choice /C YN /M "Install offline voice recognition"
if errorlevel 2 exit /b 0
if not errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pip --isolated install --index-url https://pypi.org/simple --prefer-binary -r requirements-voice.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto failed
".venv\Scripts\python.exe" setup_voice.py
if errorlevel 1 goto failed
pause
exit /b 0
:missing
echo Run Setup.cmd first.
pause
exit /b 1
:failed
echo Voice setup failed. Check network, available space and the Visual C++ x64 runtime.
pause
exit /b 1
