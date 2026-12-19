@echo off
rem Tropfen 3.9.7 - Selbsttest fuer "Laufwerke verschluesseln" (nur Testdateien, keine echten Laufwerke).
rem Doppelklick genuegt. Windows fragt nach Administratorrechten (wie BitLocker).
cd /d "%~dp0.."
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -Verb RunAs -FilePath '%~f0'"
  exit /b
)
set PY=py -3
where py >nul 2>&1 || set PY=python
echo Tropfen-Laufwerk-Selbsttest laeuft (2-5 Minuten). Bitte nicht schliessen ...
%PY% -m tropfen laufwerk-selbsttest "%USERPROFILE%\Desktop\Tropfen-Laufwerk-Selbsttest"
echo.
echo Fertig. Protokoll: %USERPROFILE%\Desktop\Tropfen-Laufwerk-Selbsttest\selbsttest-protokoll.txt
pause
