@echo off
setlocal
title JARVIS - Check Microsoft Store
echo This uses WinGet to search Microsoft's Store for Calculator.
echo You may be asked to review source terms or share your region.
echo No app will be installed. You can decline or close this window.
choice /C YN /M "Run the search"
if errorlevel 2 exit /b
if not exist "%LOCALAPPDATA%\Microsoft\WindowsApps\winget.exe" (
 echo WinGet is unavailable. Check App Installer in Microsoft Store.
 pause
 exit /b 1
)
"%LOCALAPPDATA%\Microsoft\WindowsApps\winget.exe" search --query Calculator --source msstore
if errorlevel 1 (
 echo Search did not complete. Check the Store or use the manual Store search.
) else (
 echo Search completed. You can now try the JARVIS Store commands.
)
pause
