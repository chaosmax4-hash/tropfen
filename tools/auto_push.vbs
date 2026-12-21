' Startet auto_push.ps1 unsichtbar (ohne aufblitzendes Fenster) - fuer die Windows-Aufgabe "Tropfen Auto-Push".
Set sh = CreateObject("WScript.Shell")
p = Replace(WScript.ScriptFullName, "auto_push.vbs", "auto_push.ps1")
sh.Run "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File """ & p & """", 0, False
