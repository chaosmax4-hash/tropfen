# Tropfen – Windows-Pakete auf diesem PC bauen: MSI + portables Zip, 64 Bit und 32 Bit. (Bei GitHub wird nie gebaut.)
# PyInstaller (packaging/build_pc.py) → Selbsttest des fertigen Programms → WiX 5.0.2 (packaging/windows/tropfen.wxs) → MSI,
# dazu das portable Zip. Alles auf einmal (auch APK und Unterschrift): ALLES_BAUEN.bat im Ordner darüber.
# Alles Heruntergeladene landet nur im Ordner „werkzeuge“ daneben:
#   • WiX 5.0.2 (nuget.org) – läuft mit der .NET-Laufzeit; fehlt sie, kommt .NET 8 (Microsoft) in den Werkzeug-Ordner
#   • Python-Pakete (PyPI) je Bauart in einem eigenen venv (PyInstaller, PyNaCl, cryptography, argon2, numpy …)
#   • zig 0.17.1 (PyPI, „ziglang“) – übersetzt die schnelle Laufwerks-Verschlüsselung (C); auf einem normalen PC ist kein C-Übersetzer da
#   • nur für 32 Bit und nur wenn kein 32-Bit-Python da ist: Python 3.12.10 (32 Bit, python.org) in den Werkzeug-Ordner
# 64 Bit nimmt ein vorhandenes Python ab 3.11 mit tkinter (z. B. %LOCALAPPDATA%\Programs\Python\Python314).
# Aufruf: PC_PAKETE_BAUEN.bat            (64 und 32 Bit)
#         PC_PAKETE_BAUEN.bat x64        (nur 64 Bit)       PC_PAKETE_BAUEN.bat x86   (nur 32 Bit)
param([string]$Nur = "", [switch]$Still)          # -Still: keinen Ordner öffnen (ALLES_BAUEN.bat)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$W    = Join-Path $Root 'werkzeuge'
$Src  = Join-Path $Root 'src'
$Log  = Join-Path $Root 'bau-log.txt'
New-Item -ItemType Directory -Force $W | Out-Null
"Tropfen-Windows-Bau $(Get-Date)" | Out-File $Log -Encoding utf8

