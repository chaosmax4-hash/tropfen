# Tropfen – alle Pakete eines Releases auf diesem PC bauen, in einem Rutsch (3.9.7). Bei GitHub wird nie gebaut.
# Liegt in „<Version>\Selbst bauen“ neben den Ordnern „Windows-Pakete“ und „Android-APK“:
#   1. Windows: MSI und portables Zip, 64 und 32 Bit            (Windows-Pakete\pc_bauen.ps1)
#   2. Python-Fassung, Discord-Plugin, Browser-Erweiterungen, Web-App   (packaging\pakete.py klein)
#   3. Android: APK mit 64 und 32 Bit                           (Android-APK\bauen.ps1)
#   4. Prüfsummen und Unterschrift über alles, was dann im Versions-Ordner liegt – auch über die Pakete für Linux und macOS,
#      die vorher in einem Linux entstanden sind (packaging/pakete.py linux und mac)
#   5. Der Ordner „Hochladen“: genau die Dateien, die ins Release gehören, und sonst nichts
# Der Quelltext ist src.zip hier daneben; er gilt für alle Teile.
param([string]$Nur = "")                                         # windows | klein | android | unterschrift
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Ziel = Split-Path $Root -Parent
$Win  = Join-Path $Root 'Windows-Pakete'
$Apk  = Join-Path $Root 'Android-APK'
$Log  = Join-Path $Root 'alles-log.txt'
$Uhr  = [Diagnostics.Stopwatch]::StartNew()
"Tropfen – alles bauen, $(Get-Date)" | Out-File $Log -Encoding utf8

function Zeile($t, $farbe = 'Cyan') { Write-Host ""; Write-Host "######## $t" -ForegroundColor $farbe; "$t" | Out-File $Log -Append -Encoding utf8 }
function Skript($datei, [string[]]$angaben) {                    # eigenes PowerShell je Teil; Rückgabe = Exit-Code, Ausgabe bleibt sichtbar
    $p = Start-Process powershell.exe -NoNewWindow -Wait -PassThru -ArgumentList (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$datei`"") + $angaben)
    return $p.ExitCode
}
function Hochladen {                                              # dieselben Dateien unter einem zweiten Namen (Hardlink): braucht keinen Platz
    $Hoch = Join-Path $Ziel 'Hochladen'
    New-Item -ItemType Directory -Force $Hoch | Out-Null
    Get-ChildItem $Hoch -File | Remove-Item -Force
    Get-ChildItem $Ziel -File | Where-Object { $_.Name -like 'Tropfen*' -or $_.Name -in 'SHA256SUMS.txt', 'UNTERSCHRIFT.txt' } | ForEach-Object {
        $neu = Join-Path $Hoch $_.Name
        try { New-Item -ItemType HardLink -Path $neu -Target $_.FullName | Out-Null } catch { Copy-Item -LiteralPath $_.FullName $neu }
    }
    return $Hoch
}
function Dran($teil) { return (-not $Nur) -or ($Nur -eq $teil) }

try {
    # Mit niedriger Priorität bauen (gilt auch für alle Programme, die von hier starten): Spiele und VR sollen dabei nicht ruckeln
    try { (Get-Process -Id $PID).PriorityClass = 'BelowNormal' } catch {}
    if ($Nur -and $Nur -notin 'windows', 'klein', 'android', 'unterschrift') { throw "Unbekannter Teil: $Nur (windows, klein, android, unterschrift)" }
    if ((Split-Path $Root -Leaf) -ne 'Selbst bauen') { throw 'ALLES_BAUEN.bat gehört in den Ordner <Version>\Selbst bauen.' }
    if (-not (Test-Path "$Root\src.zip")) { throw "src.zip (der Quelltext) fehlt neben ALLES_BAUEN.bat." }
    foreach ($o in $Win, $Apk) {                                  # ein Quelltext für alle Teile
        if (-not (Test-Path $o)) { throw "Der Ordner $(Split-Path $o -Leaf) fehlt." }
        Copy-Item "$Root\src.zip" "$o\src.zip" -Force
    }

    if (Dran 'windows') {
        Zeile "1/3 Windows (MSI und portabel, 64 und 32 Bit)"
        if ((Skript "$Win\pc_bauen.ps1" @('-Still')) -ne 0) { throw "Die Windows-Pakete sind nicht fertig geworden (Windows-Pakete\bau-log.txt)." }
    }
    if (Dran 'klein') {
        Zeile "2/3 Python-Fassung, Discord, Browser-Erweiterungen, Web-App"
        $py = "$Win\werkzeuge\venv-x64\Scripts\python.exe"
        if (-not (Test-Path $py)) { throw "Python fehlt noch – erst die Windows-Pakete bauen." }
        $env:PYTHONUTF8 = '1'; [Console]::OutputEncoding = [Text.Encoding]::UTF8
        & $py "$Win\src\packaging\pakete.py" klein $Ziel --quelle "$Root\src.zip"
        if ($LASTEXITCODE -ne 0) { throw "Die kleinen Pakete sind nicht fertig geworden (siehe oben)." }
    }
    if (Dran 'android') {
        Zeile "3/3 Android (64 und 32 Bit), dann Prüfsummen und Unterschrift"
        if ((Skript "$Apk\bauen.ps1" @('-Still')) -ne 0) { throw "Die APK oder die Unterschrift ist nicht fertig geworden (Android-APK\bau-log.txt)." }
    } elseif ($Nur -eq 'unterschrift' -or $Nur -eq 'windows' -or $Nur -eq 'klein') {
        Zeile "Prüfsummen und Unterschrift"
        if ((Skript "$Apk\bauen.ps1" @('unterschrift', '-Still')) -ne 0) { throw "Die Unterschrift hat nicht geklappt (Android-APK\bau-log.txt)." }
    }
    Zeile "ALLES FERTIG in $([math]::Round($Uhr.Elapsed.TotalMinutes)) Minuten: $Ziel" 'Green'
    Get-ChildItem $Ziel -File | Where-Object { $_.Name -like 'Tropfen*' -or $_.Name -in 'SHA256SUMS.txt', 'UNTERSCHRIFT.txt' } | Sort-Object Name | ForEach-Object {
        $mb = [math]::Round($_.Length / 1048576, 1)
        $z = "  $($_.Name)  -  $mb MB, $($_.LastWriteTime.ToString('dd.MM. HH:mm'))"
        Write-Host $z
        $z | Out-File $Log -Append -Encoding utf8
    }
    Start-Process explorer.exe "`"$(Hochladen)`""
    exit 0
} catch {
    Zeile "FEHLER: $($_.Exception.Message)" 'Red'
    Write-Host "Einfach Claude Bescheid sagen, Claude liest die Protokolle selbst."
    exit 1
}
