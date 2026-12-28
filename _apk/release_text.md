**Trial upload.** GitHub is trying out these files right now. The normal version is always under [Latest](https://github.com/chaosmax4-hash/tropfen/releases/latest).

This is the finished 3.9.7 (build 2026-12-28 18:00 UTC). It replaces every 3.9.7 before it. Tropfen updates by itself, even though the number stays the same. Only the very first 3.9.7 of 21 December does not notice it: there, please install this one by hand.

**Please update the phone app.** In older builds the lock screen on the phone did not hide everything: texts behind it stayed readable. Now it covers all of it.

**Please update both sides.** This build opens older messages, files and drives, but older versions cannot open what this build encrypts.

**Windows: please close the window “Encrypt drives” before you install by hand.** Older builds closed it by themselves, and your open drives with it. The automatic update waits for you.

## What is new

- **New interface on every device.** Clear pages instead of one long window, light and dark, sharp on 4K screens. All texts are rewritten, in English, German, Chinese and Japanese. The help too.
- **Encrypt drives, USB sticks and single folders like with BitLocker** (Windows and Linux). You pick the drive from a list with letter, name and size. Your data stays, and you can keep working meanwhile. Only the used space and everything new is encrypted, so a big empty disk no longer takes days. You decide where the recovery key goes. Every sector goes through S1, S2 and S3. Tropfen warns you if a disk is failing, and a gentle mode lets other programs go first.
- **Drive files on every device.** A drive file (`.tlw`) is a safe in a single file. You can now create, view and change it on the PC, on a Mac, on the phone, in the browser and in Discord, without administrator rights. On Windows and Linux you can also mount it as a real drive.
- **Files of any size everywhere,** in the browser and in Discord too. Long jobs can be paused; in the app, encrypting a big file even continues after a crash or a power cut.
- **Right inside other programs, on the PC and the phone.** Copy text anywhere and press the key you chose (PC) or tap the new tile “Copied text” (Android): a small window reads a code right there, or turns your text into a code for pasting. In many Android apps, “Tropfen” is also in the menu above selected text. In the browser extension it is Alt + Shift + K.
- **Encrypted USB sticks on the phone and on the Mac.** A stick you encrypted as a whole on Windows now also opens there: plug it in, page “Drives”, “Open USB stick…”. If Android or macOS offers to format it, say no.
- **Lock everything from anywhere.** Icon next to the clock, a key that works in every program, a tile on the phone, Alt + Shift + L in any browser tab, Alt + L in Discord.
- **Hidden compartment.** The free space of an encrypted drive can hold a second, hidden drive with its own keyring. The keyring you enter decides which one opens; from outside there is only random data. The help (chapter 8) explains the steps and the limits.
- **Files, folders and drives always use all three layers:** S1, then S2, then S3. There is no weaker setting for them any more.
- **Error protection for files,** as with sound. Files carry extra data (20 % by default, you can choose). If something breaks on an old USB stick or a download stops early, Tropfen repairs it by itself.
- **Encrypted folders come out as folders again** in the browser and in Discord too (as a ZIP file).
- **Sound files in the browser and in Discord.** The new page “Sound” turns a message or a file into an encrypted sound file and reads recordings, just like the PC app. A channel test shows how much a voice channel lets through.
- **Check and rescue files.** Tropfen finds damaged .trpf files, tells you which keyring fits and gets out what is still intact.
- **Signatures.** Everybody with the same keyring can read and write. A signature shows who of you wrote a message or made a file. You compare a short ID by phone once, then Tropfen shows the name.
- **Files in parts and with a new keyring.** Big files are split for Discord, email or old USB sticks; one click on any part opens them. Existing files can move to a new keyring. Originals can be deleted after encrypting, but only after a comparison byte by byte.
- **One file for several people.** Up to 128 keyrings can open the same file, and nobody sees for whom else it is. You can add an expiry date and a note, and hide the size.
- **Messages that disappear.** They open only up to a certain time, or only once on each device. In Discord you set this per channel. Sent something openly by mistake? One click deletes it and sends it encrypted.
- **Extra layers, if you want them.** Four or nine more methods can lie on top of S3, each with its own key, in case one of today's methods has a backdoor: Kalyna, Kuznyechik, SM4, ARIA, and also Camellia, SEED, LEA, Serpent, Twofish. The first four work for drives too. Off by default.
- **For emergencies:** split a keyring among several people, for example so that 3 of 5 can restore it. Print recovery keys and parts on paper as a QR code; a photo of the card brings the key back. Deleted keyrings stay in a bin for 30 days, and device sync keeps the last five versions.
- **Protection while you work.** Tropfen can lock by itself, removes copied secrets from the clipboard and keeps keys out of screenshots and screen shares. Drives can lock by themselves too.
- **Keyboard shortcuts** for everything important (help, chapter 3).
- **Messengers in the browser.** With the extension you read and write encrypted right in the chat of WhatsApp Web, Telegram Web, Slack, Teams and others. The website only gets the ciphertext. This part is new and was tested on rebuilt pages only; if it does not work on one of these websites, please open an issue.
- **Security overview** in the settings: what is already safe, what is not, and a button for each improvement. It also tells you whether the disk of your device is encrypted.
- **Simple view** with only messages, files, drives and keyrings, for beginners. If you like, an encrypted log with your recently used files (off by default).
- **Many keyrings, no waiting.** Tropfen recognises the right keyring at once, even among a hundred, and shows which files belong to one.
- **After three wrong passwords you have to wait,** first 5 seconds, then twice as long each time.
- **Pair your devices with a QR code.** No typing of tokens and passwords. The code of a one-time QR now has 12 characters.
- **Protect your saved keyrings** on the device: with your user account, a password, Windows Hello, your fingerprint, or a security key such as YubiKey. This works in the Discord plugin too.
- **Device sync** also through a cloud folder in Chrome and Edge and through your cloud app on the phone. **Your own sync server** with one click, on the PC or the phone, with HTTPS for on the go if you like. **Travel mode** keeps settings and keyrings on your USB stick instead of someone else's PC.
- **Signed updates.** The list of packages is signed on the author's own PC (`UNTERSCHRIFT.txt`). Tropfen installs only updates that carry this signature.
- **macOS:** new app for Intel and Apple Silicon, with updates that install by themselves.
- **Right-click and double-click** in Windows Explorer, in Linux file managers and in the Finder.
- **The browser extension works only on websites you allow.** Click "Allow on this website" once. On discord.com it works at once.
- **Many bugs fixed:** pages that built up piece by piece on Windows, hidden last lines in windows, buttons that were cut off, drag and drop that silently did nothing on many systems, the Linux app crashed on newer systems and had no sound, updates that left files out, German messages in the English interface. On old Android phones (7 to 11 without updates) the window stayed empty, and on 32-bit phones sound and the highest protection failed; the app now runs there too.

## Downloads

| System | File |
| --- | --- |
| Windows | `Tropfen-3.9.7-windows-x64.msi`, or the portable zip (also for 32 bit) |
| Android | `Tropfen-3.9.7-android.apk`, for old phones `-android-32bit.apk` |
| macOS | `Tropfen-3.9.7-macos-arm64.zip` (Apple Silicon) or `-x64.zip` (Intel) |
| Linux | AppImage, `.deb` (Debian, Ubuntu, Mint) or tar.gz (Ubuntu 22.04, Debian 12, Fedora 36 or newer) |
| Discord | `Tropfen.plugin.js` (BetterDiscord) or the Vencord zip |
| Browser | extension for Chrome/Edge and Firefox, or the [web app](https://chaosmax4-hash.github.io/tropfen/) |

New and tested with simulated devices only: security keys, Windows Hello, the fingerprint on phones and USB sticks on the phone. The Mac app was built and checked, but never started on a real Mac. If something does not work for you, please open an issue.

First start on a Mac: macOS does not know the author. Try to open Tropfen once, then go to System Settings, Privacy & Security, and click "Open Anyway".

GitHub never builds a package. It stores the finished files and tries them out on Windows, Linux, macOS and Android. Compare the files with `SHA256SUMS.txt`. Tropfen is tested against official test vectors, but it has not been audited by independent experts.

---

## Deutsch

Das ist die fertige 3.9.7 (Stand 2026-12-28 18:00 UTC). Sie ersetzt jede 3.9.7 davor. Tropfen aktualisiert sich von selbst, auch wenn die Nummer gleich bleibt. Nur die allererste 3.9.7 vom 21. Dezember merkt es nicht: Dort bitte diese hier einmal von Hand installieren.

**Bitte die Handy-App aktualisieren.** In älteren Fassungen verdeckte das Sperrbild am Handy nicht alles: Texte dahinter blieben lesbar. Jetzt deckt es alles zu.

**Bitte beide Seiten aktualisieren.** Diese Fassung öffnet ältere Nachrichten, Dateien und Laufwerke, aber ältere Fassungen öffnen nicht, was diese verschlüsselt.

**Windows: Vor dem Installieren von Hand bitte das Fenster „Laufwerke verschlüsseln“ schließen.** Ältere Fassungen haben es sonst von selbst geschlossen und deine offenen Laufwerke damit getrennt. Das automatische Update wartet auf dich.

- **Neue Oberfläche auf allen Geräten.** Übersichtliche Seiten statt eines langen Fensters, hell und dunkel, scharf auf 4K-Bildschirmen. Alle Texte sind neu geschrieben, auf Deutsch, Englisch, Chinesisch und Japanisch. Die Hilfe auch.
- **Laufwerke, USB-Sticks und einzelne Ordner verschlüsseln wie mit BitLocker** (Windows und Linux). Du wählst das Laufwerk aus einer Liste mit Buchstabe, Name und Größe. Deine Daten bleiben erhalten, und du kannst dabei weiterarbeiten. Verschlüsselt wird nur der belegte Platz und alles Neue, eine große leere Platte dauert also nicht mehr Tage. Du bestimmst, wo der Wiederherstellungsschlüssel liegt. Jeder Sektor geht durch S1, S2 und S3. Tropfen warnt, wenn eine Festplatte kaputtgeht, und wandelt auf Wunsch schonend um.
- **Laufwerk-Dateien auf jedem Gerät.** Eine Laufwerk-Datei (`.tlw`) ist ein Tresor in einer einzigen Datei. Anlegen, ansehen und ändern geht jetzt am PC, auf dem Mac, am Handy, im Browser und in Discord, ohne Administratorrechte. Unter Windows und Linux kannst du sie auch als richtiges Laufwerk einbinden.
- **Dateien jeder Größe überall,** auch im Browser und in Discord. Lange Aufträge kannst du anhalten; in der App geht das Verschlüsseln einer großen Datei sogar nach einem Absturz oder Stromausfall weiter.
- **Direkt in anderen Programmen, am PC und am Handy.** Irgendwo Text kopieren und deine Taste drücken (PC) oder die neue Kachel „Kopierter Text“ antippen (Android): Ein kleines Fenster liest einen Code gleich dort oder macht aus deinem Text einen Code zum Einfügen. In vielen Android-Apps steht „Tropfen“ auch im Menü über markiertem Text. In der Browser-Erweiterung ist es Alt + Umschalt + K.
- **Verschlüsselte USB-Sticks am Handy und auf dem Mac.** Ein Stick, den du unter Windows ganz verschlüsselt hast, geht jetzt auch dort auf: einstecken, Seite „Laufwerke“, „USB-Stick öffnen…“. Wollen Android oder macOS ihn formatieren, sag nein.
- **Von überall alles sperren.** Symbol neben der Uhr, eine Taste, die in jedem Programm gilt, eine Kachel am Handy, Alt + Umschalt + L in jedem Browser-Tab, Alt + L in Discord.
- **Geheimfach.** Im freien Platz eines verschlüsselten Laufwerks kann ein zweites, verstecktes liegen, mit eigenem Schlüsselbund. Der eingegebene Schlüsselbund entscheidet, welches aufgeht; von außen ist dort nur Zufall. Die Hilfe (Kapitel 8) erklärt die Schritte und die Grenzen.
- **Dateien, Ordner und Laufwerke benutzen immer alle drei Schichten:** S1, dann S2, dann S3. Eine schwächere Einstellung gibt es dafür nicht mehr.
- **Fehlerschutz für Dateien,** wie beim Ton. Dateien tragen Zusatzdaten (normal 20 %, wählbar). Geht auf einem alten USB-Stick etwas kaputt oder bricht ein Download ab, repariert Tropfen es von selbst.
- **Verschlüsselte Ordner kommen auch im Browser und in Discord wieder als Ordner heraus** (als ZIP-Datei).
- **Ton-Dateien im Browser und in Discord.** Die neue Seite „Ton“ macht aus einer Nachricht oder Datei eine verschlüsselte Ton-Datei und liest Aufnahmen, genau wie die PC-App. Ein Kanaltest zeigt, wie viel ein Sprachkanal durchlässt.
- **Dateien prüfen und retten.** Tropfen findet beschädigte .trpf-Dateien, sagt, welcher Schlüsselbund passt, und holt heraus, was noch heil ist.
- **Unterschriften.** Jeder mit demselben Schlüsselbund kann lesen und schreiben. Die Unterschrift zeigt, wer von euch eine Nachricht oder Datei gemacht hat. Ihr vergleicht einmal am Telefon eine kurze Kennung, danach zeigt Tropfen den Namen.
- **Dateien in Teilen und mit neuem Schlüsselbund.** Große Dateien werden für Discord, E-Mail oder alte USB-Sticks aufgeteilt; ein Klick auf irgendeinen Teil öffnet sie. Fertige Dateien lassen sich auf einen neuen Schlüsselbund umstellen. Originale kann Tropfen nach dem Verschlüsseln löschen, aber erst nach einem Vergleich Byte für Byte.
- **Eine Datei für mehrere Personen.** Bis zu 128 Schlüsselbunde öffnen dieselbe Datei, und niemand sieht, für wen sie sonst noch ist. Dazu auf Wunsch Ablaufdatum, Notiz und verborgene Größe.
- **Nachrichten, die verschwinden.** Sie gehen nur bis zu einem Zeitpunkt auf oder auf jedem Gerät nur einmal. In Discord stellst du das je Kanal ein. Aus Versehen offen geschrieben? Ein Klick löscht es und schickt es verschlüsselt.
- **Zusatz-Schichten, wenn du sie willst.** Vier oder neun weitere Verfahren liegen dann über S3, jedes mit eigenem Schlüssel, falls ein heutiges Verfahren eine Hintertür hat: Kalyna, Kuznyechik, SM4, ARIA, dazu Camellia, SEED, LEA, Serpent, Twofish. Die ersten vier gehen auch bei Laufwerken. Am Anfang ausgeschaltet.
- **Für den Notfall:** einen Schlüsselbund auf mehrere Personen aufteilen, zum Beispiel so, dass 3 von 5 ihn wiederherstellen können. Wiederherstellungsschlüssel und Teile lassen sich als QR-Code auf Papier drucken; ein Foto der Karte holt den Schlüssel zurück. Gelöschte Schlüsselbunde bleiben 30 Tage im Papierkorb, und vom Geräte-Sync gibt es die letzten fünf Fassungen.
- **Schutz beim Benutzen.** Tropfen sperrt sich auf Wunsch von selbst, löscht kopierte Geheimnisse aus der Zwischenablage und zeigt Schlüssel nicht auf Bildschirmfotos und Übertragungen. Auch Laufwerke können sich von selbst sperren.
- **Tastenkürzel** für alles Wichtige (Hilfe, Kapitel 3).
- **Messenger im Browser.** Mit der Erweiterung liest und schreibst du verschlüsselt gleich im Chat von WhatsApp Web, Telegram Web, Slack, Teams und anderen. Die Website bekommt nur den Geheimtext. Das ist neu und nur an nachgebauten Seiten geprüft; geht es auf einer dieser Websites nicht, bitte melden.
- **Sicherheits-Übersicht** in den Einstellungen: was schon sicher ist, was nicht, und ein Knopf für jede Verbesserung. Sie sagt auch, ob die Festplatte deines Geräts verschlüsselt ist.
- **Einfache Ansicht** nur mit Nachrichten, Dateien, Laufwerken und Schlüsselbunden, für den Anfang. Auf Wunsch ein verschlüsseltes Protokoll mit den zuletzt benutzten Dateien (am Anfang aus).
- **Viele Schlüsselbunde, kein Warten.** Tropfen erkennt den richtigen sofort, auch unter hundert, und zeigt, welche Dateien zu einem gehören.
- **Nach drei falschen Passwörtern muss man warten,** erst 5 Sekunden, dann jedes Mal doppelt so lange.
- **Geräte mit einem QR-Code koppeln.** Kein Abtippen von Token und Passwort. Der Code zum Einmal-QR hat jetzt 12 Zeichen.
- **Gespeicherte Schlüsselbunde schützen:** auf dem Gerät verschlüsselt, mit Benutzerkonto, Passwort, Windows Hello, Fingerabdruck oder einem Sicherheitsschlüssel wie YubiKey. Das geht auch im Discord-Plugin.
- **Geräte-Sync** auch über einen Cloud-Ordner in Chrome und Edge und über deine Cloud-App am Handy. **Eigener Sync-Server** mit einem Klick, am PC oder am Handy, auf Wunsch mit HTTPS für unterwegs. Der **Reisemodus** lässt Einstellungen und Schlüsselbunde auf deinem USB-Stick statt auf einem fremden PC.
- **Unterschriebene Updates.** Die Liste der Pakete wird auf dem PC des Autors unterschrieben (`UNTERSCHRIFT.txt`). Tropfen spielt nur Updates mit dieser Unterschrift ein.
- **macOS:** neue App für Intel und Apple Silicon, die sich von selbst aktualisiert.
- **Rechtsklick und Doppelklick** im Windows-Explorer, in Dateimanagern unter Linux und im Finder.
- **Die Browser-Erweiterung arbeitet nur auf Websites, die du erlaubst.** Einmal „Auf dieser Website erlauben“ klicken. Auf discord.com geht sie sofort.
- **Viele Fehler behoben:** Seiten, die sich auf Windows Stück für Stück aufbauten, verdeckte letzte Zeilen in Fenstern, abgeschnittene Knöpfe, Ziehen und Ablegen ging auf vielen Systemen still nicht, die Linux-App stürzte auf neueren Systemen ab und hatte keinen Ton, Updates ließen Dateien weg, deutsche Meldungen in der englischen Oberfläche. Auf alten Android-Handys (7 bis 11 ohne Updates) blieb das Fenster leer, und auf 32-Bit-Handys gingen Ton und der höchste Schutz nicht; jetzt läuft die App auch dort.

**Neu und nur mit nachgebauten Geräten geprüft:** Sicherheitsschlüssel, Windows Hello, der Fingerabdruck am Handy und USB-Sticks am Handy. Die Mac-App wurde gebaut und geprüft, aber noch nie auf einem echten Mac gestartet. Geht bei dir etwas nicht, bitte melden.

**Erster Start auf dem Mac:** macOS kennt den Autor nicht. Tropfen einmal öffnen, dann unter Systemeinstellungen, Datenschutz & Sicherheit auf „Dennoch öffnen“ klicken.

GitHub baut nie ein Paket. Es bewahrt die fertigen Dateien auf und probiert sie auf Windows, Linux, macOS und Android aus. Die Prüfsummen stehen in `SHA256SUMS.txt`. Tropfen ist gegen amtliche Testwerte geprüft, aber nicht von unabhängigen Fachleuten.
