"""Hilfe-Text (Dokumentation im Programm). Tabellen (SNR-Schwellen, Spitzenbegrenzung, Bitraten) werden aus den
   Konstanten im Code erzeugt – Hilfe und Programm können so nicht auseinanderlaufen."""
import re
from tropfen.audio.channeltest import OFDM_REQ_SNR
from tropfen.audio.ofdm import CLIP_TABLE, OFDM_MOD_NAMES, OFDM_MODS, ofdm_net_bps
from tropfen.version import VERSION


def _n(v, d=1):
    return f"{v:.{d}f}".replace(".", ",").replace("-", "−") if v is not None else "–"


def _snr_table() -> str:
    rows = ["    |  SNR in dB         Coderate 1/2    2/3    3/4    5/6"]
    for b in OFDM_MODS:
        rows.append(f"    |  {OFDM_MOD_NAMES[b]:<18s}" + "".join(f"{_n(v):>7s}" for v in OFDM_REQ_SNR[b]))
    return "\n".join(rows)


def _clip_table() -> str:
    rows = ["    |  Spitze/Effektivwert  Coderate 1/2    2/3    3/4    5/6"]
    for b in OFDM_MODS:
        rows.append(f"    |  {OFDM_MOD_NAMES[b]:<21s}" + "".join(f"{_n(v):>7s}" for v in CLIP_TABLE[b]))
    return "\n".join(rows)


def _rate_table() -> str:
    rows = ["    |  kbit/s netto      Coderate 1/3    1/2    2/3    3/4    5/6"]
    for pid in (0, 2):
        for b in OFDM_MODS:
            rows.append(f"    |  P{pid} {OFDM_MOD_NAMES[b]:<15s}" + "".join(f"{_n(ofdm_net_bps(pid, b, ri) / 1000):>7s}"
                                                                         for ri in (4, 0, 1, 2, 3)))
        if pid == 0:
            rows.append(f"    |  P1 BPSK … 1024-QAM  {_n(ofdm_net_bps(1, 1, 0) / 1000)} … {_n(ofdm_net_bps(1, 10, 3) / 1000)} "
                        "(wie P0 × 0,81)")
    return "\n".join(rows)


