# Was sich geändert hat – Versionen 3.4 bis 3.9.6

Die Neuerungen von 3.9.7 stehen in der Hilfe („Neu in 3.9.7“) und im Release auf GitHub.

## Neu in 3.9.6 bis 3.9.1

### 3.9.6

- Discord im Browser: Die Browser-Erweiterung bringt Tropfen automatisch auf discord.com – wie das Discord-Plugin (Schloss im Chat, automatisch entschlüsseln, Dateien, Panel, Live), ohne BetterDiscord/Vencord. Schlüsselbunde gemeinsam mit dem Erweiterungs-Fenster. Das Rechenwerk läuft in der Erweiterung, Discords Sicherheitsregeln bremsen es nicht.
- Die Erweiterung liegt jetzt in einem festen Ordner „Browser-Erweiterung“, den die Tropfen-App bei jeder Update-Prüfung auf den neuesten Stand bringt – einmal in Chrome/Edge laden, danach immer aktuell.

3.9.5:

- Fenster „Live-Funk“: Besteht eine Direktverbindung, gehen „Nachricht senden“, „Datei senden“, „Qualitätstest“ und „Senden abbrechen“ im oberen Teil jetzt über die Verbindung (verschlüsselt, mit Quittung) – vorher kam nur ein Hinweis. Ohne Verbindung wie bisher als Live-Funk an alle.
- Englische Oberfläche: Meldungen im Fenster „Live-Funk“ (Verbindungsaufbau, Schlüsseltausch, Senden, Tempo-Zeile) jetzt auch auf Englisch.

3.9.4:

- Immer aktuell: Tropfen holt neue Versionen selbst von GitHub – beim Start und alle 6 Stunden, im Hintergrund, nur mit passender Prüfsumme. Windows (MSI und portabel), Linux-AppImage, Python-Fassung und Android spielen das Update still ein; das Discord-Plugin (BetterDiscord) ersetzt sich selbst; die Web-App lädt immer die neueste Fassung. macOS, Vencord und die Browser-Erweiterung zeigen einen Hinweis mit Download. Einzelheiten: Kapitel 29.

3.9.3:

- Alle Plattformen haben jetzt alles, was es dort geben kann: Web-App und Browser-Erweiterung mit Live (Chat, Dateien, Sprechtaste, quantensicherer Schlüsseltausch) und Hilfe; im Discord-Plugin „Hilfe & Dokumentation“. Übersicht „Was gibt es wo?“ in Kapitel 16.
- Texte überall durchgesehen und erweitert: neue Antworten (Internet nötig? Wo liegen die Schlüssel? Schlüsselbund verloren?), Tabellen sauber ausgerichtet, einheitliche Schreibweise. Fehlende englische Übersetzungen ergänzt (z. B. die Sprechtaste im Plugin).
- Live: „■ Stop“ beendet sofort, auch wenn gerade viel gerechnet wird.
- Android: die APK im Release wird nur noch auf dem eigenen PC gebaut und mit dem Tropfen-Schlüssel signiert – Updates installieren sich einfach über die alte App.

3.9.2:

