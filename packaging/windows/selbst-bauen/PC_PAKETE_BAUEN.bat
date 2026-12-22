@echo off
title Tropfen - Windows-Pakete bauen (MSI + portabel)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0pc_bauen.ps1" %*
echo.
pause
