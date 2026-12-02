@echo off
chcp 65001 >nul
title Tropfen fuer Vencord
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0vencord_installieren.ps1"
pause
