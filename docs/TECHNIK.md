# Tropfen 3.9.7 – Technik im Einzelnen

Die Hilfe im Programm erklärt, wie man Tropfen benutzt. Hier steht für Neugierige und Fachleute, wie es innen arbeitet: Funkmodem, Kanaltest, Direktverbindung, Schlüsselableitung und Formate. Byte-genaue Formate mit Testwerten: [SPEC.md](SPEC.md).

## Die drei Stufen im Detail

### S1 – Verschleierung (intern getrennt, nach außen eine Stufe)

- 1a Lexikon: jeder Buchstabe a–z, ä, ö, ü, ß und jede Ziffer wird ein Symbol (⚘ ⚱ ⚚ …); Großbuchstaben bekommen ⇧ davor. Alle anderen Zeichen (Leerzeichen, Satzzeichen, é, Emoji …) bleiben unverändert stehen.

- 1b Permutation: die 30 Buchstaben- und 10 Ziffernsymbole werden mit einem Schlüssel aus Master S1 vertauscht.
- 1c Digraph: jedes Symbol wird ein Paar aus zwei QWERTZ-Buchstaben (676 mögliche Paare, 40 benutzt); ⇧ wird zum großen ersten Buchstaben. Ist der Kalender aktiv, wird das Buchstaben-Alphabet je nach Datum gedreht.
- 1d Feistel/Transposition/Maske: jede Buchstabenfolge wird paarweise durch ein Feistel-Netz mit 10 Runden über Z₂₆ geschickt, dann in eine Tabelle mit 5–12 Spalten geschrieben und spaltenweise in zufälliger Reihenfolge gelesen, danach maskiert (Verschiebung) und mit 1–2 Füllpaaren aufgefüllt (ein großer zweiter Buchstabe bedeutet „2 Füllpaare“). Jede Buchstabenfolge (jedes Wort) bekommt eigene Masken und eine eigene Tabelle.

Alle Zufallsentscheidungen kommen aus SHAKE256 mit eigenen, per HKDF getrennten Schlüsseln je Teilschritt. Beim Entschlüsseln prüft Tropfen jede Eigenschaft, die der Encoder fest erzeugt (gültige Paare, Füllpaar-Anzahl, Kleinschreibung der Füllpaare …). Falscher Master oder falsches Datum fällt so fast immer auf. Das ist eine Plausibilitätsprüfung, KEIN Manipulationsschutz: ein gezielt veränderter S1-Text kann trotzdem „gültig“ sein.

### S2 – XChaCha20-Poly1305

Aus Master S2 entsteht ein Wurzelschlüssel, der Salt dafür kommt aus Master S1. Für jede Nachricht wird eine neue 24-Byte-Nonce gezogen und daraus per HKDF ein eigener Nachrichtenschlüssel abgeleitet. Verschlüsselt wird der S1-Text mit einer Schlüssel-Bindung davor (32 Byte: die Nachricht passt nur zu EINEM Schlüsselbund) und Zufallsfüllung bis zu einem Vielfachen von 64 Byte; Poly1305 erkennt jede Veränderung. Ausgabe: QWERTZ32-Text aus den Zeichen qwertz…m und 2–7.

### S3 – Hochsicherheit

Master S3 + Zusatzschlüssel → pro Nachricht zufälliges 256-Bit-Salt → Argon2id (320 MiB) → scrypt (128 MiB) → HKDF → vier unabhängige Schlüssel. Der S2-Text wird auf ein Vielfaches von 256 Byte aufgefüllt (versteckt die Länge) und dann dreifach verschlüsselt:

- Schicht 1: SHAKE256-Schlüsselstrom (Keccak/SHA-3 – Schwamm-Bauart)
- Schicht 2: XChaCha20-Poly1305 (ARX-Bauart)
- Schicht 3: AES-256 im CTR-Modus (SPN-Bauart)

Darüber liegt ein HMAC-SHA-512-Tag (256 Bit), der zugleich den Schlüssel bindet (Key-Commitment). Das Salt steht dreimal im Geheimtext; Bitfehler darin werden per Mehrheitsentscheid behoben. Weichen die Kopien um mehr als 96 Bit voneinander ab, ist es kein S3-Text – dann bricht Tropfen VOR der teuren Ableitung ab. Bricht eine der drei Chiffren-Familien, schützen die beiden anderen weiter.

### Zusatz-Schichten über S3 (abschaltbar, am Anfang aus)

Blockchiffren aus vielen Ländern, jede mit eigenem Schlüssel und eigenem Zähler, im Zählermodus über dem fertigen S3-Ergebnis. Satz 1: Kalyna-256/512 (Ukraine), Kuznyechik (Russland), SM4 (China), ARIA-256 (Südkorea). Satz 2 dazu: Camellia-256 (Japan), SEED und LEA-256 (Südkorea), Serpent-256 (Europa), Twofish-256 (USA). Sie ersetzen nichts, S1 → S2 → S3 bleibt darunter unverändert. Unabhängige Schlüsselströme übereinander sind mindestens so stark wie der stärkste: Eine Hintertür in einem Verfahren öffnet nichts.

- Ehrliche Grenzen: Gegen eine Hintertür im Zufallsgenerator, in der Schlüsselableitung oder im Programm selbst helfen sie nicht. Fast alle rechnen mit Tabellen; ein Schadprogramm auf demselben Rechner könnte aus Laufzeiten etwas ableiten – es könnte aber auch gleich den Klartext lesen.
- Gerechnet wird in C (`tropfen/laufwerk/kern/zusatz.h` und `zusatz2.h`, dieselben Dateien stecken in der WebAssembly des Browsers), sonst mit numpy, zur Not in reinem Python. SM4 und ARIA laufen vier Blöcke nebeneinander. Am PC schafft ein Prozessorkern mit Satz 1 rund 50 MB je Sekunde, mit beiden rund 25.
- Sie gelten für Nachrichten mit S3 und für Dateien. Bei Nachrichten ist von außen nicht zu sehen, ob und welche an sind; bei Dateien steht es im Kopf (Versionen 5 und 6, Byte 7).
- Laufwerke können Satz 1 benutzen (Format 6). Ein Zählermodus ginge dort nicht: Derselbe Sektor wird immer wieder neu geschrieben, zweimal mit demselben Schlüsselstrom. Darum dort XTS wie bei S2 und S3, Kalyna mit 128-Bit-Blöcken (`zusatzxts.py`, `kern/zusatzxts.h`).

### Eine Datei für mehrere, Ablaufdatum, verborgene Größe

