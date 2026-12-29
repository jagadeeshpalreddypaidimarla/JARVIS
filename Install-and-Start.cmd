@echo off
setlocal
cd /d "%~dp0"
title JARVIS 6 - setup and repair
echo.
echo  JARVIS 6   /   Automatic background listening
echo.
echo  Close the previous version before continuing. Keep this new folder.
echo  This installs desktop and voice packages from PyPI into .venv,
echo  downloads Whisper base from Hugging Face, and enables local listening.
echo  JARVIS will keep listening for Hey Jarvis when hidden in the tray.
echo  Stop turns off the microphone until you manually resume.
echo  Windows sign-in and Ollama model downloads are separate choices.
echo.
choice /C YN /M "Install and turn on automatic listening"
if errorlevel 2 exit /b 0
if not errorlevel 1 exit /b 1
if exist ".venv\Scripts\python.exe" (
 ".venv\Scripts\python.exe" -c "import sys,struct; sys.exit(sys.version_info[:2] != (3,12) or struct.calcsize('P') != 8)"
 if not errorlevel 1 goto packages
)
py -3.12 -c "import struct,sys;sys.exit(struct.calcsize('P')!=8)" >nul 2>&1
if errorlevel 1 goto alt
py -3.12 -m venv .venv
if errorlevel 1 goto failed
goto packages
:alt
python -c "import struct,sys;sys.exit(sys.version_info[:2]!=(3,12) or struct.calcsize('P')!=8)" >nul 2>&1
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto failed
:packages
set "PY=.venv\Scripts\python.exe"
echo [1/4] Installing the desktop, tray and Windows controls...
"%PY%" -m pip --isolated install --index-url https://pypi.org/simple --prefer-binary -r requirements.txt
if errorlevel 1 goto failed
echo [2/4] Preparing speech recognition...
"%PY%" -m pip --isolated install --index-url https://pypi.org/simple --prefer-binary -r requirements-voice.txt
if errorlevel 1 goto fallback
"%PY%" setup_voice.py
if errorlevel 1 goto fallback
goto test
:fallback
echo Whisper setup was incomplete. JARVIS will try installed Windows Speech.
echo Run Setup-Voice.cmd later to repair offline speech.
:test
echo [3/4] Testing the installation with temporary files...
"%PY%" -m pip check
if errorlevel 1 goto failed
"%PY%" -m unittest discover -s tests
if errorlevel 1 goto failed
echo [4/4] Checking optional AI and Windows sign-in...
choice /C YN /M "Create or repair JARVIS 4 shortcuts on Desktop and Start menu"
if errorlevel 2 goto skiplinks
if errorlevel 1 "%PY%" shortcuts.py
:skiplinks
"%PY%" setup_auto.py
if errorlevel 1 goto failed
call Start.cmd
exit /b
:missing
echo Install Python 3.12 64-bit with the launcher from python.org, then retry.
pause
exit /b 1
:failed
echo Setup did not complete. See the message above. Do not close this window before reading it.
pause
exit /b 1
