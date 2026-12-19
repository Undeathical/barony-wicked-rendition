@echo off
rem Barony: Wicked Rendition installer. Double-click, or run from a command prompt:
rem   install.bat [-InstallDir C:\Games\BaronyWR] [-Uninstall] [-WhatIf] ...   (see README-windows.txt)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set RC=%ERRORLEVEL%
echo.
if not "%RC%"=="0" echo The installer stopped with an error ^(see above^).
rem Keep the window open when started by double-click (cmd /c), not when run from a prompt.
echo %CMDCMDLINE% | find /i "/c" >nul && pause
exit /b %RC%
