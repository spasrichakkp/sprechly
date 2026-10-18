@echo off
rem Sprechly on native Windows: scripts\start-mira.cmd [arguments]  (runs scripts\start-mira.ps1)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-mira.ps1" %*
exit /b %ERRORLEVEL%
