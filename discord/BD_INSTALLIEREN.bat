@echo off
chcp 65001 >nul
title Tropfen fuer BetterDiscord
set "BD=%APPDATA%\BetterDiscord\plugins"
if not exist "%BD%" (
  echo BetterDiscord ist nicht installiert - der Ordner %BD% fehlt.
  echo Erst BetterDiscord installieren: https://betterdiscord.app
  echo Danach diese Datei nochmal starten.
  pause
  exit /b 1
)
copy /Y "%~dp0Tropfen.plugin.js" "%BD%\Tropfen.plugin.js" >nul
if errorlevel 1 (
  echo Kopieren fehlgeschlagen.
  pause
  exit /b 1
)
echo.
echo Fertig: Tropfen.plugin.js liegt in %BD%
echo In Discord: Einstellungen - Plugins - "Tropfen" einschalten.
echo Danach in jedem Chat links neben GIF/Emoji: Schloss-Knopf.
echo   Klick = Verschluesseln an/aus, Rechtsklick = Schluesselbunde und Einstellungen.
echo.
pause
