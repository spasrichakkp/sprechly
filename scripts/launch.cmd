@echo off
rem Sprechly on native Windows: installs what is missing, starts or restarts Sprechly, opens the browser.
rem Double-click it (or Sprechly.cmd in the project folder), or run: scripts\launch.cmd [-NoBrowser]  (runs scripts\launch.ps1)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1" %*
exit /b %ERRORLEVEL%
