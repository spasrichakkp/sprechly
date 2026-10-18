@echo off
rem Sprechly on native Windows: installs uv, Python 3.12, every package, .env and the admin account.
rem Double-click it, or run: scripts\setup.cmd [-WithNode] [-NoPrompt]   (runs scripts\setup.ps1)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" %*
exit /b %ERRORLEVEL%