- Für mehrere Schlüsselbunde bekommt die Datei ein eigenes Zufalls-Geheimnis (512 Bit), aus dem alle ihre Schlüssel kommen. Es liegt je Empfänger einmal darin, verschlüsselt mit genau den Schlüsseln, die dessen Schlüsselbund auch sonst hätte (S1 → S2 → S3). Die Plätze sind gemischt und auf 4, 8, 16 … 128 aufgefüllt. Beim Öffnen fällt die langsame Ableitung einmal an, nicht je Umschlag.
- Eine Unterschrift ist dabei an den ganzen Kopf samt Umschlägen gebunden: Kein Empfänger kann die Datei an jemand anderen weiterreichen, als wäre sie für ihn.
- Ablauf und „nur einmal öffnen“ sind eine Absprache, kein Schloss: Sie stecken geschützt in Nachricht oder Datei, aber nur Tropfen hält sich daran. Gemerkt wird je Einmal-Nachricht eine Prüfsumme ihrer Zufallszahl.
- „Größe verbergen“ füllt mit Nullen (verschlüsselt) auf die nächste Stufe auf, nach dem Verfahren Padmé: höchstens 6 % mehr, und von der Größe bleiben nur die ersten paar Binärstellen übrig.

### Den richtigen Schlüsselbund finden

- Jeder Versuch mit einem falschen Schlüsselbund kostet absichtlich 1 bis 2 Sekunden. Bei hundert gespeicherten waren das Minuten. Neue Schlüsselbunde haben darum einen gewürfelten Merkschlüssel (128 Bit), und die letzten 4 Byte der öffentlichen Zufallswerte einer Nachricht oder Datei sind damit berechnet (HMAC-SHA-512). Tropfen rechnet das für alle Schlüsselbunde in Mikrosekunden nach und nimmt den passenden zuerst (`core/merkzeichen.py`).
- Für alle anderen sind diese Bytes Zufall wie der Rest. Man sieht nicht, ob ein Merkzeichen darin steckt, von wem es ist und ob zwei Nachrichten zusammengehören. Beim Raten der Schlüssel hilft es nicht, weil der Merkschlüssel nichts mit ihnen zu tun hat.
- Ältere Schlüsselbunde haben keins; bei ihnen probiert Tropfen wie bisher alle der Reihe nach. Gemessen: Datei, passender Schlüsselbund an 71. Stelle von 100 – vorher 201 Sekunden, jetzt 1,7.

### Pause und Fortsetzen

- Pause hält zwischen zwei Blöcken an, der Speicher bleibt belegt. Ein abgebrochenes Verschlüsseln großer Dateien (ab 256 MB fertig) setzt die App später fort. Sie prüft erst, dass das Original noch genau dasselbe ist, sonst käme unter denselben Schlüsseln etwas anderes heraus (`core/fortsetzen.py`).
- Beim Entschlüsseln gibt es das nicht: Dafür müsste Klartext liegen bleiben.

### Von überall sperren

- Windows: ein unsichtbares Fenster je Tropfen-Programm, eine eigene Fenster-Nachricht und RegisterHotKey. Linux und Mac: ein Socket in einem Ordner, den nur der Benutzer lesen darf. Die Taste belegt unter X11 XGrabKey, auf dem Mac RegisterEventHotKey, beides in einem eigenen kleinen Programm; unter Wayland vergibt sie das System (Portal GlobalShortcuts).
- Symbol neben der Uhr: Windows Shell_NotifyIcon; Linux StatusNotifierItem über einen eigenen kleinen D-Bus-Anschluss (`data/dbus.py`), ohne GTK oder Qt.
- Über diesen Weg lässt sich nur sperren oder das Fenster nach vorn holen, nichts lesen und nichts öffnen.

### Direkt in anderen Programmen

- „Tropfen“ im Menü über markiertem Text ist eine Funktion von Android (ACTION_PROCESS_TEXT). Tropfen bekommt genau den markierten Text und gibt bei einem Eingabefeld den Code zurück. Die andere App erfährt vom Klartext nichts, was sie nicht schon hatte. Ist Tropfen gesperrt, öffnet es sich selbst; nach einem Passwort fragt das kleine Fenster nie (`app/imtext.py`, `ImText.java`).
- Ab Android 11 sieht eine App andere Apps nur, wenn sie danach fragt (Paket-Sichtbarkeit). Darum steht „Tropfen“ nicht überall im Menü. Mit jeder App geht die Kachel „Kopierter Text“ (`TextKachel.java`): Sie öffnet dasselbe Fenster mit dem Inhalt der Zwischenablage.
- Am PC öffnet dasselbe eine zweite Taste, die überall gilt, das Symbol neben der Uhr oder „tropfen kopiert“ (`gui/kopiertdlg.py`). Der Auftrag „kopiert“ geht immer nur an ein Hauptfenster: Unter Windows fragt `SendMessageTimeout` der Reihe nach, bis eins zusagt; unter Linux und macOS liegt neben dem Socket eines Hauptfensters die Datei `….haupt`. Das kleine Fenster gehört zu keinem anderen, steht vor allen Programmen und erscheint beim Mauszeiger.
- Der Anfang des Textes steht im Fenster, bevor man verschlüsselt: In der Zwischenablage könnte noch etwas ganz anderes liegen.
- In der Browser-Erweiterung öffnet Alt + Umschalt + K Tropfen über der Seite, für das Markierte oder das Textfeld (`commands` im Manifest, `aufSeite` in `background.js`).

### Ganze USB-Sticks ohne Einbinden (Handy, Mac)

- Ein Stick, den Tropfen am PC ganz verschlüsselt hat, ist eine Partition mit eigenem Typ. `laufwerk/platte.py` liest die Aufteilung (GPT mit beiden Fassungen, MBR mit erweiterten Partitionen) und gibt jede Partition mit einem Tropfen-Kopf als „Abschnitt“ weiter. Ab da ist alles wie bei einer Laufwerk-Datei (`datei.py`, `inhalt.py`).
- Handy: Android zeigt Apps nur Sticks, deren Dateisystem es kennt. Tropfen spricht darum selbst mit dem Stick: SCSI-Befehle über „Bulk-Only Transport“ (`Massenspeicher.java`), das Kabel dazu in `UsbPlatte.java`. Android fragt vorher nach der Erlaubnis und gibt das Gerät so lange her. `Massenspeicher.java` kommt ohne Android aus und wird an nachgebauten Sticks mit ihren Eigenheiten geprüft (`tests/java/Stick.java`): leere Pakete, angehaltene Seiten, ausbleibende Antworten, 4096er Sektoren, mehr als 2 TB, Kartenleser mit leeren Fächern.
- Mac: `authopen` gehört zum System, fragt nach dem Passwort und gibt genau das eine geöffnete Gerät an Tropfen weiter (`laufwerk/mac.py`). Tropfen läuft dabei nie mit mehr Rechten.
- Browser: Web-Seiten dürfen Speicher über WebUSB nicht ansprechen. Dort bleibt es bei Laufwerk-Dateien.

### Arbeitsspeicher

