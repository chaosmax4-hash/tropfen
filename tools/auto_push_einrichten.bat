@echo off
rem Einmal doppelklicken: richtet die Windows-Aufgabe "Tropfen Auto-Push" ein (alle 15 Minuten, nur dieser
rem Benutzer, ohne Adminrechte). Sie schiebt gepruefte Staende der 6-Stunden-Aufgabe zu GitHub - auch nachts.
setlocal
set "VBS=%~dp0auto_push.vbs"
schtasks /Create /F /SC MINUTE /MO 15 /TN "Tropfen Auto-Push" /TR "wscript.exe //B \"%VBS%\"" >nul
if errorlevel 1 ( echo Einrichten fehlgeschlagen. & pause & exit /b 1 )
echo Aufgabe "Tropfen Auto-Push" ist eingerichtet.
echo Einmal pruefen, ob GitHub die Anmeldung kennt (beim ersten Mal kann ein Anmeldefenster kommen):
"C:\Program Files\Git\cmd\git.exe" -C "%~dp0.." push --dry-run origin main
echo Fertig. Dieses Fenster kann zu.
pause
