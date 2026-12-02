# Reproduzierbare Builds (Punkt 20)

Ziel: Jede(r) kann aus dem Quelltext **byte-gleich** dieselben Pakete bauen wie die Releases – und so prüfen, dass nichts
anderes darin steckt. Schrittweise umgesetzt:

| Paket | Stand | Prüfen |
|---|---|---|
| Discord-Plugin (`discord/Tropfen.plugin.js`, Vencord `tropfen.js`) | ✅ reproduzierbar | Workflow **Reproduzierbar** baut zweimal und vergleicht mit den Dateien im Repository |
| Web-App + Browser-Erweiterung (`web/`, `browser-extension/`) | ✅ reproduzierbar (Service-Worker-Version = Prüfsumme statt Uhrzeit) | dito |
| Zip-Pakete der Releases | ✅ feste Zeitstempel (`SOURCE_DATE_EPOCH` = Commit-Zeit), sortierte Einträge | `release.yml` |
| Android-APK | 🟡 vorbereitet: keine Abhängigkeits-Metadaten im APK, feste Reihenfolge/Zeitstempel in Archiven | Vergleich ohne Signatur: `apksigcopier compare` |
| Windows/macOS/Linux (PyInstaller) | ⏳ als Nächstes (PyInstaller-Bootloader + `PYTHONHASHSEED`) | – |

## Selbst nachbauen

```
git clone https://github.com/chaosmax4-hash/tropfen && cd tropfen/discord
npm ci && npm run build          # baut Plugin, Web-App und Erweiterung neu
git status --short               # leer = identisch mit dem Release-Stand
sha256sum Tropfen.plugin.js      # mit SHA256SUMS.txt des Releases vergleichen
```
