# Tropfen 3.9

![Tropfen](docs/social-preview.png)

Verschlüsselung in drei Stufen (S1 · S2 · S3) für Text und Dateien – als Text, Bits, Ton (BFSK/OFDM), live über ein
Funkgerät oder per Direktverbindung von Programm zu Programm (mit Schlüsseltausch). Live-Funk in 1–3 Klicks direkt im
Hauptfenster. Dazu ein Plugin für Discord.

| Version | Was | Download |
|---|---|---|
| **PC** (Windows, macOS, Linux) | Installer ohne Python: Windows `.msi` (64/32 Bit) oder portable `.zip`, macOS `.dmg`, Linux `.AppImage` – oder der Quelltext (`Tropfen.pyw`) | [Releases](../../releases) · `pip install tropfen` · Scoop: `scoop bucket add tropfen https://github.com/chaosmax4-hash/tropfen; scoop install tropfen` |
| **Android** 7–17 (64 und 32 Bit) | fertige App, automatische Updates mit [Obtainium](https://apps.obtainium.imranr.dev/redirect?r=obtainium://add/https://github.com/chaosmax4-hash/tropfen) (F-Droid in Vorbereitung) | [Releases](../../releases): `Tropfen-3.9-android.apk` |
| **Discord: BetterDiscord** | Plugin `Tropfen.plugin.js` | [Releases](../../releases) bzw. [`discord/`](discord/) |
| **Web-App** (jeder Browser, auch iPhone/Mac/Linux, offline) | im Browser öffnen oder „Zum Startbildschirm“ | [chaosmax4-hash.github.io/tropfen](https://chaosmax4-hash.github.io/tropfen/) · [Demo](https://chaosmax4-hash.github.io/tropfen/demo.html) |
| **Browser-Erweiterung** (Chrome, Edge, Firefox) | 🔒 an jedem Textfeld, 🔓 für Geheimtext auf Webseiten (WhatsApp Web, Mail …) | [Releases](../../releases): `Tropfen-Browser-Erweiterung-…zip` |
| **Discord: Vencord** | Userplugin (Vencord wird dafür selbst gebaut – Skript liegt bei) | [Releases](../../releases): `TropfenDiscord_1_4.zip` |

* PC: Anleitung in [LIESMICH.txt](LIESMICH.txt).
* Android: [android/LIESMICH_ANDROID.txt](android/LIESMICH_ANDROID.txt) · für Entwickler: [android/UEBERGABE.md](android/UEBERGABE.md).
* Discord: [discord/LIESMICH.txt](discord/LIESMICH.txt) – Nachrichten und Dateien ver-/entschlüsseln (kompatibel zur App),
  Personen-Schlüsselbunde, Live-Link über ein virtuelles Audiokabel (wie die Live-Leiste der App).
* **Neu in 3.9 – Geräte-Sync:** gespeicherte Schlüsselbunde auf PC, Handy und im Discord-Plugin gleich halten – über einen
  Cloud-Ordner, einen privaten GitHub-Gist/-Repository, einen eigenen Server (`tools/sync_server.py`) oder als Datei.
  Am Ablageort liegen nur verschlüsselte Daten (Argon2id + XChaCha20-Poly1305).
* Formate für Nachbauten: [docs/SPEC.md](docs/SPEC.md) (Englisch) mit Testvektoren in `tests/vectors/`.
* Downloads prüfen: Jedes Release enthält `SHA256SUMS.txt` (Windows: `certutil -hashfile Datei SHA256`); selbst nachbauen: [docs/REPRODUZIERBAR.md](docs/REPRODUZIERBAR.md).
* **Neu in 3.9.1:** 🎙 Sprechtaste im Live-Funk (PC, Android, Discord): halten, sprechen, loslassen – die Sprachnachricht geht
  verschlüsselt raus und die Gegenstelle spielt sie sofort ab. Fehlerschutz 1/3 (noch robuster als 1/2). Im Bild verstecken
  jetzt auch mit Fotos (JPG …), zu kleine Bilder werden vergrößert. Eingabefeld im Fenster Live-Funk („Mehr…“).
* **Neu in 3.9 außerdem:** Englisch (automatisch, weitere Sprachen per Datei), Einmal-QR für Schlüsselbunde, Such-Index im Plugin,
  Einrichtungshilfe mit Schleifentest, Ordner verschlüsseln, Dateien im Bild verstecken, fortsetzbare Übertragungen,
  Live-Funk an viele, Erweiterungen ([docs/ERWEITERUNGEN.md](docs/ERWEITERUNGEN.md)), Web-App und Browser-Erweiterung,
  Dunkelmodus, Drag & Drop. Alle Dokumente: [docs/](docs/README.md).

## Rechtliches / Hinweise

* **Lizenz:** [MIT](LICENSE) – frei nutzbar, veränderbar und weitergebbar, auch kommerziell.
* **Keine Gewähr:** Tropfen wird ohne jede Garantie bereitgestellt (siehe Lizenz). Die Verschlüsselung wurde gegen
  Testvektoren und zwischen allen Versionen geprüft, aber **nicht von unabhängiger Seite auditiert**. Für Leib-und-Leben-Geheimnisse
  bitte zusätzlich etablierte Werkzeuge (z. B. Signal) nutzen.
* **Discord:** Client-Mods wie BetterDiscord und Vencord verstoßen gegen die Discord-Nutzungsbedingungen. Nutzung auf eigenes Risiko.
* **Funk:** Im Amateurfunk sind verschlüsselte Aussendungen verboten; auf PMR446, Freenet und CB sind Datenaussendungen je nach
  Land und Kanal eingeschränkt. Vor dem Senden die Regeln deines Landes prüfen.
* **Export:** Tropfen ist frei veröffentlichte Open-Source-Kryptografie. In den meisten Ländern ist das unproblematisch; wer
  Tropfen in andere Länder weitergibt oder dort nutzt, ist selbst für die Einhaltung der dortigen Gesetze verantwortlich.
* **Standard-Schlüssel** (A1B2C3D4 / DULLUNGEN / DACHADUS / ÖLLERS55) sind öffentlich – nur Tarnung, keine Geheimhaltung.

---

## English

Tropfen is a three-stage (S1/S2/S3) encryption tool for text and files – as text, bits, audio (BFSK/OFDM
modem), live over radio or as a direct audio link between two Tropfen instances (with key exchange: X25519 + ML-KEM-768).
Available for PC (Python), Android (APK) and as a Discord plugin (BetterDiscord / Vencord), all byte-compatible with each other.
The user interface is available in German and English (automatic, like the system; more languages via language files).
Also available as an installable web app and a browser extension: [Tropfen Web](https://chaosmax4-hash.github.io/tropfen/).

* **Spec:** [docs/SPEC.md](docs/SPEC.md) with test vectors in `tests/vectors/tropfen-vectors.json`.
* **License:** [MIT](LICENSE). Provided "as is", without warranty. The cryptography is tested against test vectors and across
  all versions but has **not been independently audited**.
* **Discord:** client mods (BetterDiscord, Vencord) violate Discord's Terms of Service – use at your own risk.
* **Radio:** encrypted transmissions are prohibited on amateur radio; data on PMR446/Freenet/CB is restricted depending on country.
* **Export:** publicly available open-source cryptography; you are responsible for complying with the laws where you use or distribute it.
* Verify downloads with the `SHA256SUMS.txt` attached to each release.
