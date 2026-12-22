@echo off
title Tropfen-Updates unterschreiben
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bauen.ps1" unterschrift
echo.
pause
