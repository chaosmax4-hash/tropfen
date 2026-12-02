# Tropfen als Vencord-Userplugin: Vencord aus dem Quelltext bauen (so verlangt es Vencord für eigene Plugins)
# und in Discord einspielen. Braucht Git und Node.js (fragt, ob sie per winget installiert werden sollen).
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User") + ";" + (Join-Path $env:APPDATA "npm")
}
function Need($cmd, $wingetId, $name) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) { return }
    Write-Host "$name fehlt." -ForegroundColor Yellow
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        $a = Read-Host "$name jetzt mit winget installieren? (j/n)"
        if ($a -match '^[jJyY]') {
            winget install --id $wingetId -e --source winget --accept-package-agreements
            Refresh-Path
        }
    }
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        throw "$name bitte installieren (winget install $wingetId) und dieses Skript neu starten."
    }
}
function Run($what) {
    # Splatting: pnpm/npm sind .ps1-/.cmd-Hüllen – ein Array als EIN Argument käme als „install --frozen-lockfile“ an
    $exe = $what[0]; $rest = @($what | Select-Object -Skip 1)
    & $exe @rest
    if ($LASTEXITCODE -ne 0) { throw "Fehlgeschlagen: $($what -join ' ')" }
}

try {
    Write-Host "== Tropfen fuer Vencord ==" -ForegroundColor Cyan
    Need "git" "Git.Git" "Git"
    Need "node" "OpenJS.NodeJS.LTS" "Node.js"
    if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) {
        Write-Host "Installiere pnpm (npm install -g pnpm) ..."
        Run @("npm", "install", "-g", "pnpm")
        Refresh-Path
    }
    $dir = Join-Path $env:USERPROFILE "Vencord"
    if (Test-Path (Join-Path $dir ".git")) {
        Write-Host "Vencord-Quelltext aktualisieren ($dir) ..."
        Run @("git", "-C", $dir, "pull", "--ff-only")
    } else {
        Write-Host "Lade Vencord-Quelltext nach $dir ..."
        Run @("git", "clone", "--depth", "1", "https://github.com/Vendicated/Vencord.git", $dir)
    }
    $dst = Join-Path $dir "src\userplugins\tropfen"
    New-Item -ItemType Directory -Force $dst | Out-Null
    Copy-Item -Force (Join-Path $here "vencord\tropfen\*") $dst
    Write-Host "Plugin kopiert nach $dst"
    Push-Location $dir
    try {
        Run @("pnpm", "install", "--frozen-lockfile")
        Run @("pnpm", "build")
        Write-Host ""
        Write-Host "Jetzt fragt der Vencord-Installer nach deiner Discord-Installation (meist einfach Enter)." -ForegroundColor Cyan
        Write-Host "Discord vorher am besten ganz beenden (auch im Infobereich unten rechts)."
        Run @("pnpm", "inject")
    } finally { Pop-Location }
    Write-Host ""
    Write-Host "Fertig. Discord starten - Einstellungen - Vencord - Plugins - 'Tropfen' einschalten." -ForegroundColor Green
    Write-Host "Danach im Chat links neben GIF/Emoji: Schloss-Knopf (Klick an/aus, Rechtsklick Einstellungen)."
    Write-Host "Nach einem Tropfen-Update: dieses Skript einfach nochmal starten."
} catch {
    Write-Host ""
    Write-Host "FEHLER: $($_.Exception.Message)" -ForegroundColor Red
}
