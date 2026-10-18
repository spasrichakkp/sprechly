@echo off
rem Sprechly on native Windows: scripts\sprechly-admin.cmd [arguments]  (runs scripts\sprechly-admin.ps1)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0sprechly-admin.ps1" %*
exit /b %ERRORLEVEL%
