@echo off
title Tropfen - alle Pakete bauen
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0alles_bauen.ps1" %*
echo.
pause