- Stürzt Tropfen ab, schreibt das System kein Speicherabbild (Windows-Fehlerberichte ohne Speicherinhalt, unter Linux und macOS keine core-Datei). Schlüssel von Laufwerken liegen in Speicher, der nie ausgelagert und beim Sperren überschrieben wird (`tropfen/speicherschutz.py`).
- Was das nicht kann: Python legt Texte und Zwischenergebnisse in eigenem Speicher ab, der sich nicht sicher überschreiben lässt. Und im Ruhezustand schreibt Windows den ganzen Speicher auf die Platte.
- Argon2id braucht für S3 320 MiB, die übliche Bibliothek will sie am Stück. In einem 32-Bit-Programm gibt es so eine Lücke oft nicht mehr, auch wenn genug frei ist (Android 7 und 8: größte Lücke 310 MiB, frei insgesamt 800 MiB). Dann rechnet Tropfen dasselbe mit dem Speicher in Stücken von einem MiB (`core/argonteile.py`, `android/argon/argonteile.c`). Das Ergebnis ist Bit für Bit gleich.

### Unterschriften

Der gemeinsame Schlüsselbund beweist nur, dass jemand aus der Runde geschrieben hat. Die Unterschrift (Ed25519) zeigt, wer. Unterschrieben werden Inhalt, Zeit und eine Bindung an Schlüsselbund und Stufe; so kann niemand eine unterschriebene Nachricht neu verschlüsseln und jemand anderem unterschieben. Sie steckt innen in der Verschlüsselung. Merken und vergleichen geht über die Kennung, 24 Zeichen am Telefon. Die Zeit behauptet der Absender; einem großen Quantenrechner hielte Ed25519 nicht stand (der Inhalt bleibt davon unberührt).

## Geheimnisse und Schlüsselableitung

- Es gibt KEINE Mindestlängen. Jedes Geheimnis ist erlaubt, auch ein leeres. Die Stärkeanzeige neben jedem Feld färbt sich rot/orange bei schwachen Werten. Für echte Sicherheit: ≥ 80 Bit (S1/S2) bzw. ≥ 128 Bit (S3: Master S3 und Zusatzschlüssel zusammen); „sehr stark“ (≥ 256 Bit) bleibt auch gegen Grover ≥ 128 Bit.
- Die Anzeige ist nur bei Werten EXAKT, die Tropfen in dieser Sitzung selbst gewürfelt hat. Alles andere ist eine grobe, eher zu optimistische Schätzung: sie kennt keine Wörter, Namen oder Geburtstage. Gleiche Texte in Master S3 und Zusatzschlüssel zählen nur einmal. hex:/datei:-Werte werden nicht geschätzt.
- „Würfeln“ erzeugt ein zufälliges Geheimnis: S1/S2 6 Gruppen à 5 Zeichen (≈175 Bit), Master S3 und Zusatzschlüssel je 9 Gruppen (≈262 Bit). Das Alphabet lässt verwechselbare Zeichen (I, O, l, 0, 1) weg.
- Ableitung für S1 und S2 (aus dem Master, deterministisch):

```text
Master (Unicode-NFKC) → Argon2id (125 MiB, 2 Durchläufe, 4 Lanes) → scrypt (N=2¹⁷, r=8: 128 MiB)
→ HKDF-SHA-512 → 512-Bit-Wurzelschlüssel → per HKDF je Teilschritt eigene Schlüssel
```

Die zwei speicherharten Verfahren laufen HINTEREINANDER: wer rät, muss pro Versuch beide bezahlen. Wichtig: Keine Ableitung macht ein kurzes Geheimnis sicher. Sie macht jeden Rateversuch nur teuer (etwa 0,6 s und 128 MiB je Versuch und Stufe). Ein Geheimnis aus 4 Ziffern ist trotzdem in Stunden gefunden.
- Abgeleitete Schlüssel werden nur während EINES Vorgangs zwischengespeichert – damit Selbsttest und Auto-Korrektur Argon2id nicht tausendfach neu rechnen – und danach verworfen.
- Es läuft immer nur EINE speicherharte Ableitung gleichzeitig; vorher prüft Tropfen den freien Arbeitsspeicher und meldet klar, wenn er nicht reicht (statt abzustürzen).
- Master S3: das Hauptgeheimnis von Stufe 3.
- Zusatzschlüssel (nur S3): ein Feld zum Eintippen, das in die S3-Ableitung eingeht. Erlaubt sind:

```text
beliebiger Text        → SHA-512(Domain | Text)        z. B. ÖLLERS55
hex:<128 Hex-Zeichen>  → genau diese 64 Byte           (Zusatzschlüssel aus einem 3.0-Schlüsselbund)
datei:<128 Hex>        → SHA-512-Wert einer Datei      („Aus Datei…“ füllt das aus; = 2.x-Schlüsseldatei)
```

Ein datei:-Wert ist nur so geheim wie die Datei: der Hash eines Dokuments, das andere auch haben (Foto aus dem Netz, PDF), schützt nicht. „Würfeln“ erzeugt einen zufälligen, „Leeren“ entfernt ihn (dann zählt nur Master S3). Daneben steht „gesetzt“ (verglichen wird alles zusammen über den Fingerabdruck – ab 3.9.7 kein Kurz-Hash mehr, der beim Raten hilft); bei einem kaputten hex:/datei:-Wert steht dort „ungültig“.

## Kalender

Aktiv = das Datum wird Teil des S1-Schlüssels (inkl. Jahr) und dreht das Digraph-Alphabet. Verschlüsseln und Entschlüsseln brauchen dasselbe Datum. Beim Verschlüsseln wird ein leeres Feld mit dem heutigen Datum gefüllt; beim Entschlüsseln ist das Datum Pflicht (es wird nie geraten). Formate: YYYY-MM-DD oder DD.MM.YYYY (Uhrzeit wird ignoriert).

## Ton-Dateien: BFSK, OFDM-Funkmodem und Kanaltest

### Audio BFSK (zwei Töne)

Jedes Bit wird ein kurzer Ton: f0 für 0, f1 für 1, bps Bits pro Sekunde, Abtastrate sr; vorn und hinten 0,1 s Stille. Regeln: f0 ≠ f1, beide unter sr/2, mindestens 4 Samples pro Bit und beim Verschlüsseln |f1 − f0| ≥ bps – liegen die Töne näher beieinander als die Bitrate, lassen sie sich innerhalb eines Bits nicht unterscheiden. Für hohe Bitraten die Töne weiter auseinander legen, z. B. 2400 bps mit f0 1200 / f1 6000. Für Funk ist OFDM besser. Jedes Bit bekommt ganzzahlig int(sr/bps) Samples – geht das nicht auf (z. B. 44100/1000 = 44), ist die echte Bitrate etwas anders (1002,3 bps); die Statuszeile nennt sie dann. Grenzen: WAV bis 512 MiB, sr bis 384 kHz. Beim Laden einer WAV misst Tropfen selbst: Abtastrate, beide Töne, Bitrate, Takt und Versatz, leichte Tempo-Abweichung, Lautstärke, Mono/Stereo, 8/16/24/32-Bit/Float. Gemessene Werte werden in die Felder eingetragen.

