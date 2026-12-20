# 💧 Tropfen

[![Neueste Version](https://img.shields.io/github/v/release/chaosmax4-hash/tropfen?label=Version)](../../releases/latest)
[![Prüfungen](https://github.com/chaosmax4-hash/tropfen/actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)

[![Lizenz: MIT](https://img.shields.io/badge/Lizenz-MIT-green.svg)](LICENSE)

**Verschlüsselung für Text, Dateien, Bilder und Ton – auf PC, Handy, in Discord und im Browser.**
Tropfen macht aus einer Nachricht Geheimtext, den nur lesen kann, wer denselben Schlüsselbund hat. Verschicken kannst
du ihn auf jedem Weg: als Chat-Nachricht, als Datei, unsichtbar in einem Foto, als Ton-Datei oder live über Funkgerät,
Kabel oder Sprach-Chat – jetzt auch als 🎙 Sprachnachricht.

**[⬇ Herunterladen](../../releases/latest)** · **[🌐 Im Browser öffnen](https://chaosmax4-hash.github.io/tropfen/)** ·
**[▶ Demo ansehen](https://chaosmax4-hash.github.io/tropfen/demo.html)** · **[❓ Häufige Fragen](#häufige-fragen)** ·
*[English](#english)*

![So funktioniert Tropfen](docs/bilder/so-funktionierts.png)

---

## Was kann Tropfen?

| | |
|---|---|
| 🔒 **Drei Stufen** | S1 Verschleierung · S2 XChaCha20-Poly1305 · S3 Hochsicherheit (SHAKE256 → XChaCha20 → AES-256, Argon2id 320 MiB + scrypt) |
| 📄 **Dateien & Ordner** | jede Größe (auch viele GB, Videos, Fotos, Archive); Name, Größe und Datum werden mitverschlüsselt |
| 💽 **Laufwerke (wie BitLocker)** | ganze Festplatten, USB-Sticks oder Container mit XTS-AES-256 – vorhandene Daten bleiben, läuft im Hintergrund; auch über oder unter BitLocker (Windows; Container auch unter Linux) |
| 🖼 **Im Bild verstecken** | Datei verschlüsseln und unsichtbar in ein Foto einbauen – im Chat sieht man nur ein Bild |
| 🔑 **Schlüsselbunde** | je Person ein Bund, Fingerabdruck zum Vergleichen, ▦ Einmal-QR, ⟳ Geräte-Sync (verschlüsselt) |
| 📡 **Live-Funk** | Ton-Verbindung über Funkgerät, Kabel oder Discord-Voice: Chat, Dateien, Schlüsseltausch (X25519 + ML-KEM-1024, quantensicher) |
| 🎙 **Sprechtaste** | halten, sprechen, loslassen – die Sprachnachricht kommt verschlüsselt an und wird sofort abgespielt |
| 🔊 **Ton-Dateien** | OFDM-Funkmodem bis 29,7 kbit/s mit Kanaltest, Fehlerschutz 1/3 … 5/6, oder einfaches BFSK |
| 💬 **Discord** | Plugin für BetterDiscord/Vencord: Nachrichten automatisch ver- und entschlüsseln, Live-Link, Hilfe |
| 🌐 **Web & Browser** | Web-App (offline, installierbar) und Erweiterung für Chrome, Edge, Firefox – mit allem: Text, Dateien, Bild-Versteck, Live-Link, 🎙 Sprechtaste, Hilfe |
| 🌍 **Sprachen** | Deutsch und Englisch, weitere per Sprachdatei; 🧩 Erweiterungen ohne Programmcode |

Alle Versionen verstehen sich gegenseitig – was der PC verschlüsselt, öffnen Handy, Plugin und Web-App.

### Was gibt es wo?

| | PC | Android | Discord (Plugin oder im Browser*) | Web-App | Browser-Erweiterung |
|---|:-:|:-:|:-:|:-:|:-:|
| Text S1 / S2 / S3 | ✅ | ✅ | ✅ automatisch im Chat | ✅ | ✅ in jedem Textfeld |
| Dateien und Ordner (.trpf) | ✅ | ✅ | ✅ | ✅ | ✅ |
| 🖼 Datei im Foto verstecken | ✅ | ✅ | ✅ | ✅ | ✅ |
| 🔑 Schlüsselbunde, Fingerabdruck, ▦ Einmal-QR | ✅ | ✅ | ✅ | ✅ | ✅ |
| ⟳ Geräte-Sync (verschlüsselt) | ✅ | ✅ | ✅ | ✅ | ✅ |
| 📡 Live-Funk / Direktverbindung, quantensicherer Schlüsseltausch | ✅ | ✅ | ✅ | ✅ | ✅ (eigener Tab) |
| 🎙 Sprechtaste (Sprachnachrichten) | ✅ | ✅ | ✅ | ✅ | ✅ |
| 🔊 Ton-Dateien (WAV, BFSK/OFDM), Kanaltest | ✅ | ✅ | – | – | – |
| 💽 Laufwerke verschlüsseln (wie BitLocker, auch über/unter BitLocker) | ✅ Windows, Linux** | – | – | – | – |
| ❓ Hilfe mit Kapiteln und Suche | ✅ | ✅ | ✅ | ✅ | ✅ |
| Deutsch / Englisch, 🧩 Erweiterungen | ✅ | ✅ | ✅ | ✅ | ✅ |
| ⟳ Updates automatisch von GitHub (mit Prüfsumme) | ✅ (macOS: Hinweis) | ✅ | ✅ BetterDiscord, im Browser (Vencord: Hinweis) | ✅ | ✅ fester Ordner, von der App aktuell gehalten |

\* **Discord im Browser** (discord.com): Die Browser-Erweiterung startet Tropfen dort von selbst – alles wie im
Discord-Plugin, ohne BetterDiscord oder Vencord. Schlüsselbunde teilt sie mit dem Symbol-Fenster der Erweiterung.

\*\* **Laufwerke** brauchen direkten Zugriff auf Datenträger und Administratorrechte – das erlauben Android, Browser
und Discord grundsätzlich nicht. Unter Windows bindet Tropfen sie über den eingebauten iSCSI-Initiator ein (kein
fremder Treiber). Unter Linux (als root) gehen Container: Tropfen stellt die Platte bereit und zeigt die Befehle
für open-iscsi zum Einbinden. Das Windows-Laufwerk C: selbst geht nicht – dafür BitLocker und Tropfen als Container
obendrauf.

---

## Herunterladen

Alles liegt unter **[Releases](../../releases/latest)** – mit `SHA256SUMS.txt` zum Prüfen.

| Plattform | Datei | Hinweis |
|---|---|---|
| **Windows** 10/11 | `Tropfen-…-windows-x64.msi` (Installer) oder `…-windows-x64-portable.zip` | 32-Bit-Windows: `…-windows-x86…`. SmartScreen: „Weitere Informationen“ → „Trotzdem ausführen“ |
| **macOS** | `Tropfen-…-macos-arm64.dmg` (Apple Silicon) bzw. `…-macos-x64.dmg` (Intel) | öffnen, Tropfen nach „Programme“ ziehen; beim ersten Start Rechtsklick → „Öffnen“ |
| **Linux** | `Tropfen-…-linux-x64.AppImage` oder `.tar.gz` | ausführbar machen und starten |
| **Android** 7–17 | `Tropfen-…-android.apk` (auf dem PC gebaut, eigener Schlüssel) | aufs Handy kopieren und antippen; Updates z. B. mit [Obtainium](https://apps.obtainium.imranr.dev/redirect?r=obtainium://add/https://github.com/chaosmax4-hash/tropfen) |
| **Discord** (BetterDiscord) | `Tropfen.plugin.js` | oder `BD_INSTALLIEREN.bat` aus [`discord/`](discord/) |
| **Discord** (Vencord) | `TropfenDiscord_1_4.zip` | `VENCORD_INSTALLIEREN.bat` baut Vencord mit dem Plugin |
| **Web-App** | – | [chaosmax4-hash.github.io/tropfen](https://chaosmax4-hash.github.io/tropfen/) · [Demo mit Anna & Bert](https://chaosmax4-hash.github.io/tropfen/demo.html) |
| **Browser-Erweiterung** (auch für Discord im Browser) | `Tropfen-Browser-Erweiterung-…-chrome-edge.zip` / `…-firefox.zip` | Entwicklermodus → „Entpackte Erweiterung laden“ → am besten den Ordner `Browser-Erweiterung`, den die Tropfen-App aktuell hält (neben `Tropfen.pyw` bzw. `%LOCALAPPDATA%\Tropfen\Browser-Erweiterung`) |
| **Python** (alle Systeme) | `Tropfen_…zip` (Quelltext mit `Tropfen.pyw`) | `pip install "git+https://github.com/chaosmax4-hash/tropfen"` · Scoop: `scoop bucket add tropfen https://github.com/chaosmax4-hash/tropfen; scoop install tropfen` |

---

## So sieht es aus

### PC (Windows, macOS, Linux)

![Tropfen – Hauptfenster](docs/bilder/app-hauptfenster.png)

Oben die Eingabe, darunter die **Live-Leiste** (Ton-Verbindung in 1–3 Klicks), die Schlüsselbunde und die gespeicherten
Personen. Nach „Encodieren“ steht der Geheimtext in der Ausgabe:

![Tropfen – verschlüsselter Text in der Ausgabe](docs/bilder/app-verschluesselt.png)

<details>
<summary><b>Das ganze Fenster ansehen</b></summary>

![Tropfen – ganzes Hauptfenster](docs/bilder/app-komplett.png)
</details>

**Live-Funk** („Mehr…“): Geräte, eigenes Nachrichtenfeld, Direktverbindung mit Chat, Dateien und 🎙 Sprechtaste.

![Tropfen – Fenster Live-Funk](docs/bilder/app-live-funk.png)

**Hilfe & Dokumentation** – in fünf Teilen geordnet (Loslegen · So geht's · Probleme lösen · Sicherheit & Technik ·
Neues), mit Kapitel-Auswahl und Suche:

![Tropfen – Hilfe mit Kapiteln und Suche](docs/bilder/app-hilfe.png)

### Android

Dieselbe Oberfläche auf dem Handy – Live-Funk über Mikrofon und Lautsprecher, „Teilen → Tropfen“ aus jeder App.

![Tropfen auf Android](docs/bilder/android.png)

| Live-Funk am Handy (Nachricht, 🎙 Sprechtaste) | Hilfe mit Kapitel-Sprung |
|---|---|
| ![Android – Live-Funk und Hilfe](docs/bilder/android-live-hilfe.png) | Die Hilfe ist auch am Handy in Teile und Kapitel geordnet: Kapitel antippen, Tropfen springt hin. |

### Discord-Plugin

Tropfen-Nachrichten werden direkt unter der Nachricht entschlüsselt – Discord selbst sieht nur Geheimtext.

![Discord – entschlüsselte Nachrichten](docs/bilder/discord-chat.png)

| Panel (🔒 je Kanal, Dateien, Bild-Versteck, Sync …) | 📡 Live-Link (Ton über ein virtuelles Kabel, 🎙 Sprechtaste) |
|---|---|
| ![Discord – Tropfen-Panel](docs/bilder/discord-panel.png) | ![Discord – Live-Link](docs/bilder/discord-live-link.png) |

### Web-App und Browser-Erweiterung

| Am PC | Am Handy |
|---|---|
| ![Tropfen Web](docs/bilder/web-app.png) | ![Tropfen Web am Handy](docs/bilder/web-app-handy.png) |

Die Web-App läuft ganz im Browser (auch offline als App installierbar) – nichts geht an einen Server.
Unter **Dateien** lassen sich Dateien verschlüsseln oder **in einem Foto verstecken**:

![Tropfen Web – Dateien und Bild-Versteck](docs/bilder/web-app-dateien.png)

**Ausprobieren ohne Installation:** die Demo zeigt zwei Personen (Anna ↔ Bert), die verschlüsselt schreiben –
links Klartext, in der Mitte das, was ein Mitleser sieht, rechts wieder Klartext:

![Tropfen Web – Demo Anna und Bert](docs/bilder/web-demo.png)

**Browser-Erweiterung** (Chrome, Edge, Firefox): Auf jeder Web-Seite erscheint beim Überfahren eines Geheimtexts
der Knopf „🔓 Tropfen“ – ein Klick, und die Nachricht steht im Klartext daneben. Die Seite selbst bekommt den Klartext nie.
Im Symbol-Fenster gibt es alles wie in der Web-App.

**Discord im Browser:** Auf discord.com startet Tropfen mit der Erweiterung automatisch – 🔒 neben dem Chat-Feld,
empfangene Nachrichten und `.trpf`-Anhänge werden von selbst entschlüsselt, Rechtsklick auf 🔒 öffnet das Panel,
genau wie im Discord-Plugin. Das Rechenwerk läuft in der Erweiterung (Discords Sicherheitsregeln bremsen es nicht);
Schlüsselbunde, die im Symbol-Fenster angelegt werden, sind sofort auch in Discord da.

**📡 Live und ❓ Hilfe auch im Browser:** Web-App und Erweiterung haben dieselbe Ton-Verbindung wie App und Plugin
(Chat, Dateien, 🎙 Sprechtaste, Schlüsseltausch X25519 + ML-KEM-1024) – über Lautsprecher und Mikrofon oder ein
virtuelles Kabel – und dieselbe Hilfe mit allen Kapiteln. Im Discord-Plugin steht die Hilfe im Panel.

| 📡 Live in der Web-App (Nachricht der Tropfen-App empfangen) | ❓ Hilfe in der Web-App (Suche, Kapitel) |
|---|---|
| ![Web-App – Live-Link](docs/bilder/web-live.png) | ![Web-App – Hilfe](docs/bilder/web-hilfe.png) |

![Browser-Erweiterung entschlüsselt in einem Forum](docs/bilder/browser-erweiterung.png)

### Datei im Foto verstecken (alle Plattformen)

Ein Foto rein, eine verschlüsselte Datei rein – heraus kommt ein Foto, das ganz normal aussieht. Nur wer den
Schlüsselbund hat, holt die Datei wieder heraus. Geht am PC, am Handy, im Discord-Plugin und in der Web-App.

![Datei im Foto verstecken](docs/bilder/bild-versteck.png)

---

## In 5 Minuten loslegen

1. **Eigene Schlüssel:** „Alles neu erzeugen…“ – Tropfen würfelt alle Geheimnisse und speichert den Schlüsselbund.
   Solange die roten Standardwerte drinstehen, ist nichts geheim.
2. **Person anlegen:** „Aktuellen speichern als…“ (z. B. „Anna“).
3. **Weitergeben:** persönlich, per USB-Stick, als ▦ Einmal-QR oder automatisch beim ersten „▶ Live verbinden“.
   Danach den **Fingerabdruck** vergleichen.
4. **Schreiben:** Text eingeben → „Encodieren“ → Geheimtext kopieren und verschicken.
5. **Lesen:** Geheimtext einfügen (oder „Aus Zwischenablage entschlüsseln“) → „Decodieren“.

Ausführlich: Knopf **„Hilfe / Dokumentation“** im Programm (oder F1) – vierzig Kapitel, mit Suche. Dieselbe Hilfe
steht im Discord-Plugin („❓ Hilfe & Dokumentation“) und in Web-App und Erweiterung (Tab „❓ Hilfe“).

## Live-Funk und Sprachnachrichten

* **Live-Leiste:** „Hören von“ / „Senden an“ wählen → beide Seiten **„▶ Live verbinden“** → beim ersten Mal den
  6-stelligen Vergleichscode vorlesen → schreiben, Dateien schicken, sprechen.
* **🎙 Sprechtaste:** gedrückt halten und sprechen, loslassen = senden (am Handy: antippen, sprechen, nochmal antippen).
  Die Gegenstelle spielt die Nachricht sofort ab (≈ 4 KB je Sekunde, bis 60 Sekunden).
* **Über Discord oder Spiele:** „Als Spiel-Mikrofon…“ richtet ein virtuelles Kabel (VB-CABLE) ein; die
  **🧭 Einrichtungshilfe** prüft den Weg mit Prüftönen. Das Discord-Plugin hat denselben Live-Link.
* **Im Browser:** Web-App und Erweiterung haben den Tab **📡 Live** – über Lautsprecher und Mikrofon (z. B. Handy
  daneben legen) oder ein virtuelles Kabel. Alle Versionen verbinden sich miteinander.
* **Tempo und Fehlerschutz** passen sich je Richtung selbst an; „Qualitätstest“ misst neu. Fehlerschutz **1/3** ist der
  robusteste (für sehr schwache Verbindungen).

## Sicherheit in Kürze

| Stufe | Verfahren | Wofür |
|---|---|---|
| S1 | Verschleierung (Lexikon, Permutation, Digraph, Feistel) | nur gegen neugierige Blicke |
| S2 | XChaCha20-Poly1305, Schlüssel aus Argon2id + scrypt | echte Verschlüsselung, schnell |
| S3 | SHAKE256 → XChaCha20-Poly1305 → AES-256, HMAC-SHA-512, zufälliges Salt | Hochsicherheit (empfohlen) |

* Schlüsseltausch der Direktverbindung: hybrid X25519 + ML-KEM-1024 (NIST-Stufe 5; mit älteren Gegenstellen ML-KEM-768),
  mit Vergleichscode – sicher, solange eines von beiden hält.
* **Quantenrechner** (NSA/CISA-Aufruf vom Dezember 2026): Text, Dateien, Bild-Versteck und Sync sind rein symmetrisch
  (256-Bit-Schlüssel: XChaCha20, AES-256, SHAKE256) und nicht betroffen; der Schlüsseltausch ist post-quantensicher.
  Am sichersten: Schlüsselbund persönlich weitergeben, Stufe 3, eigene gewürfelte Schlüssel. Hilfe, Kapitel 23.
* Geräte-Sync: nur verschlüsselt (Argon2id + XChaCha20-Poly1305) – am Ablageort liegen keine lesbaren Schlüssel.
* Alle Formate offen beschrieben: [docs/SPEC.md](docs/SPEC.md) mit Testvektoren; Builds reproduzierbar:
  [docs/REPRODUZIERBAR.md](docs/REPRODUZIERBAR.md).
* Ehrlich: geprüft gegen Testvektoren und zwischen allen Versionen, **nicht unabhängig auditiert**.

## Häufige Fragen

* **Entschlüsseln klappt nicht?** Beide brauchen denselben Schlüsselbund – Fingerabdruck vergleichen; Text vollständig kopiert?
* **Live verbindet nicht?** Hat die Gegenstelle Live an? Richtige Geräte? 🧭 Einrichtungshilfe benutzen; in Discord/Spiel
  Rauschunterdrückung, Echo und automatische Lautstärke aus.
* **Bild-Versteck nicht gefunden?** Das Bild wurde unterwegs neu komprimiert – die Originaldatei schicken.
* **Android „App nicht installiert“?** Andere Signatur: Schlüsselbunde exportieren, alte App deinstallieren, neue installieren.
  Die APKs im Release sind auf dem PC mit dem Tropfen-Schlüssel gebaut – Updates installieren sich darüber.
* **Ist Tropfen sicher gegen Quantenrechner?** Text, Dateien und Sync ja (256-Bit-Schlüssel, rein symmetrisch); der
  Schlüsseltausch der Direktverbindung ist hybrid mit ML-KEM-1024. Am besten beide Seiten auf dem neuesten Stand.
* **Brauche ich Internet?** Nein. Alles läuft auf deinem Gerät – auch die Web-App, wenn sie einmal geladen war.
  Internet braucht nur der Geräte-Sync (und der schickt nur Verschlüsseltes).
* **Wo liegen meine Schlüssel?** Nur auf deinem Gerät (PC/Android: Einstellungsordner, Browser: Speicher der Seite,
  Discord: Plugin-Daten) – **unverschlüsselt**. Gerät mit Passwort/Bildschirmsperre schützen.
* **Wie bleibt Tropfen aktuell?** Von selbst: beim Start und alle 6 Stunden schaut Tropfen nach dem neuesten Release,
  lädt es im Hintergrund, prüft die Prüfsumme und spielt es still ein (Windows, Linux, Android, Python-Fassung,
  BetterDiscord-Plugin, Web-App). Die Browser-Erweiterung (auch für Discord im Browser) liegt in einem festen Ordner,
  den die Tropfen-App aktuell hält – Chrome/Edge übernimmt ihn beim nächsten Start. macOS und Vencord melden neue
  Versionen mit Download-Link.
* **Ich habe den Schlüsselbund verloren.** Dann lässt sich nichts mehr entschlüsseln – es gibt keine Hintertür.
  Darum: Schlüsselbund als Datei sichern (z. B. USB-Stick) oder Geräte-Sync nutzen.
* Mehr: Hilfe im Programm, Kapitel 19 „Häufige Fragen und Probleme lösen“.

## Dokumentation

| | |
|---|---|
| [LIESMICH.txt](LIESMICH.txt) | Anleitung für die PC-App, alle Neuerungen |
| [android/LIESMICH_ANDROID.txt](android/LIESMICH_ANDROID.txt) | Android-App (Installieren, Bauen) |
| [discord/LIESMICH.txt](discord/LIESMICH.txt) | Discord-Plugin (BetterDiscord/Vencord), Live-Link |
| [docs/](docs/README.md) | Spezifikation, Erweiterungen, Live-Link auf macOS/Linux, reproduzierbare Builds, Bilder |

## Für Entwickler

```bash
python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow
python Tropfen.pyw                     # PC-App starten (Python 3.9 oder neuer)
python tests/run_all.py --schnell      # alle Python-Prüfungen
cd discord && npm install && npm test  # Plugin, Web-App, Erweiterung bauen und alle JS-Prüfungen
```

`tropfen/` Kern und PC-App · `android/` Android (Chaquopy + tkweb) · `discord/` Plugin, Web-App, Erweiterung (Quellen) ·
`web/`, `browser-extension/` gebaute Fassungen · `tests/`, `discord/test/` Prüfungen · `packaging/` Installer · `docs/` Dokumentation.
Jede Version baut GitHub automatisch für PC, Web und Discord (Actions). Die Android-APK wird nur auf dem PC gebaut
(Paket „APK selbst bauen“) und unverändert ans Release gehängt.

## Rechtliches / Hinweise

* **Lizenz:** [MIT](LICENSE) – frei nutzbar, veränderbar und weitergebbar, auch kommerziell.
* **Keine Gewähr:** Tropfen wird ohne jede Garantie bereitgestellt. Die Verschlüsselung wurde gegen Testvektoren und
  zwischen allen Versionen geprüft, aber **nicht von unabhängiger Seite auditiert**. Für Leib-und-Leben-Geheimnisse
  bitte zusätzlich etablierte Werkzeuge (z. B. Signal) nutzen.
* **Discord:** Client-Mods wie BetterDiscord und Vencord verstoßen gegen die Discord-Nutzungsbedingungen. Nutzung auf eigenes Risiko.
* **Funk:** Im Amateurfunk sind verschlüsselte Aussendungen verboten; auf PMR446, Freenet und CB sind Datenaussendungen je nach
  Land und Kanal eingeschränkt. Vor dem Senden die Regeln deines Landes prüfen.
* **Export:** Tropfen ist frei veröffentlichte Open-Source-Kryptografie. Wer Tropfen in andere Länder weitergibt oder dort
  nutzt, ist selbst für die Einhaltung der dortigen Gesetze verantwortlich.
* **Standard-Schlüssel** (A1B2C3D4 / DULLUNGEN / DACHADUS / ÖLLERS55) sind öffentlich – nur Tarnung, keine Geheimhaltung.

---

## English

**Tropfen encrypts text, files, pictures and sound – on PC, phone, in Discord and in the browser.** Only someone with the
same keyring can read the result. Send it any way you like: as a chat message, as a file, invisibly hidden in a photo,
as a sound file or live through a radio, a cable or a voice chat – now also as a 🎙 voice message.

![Tropfen – main window in English](docs/bilder/app-main-window-en.png)

* **Three stages:** S1 obfuscation · S2 XChaCha20-Poly1305 · S3 high security (SHAKE256 → XChaCha20 → AES-256,
  Argon2id 320 MiB + scrypt, HMAC-SHA-512).
* **Encrypt drives like BitLocker** (Windows; containers on Linux via open-iscsi): whole disks, USB sticks or
  containers with XTS-AES-256; existing NTFS drives without losing data, in the background; also above or below
  BitLocker – no third-party driver.
* **Files and folders** of any size, **hide a file in a picture**, **keyrings per person** with fingerprint, one-time QR
  and encrypted device sync.
* **Live radio / direct link** over a radio, an audio cable or Discord voice: chat, files, key exchange (X25519 +
  ML-KEM-1024), **talk key** for voice messages, adaptive speed and error protection (1/3 … 5/6).
* **Platforms:** PC (Windows, macOS, Linux), Android, Discord plugin (BetterDiscord / Vencord), web app
  ([Tropfen Web](https://chaosmax4-hash.github.io/tropfen/)) and browser extension, which also brings the full plugin to
  **Discord in the browser** (discord.com) automatically – all byte-compatible. Live link,
  talk key and the full help are on every platform (sound files/WAV: PC and Android).
* **Quantum computers:** text, files and sync are purely symmetric (256-bit keys) and not affected; the direct-link key
  exchange is hybrid X25519 + ML-KEM-1024 (NIST level 5).
* **Always up to date:** at start and every 6 hours Tropfen fetches the newest release in the background, checks the
  checksum and installs it silently (Windows, Linux, Android, Python version, BetterDiscord plugin, web app, and the
  browser extension in a fixed folder kept current by the app); macOS and Vencord show a download note.
* **Offline:** everything runs on your device; only device sync uses the internet (and only sends encrypted data).
* **Language:** German and English (automatic, like the system); more languages via language files.
* **Help:** button “Help / documentation” (F1) – organised in parts with chapter selection and search; the same help is in
  the Discord plugin and in the web app / browser extension:

![Tropfen – help in English](docs/bilder/app-help-en.png)

* **Downloads:** [Releases](../../releases/latest) – MSI/portable (Windows 64/32 bit), dmg (Apple Silicon/Intel), AppImage,
  APK (built on the author's PC with the Tropfen key), plugin, web app, extension, with `SHA256SUMS.txt`.
* **Spec:** [docs/SPEC.md](docs/SPEC.md) with test vectors in `tests/vectors/tropfen-vectors.json`.
* **License:** [MIT](LICENSE). Provided "as is", without warranty. The cryptography is tested against test vectors and
  across all versions but has **not been independently audited**.
* **Discord:** client mods (BetterDiscord, Vencord) violate Discord's Terms of Service – use at your own risk.
* **Radio:** encrypted transmissions are prohibited on amateur radio; data on PMR446/Freenet/CB is restricted depending on country.
* **Export:** publicly available open-source cryptography; you are responsible for complying with the laws where you use or
  distribute it.
