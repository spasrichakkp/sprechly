@echo off
rem Windows: double-click to install what is missing, start (or restart) Sprechly and open the browser.
rem Runs scripts\launch.ps1 (the same as scripts\launch.cmd).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch.ps1" %*
exit /b %ERRORLEVEL%
