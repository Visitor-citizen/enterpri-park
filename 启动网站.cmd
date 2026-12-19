@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\12-start-all.ps1"
if errorlevel 1 (
  echo.
  echo Startup failed. See runtime\logs for details.
  pause
  exit /b 1
)
start "" "http://127.0.0.1:8081"
endlocal
