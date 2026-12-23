# Tropfen – APK auf diesem Windows-PC bauen (bei GitHub wird nie gebaut). Alles auf einmal: ALLES_BAUEN.bat im Ordner darüber.
# Lädt beim ersten Mal (alles nur in den Ordner „werkzeuge“ daneben, nichts wird systemweit installiert):
#   Java 21 (Eclipse Temurin), Android-Kommandozeilenwerkzeuge + SDK, Gradle 9.6.0, ggf. Python 3.13 (python.org)
# Danach baut Gradle die APK (64 Bit) und – für sehr alte Handys – die 32-Bit-APK (Python 3.11, lädt dafür einmal
# Python 3.11 in den Werkzeug-Ordner). Nur 64 Bit: APK_BAUEN.bat 64
# Zum Schluss Prüfsummen und Unterschrift für alle fertigen Pakete im Versions-Ordner. Nur diese: NUR_UNTERSCHREIBEN.bat
# Ein Handy mit USB-Debugging am Kabel bekommt die 64-Bit-APK gleich installiert.
param([string]$Nur = "", [switch]$Still)          # -Still: keinen Ordner öffnen (ALLES_BAUEN.bat)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$W    = Join-Path $Root 'werkzeuge'
$Src  = Join-Path $Root 'src'
$Log  = Join-Path $Root 'bau-log.txt'
# Schon einmal gebaut (Desktop\TropfenAPK)? Dann dessen Werkzeuge mitbenutzen – spart ≈ 6 GB Download.
$Alt  = Join-Path $env:USERPROFILE 'Desktop\TropfenAPK'
if (-not (Test-Path "$W\jdk") -and (Test-Path "$Alt\werkzeuge\jdk")) { $W = "$Alt\werkzeuge" }
New-Item -ItemType Directory -Force $W | Out-Null
"Tropfen-APK-Bau $(Get-Date)" | Out-File $Log -Encoding utf8
Write-Host "Werkzeuge: $W"
# Quelltext (src.zip daneben) auspacken – (3.9.7) jedes Mal neu, sobald sich src.zip geändert hat. Vorher wurde nur
# beim ersten Mal ausgepackt: ein späterer Lauf hätte still den ALTEN Stand gebaut.
if (Test-Path "$Root\src.zip") {
    $hash  = (Get-FileHash "$Root\src.zip" -Algorithm SHA256).Hash
    $stamp = Join-Path $Src '.src-zip-sha256'
    $war   = if (Test-Path $stamp) { "$(Get-Content $stamp -Raw)".Trim() } else { '' }
    if (-not (Test-Path "$Src\android") -or $war -ne $hash) {
        if (Test-Path $Src) {
            Write-Host "src.zip ist neu – der alte ausgepackte Stand wird ersetzt …"
            Remove-Item -Recurse -Force $Src
        }
        Write-Host "Packe den Quelltext aus …"
        tar -xf "$Root\src.zip" -C $Root
        Set-Content -Path $stamp -Value $hash -Encoding ascii
    }
}
# Fester Tropfen-Schlüssel (damit die neue APK über die alte installiert werden kann)
if (-not (Test-Path "$Src\android\keystore\tropfen.jks")) {
    foreach ($k in "$Root\keystore\tropfen.jks", "$Alt\src\android\keystore\tropfen.jks") {
        if (Test-Path $k) {
            New-Item -ItemType Directory -Force "$Src\android\keystore" | Out-Null
            Copy-Item $k "$Src\android\keystore\tropfen.jks"; break
        }
    }
}
# (3.9.7) Eigenes Schlüssel-Passwort (keystore\keystore.properties daneben, siehe LIESMICH.txt) mitnehmen
if ((Test-Path "$Root\keystore\keystore.properties") -and (Test-Path "$Src\android")) {
    New-Item -ItemType Directory -Force "$Src\android\keystore" | Out-Null
    Copy-Item "$Root\keystore\keystore.properties" "$Src\android\keystore\keystore.properties" -Force
}

