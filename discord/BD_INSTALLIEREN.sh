#!/usr/bin/env bash
# Tropfen für BetterDiscord – macOS und Linux (Windows: BD_INSTALLIEREN.bat)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ "$(uname)" = "Darwin" ]; then DIR="$HOME/Library/Application Support/BetterDiscord/plugins"
else DIR="${XDG_CONFIG_HOME:-$HOME/.config}/BetterDiscord/plugins"; fi
if [ ! -d "$(dirname "$DIR")" ]; then
  echo "BetterDiscord scheint nicht installiert zu sein (Ordner fehlt: $(dirname "$DIR"))."
  echo "Erst BetterDiscord installieren: https://betterdiscord.app – dann dieses Skript nochmal starten."; exit 1
fi
mkdir -p "$DIR" && cp -f "$HERE/Tropfen.plugin.js" "$DIR/"
echo "Fertig: $DIR/Tropfen.plugin.js"
echo "Discord: Einstellungen > Plugins > „Tropfen“ einschalten."
