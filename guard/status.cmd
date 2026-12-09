@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0guard.ps1" -CheckOnly -NoWait
echo.
pause