- Quantensicherer Schlüsseltausch: die Direktverbindung tauscht Schlüssel jetzt mit X25519 + ML-KEM-1024 (höchste NIST-Stufe), wenn beide Seiten 3.9.2 haben – Antwort auf den Aufruf von NSA/CISA vom Dezember 2026. Mit älteren Gegenstellen wie bisher ML-KEM-768. Neues Unterkapitel „Quantenrechner und neue Angriffe“ in Kapitel 23.
- Diese Hilfe ist neu geordnet: fünf Teile (Loslegen · So geht's · Probleme lösen · Sicherheit & Technik · Neues), oben „Kapitel“ zum Springen und „Suchen“. Neue Kapitel: Erste Schritte in 5 Minuten, das Hauptfenster von oben nach unten, Begriffe, Spiele & Discord, Android, Plugin/Web-App/Erweiterung, Erweiterungen & Sprachen und „Häufige Fragen und Probleme lösen“. Die englische Hilfe ist gleich aufgebaut und deutlich ausführlicher.
- Android: „Kapitel“ springt jetzt wirklich an die Stelle (auch sonst scrollen Textfelder genau dorthin).
- Web-App und Browser-Erweiterung haben jetzt auch Live (Ton-Verbindung mit Chat, Dateien und Sprechtaste – versteht sich mit App und Plugin) und Hilfe; das Discord-Plugin hat „Hilfe & Dokumentation“ im Panel. Alle Plattformen zeigen dieselbe Hilfe.
- Discord-Plugin 1.4.2: im Live-Funk-Fenster bleibt die Eingabezeile (Senden, Datei, Sprechen) immer sichtbar.
- GitHub: Seite mit Bildern aller Plattformen; Prüfsummen der Pakete werden einmal am Ende berechnet.

3.9.1:

- Sprechtaste im Live-Funk (Live-Leiste, Fenster Live-Funk, Discord-Plugin): gedrückt halten und sprechen, loslassen = die Sprachnachricht geht verschlüsselt raus (verbunden: über die Direktverbindung, sonst Live-Funk an alle). Kurz antippen = Aufnahme an, noch einmal antippen = senden (so am Handy). Die Gegenstelle spielt sie sofort ab und legt sie im Empfangsordner ab („Sprachnachricht-…wav“, 8 kHz, ≈ 4 KB je Sekunde, höchstens 60 Sekunden). Aufgenommen wird vom normalen Mikrofon (nicht vom Funk-Kabel), abgespielt über den normalen Lautsprecher.
- Fehlerschutz 1/3: noch robuster als 1/2 (braucht ≈ 2 dB weniger Signal, dafür ⅔ des Tempos). Wählbar bei „Fehlerschutz“ (Live-Leiste, Fenster Live-Funk, Ton-Datei, Discord-Plugin); „Auto“ nimmt 1/3 von selbst, wenn das Signal sehr schwach ist. Ältere Versionen (bis 3.9) können 1/3 nicht empfangen – beide Seiten aktualisieren.
- Im Bild verstecken: jetzt auch mit Fotos (JPG, WebP …) als Tarnbild; zu kleine Bilder werden automatisch vergrößert, sehr große Fotos auf ≈ 3 Megapixel verkleinert (schneller). Im Plugin/in der Web-App erscheint für das Tarnbild ein eigener Knopf (vorher öffnete sich die zweite Dateiauswahl manchmal gar nicht).
- Fenster Live-Funk („Mehr…“): eigenes Eingabefeld „Nachricht:“ (gleicher Text wie das Eingabefeld des Hauptfensters, Enter = senden).

## Neu in 3.9 – Geräte-Sync

Geräte-Sync: Schlüsselbunde auf PC, Handy, im Plugin und in der Web-App gleich halten.

## Neu in 3.9 – alles Weitere

- Sprache: oben rechts „Sprache: automatisch“ (wie das System), Deutsch, Englisch oder eine eigene Sprachdatei im Ordner „sprachen“ des Einstellungsordners (Vorlage: python tools/i18n_extract.py vorlage). Gilt nach Neustart.
- Einmal-QR (bei den gespeicherten Schlüsselbunden): der aktuelle Schlüsselbund als ruhender QR-Code, 5/15/60 Minuten gültig, je Gerät nur EINMAL annehmbar, immer mit einem Code (mündlich weitergeben). Die Handy-Kamera öffnet Tropfen Web (der Inhalt geht nie an einen Server); in App/Plugin den Link einfügen („Aus Zwischenablage entschlüsseln“ erkennt ihn auch).
- Im Bild verstecken: Datei mit Stufe 2/3 verschlüsseln und unsichtbar in ein PNG einbauen (niedrigstes Bit von Rot/Grün/Blau). Im Chat sieht man nur ein Bild. „Datei entschlüsseln…“ nimmt auch solche Bilder. Nur verlustfreie Wege benutzen – ein Dienst, der Bilder neu komprimiert, zerstört das Versteck (die Originaldatei schicken).
- Entschlüsselte Bilder bekommen eine Vorschau; Ergebnisse lassen sich aus dem Fenster ziehen oder im Ordner zeigen.
- Einrichtungshilfe (Live-Leiste): „Senden an“ und ein Prüf-Eingang (beim Kabel „CABLE Output“) wählen, Schleifentest: 2 Sekunden Prüftöne, Ergebnis mit Pegel, Störabstand, Verzögerung und Tipps. Gleicher Test im Discord-Plugin.
- Direktverbindung: Übertragungen sind fortsetzbar. Bricht die Verbindung ab, bleibt Fertiges im Empfangsordner unter „.tropfen-teile“ (auch nach einem Neustart, 30 Tage); beim nächsten Senden derselben Datei geht es dort weiter. Nach dem Wiederverbinden sendet Tropfen unfertige Dateien automatisch weiter.
- Live-Funk an alle (ohne Verbindung): Empfänger antworten versetzt; der Absender sammelt alle Bestätigungen und schickt Nachschub, solange einer etwas meldet („3 Empfänger haben bestätigt“).
- Erweiterungen: JSON-Dateien im Ordner „erweiterungen“ (Knopf „Erweiterungen…“): Textbausteine („:gruss“), Ersetzungen vor dem Verschlüsseln / nach dem Entschlüsseln, zusätzliche Sprachen. Bewusst KEIN ausführbarer Code. Gleiches Format im Discord-Plugin und in der Web-App (docs/ERWEITERUNGEN.md).
- Außerdem: Ordner verschlüsseln, Dunkelmodus/Kontrast/Schriftgröße, Drag & Drop, Explorer-Einbindung, Android „Teilen → Tropfen“, Installer (MSI, dmg, AppImage), Updates mit Prüfsumme, Web-App und Browser-Erweiterung.

## Neu in 3.8.6 – gespeicherte Schlüsselbunde

Einmal-QR: ein Schlüsselbund als QR-Code, einmal gültig (Hilfe, „Schlüsselbunde und Einmal-QR“).

## Neu in 3.8.5

- Keine Funk-Arten mehr („Walkie-Talkie“, „AM/FM“ …): die Verbindung misst alle Bänder und passt sich selbst an.
- Tempo von Hand: 13 Stufen bis 1024-QAM breit, daneben „Fehlerschutz“ 1/3 (am robustesten, ab 3.9.1) · 1/2 (Standard) · 2/3 · 3/4 · 5/6 · Auto – je Richtung, live und für Ton-Dateien; bis 29,7 kbit/s.
- „Als Spiel-Mikrofon…“: installiert auf Wunsch VB-CABLE (vom Hersteller, Signatur geprüft) und stellt „Senden an“ ein; Linux: virtuelles Mikrofon ohne Treiber.
- Fenster Live-Funk: Geräte = dieselben wie die Live-Leiste; keine Sendetaste mehr; „Invertieren“/„Rückwärts“ (gelten auch für Rundrufe); Vollduplex gilt sofort während der Verbindung.
- Kürzere Pausen im abwechselnden Betrieb (Wartezeit 0,6 s, schnellere Antwort und Wiederholung).
- „Schutz“ steht standardmäßig auf S3 (PC und Handy).

## Neu in 3.8

- Tempo je Richtung, auch von Hand (Live-Leiste und Fenster Live-Funk): „Tempo senden“ und „empfangen“ – Auto oder eine der 10 Stufen; wirkt sofort. Ton-Dateien: „Tempo“ bietet zusätzlich „Stufe 1“ … „Stufe 10“.
- Qualitätstest auf Knopfdruck: beide Richtungen werden neu gemessen, auch während einer Datei; wird nie abgelehnt. Ohne Verbindung: der Knopf startet Live bei Bedarf, sendet einen Kanaltest, die Gegenstelle (Live an) antwortet automatisch, und die Empfehlung wird übernommen – kein WAV-Herunterladen und Abspielen mehr (das geht weiterhin unter „Alle Einzelwerte zeigen“, für Strecken ohne Live).
- Live-Leiste: „Hören von“ und „Senden an“ getrennt (virtuelles Kabel für Spiele/Discord), „Geräte neu suchen“ liest wirklich neu ein; Sendetaste nur noch unter „Mehr…“ (eingeklappt); „Senden“ geht auch ohne Verbindung (an alle, die zuhören), Empfangenes wird gleich entschlüsselt.
- „Übertragung über“ statt „Funkgerät“, neu: „Sprach-Chat (Spiel, Discord …)“; die Auswahl „frei“ im Fenster Live-Funk entfällt – es gilt die Wahl im Hauptfenster.
- Trennen: die Trenn-Sendung wartet auf einen freien Kanal und geht zweimal raus (vorher blieb die Gegenstelle manchmal auf „verbunden“ hängen).
- Ungleiche Strecken (A hört gut, sendet schlecht – B umgekehrt): fehlt eine Quittung, wiederholt der Absender zuerst gleich schnell (meist ging nur die Quittung auf dem Rückweg verloren), fragt nach und fordert dabei selbst einen Qualitätstest an; die Gegenstelle quittiert dann robuster (BPSK statt QPSK), bis wieder alles ankommt. Erst bei weiteren Fehlversuchen wird langsamer gesendet.
- Beide Seiten brauchen 3.8 für Qualitätstest und Nachfrage (eine 3.7-Gegenstelle verbindet sich weiterhin, kennt beides aber nicht).

## Neu in 3.7

- Die einfache Ansicht und die Startauswahl sind wieder weg – es gibt eine Ansicht (--einfach/--erweitert werden still angenommen).
- Live-Leiste im Hauptfenster: verbinden, Code bestätigen, senden in höchstens 3 Klicks; Empfangenes in der Ausgabe; das Fenster Live-Funk ist nur noch „Mehr…“.
- Ton-Einstellungen vereinfacht: „Funkgerät“ × „Tempo“; die Einzelwerte unter „Alle Einzelwerte zeigen“.

## Neu in 3.6

- Live-Funk und Direktverbindung sind EIN Fenster („Live-Funk…“) mit einer Engine.
- Direktverbindung 2: Schlüsseltausch beim Verbinden (X25519 + ML-KEM-768, Vergleichscode, der gemeinsame Schlüsselbund wird gemerkt), Vollduplex, 10 Stufen je Funk-Art (Walkie-Talkie, FM, AM), Dateien jeder Größe im Datenstrom (statt bis 32 MiB), Übertragung abbrechen, eigene Schlüssel je Richtung, Vorwärts-Sicherheit. Nicht kompatibel mit der Direktverbindung von 3.5 (beide Seiten brauchen 3.6 – Tropfen sagt es).
- Ton-Voreinstellungen: je Funk-Art drei feste Stufen für WAV-Dateien.
- Dateien weit über 5 GB: .trpf im Datenstrom (geprüft mit 5 GiB), live ebenso.
- Fix: ohne argon2-cffi und ohne aktuelle „cryptography“ startete das Programm gar nicht (Importfehler) – jetzt startet es und sagt klar, welches Paket fehlt.

## Neu in 3.5

Direktverbindung zweier Programme per Ton: nur mit demselben Schlüsselbund, Chat und Dateien in beide Richtungen, laufende Anpassung von Band, Modulation, Coderate, Spitzenbegrenzung und Pegel, nur fehlende Teile werden wiederholt. Live-Funk und Laden ignorieren Rahmen einer Direktverbindung (statt einer Fehlermeldung). Kommandozeile: „entschluesseln“ ohne --stufe probiert die andere Stufe, wenn die vermutete nicht passt. Hilfe: das Inhaltsverzeichnis wird nicht mehr teilweise als Überschrift angezeigt.

## Neu in 3.4

Paket statt einer Datei (Schichten), Kommandozeile, „pip install“; Fortschritt mit Restzeit und Abbrechen für alle langen Vorgänge; Dateien jeder Größe verschlüsseln (Video AV1/MKV …) und per Funk senden; Sitzungen mit Fountain-Code über viele Rahmen/WAVs, Nachschub; mehrere Aufnahmen auf einmal laden; Live-Funk über die Soundkarte mit PTT (VOX, RTS/DTR, Hamlib rigctld), Tempo-Messung und automatischer Bestätigung; Zweiwege-Kanaltest (Antwort-WAV mit Ergebnis und Gegentest); schnellerer LDPC-Decoder (≈ 1,7× „Genau“, bis ≈ 2,6× „Schnell“); fein abgestimmte Spitzenbegrenzung je Modulation und Coderate mit Variante „sauber“ für sehr gute Signale – der Kanaltest wählt (in Simulationen nie langsamer als 3.3, teils eine Stufe schneller); Einstellungen werden gemerkt (ohne Geheimnisse); Speicherprüfung und nur eine speicherharte Ableitung gleichzeitig.
