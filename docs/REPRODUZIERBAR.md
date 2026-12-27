# Selbst nachbauen und vergleichen

Jeder kann aus dem Quelltext dieselben Dateien bauen wie im Release und so prüfen, dass nichts anderes darin steckt.

| Paket | Byte für Byte gleich? | So prüfst du es |
|---|---|---|
| Discord-Plugin, Web-App, Browser-Erweiterung | ja | neu bauen (unten); GitHub prüft das bei jeder Änderung mit dem Ablauf **Reproduzierbar** |
| `Tropfen_….zip`, `TropfenDiscord_….zip`, `Tropfen-Web-….zip`, `Tropfen-Browser-Erweiterung-….zip` | Inhalt ja: sortiert, feste Uhrzeit (der Stand). Die gepackten Bytes sind nur mit derselben Fassung von zlib gleich (im Release die von Ubuntu 22.04) | `python3 packaging/pakete.py klein <Ordner>`, beide Zips auspacken und mit `diff -r` vergleichen |
| macOS (`Tropfen.app`) | Inhalt ja: feste Fassungen aller Teile, mit Prüfsummen geladen | `python3 packaging/pakete.py mac <Ordner>` |
| Linux, Windows (PyInstaller) | nein, PyInstaller schreibt Uhrzeiten hinein | Inhalt vergleichen |
| Android-APK | teilweise: feste Reihenfolge und Uhrzeit in den Archiven | ohne Unterschrift vergleichen: `apksigcopier compare` |

## Plugin, Web-App und Erweiterung

```
git clone https://github.com/chaosmax4-hash/tropfen && cd tropfen/discord
npm ci && npm run build          # Node.js 22, feste Fassungen aus package-lock.json
git status --short               # leer = genau dieselben Dateien
sha256sum Tropfen.plugin.js      # mit SHA256SUMS.txt des Releases vergleichen
```

Der Rechenkern `wasm/tcore.wasm` liegt fertig im Repository, weil jede Fassung von clang etwas andere Bytes erzeugt. Mit clang 18.1.3
(Ubuntu 24.04) lässt er sich aus `wasm/tcore.c` Byte für Byte nachbauen: `node build.mjs --kern`, danach `git status --short`.

## Alle Pakete

Sie entstehen nie bei GitHub. Zwei Wege, beide mit denselben Werkzeugen in festen Fassungen:

* auf einem Windows-PC: [`packaging/selbst-bauen`](../packaging/selbst-bauen/LIESMICH.txt)
* auf einem Linux mit 64 Bit, auch für Windows (mit Wine) und macOS: `python3 packaging/pakete.py alles <Ordner>`, die Linux-Pakete auf
  Ubuntu 22.04, damit sie auch auf älteren Systemen starten

Unterschrieben wird immer auf dem PC des Autors, nur dort liegt der Schlüssel. Sobald ein Release gespeichert ist, probiert GitHub die fertigen
Dateien aus: Windows, Linux und macOS auf echten Rechnern, Android im Emulator (`tools/fertig_pruefen.py`, Ablauf **Fertige Pakete**).