_TEXT = r"""
TROPFEN {{VERSION}} – HILFE & DOKUMENTATION

Inhalt (oben „Kapitel“ wählen oder „Suchen“):
   TEIL A – LOSLEGEN
      1. Was ist Tropfen?
      2. Erste Schritte in 5 Minuten
      3. Das Hauptfenster von oben nach unten
      4. Begriffe kurz erklärt
   TEIL B – SO GEHT'S
      5. Texte verschlüsseln und entschlüsseln
      6. Dateien, Ordner, Bilder und Laufwerke
      7. Schlüsselbunde, Personen und Einmal-QR
      8. Geräte-Sync (Schlüsselbunde auf PC, Handy und im Plugin gleich halten)
      9. Live-Funk in 1–3 Klicks: die Live-Leiste
      10. Direktverbindung: Chat, Dateien und Sprachnachrichten
      11. Live-Funk ohne Verbindung und das Fenster „Live-Funk“
      12. Spiele, Discord und virtuelles Kabel
      13. Ton-Dateien: BFSK, OFDM-Funkmodem und Kanaltest
      14. Lange Nachrichten, Sitzungen und Nachschub
      15. Android-App
      16. Discord-Plugin, Web-App und Browser-Erweiterung
      17. Erweiterungen und Sprachen
      18. Kommandozeile
   TEIL C – WENN ETWAS NICHT KLAPPT
      19. Häufige Fragen und Probleme lösen
      20. Meldungen – was sie bedeuten
      21. Automatische Korrektur (Bits und BFSK)
      22. Fortschritt, Abbrechen und Einstellungen
   TEIL D – SICHERHEIT UND TECHNIK
      23. Sicherheit – was Tropfen schützt und was nicht
      24. Die drei Stufen im Detail
      25. Geheimnisse und Schlüsselableitung
      26. Kalender
      27. Technische Referenz
      28. Aufbau und Tests
      29. Installation
      30. Standardwerte
   TEIL E – WAS IST NEU
      31. Neu in 3.9.7 bis 3.9.1
      32. Neu in 3.9 – Geräte-Sync
      33. Neu in 3.9 – alles Weitere
      34. Neu in 3.8.6 – gespeicherte Schlüsselbunde
      35. Neu in 3.8.5
      36. Neu in 3.8
      37. Neu in 3.7
      38. Neu in 3.6
      39. Neu in 3.5
      40. Neu in 3.4

TEIL A – LOSLEGEN

1. Was ist Tropfen?
   Tropfen macht aus Text und Dateien Geheimtext – und wieder zurück. Lesen kann ihn nur, wer dieselben Schlüssel hat.
   Der Geheimtext lässt sich auf jedem Weg verschicken: als Text (Discord, WhatsApp, Mail, SMS …), als Datei (.trpf),
   unsichtbar in einem Foto versteckt, als Ton (WAV) oder live über Funkgerät, Audiokabel oder Sprach-Chat.
   Tropfen gibt es für:
    |  PC (Windows, macOS, Linux)   dieses Programm – alles, was in dieser Hilfe steht
    |  Android                      dieselbe Oberfläche auf dem Handy (APK)
    |  Discord-Plugin               BetterDiscord/Vencord: Nachrichten im Chat automatisch ver- und entschlüsseln
    |  Web-App                      im Browser, auch offline: https://chaosmax4-hash.github.io/tropfen/
    |  Browser-Erweiterung          Chrome, Edge, Firefox: Text auf jeder Webseite ver- und entschlüsseln – und
    |                               Discord im Browser (discord.com) automatisch wie das Plugin
   Alle Versionen verstehen sich gegenseitig: was am PC verschlüsselt wird, öffnet das Handy, das Plugin und die Web-App.
   Das Wichtigste in einem Satz: Beide Seiten brauchen denselben Schlüsselbund – dann „Encodieren“ auf der einen und
   „Decodieren“ auf der anderen Seite (Kapitel 2).
   Was Tropfen NICHT ist: kein Messenger und kein Cloud-Dienst. Tropfen schickt nichts an einen Server; es verwandelt
   nur – verschickt wird über den Weg, den DU wählst.
   Was Tropfen alles kann – der Überblick:
   • Drei Stufen, die aufeinander aufbauen („Bis Stufe“; Kapitel 24):
     – Stufe 1 = S1: Verschleierung (vier interne Schritte 1a–1d). Sieht aus wie Buchstabensalat, ist aber KEINE
       moderne Verschlüsselung – allein nur für Spielereien.
     – Stufe 2 = S1 + S2: echte Verschlüsselung (XChaCha20-Poly1305) mit Master S2.
     – Stufe 3 = S1 + S2 + S3: Hochsicherheit mit Master S3 und Zusatzschlüssel – drei Chiffren verschiedener Bauart
       hintereinander. Empfohlen für alles Ernste.
   • Dateien und Ordner jeder Art und Größe (Videos, Fotos, PDF, Archive, viele Gigabyte) als „.trpf“ – Block für Block,
     mit verschlüsseltem Dateinamen; auf Wunsch unsichtbar in einem Foto versteckt (Kapitel 6).
   • Ton: BFSK (zwei Töne, einfach, ≈ 1 kbit/s) und das OFDM-Funkmodem mit eingebautem Kanaltest – über Walkie-Talkies,
     FM/AM im 3-kHz-Band je nach Signal 2–17 kbit/s, mit 5 kHz Audio-Bandbreite (Datenbuchse, Kabel) bis 29,7 kbit/s.
     Lange Nachrichten laufen als „Sitzung“ über viele Rahmen; verlorene Teile ersetzt Nachschub (Kapitel 13 und 14).
   • Live-Funk: senden und empfangen direkt über die Soundkarte, Tempo stellt sich selbst ein (Kapitel 9 und 11).
   • Direktverbindung: zwei Tropfen-Programme verbinden sich per Ton – mit demselben Schlüsselbund oder per
     Schlüsseltausch –, Chat, Dateien jeder Größe und Sprachnachrichten in beide Richtungen (Kapitel 10).
   • Schlüsselbunde je Person, Einmal-QR zum Weitergeben, verschlüsselter Geräte-Sync (Kapitel 7 und 8).
   • Eine Ansicht für alles; Einzelwerte für Fachleute unter „Details zeigen“. Deutsch, Englisch, Chinesisch und
     Japanisch, weitere Sprachen und Erweiterungen per Datei (Kapitel 17).
   • Nachrichten aus Tropfen 2.0/2.1 werden beim Decodieren automatisch erkannt (alte Stufe 4/5/6 = neue Stufe 1/2/3).

2. Erste Schritte in 5 Minuten
   1) Eigene Schlüssel anlegen: im Rahmen „Schlüsselbund“ auf „Alles neu erzeugen…“ klicken. Tropfen würfelt alle vier
      Geheimnisse (Master S1, S2, S3 und Zusatzschlüssel) und fragt, wo der Schlüsselbund gespeichert werden soll.
      Solange die roten Standardwerte drinstehen, ist NICHTS geheim – sie stehen öffentlich im Programm.
   2) Unter „Gespeicherte Schlüsselbunde“ → „Aktuellen speichern als…“ einen Namen vergeben (z. B. „Anna“). Später
      wählst du je Person den passenden Bund und klickst „Einsetzen“.
   3) Den Schlüsselbund der anderen Person geben – persönlich, per USB-Stick, als Einmal-QR (Kapitel 7) oder beim ersten
      „Live verbinden“ automatisch (Kapitel 9). Danach den „Fingerabdruck“ vergleichen (vorlesen): beide gleich = gut.
   4) Schreiben: Text ins Eingabefeld, „Bis Stufe“ auf 3 lassen, „Encodieren“. Der Geheimtext steht in der Ausgabe;
      „Kopieren Ausgabe“ und verschicken, wie du willst.
   5) Lesen: Geheimtext einfügen (oder gleich „Aus Zwischenablage entschlüsseln“) und „Decodieren“. Tropfen erkennt die
      Stufe selbst; der Klartext steht in der Ausgabe.
   Kurzrezepte für alles Weitere:
   • Live in 1–3 Klicks (Live-Leiste im Hauptfenster): „Hören von“ und „Senden an“ wählen (einmalig), dann beide
     Seiten „Live verbinden“ (Klick 1) → beim ersten Mal den Vergleichscode vorlesen und „Code stimmt“ (Klick 2) → oben
     Text eintippen, „Senden“ (Klick 3). Was die Gegenstelle schickt, steht in der Ausgabe. Danach geht es ohne Code.
   • Sprachnachricht: verbunden „Sprechen (halten)“ gedrückt halten, sprechen, loslassen (Kapitel 10).
   • Dateien: „Datei verschlüsseln…“ → Datei wählen → es entsteht „name.ext.trpf“. Das Gegenüber: „Datei
     entschlüsseln…“ → .trpf wählen → Zielordner → die Datei erscheint mit ihrem Originalnamen.
   • Datei im Foto verstecken: „Im Bild verstecken…“ → Datei → Foto → speichern (Kapitel 6).
   • Über Funk mit WAV-Dateien (OFDM): Verfahren „OFDM-Funkmodem“ wählen → „Kanaltest-WAV erzeugen…“ → über Funk
     senden und beim Empfänger aufnehmen → „Kanaltest auswerten…“ → „Empfehlung übernehmen“ (oder dem Absender die
     Antwort-WAV zurückschicken, Kapitel 13) → „Encodieren“ (Ausgabe „Audio WAV“) → WAV(s) über Funk senden → der
     Empfänger nimmt auf, „Laden… (Text/WAV)“ (auch mehrere Aufnahmen auf einmal), dann „Decodieren“.
   • Live-Funk mit allen Einstellungen (Auto-Rate ohne Verbindung, Vollduplex, Verlauf …): „Mehr…“ in der Live-Leiste.
   Tipp: Die Statuszeile sagt nach jedem Schritt, was passiert ist und welche Formate erkannt wurden; der Balken
   darunter zeigt Fortschritt und Restzeit, „Abbrechen“ stoppt lange Vorgänge.

3. Das Hauptfenster von oben nach unten
   Kopfzeile: Versionsnummer und „Bereit: S1 ✓ S2 ✓ S3 ✓“ – zeigt, ob alle Bausteine für die drei Stufen da sind (✗ =
      ein Paket fehlt, Kapitel 29). Daneben: „Hilfe / Dokumentation“ (dieses Fenster), Hell/Dunkel/„Wie System“, Sprache
      (Deutsch, English, 简体中文, 日本語 oder eigene Sprachdatei – gilt nach Neustart), „Kontrast“ und A− / A+ für die
      Schriftgröße.
   Eingabe: hier steht, was verschlüsselt oder entschlüsselt werden soll. „Eingabe-Format“ Auto erkennt 0/1-Bits beim
   Entschlüsseln selbst; verschlüsselt wird bei Auto immer der Text, wie er dasteht.
   Live-Funk (Live-Leiste): Ton-Verbindung zu einer Gegenstelle – „Hören von“ / „Senden an“, Tempo und Fehlerschutz je
      Richtung, „Live verbinden“, „Senden (Eingabefeld)“, „Datei senden…“, „Sprechen (halten)“, „Qualitätstest“,
      „■ Trennen / aus“ und „Mehr…“ (Fenster Live-Funk mit allen Schaltern). Kapitel 9 bis 12.
   Schlüsselbund: „Alles neu erzeugen…“, „Schlüsselbund speichern…“ / „laden…“ (.json oder .wav) und der Fingerabdruck
      (16 Zeichen – gleicher Fingerabdruck = gleiche Schlüssel). Kapitel 7.
   Gespeicherte Schlüsselbunde (Personen): Liste deiner Bunde, „Einsetzen“, „Aktuellen speichern als…“, „Löschen…“,
      „⟳ Geräte-Sync…“ (Kapitel 8), „▦ Einmal-QR…“ (Kapitel 7) und „Erweiterungen…“ (Kapitel 17).
   S1 / S2 / S3: die vier Geheimnisse mit „Würfeln“ und Stärkeanzeige. Rot = Standardwert oder schwach.
   Bis Stufe: 1 = nur Verschleierung, 2 = echte Verschlüsselung, 3 = Hochsicherheit (empfohlen). Kapitel 24.
   Kalender: macht ein Datum zum Teil des S1-Schlüssels (selten nötig). Kapitel 26.
   Dateien: „Datei verschlüsseln…“, „Ordner verschlüsseln…“, „Datei entschlüsseln…“, „Im Bild verstecken…“, „Datei per
      Funk (OFDM-WAV)…“ und „Ergebnis zeigen“. Dateien kann man auch einfach aufs Fenster ziehen. Kapitel 6.
   Ausgabe-Format: Text/Code, Binär (0/1) oder Audio WAV.
   Ton (WAV und Live-Funk): Verfahren (OFDM-Funkmodem oder BFSK), „Tempo“ und „Fehlerschutz“ für Ton-Dateien,
      „Qualitätstest (live, automatisch)“, Kanaltest ohne Live und unter „Details zeigen“ alle Einzelwerte. Kapitel 13.
   Knopfleiste: „Encodieren“, „Decodieren“, „Aus Zwischenablage entschlüsseln“, „Kopieren Ausgabe“, „Speichern…“,
      „Laden… (Text/WAV)“; darunter die Ausgabe, die Statuszeile und der Fortschrittsbalken mit „Abbrechen“.
   Tastatur (PC): Strg+Eingabe = Encodieren, Strg+Umschalt+Eingabe = Decodieren, Strg+Plus / Strg+Minus / Strg+0 =
      Schrift größer/kleiner/normal, F1 = diese Hilfe. Dateien und Ordner kann man aufs Fenster ziehen.
   Tipp: Die Statuszeile sagt nach jedem Schritt, was passiert ist. Am Handy ist alles gleich, nur untereinander.

4. Begriffe kurz erklärt
   • Schlüsselbund – Eine Datei mit allen vier Geheimnissen (Master S1, S2, S3, Zusatzschlüssel). Wer sie hat, kann
     alles lesen – wie ein Haustürschlüssel. Nie offen verschicken.
   • Fingerabdruck – 16 Zeichen, aus dem Schlüsselbund berechnet. Gleich auf beiden Seiten = gleiche Schlüssel.
   • Stufe (S1/S2/S3) – Wie stark verschlüsselt wird. S3 = drei verschiedene Verfahren übereinander (Kapitel 24).
   • Geheimtext / Code – Das verschlüsselte Ergebnis (Buchstaben qwertz… und Ziffern 2–7) – darf jeder sehen.
   • .trpf – Eine verschlüsselte Datei. Name, Größe und Datum stecken verschlüsselt darin.
   • Live / Live-Funk – Tropfen sendet und hört direkt über die Soundkarte (Funkgerät, Kabel, Lautsprecher/Mikrofon).
   • Direktverbindung – Feste Verbindung zwischen zwei Tropfen-Programmen per Ton: Chat, Dateien, Sprachnachrichten.
   • Schlüsseltausch – Beim ersten Verbinden erzeugen beide Seiten gemeinsam neue Schlüssel (auch quantensicher);
     den 6-stelligen Vergleichscode vorlesen und bestätigen.
   • Gegenstelle – Das andere Gerät/Programm, mit dem du verbunden bist.
   • OFDM / BFSK – Zwei Arten, Daten als Ton zu senden: OFDM ist schnell und robust, BFSK einfach und langsam.
   • Tempo – Wie schnell gesendet wird (Stufe 1 = sehr robust, Stufe 13 = sehr schnell). Auto misst selbst.
   • Fehlerschutz – Wie viele zusätzliche Prüf-Bits mitgehen: 1/3 am robustesten, 5/6 am schnellsten.
   • Qualitätstest – Kurze Messung der Ton-Strecke; danach stellt Tropfen das Tempo selbst richtig ein.
   • Sitzung / Nachschub – Lange Daten werden in viele Pakete zerlegt; fehlende Pakete werden einfach nachgeschickt.
   • Virtuelles Kabel – Ein Audio-Treiber (z. B. VB-CABLE), damit Spiele/Discord Tropfen als Mikrofon hören.
   • Geräte-Sync – Hält deine gespeicherten Schlüsselbunde auf PC, Handy und im Plugin gleich (verschlüsselt).
   • Einmal-QR – Schlüsselbund als QR-Code, der nur kurz gilt und je Gerät nur einmal angenommen wird.

TEIL B – SO GEHT'S

5. Texte verschlüsseln und entschlüsseln
   Verschlüsseln: Text ins Eingabefeld → „Bis Stufe“ wählen (3 empfohlen) → Ausgabe-Format „Text/Code“ → „Encodieren“.
   Entschlüsseln: Geheimtext einfügen → „Decodieren“. Ist „Bis Stufe“ 2 oder 3, erkennt Tropfen Stufe 2 und 3 selbst.
   Schneller: „Aus Zwischenablage entschlüsseln“ nimmt, was du gerade kopiert hast, und entschlüsselt es sofort (erkennt
   auch Einmal-QR-Links und Schlüsselbunde).
   Welche Stufe? Für alles Ernste Stufe 3 (ein paar Sekunden Rechenzeit je Nachricht, braucht ≈ 450 MiB freien Speicher).
   Stufe 2 ist auch echte Verschlüsselung und schneller. Stufe 1 ist nur Verschleierung (Spielerei).
   Eingabe und Ausgabe im Detail:
   • Eingabe-Format „Auto“: beim Entschlüsseln gilt eine reine 0/1-Folge als Bits. Beim Verschlüsseln wird immer der
     Text verschlüsselt, wie er dasteht – auch „01000001“ (die Statuszeile weist darauf hin). Bits als Eingabe zum
     Verschlüsseln: „Binär“ wählen (Vielfaches von 8, gültiges UTF-8).
   • Ausgabe-Format: Text/Code, Binär (0/1) oder Audio WAV (Speicherort wird abgefragt; Verfahren BFSK oder OFDM).
   • Bit-Optionen „Invertieren“ und „Rückwärts“ wirken auf die Bit-Ausgabe und auf BFSK; beim Decodieren werden sie
     mit „Automatisch anpassen“ ohnehin selbst erkannt. Auf OFDM wirken sie nicht (nicht nötig).
   • Leerzeichen und Zeilenumbrüche am Anfang/Ende bleiben exakt erhalten (auch beim Kopieren/Speichern).
   • „Laden… (Text/WAV)“: eine Textdatei ODER eine bzw. mehrere WAV-Aufnahmen (Mehrfachauswahl mit Strg/Shift).
   Decodieren und alte Formate:
   Ist „Bis Stufe“ 2 oder 3, erkennt Tropfen selbst, ob die Nachricht Stufe 2 oder 3 ist (die Statuszeile sagt es).
   Jede Stufe erkennt ihr Format selbst:
   • S3: an der Länge (Tropfen 3.x, 2.1 = „S6 v2“, 2.0 = „S6 v1“).
   • S2: neues Format zuerst, sonst Tropfen-2.x-„S5“ (Master S2 = alter Master S5).
   • S1: neues Format zuerst, sonst Tropfen-2.x-„S1–S4“ (Master S1 = alter Master S1–S4).
   Die Statuszeile zeigt den erkannten Weg, z. B. „S3 v3 → S2 v4 → S1 v3“. Altformate werden nur gelesen.

6. Dateien, Ordner, Bilder und Laufwerke
   „Datei verschlüsseln…“ verschlüsselt jede Datei (MKV/WebM mit AV1, VP9, H.264/H.265, MP4/MOV, Fotos, PDF, Office,
   Archive, Programme …) mit Stufe 3, wenn „Bis Stufe“ = 3, sonst mit Stufe 2. Ergebnis: „name.ext.trpf“.
   • Wie bei Nachrichten kommen immer zuerst S1 und S2: Stufe 2 = S1 + S2, Stufe 3 = S1 + S2 + S3. Auch für Dateien
     ist S1 das echte S1 mit seinen vier Schritten 1a–1d (früher S1–S4) und Tropfens Alphabet: jedes Byte wird ein
     Zeichen aus 256 Zeichen (S1-Symbole, QWERTZ, Hiragana, Katakana, Kyrillisch, Hebräisch, Hindi, Arabisch,
     Chinesisch), dann Vertauschen, Digraph und Feistel mit Spalten-Tausch und Maske – mit Schlüsseln aus Master S1.
     Die Datei wird dabei nicht größer (keine Füllpaare). Ältere .trpf-Dateien lassen sich weiter öffnen.
   • Datenstrom in Blöcken zu 1 MiB: beliebig große Dateien (auch viele GB) bei wenig Arbeitsspeicher; Fortschritt und
     Restzeit werden angezeigt, „Abbrechen“ hinterlässt keine halbe Datei.
   • Jeder Block ist einzeln authentisiert (Poly1305) und nummeriert; ein Bit „letzter Block“ erkennt Abschneiden
     und Anhängen. Stufe 3 legt wie bei Nachrichten SHAKE256 → XChaCha20-Poly1305 → AES-256 übereinander (Schlüssel aus
     Master S3 + Zusatzschlüssel mit Zufalls-Salt) und sichert die ganze Datei mit HMAC-SHA-512.
   • Name, Größe, Datum und Dateityp stehen VERSCHLÜSSELT im ersten Block. Beim Entschlüsseln entsteht die Datei mit
     ihrem Originalnamen im gewählten Ordner (gibt es ihn schon: „name (entschlüsselt).ext“). Erst nach vollständiger
     Prüfung wird sie angelegt – eine veränderte Datei ergibt eine klare Fehlermeldung und nie ein halbes Ergebnis.
   • Kompression: nur wenn sie sich lohnt. Videos, Fotos, Audio und Archive sind schon komprimiert (bleiben, wie sie
     sind); Text, Tabellen, unkomprimierte Bilder/WAV werden vorher mit zlib verkleinert.
   • Dateityp-Erkennung am Inhalt (nicht am Namen): bei MKV/WebM und MP4 auch Video- und Ton-Codec (AV1, VP9, HEVC …).
   • Sichtbar bleibt nur die ungefähre Größe (auf 1 MiB-Blöcke genau) und ob es Stufe 2 oder 3 ist.
   • „Datei per Funk (OFDM-WAV)…“: verschlüsselt die Datei genauso und erzeugt WAV(s) als Sitzung (Kapitel 14; bis
     4 MiB, praktisch eher bis einige 100 KiB – 1 MiB dauert bei 9 kbit/s etwa 15 Minuten). Beim Empfänger fragt
     Tropfen nach dem Laden, ob die Datei gleich entschlüsselt und gespeichert werden soll.
   Ordner: „Ordner verschlüsseln…“ packt einen ganzen Ordner in EINE .trpf (oder verschlüsselt auf Wunsch jede Datei
   einzeln). Beim Entschlüsseln entsteht der Ordner wieder, mit allen Unterordnern.
   Ziehen & Ablegen: Dateien und Ordner einfach aufs Fenster ziehen; das Ergebnis lässt sich mit „Ergebnis zeigen“
   im Ordner öffnen oder (Windows) aus dem Fenster ziehen.
   Rechtsklick und Doppelklick (von selbst eingetragen, nur für dich, ohne Adminrechte; an und aus mit dem Knopf
   „Explorer / Rechtsklick…“ bzw. „Rechtsklick…“ ganz oben):
   • Windows: „Mit Tropfen verschlüsseln“, „Senden an → Tropfen“, Doppelklick auf .trpf, Laufwerke (siehe unten).
   • Linux: Doppelklick auf .trpf und „Mit Tropfen verschlüsseln/entschlüsseln“ in Dolphin, Nemo und Thunar; in Dateien
     (GNOME) und Caja steht es unter „Skripte“. Eingetragen wird nur, was auf dem Rechner da ist.
   • macOS: im Finder unter „Schnellaktionen“ bzw. „Dienste“; Doppelklick auf .trpf öffnet Tropfen.app.
   Im Bild verstecken: die Datei wird mit Stufe 2/3 verschlüsselt und unsichtbar in ein Bild eingebaut (im niedrigsten
   Bit von Rot, Grün und Blau). Im Chat sieht man nur ein Foto.
   • So geht's: „Im Bild verstecken…“ → Datei wählen → Tarnbild wählen (Foto: JPG, PNG, WebP …; Abbrechen = schlichtes
     Farbbild) → Speicherort. Das Ergebnis ist immer ein PNG.
   • Zu kleine Bilder werden automatisch vergrößert, sehr große Fotos auf ≈ 3 Megapixel verkleinert (schneller).
   • Ein Bild fasst höchstens ≈ 14 MiB verschlüsselte Daten (40 Millionen Bildpunkte). Größeres als Datei verschlüsseln.
   • Öffnen: „Datei entschlüsseln…“ und das Bild wählen – Tropfen findet das Versteck selbst.
   • Nur verlustfreie Wege benutzen: Dienste, die Bilder neu komprimieren (viele Messenger, Vorschaubilder), zerstören
     das Versteck. Discord liefert die Originaldatei – dort klappt es; im Zweifel „als Datei“ senden.
   • Das Bild verbirgt die Datei vor dem Auge – nicht vor Analyse-Werkzeugen (Steganalyse): wer gezielt sucht, kann
     erkennen, DASS etwas versteckt ist. Geheim bleibt der Inhalt durch die Verschlüsselung (Stufe 2/3).
   Vorschau: entschlüsselte Bilder (PNG/GIF) zeigt Tropfen gleich in einem kleinen Fenster.
   Laufwerke und Ordner verschlüsseln (wie BitLocker) – Knopf „Laufwerke verschlüsseln…“. Windows (mit
   Administratorrechten): ganze Festplatten, Partitionen, USB-Sticks, einzelne Ordner – oder eine Container-Datei, die
   wie ein Laufwerk aussieht. Linux: einzelne Ordner, Container-Dateien und Laufwerke aus Windows, siehe unten.
   • Drei Schichten wie bei Nachrichten: S1 → S2 → S3, jede mit eigenem Zufallsschlüssel. S1 ist das echte S1 (1a–1d
     mit Tropfens Alphabet, für jeden Sektor neu gemischt), S2 und S3 sind je XTS-AES-256. Aufgeschlossen
     wird mit dem GANZEN Schlüsselbund – Master S1, Master S2, Master S3 und Zusatzschlüssel (Argon2id + scrypt, für S3
     mit 320 MiB). Alle vier Teile gehören zusammen: fehlt einer oder ist einer falsch, bleibt das Laufwerk zu. Ein
     einzelnes Passwort gibt es bei neuen Laufwerken nicht mehr. Der öffentliche Standard-Schlüsselbund geht nie.
   • Schlüsselbund wählen: einen gespeicherten aus dem Hauptfenster, den automatischen (Direktverbindung), eine Datei
     (.json/.txt/.wav) oder von Hand eintippen.
   • Wiederherstellungsschlüssel: entweder KEINER oder 512 Zeichen aus allen Alphabeten, die Tropfen hat (639
     verschiedene Zeichen – Latein, Griechisch, Kyrillisch, Arabisch, Hebräisch, Hindi, Chinesisch, Japanisch, Symbole
     … ≈ 4772 Bit). Er wird beim Anlegen gezeigt: als Datei woanders sichern (z. B. USB-Stick). Ohne Schlüsselbund UND
     ohne diesen Schlüssel sind die Daten für immer weg. Zum Entsperren die Datei laden oder den Text einfügen.
   • Ohne Datenverlust (wie BitLocker): ein NTFS-Laufwerk wählen. Tropfen verkleinert das Dateisystem um 32 MiB (dort
     liegen Kopf und Schlüssel). Das Laufwerk ist sofort wieder da – mit demselben Buchstaben – und wird im Hintergrund
     verschlüsselt. Pausieren geht. Stromausfall mittendrin schadet nicht (Journal): beim nächsten Entsperren geht es
     an derselben Stelle weiter. Doch nicht? „Tropfen entfernen“ geht auch mittendrin.
   • Defekte Stellen auf der Festplatte halten nichts auf: Tropfen lässt sie, wie sie sind, macht mit dem Rest weiter und
     sagt Bescheid. Nimmt die Festplatte eine Weile nichts an (Wackelkontakt), hält das Umwandeln an, und nichts geht
     verloren – danach „Umwandlung fortsetzen“.
   • Wie lange das dauert, zeigt Tropfen vorher an. Leere Stellen gehen schnell: „Gründlich“ überschreibt sie mit Zufall –
     Reste gelöschter Dateien sind dann weg. Ohne „Gründlich“ bleiben sie, wie sie sind, und nur der belegte Platz wird
     verschlüsselt (wie bei BitLocker „nur verwendeten Speicherplatz“). Bei einer großen, halb leeren Platte spart das
     viele Stunden. Gibt es Schattenkopien von dem Laufwerk, wandelt Tropfen immer alles um, damit sie heil bleiben.
   • „Das Laufwerk wird benutzt“: Tropfen zeigt, was es offen hält (Programme mit offenen Dateien, Dienste,
     Explorer-Fenster), und bietet an: Explorer-Fenster schließen und nochmal, nochmal versuchen, oder „Trotzdem
     übernehmen“ – wie chkdsk /X: Windows meldet das Laufwerk kurz ab, danach gehört es Tropfen. Ungespeicherte
     Änderungen in Programmen, die dort gerade Dateien offen haben, gehen dabei verloren. Tropfen selbst hält das
     Laufwerk nie mehr fest.
   • Ordner wie BitLocker: Rechtsklick auf einen Ordner → „Tropfen“ → „Ordner verschlüsseln (bleibt an seinem
     Platz)…“ – oder im Fenster „Neu“ → „Ordner verschlüsseln“. Der Ordner bleibt, wo er ist: entsperrt ist er ganz
     normal benutzbar (alle Programme sehen D:\Privat\…), gesperrt ist er leer bis auf einen Hinweis und ein
     Schloss-Symbol – speichern lässt sich dort dann nichts. So geht es: neben dem Ordner liegt versteckt ein
     verschlüsselter Container (Name.tropfen.tlw, ebenfalls S1 → S2 → S3); entsperrt wird er IN dem Ordner
     bereitgestellt (NTFS-Bereitstellungspunkt). Beim Umwandeln kopiert Tropfen alles hinein, vergleicht JEDE Datei
     mit dem, was wirklich im Container steht (SHA-256), und löscht erst dann die Originale – nur unveränderte. Ist eine Datei gerade offen, bleibt sie liegen
     (nichts geht verloren): Programm schließen, dann „Mehr → Ordner fertig sperren“. Die gelöschten Originale liegen
     danach nur noch als freier Platz auf dem Laufwerk – „Danach den freien Platz überschreiben (cipher /w)“ macht sie
     wirklich unlesbar (dauert). Rechtsklick → „Tropfen-Ordner entsperren/sperren“; „Mehr → Ordnerschutz entfernen…“
     macht wieder einen normalen Ordner (zurückkopieren, vergleichen, erst dann den Container löschen). Nicht möglich:
     Laufwerke ohne NTFS, Ordner mit Links/Junctions, Ordner in OneDrive/Dropbox & Co. (die Cloud würde die Dateien beim
     Sperren löschen), Windows-/Programmordner.
     Umbenennen und verschieben: Der gesperrte Ordner darf anders heißen oder woanders liegen, auch auf einem USB-Stick an
     einem anderen PC. Rechtsklick → „Tropfen-Ordner entsperren“ findet den Container daneben oder holt ihn nach.
   • Neu einrichten: eine Partition oder ein ganzer Datenträger (z. B. USB-Stick) – alles darauf wird gelöscht.
     „Gründlich“ verschlüsselt auch den freien Platz, damit alte Reste unlesbar werden.
   • Container: eine Datei (.tlw) in beliebiger Größe, z. B. auf C:, einem anderen Laufwerk oder einem USB-Stick. Unter
     Windows wächst sie erst beim Schreiben (außer mit „Gründlich“); wird es auf dem Datenträger eng, warnt Tropfen.
     Linux belegt den Platz sofort.
   • Entsperren und einbinden: Schlüsselbund wählen (oder den Wiederherstellungsschlüssel laden) – das Laufwerk
     erscheint mit seinem Buchstaben im Explorer (ein Tropfen-Ordner in seinem Ordner). „Trennen (sperren)“ sperrt es
     wieder. Auf Wunsch „auf diesem PC automatisch entsperren“ (Windows-DPAPI, wie bei BitLocker). Ehrlich: das schützt
     gegen andere Windows-Konten und gegen eine ausgebaute Platte – NICHT gegen ein Programm, das unter deinem eigenen
     Windows-Konto läuft. Für Geheimes lieber jedes Mal den Schlüsselbund nehmen.
   • „Schlüssel verwalten…“: weiteren Schlüsselbund hinzufügen (z. B. einen neuen, bevor der alte entfernt wird),
     neuer Wiederherstellungsschlüssel (512), Wiederherstellungsschlüssel abschaffen, Entfernen.
   • Alte Laufwerke (vor dieser Version, eine Schicht mit Passwort und 48 Ziffern) gehen weiter auf – mit Passwort oder
     den 48 Ziffern wie bisher.
   • Knopf „Mehr“ (oder Rechtsklick auf ein Laufwerk): „Umbenennen…“, „Kopf sichern…“ (geht auch gesperrt; hilft,
     wenn der Kopf beschädigt wird – ohne Schlüsselbund nutzlos; nicht auf dem Laufwerk selbst ablegen), „Kopf-Sicherung
     einspielen…“, „Aus der Liste nehmen“ (nur die Zeile – die Container-Datei bleibt) und „Protokoll-Datei
     öffnen“ (laufwerke-protokoll.txt im Einstellungsordner – hilft bei der Fehlersuche, enthält keine Schlüssel).
   • „Tropfen entfernen“: entschlüsselt im Hintergrund wieder. Danach ist es ein ganz normales NTFS-Laufwerk. Wird es gerade
     noch verschlüsselt, macht Tropfen nur den fertigen Teil rückgängig.
   • Direkt im Explorer (wie bei BitLocker): Rechtsklick auf ein Laufwerk → „Tropfen“ → „Mit Tropfen verschlüsseln…“,
     „Tropfen-Laufwerk sperren (trennen)“ oder „Tropfen-Laufwerke verwalten…“; Rechtsklick auf einen Ordner → „Tropfen“
     (Windows 11: zuerst „Weitere Optionen anzeigen“). Doppelklick auf eine .tlw-Datei entsperrt den Container. Windows
     fragt einmal nach Adminrechten; ist das Fenster „Laufwerke“ schon offen, übernimmt es den Auftrag ohne neue
     Nachfrage. Geht ein Laufwerk nicht ohne Datenverlust (C:, BitLocker, kein NTFS), sagt Tropfen warum und schlägt
     einen Container darauf vor. Tropfen trägt das beim Start ein; „Explorer / Rechtsklick…“ schaltet es ab (und wieder an).
   Zusammen mit BitLocker:
   • Tropfen ÜBER BitLocker: den Container auf ein BitLocker-Laufwerk legen (z. B. auf C:). Auf der Platte liegt dann
     BitLocker außen und Tropfen innen – wer an die Daten will, braucht beide Schlüssel.
   • Tropfen UNTER BitLocker: Tropfen-Laufwerk einbinden, dann „BitLocker darauf einschalten…“ (Windows-Assistent).
     Auf der Platte liegt dann Tropfen außen und BitLocker innen.
   • Beides gleichzeitig geht auch (Container auf einem BitLocker-Laufwerk, darin wieder BitLocker).
   So funktioniert es: Windows hat einen iSCSI-Initiator eingebaut. Tropfen stellt die entschlüsselte Sicht als
   virtuelle Platte bereit – nur auf diesem PC (127.0.0.1) und nur mit einem CHAP-Passwort, das bei jedem Einbinden neu
   ausgewürfelt wird. Windows bindet sie ein wie eine echte Festplatte. Kein fremder Treiber, nichts zu installieren.
   Darum muss das Fenster „Laufwerke“ offen bleiben (verkleinern geht), solange Laufwerke eingebunden sind. Beim
   Schließen und beim Herunterfahren trennt Tropfen sie sicher.
   Grenzen (ehrlich): Das Windows-Laufwerk C: selbst geht nicht – dafür bräuchte es einen Start-Lader vor Windows.
   Dafür BitLocker nehmen und Tropfen als Container obendrauf. Tropfen ist langsamer als BitLocker, denn das Ver- und
   Entschlüsseln läuft in Python statt im Windows-Kern, und es sind drei Schichten statt einer (S1 mit allen vier
   Schritten, dann S2 und S3). Gemessen auf einem Ryzen 9 5950X, nur das Rechnen, ein Kern: Laufwerke mit
   512-Byte-Sektoren (Container und die meisten Sticks) ≈ 45 MB/s schreiben und 40 MB/s lesen, mit 4096-Byte-Sektoren
   ≈ 75–80 MB/s; viele kleine Zugriffe (4 KB) ≈ 15–19 MB/s. Durch den Weg über Windows bleibt etwas weniger übrig. Für
   USB-Sticks reicht das meist; auf SSDs und schnellen Festplatten ist BitLocker deutlich schneller.
   macOS, Android, Browser und Discord dürfen keine Laufwerke einbinden.
   Linux: Container und einzelne Ordner, per Klick und ohne Zusatzpakete.
   • Beim Einbinden fragt Linux einmal nach deinem Passwort. Danach ist das Laufwerk ganz normal da (unter /media/… oder
     /run/media/…), ein Ordner an seinem Platz. Rechte, Zeiten und Links bleiben erhalten.
   • Rechtsklick auf einen Ordner („Ordner verschlüsseln…“, „Tropfen-Ordner entsperren/sperren“) und Doppelklick auf .tlw
     gehen auch. „Wird benutzt“: Tropfen nennt die Programme, die dort noch etwas offen haben.
   • Dateisystem wählen: ext4 ist für Linux am besten, NTFS und exFAT gehen auch unter Windows auf.
   • Ganze Laufwerke und USB-Sticks, die unter Windows verschlüsselt wurden, stehen von selbst in der Liste und gehen auch
     unter Linux auf (lesen und schreiben).
   • So funktioniert es: Tropfen zeigt dem System die entschlüsselte Platte als eine Datei (FUSE), an die nur du und das
     System kommen. Ein kleines Hilfsprogramm mit Systemrechten macht daraus ein Laufwerk und bleibt, solange es da ist –
     darum fragt Linux beim Trennen nicht noch einmal. Stürzt Tropfen ab, räumt es auf.
   • Fehlt das Passwort-Fenster (pkexec), stellt Tropfen die Platte bereit und zeigt die Befehle für open-iscsi.
   • Neu einrichten und ohne Datenverlust umwandeln lassen sich ganze Laufwerke nur unter Windows. Linux hat dafür LUKS.
   Selbsttest: tools\laufwerk_selbsttest.bat prüft alles mit Testdateien (Container mit Schlüsselbund, BitLocker
   darauf, „wird benutzt“ und „Trotzdem übernehmen“, Umwandeln einer Test-VHD, Ordner wie BitLocker, Tropfen wieder
   entfernen). Echte Laufwerke werden dabei nicht angefasst.

7. Schlüsselbunde, Personen und Einmal-QR
   Enthält: Master S1, Master S2, Master S3, Zusatzschlüssel (genau wie im Feld), Fingerabdruck, Erstellungszeit und –
   wenn „Kalender & Audio mitspeichern“ an ist – Kalender (an/aus, Datum) und Audio-Werte (sr, bps, f0, f1, Verfahren
   BFSK/OFDM und Band/Modulation/Coderate/Pegel/Vorlauf; ältere Tropfen-Versionen ignorieren unbekannte Felder).
   • .json: lesbarer Text (UTF-8). Eine Prüfsumme erkennt VERSEHENTLICHE Beschädigung. Passt sie nicht (von Hand
     geändert oder beschädigt), fragt Tropfen vor dem Benutzen nach („Trotzdem übernehmen?“) – mit veränderten
     Schlüsseln wären neue Nachrichten für die Gegenstelle unlesbar. Die Kommandozeile bricht dann ab (mit --unsicher
     trotzdem). Ist der Kalender eingeschaltet, braucht der Schlüsselbund ein Datum; ohne wird er abgelehnt.
   • .wav mit Verfahren BFSK: derselbe Inhalt, komprimiert, als BFSK-Ton mit den aktuellen Audio-Werten. Der Rahmen
    |  "TRSB" | Version | Länge | zlib(JSON) | SHA-256[0:8]
     steht dreimal hintereinander und wird beim Laden per Mehrheitsentscheid vereint.
   • .wav mit Verfahren OFDM: derselbe Inhalt (zlib-JSON) als OFDM-Rahmen – immer QPSK 1/2 (sehr robust), Band/Pegel/
     Vorlauf wie eingestellt, LDPC + CRC-32. Lädt man eine Schlüsselbund-WAV über „Laden…“, fragt Tropfen nach.
   • Schlüsselbunde aus Tropfen 3.0 (mit „s3_passphrase“) werden weiterhin geladen.
   • Fingerabdruck: 16 Hex-Zeichen aus allen vier Geheimnissen. Gleicher Fingerabdruck = gleiche Schlüssel.
   • Prüfsumme und Fingerabdruck sind KEIN Schutz gegen absichtliche Änderung. Deshalb den Fingerabdruck über einen
     ANDEREN Weg vergleichen (Telefon, persönlich) als den, über den der Schlüsselbund kam.
   • ACHTUNG: Die Schlüsselbund-Datei ist NICHT verschlüsselt (auch nicht als .wav). Wer die Datei hat, kann alle Nachrichten
     lesen. Einen Schlüsselbund also nie über Funk senden, wenn andere mithören können. Tropfen legt die Datei nur für
     den eigenen Benutzer lesbar an: Linux/macOS mit Rechten 600, Windows mit einer Zugriffsliste (nur du, SYSTEM und
     Administratoren). Auf Datenträgern ohne Zugriffsrechte (FAT32/exFAT, z. B. viele USB-Sticks) geht das nicht: dort
     kann jeder die Datei lesen, der den Stick in der Hand hat.
   Gespeicherte Schlüsselbunde (Personen):
   Rahmen „Gespeicherte Schlüsselbunde“ unter dem Schlüsselbund: für jede Person (oder Gruppe) einen eigenen
   Schlüsselbund ablegen – er bleibt erhalten, auch wenn Tropfen ganz geschlossen wird (PC und Handy).
   • „Aktuellen speichern als…“: Master S1/S2/S3 und Zusatzschlüssel unter einem Namen speichern (gleicher Name =
     ersetzen, mit Rückfrage).
   • „Person“ auswählen (oder „Einsetzen“): ihr Schlüsselbund steht sofort in S1/S2/S3 – zum Ver- und Entschlüsseln
     mit genau dieser Person. Beim nächsten Start wird der zuletzt benutzte wieder eingesetzt.
   • „Löschen…“: entfernt ihn endgültig (mit Rückfrage).
   • Nach einem Schlüsseltausch über Live („Code stimmt“) landet der neue Schlüsselbund automatisch in der Liste
     („Tausch <Vergleichscode> (Datum)“ – auf beiden Seiten gleich) – zum Umbenennen einsetzen und unter neuem Namen
     speichern, den alten löschen.
   Ort: Einstellungsordner/schluesselbuende (Windows %APPDATA%\Tropfen\schluesselbuende; Android: privater Ordner
   der App). Jede Datei ist ein normaler Tropfen-Schlüsselbund (.json) – auch mit „Schlüsselbund laden…“ lesbar.
   Schützen… (gespeicherte Schlüsselbunde auf diesem Gerät verschlüsseln):
   Ohne Schutz liegen sie lesbar auf dem Gerät – die Zeile unter der Liste sagt das auch. „Schützen…“ verschlüsselt sie,
   den automatischen Schlüsselbund und die Einstellungen des Geräte-Syncs (Token, gemerktes Passwort): wie überall erst
   S1, dann S2 (XChaCha20-Poly1305). Auch die Dateinamen verraten dann nicht mehr, von wem ein Schlüsselbund ist. Öffnen:
   • Benutzerkonto – nichts eintippen: Windows (DPAPI), macOS (Schlüsselbund-Verwaltung), Linux (Secret Service),
     Android (Schlüsselspeicher des Handys), Discord-App (derselbe Speicher wie Discords eigene Anmeldung). Schützt vor
     anderen Benutzern, ausgebauten Platten und kopierten Ordnern – nicht vor einem Schadprogramm unter deinem Konto.
   • Passwort – einmal bei jedem Start. Der stärkere Schutz: Solange Tropfen gesperrt ist, kommt niemand an die
     Schlüsselbunde (Argon2id mit 256 MiB, mindestens 50 Bit). Web-App und Browser-Erweiterung immer mit Passwort; in
     der Erweiterung gilt es, bis der Browser geschlossen wird, auch für Tropfen auf discord.com.
   • Dazu ein Wiederherstellungsschlüssel als Datei: 512 Zeichen aus allen Tropfen-Alphabeten, für ein neu
     installiertes System oder ein vergessenes Passwort. Auf einen USB-Stick legen, nicht neben die Schlüsselbunde.
   Nichts geht verloren: Jede Datei wird verschlüsselt geschrieben, zurückgelesen und verglichen, erst dann verschwindet
   die lesbare. Nach einem Stromausfall macht das nächste Öffnen weiter. „Schutz ausschalten…“ legt alles lesbar zurück.
   Gesperrt heißt gesperrt: Ein gesperrter oder gelöschter Schlüsselbund wird nie still durch die öffentlichen
   Standard-Schlüssel ersetzt – das Plugin sendet dann nichts und sagt, warum.
   Ehrlich: Gelöschte lesbare Dateien lassen sich auf manchen Datenträgern mit Spezialprogrammen zurückholen. Wer das
   ausschließen will, erzeugt nach dem Einschalten neue Schlüsselbunde.
   ▦ Einmal-QR (bei den gespeicherten Schlüsselbunden): zeigt den aktuellen Schlüsselbund als ruhenden QR-Code.
   • Gültig 5, 15 oder 60 Minuten, je Gerät nur EINMAL annehmbar und IMMER mit einem 8-stelligen Code geschützt, den du
     mündlich weitergibst (ein abfotografierter QR allein nützt nichts). Der Inhalt geht wie überall erst durch das
     echte S1 (1a–1d), dann durch S2 (XChaCha20-Poly1305); der Schlüssel kommt aus dem Code (Argon2id).
     QR-Codes von älteren Tropfen-Versionen werden abgelehnt – dort Tropfen aktualisieren und einen neuen zeigen.
   • Die Handy-Kamera öffnet Tropfen Web (der Inhalt geht nie an einen Server – er steht hinter dem „#“ der Adresse).
     In der App oder im Plugin den Link einfügen; „Aus Zwischenablage entschlüsseln“ erkennt ihn auch.
   • Danach den Fingerabdruck vergleichen.

8. Geräte-Sync (Schlüsselbunde auf PC, Handy und im Plugin gleich halten)
   Knopf „⟳ Geräte-Sync…“ im Rahmen „Gespeicherte Schlüsselbunde“. Alle Geräte teilen EINEN verschlüsselten Tresor
   („tropfen-sync.trps“). Am Ablageort liegen nur verschlüsselte Daten: Schlüssel = Argon2id(Sync-Passwort, 256 MiB),
   daraus je ein Schlüssel für S1 und S2; der Inhalt geht wie überall erst durch das echte S1 (1a–1d), dann wird er mit
   XChaCha20-Poly1305 versiegelt (Kopf als Zusatzdaten geschützt). Alte Tresore öffnen weiter und werden beim nächsten
   Abgleich neu geschrieben.
   • Ablageort: Ordner, den ein Cloud-Programm abgleicht (OneDrive, Dropbox, Google Drive, Nextcloud, Syncthing, USB);
     privater GitHub-Gist (Token mit Recht „gist“; Gist-ID leer = neu anlegen, danach auf den anderen Geräten
     eintragen); privates GitHub-Repository (Token nur für dieses Repo, „Contents: read & write“); eigener Server
     (python tools/sync_server.py --token GEHEIM, Adresse http://RECHNER:8765/name).
   • Sync-Passwort: auf allen Geräten dasselbe. „Merken“ speichert es auf diesem Gerät – lesbar wie die Schlüsselbunde
     selbst oder, mit „Schützen…“ (Kapitel 7), mit ihnen verschlüsselt.
   • „Jetzt abgleichen“: Tresor lesen, mit diesem Gerät zusammenführen, beides zurückschreiben. Je Schlüsselbund gewinnt
     die jüngste Änderung; Löschungen wandern mit. Konfliktkopien des Cloud-Dienstes werden mit eingelesen.
   • Falsche Uhr: eine Änderung zählt immer als jünger als die Fassung, die das Gerät vorher kannte. So gewinnt ein
     Gerät mit falsch gestellter Uhr (z. B. Jahr 2099) nicht mehr jeden Abgleich, und ein Gerät mit nachgehender Uhr
     verliert seine eigenen neuen Änderungen nicht. Zeiten außerhalb von 1970–9999 werden nicht angenommen.
   • Eine Schlüsselbund-Datei, die gerade nicht lesbar ist, wird nie als „gelöscht“ weitergegeben (sonst verschwände
     sie auf allen Geräten). Das Hauptfenster nennt sie; der Abgleich stellt die letzte gute Fassung wieder her und
     hebt die kaputte Datei daneben auf (Endung „.beschaedigt-DATUM-…“).
   • „Automatisch“: beim Start und nach jedem Speichern/Löschen still im Hintergrund.
   • Ohne Cloud: „Tresor exportieren…“ / „Tresor importieren…“ (Datei per USB, Live-Link-Dateiversand o. ä.).
   • Discord-Plugin 1.4: Panel → „⟳ Schlüsselbunde mit PC/Handy abgleichen“ – gleicher Tresor, gleiches Format.
   • Kommandozeile: tropfen sync --ordner PFAD | --gist [ID] | --repo BESITZER/NAME | --server URL  (--token, --passwort
     oder $TROPFEN_SYNC_PASSWORT), tropfen sync --export DATEI / --import DATEI.

9. Live-Funk in 1–3 Klicks: die Live-Leiste
   Live-Leiste (Rahmen „Live-Funk“ im Hauptfenster, unter den Knöpfen „Encodieren/Decodieren“):
   • „Hören von“ (Eingang) und „Senden an“ (Ausgang) – getrennt wählbar: Soundkarte, Funk-Interface (Digirig,
     SignaLink, USB-Soundkarte) oder ein virtuelles Kabel. „Standard“ = Windows-Standard. „Geräte neu einlesen“ findet
     neu eingesteckte Geräte (nur, solange Live aus ist) und sagt, wie viele es gefunden hat.
   • „Als Spiel-Mikrofon…“: Damit Spiele und Discord Tropfen als Mikrofon sehen, braucht Windows einen Audiotreiber –
     ein virtuelles Kabel. Einen eigenen Treiber kann Tropfen nicht mitbringen (Windows verlangt eine
     Microsoft-Signatur).
     Der Knopf sucht VB-CABLE (Donationware von VB-Audio): ist es installiert, stellt er „Senden an“ auf „CABLE Input“;
     im Spiel/Discord dann als Mikrofon „CABLE Output“ wählen. Fehlt es, installiert Tropfen es nach Rückfrage: lädt das
     Paket direkt vom Hersteller (vb-audio.com), prüft die digitale Signatur (nur echt von VB-Audio wird gestartet)
     und startet den Installer – Windows fragt nach Administratorrechten, im Installer „Install Driver“. Danach sucht
     Tropfen das Kabel selbst (bis 5 Minuten; manchmal erst nach einem Neustart des PCs). Linux: ein virtuelles
     Mikrofon „Tropfen-Mikrofon“ über PulseAudio/PipeWire, ohne Treiber. Zum Hören: den Ton des Spiels auf ein zweites
     virtuelles Kabel legen und bei „Hören von“ wählen (oder „Stereomix“). Im Spiel/Discord Rauschunterdrückung,
     Echo-Unterdrückung, automatische Lautstärke und Sprachaktivierung aus („immer senden“) – sonst wird der Ton
     zerstört. Ehrlich: Sprach-Codecs sind für Stimmen
     gebaut; was durchkommt, zeigt der Qualitätstest. Android: Apps können anderen Apps kein Mikrofon anbieten (nur
     mit Root) – am Handy geht das nicht.
   • Eine Sendetaste (PTT) gibt es in der Oberfläche nicht mehr: am PC, im Spiel, mit Mikrofon oder Kabel wird nichts
     geschaltet; ein Funkgerät mit VOX öffnet sich durch den Vorlauf-Ton.
   • Klick 1 „Live verbinden“: startet den Empfang und ruft die Gegenstelle; Schlüsseltausch ist immer erlaubt. Es
     reicht, wenn beide Seiten „Live verbinden“ klicken (oder eine Seite, während die andere schon Live an hat).
   • Klick 2 „✓ Code stimmt“ (nur beim ersten Mal mit einer neuen Gegenstelle): der 6-stellige Vergleichscode steht in
     der Leiste – vorlesen, vergleichen, bestätigen. Der getauschte Schlüsselbund wird gemerkt und gleich im
     Hauptfenster
     eingesetzt; beim nächsten Mal entfällt der Code. Stimmt er NICHT: „■ Trennen“.
   • Klick 3 „Senden (Eingabefeld)“: schickt den Text aus dem Eingabefeld oben; „Datei senden…“ für Dateien jeder Größe.
     Was die Gegenstelle schickt, erscheint in der Ausgabe („Gegenstelle: …“), Dateien im Empfangsordner.
   • Ohne Verbindung (Live an, aber niemand verbunden – z. B. „Live verbinden“ ohne Antwort): „Senden“ funkt die
     Nachricht an alle, die zuhören (Live-Funk, verschlüsselt mit Schlüsselbund und „Bis Stufe“). Wer Live an hat,
     bekommt sie gleich entschlüsselt in die Ausgabe und bestätigt; fehlt etwas, wird nachgeschickt.
   • Tempo senden / empfangen (je Richtung): „Auto“ – jede Seite misst, was SIE hört, und sagt der anderen, wie schnell
     sie senden soll. A und B senden also unabhängig voneinander so schnell, wie die jeweilige Richtung es erlaubt (hört
     A gut und B schlecht, sendet B schnell und A langsam). Das Band (schmal ≈ 400–2900 Hz für Mikrofon/Lautsprecher,
     breit ≈ 400–4750 Hz für Kabel und PC) misst die Verbindung selbst – es gibt keine Funk-Arten mehr. Oder von Hand
     eine der 13 Stufen (Band × Modulation, von BPSK bis 1024-QAM): „Tempo senden“ legt fest, womit ICH sende;
     „Tempo empfangen“ gibt der Gegenstelle vor, womit SIE sendet. Wirkt sofort, auch mitten in einer Datei.
   • „Fehlerschutz“ (Coderate) neben jedem Tempo: 1/2 (Standard, die Hälfte der Bits ist Fehlerschutz) · 2/3 · 3/4 ·
     5/6 (am schnellsten) · Auto. Mit Auto-Tempo nimmt die Verbindung die schnellste Modulation, die mit diesem
     Fehlerschutz sicher ist. Stufe 13 (1024-QAM breit) mit 5/6 = 29,7 kbit/s – nur bei sehr sauberem, breitem Weg.
   • „Qualitätstest“: beide Seiten senden mit der nächsten Sendung Proben aller Bänder, messen neu und passen das
     Tempo je Richtung sofort an – auch mitten in einer Datei. Die Gegenstelle nimmt ihn immer an (keine Rückfrage).
   • „Mehr…“ zeigt das Fenster Live-Funk: dieselben Geräte wie die Leiste, Pegel, Wartezeit, längste Sendung,
     „Invertieren“/„Rückwärts“ (für Rundrufe ohne Verbindung – beide Seiten gleich einstellen), Verlauf, Chat,
     Vollduplex (gilt sofort: beide senden und hören gleichzeitig – nur bei getrennten Wegen, z. B. Kabel; beide Seiten
     müssen es einschalten), Tempo und Fehlerschutz. Dessen „X“ blendet es nur aus, solange Live läuft.
   Ton-Wahl (Rahmen „Ton“): „Tempo“ (Stufe 1 … 13) × „Fehlerschutz“ (1/2 Standard … 5/6) setzt Band, Modulation und
   Coderate für WAV-Dateien und Rundrufe und wählt das OFDM-Funkmodem. Pegel und Vorlauf bleiben, wie eingestellt. Der
   Kanaltest stellt alles nach Messung ein. Alle Einzelwerte (BFSK, Band, Modulation, Coderate, Pegel,
   Vorlauf, Spitzenbegrenzung, Decoder, Rahmenlänge, Zusatzpakete, Nachschub): „Details zeigen“. Passt eine Einzel-
   Einstellung zu keiner Voreinstellung, steht „eigene Einstellung“ da.

10. Direktverbindung: Chat, Dateien und Sprachnachrichten
   Am einfachsten über die Live-Leiste im Hauptfenster (Kapitel 9); alle Schalter im Fenster Live-Funk („Mehr…“,
   unterer Teil „Direktverbindung“). Zwei Tropfen-Programme verbinden sich per Ton – über Funkgeräte, ein Audiokabel oder
   Lautsprecher und Mikrofon – und tauschen verschlüsselt Nachrichten (Chat) und Dateien in beide Richtungen aus.
   Braucht numpy und sounddevice (python -m pip install numpy sounddevice; für RTS/DTR zusätzlich pyserial). Bedienung
   • Soundkarte und Sendetaste wie bei Live-Funk (Kapitel 11). Vorlauf-Ton und Pegel kommen aus dem Hauptfenster
     (OFDM „Vorlauf“ und „Pegel“). „längste Sendung“: bei Funkgeräten mit Sendezeitbegrenzung z. B. 55 s, sonst 0 (frei);
     mindestens 15 s, weil der Verbindungsaufbau bis zu ≈ 11 s am Stück sendet.
   • Eine Seite „Empfang starten“ (Live-Leiste: „Live verbinden“ – geht auch auf beiden Seiten gleichzeitig), die andere
     „Verbinden“ (startet den Empfang selbst).
   • Schlüssel: Haben beide DENSELBEN Schlüsselbund, verbindet Tropfen sofort („gleicher Schlüsselbund“). Sonst nur, wenn
     auf BEIDEN Seiten „Schlüssel beim Verbinden tauschen“ an ist (Live-Leiste: immer): dann wird ein Schlüssel
     getauscht (X25519 + ML-KEM-1024, mit älteren Gegenstellen ML-KEM-768) und beide Fenster zeigen denselben 6-stelligen VERGLEICHSCODE. Vorlesen (Funk,
     Telefon) und vergleichen. Gleich → „Stimmt – Schlüssel merken“: beide speichern denselben neuen Schlüsselbund (als
     automatischen Schlüsselbund im Einstellungsordner; über die Live-Leiste sofort im Hauptfenster, im Fenster Live-Funk
     auf Nachfrage). Beim nächsten Mal verbinden sich beide ohne Code – und Text, Binär und Ton-Dateien zwischen
     beiden brauchen kein Passwort mehr. Verschieden → „Stimmt nicht – trennen“: dann könnte jemand dazwischenhängen.
     Der Austausch selbst gibt nichts preis
     (ein Mithörer erfährt den Schlüssel nicht); der Code schützt gegen einen Angreifer, der aktiv dazwischen sendet.
   • Tempo: seit 3.8.5 gibt es keine Funk-Arten mehr zu wählen – die Verbindung misst alle Bänder und wählt laufend
     selbst (Tempo und Fehlerschutz je Richtung, auch von Hand: Kapitel 9). Die Tabelle unten zeigt die früheren
     Stufen; sie
     gelten weiter für die Kommandozeile und ältere Gegenstellen.
   • Vollduplex: beide Seiten senden und empfangen GLEICHZEITIG – nur, wenn Hin- und Rückweg getrennt sind (Kabel in
     beide Richtungen, zwei Funkgeräte auf zwei Frequenzen) und BEIDE es eingeschaltet haben. Sonst wird abgewechselt
     (Halbduplex, ein Kanal): die Seiten senden blockweise im Wechsel, und auch so kommen beide Richtungen gleichzeitig
     voran (wer quittiert, hängt eigene Daten an). Vollduplex auf EINEM Kanal geht nicht (beide würden sich überdecken).
   • Verbunden: Text eingeben, Enter oder „Senden“; „Datei senden…“ für Dateien JEDER Größe (Datenstrom: die Datei wird
     stückweise gelesen, beim Empfänger sofort in eine Teil-Datei geschrieben und am Ende umbenannt; vorher prüft er den
     freien Speicherplatz). Ein Chat-Text wartet nie auf eine laufende Datei. „Übertragung abbrechen“ stoppt die eigene
     Datei (die Gegenstelle löscht die Teile). „✓ angekommen“ erscheint, sobald die Gegenstelle alles quittiert hat.
     Empfangene Dateien liegen im Ordner „Empfangene Dateien“ (Standard: Downloads/Tropfen-Empfang; nie überschrieben –
     bei gleichem Namen „name (2).ext“). Ehrlich zur Dauer: 1 MB braucht bei 10 kbit/s etwa 20 Minuten, 5 GB über Funk
     Wochen – sehr große Dateien besser als .trpf verschlüsseln (Kapitel 6) und anders weitergeben.
   • Die Zeile unter dem Zustand zeigt das Tempo (Stufe x/10) in beide Richtungen, Signal, Reserve und Halb-/Vollduplex.
     „technische Details im Verlauf“ zeigt jede Sendung, Tempowechsel und unlesbare Rahmen. „Trennen“ beendet die
     Verbindung. Beim Schließen des Fensters (bzw. des Programms) wird ordentlich getrennt: das Fenster verschwindet
     sofort, die Trenn-Sendung geht noch hinaus, sobald der Kanal frei ist (höchstens 25 s), dann endet das Programm.
   • Ohne Verbindung empfangene normale Tropfen-Sendungen landen wie bei Live-Funk im Hauptfenster (Live-Leiste:
     Chat-Texte der Gegenstelle in der Ausgabe). Während einer Verbindung sind die Live-Funk-Knöpfe „Nachricht senden
     …“ gesperrt.
   Frühere Stufen je Funk-Art (bis 3.8; kbit/s netto; r/n/s = früher „robust“, „normal“, „schnell“ für Ton-Dateien):
{{STUFEN_TABELLE}}
   So funktioniert es
   • Aufbau (≈ 20 s, mit Schlüsseltausch ≈ 30–50 s): A ruft mit einer Probe (Testrahmen); B misst A→B und antwortet
     mit der schnellsten sicheren Einstellung für A und einer eigenen Probe; A misst B→A und bestätigt. Ob beide
     denselben Schlüsselbund haben, zeigt sich dabei mit CPace (ab 3.9.7, Passwort-Schlüsseltausch nach IETF): beide
     rechnen aus dem Schlüsselbund einen geheimen Punkt und tauschen nur Werte mit frischen Zufallszahlen – nur mit
     gleichem Schlüsselbund passt die Antwort. Passt sie nicht, ruft A (wenn der Tausch erlaubt ist) gleich noch einmal,
     jetzt mit Schlüsseltausch; sonst lehnen beide ab und sagen warum. Beim Tausch legt sich B vorab mit einem Hash auf
     eine Zufallszahl fest und deckt sie erst auf, nachdem A seine gesendet hat – so kann ein Angreifer in der Mitte den
     Vergleichscode nicht passend „würfeln“ (Chance 1 : 1 000 000 je Versuch).
   • Schlüssel: immer ein frischer X25519-Austausch (vorwärts sicher: ein später gestohlener Schlüsselbund entschlüsselt
     aufgezeichnete Verbindungen nicht), dazu der Schlüsselbund bzw. ML-KEM-1024/768; je Richtung eigene Schlüssel.
   • Übertragung: jede Nachricht/Datei ist ein Strom aus Blöcken (32 KiB), gesendet in Teilen zu 240 Byte; jeder
     Funkrahmen trägt einen HMAC. Jeder Block geht wie überall in Tropfen erst durch S1 und S2, dann S3 (das echte S1
     mit 1a–1d → XChaCha20-Poly1305 → AES-256-CTR, je Schicht ein eigener Sitzungsschlüssel). Eine alte Tropfen-Version
     ohne diese Schichten wird abgelehnt (mit Hinweis zum Aktualisieren). Der Empfänger quittiert, was angekommen ist – nur Fehlendes wird
     wiederholt.
   • Anpassung: wer sendet, schickt [Quittung] [kurzer Testrahmen] [Datenblock ≈ 16 s]. Der Empfänger misst und empfiehlt
     mit der Quittung die schnellste sichere Stufe für den nächsten Block – Band, Modulation, Coderate, Spitzenbegrenzung
     und Pegel ändern sich laufend, auch mitten in einer Datei. Fehlgeschlagene Rahmen erhöhen die Reserve; bleibt die
     Quittung aus, wird robuster wiederholt; nach mehreren vergeblichen Versuchen gilt die Verbindung als verloren.
   • Nutzanteil ≈ 65–75 % des Roh-Tempos (Quittungen, Testrahmen, Umschaltpausen); im Vollduplex kommt fast die doppelte
     Menge durch, wenn beide Seiten senden.
   Sicherheit: Mit gemeinsamem Schlüsselbund kann sich nur verbinden, wer ihn hat – mit den Standard-Schlüsseln also
   jeder (Tropfen warnt; ist der Tausch erlaubt, wird dann trotzdem getauscht). Über die Luft geht nichts aus dem
   Schlüsselbund (ab 3.9.7: kein Fingerabdruck, keine Kennung, kein Prüfwert) – wer mithört, kann aus einem Mitschnitt
   keine Passwörter durchprobieren; wer selbst ruft, kann pro Ruf genau ein Passwort testen (CPace). Mithörer sehen,
   dass eine Verbindung besteht und wie viel übertragen wird, nicht was. Der gemerkte (automatische) Schlüsselbund liegt
   lesbar im Einstellungsordner – oder verschlüsselt, wenn „Schützen…“ an ist (Kapitel 7).
   Ehrlich: geprüft mit simulierten Funkstrecken (Walkie-Talkie-FM, FM-Datenbuchse, AM mit Schwund; Rauschen, Takt-
   Abweichung, Einbrüche mitten in der Übertragung, verlorene Quittungen, eigenes Echo) und simulierten Soundkarten –
   nicht mit echten Funkgeräten. Vor dem Ernstfall in Ruhe mit zwei Stationen ausprobieren.
   Rechtliches: Im Amateurfunk sind verschlüsselte Aussendungen in Deutschland und fast allen anderen Ländern verboten;
   auf Jedermann-Funk (PMR446, Freenet, CB) sind Datenaussendungen je nach Land und Kanal eingeschränkt.
   Sprachnachrichten (Sprechtaste, ab 3.9.1):
   • „Sprechen (halten)“ in der Live-Leiste, im Fenster Live-Funk (Chat-Zeile) und im Discord-Plugin (Live-Link).
   • Gedrückt halten und sprechen – beim Loslassen geht die Sprachnachricht verschlüsselt raus. Kurz antippen = Aufnahme
     an, noch einmal antippen = senden (praktisch am Handy). Höchstens 60 Sekunden.
   • Verbunden: über die Direktverbindung (mit Quittung, fortsetzbar). Nicht verbunden, aber Live an: über den Live-Funk
     an alle, die zuhören.
   • Die Gegenstelle spielt sie sofort über den normalen Lautsprecher ab und legt sie im Empfangsordner ab
     („Sprachnachricht-JJJJMMTT-HHMMSS.wav“). Ältere Versionen bekommen eine normale WAV-Datei.
   • Aufgenommen wird vom normalen Mikrofon (Standard-Eingang), NICHT vom Funk-Kabel bei „Hören von“.
   • Größe: ≈ 4 KB je Sekunde (8 kHz, IMA-ADPCM). Bei 8 kbit/s dauern 10 Sekunden Sprache etwa 40 Sekunden Funkzeit –
     kurze Nachrichten sind besser.

11. Live-Funk ohne Verbindung und das Fenster „Live-Funk“
   Die Live-Leiste im Hauptfenster (Kapitel 9) erledigt das Übliche; „Mehr…“ öffnet das Fenster Live-Funk, das
   direkt über die Soundkarte sendet und laufend empfängt (braucht numpy und
   sounddevice: python -m pip install numpy sounddevice; für RTS/DTR zusätzlich pyserial). Seit 3.6 enthält es unten auch
   die Direktverbindung (Kapitel 10) – beides läuft über denselben Empfang; der Inhalt ist scrollbar.
   • Soundkarte: Eingang = Ton VOM Funkgerät (Lautsprecher/Datenbuchse), Ausgang = Ton ZUM Funkgerät (Mikrofon/
     Datenbuchse). Interfaces wie Digirig, SignaLink oder eine USB-Soundkarte mit Kabeln funktionieren. Die Pegelanzeige
     zeigt den Eingang (ideal −30 … −10 dBFS; „zu laut“ ab −3 dBFS).
   • Sendetaste (PTT) – seit 3.8.5 nicht mehr in der Oberfläche (am PC, im Spiel, mit Kabel wird nichts geschaltet; ein
     Funkgerät mit VOX öffnet sich durch den Vorlauf-Ton). Über Kommandozeile und Einstellungsdatei weiterhin:
    |  VOX / von Hand        nichts schalten – der Vorlauf-Ton öffnet die VOX (Vorlauf dann 1–2 s)
    |  seriell RTS / DTR     Leitung der seriellen Schnittstelle (Digirig: RTS), „invertiert“ falls nötig
    |  CAT über rigctld      Hamlib-Dienst (z. B. „rigctld -m <Modell> -r COM5“), Adresse host:port (localhost:4532)
     Vor-/Nachlauf der Taste (Standard 0,15 s) gibt dem Funkgerät Zeit zum Umschalten. Beim Öffnen der Schnittstelle
     setzt Tropfen die Leitung sofort auf „aus“ – das Funkgerät geht nicht ungewollt auf Sendung.
   • Empfang: jeder Rahmen wird decodiert, sobald er vollständig ist (Nachrichten landen im Eingabefeld des
     Hauptfensters → „Decodieren“; Sitzungen, Dateien und Schlüsselbunde wie beim Laden). Während Tropfen sendet, ist
     der Eingang stumm (Halbduplex; Ausnahme: Vollduplex der Direktverbindung). Ein empfangener Kanaltest öffnet die
     Auswertung.
   • Senden: „Nachricht senden“ verschlüsselt das Eingabefeld mit den Einstellungen des Hauptfensters (Stufe, Schlüssel)
     und sendet es als Sitzung; „Datei senden…“ ebenso mit einer Datei.
   • Auto-Rate: zuerst ein kurzer Ruf mit Probe (Testrahmen in P0/P1/P2, ≈ 7 s). Die Gegenstelle misst die Strecke
     und antwortet mit einem Bericht: schnellste sichere Einstellung für GENAU diese Richtung. Dann sendet Tropfen die
     Daten damit. Kommt kein Bericht, wird die Probe einmal wiederholt und danach die eingestellte Einstellung benutzt.
   • Bestätigung: nach den Daten antwortet die Gegenstelle „OK“ – oder „Nachschub: es fehlen n Pakete“; dann sendet
     Tropfen automatisch weitere Pakete (bis zu 4 Runden). Geht das OK verloren, schickt der Absender nach der Wartezeit
     noch ein paar Pakete und bekommt das OK erneut.
   • „automatisch antworten“ (Gegenstelle): beantwortet Ruf/Probe, bestätigt Sitzungen, fordert Nachschub an.
     „Wartezeit vor dem Senden“ (Standard 1 s): so lange wartet Tropfen nach dem Ende einer Sendung der Gegenstelle,
     bevor es selbst sendet (Umschaltzeit, VOX-Nachlauf, Rauschsperre). Zusätzlich hört Tropfen vor dem Senden, ob der
     Kanal frei ist (mit Rauschsperre zuverlässig).
   • „längste Sendung“: Sendungen über dieser Länge werden nicht gesendet (Schutz gegen Sendezeitbegrenzung); lange
     Daten teilt „WAV max.“ im Hauptfenster in mehrere Sendungen auf.
   Ehrlich: Live-Funk ist mit simulierten Funkstrecken, simulierten Soundkarten (auch mit Takt-Abweichung) und einer
   simulierten seriellen Schnittstelle bzw. einem rigctld-Ersatz geprüft – nicht mit echten Funkgeräten. Vor dem
   Ernstfall mit zwei Stationen in Ruhe ausprobieren (erst Kanaltest, dann kurze Nachricht).
   Fenster „Live-Funk“ („Mehr…“): oben Geräte, Pegel, Wartezeit und längste Sendung; dann „Senden“ mit eigenem
   Eingabefeld „Nachricht:“ (gleicher Text wie das Eingabefeld des Hauptfensters, Enter = senden); darunter der Verlauf
   und die Direktverbindung mit Chat, Dateien, Sprechtaste, Tempo und Fehlerschutz.

12. Spiele, Discord und virtuelles Kabel
   Ziel: Tropfen-Daten durch einen Sprach-Chat schicken (Discord, TeamSpeak, Spiele-Voice …). Dafür muss das Spiel
   Tropfen als „Mikrofon“ hören – das macht ein virtuelles Audiokabel.
   1) „Als Spiel-Mikrofon…“ in der Live-Leiste: findet bzw. installiert VB-CABLE (vom Hersteller, Signatur geprüft) und
      stellt „Senden an“ auf „CABLE Input“.
   2) Im Spiel/Discord als Mikrofon „CABLE Output“ wählen. Rauschunterdrückung, Echo-Unterdrückung, automatische
      Lautstärke und Sprachaktivierung AUS (bzw. „immer senden“) – sonst wird der Ton zerstört.
   3) Zum Hören: den Ton des Spiels auf ein zweites virtuelles Kabel legen und bei „Hören von“ wählen (oder „Stereomix“).
   4) „Einrichtungshilfe…“: spielt 2 Sekunden Prüftöne auf „Senden an“ und hört über einen Prüf-Eingang mit
      (beim Kabel „CABLE Output“). Ergebnis: Pegel, Störabstand, Verzögerung und Tipps (Schleifentest).
   5) „Live verbinden“ – die Gegenstelle (Tropfen-App oder Discord-Plugin mit Live-Link) ebenso.
   Tipp: Im Discord-Plugin gibt es denselben Live-Link (Knopf mit den Funkwellen neben dem Schloss) – er stellt Discords
   Audiofilter auf Wunsch selbst aus und beim Stopp wieder an.
   Ehrlich: Sprach-Codecs sind für Stimmen gebaut. Was durchkommt, zeigt der Qualitätstest; meist reicht es für Chat
   und kleine Dateien. Am Handy (Android) geht das nicht – Apps können anderen Apps kein Mikrofon anbieten.

13. Ton-Dateien: BFSK, OFDM-Funkmodem und Kanaltest
   Audio BFSK (zwei Töne):
   Jedes Bit wird ein kurzer Ton: f0 für 0, f1 für 1, bps Bits pro Sekunde, Abtastrate sr; vorn und hinten 0,1 s Stille.
   Regeln: f0 ≠ f1, beide unter sr/2, mindestens 4 Samples pro Bit und beim Encodieren |f1 − f0| ≥ bps – liegen die
   Töne näher beieinander als die Bitrate, lassen sie sich innerhalb eines Bits nicht unterscheiden. Für hohe Bitraten
   die Töne weiter auseinander legen, z. B. 2400 bps mit f0 1200 / f1 6000. Für Funk ist OFDM (Kapitel 13) besser.
   Jedes Bit bekommt ganzzahlig int(sr/bps) Samples – geht das nicht auf (z. B. 44100/1000 = 44), ist die echte
   Bitrate etwas anders (1002,3 bps); die Statuszeile nennt sie dann. Grenzen: WAV bis 512 MiB, sr bis 384 kHz.
   Beim Laden einer WAV misst Tropfen selbst: Abtastrate, beide Töne, Bitrate, Takt und Versatz, leichte
   Tempo-Abweichung, Lautstärke, Mono/Stereo, 8/16/24/32-Bit/Float. Gemessene Werte werden in die Felder eingetragen.
   OFDM-Funkmodem und Kanaltest:
   Prinzip: Statt eines Tons nach dem anderen sendet OFDM 65–140 Töne GLEICHZEITIG (Träger im Abstand 31,25 Hz).
   Jeder Träger trägt pro Symbol (36 ms, davon 4 ms Schutzintervall gegen Filter-Nachlauf) mehrere Bits:
    |  BPSK 1 Bit · QPSK 2 Bit · 16-QAM 4 Bit · 64-QAM 6 Bit · 256-QAM 8 Bit („8 Bit pro Symbol“) · 1024-QAM 10 Bit
   Mehr Bits je Symbol = schneller, braucht aber ein saubereres Signal (mehr SNR). Dazu kommt LDPC-Fehlerkorrektur
   (Codewörter mit 2304 Bit; Coderate 1/2 … 5/6 = Anteil Nutzdaten): Bitfehler werden repariert, eine CRC-32 prüft
   am Ende das Ergebnis – es erscheint nie ein „halb richtiges“ Ergebnis, sondern dann eine klare Fehlermeldung.
   Bänder (Profile):
    |  P0  Funk 3 kHz    406–2875 Hz   Walkie-Talkie, FM-/AM-Funkgerät über Mikrofon und Lautsprecher (Standard)
    |  P1  Funk schmal   594–2594 Hz   schmalbandige oder alte Geräte mit starker Dämpfung an den Bandrändern
    |  P2  Breit 5 kHz   406–4750 Hz   Datenbuchse/„9600-Port“ (breites FM, 25-kHz-Kanal), Kabel, PC – nicht über Mikrofon
   Netto-Bitraten (ohne Vorlauf und Rahmenkopf; je Sendung kommen ≈ 0,4 s + Vorlauf dazu):
{{RATE_TABELLE}}
   Nötige SNR je Träger (gemessen: ≥ 23 von 24 Sendungen à 1000 Byte fehlerfrei; der Kanaltest rechnet 2 dB Reserve
   dazu):
{{SNR_TABELLE}}
   Spitzenbegrenzung (3.4 fein abgestimmt): Funkgeräte begrenzen die SPITZE des Signals (Hub bei FM, Modulationsgrad
   bei AM). OFDM hat hohe Spitzen; Tropfen kappt sie deshalb je Modulation und Coderate so weit, dass bei gleicher
   Spitze möglichst viel mittlere Leistung übertragen wird, die eigene Verzerrung aber noch nicht stört:
{{CLIP_TABELLE}}
   Gemessen über den nötigen Spitzen-Rausch-Abstand bei absolutem Rauschen: so brauchen die robusten Stufen ≈ 1,5–2 dB
   und 64-/256-QAM ≈ 1–2 dB weniger Signal als in 3.3 – solange die Strecke RAUSCHbegrenzt ist. Bei sehr gutem, eher
   verzerrungsbegrenztem Signal ist die vorsichtigere Begrenzung aus 3.3 besser (Einstellung „Spitzenbegrenzung:
   Sauber“: 2,2 / 2,4 / 2,8 / 3,2 / 3,6 / 3,6 je Modulation). Der Kanaltest misst mit vorsichtiger Begrenzung (3,6),
   prüft an der SNR bei 0 und −12 dB Pegel, ob die Strecke rauschbegrenzt ist, rechnet den Leistungsgewinn nur dann ein
   (höchstens 4 dB) und wählt je Einstellung die bessere Variante – „Empfehlung übernehmen“ stellt sie mit ein.
   Die Anzeige unter den OFDM-Feldern nennt Bitrate und nötige SNR (mit 2 dB Reserve) der aktuellen Auswahl.
   Ehrliche Grenzen – bitte lesen:
   • ≥ 15 kbit/s gehen sicher nur mit P2, also mit ≈ 5 kHz Audio-Bandbreite: Datenbuchse/9600-Port eines FM-Geräts
     im 25-kHz-Kanal, Kabelverbindung, AM mit 5-kHz-NF, PC zu PC (ab 64-QAM 3/4 = 16 kbit/s).
     Ein normales Walkie-Talkie überträgt über Mikrofon und Lautsprecher nur etwa 300–3000 Hz. Dort gilt:
       – 256-QAM 5/6 = 13,6 kbit/s braucht ≈ 25 dB SNR (kurze Entfernung, keine Störungen, saubere Geräte);
       – 15,3 bzw. 17,0 kbit/s gehen nur mit 1024-QAM 3/4 bzw. 5/6 und ≈ 28–31 dB SNR – das scheitert bei den
         meisten Handfunkgeräten an Rauschen und Verzerrungen im Lautsprecher-/Mikrofonzweig (Datenbuchse besser);
       – realistisch über Walkie-Talkies: 6–12 kbit/s. Der Kanaltest zeigt, was die eigene Strecke wirklich schafft.
     Zum Vergleich: das kommerzielle Funkmodem VARA FM erreicht breit über den 9600-Port bis ≈ 25 kbit/s und über den
     Mikrofoneingang deutlich weniger – dieselbe physikalische Grenze.
   • Nur ANALOGE Strecken funktionieren (FM, AM, Kabel). Digitalfunk und Sprach-Codecs zerstören das Signal: DMR,
     D-STAR, C4FM/Fusion, Tetra, Handy-Telefonie, Messenger-Sprachnachrichten, Bluetooth-Headsets. SSB geht nicht
     (schon wenige Hz Frequenzversatz verschieben alle Träger).
   • Alles abschalten, was den Ton „verbessert“: Rauschunterdrückung/Noise Reduction, Kompander, Scrambler,
     Sprach-Equalizer, Voice Changer; Windows: bei Mikrofon/Aufnahme „Audioverbesserungen“ und automatische
     Pegelregelung aus. Aufnahme als WAV (16 Bit, besser 48 kHz), nicht als MP3.
   Kanaltest (vor der ersten Nutzung und nach jeder Änderung an Geräten oder Lautstärke):
    1) „Kanaltest-WAV erzeugen…“: etwa 16 s – ein Vorlauf-Ton, dann je Band P0/P1/P2 drei Testrahmen bei 0, −6 und
       −12 dB Pegel und am Ende noch einmal P0 bei 0 dB (zeigt langsame Schwankungen). sr ≥ 12000 nötig.
    2) Diese WAV über die Strecke senden – mit genau der PC-Lautstärke und den Funkgerät-Einstellungen, die später
       benutzt werden – und beim Empfänger als WAV aufnehmen.
    3) „Kanaltest auswerten…“ (oder einfach „Laden…“) und die Aufnahme wählen. Der Inhalt der Testrahmen ist bekannt,
       also wird jeder Träger zum Messpunkt: Tropfen misst die SNR jedes Trägers in jedem Symbol – so, wie der echte
       Empfänger sie im ersten Durchgang sieht – und rechnet für jede Modulation mit der Transinformations-Methode
       (MIESM) eine „effektive SNR“. Schwache Träger und Knackser zählen dabei richtig mit.
    4) Ergebnis: Tabelle je Band und Pegel, Grafik „SNR über Frequenz“, Hinweise (Übersteuerung, fehlende Rahmen,
       Pegel, Takt, Knackser, Schwankung, ob 15 kbit/s möglich sind) und die Empfehlung = schnellste Einstellung,
       deren effektive SNR die gemessene Schwelle (Tabelle oben) um Sicherheitsabstand + Schwankung übertrifft.
       Sicherheitsabstand: Standard 2 dB, wählbar 1–6 dB. Schwankung: wie stark der Empfang während des Tests langsam
       auf und ab ging (Fading, Bewegung) – wird automatisch zusätzlich eingerechnet, höchstens 6 dB.
    5) Die Empfehlung gilt für die Richtung ABSENDER → EMPFÄNGER. Der Empfänger hat sie, der Absender braucht sie:
       „Antwort-WAV: nur Ergebnis…“ erzeugt einen kurzen Bericht-Rahmen (≈ 2 s), „Antwort-WAV: Ergebnis + Gegentest…“
       hängt gleich den Kanaltest für die Rückrichtung an. Der Absender lädt die Antwort mit „Laden…“ und übernimmt
       die Empfehlung mit einem Klick – beide Richtungen sind damit in zwei Sendungen gemessen (Zweiwege-Kanaltest).
       Mit Live-Funk (Kapitel 11) geht das automatisch.
   In Simulationen (Walkie-Talkie-FM, breites FM, AM mit Fading bis 6 dB, Übersteuerung, zu leise, Kabel) kamen mit
   der Empfehlung alle Sendungen fehlerfrei an. Ändert sich die Strecke (anderer Ort, Bewegung, andere Lautstärke),
   den Test wiederholen oder mehr Abstand wählen.
   Pegel: „0 dB“ = Spitzenpegel −1 dBFS in der WAV. Bei FM bestimmt der Pegel den Hub: zu leise = mehr Rauschen, zu
   laut = der Hubbegrenzer verzerrt; bei AM führt zu laut zu Übermodulation. Der Kanaltest probiert drei Pegel; war
   −12 dB am besten, ist die Strecke bei voller Lautstärke übersteuert (PC-Lautstärke senken).
   Vorlauf: ein Ton vor den Daten (Standard 0,5 s), damit VOX, Rauschsperre und Pegelregelung einschwingen. Bei VOX
   oder langsamer Rauschsperre 1–2 s nehmen. Mit PTT-Taste: erst drücken, dann die WAV abspielen, nach dem Ende
   loslassen.
   Sendezeit: viele Funkgeräte beenden das Senden nach 60–180 s (Sendezeitbegrenzung/TOT) – „WAV max.“ (Kapitel 14)
   verteilt lange Sendungen auf mehrere WAVs.
   Decoder (Empfang): „Genau“ (Sum-Product, Standard) oder „Schnell“ (Layered: braucht weniger Iterationen, bei
   schwachem Signal bis ≈ 1,5× schneller, gleich gut oder besser; was er nicht schafft, rechnet automatisch der genaue
   Decoder nach). Beide sind gegenüber 3.3 rund 1,7× schneller (numpy float32). Für langsame Rechner und Live-Funk.
   Empfangen: „Laden… (Text/WAV)“ erkennt OFDM automatisch (Band, Modulation, Coderate, Stufe 1/2/3, Schlüsselbund,
   Kanaltest, Bericht, Sitzung); sonst wird die WAV als BFSK gelesen. Der Empfänger
    • findet jeden Rahmen über eine doppelte Präambel – auch bei verpolten Geräten und jeder Abtastrate von 8 bis
      384 kHz,
    • misst den Taktunterschied der Soundkarten (bis ±500 ppm) aus Präambel und Postambel auf etwa 0,3 ppm genau und
      rechnet ihn exakt heraus; fehlt das Ende der Aufnahme, kommt der Takt aus den Piloten,
    • verfolgt Pegel und Laufzeit je Symbol, schätzt Kanal und Rauschen je Träger und erkennt Knackser,
    • decodiert weich (LLR) mit LDPC, bei Bedarf zwei weitere Durchgänge mit entscheidungsgestützter Nachschätzung,
    • prüft das Ergebnis mit CRC-32 und schreibt den Geheimtext ins Eingabefeld – dann „Decodieren“.
   Auf Stufe 2/3 werden die Rohbytes gesendet (5 statt 8 Bit je Geheimtext-Zeichen), auf Stufe 1 der S1-Text als UTF-8.
   OFDM braucht numpy (python -m pip install numpy). Ohne numpy funktionieren BFSK und alles andere wie bisher.
   Rechtliches: Im Amateurfunk sind verschlüsselte Aussendungen in Deutschland und fast allen anderen Ländern verboten;
   auf Jedermann-Funk (PMR446, Freenet, CB) sind Datenaussendungen je nach Land und Kanal eingeschränkt. Vor dem
   Senden die Regeln für Band und Land prüfen.

14. Lange Nachrichten, Sitzungen und Nachschub
   Kurze Nachrichten passen in EINEN Rahmen (lesbar auch mit Tropfen 3.3). Wird ein Rahmen länger als die
   „Rahmenlänge“ (Standard 12 s), sendet Tropfen eine Sitzung: die Nutzlast wird in K gleich große Pakete geteilt, jedes
   ein eigener Rahmen mit eigener Präambel und Prüfsumme. Dazu kommen Zusatzpakete aus einem Fountain-Code
   (Standard +10 %): jedes Zusatzpaket ist eine zufällige Mischung ALLER Pakete (Linearkombination über GF(256)).
   Der Empfänger braucht IRGENDWELCHE K Pakete – welche verloren gingen, ist egal. Ohne Störung wird nichts gerechnet
   (die ersten K Pakete sind die Daten selbst); fehlen welche, setzt eine Gauß-Elimination den Rest zusammen.
   • „WAV max. (s)“: längste Sendung am Stück (0 = keine Grenze). Bei Funkgeräten mit Sendezeitbegrenzung z. B. 55 s
     eintragen: die Sitzung wird dann auf mehrere WAVs verteilt („name_1von3.wav“ …), jede mit eigenem Vorlauf. Diese
     nacheinander senden und die Sendetaste dazwischen kurz loslassen.
   • Empfangen: alle Aufnahmen auf einmal laden (Mehrfachauswahl) oder nacheinander – Tropfen sammelt die Pakete,
     solange das Programm läuft, und meldet „es fehlen noch n Pakete“.
   • „Nachschub-WAV…“ (beim Absender): erzeugt n WEITERE Pakete derselben Sitzung (neue Paketnummern). Jedes hilft,
     egal welche fehlten – also einfach so viele schicken, wie der Empfänger als fehlend meldet (plus etwas Reserve).
     Nachschub gibt es für die zuletzt erzeugte Sitzung, solange Tropfen läuft.
   • Grenzen: Sitzungen bis 4 MiB und 512 Pakete; Sitzungen brauchen Tropfen 3.4 beim Empfänger.
   • Rahmenlänge: kürzer = ein Fehler kostet weniger, aber etwas mehr Overhead (≈ 0,15 s je Rahmen). 6–12 s ist gut.

15. Android-App
   Die Android-App ist dieselbe Tropfen-Oberfläche wie am PC (gleicher Code), nur untereinander angeordnet.
   Installieren: die APK (Tropfen-…-android.apk) aufs Handy kopieren und antippen; „Aus dieser Quelle installieren“
   erlauben. Sehr alte 32-Bit-Handys nehmen Tropfen-…-android-32bit.apk (Python 3.11, sonst gleich; das Update holt
   von selbst wieder die 32-Bit-APK). Updates: einfach die neue APK drüber installieren – solange sie mit demselben
   Schlüssel signiert ist (sonst vorher Schlüsselbunde exportieren und die alte App deinstallieren).
   Besonderheiten:
   • „Teilen → Tropfen“ aus jeder App (Text, Bilder, Dateien): Geheimtext wird gleich entschlüsselt, alles andere zum
     Verschlüsseln angeboten. .trpf-Dateien: „Öffnen mit Tropfen“.
   • Live-Funk und Direktverbindung über Mikrofon und Lautsprecher, ein Headset oder ein USB-Audio-Interface.
   • Dateien wählen und speichern über die Android-Dateiauswahl; empfangene Dateien liegen im Ordner „Tropfen-Empfang“.
   • Zurück-Taste schließt Fenster wie das „X“; die Hilfe ist für schmale Bildschirme umbrochen.
   • Ein Mikrofon für andere Apps (Spiel-Mikrofon) gibt es auf Android nicht.
   Selbst bauen: Ordner android (LIESMICH_ANDROID.txt) oder auf Windows „APK_BAUEN.bat“ aus dem Paket „APK selbst
   bauen“ (baut die 64- und die 32-Bit-APK). Die APK im Release wird auf dem eigenen PC gebaut und mit dem eigenen
   Tropfen-Schlüssel signiert – sie installiert sich deshalb einfach über die alte App (GitHub baut keine APKs).

16. Discord-Plugin, Web-App und Browser-Erweiterung
   Discord-Plugin (BetterDiscord oder Vencord):
   • Installieren: BD_INSTALLIEREN.bat bzw. VENCORD_INSTALLIEREN.bat doppelklicken (Mac/Linux: die .sh-Dateien).
   • Schloss neben dem Chat-Feld: Nachrichten in diesem Kanal verschlüsseln. Empfangene Tropfen-Nachrichten werden unter
     der Nachricht automatisch entschlüsselt (nur bei dir – Discord sieht nur Geheimtext).
   • Panel (Rechtsklick/Knopf): Schlüsselbund je Kanal, Datei verschlüsseln & senden, Datei im Bild verstecken & senden,
     Text ver-/entschlüsseln, Suche in entschlüsselten Nachrichten, Geräte-Sync, Erweiterungen, Sprache und
     „Hilfe & Dokumentation“ (diese Hilfe, mit Kapiteln und Suche).
   • Live-Link: Ton-Verbindung über ein virtuelles Kabel – wie die Live-Leiste der App (Chat, Dateien, Sprechtaste,
     Fehlerschutz, Qualitätstest, Einrichtungshilfe). Gegenstelle: Tropfen-App, Web-App oder ein anderes Plugin.
   • Schlüsselbunde: gleiches Format wie die App („Importieren (Tropfen-.json)“). Schlüssel nie über Discord schicken.
   • Hinweis: Client-Mods wie BetterDiscord und Vencord verstoßen gegen die Nutzungsbedingungen von Discord.
   Web-App (https://chaosmax4-hash.github.io/tropfen/ oder index.html aus dem Paket):
   • Läuft komplett im Browser, auch offline, und lässt sich aufs Handy „installieren“ (Zum Startbildschirm).
   • Text, Dateien, Ordner, Bild-Versteck, Schlüsselbunde, Einmal-QR, Geräte-Sync, Erweiterungen und diese Hilfe.
   • Live: dieselbe Ton-Verbindung wie Live-Leiste und Plugin – Chat, Dateien, Sprechtaste, Fehlerschutz,
     quantensicherer Schlüsseltausch. Über Lautsprecher und Mikrofon (Handy daneben) oder ein virtuelles Kabel.
   • demo.html: Vorführung mit Anna und Bert.
   Browser-Erweiterung (Chrome, Edge, Firefox):
   • Discord im Browser (seit 3.9.6): Auf discord.com (auch ptb./canary.) startet Tropfen von selbst – genau wie das
     Discord-Plugin, ohne BetterDiscord oder Vencord: Schloss neben dem Chat-Feld, empfangene Nachrichten und
     .trpf-Anhänge werden automatisch entschlüsselt, Rechtsklick auf das Schloss öffnet das Panel (Schlüsselbunde,
     Dateien, Sync, Hilfe …). Die Schlüsselbunde teilt Discord mit dem Symbol-Fenster der Erweiterung – einmal anlegen,
     überall da.
   • Andere Websites (WhatsApp Web, Mail, Foren …): Von sich aus darf Tropfen auf keine. Du erlaubst sie einzeln: Website
     öffnen, auf das Tropfen-Symbol klicken, „Auf dieser Website erlauben“ (oder „Auf allen Websites“ unter „Info“).
     Dann gibt es dort ein Schloss an Textfeldern und beim Überfahren von Geheimtext den Knopf „Tropfen: entschlüsseln“.
     Beides lässt sich unter „Info“ abschalten, ebenso der Start auf discord.com. Ohne Erlaubnis geht immer: Rechtsklick
     auf ein Textfeld oder markierten Text → „Mit Tropfen ver-/entschlüsseln“.
   • Den Text am besten gleich im Tropfen-Fenster schreiben: Was im Feld einer Website steht, kann sie schon beim Tippen
     mitlesen – Tropfen warnt dann. Mit den öffentlichen Standard-Schlüsseln oder nur Stufe 1 wird nichts ungefragt
     eingesetzt. Entschlüsselter Text bleibt im Tropfen-Fenster, die Website bekommt ihn nicht.
   • Im Symbol-Fenster alles wie die Web-App: Text, Dateien, Schlüsselbunde, Sync, Hilfe und Live (Live öffnet
     sich in einem eigenen Tab, weil Browser das Mikrofon nur dort erlauben).
   • Laden: Chrome/Edge → Erweiterungen → Entwicklermodus → „Entpackte Erweiterung laden“ → den Ordner
     „Browser-Erweiterung“ wählen, den die Tropfen-App aktuell hält (Kapitel 29); Firefox (ab 128) → about:debugging.
   Was gibt es wo?
    |  Funktion                                PC   Android   Discord*  Web-App   Erweiterung
    |  Text S1/S2/S3, Dateien, Ordner          ja   ja        ja        ja        ja
    |  Datei im Foto verstecken                ja   ja        ja        ja        ja
    |  Schlüsselbunde, Einmal-QR, Sync         ja   ja        ja        ja        ja
    |  Live-Funk, Direktverbindung             ja   ja        ja        ja        ja (eigener Tab)
    |  Sprechtaste (Sprachnachrichten)         ja   ja        ja        ja        ja
    |  Ton-Dateien (WAV), Kanaltest            ja   ja        –         –         –
    |  Laufwerke + Ordner (wie BitLocker)      ja** –         –         –         –
    |  Hilfe, Deutsch/Englisch, Erweiterungen  ja   ja        ja        ja        ja
    |  * Discord: Plugin (BetterDiscord/Vencord) oder Discord im Browser mit der Erweiterung – beide gleich.
    |  ** Windows mit Administratorrechten; Linux über angezeigte Befehle (als root); macOS nicht.
    |     Android, Browser und Discord dürfen keine Laufwerke einbinden.

17. Erweiterungen und Sprachen
   Erweiterungen sind kleine JSON-Dateien im Ordner „erweiterungen“ (Knopf „Erweiterungen…“ öffnet ihn):
   • Textbausteine: „:gruss“ wird beim Verschlüsseln zu deinem Gruß-Text.
   • Ersetzungen vor dem Verschlüsseln und nach dem Entschlüsseln (Regeln mit Suchmustern). Die Muster laufen in
     Tropfens eigener Mustersprache (wie übliche reguläre Ausdrücke, ohne Vorschau/Rückschau und Rückverweise): in
     linearer Zeit, also kann kein Text – auch keine Nachricht von außen – Tropfen damit einfrieren, und sie wirken in
     App, Plugin und Web genau gleich. Ist ein Text für die Regeln zu lang oder zu aufwendig, bleibt er unverändert und
     die Statuszeile sagt es.
   • Zusätzliche Sprachen für die Oberfläche.
   Bewusst KEIN ausführbarer Code – eine Erweiterung kann nichts Gefährliches tun. Gleiches Format im Discord-Plugin und
   in der Web-App („Erweiterung laden …“). Beschreibung und Beispiel: docs/ERWEITERUNGEN.md.
   Sprachen: oben rechts „Sprache: automatisch“ (wie das System; gibt es dessen Sprache hier nicht: Englisch), Deutsch,
   English, 简体中文 (Chinesisch), 日本語 (Japanisch) oder eine eigene Sprachdatei im Ordner „sprachen“ des
   Einstellungsordners. Vorlage: python tools/i18n_extract.py vorlage. Was einer Sprache fehlt, steht auf Englisch da. Gilt
   nach einem Neustart. Diese Hilfe gibt es auf Deutsch und Englisch.

18. Kommandozeile
   Ohne Oberfläche, z. B. für Skripte:  python Tropfen.pyw <befehl> …   (nach „pip install .“ einfach: tropfen <befehl>)
    |  tropfen --hilfe                              Übersicht; tropfen <befehl> --hilfe für alle Optionen
    |  tropfen verschluesseln --stufe 3 --text "…" --bund schluessel.json
    |  tropfen verschluesseln --eingabe brief.txt --format wav --audio ofdm --ausgabe brief.wav --bund schluessel.json
    |  tropfen entschluesseln --eingabe brief*.wav --bund schluessel.json      (auch mehrere WAVs / Sitzungen)
    |  tropfen datei-verschluesseln film.mkv --stufe 3 --bund schluessel.json
    |  tropfen datei-entschluesseln film.mkv.trpf --ordner Videos --bund schluessel.json
    |  tropfen datei-funk foto.jpg --ausgabe foto.wav --profil 2 --modulation 64-QAM --coderate 3/4
    |  tropfen kanaltest-erzeugen --ausgabe test.wav
    |  tropfen kanaltest-auswerten aufnahme.wav --antwort antwort.wav --gegentest
    |  tropfen bund-erzeugen --ausgabe schluessel.json
    |  tropfen selbsttest     /     tropfen benchmark
    |  tropfen laufwerke                            Fenster „Laufwerke verschlüsseln“ (Windows: als Administrator)
    |  tropfen laufwerk-selbsttest [Ordner]         Laufwerk-Selbsttest nur mit Testdateien
   „--fortschritt“ zeigt Fortschritt und Restzeit.
   Schlüssel sicher übergeben: --bund DATEI, die Umgebungsvariablen TROPFEN_MASTER1, TROPFEN_MASTER2, TROPFEN_MASTER3 und
   TROPFEN_ZUSATZ, „--master-stdin“ (die ersten 4 Zeilen von stdin, danach die Eingabe) oder „--fragen“ (verdeckte
   Abfrage). --master1 … gehen auch, stehen aber für jeden auf dem Rechner in der Prozessliste und im Verlauf der Shell.
   Ohne Schlüssel bricht Tropfen ab; die öffentlichen Standardwerte nur ausdrücklich mit „--unsicher“ (schützen nicht).
   Rückgabewert 0 = OK, 1 = Fehler, 2 = falscher Aufruf, 130 = abgebrochen.

TEIL C – WENN ETWAS NICHT KLAPPT

19. Häufige Fragen und Probleme lösen
   Entschlüsseln klappt nicht („Prüfsumme passt nicht“):
   • Beide Seiten müssen DENSELBEN Schlüsselbund haben – Fingerabdruck vergleichen. Ein Zeichen anders = andere
     Schlüssel.
   • Wurde der Geheimtext vollständig kopiert? Manche Apps kürzen lange Nachrichten oder fügen Zeichen ein.
   • Kalender: war er beim Verschlüsseln an, muss beim Entschlüsseln dasselbe Datum stehen.
   „S3 braucht mehr Speicher“ / sehr langsam: Stufe 3 braucht ≈ 450 MiB freien Arbeitsspeicher und ein paar Sekunden.
      Andere Programme schließen oder Stufe 2 nehmen.
   „Bereit: … ✗“: ein Paket fehlt (Kapitel 29). Die fertigen Pakete (MSI, dmg, AppImage, APK) bringen alles mit.
   Live verbindet nicht („antwortet nicht“):
   • Hat die Gegenstelle Live an („Live verbinden“ oder „Empfang starten“)?
   • Richtige Geräte bei „Hören von“ / „Senden an“? „Einrichtungshilfe…“ prüft den Weg mit Prüftönen.
   • Lautstärke: Pegel ideal −30 … −10 dBFS; „zu laut“ verzerrt. Rauschunterdrückung/Echo/automatische Lautstärke AUS.
   • Funkgerät: VOX an oder Vorlauf länger; gleicher Kanal; Rauschsperre nicht zu hoch.
   Verbindung bricht ab oder ist langsam: „Qualitätstest“ drücken; Tempo auf „Auto“; Fehlerschutz 1/2 oder 1/3; beim
      Sprach-Chat die Lautstärke des Gegenübers in Discord nicht über 100 %.
   „Abgelehnt: … ANDEREN Schlüsselbund“: beide müssen denselben Bund haben – oder beim Verbinden Schlüsseltausch erlauben
      (in der Live-Leiste immer an).
   Sprachnachricht kommt nicht an oder ist stumm: Mikrofon in Windows/Android erlaubt? Aufgenommen wird vom Standard-
      Mikrofon. Mindestens ½ Sekunde sprechen. Die Gegenstelle braucht 3.9.1 zum automatischen Abspielen (ältere
      Versionen speichern nur die WAV).
   Bild-Versteck wird nicht gefunden: das Bild wurde unterwegs neu komprimiert (Vorschaubild, Messenger). Die Original-
      datei schicken (in Discord: das Bild selbst, nicht die Vorschau; sonst „als Datei“).
   „Dieses Bildformat kann Tropfen hier nicht lesen“: am PC fehlt Pillow (python -m pip install pillow) – oder ein PNG
      als Tarnbild nehmen. Die fertigen Pakete können JPG.
   Android: „App nicht installiert“: die neue APK ist anders signiert. Schlüsselbunde exportieren, alte App
      deinstallieren, neue installieren (oder die APK mit „APK_BAUEN.bat“ selbst bauen – dann passt der Schlüssel).
   Windows SmartScreen warnt beim Installer: „Weitere Informationen“ → „Trotzdem ausführen“ (das Paket ist nicht
      kostenpflichtig signiert). Die Prüfsummen stehen in SHA256SUMS.txt.
   Discord-Plugin zeigt nichts: Discord neu laden (Strg+R); in BetterDiscord/Vencord das Plugin einschalten.
   Fehlerbericht: „tropfen selbsttest“ in der Kommandozeile prüft alles; die Statuszeile nennt die Ursache.
   Web-App/Erweiterung: Live hört nichts: der Browser muss das Mikrofon erlauben (Schloss-Symbol in der Adresszeile).
      In der Erweiterung öffnet sich Live deshalb in einem eigenen Tab.
   Brauche ich Internet? Nein – alles läuft auf deinem Gerät, auch die Web-App, wenn sie einmal geladen war. Nur der
      Geräte-Sync geht übers Netz, und er schickt nur Verschlüsseltes.
   Wo liegen meine Schlüssel? Nur auf deinem Gerät (PC/Android: Einstellungsordner, Browser: Speicher der Seite, Discord:
      Plugin-Daten) – lesbar, solange „Schützen…“ aus ist, sonst verschlüsselt (Kapitel 7). Gerät trotzdem mit Passwort
      bzw. Bildschirmsperre schützen. Den Einstellungsordner auf dem
      PC sperrt Tropfen für andere Benutzer desselben Rechners (Windows: nur du, SYSTEM und Administratoren;
      Linux/macOS: Rechte 700). Browser- und Plugin-Daten legen der Browser bzw. Discord selbst ab – dort gelten
      deren Rechte.
   Schlüsselbund verloren: dann lässt sich nichts mehr entschlüsseln – es gibt keine Hintertür. Darum den Schlüsselbund
      als Datei sichern (z. B. auf einem USB-Stick) oder den Geräte-Sync benutzen.
   Laufwerke:
   • „Das Laufwerk wird gerade benutzt“ (beim Trennen oder Umwandeln): Tropfen zeigt, welche Programme und
     Explorer-Fenster es offen halten. Schließen und nochmal – oder „Trotzdem übernehmen“ / „Trotzdem trennen“ (wie
     chkdsk /X); ungespeicherte Änderungen in offenen Programmen gehen dann verloren.
   • „Windows hält die Tropfen-Platte noch fest“ (beim Trennen): Tropfen lässt das Laufwerk dann eingebunden, damit
     nichts verloren geht. Programme und Explorer-Fenster darauf schließen und nochmal „Trennen“ drücken – hilft das
     nicht, Windows neu starten (beim Herunterfahren trennt Tropfen sicher).
   • Schlüsselbund verloren: mit dem Wiederherstellungsschlüssel (512 Zeichen) entsperren, dann unter „Schlüssel
     verwalten…“ „Schlüsselbund hinzufügen…“ mit einem neuen und den alten entfernen. Alte Laufwerke (Passwort): mit
     den 48 Ziffern entsperren, „Passwort hinzufügen…“, altes Passwort entfernen.
   • „Im gesperrten Ordner liegen Dateien, die nicht dazugehören“: jemand hat dort etwas abgelegt, während er gesperrt
     war. Diese Dateien woanders hin verschieben, dann nochmal entsperren – Tropfen löscht sie nie.
   • „Achtung: Ordner noch nicht fertig gesperrt“: beim Umwandeln war eine Datei offen oder wurde gerade verändert.
     Alles ist sicher im Container, die übrigen Dateien liegen noch im Ordner. Programm schließen, dann „Mehr → Ordner
     fertig sperren“.
   • „Achtung: Datei nicht gefunden“: Der Container liegt auf einem USB-Stick, der nicht steckt, oder wurde verschoben.
     Stick einstecken und „⟳ Aktualisieren“ – oder die Datei neu öffnen und die alte Zeile über „Mehr“ aus der Liste
     nehmen.
   • „iSCSI-Dienst: deaktiviert“: Windows-Taste → „Dienste“ → „Microsoft iSCSI-Initiator-Dienst“ → Starttyp „Manuell“.
   • „Achtung: schon entschlüsselt (versteckt)“: „Tropfen entfernen“ ist fertig, nur der Partitionstyp blieb auf
     „Tropfen“. „Mehr → Wieder als normales Laufwerk zeigen…“ – die Daten werden dabei nicht verändert.
   • Nach einem Absturz oder Neustart fehlt das Laufwerk: Tropfen → „Laufwerke verschlüsseln…“ → entsperren. Eine
     unterbrochene Verschlüsselung läuft dort weiter, wo sie war.
   • „Umwandlung angehalten: Die Festplatte antwortet nicht richtig“: Kabel und Strom der Festplatte prüfen, dann „Umwandlung
     fortsetzen“. Das Laufwerk geht so lange weiter, nur ein kleines Stück (16 MiB) wartet. Kommt das öfter, geht die
     Festplatte vielleicht kaputt: zuerst wichtige Dateien woanders sichern.
   • Meldung über Stellen, die sich nicht lesen lassen oder beim Stromausfall verloren gingen: Dort kommt ein Lesefehler, nie
     etwas Falsches. Welche Dateien es trifft: Rechtsklick auf das Laufwerk → Eigenschaften → Tools → „Prüfen“. Diese Dateien aus
     einer Sicherung zurückholen; neu beschrieben sind die Stellen wieder in Ordnung.
   • Windows fragt „Datenträger formatieren?“: NEIN klicken – das wäre die verschlüsselte Partition. Tropfen markiert
     seine Partitionen so, dass Windows sie normalerweise gar nicht anzeigt.
   • „Achtung: Kopf beschädigt“: Tropfen hat zwei Kopien (Anfang und Ende der Verwaltung). Sind beide kaputt: „Mehr →
     Kopf-Sicherung einspielen…“ mit der .tlwkopf-Datei und dem Passwort. Tropfen prüft vorher, dass die Sicherung zu
     genau diesem Laufwerk und seinem Stand passt (eine Sicherung von vor „Tropfen entfernen“ wird abgelehnt).

20. Meldungen – was sie bedeuten
   • „S2: Prüfsumme (Poly1305) passt nicht“ → Master S1 oder S2 falsch, falsche Stufe oder Text beschädigt.
   • „S3: Prüfsumme (HMAC-SHA-512) passt nicht“ → Master S3/Zusatzschlüssel falsch oder Text verändert.
   • „Zusatzschlüssel: nach „hex:“ …“ → der hex:/datei:-Wert ist unvollständig oder enthält Nicht-Hex-Zeichen.
   • „S3: Die Länge passt zu keinem S3-Format“ → vermutlich S2- oder S1-Text, oder unvollständig kopiert.
   • „Hinweis: … sieht nach einem S1-Text/S3-Text aus“ → „Bis Stufe“ anpassen.
   • „S2/S3 korrekt entschlüsselt, aber S1 passt nicht“ → Master S1 oder Kalender stimmt nicht.
   • „Prüfung S1 fehlgeschlagen“ (Stufe 1) → Master S1/Kalender falsch, Text beschädigt oder kein S1-Text.
   • „Auto-Suche erfolglos …“ → Audio zu stark gestört oder Schlüssel falsch. Die letzte Ursache steht dabei.
   • „OFDM-Rahmen erkannt, aber nicht decodierbar: LDPC: x von y Codewörtern nicht korrigierbar“ → das Signal war für
     diese Modulation/Coderate zu schwach oder gestört: Kanaltest machen, robustere Einstellung wählen, Pegel prüfen.
   • „Sitzung …: es fehlen noch n“ → weitere Aufnahmen laden oder beim Absender Nachschub anfordern (Kapitel 14).
   • „Tropfen-Datei: Prüfung fehlgeschlagen“ → Master S2/S3/Zusatzschlüssel falsch oder Datei beschädigt;
     „Block i ist beschädigt“ / „abgeschnitten“ / „Daten nach dem Ende“ → die .trpf wurde verändert.
   • „Zu wenig freier Arbeitsspeicher für …“ → andere Programme schließen (S3 braucht ≈ 450 MiB frei).
   • „Abgebrochen“ → „Abbrechen“ wurde gedrückt; es wurde nichts verändert.
   • „Live-Audio braucht sounddevice“ / „PTT … braucht pyserial“ → mit dem genannten pip-Befehl nachinstallieren.
   • Direktverbindung: „Abgelehnt: … ANDEREN Schlüsselbund“ → beide müssen denselben Schlüsselbund laden (Fingerabdruck
     vergleichen); „antwortet nicht“ → hat die Gegenstelle „Empfang starten“ gedrückt? Lautstärke, Kabel, Funkgerät,
     Kanal?
     „Verbindung verloren“ → fünf Blöcke ohne Quittung, neu verbinden; „Live-Funk benutzt gerade die Soundkarte“ → dort
     erst „Stopp“ (es kann immer nur eines von beiden laufen).
   • „Das OFDM-Funkmodem braucht numpy“ → python -m pip install numpy, Tropfen neu starten.

21. Automatische Korrektur (Bits und BFSK)
   Gilt für ALLE Stufen, auch S3. Bei Bits/Audio wird probiert: jeder Kandidat aus der Audio-Messung ×
   Invertieren × Rückwärts × 8 Bit-Versätze. Bei Stufe 2 und 3 entscheidet die Prüfsumme (Poly1305 bzw. HMAC) –
   es wird nichts geraten, ein Treffer ist sicher richtig. Danach Bitfehler-Korrektur:
   • „sichtbare“ Fehler (ein Zeichen ist kein QWERTZ32-Zeichen mehr): bis zu 4 Bit-Flips, bevorzugt an unsicheren Bits;
   • zusätzlich EIN „unsichtbarer“ Fehler (ein gültiges Zeichen wird zu einem anderen gültigen Zeichen);
   • S3: Fehler im Salt behebt der Mehrheitsentscheid sofort. Argon2id läuft höchstens für 3 verschiedene Salts.
   Grenze: zwei oder mehr unsichtbare Fehler sind ohne zusätzliche Fehlerkorrektur-Codes nicht behebbar – genau
   dafür hat OFDM seine LDPC-Codes. Bei Stufe 1 gibt es keine Prüfsumme: Kandidaten werden nach Plausibilität sortiert
   und mit der S1-Strukturprüfung bestätigt. Die Suche dauert höchstens 45 Sekunden (mit Fortschritt; abbrechbar).

22. Fortschritt, Abbrechen und Einstellungen
   • Alles Rechnen läuft im Hintergrund; das Fenster bleibt bedienbar. Der Balken zeigt den aktuellen Schritt und die
     geschätzte Restzeit (die Dauer der Schlüsselableitung lernt Tropfen auf dem eigenen Rechner).
   • „Abbrechen“ stoppt nach dem laufenden Rechenschritt (Argon2id selbst lässt sich nicht unterbrechen – höchstens ein
     paar Sekunden), auch mitten in einem sehr langen Text. Es wird dann nichts gespeichert oder verändert. In der
     Web-App und im Discord-Plugin erscheint „Abbrechen“, sobald etwas länger als ein bis zwei Sekunden dauert.
   • Sehr lange Texte (ab 100 000 Zeichen): als Text wird der Geheimtext 4- bis 7-mal so lang. Tropfen weist darauf hin –
     als Datei verschlüsselt bleibt er gleich groß und es geht schneller. Höchstens 16 Millionen Zeichen.
   • Einstellungen merken: Audio-, OFDM-, Sitzungs- und Live-Funk-Einstellungen und der letzte Ordner werden beim
     Schließen gespeichert (Windows: %APPDATA%\Tropfen\einstellungen.json, sonst ~/.config/tropfen/). NIE gespeichert
     werden Master S1/S2/S3 und Zusatzschlüssel – dafür gibt es den Schlüsselbund.

TEIL D – SICHERHEIT UND TECHNIK

23. Sicherheit – was Tropfen schützt und was nicht
   Kurz und ehrlich:
   • Stufe 2 und 3 sind echte, moderne Verschlüsselung. Sicher sind sie aber nur mit EIGENEN, zufälligen Geheimnissen
     („Würfeln“ / „Alles neu erzeugen…“) – die Standardwerte stehen öffentlich im Programm.
   • Eine Schlüsselbund-Datei (.json, .wav) ist NICHT verschlüsselt: gut aufbewahren, nie offen verschicken. Die auf dem
     Gerät gespeicherten Schlüsselbunde verschlüsselt „Schützen…“ (Kapitel 7).
   • Gegen Schadsoftware auf dem eigenen Gerät hilft keine Verschlüsselung.
   • Funk/Ton und Discord sind nur Transportwege: wer mithört, sieht Geheimtext – und dass etwas gesendet wurde.
   • Rechtliches: Im Amateurfunk sind verschlüsselte Aussendungen verboten; auf PMR446, Freenet und CB sind
     Datenaussendungen je nach Land eingeschränkt. Die Gesetze zur Verschlüsselung der Länder beachten, in denen du
     Tropfen benutzt. Client-Mods wie BetterDiscord und Vencord verstoßen gegen die Nutzungsbedingungen von Discord.
   • Die Verschlüsselung ist gegen Testvektoren und zwischen allen Umsetzungen (Python, JavaScript/WebAssembly) geprüft,
     aber nicht unabhängig begutachtet (Audit). Tropfen kommt ohne Gewähr (MIT-Lizenz).
   Im Detail:
   Was schützt wovor:
   • S1 allein schützt nicht gegen jemanden, der sich Mühe gibt (Struktur bleibt erkennbar). S1 ist Verschleierung.
   • S2 ist moderne authentisierte Verschlüsselung. Die Stärke hängt vom Master S2 ab.
   • S3 ist für hohe Ansprüche. Die Stärke hängt von Master S3 und Zusatzschlüssel ab.
   • Dateien: Stufe 2 (S1 + S2) oder 3 (S1 + S2 + S3) wie Nachrichten (Kapitel 6).
   • Laufwerke: S1 → S2 → S3 schützt die Daten auf einem ausgeschalteten oder gestohlenen PC bzw. einer gestohlenen
     Platte – wie BitLocker. Solange ein Laufwerk eingebunden ist, sieht jedes Programm auf dem PC die Daten (wie bei
     BitLocker auch). Gezielte Änderungen an einzelnen Sektoren fallen nicht auf (wie bei BitLocker): Eine Platte hat
     keinen Platz für eine Prüfsumme je Sektor. Kopf und Journal sind dagegen mit HMAC-SHA-256 gesichert. Die
     virtuelle Platte ist nur auf diesem PC erreichbar (127.0.0.1) und nur mit einem zufälligen CHAP-Passwort, das bei
     jedem Einbinden neu ist.
   • BFSK, OFDM, Sitzungen und Live-Funk sind nur Übertragungswege: wer mithört, bekommt den Geheimtext, mehr nicht.
     Sitzungs-, Steuer- und Berichtsrahmen (Paketnummern, „OK“, Kanaltest-Ergebnisse) sind UNVERSCHLÜSSELT – sie
     verraten, dass und wie viel gesendet wurde, nicht was. Die Sicherheit kommt allein aus S2/S3 – über Funk deshalb
     immer mindestens Stufe 2, besser 3.
   Quantenrechner und neue Angriffe (Stand Dezember 2026):
   Im Dezember 2026 haben NSA und CISA (mit Anthropic, Apple, Google, Microsoft und anderen) dazu aufgerufen, so schnell
   wie möglich auf Post-Quanten-Verfahren nach NIST umzusteigen – neue Erkenntnisse schwächen „einige heute benutzte“
   Public-Key-Verfahren (genannt werden vor allem elliptische Kurven wie X25519/Ed25519 und RSA; AES-256 und SHA-2 gelten
   als nicht betroffen). So steht Tropfen da:
   • Text, Dateien, Bild-Versteck, Ton-Dateien, Geräte-Sync, Einmal-QR: nur symmetrische Verfahren (XChaCha20-Poly1305,
     AES-256, SHAKE256, HMAC-SHA-512, Argon2id, scrypt) mit 256-Bit-Schlüsseln. Shors Algorithmus betrifft sie nicht;
     Grovers Algorithmus halbiert die wirksame Schlüssellänge (256 → 128 Bit) – das gilt weiter als sicher. Bedingung:
     eigene, gewürfelte Geheimnisse (S3 zusammen ≥ 256 Bit Ratbarkeit, z. B. gewürfelter Master S3 ≈ 262 Bit).
   • Direktverbindung mit GLEICHEM Schlüsselbund: die Sitzungsschlüssel kommen aus dem Schlüsselbund (symmetrisch) und
     zusätzlich aus einem frischen X25519 (ab 3.9.7 als CPace). Fällt X25519, bleibt die Verbindung geheim – nur die
     Vorwärts-Sicherheit (Schutz, falls dein Schlüsselbund SPÄTER gestohlen wird) hängt dann am Schlüsselbund allein,
     und wer einen Mitschnitt hat, könnte dann wieder Passwörter raten (deshalb: gewürfelte Schlüssel).
   • Direktverbindung mit SCHLÜSSELTAUSCH: hybrid X25519 + ML-KEM (FIPS 203). Sicher, solange EINES von beiden hält. Seit
     3.9.2 nimmt Tropfen ML-KEM-1024 (höchste NIST-Stufe 5, wie von der NSA für Staatsgeheimnisse verlangt), wenn beide
     Seiten 3.9.2 oder neuer haben; mit älteren Gegenstellen ML-KEM-768 (Stufe 3). Die Anzeige sagt, welches benutzt
     wurde („X25519 + ML-KEM-1024“).
   • Für Nachrichten und Dateien benutzt Tropfen keine Signaturen (deine Schlüssel liegen nie bei einem Server).
     Unterschrieben sind nur die Updates (RSA 3072, Kapitel 29). Die könnte ein großer Quantenrechner fälschen, deine
     Nachrichten verrät das nicht; bis dahin bekommt Tropfen einen neuen Update-Schlüssel. Die Download-Prüfsummen
     (SHA-256) sind nicht betroffen.
   Was DU tun kannst, damit es so bleibt:
   1) Beide Seiten auf Tropfen 3.9.2 (oder neuer) bringen – dann ML-KEM-1024 beim Schlüsseltausch.
   2) Immer „Bis Stufe“ 3 und eigene, gewürfelte Schlüssel („Alles neu erzeugen…“); die Standardwerte nie für Geheimes.
   3) Am sichersten: den Schlüsselbund PERSÖNLICH weitergeben (USB-Stick, Einmal-QR mit 8-stelligem Code). Dann hängt
      gar nichts an Public-Key-Verfahren – und die Live-Verbindung nutzt den gemeinsamen Schlüsselbund statt Tausch.
   4) Beim Schlüsseltausch den Vergleichscode immer vorlesen und vergleichen.
   5) Alte Schlüsselbunde, die einmal über einen unsicheren Weg gingen, durch neue ersetzen („Alles neu erzeugen…“).
   Ehrliche Grenzen: Python kann Geheimnisse im Arbeitsspeicher nicht sicher löschen; gegen Schadsoftware auf dem
   Rechner hilft keine Verschlüsselung; gespeicherte Schlüsselbunde sind lesbar, solange „Schützen…“ aus ist; Wortgrenzen und Länge sind in S1
   sichtbar; S2 verrät die Länge nur in Stufen von 64 Byte, S3 in Stufen von 256 Byte.
   Der Schlüssel von S2 hängt seit 3.9.7 an Master S1 UND Master S2 (der Salt kommt aus Master S1). Eine Rateliste, die
   einmal für alle Tropfen-Nutzer vorgerechnet wird, geht damit nicht mehr. S3 (und jede .trpf-Datei der Stufe 3) nutzt
   zusätzlich ein zufälliges Salt je Nachricht. Stufe 1 allein hat einen festen Salt – sie ist ohnehin nur Tarnung.
   Weitere Grenzen (Sicherheitsprüfung Dezember 2026, ehrlich aufgeschrieben):
   • Gespeicherte Nachrichten haben keine Vorwärts-Sicherheit: wird ein Schlüsselbund später gestohlen, öffnet er alle
     alten Nachrichten. Gegenmittel: Schlüsselbunde ab und zu neu erzeugen. (Die Direktverbindung hat Vorwärts-Sicherheit.)
   • Nachrichten aus Tropfen bis 3.9.6 bleiben lesbar, haben aber noch das alte S2: fester Salt, und wer zwei
     Schlüsselbunde kennt, könnte eine Nachricht bauen, die mit beiden verschieden aufgeht. Neue Nachrichten (ab 3.9.7)
     passen nur zu EINEM Schlüsselbund. Was wichtig ist, am besten neu verschlüsseln.
   • „Auf diesem PC automatisch entsperren“ (Laufwerke) schützt nicht gegen Programme unter deinem eigenen
     Windows-Konto (DPAPI).
   • Wo die Bibliothek kein ML-KEM hat (z. B. Android, ältere „cryptography“), rechnet Tropfen ML-KEM in reinem
     Python – richtig, aber nicht zeitkonstant; das könnte höchstens jemand auf demselben Gerät messen.
   • Der Fingerabdruck kommt ab 3.9.7 aus der langsamen Ableitung (Argon2id + scrypt): wer ihn hört, kann damit nur so
     langsam raten wie gegen eine Nachricht. Er sieht deshalb anders aus als bis 3.9.6 – beide Seiten brauchen 3.9.7.

24. Die drei Stufen im Detail
S1 – Verschleierung (intern getrennt, nach außen eine Stufe)
   1a Lexikon: jeder Buchstabe a–z, ä, ö, ü, ß und jede Ziffer wird ein Symbol (⚘ ⚱ ⚚ …); Großbuchstaben bekommen ⇧
   davor.
      Alle anderen Zeichen (Leerzeichen, Satzzeichen, é, Emoji …) bleiben unverändert stehen.
   1b Permutation: die 30 Buchstaben- und 10 Ziffernsymbole werden mit einem Schlüssel aus Master S1 vertauscht.
   1c Digraph: jedes Symbol wird ein Paar aus zwei QWERTZ-Buchstaben (676 mögliche Paare, 40 benutzt); ⇧ wird zum
      großen ersten Buchstaben. Ist der Kalender aktiv, wird das Buchstaben-Alphabet je nach Datum gedreht.
   1d Feistel/Transposition/Maske: jede Buchstabenfolge wird paarweise durch ein Feistel-Netz mit 10 Runden über
      Z₂₆ geschickt, dann in eine Tabelle mit 5–12 Spalten geschrieben und spaltenweise in zufälliger Reihenfolge
      gelesen, danach maskiert (Verschiebung) und mit 1–2 Füllpaaren aufgefüllt (ein großer zweiter Buchstabe
      bedeutet „2 Füllpaare“). Jede Buchstabenfolge (jedes Wort) bekommt eigene Masken und eine eigene Tabelle.
   Alle Zufallsentscheidungen kommen aus SHAKE256 mit eigenen, per HKDF getrennten Schlüsseln je Teilschritt.
   Beim Decodieren prüft Tropfen jede Eigenschaft, die der Encoder fest erzeugt (gültige Paare, Füllpaar-Anzahl,
   Kleinschreibung der Füllpaare …). Falscher Master oder falsches Datum fällt so fast immer auf. Das ist eine
   Plausibilitätsprüfung, KEIN Manipulationsschutz: ein gezielt veränderter S1-Text kann trotzdem „gültig“ sein.
S2 – XChaCha20-Poly1305
   Aus Master S2 entsteht ein Wurzelschlüssel, der Salt dafür kommt aus Master S1 (Kapitel 25). Für jede Nachricht wird
   eine neue 24-Byte-Nonce gezogen und daraus per HKDF ein eigener Nachrichtenschlüssel abgeleitet. Verschlüsselt wird der
   S1-Text mit einer Schlüssel-Bindung davor (32 Byte: die Nachricht passt nur zu EINEM Schlüsselbund) und Zufallsfüllung
   bis zu einem Vielfachen von 64 Byte; Poly1305 erkennt jede Veränderung. Ausgabe: QWERTZ32-Text aus den Zeichen
   qwertz…m und 2–7.
S3 – Hochsicherheit
   Master S3 + Zusatzschlüssel → pro Nachricht zufälliges 256-Bit-Salt → Argon2id (320 MiB) → scrypt
   (128 MiB) → HKDF → vier unabhängige Schlüssel. Der S2-Text wird auf ein Vielfaches von 256 Byte aufgefüllt
   (versteckt die Länge) und dann dreifach verschlüsselt:
      Schicht 1: SHAKE256-Schlüsselstrom (Keccak/SHA-3 – Schwamm-Bauart)
      Schicht 2: XChaCha20-Poly1305 (ARX-Bauart)
      Schicht 3: AES-256 im CTR-Modus (SPN-Bauart)
   Darüber liegt ein HMAC-SHA-512-Tag (256 Bit), der zugleich den Schlüssel bindet (Key-Commitment).
   Das Salt steht dreimal im Geheimtext; Bitfehler darin werden per Mehrheitsentscheid behoben. Weichen die Kopien
   um mehr als 96 Bit voneinander ab, ist es kein S3-Text – dann bricht Tropfen VOR der teuren Ableitung ab.
   Bricht eine der drei Chiffren-Familien, schützen die beiden anderen weiter.

25. Geheimnisse und Schlüsselableitung
   • Es gibt KEINE Mindestlängen. Jedes Geheimnis ist erlaubt, auch ein leeres. Die Stärkeanzeige neben jedem
     Feld färbt sich rot/orange bei schwachen Werten. Für echte Sicherheit: ≥ 80 Bit (S1/S2) bzw. ≥ 128 Bit
     (S3: Master S3 und Zusatzschlüssel zusammen); „sehr stark“ (≥ 256 Bit) bleibt auch gegen Grover ≥ 128 Bit.
   • Die Anzeige ist nur bei Werten EXAKT, die Tropfen in dieser Sitzung selbst gewürfelt hat. Alles andere ist eine
     grobe, eher zu optimistische Schätzung: sie kennt keine Wörter, Namen oder Geburtstage. Gleiche Texte in
     Master S3 und Zusatzschlüssel zählen nur einmal. hex:/datei:-Werte werden nicht geschätzt.
   • „Würfeln“ erzeugt ein zufälliges Geheimnis: S1/S2 6 Gruppen à 5 Zeichen (≈175 Bit), Master S3 und
     Zusatzschlüssel je 9 Gruppen (≈262 Bit). Das Alphabet lässt verwechselbare Zeichen (I, O, l, 0, 1) weg.
   • Ableitung für S1 und S2 (aus dem Master, deterministisch):
    |  Master (Unicode-NFKC) → Argon2id (125 MiB, 2 Durchläufe, 4 Lanes) → scrypt (N=2¹⁷, r=8: 128 MiB)
    |  → HKDF-SHA-512 → 512-Bit-Wurzelschlüssel → per HKDF je Teilschritt eigene Schlüssel
     Die zwei speicherharten Verfahren laufen HINTEREINANDER: wer rät, muss pro Versuch beide bezahlen.
     Wichtig: Keine Ableitung macht ein kurzes Geheimnis sicher. Sie macht jeden Rateversuch nur teuer
     (etwa 0,6 s und 128 MiB je Versuch und Stufe). Ein Geheimnis aus 4 Ziffern ist trotzdem in Stunden gefunden.
   • Abgeleitete Schlüssel werden nur während EINES Vorgangs zwischengespeichert – damit Selbsttest und
     Auto-Korrektur Argon2id nicht tausendfach neu rechnen – und danach verworfen.
   • Es läuft immer nur EINE speicherharte Ableitung gleichzeitig; vorher prüft Tropfen den freien Arbeitsspeicher
     und meldet klar, wenn er nicht reicht (statt abzustürzen).
   • Master S3: das Hauptgeheimnis von Stufe 3.
   • Zusatzschlüssel (nur S3): ein Feld zum Eintippen, das in die S3-Ableitung eingeht. Erlaubt sind:
    |  beliebiger Text        → SHA-512(Domain | Text)        z. B. ÖLLERS55
    |  hex:<128 Hex-Zeichen>  → genau diese 64 Byte           (Zusatzschlüssel aus einem 3.0-Schlüsselbund)
    |  datei:<128 Hex>        → SHA-512-Wert einer Datei      („Aus Datei…“ füllt das aus; = 2.x-Schlüsseldatei)
     Ein datei:-Wert ist nur so geheim wie die Datei: der Hash eines Dokuments, das andere auch haben (Foto aus dem
     Netz, PDF), schützt nicht.
     „Würfeln“ erzeugt einen zufälligen, „Leeren“ entfernt ihn (dann zählt nur Master S3). Daneben steht „gesetzt“
     (verglichen wird alles zusammen über den Fingerabdruck – ab 3.9.7 kein Kurz-Hash mehr, der beim Raten hilft);
     bei einem kaputten hex:/datei:-Wert steht dort „ungültig“.

26. Kalender
   Aktiv = das Datum wird Teil des S1-Schlüssels (inkl. Jahr) und dreht das Digraph-Alphabet. Encodieren und
   Decodieren brauchen dasselbe Datum. Beim Encodieren wird ein leeres Feld mit dem heutigen Datum gefüllt; beim
   Decodieren ist das Datum Pflicht (es wird nie geraten). Formate: YYYY-MM-DD oder DD.MM.YYYY (Uhrzeit wird ignoriert).

27. Technische Referenz
    |  QWERTZ32-Alphabet: qwertzuiopasdfghjklyxcvbnm234567 (5 Bit je Zeichen, Rest-Bits = 0, kein Padding-Zeichen)
    |  S2 = QWERTZ32( Nonce 24 | XChaCha20-Poly1305_k( 04 | Bindung 32 | p | Zufall[p] | UTF-8(S1) , AAD=Kontext ) )
    |       Wurzel_S2 = Argon2id → scrypt → HKDF (Master S2, Salt aus Master S1); Nonce = Zufall 22 | Kennzeichen 2
    |       k = HKDF-SHA-512(Wurzel_S2, Salt=Nonce, Info=Kontext|"msg"), Bindung = HKDF(…|"bindung"); p füllt auf 64 auf
    |  S3 = QWERTZ32( Salt 32 ×3 | Nonce 24 | Tag 32 | C )
    |       Schlüssel = HKDF(Argon2id(320 MiB, t=4, p=4) → scrypt(N=2^17, r=8)) → k_aead, k_shake, k_aes, k_mac
    |       B = "T3" | Länge 4 | S2-Bytes | 00… bis Vielfaches von 256
    |       C = AES-256-CTR_k_aes,IV=Nonce[0:16]( XChaCha20-Poly1305_k_aead( B ⊕ SHAKE256(k_shake|Nonce) ) )
    |       Tag = HMAC-SHA-512(k_mac, Kontext | Salt | Nonce | C)[0:32]
    |  Formaterkennung S3 über die Rohlänge L: (L − 168) mod 256 = 0 → 3.x; (L − 104) → 2.1; (L − 72) → 2.0
    |  Datei (.trpf): "TRPF" | 03 | Stufe | Flags | 00 | Blockgröße u32 | Nonce2 24 | Nonce1 24 [| Salt3 32 | Nonce3 24]
    |       Blöcke: Länge u32 | Chiffrat …, Ende = Länge 0 [| HMAC-SHA-512[0:32] bei Stufe 3]; Block 0 = Metadaten (JSON)
    |       je Block i: S1 (1a–1d auf Bytes, k1 mit Nonce1), dann S2: XChaCha20-Poly1305(k2, Nonce2[0:16] | i),
    |       AAD = SHA-512(Kopf)[0:32] | i | letzter?; in Block 0 vor dem S1-Inhalt die Schlüssel-Bindung (32 Byte)
    |       S3 zusätzlich: ⊕ SHAKE256(k_shake | Nonce3 | i), XChaCha20-Poly1305, AES-256-CTR(IV = SHA-256(Nonce3 | i)[0:16])
    |  Schlüsselbund-WAV (BFSK): ("TRSB" | 01 | Länge 2 | zlib(JSON) | SHA-256[0:8]) × 3
    |  OFDM-WAV: Vorlauf-Ton | Rahmen | Rahmen | … (jeder Rahmen: Präambel 2 × Training | Kopf | Daten | Postambel)
    |       Profile: P0/P1 fs 8000 Hz, N 256; P2 fs 12000 Hz, N 384 → Trägerabstand 31,25 Hz, Schutzintervall 4 ms;
    |       Piloten: jeder 12. Träger (Versatz 3 je Symbol, +2,5 dB, BPSK aus SHAKE256); WAV in jeder Abtastrate
    |       Kopf: 64 Bit = Version 4 | Profil 3 | Modulation 3 | Rate 2 | Typ 3 | Länge 24 | Testindex 9 | CRC-16,
    |             LDPC (256, 64), verwürfelt, BPSK über 2–5 Symbole
    |       Typ: 1 = Stufe-2/3-Rohbytes, 2 = Stufe-1-Text, 3 = Schlüsselbund, 4 = Kanaltest, 5 = Sitzungspaket,
    |            6 = Steuer-/Berichtsrahmen, 7 = Direktverbindung (Kapitel 10)
    |       Daten: Bytes | CRC-32 → LDPC (2304, k), verkürzt → Verschachtelung (SHAKE256-Permutation) → Verwürfelung
    |             → Gray-QAM (BPSK … 1024-QAM, mittlere Energie 1)
    |       LDPC: systematischer IRA-Code, Spaltengewicht 4, ohne 4er-Zyklen; Decoder Sum-Product (Fluten) oder
    |             Layered Sum-Product mit Genau-Nachlauf, bis 60 Iterationen, numpy float32
    |  Sitzungspaket (Typ 5): "TF" | 01 | Inhalt (1 Nachricht S2/3, 2 S1-Text, 3 Bund, 8 Datei) | Sitzung 8 |
    |       Gesamtlänge 4 | K 2 | T 3 | Paketnummer 3 | T Bytes; Paket ≥ K: Σ c_j·Quelle_j über GF(256) (0x11D),
    |       c = SHAKE256("Tropfen/fountain/v1" | Sitzung | Nummer)[0:K]
    |  Steuerrahmen (Typ 6, QPSK 1/2 in P0): "TC" 01 | zlib(JSON): ruf, bericht (Empfehlung + Messzeilen), daten
    |       (Ankündigung: Sitzung, Pakete, Dauer), ok, nachschub (fehlende Pakete)
    |  Kanaltest: 10 Rahmen (P0/P1/P2 × 0/−6/−12 dB + P0/0 dB am Ende), QPSK 1/2 mit bekanntem SHAKE256-Inhalt,
    |       Begrenzung 3,6; Auto-Rate-Probe: P0 0 dB, P0 −12 dB, P1 0 dB, P2 0 dB
    |  Empfehlung: effektive SNR nach MIESM (BICM-Transinformation, Gauß-Hermite) ≥ Schwelle + Abstand + Schwankung
   Alle Krypto-Bausteine stammen aus geprüften Bibliotheken (libsodium, OpenSSL/cryptography, argon2). Die
   mitgelieferte Testsuite prüft sie gegen offizielle Testvektoren (RFC 9106, RFC 7914, SP 800-38A,
   draft-irtf-cfrg-xchacha). Die Kaskade in S3 und der Datei-Container sind eigene Zusammenstellungen bekannter
   Bausteine und wurden nicht unabhängig begutachtet. Das OFDM-Modem ist eine eigene Implementierung nach Lehrbuch
   (WLAN/DVB-Bauweise), geprüft mit simulierten Funkstrecken.

28. Aufbau und Tests
   Tropfen {{VERSION}} ist ein Python-Paket in Schichten (jede benutzt nur die darunter):
    |  tropfen/deps, errors, resources   optionale Pakete, Fehlerarten, Grenzen/Budgets, Abbruch, Fortschritt,
    |                                    höchstens eine speicherharte Ableitung gleichzeitig, Speicherprüfung
    |  tropfen/core/     Krypto          S1, S2, S3, Schlüsselableitung, Datei-Container (.trpf), Direktverbindung
    |  tropfen/legacy/   Altformate      nur lesen: Tropfen 2.0/2.1
    |  tropfen/audio/    Übertragung     BFSK, OFDM, LDPC, Kanaltest, Fountain-Code, Sitzungen, Live-Audio, Auto-Rate,
    |                                    Direktverbindung, Funk-Arten mit 10 Stufen
    |  tropfen/data/     Daten           Schlüsselbund (auch der automatische), Dateitypen, Einstellungen, sicheres
    |                                    Schreiben
    |  tropfen/app/      Anwendung       Aufträge ohne Oberfläche (Encodieren, Decodieren, Funk, Dateien)
    |  tropfen/gui/, tropfen/cli.py      Oberfläche (Hauptfenster mit Live-Leiste) und Kommandozeile
   Grenzen gegen kaputte oder bösartige Eingaben: WAV ≤ 512 MiB, Text ≤ 32 MiB, Rahmen ≤ 512 KiB, Sitzung ≤ 4 MiB und
   512 Pakete, Steuerrahmen ≤ 8 KiB, Datei-Metadaten ≤ 64 KiB, Auto-Suche ≤ 45 s; Dateien laufen im Datenstrom.
   Tests (Ordner tests, siehe LIESMICH.txt dort): Testvektoren, alle Stufen und Altformate, Datei-Container (MKV/AV1,
   Manipulation, große Dateien), Fountain-Code und Sitzungen, OFDM über simulierte Funkstrecken, Live-Funk mit zwei
   simulierten Stationen (Auto-Rate, Nachschub, verlorene Rahmen, Threads), Kommandozeile, Abbruch/Fortschritt,
   Zufallseingaben gegen alle Parser (Fuzzing) und Geschwindigkeitsmessungen.

29. Installation
   • Python 3.9 oder neuer (Windows: python.org, „Add Python to PATH“ ankreuzen).
   • Pakete:  python -m pip install pynacl cryptography argon2-cffi numpy
     PyNaCl (libsodium) ist Pflicht für XChaCha20 (Stufe 2 und 3), „cryptography“ ist Pflicht für AES-256 (Stufe 3).
     argon2-cffi ist optional, wenn „cryptography“ Argon2id mitbringt (ab Version 44 mit OpenSSL ≥ 3.2).
     numpy ist nur für das OFDM-Funkmodem nötig, sounddevice nur für Live-Funk und die Direktverbindung, pyserial nur
     für PTT über RTS/DTR.
   • Oder als Paket aus diesem Ordner:  python -m pip install .[alles]   (danach: „tropfen“ bzw. „tropfen-gui“)
     Varianten: .[ofdm] (numpy), .[live] (numpy + sounddevice), .[ptt] (pyserial).
   • Linux braucht ggf. tkinter:  sudo apt install python3-tk  – und für Live-Funk/Direktverbindung PortAudio:
     sudo apt install libportaudio2
   • Start: Doppelklick auf „Tropfen.pyw“ (der Ordner „tropfen“ muss daneben liegen) oder  python -m tropfen
   Fertige Pakete ohne Python (seit 3.9): Windows-Installer (.msi) und portable .zip (64 und 32 Bit), macOS (.dmg),
   Linux (.AppImage, .tar.gz), Android (.apk) – alle unter github.com/chaosmax4-hash/tropfen/releases, mit
   SHA256SUMS.txt.
   Für Bilder (Fotos als Tarnbild) am PC mit Python zusätzlich: python -m pip install pillow
   Updates – immer aktuell (seit 3.9.4): Tropfen schaut beim Start und danach alle 6 Stunden bei GitHub nach dem
   neuesten Release, lädt es im Hintergrund und prüft es gegen SHA256SUMS.txt. Nur mit passender Prüfsumme wird es
   eingespielt – still und ohne Rückfrage. Auch neue Dateien mit gleicher Versionsnummer kommen von selbst: Tropfen
   vergleicht dafür den Stand (Datum und Uhrzeit, er steht oben im Titel dieser Hilfe).
   Unterschriebene Updates (seit 3.9.7): Prüfsummen im selben Release schützen nicht, wenn jemand das GitHub-Konto
   übernimmt. Darum unterschreibt der Autor die Liste der Pakete auf seinem eigenen PC (UNTERSCHRIFT.txt im Release,
   derselbe Schlüssel wie bei der Android-App). Sobald dein Tropfen einmal eine gültige Unterschrift gesehen hat, spielt es
   nichts mehr von selbst ein, das nicht unterschrieben ist – dann steht unten nur ein Hinweis mit dem Link. So kommt es an:
    |  Windows-Installer (.msi)          beim Beenden still installiert
    |  Windows portabel (.zip)           beim Beenden wird der Programmordner ersetzt (die neue Fassung liegt vorher
    |                                    fertig daneben – es entsteht nie eine Mischung aus alt und neu)
    |  Linux AppImage                    Datei sofort ersetzt, gilt ab dem nächsten Start
    |  Python-Fassung (Tropfen.pyw)      beim Beenden werden Programmdateien ersetzt (eigene Dateien bleiben)
    |  Android                           beim nächsten Start installiert (das erste Mal fragt Android einmal nach)
    |  Discord-Plugin (BetterDiscord)    Datei wird ersetzt, BetterDiscord lädt das Plugin neu
    |  Web-App                           lädt immer die neueste Fassung; neue wird beim Wegschalten aktiv
    |  Browser-Erweiterung               Ordner „Browser-Erweiterung“ wird ersetzt, Chrome/Edge übernimmt ihn beim
    |                                    nächsten Start (Python-Fassung: neben Tropfen.pyw; sonst
    |                                    %LOCALAPPDATA%\Tropfen\Browser-Erweiterung bzw. ~/.local/share/tropfen/…)
    |  Discord im Browser                kommt mit der Browser-Erweiterung
    |  macOS, Vencord                    Hinweis mit Download (diese lassen sich nicht selbst ersetzen)
   Offene Laufwerke werden für ein Update nie getrennt: Solange das Fenster „Laufwerke“ offen ist (es benutzt dasselbe
   Programm), wartet das Update. Öffnet Tropfen deine Laufwerke beim Anmelden von selbst, wird ein geladenes Update beim
   nächsten Anmelden zuerst eingespielt, danach gehen die Laufwerke auf. Auch das Fenster „Laufwerke“ sieht alle 6 Stunden
   nach – für alle, die das Hauptfenster nie öffnen.
   Ausschalten: in der Einstellungsdatei „updates“: „aus“ (nur Hinweis: „hinweis“); im Discord-Plugin unter
   Einstellungen. Git-Arbeitskopien (Ordner mit .git) werden nie überschrieben.

30. Standardwerte
   Master S1: A1B2C3D4 · Master S2: DULLUNGEN · Master S3: DACHADUS · Zusatzschlüssel: ÖLLERS55
   – alle öffentlich bekannt (stehen im Programm), bitte für echte Geheimnisse ersetzen
   („Alles neu erzeugen…“). Kalender aus. Bis Stufe: 3. Audio-Verfahren: BFSK mit sr=48000, bps=1000, f0=750, f1=2500.
   OFDM: Band P0 (Funk 3 kHz), 64-QAM, Coderate 3/4 (9,2 kbit/s), Pegel 0 dB, Vorlauf 0,5 s, Decoder „Genau“,
   Rahmenlänge 12 s, WAV max. 0 (frei), Zusatzpakete 10 %. Kanaltest: Sicherheitsabstand 2 dB (+ gemessene Schwankung).
   Live-Funk: 48000 Hz, PTT VOX, Vor-/Nachlauf 0,15 s, automatisch antworten an, Wartezeit 1 s.
   Direktverbindung: dieselben Geräte wie Live-Funk, längste Sendung 0 (frei), Blöcke ≈ 16 s, Sicherheitsreserve 2–6 dB,
   Empfangsordner Downloads/Tropfen-Empfang; Fenster Live-Funk: Stufen „frei“, Schlüsseltausch aus, Vollduplex aus.
   Live-Leiste: Ein- und Ausgang „Standard“, Sendetaste: nichts schalten, Schlüsseltausch an, Stufen = gewählte
   Tempo je Richtung „Auto“ mit Fehlerschutz 1/2, Halbduplex, Wartezeit 0,6 s. Ton-Datei: Stufe 6, Fehlerschutz 1/2.

TEIL E – WAS IST NEU

31. Neu in 3.9.7 bis 3.9.1
   3.9.7:
   • Laufwerke und Ordner verschlüsseln wie BitLocker: ganze Festplatten, Partitionen, USB-Sticks, Container-Dateien und
     einzelne Ordner (sie bleiben an ihrem Platz). Jeder Sektor geht durch S1, S2 und S3; aufgeschlossen wird nur mit dem
     GANZEN Schlüsselbund. Wiederherstellungsschlüssel mit 512 Zeichen aus allen Tropfen-Alphabeten – oder keiner.
     Vorhandene NTFS-Laufwerke ohne Datenverlust (im Hintergrund, Laufwerk bleibt benutzbar, Pause, sicher bei
     Stromausfall). Über, unter oder zusammen mit BitLocker, ohne fremden Treiber. Einzelheiten in Kapitel 6.
   • Große Laufwerke: Tropfen fragt Windows, was belegt ist, und muss leere Stellen nicht erst retten – eine große, halb
     leere Platte ist so in Stunden statt Tagen verschlüsselt. Vorher steht da, wie lange es dauert. Die Verschlüsselung
     der Laufwerke rechnet jetzt ein Vielfaches schneller (in C, auf mehreren Prozessorkernen; gleiches Verfahren).
     Geprüft mit einer 24-TB-Platte und Tausenden nachgemachten Stromausfällen.
   • Das Umwandeln verträgt jetzt auch eine Festplatte, die nicht mitspielt: Defekte Stellen, Wackelkontakte und verlorene
     Schreibvorgänge halten es nicht auf und verfälschen nichts. „Tropfen entfernen“ geht auch mitten im Verschlüsseln.
   • „Laufwerk wird benutzt“: Tropfen zeigt jetzt auch Programme, die dort nur eine Datei offen haben.
   • Neue Zeile ganz oben: „Laufwerke verschlüsseln…“ und „Explorer / Rechtsklick…“ sind immer sichtbar (das Fenster
     ist länger als der Bildschirm – der Rest kommt mit dem Mausrad; die Bildlaufleiste ist jetzt auch im Dunkel-Modus
     gut zu sehen). A− / A+ stehen jetzt in dieser Zeile.
   • „Explorer / Rechtsklick…“: Dateien und Ordner („Mit Tropfen verschlüsseln“, .trpf) und Laufwerke („Tropfen“,
     .tlw) einzeln an- und abschalten. Beides ist von selbst an. Windows 11: auf Wunsch Tropfen direkt im
     Rechtsklick zeigen (ganzes Menü wie Windows 10 statt „Weitere Optionen anzeigen“), Explorer startet dafür neu.
   • Das echte S1 kommt überall zuerst: Nachrichten, Dateien, Laufwerke, Direktverbindung, Geräte-Sync und Einmal-QR.
   • Sicherheit (nach den Prüfungen durch Grok): Die Direktverbindung erkennt den gemeinsamen Schlüsselbund mit CPace
     (IETF) – über die Luft geht nichts mehr, womit ein Mithörer Passwörter raten könnte. Der Schlüssel von S2 hängt an
     Master S1 und S2, jede Nachricht passt nur zu einem Schlüsselbund. Der Fingerabdruck kommt aus der langsamen
     Ableitung (andere Werte als vorher). Der Geräte-Sync-Tresor ist stärker, der Einmal-QR geht nur noch mit Code.
     Was offen ist, steht ehrlich in Kapitel 23.
   • „Schützen…“: Gespeicherte Schlüsselbunde liegen auf Wunsch verschlüsselt auf dem Gerät – mit dem Benutzerkonto
     (nichts eintippen) oder einem Passwort, dazu ein Wiederherstellungsschlüssel. In App, Handy, Discord-Plugin, Web-App
     und Browser-Erweiterung (Kapitel 7).
   • Discord-Plugin: Ist der Schlüsselbund eines Kanals gelöscht oder gesperrt, wird nichts gesendet. Vorher wurde still
     mit den öffentlichen Standard-Schlüsseln verschlüsselt.
   • Keine verlorenen Daten: gleiche Quell- und Zieldatei wird erkannt, ein veränderter Schlüsselbund wird nur nach
     Rückfrage übernommen, unlesbare Schlüsselbunde bleiben beim Abgleich erhalten, zu große Bilder werden abgelehnt.
   • Rechtsklick und Doppelklick jetzt auch auf Linux (Dolphin, Nemo, Thunar, Dateien/Nautilus, Caja) und macOS (Finder).
   • Laufwerke unter Linux per Klick: Container, einzelne Ordner und USB-Sticks, die unter Windows verschlüsselt wurden. Linux
     fragt einmal nach dem Passwort – keine Befehle mehr abtippen (Kapitel 6).
   • Ordner verschlüsseln, noch sicherer: Bevor Tropfen Originale löscht, liest es alles aus dem verschlüsselten Container
     zurück. Gesperrte Ordner dürfen umbenannt und verschoben werden, auch auf einem USB-Stick an einem anderen PC. Wird
     der Datenträger eines Containers voll, warnt Tropfen rechtzeitig.
   • Oberfläche jetzt auch auf Chinesisch (简体中文) und Japanisch (日本語) – in App, Handy, Discord-Plugin, Web-App und
     Browser-Erweiterung (Kapitel 17).
   • Browser-Erweiterung: läuft nur noch auf Websites, die du erlaubst (Kapitel 16), und warnt, bevor etwas Lesbares in
     einem Website-Feld landet. Nach dem Update auf jeder Website einmal „Auf dieser Website erlauben“ klicken.
   • Nichts friert mehr ein: lange Texte, Regeln in Erweiterungen und das Verstecken im Bild lassen das Fenster frei;
     „Abbrechen“ gibt es jetzt auch in der Web-App und im Plugin.
   • Updates kommen auch bei gleicher Versionsnummer von selbst und sind auf dem PC des Autors unterschrieben: Auch wer
     das GitHub-Konto übernimmt, kann dir nichts unterschieben (Kapitel 29).
   3.9.6:
   • Discord im Browser: Die Browser-Erweiterung bringt Tropfen automatisch auf discord.com – wie das Discord-Plugin
     (Schloss im Chat, automatisch entschlüsseln, Dateien, Panel, Live), ohne BetterDiscord/Vencord. Schlüsselbunde
     gemeinsam mit dem Erweiterungs-Fenster. Das Rechenwerk läuft in der Erweiterung, Discords Sicherheitsregeln bremsen
     es nicht.
   • Die Erweiterung liegt jetzt in einem festen Ordner „Browser-Erweiterung“, den die Tropfen-App bei jeder
     Update-Prüfung auf den neuesten Stand bringt – einmal in Chrome/Edge laden, danach immer aktuell.
   3.9.5:
   • Fenster „Live-Funk“: Besteht eine Direktverbindung, gehen „Nachricht senden“, „Datei senden“, „Qualitätstest“ und
     „Senden abbrechen“ im oberen Teil jetzt über die Verbindung (verschlüsselt, mit Quittung) – vorher kam nur ein
     Hinweis. Ohne Verbindung wie bisher als Live-Funk an alle.
   • Englische Oberfläche: Meldungen im Fenster „Live-Funk“ (Verbindungsaufbau, Schlüsseltausch, Senden, Tempo-Zeile)
     jetzt auch auf Englisch.
   3.9.4:
   • Immer aktuell: Tropfen holt neue Versionen selbst von GitHub – beim Start und alle 6 Stunden, im Hintergrund, nur
     mit passender Prüfsumme. Windows (MSI und portabel), Linux-AppImage, Python-Fassung und Android spielen das Update
     still ein; das Discord-Plugin (BetterDiscord) ersetzt sich selbst; die Web-App lädt immer die neueste Fassung.
     macOS, Vencord und die Browser-Erweiterung zeigen einen Hinweis mit Download. Einzelheiten: Kapitel 29.
   3.9.3:
   • Alle Plattformen haben jetzt alles, was es dort geben kann: Web-App und Browser-Erweiterung mit Live (Chat,
     Dateien, Sprechtaste, quantensicherer Schlüsseltausch) und Hilfe; im Discord-Plugin „Hilfe & Dokumentation“.
     Übersicht „Was gibt es wo?“ in Kapitel 16.
   • Texte überall durchgesehen und erweitert: neue Antworten in Kapitel 19 (Internet nötig? Wo liegen die Schlüssel?
     Schlüsselbund verloren?), Tabellen sauber ausgerichtet, einheitliche Schreibweise. Fehlende englische Übersetzungen
     ergänzt (z. B. die Sprechtaste im Plugin).
   • Live: „■ Stop“ beendet sofort, auch wenn gerade viel gerechnet wird.
   • Android: die APK im Release wird nur noch auf dem eigenen PC gebaut und mit dem Tropfen-Schlüssel signiert –
     Updates installieren sich einfach über die alte App.
   3.9.2:
   • Quantensicherer Schlüsseltausch: die Direktverbindung tauscht Schlüssel jetzt mit X25519 + ML-KEM-1024 (höchste
     NIST-Stufe), wenn beide Seiten 3.9.2 haben – Antwort auf den Aufruf von NSA/CISA vom Dezember 2026. Mit älteren
     Gegenstellen wie bisher ML-KEM-768. Neues Unterkapitel „Quantenrechner und neue Angriffe“ in Kapitel 23.
   • Diese Hilfe ist neu geordnet: fünf Teile (Loslegen · So geht's · Probleme lösen · Sicherheit & Technik · Neues),
     oben „Kapitel“ zum Springen und „Suchen“. Neue Kapitel: Erste Schritte in 5 Minuten, das Hauptfenster von oben nach
     unten, Begriffe, Spiele & Discord, Android, Plugin/Web-App/Erweiterung, Erweiterungen & Sprachen und „Häufige Fragen
     und Probleme lösen“. Die englische Hilfe ist gleich aufgebaut und deutlich ausführlicher.
   • Android: „Kapitel“ springt jetzt wirklich an die Stelle (auch sonst scrollen Textfelder genau dorthin).
   • Web-App und Browser-Erweiterung haben jetzt auch Live (Ton-Verbindung mit Chat, Dateien und Sprechtaste –
     versteht sich mit App und Plugin) und Hilfe; das Discord-Plugin hat „Hilfe & Dokumentation“ im Panel.
     Alle Plattformen zeigen dieselbe Hilfe.
   • Discord-Plugin 1.4.2: im Live-Link-Fenster bleibt die Eingabezeile (Senden, Datei, Sprechen) immer sichtbar.
   • GitHub: Seite mit Bildern aller Plattformen; Prüfsummen der Pakete werden einmal am Ende berechnet.
   3.9.1:
   • Sprechtaste im Live-Funk (Live-Leiste, Fenster Live-Funk, Discord-Plugin): gedrückt halten und sprechen, loslassen
     = die Sprachnachricht geht verschlüsselt raus (verbunden: über die Direktverbindung, sonst Live-Funk an alle).
     Kurz antippen = Aufnahme an, noch einmal antippen = senden (so am Handy). Die Gegenstelle spielt sie sofort ab und
     legt sie im Empfangsordner ab („Sprachnachricht-…wav“, 8 kHz, ≈ 4 KB je Sekunde, höchstens 60 Sekunden).
     Aufgenommen wird vom normalen Mikrofon (nicht vom Funk-Kabel), abgespielt über den normalen Lautsprecher.
   • Fehlerschutz 1/3: noch robuster als 1/2 (braucht ≈ 2 dB weniger Signal, dafür ⅔ des Tempos). Wählbar bei
     „Fehlerschutz“ (Live-Leiste, Fenster Live-Funk, Ton-Datei, Discord-Plugin); „Auto“ nimmt 1/3 von selbst, wenn das
     Signal sehr schwach ist. Ältere Versionen (bis 3.9) können 1/3 nicht empfangen – beide Seiten aktualisieren.
   • Im Bild verstecken: jetzt auch mit Fotos (JPG, WebP …) als Tarnbild; zu kleine Bilder werden automatisch
     vergrößert, sehr große Fotos auf ≈ 3 Megapixel verkleinert (schneller). Im Plugin/in der Web-App erscheint für das
     Tarnbild ein eigener Knopf (vorher öffnete sich die zweite Dateiauswahl manchmal gar nicht).
   • Fenster Live-Funk („Mehr…“): eigenes Eingabefeld „Nachricht:“ (gleicher Text wie das Eingabefeld des Hauptfensters,
     Enter = senden).

32. Neu in 3.9 – Geräte-Sync
   Siehe Kapitel 8 (Geräte-Sync) – Schlüsselbunde auf PC, Handy, im Plugin und in der Web-App gleich halten.

33. Neu in 3.9 – alles Weitere
   • Sprache: oben rechts „Sprache: automatisch“ (wie das System), Deutsch, Englisch oder eine eigene Sprachdatei im
     Ordner „sprachen“ des Einstellungsordners (Vorlage: python tools/i18n_extract.py vorlage). Gilt nach Neustart.
   • ▦ Einmal-QR (bei den gespeicherten Schlüsselbunden): der aktuelle Schlüsselbund als ruhender QR-Code, 5/15/60
     Minuten gültig, je Gerät nur EINMAL annehmbar, immer mit einem 8-stelligen Code (mündlich weitergeben). Die Handy-Kamera öffnet Tropfen Web (der Inhalt geht nie an einen Server); in App/Plugin den Link
     einfügen („Aus Zwischenablage entschlüsseln“ erkennt ihn auch).
   • Im Bild verstecken: Datei mit Stufe 2/3 verschlüsseln und unsichtbar in ein PNG einbauen (niedrigstes Bit von
     Rot/Grün/Blau). Im Chat sieht man nur ein Bild. „Datei entschlüsseln…“ nimmt auch solche Bilder. Nur verlustfreie
     Wege benutzen – ein Dienst, der Bilder neu komprimiert, zerstört das Versteck (die Originaldatei schicken).
   • Entschlüsselte Bilder bekommen eine Vorschau; Ergebnisse lassen sich aus dem Fenster ziehen oder im Ordner zeigen.
   • Einrichtungshilfe (Live-Leiste): „Senden an“ und ein Prüf-Eingang (beim Kabel „CABLE Output“) wählen,
     Schleifentest: 2 Sekunden Prüftöne, Ergebnis mit Pegel, Störabstand, Verzögerung und Tipps. Gleicher Test im
     Discord-Plugin.
   • Direktverbindung: Übertragungen sind fortsetzbar. Bricht die Verbindung ab, bleibt Fertiges im Empfangsordner unter
     „.tropfen-teile“ (auch nach einem Neustart, 30 Tage); beim nächsten Senden derselben Datei geht es dort weiter.
     Nach dem Wiederverbinden sendet Tropfen unfertige Dateien automatisch weiter.
   • Live-Funk an alle (ohne Verbindung): Empfänger antworten versetzt; der Absender sammelt alle Bestätigungen und
     schickt Nachschub, solange einer etwas meldet („3 Empfänger haben bestätigt“).
   • Erweiterungen: JSON-Dateien im Ordner „erweiterungen“ (Knopf „Erweiterungen…“): Textbausteine („:gruss“),
     Ersetzungen vor dem Verschlüsseln / nach dem Entschlüsseln, zusätzliche Sprachen. Bewusst KEIN ausführbarer Code.
     Gleiches Format im Discord-Plugin und in der Web-App (docs/ERWEITERUNGEN.md).
   • Außerdem: Ordner verschlüsseln, Dunkelmodus/Kontrast/Schriftgröße, Drag & Drop, Explorer-Einbindung, Android
     „Teilen → Tropfen“, Installer (MSI, dmg, AppImage), Updates mit Prüfsumme, Web-App und Browser-Erweiterung.

34. Neu in 3.8.6 – gespeicherte Schlüsselbunde
   Siehe Kapitel 7 (Schlüsselbunde, Personen und Einmal-QR).

35. Neu in 3.8.5
   • Keine Funk-Arten mehr („Walkie-Talkie“, „AM/FM“ …): die Verbindung misst alle Bänder und passt sich selbst an.
   • Tempo von Hand: 13 Stufen bis 1024-QAM breit, daneben „Fehlerschutz“ 1/3 (am robustesten, ab 3.9.1) · 1/2
     (Standard) · 2/3 · 3/4 · 5/6 · Auto – je Richtung, live und für Ton-Dateien; bis 29,7 kbit/s.
   • „Als Spiel-Mikrofon…“: installiert auf Wunsch VB-CABLE (vom Hersteller, Signatur geprüft) und stellt „Senden an“
     ein; Linux: virtuelles Mikrofon ohne Treiber – siehe Kapitel 9.
   • Fenster Live-Funk: Geräte = dieselben wie die Live-Leiste; keine Sendetaste mehr; „Invertieren“/„Rückwärts“
     (gelten auch für Rundrufe); Vollduplex gilt sofort während der Verbindung.
   • Kürzere Pausen im abwechselnden Betrieb (Wartezeit 0,6 s, schnellere Antwort und Wiederholung).
   • „Bis Stufe“ steht standardmäßig auf S3 (PC und Handy).

36. Neu in 3.8
   • Tempo je Richtung, auch von Hand (Live-Leiste und Fenster Live-Funk): „Tempo senden“ und „empfangen“ – Auto oder
     eine der 10 Stufen; wirkt sofort. Ton-Dateien: „Tempo“ bietet zusätzlich „Stufe 1“ … „Stufe 10“.
   • Qualitätstest auf Knopfdruck: beide Richtungen werden neu gemessen, auch während einer Datei; wird nie abgelehnt.
     Ohne Verbindung: der Knopf startet Live bei Bedarf, sendet einen Kanaltest, die Gegenstelle (Live an) antwortet
     automatisch, und die Empfehlung wird übernommen – kein WAV-Herunterladen und Abspielen mehr (das geht weiterhin
     unter „Details zeigen“, für Strecken ohne Live).
   • Live-Leiste: „Hören von“ und „Senden an“ getrennt (virtuelles Kabel für Spiele/Discord), „Geräte neu einlesen“
     liest wirklich neu ein; Sendetaste nur noch unter „Mehr…“ (eingeklappt); „Senden“ geht auch ohne Verbindung
     (an alle, die zuhören), Empfangenes wird gleich entschlüsselt.
   • „Übertragung über“ statt „Funkgerät“, neu: „Sprach-Chat (Spiel, Discord …)“; die Auswahl „frei“ im Fenster
     Live-Funk entfällt – es gilt die Wahl im Hauptfenster.
   • Trennen: die Trenn-Sendung wartet auf einen freien Kanal und geht zweimal raus (vorher blieb die Gegenstelle
     manchmal auf „verbunden“ hängen).
   • Ungleiche Strecken (A hört gut, sendet schlecht – B umgekehrt): fehlt eine Quittung, wiederholt der Absender
     zuerst gleich schnell (meist ging nur die Quittung auf dem Rückweg verloren), fragt nach und fordert dabei
     selbst einen Qualitätstest an; die Gegenstelle quittiert dann robuster (BPSK statt QPSK), bis wieder alles
     ankommt. Erst bei weiteren Fehlversuchen wird langsamer gesendet.
   • Beide Seiten brauchen 3.8 für Qualitätstest und Nachfrage (eine 3.7-Gegenstelle verbindet sich weiterhin, kennt
     beides aber nicht).

37. Neu in 3.7
   • Die einfache Ansicht und die Startauswahl sind wieder weg – es gibt eine Ansicht (--einfach/--erweitert werden still
     angenommen).
   • Live-Leiste im Hauptfenster: verbinden, Code bestätigen, senden in höchstens 3 Klicks (Kapitel 9); Empfangenes in
     der Ausgabe; das Fenster Live-Funk ist nur noch „Mehr…“.
   • Ton-Einstellungen vereinfacht: „Funkgerät“ × „Tempo“; die Einzelwerte unter „Details zeigen“.

38. Neu in 3.6
   • Live-Funk und Direktverbindung sind EIN Fenster („Live-Funk…“) mit einer Engine.
   • Direktverbindung 2 (Kapitel 10): Schlüsseltausch beim Verbinden (X25519 + ML-KEM-768, Vergleichscode, der gemeinsame
     Schlüsselbund wird gemerkt), Vollduplex, 10 Stufen je Funk-Art (Walkie-Talkie, FM, AM), Dateien jeder Größe im
     Datenstrom (statt bis 32 MiB), Übertragung abbrechen, eigene Schlüssel je Richtung, Vorwärts-Sicherheit. Nicht
     kompatibel mit der Direktverbindung von 3.5 (beide Seiten brauchen 3.6 – Tropfen sagt es).
   • Ton-Voreinstellungen: je Funk-Art drei feste Stufen für WAV-Dateien.
   • Dateien weit über 5 GB: .trpf im Datenstrom (geprüft mit 5 GiB), live ebenso.
   • Fix: ohne argon2-cffi und ohne aktuelle „cryptography“ startete das Programm gar nicht (Importfehler) – jetzt
     startet es und sagt klar, welches Paket fehlt.

39. Neu in 3.5
   Direktverbindung zweier Programme per Ton (Kapitel 10): nur mit demselben Schlüsselbund, Chat und Dateien in beide
   Richtungen, laufende Anpassung von Band, Modulation, Coderate, Spitzenbegrenzung und Pegel, nur fehlende Teile werden
   wiederholt. Live-Funk und Laden ignorieren Rahmen einer Direktverbindung (statt einer Fehlermeldung). Kommandozeile:
   „entschluesseln“ ohne --stufe probiert die andere Stufe, wenn die vermutete nicht passt. Hilfe: das Inhaltsverzeichnis
   wird nicht mehr teilweise als Überschrift angezeigt.

40. Neu in 3.4
   Paket statt einer Datei (Schichten, Kapitel 28), Kommandozeile, „pip install“; Fortschritt mit Restzeit und
   Abbrechen für alle langen Vorgänge; Dateien jeder Größe verschlüsseln (Video AV1/MKV …) und per Funk senden;
   Sitzungen mit Fountain-Code über viele Rahmen/WAVs, Nachschub; mehrere Aufnahmen auf einmal laden; Live-Funk über
   die Soundkarte mit PTT (VOX, RTS/DTR, Hamlib rigctld), Auto-Rate und automatischer Bestätigung; Zweiwege-Kanaltest
   (Antwort-WAV mit Ergebnis und Gegentest); schnellerer LDPC-Decoder (≈ 1,7× „Genau“, bis ≈ 2,6× „Schnell“); fein
   abgestimmte Spitzenbegrenzung je Modulation und Coderate mit Variante „sauber“ für sehr gute Signale – der Kanaltest
   wählt (in Simulationen nie langsamer als 3.3, teils eine Stufe schneller); Einstellungen werden
   gemerkt (ohne Geheimnisse); Speicherprüfung und nur eine speicherharte Ableitung gleichzeitig.
"""