function Schritt($t) { Write-Host ""; Write-Host "==> $t" -ForegroundColor Cyan; "==> $t" | Out-File $Log -Append -Encoding utf8 }
# (3.9.7) Unterschrift für die Auto-Updates (Groks Prüfung): Prüfsummen aller fertigen Pakete im Versions-Ordner aufschreiben
# (SHA256SUMS.txt) und mit dem Tropfen-Schlüssel unterschreiben (UNTERSCHRIFT.txt). Beides braucht nur Dateien von diesem PC.
function Unterschreiben($wohin) {
    Schritt "Prüfsummen und Unterschrift für die Auto-Updates"
    $py = @("$W\python313\python.exe", "$W\python311\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe", "C:\Program Files\Python313\python.exe") |
          Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $py) { throw "Python fehlt noch – einmal APK_BAUEN.bat laufen lassen." }
    $env:PYTHONUTF8 = '1'; [Console]::OutputEncoding = [Text.Encoding]::UTF8          # Umlaute in der Ausgabe
    if ((Nativ "`"$py`" `"$Src\packaging\pakete.py`" summen `"$wohin`"") -ne 0) { throw "SHA256SUMS.txt ließ sich nicht schreiben (siehe oben)." }
    $rcU = Nativ "`"$W\jdk\bin\java.exe`" -Dfile.encoding=UTF-8 `"$Src\android\selbst-bauen\Unterschreiben.java`" `"$Src`" `"$Root\src.zip`" `"$wohin`""
    if ($rcU -ne 0) { throw "Die Unterschrift hat nicht geklappt (siehe oben)." }
    Write-Host "FERTIG: $wohin\UNTERSCHRIFT.txt und SHA256SUMS.txt" -ForegroundColor Green
}
function Laden($url, $ziel) {
    if (Test-Path $ziel) { return }
    Write-Host "    lade $url"
    Invoke-WebRequest -Uri $url -OutFile "$ziel.part" -UseBasicParsing
    Move-Item "$ziel.part" $ziel -Force
}
function Auspacken($zip, $ziel) {          # Zip mit EINEM Hauptordner -> $ziel
    if (Test-Path $ziel) { return }
    $tmp = "$ziel.tmp"; if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    New-Item -ItemType Directory -Force $tmp | Out-Null
    tar -xf $zip -C $tmp
    $inner = @(Get-ChildItem $tmp)
    if ($inner.Count -eq 1 -and $inner[0].PSIsContainer) { Move-Item $inner[0].FullName $ziel; Remove-Item $tmp -Recurse -Force }
    else { Move-Item $tmp $ziel }
}
function Nativ($cmd) {                     # Programm starten, Ausgabe zeigen UND ins Protokoll; Rückgabe = Exit-Code
    $sw = New-Object IO.StreamWriter($Log, $true, (New-Object Text.UTF8Encoding($false)))
    try { cmd /c "$cmd 2>&1" | ForEach-Object { Write-Host $_; $sw.WriteLine($_) }; $code = $LASTEXITCODE }
    finally { $sw.Close() }
    return $code
}

