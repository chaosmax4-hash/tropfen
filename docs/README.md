# Dokumentation

| Datei | Inhalt |
|---|---|
| Hilfe im Programm | Alles Schritt für Schritt: 25 Kapitel in fünf Teilen, auf Deutsch, Englisch, Chinesisch und Japanisch. Derselbe Text in App, Discord-Plugin, Web-App und Browser-Erweiterung (Quelle: `tropfen/gui/help*.py`, für Plugin und Web erzeugt mit `python3 tools/hilfe_js.py`) |
| [SPEC.md](SPEC.md) | Alle Formate Byte für Byte, mit Testwerten (Englisch) |
| [TECHNIK.md](TECHNIK.md) | Funkmodem, Kanaltest, Direktverbindung, Schlüsselableitung, Aufbau des Programms |
| [VERLAUF.md](VERLAUF.md) | Was in älteren Versionen neu war (3.4 bis 3.9.6) |
| [ERWEITERUNGEN.md](ERWEITERUNGEN.md) | Textbausteine, Ersetzungen und eigene Sprachen – Format und Beispiel |
| [LIVE-LINK-MAC-LINUX.md](LIVE-LINK-MAC-LINUX.md) | Live-Funk über Discord und Spiele auf macOS und Linux einrichten |
| [REPRODUZIERBAR.md](REPRODUZIERBAR.md) | Selbst nachbauen und Byte für Byte vergleichen |
| [../packaging/selbst-bauen](../packaging/selbst-bauen) | Alle Pakete auf dem eigenen PC bauen |
| [bilder/](bilder/) | Bildschirmfotos für die GitHub-Seite |

## Bilder

Die Bilder entstehen automatisch aus der echten Oberfläche, alle auf einmal mit `python3 tools/bilder.py` (braucht Node, Playwright,
Chromium und einen Bildschirm oder `xvfb-run`). Das Ergebnis liegt in `docs/bilder/`.

## Aufbau des Repositorys

`tropfen/` Kern und App (Python) · `android/` Android-App · `discord/` Plugin, Web-App und Erweiterung (Quellen) ·
`web/`, `browser-extension/` fertige Fassungen · `tests/` (alle: `python tests/run_all.py`) · `discord/test/` (alle: `npm test`) ·
`packaging/` Pakete · `tools/` Hilfsprogramme · `docs/` diese Dokumentation.
