#!/usr/bin/env bash
# Tropfen als Vencord-Userplugin – macOS und Linux (Windows: VENCORD_INSTALLIEREN.bat).
# Vencord lässt eigene Plugins nur in einer selbst gebauten Version zu: Quelltext nach ~/Vencord, Tropfen hinein, bauen, einspielen.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
need() { command -v "$1" >/dev/null 2>&1 || { echo "$2 fehlt – bitte installieren ($3) und das Skript neu starten."; exit 1; }; }
if [ "$(uname)" = "Darwin" ]; then HINT_GIT="xcode-select --install"; HINT_NODE="https://nodejs.org oder: brew install node"
else HINT_GIT="z. B. sudo apt install git"; HINT_NODE="z. B. sudo apt install nodejs npm (Node 18 oder neuer)"; fi
need git Git "$HINT_GIT"; need node Node.js "$HINT_NODE"
command -v pnpm >/dev/null 2>&1 || { echo "Installiere pnpm …"; npm install -g pnpm || sudo npm install -g pnpm; }
DIR="$HOME/Vencord"
if [ -d "$DIR/.git" ]; then echo "Vencord-Quelltext aktualisieren ($DIR) …"; git -C "$DIR" pull --ff-only
else echo "Lade Vencord-Quelltext nach $DIR …"; git clone --depth 1 https://github.com/Vendicated/Vencord.git "$DIR"; fi
mkdir -p "$DIR/src/userplugins/tropfen" && cp -f "$HERE/vencord/tropfen/"* "$DIR/src/userplugins/tropfen/"
cd "$DIR" && pnpm install --frozen-lockfile && pnpm build
echo; echo "Jetzt fragt der Vencord-Installer nach deiner Discord-Installation (meist Enter). Discord vorher ganz beenden."
pnpm inject
echo; echo "Fertig. Discord starten – Einstellungen – Vencord – Plugins – „Tropfen“ einschalten."
echo "Nach einem Tropfen-Update: dieses Skript einfach nochmal starten."