try {
    $frei = (Get-PSDrive ($Root.Substring(0,1))).Free / 1073741824          # in GiB
    if ($frei -lt 6) { Write-Host "Achtung: nur $([math]::Round($frei,1)) GB frei – gebraucht werden etwa 6 GB." -ForegroundColor Yellow }

    # (3.9.7) Liegt dieses Paket in „<Version>\Selbst bauen\…“, kommen die fertigen Dateien auch gleich in den Versions-Ordner
    $Ziel = $null
    $sb = Split-Path $Root -Parent
    if ((Split-Path $sb -Leaf) -eq 'Selbst bauen') { $Ziel = Split-Path $sb -Parent }
    $Wohin = if ($Ziel) { $Ziel } else { $Root }

    Schritt "1/5 Java 21"
    Laden 'https://api.adoptium.net/v3/binary/latest/21/ga/windows/x64/jdk/hotspot/normal/eclipse?project=jdk' "$W\jdk21.zip"
    Auspacken "$W\jdk21.zip" "$W\jdk"
    $env:JAVA_HOME = "$W\jdk"; $env:Path = "$W\jdk\bin;$env:Path"
    if ($Nur -eq 'unterschrift') { Unterschreiben $Wohin; exit 0 }

    Schritt "2/5 Android-SDK"
    $Sdk = "$W\android-sdk"
    $sm = "$Sdk\cmdline-tools\latest\bin\sdkmanager.bat"
    if (-not (Test-Path $sm)) {
        $n = $null
        foreach ($xml in 'repository2-3.xml', 'repository2-1.xml') {
            try {
                Invoke-WebRequest "https://dl.google.com/android/repository/$xml" -OutFile "$W\repo.xml" -UseBasicParsing
                $c = Get-Content "$W\repo.xml" -Raw
                $n = [regex]::Matches($c, 'commandlinetools-win-(\d+)_latest\.zip') | ForEach-Object { [int64]$_.Groups[1].Value } |
                     Sort-Object -Descending | Select-Object -First 1
                if ($n) { break }
            } catch { }
        }
        if (-not $n) { $n = 13114758 }
        Laden "https://dl.google.com/android/repository/commandlinetools-win-${n}_latest.zip" "$W\cmdline-tools.zip"
        Auspacken "$W\cmdline-tools.zip" "$W\cmdline-tmp"
        New-Item -ItemType Directory -Force "$Sdk\cmdline-tools" | Out-Null
        Move-Item "$W\cmdline-tmp" "$Sdk\cmdline-tools\latest"
    }
    $env:ANDROID_HOME = $Sdk; $env:ANDROID_SDK_ROOT = $Sdk
    $yes = "$W\ja.txt"; Set-Content $yes (@('y') * 60) -Encoding ascii
    Write-Host "    Android-SDK-Lizenzen werden angenommen (wie 'yes' in Android Studio)"
    Nativ "`"$sm`" --sdk_root=`"$Sdk`" --licenses < `"$yes`"" | Out-Null
    if (-not (Test-Path "$Sdk\platform-tools\adb.exe")) { Nativ "`"$sm`" --sdk_root=`"$Sdk`" platform-tools < `"$yes`"" | Out-Null }

    Schritt "3/5 Gradle 9.6.0"
    Laden 'https://services.gradle.org/distributions/gradle-9.6.0-bin.zip' "$W\gradle.zip"
    Auspacken "$W\gradle.zip" "$W\gradle"
    $env:GRADLE_USER_HOME = "$W\gradle-home"

    Schritt "4/5 Python 3.13 (nur für den Bau)"
    $py = $null
    foreach ($c in "$W\python313\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe", "C:\Program Files\Python313\python.exe") {
        if (Test-Path $c) { $py = $c; break }
    }
    if (-not $py) {
        $liste = (Invoke-WebRequest 'https://www.python.org/ftp/python/' -UseBasicParsing).Content
        $vers = [regex]::Matches($liste, 'href="3\.13\.(\d+)/"') | ForEach-Object { [int]$_.Groups[1].Value } | Sort-Object -Descending
        foreach ($v in $vers) {
            try { Laden "https://www.python.org/ftp/python/3.13.$v/python-3.13.$v-amd64.exe" "$W\python-setup.exe"; break } catch { }
        }
        Write-Host "    installiere Python 3.13 nur in den Werkzeug-Ordner …"
        Start-Process "$W\python-setup.exe" -Wait -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=0', 'Include_launcher=0',
            'Include_test=0', 'Include_doc=0', 'Include_tcltk=0', 'Shortcuts=0', 'AssociateFiles=0', "TargetDir=$W\python313"
        $py = "$W\python313\python.exe"
        if (-not (Test-Path $py)) { throw "Python 3.13 ließ sich nicht installieren." }
    }
    $env:TROPFEN_BUILD_PYTHON = $py
    Write-Host "    $py"

    # (3.9.7) Ohne den festen Tropfen-Schlüssel würde Gradle mit einem Debug-Schlüssel signieren – so eine APK lässt
    # sich nicht über die installierte App spielen (Android: „App nicht installiert“). Dann lieber gar nicht bauen.
    if (-not (Test-Path "$Src\android\keystore\tropfen.jks")) {
        throw "Tropfen-Schlüssel fehlt (keystore\tropfen.jks neben APK_BAUEN.bat oder Desktop\TropfenAPK) – ohne ihn ließe sich die APK nicht über die alte App installieren."
    }
    Schritt "5/5 APK bauen (beim ersten Mal 10–30 Minuten)"
    Set-Content "$Src\android\local.properties" ("sdk.dir=" + ($Sdk -replace '\\', '/')) -Encoding ascii
    Push-Location "$Src\android"
    $rc = Nativ "`"$W\gradle\bin\gradle.bat`" assembleRelease --no-daemon --console=plain"
    Pop-Location
    $out = "$Src\android\app\build\outputs\apk\release\app-release.apk"
    if ($rc -ne 0 -or -not (Test-Path $out)) { throw "Gradle ist fehlgeschlagen (Einzelheiten in bau-log.txt)." }
    $ver = ((Get-Content "$Src\tropfen\version.py" -Raw) -replace '(?s).*VERSION = "([^"]+)".*', '$1').Trim()
    $apk = Join-Path $Root "Tropfen-$ver-android.apk"
    Copy-Item $out $apk -Force
    if ($Ziel) { Copy-Item $apk (Join-Path $Ziel (Split-Path $apk -Leaf)) -Force }
    Write-Host ""
    Write-Host "FERTIG: $apk" -ForegroundColor Green
    "FERTIG: $apk" | Out-File $Log -Append -Encoding utf8
    if ($Ziel) { Write-Host "    auch in $Ziel" -ForegroundColor Green }

    # (3.9.7) 32-Bit-APK für sehr alte Handys: Python 3.11 (Chaquopy hat 32 Bit nur bis 3.11), armeabi-v7a und x86,
    # eigener versionCode. Geht hier etwas schief, bleibt die 64-Bit-APK trotzdem fertig.
    $kennt32 = Select-String -Path "$Src\tropfen\data\update.py" -Pattern 'android-32bit' -SimpleMatch -Quiet
    if ($Nur -ne '64' -and -not $kennt32) {
        Write-Host "32-Bit-APK übersprungen: dieser Quelltext kennt sie noch nicht (sein Update würde sonst die 64-Bit-APK laden)." -ForegroundColor Yellow
    }
    if ($Nur -ne '64' -and $kennt32) {
        Schritt "Zusatz: 32-Bit-APK (sehr alte Handys, Python 3.11)"
        try {
            $py11 = $null
            foreach ($c in "$W\python311\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe", "C:\Program Files\Python311\python.exe") {
                if (Test-Path $c) { $py11 = $c; break }
            }
            if (-not $py11) {
                Laden 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe' "$W\python311-setup.exe"
                Write-Host "    installiere Python 3.11 nur in den Werkzeug-Ordner …"
                Start-Process "$W\python311-setup.exe" -Wait -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=0',
                    'Include_launcher=0', 'Include_test=0', 'Include_doc=0', 'Include_tcltk=0', 'Shortcuts=0',
                    'AssociateFiles=0', "TargetDir=`"$W\python311`""
                $py11 = "$W\python311\python.exe"
                if (-not (Test-Path $py11)) { throw "Python 3.11 ließ sich nicht installieren." }
            }
            $env:TROPFEN_BUILD_PYTHON = $py11
            Write-Host "    $py11"
            if (Test-Path $out) { Remove-Item $out -Force }          # damit nie die 64-Bit-APK als 32 Bit durchgeht
            Push-Location "$Src\android"
            $rc32 = Nativ "`"$W\gradle\bin\gradle.bat`" assembleRelease -Ptropfen32 --no-daemon --console=plain"
            Pop-Location
            if ($rc32 -ne 0 -or -not (Test-Path $out)) { throw "Gradle (32 Bit) ist fehlgeschlagen (Einzelheiten in bau-log.txt)." }
            $apk32 = Join-Path $Root "Tropfen-$ver-android-32bit.apk"
            Copy-Item $out $apk32 -Force
            if ($Ziel) { Copy-Item $apk32 (Join-Path $Ziel (Split-Path $apk32 -Leaf)) -Force }
            Write-Host "FERTIG (32 Bit): $apk32" -ForegroundColor Green
            "FERTIG (32 Bit): $apk32" | Out-File $Log -Append -Encoding utf8
        } catch {
            Write-Host "32-Bit-APK: $($_.Exception.Message) – die 64-Bit-APK ist trotzdem fertig." -ForegroundColor Yellow
            "32-Bit-APK FEHLER: $($_.Exception.Message)" | Out-File $Log -Append -Encoding utf8
        }
    }

    Unterschreiben $Wohin

    $adb = "$Sdk\platform-tools\adb.exe"
    $geraete = @(cmd /c "`"$adb`" devices 2>nul" | Select-String "`tdevice$")
    if ($geraete.Count -gt 0) {
        Write-Host "Handy per USB gefunden – installiere …" -ForegroundColor Cyan
        Nativ "`"$adb`" install -r `"$apk`"" | Out-Null
    } else {
        Write-Host "Aufs Handy: Datei per USB-Kabel, Cloud oder Mail aufs Handy kopieren und dort antippen" -ForegroundColor Yellow
        Write-Host "('Aus dieser Quelle installieren' erlauben)." -ForegroundColor Yellow
    }
    if (-not $Still) { Start-Process explorer.exe "/select,`"$apk`"" }
    exit 0
} catch {
    Write-Host ""
    Write-Host "FEHLER: $($_.Exception.Message)" -ForegroundColor Red
    "FEHLER: $($_.Exception.Message)" | Out-File $Log -Append -Encoding utf8
    Write-Host "Das Protokoll steht in bau-log.txt – einfach Claude Bescheid sagen, Claude liest es selbst."
    exit 1
}