### OFDM-Funkmodem und Kanaltest

Prinzip: Statt eines Tons nach dem anderen sendet OFDM 65–140 Töne GLEICHZEITIG (Träger im Abstand 31,25 Hz). Jeder Träger trägt pro Symbol (36 ms, davon 4 ms Schutzintervall gegen Filter-Nachlauf) mehrere Bits:

```text
BPSK 1 Bit · QPSK 2 Bit · 16-QAM 4 Bit · 64-QAM 6 Bit · 256-QAM 8 Bit („8 Bit pro Symbol“) · 1024-QAM 10 Bit
```

Mehr Bits je Symbol = schneller, braucht aber ein saubereres Signal (mehr SNR). Dazu kommt LDPC-Fehlerkorrektur (Codewörter mit 2304 Bit; Coderate 1/2 … 5/6 = Anteil Nutzdaten): Bitfehler werden repariert, eine CRC-32 prüft am Ende das Ergebnis – es erscheint nie ein „halb richtiges“ Ergebnis, sondern dann eine klare Fehlermeldung.

### Bänder (Profile)

```text
P0  Funk 3 kHz    406–2875 Hz   Walkie-Talkie, FM-/AM-Funkgerät über Mikrofon und Lautsprecher (Standard)
P1  Funk schmal   594–2594 Hz   schmalbandige oder alte Geräte mit starker Dämpfung an den Bandrändern
P2  Breit 5 kHz   406–4750 Hz   Datenbuchse/„9600-Port“ (breites FM, 25-kHz-Kanal), Kabel, PC – nicht über Mikrofon
```

### Netto-Bitraten (ohne Vorlauf und Rahmenkopf; je Sendung kommen ≈ 0,4 s + Vorlauf dazu)

```text
kbit/s netto      Coderate 1/3    1/2    2/3    3/4    5/6
P0 BPSK               0,7    1,0    1,4    1,5    1,7
P0 QPSK               1,4    2,0    2,7    3,1    3,4
P0 16-QAM             2,7    4,1    5,4    6,1    6,8
P0 64-QAM             4,1    6,1    8,1    9,2   10,2
P0 256-QAM            5,4    8,1   10,9   12,2   13,6
P0 1024-QAM           6,8   10,2   13,6   15,3   17,0
P1 BPSK … 1024-QAM  0,8 … 13,8 (wie P0 × 0,81)
P2 BPSK               1,2    1,8    2,4    2,7    3,0
P2 QPSK               2,4    3,6    4,8    5,3    5,9
P2 16-QAM             4,8    7,1    9,5   10,7   11,9
P2 64-QAM             7,1   10,7   14,2   16,0   17,8
P2 256-QAM            9,5   14,2   19,0   21,4   23,8
P2 1024-QAM          11,9   17,8   23,8   26,7   29,7
```

Nötige SNR je Träger (gemessen: ≥ 23 von 24 Sendungen à 1000 Byte fehlerfrei; der Kanaltest rechnet 2 dB Reserve dazu):

```text
SNR in dB         Coderate 1/2    2/3    3/4    5/6
BPSK                 −0,7    1,1    1,9    3,3   −2,9
QPSK                  2,0    3,7    4,9    6,1   −0,2
16-QAM                7,4    9,7   10,7   12,3    5,2
64-QAM               11,5   14,4   15,9   17,4    9,3
256-QAM              15,9   19,5   20,8   23,0   13,7
1024-QAM             20,3   23,7   26,2   28,2   18,1
```

Spitzenbegrenzung (3.4 fein abgestimmt): Funkgeräte begrenzen die SPITZE des Signals (Hub bei FM, Modulationsgrad bei AM). OFDM hat hohe Spitzen; Tropfen kappt sie deshalb je Modulation und Coderate so weit, dass bei gleicher Spitze möglichst viel mittlere Leistung übertragen wird, die eigene Verzerrung aber noch nicht stört:

```text
Spitze/Effektivwert  Coderate 1/2    2/3    3/4    5/6
BPSK                     1,5    1,5    1,5    1,5    1,5
QPSK                     1,6    1,6    1,6    1,6    1,6
16-QAM                   1,7    1,8    1,9    2,1    1,7
64-QAM                   2,1    2,3    2,4    2,5    2,1
256-QAM                  2,4    2,6    2,8    3,0    2,4
1024-QAM                 2,6    3,0    3,2    3,4    2,6
```

Gemessen über den nötigen Spitzen-Rausch-Abstand bei absolutem Rauschen: so brauchen die robusten Stufen ≈ 1,5–2 dB und 64-/256-QAM ≈ 1–2 dB weniger Signal als in 3.3 – solange die Strecke RAUSCHbegrenzt ist. Bei sehr gutem, eher verzerrungsbegrenztem Signal ist die vorsichtigere Begrenzung aus 3.3 besser (Einstellung „Spitzenbegrenzung: Sauber“: 2,2 / 2,4 / 2,8 / 3,2 / 3,6 / 3,6 je Modulation). Der Kanaltest misst mit vorsichtiger Begrenzung (3,6), prüft an der SNR bei 0 und −12 dB Pegel, ob die Strecke rauschbegrenzt ist, rechnet den Leistungsgewinn nur dann ein (höchstens 4 dB) und wählt je Einstellung die bessere Variante – „Empfehlung übernehmen“ stellt sie mit ein. Die Anzeige unter den OFDM-Feldern nennt Bitrate und nötige SNR (mit 2 dB Reserve) der aktuellen Auswahl.

### Ehrliche Grenzen – bitte lesen

- ≥ 15 kbit/s gehen sicher nur mit P2, also mit ≈ 5 kHz Audio-Bandbreite: Datenbuchse/9600-Port eines FM-Geräts im 25-kHz-Kanal, Kabelverbindung, AM mit 5-kHz-NF, PC zu PC (ab 64-QAM 3/4 = 16 kbit/s). Ein normales Walkie-Talkie überträgt über Mikrofon und Lautsprecher nur etwa 300–3000 Hz. Dort gilt:
  - 256-QAM 5/6 = 13,6 kbit/s braucht ≈ 25 dB SNR (kurze Entfernung, keine Störungen, saubere Geräte);
  - 15,3 bzw. 17,0 kbit/s gehen nur mit 1024-QAM 3/4 bzw. 5/6 und ≈ 28–31 dB SNR – das scheitert bei den meisten Handfunkgeräten an Rauschen und Verzerrungen im Lautsprecher-/Mikrofonzweig (Datenbuchse besser);
  - realistisch über Walkie-Talkies: 6–12 kbit/s. Der Kanaltest zeigt, was die eigene Strecke wirklich schafft. Zum Vergleich: das kommerzielle Funkmodem VARA FM erreicht breit über den 9600-Port bis ≈ 25 kbit/s und über den Mikrofoneingang deutlich weniger – dieselbe physikalische Grenze.
