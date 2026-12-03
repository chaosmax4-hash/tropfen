# Dokumentation

| Datei | Inhalt |
|---|---|
| [SPEC.md](SPEC.md) | Alle Dateiformate (Text S1/S2/S3, `.trpf`, Schlüsselbund, Sync-Tresor, Einmal-QR, Bild-Versteck) – Englisch, mit Testvektoren |
| [LIVE-LINK-MAC-LINUX.md](LIVE-LINK-MAC-LINUX.md) | Live-Link auf macOS und Linux einrichten |
| [REPRODUZIERBAR.md](REPRODUZIERBAR.md) | Reproduzierbare Builds selbst prüfen |
| [ERWEITERUNGEN.md](ERWEITERUNGEN.md) | Erweiterungen (Textbausteine, Ersetzungen, Sprachen) – Format und Beispiel |
| [../tools/i18n_extract.py](../tools/i18n_extract.py) | Eigene Sprache: Vorlage erzeugen, übersetzen, in Tropfen laden |
| [../packaging/fdroid](../packaging/fdroid) | Vorlage für die Aufnahme in F-Droid |

Repository-Aufbau: `tropfen/` Kern + PC-App (Python) · `android/` Android-App · `discord/` Plugin, Web-App und Erweiterung (Quellen) ·
`web/`, `browser-extension/` gebaute Fassungen · `tests/` (alle: `python tests/run_all.py`) · `discord/test/` (alle: `npm test`) ·
`packaging/` Installer · `tools/` Hilfsprogramme · `docs/` diese Dokumentation.
