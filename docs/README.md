# Dokumentation

| Datei | Inhalt |
|---|---|
| Hilfe im Programm | Auch im Discord-Plugin („❓ Hilfe & Dokumentation“), in der Web-App und der Browser-Erweiterung (Tab „❓ Hilfe“) – derselbe Text, erzeugt mit `python3 tools/hilfe_js.py`. App: Knopf „Hilfe / Dokumentation“ (F1): 40 Kapitel in fünf Teilen – Loslegen, So geht's, Probleme lösen, Sicherheit & Technik, Neues – mit Kapitel-Auswahl und Suche (Deutsch und Englisch) |
| [SPEC.md](SPEC.md) | Alle Formate (Text S1/S2/S3, `.trpf`, Schlüsselbund, Sync-Tresor, Einmal-QR, Bild-Versteck, OFDM-Kopf, Sprachnachrichten) – Englisch, mit Testvektoren |
| [LIVE-LINK-MAC-LINUX.md](LIVE-LINK-MAC-LINUX.md) | Live-Link auf macOS und Linux einrichten (virtuelles Kabel) |
| [REPRODUZIERBAR.md](REPRODUZIERBAR.md) | Reproduzierbare Builds selbst prüfen |
| [ERWEITERUNGEN.md](ERWEITERUNGEN.md) | Erweiterungen (Textbausteine, Ersetzungen, Sprachen) – Format und Beispiel |
| [bilder/](bilder/) | Bildschirmfotos aller Plattformen (für README und Releases) |
| [../tools/i18n_extract.py](../tools/i18n_extract.py) | Eigene Sprache: Vorlage erzeugen, übersetzen, in Tropfen laden |
| [../packaging/fdroid](../packaging/fdroid) | Vorlage für die Aufnahme in F-Droid |

## Bilder

| | |
|---|---|
| ![So funktioniert Tropfen](bilder/so-funktionierts.png) | ![Hauptfenster](bilder/app-hauptfenster.png) |
| ![Verschlüsselt](bilder/app-verschluesselt.png) | ![Live-Funk](bilder/app-live-funk.png) |
| ![Hilfe](bilder/app-hilfe.png) | ![Hilfe englisch](bilder/app-help-en.png) |
| ![Android](bilder/android.png) | ![Android Live und Hilfe](bilder/android-live-hilfe.png) |
| ![Discord](bilder/discord-chat.png) | ![Discord-Panel](bilder/discord-panel.png) |
| ![Discord Live-Link](bilder/discord-live-link.png) | ![Web-App](bilder/web-app.png) |
| ![Web-App Dateien](bilder/web-app-dateien.png) | ![Web-App am Handy](bilder/web-app-handy.png) |
| ![Web-Demo](bilder/web-demo.png) | ![Browser-Erweiterung](bilder/browser-erweiterung.png) |
| ![Bild-Versteck](bilder/bild-versteck.png) | ![Main window (English)](bilder/app-main-window-en.png) |
| ![Web-App Live](bilder/web-live.png) | ![Web-App Hilfe](bilder/web-hilfe.png) |

Die Bildschirmfotos entstehen automatisch aus der echten Oberfläche – alle auf einmal mit
`python3 tools/bilder.py` (braucht Node, Playwright und Chromium; Ergebnis landet in `docs/bilder/`).
Einzeln: `discord/test/shots_discord.mjs` (Discord-Plugin), `discord/test/shots_web.mjs` (Web-App und Erweiterung),
`android/devtools/bilder.py` (App über tkweb, PC- und Handygröße). `python3 tools/bilder.py zusammen` setzt nur
die vorhandenen Rohbilder neu zusammen.

## Aufbau des Repositorys

`tropfen/` Kern + PC-App (Python) · `android/` Android-App · `discord/` Plugin, Web-App und Erweiterung (Quellen) ·
`web/`, `browser-extension/` gebaute Fassungen · `tests/` (alle: `python tests/run_all.py`) · `discord/test/` (alle: `npm test`) ·
`packaging/` Installer · `tools/` Hilfsprogramme · `docs/` diese Dokumentation.