- Nur ANALOGE Strecken funktionieren (FM, AM, Kabel). Digitalfunk und Sprach-Codecs zerstören das Signal: DMR, D-STAR, C4FM/Fusion, Tetra, Handy-Telefonie, Messenger-Sprachnachrichten, Bluetooth-Headsets. SSB geht nicht (schon wenige Hz Frequenzversatz verschieben alle Träger).
- Alles abschalten, was den Ton „verbessert“: Rauschunterdrückung/Noise Reduction, Kompander, Scrambler, Sprach-Equalizer, Voice Changer; Windows: bei Mikrofon/Aufnahme „Audioverbesserungen“ und automatische Pegelregelung aus. Aufnahme als WAV (16 Bit, besser 48 kHz), nicht als MP3.

Kanaltest (vor der ersten Nutzung und nach jeder Änderung an Geräten oder Lautstärke):

1. „Kanaltest-WAV erzeugen…“: etwa 16 s – ein Vorlauf-Ton, dann je Band P0/P1/P2 drei Testrahmen bei 0, −6 und −12 dB Pegel und am Ende noch einmal P0 bei 0 dB (zeigt langsame Schwankungen). sr ≥ 12000 nötig.
2. Diese WAV über die Strecke senden – mit genau der PC-Lautstärke und den Funkgerät-Einstellungen, die später benutzt werden – und beim Empfänger als WAV aufnehmen.
3. „Kanaltest auswerten…“ (oder einfach „Laden…“) und die Aufnahme wählen. Der Inhalt der Testrahmen ist bekannt, also wird jeder Träger zum Messpunkt: Tropfen misst die SNR jedes Trägers in jedem Symbol – so, wie der echte Empfänger sie im ersten Durchgang sieht – und rechnet für jede Modulation mit der Transinformations-Methode (MIESM) eine „effektive SNR“. Schwache Träger und Knackser zählen dabei richtig mit.
4. Ergebnis: Tabelle je Band und Pegel, Grafik „SNR über Frequenz“, Hinweise (Übersteuerung, fehlende Rahmen, Pegel, Takt, Knackser, Schwankung, ob 15 kbit/s möglich sind) und die Empfehlung = schnellste Einstellung, deren effektive SNR die gemessene Schwelle (Tabelle oben) um Sicherheitsabstand + Schwankung übertrifft. Sicherheitsabstand: Standard 2 dB, wählbar 1–6 dB. Schwankung: wie stark der Empfang während des Tests langsam auf und ab ging (Fading, Bewegung) – wird automatisch zusätzlich eingerechnet, höchstens 6 dB.
5. Die Empfehlung gilt für die Richtung ABSENDER → EMPFÄNGER. Der Empfänger hat sie, der Absender braucht sie: „Antwort-WAV: nur Ergebnis…“ erzeugt einen kurzen Bericht-Rahmen (≈ 2 s), „Antwort-WAV: Ergebnis + Gegentest…“ hängt gleich den Kanaltest für die Rückrichtung an. Der Absender lädt die Antwort mit „Laden…“ und übernimmt die Empfehlung mit einem Klick – beide Richtungen sind damit in zwei Sendungen gemessen (Zweiwege-Kanaltest). Mit Live-Funk geht das automatisch.

In Simulationen (Walkie-Talkie-FM, breites FM, AM mit Fading bis 6 dB, Übersteuerung, zu leise, Kabel) kamen mit der Empfehlung alle Sendungen fehlerfrei an. Ändert sich die Strecke (anderer Ort, Bewegung, andere Lautstärke), den Test wiederholen oder mehr Abstand wählen. Pegel: „0 dB“ = Spitzenpegel −1 dBFS in der WAV. Bei FM bestimmt der Pegel den Hub: zu leise = mehr Rauschen, zu laut = der Hubbegrenzer verzerrt; bei AM führt zu laut zu Übermodulation. Der Kanaltest probiert drei Pegel; war −12 dB am besten, ist die Strecke bei voller Lautstärke übersteuert (PC-Lautstärke senken). Vorlauf: ein Ton vor den Daten (Standard 0,5 s), damit VOX, Rauschsperre und Pegelregelung einschwingen. Bei VOX oder langsamer Rauschsperre 1–2 s nehmen. Mit PTT-Taste: erst drücken, dann die WAV abspielen, nach dem Ende loslassen. Sendezeit: viele Funkgeräte beenden das Senden nach 60–180 s (Sendezeitbegrenzung/TOT) – „Länge je WAV“ verteilt lange Sendungen auf mehrere WAVs. Decoder (Empfang): „Genau“ (Sum-Product, Standard) oder „Schnell“ (Layered: braucht weniger Iterationen, bei schwachem Signal bis ≈ 1,5× schneller, gleich gut oder besser; was er nicht schafft, rechnet automatisch der genaue Decoder nach). Beide sind gegenüber 3.3 rund 1,7× schneller (numpy float32). Für langsame Rechner und Live-Funk. Empfangen: „Laden…“ erkennt OFDM automatisch (Band, Modulation, Coderate, Stufe 1/2/3, Schlüsselbund, Kanaltest, Bericht, Sitzung); sonst wird die WAV als BFSK gelesen. Der Empfänger

- findet jeden Rahmen über eine doppelte Präambel – auch bei verpolten Geräten und jeder Abtastrate von 8 bis 384 kHz,
- misst den Taktunterschied der Soundkarten (bis ±500 ppm) aus Präambel und Postambel auf etwa 0,3 ppm genau und rechnet ihn exakt heraus; fehlt das Ende der Aufnahme, kommt der Takt aus den Piloten,
- verfolgt Pegel und Laufzeit je Symbol, schätzt Kanal und Rauschen je Träger und erkennt Knackser,
- decodiert weich (LLR) mit LDPC, bei Bedarf zwei weitere Durchgänge mit entscheidungsgestützter Nachschätzung,
- prüft das Ergebnis mit CRC-32 und schreibt den Geheimtext ins Eingabefeld – dann „Entschlüsseln“.

Auf Stufe 2/3 werden die Rohbytes gesendet (5 statt 8 Bit je Geheimtext-Zeichen), auf Stufe 1 der S1-Text als UTF-8. OFDM braucht numpy (python -m pip install numpy). Ohne numpy funktionieren BFSK und alles andere wie bisher. Rechtliches: Im Amateurfunk sind verschlüsselte Aussendungen in Deutschland und fast allen anderen Ländern verboten; auf Jedermann-Funk (PMR446, Freenet, CB) sind Datenaussendungen je nach Land und Kanal eingeschränkt. Vor dem Senden die Regeln für Band und Land prüfen.

