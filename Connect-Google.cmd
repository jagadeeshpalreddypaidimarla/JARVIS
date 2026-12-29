@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
 echo Run Install-and-Start.cmd first.
 pause
 exit /b 1
)
echo Read GOOGLE-SETUP.txt before connecting a Google account.
choice /C YN /M "Install optional Google Python dependencies from PyPI and start Google setup"
if errorlevel 2 exit /b
"%PY%" -m pip --isolated install --index-url https://pypi.org/simple "google-auth-oauthlib>=1.2,<2" "requests>=2.32,<3"
if errorlevel 1 goto end
"%PY%" connect.py
:end
pause
