# Tropfen

[![Neueste Version](https://img.shields.io/github/v/release/chaosmax4-hash/tropfen?label=Version)](../../releases/latest)
[![Prüfungen](https://github.com/chaosmax4-hash/tropfen/actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
[![Lizenz: MIT](https://img.shields.io/badge/Lizenz-MIT-green.svg)](LICENSE)

**Verschlüsselung für Nachrichten, Dateien, Ordner und Laufwerke – am PC, auf dem Handy, in Discord und im Browser.**
Tropfen macht aus einem Text einen Code, den nur lesen kann, wer denselben Schlüsselbund hat. Verschicken kannst du ihn, wie du
willst: als Chat-Nachricht, als Datei, versteckt in einem Foto, als Ton oder live über Funkgerät, Audiokabel oder Sprach-Chat.

**[Herunterladen](../../releases/latest)** · **[Im Browser öffnen](https://chaosmax4-hash.github.io/tropfen/)** ·
**[Demo ausprobieren](https://chaosmax4-hash.github.io/tropfen/demo.html)** · **[Fragen](#häufige-fragen)** ·
*[English](README.md)*

![Tropfen – die Seite „Nachricht“](docs/bilder/app-nachricht.png)

---

## Was kann Tropfen?

| | |
|---|---|
| **Nachrichten** | verschlüsseln, kopieren, verschicken – einfügen, entschlüsseln, lesen. Den passenden Schlüsselbund findet Tropfen selbst |
| **Dateien und Ordner** | jede Art und Größe, immer mit allen drei Schichten; auch Name, Größe und Datum sind verschlüsselt |
| **Für mehrere** | eine Datei für bis zu 128 Schlüsselbunde; auf Wunsch mit Ablaufdatum, Notiz und verborgener Größe. Nachrichten können von selbst verschwinden oder nur einmal aufgehen |
| **Fehlerschutz** | Dateien tragen Zusatzdaten, damit repariert Tropfen kaputte Stellen von selbst – auf einem alten USB-Stick oder nach einem abgebrochenen Download |
| **Prüfen und retten** | sagt, ob verschlüsselte Dateien noch heil sind, und holt heraus, was nicht kaputt ist |
| **In Teilen** | große Dateien aufgeteilt für Discord, E-Mail oder alte USB-Sticks; zum Öffnen genügt ein Klick auf irgendeinen Teil |
| **Laufwerke und Ordner wie mit BitLocker** | USB-Sticks, Festplatten, einzelne Ordner oder Container-Dateien; vorhandene Daten bleiben (Windows, Linux). Verschlüsselte Sticks gehen auch am Handy und auf dem Mac auf |
| **Laufwerk-Dateien, überall** | ein Tresor in einer einzigen Datei (`.tlw`): anlegen, ansehen und ändern am PC, auf dem Mac, am Handy, im Browser und in Discord, ohne Administratorrechte |
| **Geheimfach** | ein zweites, verstecktes Laufwerk im freien Platz eines verschlüsselten, mit eigenem Schlüsselbund |
| **Im Foto verstecken** | die verschlüsselte Datei steckt in einem Bild, das ganz normal aussieht |
| **Schlüsselbunde** | einer je Person oder Gruppe, mit Fingerabdruck zum Vergleichen; weitergeben per Einmal-QR, Geräte-Sync oder Datei |
| **Für den Notfall** | einen Schlüsselbund auf mehrere Personen aufteilen, zum Beispiel so, dass 3 von 5 ihn wiederherstellen; Schlüssel auf Papier drucken und von einem Foto wieder einlesen; Gelöschtes bleibt 30 Tage im Papierkorb |
| **Entsperren** | mit Passwort, Benutzerkonto, Windows Hello, Fingerabdruck oder einem Sicherheitsschlüssel wie YubiKey |
| **Unterschrift** | zeigt, wer von allen mit demselben Schlüsselbund etwas geschrieben hat |
| **Von überall sperren** | Symbol neben der Uhr, eine Taste, die in jedem Programm gilt, eine Kachel am Handy, ein Tastenkürzel im Browser |
| **Live-Funk** | zwei Geräte verbinden sich über Ton – Funkgerät, Kabel oder Sprach-Chat: Chat, Dateien und Sprachnachrichten |
| **Ton-Dateien** | Nachrichten und kleine Dateien als Ton (WAV) für Funkgeräte, mit Kanaltest |
| **Discord** | Plugin für BetterDiscord und Vencord: Nachrichten werden automatisch ver- und entschlüsselt |
| **Messenger im Browser** | die Erweiterung liest und schreibt verschlüsselt gleich im Chat von WhatsApp Web, Telegram Web, Slack, Teams und anderen |
| **In jedem Programm, PC und Handy** | irgendwo Text kopieren und deine Taste drücken (PC) oder die Kachel „Kopierter Text“ antippen (Android): Tropfen liest einen Code gleich dort oder macht aus deinem Text einen Code. In vielen Android-Apps steht „Tropfen“ auch im Menü über markiertem Text |
| **Sprachen** | Deutsch, Englisch, Chinesisch (简体中文) und Japanisch (日本語) – auch die ganze Hilfe |

Alle Fassungen verstehen sich: Was der PC verschlüsselt, öffnen auch das Handy, das Plugin und der Browser.

### Was gibt es wo?

| | PC-App | Android-App | Discord-Plugin | Web-App | Browser-Erweiterung |
|---|:-:|:-:|:-:|:-:|:-:|
| Nachrichten, Dateien und Ordner jeder Größe, Pause | ja | ja | ja | ja | ja |
| Laufwerk-Dateien (`.tlw`) mit Geheimfach: anlegen, ansehen, ändern | ja | ja | ja | ja | ja |
| Fehlerschutz, Dateien prüfen und retten, im Foto verstecken | ja | ja | ja | ja | ja |
| Schlüsselbunde, Einmal-QR, Geräte-Sync, Koppeln | ja | ja | ja | ja | ja |
| Unterschriften, Dateien in Teilen, Schlüsselbund wechseln und aufteilen, Papierkorb | ja | ja | ja | ja | ja |
| Dateien für mehrere, Ablaufdatum, Notiz, verborgene Größe, Notfallkarten | ja | ja | ja | ja | ja |
| Zusatz-Schichten, von selbst sperren, Zwischenablage leeren | ja | ja | ja | ja | ja |
| Wartezeit nach falschen Passwörtern, Protokoll, einfache Ansicht, Dateien zu einem Schlüsselbund finden | ja | ja | ja | ja | ja |
| Von überall sperren | Symbol und Taste | Kachel | Alt + L | Alt + L | Alt + Umschalt + L in jedem Tab |
| Entsperren mit Fingerabdruck, Gesicht oder Sicherheitsschlüssel | ja (macOS und Linux: Sicherheitsschlüssel) | ja (ab Android 11) | ja | ja | ja |
| Live-Funk mit Chat, Dateien und Sprachnachrichten | ja | ja | ja | ja | ja |
| Sicherheits-Übersicht, Hilfe, vier Sprachen | ja | ja | ja | ja | ja |
| Automatische Updates | ja | ja | ja (Vencord: Hinweis) | ja | ja, über die PC-App |
| Ton-Dateien (OFDM, BFSK), Bits und Kanaltest | ja | ja | ja | ja | ja |
| Gleich in anderen Programmen lesen und schreiben | jedes Programm, mit einer Taste | jede App, mit einer Kachel oder dem Menü über markiertem Text | Chats in Discord | „Teilen“ (auf Android installiert) | Discord, andere Messenger, jedes Textfeld |
| Eigener Sync-Server | betreiben und benutzen | betreiben und benutzen | benutzen | benutzen | benutzen |
| Große Dateien nach einem Absturz fortsetzen | ja | ja | – | – | – |
| An einem fremden Gerät nichts zurücklassen | Reisemodus (USB-Stick) | – | – | „Nichts speichern“ | – |
| Ganz verschlüsselte USB-Sticks öffnen | Windows, Linux, macOS | ja | – | – | – |
| Laufwerke einbinden, Ordner wie mit BitLocker | Windows, Linux | – | – | – | – |

* **Sehr große Dateien**: Alle Fassungen arbeiten Stück für Stück, darum geht jede Größe. Browser und Discord brauchen so viel freien
  Platz auf der Festplatte, wie das Ergebnis groß ist. Ein verschlüsselter Ordner kommt dort als ZIP-Datei zurück; in Chrome und Edge
  lässt er sich auch gleich in einen Ordner auspacken.
* **Discord im Browser** (discord.com): Dort startet die Browser-Erweiterung Tropfen von selbst, genau wie das Plugin.
* **Laufwerke einbinden** braucht direkten Zugriff auf Datenträger. Handys, Browser, Discord und macOS erlauben das Programmen nicht;
  Laufwerk-Dateien gehen dort in Tropfen selbst auf, am Handy und auf dem Mac auch ganze verschlüsselte USB-Sticks. Ganze Laufwerke
  und USB-Sticks verschlüsselt man unter Windows, sie gehen aber auch unter Linux auf; Container-Dateien und Ordner gehen auf beiden.
  Das Windows-Laufwerk C: selbst kann nur BitLocker verschlüsseln.

---

## Herunterladen

Alles liegt unter **[Releases](../../releases/latest)**.

| System | Datei | So startest du |
|---|---|---|
| **Windows** 10/11 | `Tropfen-…-windows-x64.msi` oder `…-windows-x64-portable.zip` | Doppelklick. Fragt SmartScreen: „Weitere Informationen“ → „Trotzdem ausführen“. Für 32-Bit-Windows: `…-windows-x86…` |
| **macOS** 11 oder neuer | `Tropfen-…-macos-arm64.zip` (Apple Silicon), `…-macos-x64.zip` (Intel, ab 10.15) | Doppelklick auf das Zip, Tropfen nach „Programme“ ziehen und öffnen. Beim ersten Mal weigert sich macOS: Systemeinstellungen → Datenschutz & Sicherheit → „Dennoch öffnen“ |
| **Linux** | `Tropfen-…-linux-x64.AppImage`, `.deb` (Debian, Ubuntu, Mint) oder `.tar.gz` | AppImage: ausführbar machen und starten. `.deb`: Doppelklick oder `sudo apt install ./Tropfen-…deb` (ab Ubuntu 22.04, Debian 12, Fedora 36) |
| **Android** 7 oder neuer | `Tropfen-…-android.apk` (sehr alte Handys: `…-android-32bit.apk`) | Auf dem Handy antippen und die Installation erlauben. Tropfen hält sich selbst aktuell; mit [Obtainium](https://github.com/ImranR98/Obtainium) einfach `github.com/chaosmax4-hash/tropfen` eintragen |
| **BetterDiscord** | `TropfenDiscord_….zip` | `BD_INSTALLIEREN.bat` doppelklicken (Mac, Linux: `BD_INSTALLIEREN.sh`) |
| **Vencord** | `TropfenDiscord_….zip` | `VENCORD_INSTALLIEREN.bat` doppelklicken (Mac, Linux: `VENCORD_INSTALLIEREN.sh`) |
| **Browser** | – | [chaosmax4-hash.github.io/tropfen](https://chaosmax4-hash.github.io/tropfen/) – nichts zu installieren, einmal geladen auch ohne Internet |
| **Browser-Erweiterung** | `Tropfen-Browser-Erweiterung-…zip` | Auspacken → Chrome/Edge: Erweiterungen → Entwicklermodus → „Entpackte Erweiterung laden“; Firefox ab 128: `about:debugging` |
| **Python** 3.9 oder neuer | `Tropfen_….zip` | `python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow fido2`, dann `Tropfen.pyw` doppelklicken |

`SHA256SUMS.txt` enthält die Prüfsummen. `UNTERSCHRIFT.txt` ist die Unterschrift für die automatischen Updates; sie entsteht auf dem
eigenen PC des Autors. Hat dein Tropfen die erste unterschriebene Fassung gesehen, kann dir selbst jemand, der das GitHub-Konto
übernimmt, kein falsches Update mehr unterschieben
([so funktioniert es](docs/SPEC.md#7c-signed-updates-397)).

---

## In fünf Minuten startklar

1. **Schlüsselbund anlegen:** Seite „Schlüssel“ → „Neuer Schlüsselbund…“ → einen Namen eingeben, zum Beispiel „Anna“. Tropfen
   würfelt alle vier Schlüssel.
2. **Weitergeben:** „Einmal-QR…“ (das Handy scannt, du sagst den Code am Telefon), „Geräte-Sync…“ für deine eigenen Geräte oder
   „In Datei speichern…“, zum Beispiel auf einen USB-Stick. Am sichersten ist ein Treffen.
3. **Vergleichen:** Der Fingerabdruck auf der Seite „Schlüssel“ ist bei beiden gleich.
4. **Schreiben:** Seite „Nachricht“ → „Anna“ wählen → Text eintippen → „Verschlüsseln“ → „Kopieren“ → verschicken.
5. **Lesen:** den empfangenen Code kopieren → „Einfügen und entschlüsseln“.

Solange „Standard (öffentlich bekannt)“ gewählt ist, ist nichts geheim: Diese Schlüssel stehen im Programm. Sie sind nur zum
Ausprobieren da. Die ganze Hilfe ist im Programm eingebaut – Knopf „Hilfe“ oder F1.

---

## So sieht es aus

![So funktioniert Tropfen](docs/bilder/so-funktionierts.png)

### PC

Sieben Seiten statt eines langen Fensters. Hell und dunkel, scharf auf hochauflösenden Bildschirmen, mit einstellbarer Schriftgröße.

| Laufwerke | Was, wo und wie viel |
|---|---|
| ![Das Fenster „Laufwerke“](docs/bilder/app-laufwerke.png) | ![Das Laufwerk auswählen](docs/bilder/app-laufwerk-waehlen.png) |

| Dateien | Schlüssel |
|---|---|
| ![Die Seite „Dateien“](docs/bilder/app-dateien.png) | ![Die Seite „Schlüssel“](docs/bilder/app-schluessel.png) |

| Einstellungen mit der Sicherheits-Übersicht | Hilfe |
|---|---|
| ![Die Seite „Einstellungen“](docs/bilder/app-einstellungen.png) | ![Das Hilfe-Fenster](docs/bilder/app-hilfe.png) |

### Android

Dieselbe App, für das Handy angeordnet. „Teilen → Tropfen“ geht aus jeder anderen App.

![Tropfen auf Android](docs/bilder/android.png)

### Discord

Discord selbst sieht nur den Code. Der Klartext steht direkt unter der Nachricht, nur für dich sichtbar.

| Im Chat | Das Tropfen-Fenster |
|---|---|
| ![Entschlüsselte Nachrichten im Chat](docs/bilder/discord-chat.png) | ![Das Tropfen-Fenster in Discord](docs/bilder/discord-panel.png) |

### Web-App und Browser-Erweiterung

| Am PC | Am Handy |
|---|---|
| ![Tropfen Web-App](docs/bilder/web-pc.png) | ![Tropfen Web-App am Handy](docs/bilder/web-handy.png) |

Die Web-App läuft ganz im Browser; nichts geht an einen Server. Die [Demo](https://chaosmax4-hash.github.io/tropfen/demo.html) zeigt
zwei Leute, die sich schreiben – und was jemand dazwischen sieht:

![Demo mit Anna und Bert](docs/bilder/web-demo.png)

Die Erweiterung läuft nur auf Websites, die du erlaubst: Website öffnen, auf das Tropfen-Symbol klicken, „Auf dieser Website
erlauben“. Dann gibt es dort ein Schloss an den Textfeldern und einen Knopf, der Codes auf der Seite entschlüsselt. Den
entschlüsselten Text bekommt die Website nie.

---

## Sicherheit in Kürze

| Schicht | Was es ist | Wozu |
|---|---|---|
| S1 | Tropfens eigenes Alphabet: Wörterbuch, Vertauschen, Digraphen, Feistel-Netz | Tarnung – allein schützt es nicht |
| S2 | XChaCha20-Poly1305, Schlüssel aus Argon2id und scrypt | echte Verschlüsselung, schnell |
| S3 | SHAKE256, XChaCha20-Poly1305 und AES-256 hintereinander, HMAC-SHA-512 | höchste Sicherheit, voreingestellt – bei Dateien und Laufwerken immer |

* Verschlüsselt wird immer in dieser Reihenfolge: S1 → S2 → S3. Das gilt für Nachrichten, Dateien, Laufwerke, Direktverbindung,
  Geräte-Sync und Einmal-QR.
* Deine Schlüssel bleiben auf deinem Gerät. „Schützen…“ verschlüsselt sie dort, mit Benutzerkonto, Passwort,
  Fingerabdruck oder Sicherheitsschlüssel.
* Quantenrechner: Nachrichten, Dateien, Laufwerke und Sync benutzen nur symmetrische Verfahren mit 256-Bit-Schlüsseln. Der
  Schlüsseltausch beim Live-Verbinden kombiniert X25519 mit ML-KEM-1024.
* Zusatz-Schichten: Auf Wunsch liegen über S3 noch vier Verfahren – Kalyna, Kuznyechik, SM4 und ARIA –, oder alle neun: dazu Camellia,
  SEED, LEA, Serpent und Twofish. Jedes hat einen eigenen Schlüssel. Hätte eines davon eine Hintertür, schützen die anderen weiter.
* Die Unterschrift (Ed25519) steckt in der Verschlüsselung; von außen sieht man sie nicht. Einem großen Quantenrechner hielte sie nicht
  stand. Fälschen könnte er sie aber nur mit deinem Schlüsselbund, und lesen könnte er trotzdem nichts.
* Alle Formate sind offen beschrieben, mit Testwerten: [docs/SPEC.md](docs/SPEC.md) (Englisch).
* Ehrlich: Tropfen ist gegen amtliche Testwerte und zwischen allen Fassungen geprüft, aber **nicht von unabhängigen Fachleuten**.
  Gegen ein Schadprogramm auf deinem eigenen Gerät hilft keine Verschlüsselung.

## Häufige Fragen

* **Es lässt sich nicht entschlüsseln.** Haben beide denselben Schlüsselbund? Vergleicht den Fingerabdruck. Wurde der Code ganz kopiert?
* **Live verbindet sich nicht.** Hat die andere Seite Live an? „Einrichten und testen…“ prüft den Weg. In Discord oder einem Spiel
  Rauschunterdrückung, Echo-Unterdrückung und automatische Lautstärke ausschalten.
* **Im Bild wird nichts gefunden.** Unterwegs wurde es verkleinert oder neu gespeichert. Lass dir das Original schicken.
* **Android meldet „App nicht installiert“.** Die neue APK hat eine andere Unterschrift. Schlüsselbunde in Dateien speichern, alte App
  deinstallieren, neue installieren.
* **Brauche ich Internet?** Nein. Nur der Geräte-Sync und die Updates benutzen es.
* **Schlüsselbund verloren.** Dann lässt sich nichts mehr entschlüsseln, eine Hintertür gibt es nicht. Bewahre eine Kopie auf einem
  USB-Stick auf oder nutze den Geräte-Sync.
* **Wie funktionieren die Updates?** Tropfen sieht beim Start und alle 6 Stunden nach neuen Versionen, lädt sie im Hintergrund, prüft
  Prüfsumme und Unterschrift und spielt sie beim Beenden ein. Abschalten geht unter „Einstellungen“.

Mehr Antworten: Hilfe im Programm, Kapitel 19 und 20.

## Dokumentation

| | |
|---|---|
| Hilfe im Programm | alles Schritt für Schritt, in vier Sprachen |
| [LIESMICH.txt](LIESMICH.txt) | Kurzanleitung für die Python-Fassung |
| [docs/SPEC.md](docs/SPEC.md) | alle Formate Byte für Byte, mit Testwerten (Englisch) |
| [docs/TECHNIK.md](docs/TECHNIK.md) | Funkmodem, Schlüsselableitung, Aufbau des Programms |
| [docs/VERLAUF.md](docs/VERLAUF.md) | was in älteren Versionen neu war |
| [docs/](docs/README.md) | Erweiterungen, eigene Sprachen, Live-Funk auf macOS und Linux, reproduzierbare Builds |
| [discord/LIESMICH.txt](discord/LIESMICH.txt), [android/LIESMICH_ANDROID.txt](android/LIESMICH_ANDROID.txt) | Plugin und Handy-App im Einzelnen |

## Für Entwickler

```bash
python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow
python Tropfen.pyw                     # App starten
python tests/run_all.py --schnell      # die schnellen Python-Prüfungen
cd discord && npm install && npm test  # Plugin, Web-App, Erweiterung: bauen und alle Prüfungen
```

`tropfen/` Kern und App · `android/` Handy-App (Chaquopy + tkweb) · `discord/` Plugin, Web-App und Erweiterung (Quellen) ·
`web/`, `browser-extension/` fertige Fassungen · `tests/`, `discord/test/` Prüfungen · `packaging/` Pakete · `docs/` Dokumentation.

GitHub baut nie ein Paket. Es lässt die Prüfungen laufen und probiert die fertigen Dateien auf Windows, Linux, macOS und Android aus. Die
Pakete entstehen anderswo mit [`packaging/`](packaging/selbst-bauen) und werden auf dem PC des Autors unterschrieben, nur dort liegt der Schlüssel.

## Rechtliches

* **Lizenz:** [MIT](LICENSE) – frei benutzen, ändern und weitergeben, auch gewerblich. Ohne Gewähr.
* **Discord** erlaubt veränderte Programme wie BetterDiscord und Vencord offiziell nicht. Benutzung auf eigenes Risiko.
* **Funk:** Im Amateurfunk ist Verschlüsseln verboten. Bei PMR446, Freenet und CB hängt es vom Land ab, ob Datenfunk erlaubt ist.
* **Gesetze zu Verschlüsselung** sind von Land zu Land verschieden. Wer Tropfen weitergibt oder anderswo benutzt, muss sich selbst daran halten.
* **Standard-Schlüssel** (A1B2C3D4 / DULLUNGEN / DACHADUS / ÖLLERS55) sind öffentlich – nur zum Ausprobieren.
