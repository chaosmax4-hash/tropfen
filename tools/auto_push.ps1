# Tropfen Auto-Push (3.9.7): schiebt main zu GitHub, wenn die 6-Stunden-Aufgabe einen GEPRUEFTEN Stand freigegeben hat
# (Datei Desktop\Tropfen-GitHub\push-auftrag.txt mit der Commit-Kennung). Laeuft alle 15 Minuten unsichtbar als
# Windows-Aufgabe "Tropfen Auto-Push" (nur dieser Benutzer, ohne Adminrechte) - auch nachts, solange der PC an ist.
# Eingerichtet mit tools\auto_push_einrichten.bat. Protokoll: Desktop\Tropfen-GitHub\push-protokoll.txt
$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent $PSScriptRoot
$ordner = Join-Path $env:USERPROFILE 'Desktop\Tropfen-GitHub'
$auftrag = Join-Path $ordner 'push-auftrag.txt'
$log = Join-Path $ordner 'push-protokoll.txt'
$git = 'C:\Program Files\Git\cmd\git.exe'
function Log($t) { Add-Content -Path $log -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '  ' + $t) -Encoding UTF8 }
if (-not (Test-Path $auftrag)) { exit 0 }
if (Get-Process git -ErrorAction SilentlyContinue) { exit 0 }            # ein anderes git arbeitet gerade: spaeter
# Reste der Linux-VM (darf in verbundenen Ordnern nichts loeschen) wegraeumen: umbenannte Sperren und alte .lock
$gd = Join-Path $repo '.git'
Get-ChildItem $gd -Filter 'stale-*' -File -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
Get-ChildItem $gd -Recurse -Filter '*.lock' -File -ErrorAction SilentlyContinue |
  Where-Object { $_.LastWriteTime -lt (Get-Date).AddMinutes(-10) } | Remove-Item -Force -ErrorAction SilentlyContinue
$env:GCM_INTERACTIVE = 'never'; $env:GIT_TERMINAL_PROMPT = '0'           # nachts nie ein Anmeldefenster
$soll = ((Get-Content $auftrag -Raw) -replace '\s', '')
$ist = ((& $git -C $repo rev-parse HEAD) | Out-String).Trim()
$zweig = ((& $git -C $repo rev-parse --abbrev-ref HEAD) | Out-String).Trim()
if ($zweig -ne 'main' -or $ist -ne $soll) {
  Log "nicht gepusht: HEAD $ist ($zweig) ist nicht der freigegebene Stand $soll"
  Remove-Item $auftrag -Force; exit 0
}
$out = (& $git -C $repo push origin main 2>&1 | Out-String)
if ($LASTEXITCODE -eq 0) { Log "gepusht: $soll"; Remove-Item $auftrag -Force }
else { Log ('Push fehlgeschlagen: ' + (($out -replace '\s+', ' ').Trim())) }
