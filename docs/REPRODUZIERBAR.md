# Reproduzierbare Builds (Punkt 20)

Ziel: Jede(r) kann aus dem Quelltext **byte-gleich** dieselben Pakete bauen wie die Releases – und so prüfen, dass nichts
anderes darin steckt. Schrittweise umgesetzt:

| Paket | Stand | Prüfen |
|---|---|---|
| Discord-Plugin (`discord/Tropfen.plugin.js`, Vencord `tropfen.js`) | ja (seit 3.9.7 wirklich, siehe unten) | Workflow **Reproduzierbar** baut neu; jede Abweichung von den Dateien im Repository ist ein Fehler |
| Web-App + Browser-Erweiterung (`web/`, `browser-extension/`) | ja (Service-Worker-Version = Prüfsumme statt Uhrzeit) | dito |
| Zip-Pakete der Releases | ja: feste Zeitstempel (`SOURCE_DATE_EPOCH` = Commit-Zeit), sortierte Einträge | `release.yml` |
| Android-APK | teilweise vorbereitet: keine Abhängigkeits-Metadaten im APK, feste Reihenfolge/Zeitstempel in Archiven | Vergleich ohne Signatur: `apksigcopier compare` |
| Windows/macOS/Linux (PyInstaller) | noch nicht, kommt als Nächstes (PyInstaller-Bootloader + `PYTHONHASHSEED`) | – |

## Selbst nachbauen

```
git clone https://github.com/chaosmax4-hash/tropfen && cd tropfen/discord
npm ci && npm run build          # baut Plugin, Web-App und Erweiterung neu (Node.js 22, feste Fassungen aus package-lock.json)
git status --short               # leer = identisch mit dem Release-Stand
sha256sum Tropfen.plugin.js      # mit SHA256SUMS.txt des Releases vergleichen
```

Der Rechenkern `wasm/tcore.wasm` liegt fertig im Repository, weil jede clang-Fassung etwas andere Bytes erzeugt. Mit clang 18.1.3
(Ubuntu 24.04) lässt er sich aus `wasm/tcore.c` byte-gleich nachbauen: `node build.mjs --kern`, danach `git status --short`.

Bis 3.9.6 stimmte das Versprechen für das Plugin nicht: Die Dateien im Repository waren mit einer anderen Fassung der Zip-Bibliothek
(pako) und mit Pfaden des Bau-Rechners gebaut, und der Workflow gab dabei nur einen Hinweis. Der Inhalt war derselbe Quelltext, aber
niemand konnte das Byte für Byte nachprüfen. Seit 3.9.7 ist jede Abweichung ein Fehler.