## Frühere Stufen je Funk-Art (Kommandozeile, ältere Gegenstellen)

```text
Stufe  Walkie-Talkie / Handfunk              Kabel, Datenbuchse, virtuelles Kabel  Kurzwelle / CB (AM)
   1   BPSK 1/2 · P1 · 0,8                   BPSK 2/3 · P0 · 1,4                   BPSK 1/2 · P1 · 0,8
   2   BPSK 2/3 · P0 · 1,4                   QPSK 1/2 · P0 · 2,0                   BPSK 1/2 · P0 · 1,0
   3   QPSK 1/2 · P0 · 2,0  r                QPSK 1/2 · P2 · 3,6                   BPSK 3/4 · P0 · 1,5
   4   QPSK 3/4 · P0 · 3,1                   QPSK 3/4 · P2 · 5,3  r                QPSK 1/2 · P0 · 2,0  r
   5   16-QAM 1/2 · P0 · 4,1                 16-QAM 1/2 · P2 · 7,1                 QPSK 2/3 · P0 · 2,7
   6   16-QAM 3/4 · P0 · 6,1  n              16-QAM 3/4 · P2 · 10,7  n             QPSK 3/4 · P0 · 3,1
   7   64-QAM 2/3 · P0 · 8,1                 64-QAM 2/3 · P2 · 14,2                16-QAM 1/2 · P0 · 4,1  n
   8   64-QAM 3/4 · P0 · 9,2  s              64-QAM 3/4 · P2 · 16,0  s             16-QAM 2/3 · P0 · 5,4
   9   256-QAM 2/3 · P0 · 10,9               256-QAM 2/3 · P2 · 19,0               16-QAM 3/4 · P0 · 6,1  s
  10   256-QAM 3/4 · P0 · 12,2               256-QAM 3/4 · P2 · 21,4               64-QAM 2/3 · P0 · 8,1
```

## Lange Nachrichten, Sitzungen und Nachschub

Kurze Nachrichten passen in EINEN Rahmen (lesbar auch mit Tropfen 3.3). Wird ein Rahmen länger als die „Rahmenlänge“ (Standard 12 s), sendet Tropfen eine Sitzung: die Nutzlast wird in K gleich große Pakete geteilt, jedes ein eigener Rahmen mit eigener Präambel und Prüfsumme. Dazu kommen Zusatzpakete aus einem Fountain-Code (Standard +10 %): jedes Zusatzpaket ist eine zufällige Mischung ALLER Pakete (Linearkombination über GF(256)). Der Empfänger braucht IRGENDWELCHE K Pakete – welche verloren gingen, ist egal. Ohne Störung wird nichts gerechnet (die ersten K Pakete sind die Daten selbst); fehlen welche, setzt eine Gauß-Elimination den Rest zusammen.

- „WAV max. (s)“: längste Sendung am Stück (0 = keine Grenze). Bei Funkgeräten mit Sendezeitbegrenzung z. B. 55 s eintragen: die Sitzung wird dann auf mehrere WAVs verteilt („name_1von3.wav“ …), jede mit eigenem Vorlauf. Diese nacheinander senden und die Sendetaste dazwischen kurz loslassen.
- Empfangen: alle Aufnahmen auf einmal laden (Mehrfachauswahl) oder nacheinander – Tropfen sammelt die Pakete, solange das Programm läuft, und meldet „es fehlen noch n Pakete“.
- „Nachschub-WAV…“ (beim Absender): erzeugt n WEITERE Pakete derselben Sitzung (neue Paketnummern). Jedes hilft, egal welche fehlten – also einfach so viele schicken, wie der Empfänger als fehlend meldet (plus etwas Reserve). Nachschub gibt es für die zuletzt erzeugte Sitzung, solange Tropfen läuft.
- Grenzen: Sitzungen bis 4 MiB und 512 Pakete; Sitzungen brauchen Tropfen 3.4 beim Empfänger.
- Rahmenlänge: kürzer = ein Fehler kostet weniger, aber etwas mehr Overhead (≈ 0,15 s je Rahmen). 6–12 s ist gut.

## So funktioniert die Direktverbindung

- Aufbau (≈ 20 s, mit Schlüsseltausch ≈ 30–50 s): A ruft mit einer Probe (Testrahmen); B misst A→B und antwortet mit der schnellsten sicheren Einstellung für A und einer eigenen Probe; A misst B→A und bestätigt. Ob beide denselben Schlüsselbund haben, zeigt sich dabei mit CPace (ab 3.9.7, Passwort-Schlüsseltausch nach IETF): beide rechnen aus dem Schlüsselbund einen geheimen Punkt und tauschen nur Werte mit frischen Zufallszahlen – nur mit gleichem Schlüsselbund passt die Antwort. Passt sie nicht, ruft A (wenn der Tausch erlaubt ist) gleich noch einmal, jetzt mit Schlüsseltausch; sonst lehnen beide ab und sagen warum. Beim Tausch legt sich B vorab mit einem Hash auf eine Zufallszahl fest und deckt sie erst auf, nachdem A seine gesendet hat – so kann ein Angreifer in der Mitte den Vergleichscode nicht passend „würfeln“ (Chance 1 : 1 000 000 je Versuch).
- Schlüssel: immer ein frischer X25519-Austausch (vorwärts sicher: ein später gestohlener Schlüsselbund entschlüsselt aufgezeichnete Verbindungen nicht), dazu der Schlüsselbund bzw. ML-KEM-1024/768; je Richtung eigene Schlüssel.
- Übertragung: jede Nachricht/Datei ist ein Strom aus Blöcken (32 KiB), gesendet in Teilen zu 240 Byte; jeder Funkrahmen trägt einen HMAC. Jeder Block geht wie überall in Tropfen erst durch S1 und S2, dann S3 (das echte S1 mit 1a–1d → XChaCha20-Poly1305 → AES-256-CTR, je Schicht ein eigener Sitzungsschlüssel). Eine alte Tropfen-Version ohne diese Schichten wird abgelehnt (mit Hinweis zum Aktualisieren). Der Empfänger quittiert, was angekommen ist – nur Fehlendes wird wiederholt.
- Anpassung: wer sendet, schickt [Quittung] [kurzer Testrahmen] [Datenblock ≈ 16 s]. Der Empfänger misst und empfiehlt mit der Quittung die schnellste sichere Stufe für den nächsten Block – Band, Modulation, Coderate, Spitzenbegrenzung und Pegel ändern sich laufend, auch mitten in einer Datei. Fehlgeschlagene Rahmen erhöhen die Reserve; bleibt die Quittung aus, wird robuster wiederholt; nach mehreren vergeblichen Versuchen gilt die Verbindung als verloren.
- Nutzanteil ≈ 65–75 % des Roh-Tempos (Quittungen, Testrahmen, Umschaltpausen); im Vollduplex kommt fast die doppelte Menge durch, wenn beide Seiten senden.