function Schritt($t) { Write-Host ""; Write-Host "==> $t" -ForegroundColor Cyan; "==> $t" | Out-File $Log -Append -Encoding utf8 }
function Notiz($t)   { Write-Host "    $t"; "    $t" | Out-File $Log -Append -Encoding utf8 }
function Laden($url, $ziel) {
    if (Test-Path $ziel) { return }
    Notiz "lade $url"
    Invoke-WebRequest -Uri $url -OutFile "$ziel.part" -UseBasicParsing
    Move-Item "$ziel.part" $ziel -Force
}
function Nativ($exe, [string[]]$argumente, $wo = $null) {   # Programm starten, Ausgabe zeigen UND ins Protokoll; Rückgabe = Exit-Code
    $alt = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    if ($wo) { Push-Location $wo }
    $sw = New-Object IO.StreamWriter($Log, $true, (New-Object Text.UTF8Encoding($false)))
    try {
        & $exe @argumente 2>&1 | ForEach-Object { $z = "$_"; Write-Host $z; $sw.WriteLine($z) }
        $code = $LASTEXITCODE
    } finally { $sw.Close(); if ($wo) { Pop-Location }; $ErrorActionPreference = $alt }
    return $code
}
function PyInfo($py) {                       # → "3.14 64 tk" oder $null
    if (-not $py -or -not (Test-Path $py)) { return $null }
    try {
        $r = & $py -c "import sys,struct;import tkinter;print('%d.%d %d tk' % (sys.version_info[0], sys.version_info[1], struct.calcsize('P')*8))" 2>$null
        if ($LASTEXITCODE -eq 0 -and $r) { return "$r".Trim() }
    } catch { }
    return $null
}
function PythonSuchen([int]$bits) {          # vorhandenes Python mit tkinter, neueste Version zuerst (3.11 … 3.14)
    $kand = @()
    foreach ($v in '314', '313', '312', '311') {
        $s = if ($bits -eq 32) { "-32" } else { "" }
        $kand += "$env:LOCALAPPDATA\Programs\Python\Python$v$s\python.exe"
        $kand += "$env:ProgramFiles\Python$v$s\python.exe"
        $kand += "${env:ProgramFiles(x86)}\Python$v$s\python.exe"
    }
    if ($bits -eq 32) { $kand += "$W\python312-32\python.exe" } else { $kand += "$W\python312-64\python.exe" }
    foreach ($p in $kand) {
        $i = PyInfo $p
        if ($i -and $i -match "^3\.(1[1-9]) $bits tk$") { return $p }
    }
    return $null
}
function PythonHolen([int]$bits) {           # Python 3.12.10 (letzte 3.12 mit Installer) nur in den Werkzeug-Ordner
    $ziel = if ($bits -eq 32) { "$W\python312-32" } else { "$W\python312-64" }
    $datei = if ($bits -eq 32) { 'python-3.12.10.exe' } else { 'python-3.12.10-amd64.exe' }
    Laden "https://www.python.org/ftp/python/3.12.10/$datei" "$W\$datei"
    Notiz "installiere Python 3.12.10 ($bits Bit) nur in $ziel (für diesen Benutzer, ohne Adminrechte) …"
    $p = Start-Process "$W\$datei" -Wait -PassThru -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=0',
        'Include_launcher=0', 'Include_test=0', 'Include_doc=0', 'Include_tcltk=1', 'Include_pip=1', 'Shortcuts=0',
        'AssociateFiles=0', "TargetDir=`"$ziel`""
    if (-not (PyInfo "$ziel\python.exe")) { throw "Python 3.12.10 ($bits Bit) ließ sich nicht einrichten (Rückgabe $($p.ExitCode))." }
    return "$ziel\python.exe"
}
function DotnetSuchen() {
    foreach ($d in "$env:ProgramFiles\dotnet\dotnet.exe", "$W\dotnet\dotnet.exe") {
        if (Test-Path $d) {
            try { $r = & $d --list-runtimes 2>$null } catch { $r = '' }
            if ($r -match 'Microsoft\.NETCore\.App (6|7|8|9|10|11)\.') { return $d }
        }
    }
    return $null
}

try {
    # ---- Quelltext (src.zip daneben) – jedes Mal neu auspacken, sobald sich src.zip geändert hat ----
    if (-not (Test-Path "$Root\src.zip")) { throw "src.zip fehlt neben diesem Programm." }
    $hash  = (Get-FileHash "$Root\src.zip" -Algorithm SHA256).Hash
    $stamp = Join-Path $Src '.src-zip-sha256'
    $war   = if (Test-Path $stamp) { "$(Get-Content $stamp -Raw)".Trim() } else { '' }
    if (-not (Test-Path "$Src\tropfen\version.py") -or $war -ne $hash) {
        if (Test-Path $Src) { Write-Host "src.zip ist neu – der alte ausgepackte Stand wird ersetzt …"; Remove-Item -Recurse -Force $Src }
        Write-Host "Packe den Quelltext aus …"
        tar -xf "$Root\src.zip" -C $Root
        if (-not (Test-Path "$Src\tropfen\version.py")) { throw "src.zip enthält keinen Ordner src\tropfen." }
        Set-Content -Path $stamp -Value $hash -Encoding ascii
    }
    $V = ((Get-Content "$Src\tropfen\version.py" -Raw) -replace '(?s).*VERSION = "([^"]+)".*', '$1').Trim()
    $V3 = if ($V -match '^\d+\.\d+$') { "$V.0" } else { $V }
    Notiz "Tropfen $V (Quelltext SHA-256 $hash)"

    Schritt "1/4 WiX 5.0.2 (macht aus dem Programm-Ordner das MSI)"
    $dotnet = DotnetSuchen
    if (-not $dotnet) {
        Notiz ".NET-Laufzeit fehlt – lade .NET 8 nur in den Werkzeug-Ordner"
        Laden 'https://aka.ms/dotnet/8.0/dotnet-runtime-win-x64.zip' "$W\dotnet-runtime.zip"
        New-Item -ItemType Directory -Force "$W\dotnet" | Out-Null
        tar -xf "$W\dotnet-runtime.zip" -C "$W\dotnet"
        $dotnet = DotnetSuchen
        if (-not $dotnet) { throw ".NET-Laufzeit ließ sich nicht einrichten." }
    }
    Laden 'https://www.nuget.org/api/v2/package/wix/5.0.2' "$W\wix.5.0.2.nupkg"
    if (-not (Test-Path "$W\wix\tools")) {
        New-Item -ItemType Directory -Force "$W\wix" | Out-Null
        tar -xf "$W\wix.5.0.2.nupkg" -C "$W\wix"           # ein .nupkg ist ein Zip
    }
    $wixdll = Get-ChildItem "$W\wix\tools" -Recurse -Filter 'wix.dll' | Select-Object -First 1
    if (-not $wixdll) { throw "wix.dll nicht im WiX-Paket gefunden." }
    $env:DOTNET_ROLL_FORWARD = 'Major'           # WiX 5 ist für .NET 6 gebaut – läuft auch mit 8/10
    $env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
    Notiz "$dotnet $($wixdll.FullName)"
    if ((Nativ $dotnet @($wixdll.FullName, '--version')) -ne 0) { throw "WiX startet nicht (Einzelheiten in bau-log.txt)." }

    # Liegt dieses Paket in „<Version>\Selbst bauen\…“, kommen die fertigen Dateien auch gleich in den Versions-Ordner
    $Ziel = $null
    $sb = Split-Path $Root -Parent
    if ((Split-Path $sb -Leaf) -eq 'Selbst bauen') { $Ziel = Split-Path $sb -Parent }

    $arten = @()
    if ($Nur -ne 'x86') { $arten += @{ arch = 'x64'; bits = 64 } }
    if ($Nur -ne 'x64') { $arten += @{ arch = 'x86'; bits = 32 } }
    $fertig = @()
    foreach ($a in $arten) {
        $arch = $a.arch; $bits = $a.bits; $name = "windows-$arch"
        Schritt "2/4 Python $bits Bit und Pakete ($name)"
        $py = PythonSuchen $bits
        if (-not $py) { $py = PythonHolen $bits }
        Notiz "$py  ($(PyInfo $py))"
        $venv = "$W\venv-$arch"
        $vpy = "$venv\Scripts\python.exe"
        if ((Test-Path $vpy) -and -not (PyInfo $vpy)) { Remove-Item -Recurse -Force $venv }
        if (-not (Test-Path $vpy)) {
            if ((Nativ $py @('-m', 'venv', $venv)) -ne 0) { throw "venv für $name ließ sich nicht anlegen." }
        }
        $env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
        Nativ $vpy @('-m', 'pip', 'install', '--upgrade', 'pip') | Out-Null
        # nur fertige Pakete (wheels) für die Krypto-Teile: für 32 Bit nimmt pip dann die neueste Fassung, die es dafür noch gibt
        $rc = Nativ $vpy @('-m', 'pip', 'install', '--upgrade', '--only-binary=cryptography,pynacl,argon2-cffi-bindings,cffi',
                           'pyinstaller', 'pynacl', 'cryptography', 'argon2-cffi', 'sounddevice', 'pyserial')
        if ($rc -ne 0) { throw "Pflicht-Pakete für $name ließen sich nicht installieren." }
        if ((Nativ $vpy @('-m', 'pip', 'install', '--only-binary=cryptography,cffi', 'fido2')) -ne 0) { Notiz "Hinweis: fido2 fehlt für $name – Sicherheitsschlüssel und Windows Hello in diesem Paket aus" }
        if ((Nativ $vpy @('-m', 'pip', 'install', '--upgrade', '--only-binary=pillow', 'pillow')) -ne 0) { Notiz "Hinweis: Pillow fehlt für $name – im Bild verstecken dann nur mit PNG-Tarnbild" }
        if ((Nativ $vpy @('-m', 'pip', 'install', '--upgrade', 'tkinterdnd2')) -ne 0) { Notiz "Hinweis: tkinterdnd2 fehlt für $name – Ergebnis herausziehen nur über 'Ergebnis zeigen'" }
        if ((Nativ $vpy @('-m', 'pip', 'install', '--upgrade', '--only-binary=numpy', 'numpy')) -ne 0) { Notiz "Hinweis: numpy fehlt für $name – OFDM-Funk in diesem Paket aus" }

        if ($bits -eq 64) {                                  # nur dafür gibt es die schnelle Laufwerks-Verschlüsselung (tools\kern_bauen.py)
            $env:ZIG_GLOBAL_CACHE_DIR = "$W\zig-zwischenspeicher"
            if ((Nativ $vpy @('-m', 'pip', 'install', '--only-binary=ziglang', 'ziglang==0.17.1')) -ne 0) { throw "Der C-Übersetzer zig (Python-Paket ziglang) ließ sich nicht installieren." }
        }

        Schritt "3/4 Programm bauen (PyInstaller, $name)"
        foreach ($d in "$Src\build", "$Src\dist") { if (Test-Path $d) { Remove-Item -Recurse -Force $d } }
        if ((Nativ $vpy $(if ($bits -eq 64) { @("$Src\packaging\build_pc.py", '--kern-muss') } else { @("$Src\packaging\build_pc.py") }) $Src) -ne 0) { throw "PyInstaller ist fehlgeschlagen ($name, Einzelheiten in bau-log.txt)." }
        $exe = "$Src\dist\Tropfen\Tropfen.exe"
        if (-not (Test-Path $exe)) { throw "Tropfen.exe fehlt nach dem Bau ($name)." }
        $t = Start-Process $exe -ArgumentList 'selbsttest' -Wait -PassThru
        if ($t.ExitCode -ne 0) { throw "Selbsttest des fertigen Programms meldet Fehler ($name, Rückgabe $($t.ExitCode))." }
        Notiz "Selbsttest des fertigen Programms: OK"

        Schritt "4/4 MSI und portables Zip ($name)"
        $msi = Join-Path $Root "Tropfen-$V-$name.msi"
        $zip = Join-Path $Root "Tropfen-$V-$name-portable.zip"
        foreach ($f in $msi, $zip) { if (Test-Path $f) { Remove-Item $f -Force } }
        $DIST = (Resolve-Path "$Src\dist\Tropfen").Path
        $rc = Nativ $dotnet @($wixdll.FullName, 'build', "$Src\packaging\windows\tropfen.wxs", '-d', "Version=$V3", '-d', "Dist=$DIST",
                              '-arch', $arch, '-o', $msi)
        if ($rc -ne 0 -or -not (Test-Path $msi)) { throw "WiX ist fehlgeschlagen ($name, Einzelheiten in bau-log.txt)." }
        $len = (Get-Item $msi).Length
        if ($len -lt 10485760) { throw "MSI ist nur $len Bytes groß – die Programmdateien fehlen." }   # 10 MiB
        $wixpdb = [IO.Path]::ChangeExtension($msi, '.wixpdb'); if (Test-Path $wixpdb) { Remove-Item $wixpdb -Force }
        Compress-Archive -Path "$Src\dist\Tropfen" -DestinationPath $zip
        $fertig += $msi, $zip
        if ($Ziel) { foreach ($f in $msi, $zip) { Copy-Item $f (Join-Path $Ziel (Split-Path $f -Leaf)) -Force } }
        Notiz "fertig: $(Split-Path $msi -Leaf) ($([math]::Round($len / 1048576, 1)) MB), $(Split-Path $zip -Leaf)"
    }
    foreach ($d in "$Src\build", "$Src\dist") { if (Test-Path $d) { Remove-Item -Recurse -Force $d } }

    $sums = Join-Path $Root 'SHA256SUMS-windows.txt'
    ($fertig | ForEach-Object { "$((Get-FileHash $_ -Algorithm SHA256).Hash.ToLower())  $(Split-Path $_ -Leaf)" }) |
        Set-Content -Path $sums -Encoding ascii
    Write-Host ""
    Write-Host "FERTIG:" -ForegroundColor Green
    "FERTIG:" | Out-File $Log -Append -Encoding utf8
    foreach ($f in $fertig) { Write-Host "  $f" -ForegroundColor Green; "  $f" | Out-File $Log -Append -Encoding utf8 }
    if ($Ziel) { Write-Host "  (auch im Versions-Ordner $Ziel)" -ForegroundColor Green }
    if (-not $Still) { Start-Process explorer.exe "/select,`"$($fertig[0])`"" }
    exit 0
} catch {
    Write-Host ""
    Write-Host "FEHLER: $($_.Exception.Message)" -ForegroundColor Red
    "FEHLER: $($_.Exception.Message)" | Out-File $Log -Append -Encoding utf8
    Write-Host "Das Protokoll steht in bau-log.txt – einfach Claude Bescheid sagen, Claude liest es selbst."
    exit 1
}
