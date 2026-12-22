@echo off
title Tropfen-APK bauen
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bauen.ps1" %*
echo.
pause