Sicherheit: Mit gemeinsamem Schlüsselbund kann sich nur verbinden, wer ihn hat – mit den Standard-Schlüsseln also jeder (Tropfen warnt; ist der Tausch erlaubt, wird dann trotzdem getauscht). Über die Luft geht nichts aus dem Schlüsselbund (ab 3.9.7: kein Fingerabdruck, keine Kennung, kein Prüfwert) – wer mithört, kann aus einem Mitschnitt keine Passwörter durchprobieren; wer selbst ruft, kann pro Ruf genau ein Passwort testen (CPace). Mithörer sehen, dass eine Verbindung besteht und wie viel übertragen wird, nicht was. Der gemerkte (automatische) Schlüsselbund liegt lesbar im Einstellungsordner – oder verschlüsselt, wenn „Schützen…“ an ist. Ehrlich: geprüft mit simulierten Funkstrecken (Walkie-Talkie-FM, FM-Datenbuchse, AM mit Schwund; Rauschen, Takt- Abweichung, Einbrüche mitten in der Übertragung, verlorene Quittungen, eigenes Echo) und simulierten Soundkarten – nicht mit echten Funkgeräten. Vor dem Ernstfall in Ruhe mit zwei Stationen ausprobieren. Rechtliches: Im Amateurfunk sind verschlüsselte Aussendungen in Deutschland und fast allen anderen Ländern verboten; auf Jedermann-Funk (PMR446, Freenet, CB) sind Datenaussendungen je nach Land und Kanal eingeschränkt.

## Automatische Korrektur (Bits und BFSK)

Gilt für ALLE Stufen, auch S3. Bei Bits/Audio wird probiert: jeder Kandidat aus der Audio-Messung × Invertieren × Rückwärts × 8 Bit-Versätze. Bei Stufe 2 und 3 entscheidet die Prüfsumme (Poly1305 bzw. HMAC) – es wird nichts geraten, ein Treffer ist sicher richtig. Danach Bitfehler-Korrektur:

- „sichtbare“ Fehler (ein Zeichen ist kein QWERTZ32-Zeichen mehr): bis zu 4 Bit-Flips, bevorzugt an unsicheren Bits;
- zusätzlich EIN „unsichtbarer“ Fehler (ein gültiges Zeichen wird zu einem anderen gültigen Zeichen);
- S3: Fehler im Salt behebt der Mehrheitsentscheid sofort. Argon2id läuft höchstens für 3 verschiedene Salts.

Grenze: zwei oder mehr unsichtbare Fehler sind ohne zusätzliche Fehlerkorrektur-Codes nicht behebbar – genau dafür hat OFDM seine LDPC-Codes. Bei Stufe 1 gibt es keine Prüfsumme: Kandidaten werden nach Plausibilität sortiert und mit der S1-Strukturprüfung bestätigt. Die Suche dauert höchstens 45 Sekunden (mit Fortschritt; abbrechbar).

## Technische Referenz

```text
QWERTZ32-Alphabet: qwertzuiopasdfghjklyxcvbnm234567 (5 Bit je Zeichen, Rest-Bits = 0, kein Padding-Zeichen)
S2 = QWERTZ32( Nonce 24 | XChaCha20-Poly1305_k( 04 | Bindung 32 | p | Zufall[p] | UTF-8(S1) , AAD=Kontext ) )
     Wurzel_S2 = Argon2id → scrypt → HKDF (Master S2, Salt aus Master S1); Nonce = Zufall 22 | Kennzeichen 2
     k = HKDF-SHA-512(Wurzel_S2, Salt=Nonce, Info=Kontext|"msg"), Bindung = HKDF(…|"bindung"); p füllt auf 64 auf
S3 = QWERTZ32( Salt 32 ×3 | Nonce 24 | Tag 32 | C )
     Schlüssel = HKDF(Argon2id(320 MiB, t=4, p=4) → scrypt(N=2^17, r=8)) → k_aead, k_shake, k_aes, k_mac
     B = "T3" | Länge 4 | S2-Bytes | 00… bis Vielfaches von 256
     C = AES-256-CTR_k_aes,IV=Nonce[0:16]( XChaCha20-Poly1305_k_aead( B ⊕ SHAKE256(k_shake|Nonce) ) )
     Tag = HMAC-SHA-512(k_mac, Kontext | Salt | Nonce | C)[0:32]
Formaterkennung S3 über die Rohlänge L: (L − 168) mod 256 = 0 → 3.x; (L − 104) → 2.1; (L − 72) → 2.0
Datei (.trpf): "TRPF" | 03 | Stufe | Flags | 00 | Blockgröße u32 | Nonce2 24 | Nonce1 24 [| Salt3 32 | Nonce3 24]
     Blöcke: Länge u32 | Chiffrat …, Ende = Länge 0 [| HMAC-SHA-512[0:32] bei Stufe 3]; Block 0 = Metadaten (JSON)
     je Block i: S1 (1a–1d auf Bytes, k1 mit Nonce1), dann S2: XChaCha20-Poly1305(k2, Nonce2[0:16] | i),
     AAD = SHA-512(Kopf)[0:32] | i | letzter?; in Block 0 vor dem S1-Inhalt die Schlüssel-Bindung (32 Byte)
     S3 zusätzlich: ⊕ SHAKE256(k_shake | Nonce3 | i), XChaCha20-Poly1305, AES-256-CTR(IV = SHA-256(Nonce3 | i)[0:16])
Schlüsselbund-WAV (BFSK): ("TRSB" | 01 | Länge 2 | zlib(JSON) | SHA-256[0:8]) × 3
OFDM-WAV: Vorlauf-Ton | Rahmen | Rahmen | … (jeder Rahmen: Präambel 2 × Training | Kopf | Daten | Postambel)
     Profile: P0/P1 fs 8000 Hz, N 256; P2 fs 12000 Hz, N 384 → Trägerabstand 31,25 Hz, Schutzintervall 4 ms;
     Piloten: jeder 12. Träger (Versatz 3 je Symbol, +2,5 dB, BPSK aus SHAKE256); WAV in jeder Abtastrate
     Kopf: 64 Bit = Version 4 | Profil 3 | Modulation 3 | Rate 2 | Typ 3 | Länge 24 | Testindex 9 | CRC-16,
           LDPC (256, 64), verwürfelt, BPSK über 2–5 Symbole
     Typ: 1 = Stufe-2/3-Rohbytes, 2 = Stufe-1-Text, 3 = Schlüsselbund, 4 = Kanaltest, 5 = Sitzungspaket,
          6 = Steuer-/Berichtsrahmen, 7 = Direktverbindung
     Daten: Bytes | CRC-32 → LDPC (2304, k), verkürzt → Verschachtelung (SHAKE256-Permutation) → Verwürfelung
           → Gray-QAM (BPSK … 1024-QAM, mittlere Energie 1)
     LDPC: systematischer IRA-Code, Spaltengewicht 4, ohne 4er-Zyklen; Decoder Sum-Product (Fluten) oder
           Layered Sum-Product mit Genau-Nachlauf, bis 60 Iterationen, numpy float32
Sitzungspaket (Typ 5): "TF" | 01 | Inhalt (1 Nachricht S2/3, 2 S1-Text, 3 Bund, 8 Datei) | Sitzung 8 |
     Gesamtlänge 4 | K 2 | T 3 | Paketnummer 3 | T Bytes; Paket ≥ K: Σ c_j·Quelle_j über GF(256) (0x11D),
     c = SHAKE256("Tropfen/fountain/v1" | Sitzung | Nummer)[0:K]
Steuerrahmen (Typ 6, QPSK 1/2 in P0): "TC" 01 | zlib(JSON): ruf, bericht (Empfehlung + Messzeilen), daten
     (Ankündigung: Sitzung, Pakete, Dauer), ok, nachschub (fehlende Pakete)
Kanaltest: 10 Rahmen (P0/P1/P2 × 0/−6/−12 dB + P0/0 dB am Ende), QPSK 1/2 mit bekanntem SHAKE256-Inhalt,
     Begrenzung 3,6; Tempo-Messung-Probe: P0 0 dB, P0 −12 dB, P1 0 dB, P2 0 dB
Empfehlung: effektive SNR nach MIESM (BICM-Transinformation, Gauß-Hermite) ≥ Schwelle + Abstand + Schwankung
```