def _stufen_table() -> str:
    from tropfen.audio.presets import FUNK_ARTEN, FUNK_LEITERN, TEMPO_STUFE, stufe_text
    rows = ["    |  Stufe  " + "".join(f"{FUNK_ARTEN[a]:<38s}" for a in ("walkie", "fm", "am")).rstrip()]
    for i in range(10):
        cells = []
        for a in ("walkie", "fm", "am"):
            mark = next((t[0] for t, n in TEMPO_STUFE[a].items() if n == i + 1), " ")
            cells.append(f"{stufe_text(*FUNK_LEITERN[a][i]).replace(' kbit/s', '')}  {mark}".ljust(38))
        rows.append(f"    |  {i + 1:>4}   " + "".join(cells).rstrip())
    return "\n".join(rows)


HELP_TEXT = (_TEXT.replace("{{VERSION}}", VERSION).replace("{{SNR_TABELLE}}", _snr_table())
             .replace("{{STUFEN_TABELLE}}", _stufen_table())
             .replace("{{CLIP_TABELLE}}", _clip_table()).replace("{{RATE_TABELLE}}", _rate_table()))


_ITEM = re.compile(r"^\s*(?:[•\-–*]\s|\d+[.)]\s|[a-z]\)\s)")


def _is_heading(line: str) -> bool:
    num = line.partition(". ")[0]
    return line.startswith(("TROPFEN", "TEIL ", "PART ")) or (num.isdigit() and line[:1].isdigit())


def reflow(lines):
    """Für schmale Bildschirme (Android): am PC fest umbrochene Zeilen wieder zu Absätzen zusammenfügen.
       Aufzählungen, Überschriften, Tabellen (|) und bewusst kurze Zeilen bleiben, wie sie sind."""
    out = []
    cont = None                                   # Einzug, mit dem Folgezeilen des laufenden Absatzes beginnen
    for line in lines:
        s = line.strip()
        prev = out[-1] if out else ""
        if not s or _is_heading(line) or line.startswith("    |") or "|" in s[:2]:
            out.append(line); cont = None; continue
        ind = len(line) - len(line.lstrip(" "))
        m = _ITEM.match(line)
        joinable = (cont is not None and not m and ind == cont and len(prev) >= 80 and prev.strip()
                    and not (prev.rstrip().endswith((".", ":", "!", "?")) and s[:1].isupper()))
        if joinable:
            out[-1] = prev.rstrip() + " " + s
            continue
        out.append(line)
        cont = len(m.group(0)) if m else ind      # Aufzählung: hängender Einzug hinter dem Zeichen
    return out