Alle Krypto-Bausteine stammen aus geprüften Bibliotheken (libsodium, OpenSSL/cryptography, argon2). Die mitgelieferte Testsuite prüft sie gegen offizielle Testvektoren (RFC 9106, RFC 7914, SP 800-38A, draft-irtf-cfrg-xchacha). Die Kaskade in S3 und der Datei-Container sind eigene Zusammenstellungen bekannter Bausteine und wurden nicht unabhängig begutachtet. Das OFDM-Modem ist eine eigene Implementierung nach Lehrbuch (WLAN/DVB-Bauweise), geprüft mit simulierten Funkstrecken.

## Aufbau und Tests

### Tropfen 3.9.7 ist ein Python-Paket in Schichten (jede benutzt nur die darunter)

```text
tropfen/deps, errors, resources   optionale Pakete, Fehlerarten, Grenzen/Budgets, Abbruch, Fortschritt,
                                  höchstens eine speicherharte Ableitung gleichzeitig, Speicherprüfung
tropfen/core/     Krypto          S1, S2, S3, Zusatz-Schichten, Unterschriften, Ablauf und Notiz, Schlüsselableitung,
                                  Datei-Container (.trpf, auch für mehrere), Fehlerschutz, Dateien in Teilen, Schlüsselbund
                                  aufteilen, Direktverbindung
tropfen/legacy/   Altformate      nur lesen: Tropfen 2.0/2.1
tropfen/audio/    Übertragung     BFSK, OFDM, LDPC, Kanaltest, Fountain-Code, Sitzungen, Live-Audio, Tempo-Messung,
                                  Direktverbindung, Funk-Arten mit 10 Stufen
tropfen/data/     Daten           Schlüsselbund (auch der automatische), Papierkorb, bekannte Unterschriften,
                                  Geräte-Sync, eigener Sync-Server, Tresor, Wartezeit, Protokoll, Sicherheitsschlüssel,
                                  Reisemodus, QR-Codes lesen, Dateitypen, Einstellungen, sicheres Schreiben und Löschen
tropfen/app/      Anwendung       Aufträge ohne Oberfläche (Verschlüsseln, Entschlüsseln, Funk, Dateien), Notfallkarten,
                                  Dateien zu einem Schlüsselbund suchen, direkt im Text anderer Apps (Android)
tropfen/laufwerk/ Laufwerke       Windows und Linux: Sektoren, Kopf, Umwandeln, Geheimfach, Zustand der Festplatte,
                                  Rechenwerk in C (kern/); überall: Laufwerk-Dateien ohne Einbinden (exFAT, FAT32,
                                  NTFS, ext4)
tropfen/gui/, tropfen/cli.py      Oberfläche (Hauptfenster mit Live-Leiste) und Kommandozeile
```

Grenzen gegen kaputte oder bösartige Eingaben: WAV ≤ 512 MiB, Text ≤ 32 MiB, Rahmen ≤ 512 KiB, Sitzung ≤ 4 MiB und 512 Pakete, Steuerrahmen ≤ 8 KiB, Datei-Metadaten ≤ 64 KiB, Auto-Suche ≤ 45 s; Dateien laufen im Datenstrom. Tests (Ordner tests, siehe LIESMICH.txt dort): Testvektoren, alle Stufen und Altformate, Datei-Container (MKV/AV1, Manipulation, große Dateien), Fountain-Code und Sitzungen, OFDM über simulierte Funkstrecken, Live-Funk mit zwei simulierten Stationen (Tempo-Messung, Nachschub, verlorene Rahmen, Threads), Kommandozeile, Abbruch/Fortschritt, Zufallseingaben gegen alle Parser (Fuzzing) und Geschwindigkeitsmessungen.

## Standardwerte

Master S1: A1B2C3D4 · Master S2: DULLUNGEN · Master S3: DACHADUS · Zusatzschlüssel: ÖLLERS55 – alle öffentlich bekannt (sie stehen im Programm), bitte für echte Geheimnisse ersetzen („Alle neu würfeln…“). Kalender aus. Schutz: 3. Audio-Verfahren: BFSK mit sr=48000, bps=1000, f0=750, f1=2500. OFDM: Band P0 (Funk 3 kHz), 64-QAM, Coderate 3/4 (9,2 kbit/s), Pegel 0 dB, Vorlauf 0,5 s, Decoder „Genau“, Rahmenlänge 12 s, WAV max. 0 (frei), Zusatzpakete 10 %. Kanaltest: Sicherheitsabstand 2 dB (+ gemessene Schwankung). Live-Funk: 48000 Hz, PTT VOX, Vor-/Nachlauf 0,15 s, automatisch antworten an, Wartezeit 1 s. Direktverbindung: dieselben Geräte wie Live-Funk, längste Sendung 0 (frei), Blöcke ≈ 16 s, Sicherheitsreserve 2–6 dB, Empfangsordner Downloads/Tropfen-Empfang; Fenster Live-Funk: Stufen „frei“, Schlüsseltausch aus, Vollduplex aus. Live-Leiste: Ein- und Ausgang „Standard“, Sendetaste: nichts schalten, Schlüsseltausch an, Stufen = gewählte Tempo je Richtung „Auto“ mit Fehlerschutz 1/2, Halbduplex, Wartezeit 0,6 s. Ton-Datei: Stufe 6, Fehlerschutz 1/2.
