"""Hilfe auf Deutsch und das Gemeinsame aller Sprachen (Englisch: help_en.py, Chinesisch: help_zh.py, Japanisch: help_ja.py).

(3.9.7) Neu geschrieben: alle Sprachen haben dieselben Kapitel mit denselben Nummern – „Hilfe, Kapitel 8“ stimmt überall.
Einzelheiten für Fachleute stehen in docs/TECHNIK.md, ältere Neuerungen in docs/VERLAUF.md.

Form: „TEIL …“ = Teil, „1. …“ am Zeilenanfang = Kapitel, „   • “ = Aufzählung, „    | “ = Tabelle (feste Breite), sonst Absatz (jeder
Absatz steht in EINER Zeile, umbrochen wird erst im Fenster). Das Inhaltsverzeichnis baut fertig() aus den Überschriften."""
import re

from tropfen.version import VERSION

_KAPITEL = re.compile(r"^(\d+)\. ")
_TEIL = re.compile(r"^(TEIL |PART |第.{1,3}部)")
_VERWEIS = re.compile(r"(?:Kapitel|chapter) (\d+)|第 ?(\d+) ?章")
_VORSPANN = re.compile(r"((?:• |\d+\) )?)((?:„[^“]*“|“[^”]*”|「[^」]*」|[^:：?？。•„“「])+(?:[:?](?= |$)|[：？]))")


def fertig(titel: str, inhalt: str, text: str) -> str:
    """Titel, Inhaltsverzeichnis und Text einer Sprache."""
    zeilen = text.strip("\n").split("\n")
    verz = [("   " if _TEIL.match(z) else "      ") + z for z in zeilen if _TEIL.match(z) or _KAPITEL.match(z)]
    return "\n".join([titel.replace("{{VERSION}}", VERSION), "", inhalt, *verz, "", *zeilen]).replace("{{VERSION}}", VERSION) + "\n"


def art(zeile: str) -> str:
    """„h1“ Titel, „part“ Teil, „h2“ Kapitel, „inhalt“ Zeile im Inhaltsverzeichnis, „code“ Befehl, „“ Absatz."""
    if zeile.startswith("TROPFEN"): return "h1"
    if _TEIL.match(zeile): return "part"
    if _KAPITEL.match(zeile): return "h2"
    if zeile.startswith("    |"): return "code"
    kern = zeile.lstrip(" ")
    return "inhalt" if kern != zeile and (_KAPITEL.match(kern) or _TEIL.match(kern)) else ""


def stuecke(zeile: str) -> list:
    """Eine Zeile in Stücke (Text, fett?, Kapitel): der Anfang bis zum Doppelpunkt ist fett, „Kapitel 8“ führt dorthin."""
    kern, aus = zeile.strip(), []
    m = _VORSPANN.match(kern)
    if m and len(m.group(2)) <= 64 and ". " not in m.group(2):
        if m.group(1): aus.append((m.group(1), False, ""))
        aus.append((m.group(2), True, "")); kern = kern[m.end():]
    pos = 0
    for v in _VERWEIS.finditer(kern):
        if v.start() > pos: aus.append((kern[pos:v.start()], False, ""))
        aus.append((v.group(0), False, v.group(1) or v.group(2))); pos = v.end()
    if pos < len(kern): aus.append((kern[pos:], False, ""))
    return aus


HELP_TEXT = fertig("TROPFEN {{VERSION}} – HILFE", "Inhalt – ein Kapitel anklicken oder oben suchen:", r"""
TEIL A – LOSLEGEN

1. Was ist Tropfen?
   Tropfen verschlüsselt Texte, Dateien, Ordner und ganze Laufwerke. Lesen kann sie nur, wer dieselben Schlüssel hat.
   Das Ergebnis verschickst du, wie du willst – als Text (Discord, WhatsApp, Mail, SMS …), als Datei, versteckt in einem Foto, als Ton oder live über Funkgerät, Audiokabel oder Sprach-Chat.
   Tropfen gibt es als:
   • App für Windows, Linux und macOS: alles, was in dieser Hilfe steht.
   • App für Android: dieselbe App auf dem Handy.
   • Discord-Plugin: für BetterDiscord und Vencord.
   • Web-App: chaosmax4-hash.github.io/tropfen, auch ohne Internet.
   • Browser-Erweiterung: für alle Websites, die du erlaubst; auf discord.com startet sie von selbst.
   Alle verstehen sich: Was am PC verschlüsselt wurde, öffnen auch das Handy, das Plugin und der Browser.
   Das Wichtigste in einem Satz: Beide Seiten brauchen denselben Schlüsselbund.
   Tropfen ist kein Messenger und kein Cloud-Dienst. Es schickt deine Texte und Dateien an keinen eigenen Server; verschickt wird über den Weg, den du wählst. Dort kommt nur Verschlüsseltes an: Discord zum Beispiel sieht, wann und wie viel du schickst, aber nicht, was.

2. In fünf Minuten startklar
   1) Schlüsselbund anlegen: Seite „Schlüssel“ → „Neuer Schlüsselbund…“ → einen Namen eingeben, zum Beispiel „Anna“. Tropfen würfelt alle vier Schlüssel und speichert sie.
   2) Weitergeben: „Einmal-QR…“ (das Handy scannt, du sagst den Code am Telefon), „Geräte-Sync…“ (für deine eigenen Geräte) oder „In Datei speichern…“ (zum Beispiel auf einen USB-Stick). Am sichersten ist ein Treffen.
   3) Vergleichen: Der Fingerabdruck auf der Seite „Schlüssel“ ist bei beiden gleich. Lest ihn euch vor.
   4) Schreiben: Seite „Nachricht“ → oben „Anna“ wählen → Text eintippen → „Verschlüsseln“ → „Kopieren“ → verschicken.
   5) Lesen: den empfangenen Code kopieren → „Einfügen und entschlüsseln“. Tropfen findet den passenden Schlüsselbund selbst.
   Solange „Standard (öffentlich bekannt)“ gewählt ist, ist nichts geheim: Diese Schlüssel stehen im Programm, jeder hat sie. Sie sind nur zum Ausprobieren da.

3. Die Seiten der App
   Oben wechselst du zwischen den Seiten. Unten steht immer, was gerade passiert; bei längeren Arbeiten kommen Fortschritt, Restzeit, „Pause“ und „Abbrechen“ dazu.
   • Nachricht: Text verschlüsseln und entschlüsseln. Darunter der Live-Funk: der direkte Draht zur Gegenstelle über Ton.
   • Dateien: Dateien und Ordner verschlüsseln, entschlüsseln und prüfen, in einem Bild verstecken oder als Ton-Datei verschicken.
   • Laufwerke: Festplatten, USB-Sticks, einzelne Ordner oder Container-Dateien verschlüsseln – wie mit BitLocker. Laufwerk-Dateien (.tlw) gehen überall, auch am Handy und im Browser.
   • Schlüssel: Schlüsselbunde anlegen, weitergeben und schützen; dazu der Fingerabdruck und der Kalender.
   • Ton: Tempo und Fehlerschutz für Ton-Dateien, Kanaltest, Einzelwerte für Fachleute.
   • Einstellungen: Sicherheits-Übersicht, Farben, Schriftgröße, Sprache, Updates und Erweiterungen.
   • Hilfe: dieser Text.
   Zu viele Knöpfe? Unter „Einstellungen“ gibt es die einfache Ansicht: nur Nachrichten, Dateien, Laufwerke und Schlüsselbunde. Was du schon benutzt, bleibt sichtbar; „Alle Funktionen zeigen“ steht auf jeder Seite.
   Tastenkürzel am PC (auf dem Mac Befehlstaste statt Strg):
    |  Strg + Eingabe              Nachricht verschlüsseln
    |  Strg + Umschalt + Eingabe   Nachricht entschlüsseln
    |  Strg + Umschalt + V         Einfügen und entschlüsseln
    |  Strg + Umschalt + C         Ergebnis kopieren
    |  Strg + E                    Datei verschlüsseln
    |  Strg + Umschalt + E         Ordner verschlüsseln
    |  Strg + D                    Datei entschlüsseln
    |  Strg + P                    Dateien prüfen
    |  Strg + N                    Neuer Schlüsselbund
    |  Strg + K                    Zur Auswahl des Schlüsselbunds springen
    |  Strg + 1 bis 6              Seite wechseln
    |  Strg + L                    Tropfen sperren
    |  Strg + Umschalt + L         Alle Tropfen-Laufwerke sperren
    |  Strg + Plus, Minus oder 0   Schrift größer, kleiner oder normal
    |  F1                          Hilfe
   Im Browser und im Tropfen-Fenster in Discord gehen Strg + Eingabe und Strg + Umschalt + Eingabe genauso. Alt + 1 bis 9 wechselt dort die Seite, Alt + L sperrt.
   Zwei Tasten kannst du dir für alle Programme einrichten: alles sperren und kopierten Text lesen oder verschlüsseln (Kapitel 17).

4. Wörter kurz erklärt
   • Schlüsselbund: eine Sammlung von vier Schlüsseln (Master S1, Master S2, Master S3 und Zusatzschlüssel). Wer ihn hat, kann alles lesen – wie bei einem Haustürschlüssel.
   • Fingerabdruck: 16 Zeichen, aus dem Schlüsselbund berechnet. Gleicher Fingerabdruck heißt gleiche Schlüssel.
   • S1, S2, S3: die drei Schichten der Verschlüsselung. S1 kommt immer zuerst, dann S2, dann S3 (Kapitel 22).
   • Tropfen-Code: der verschlüsselte Text, Buchstaben und die Ziffern 2 bis 7. Ihn darf jeder sehen.
   • .trpf: eine verschlüsselte Datei. Name, Größe und Datum stecken verschlüsselt mit darin.
   • .tlw: eine Laufwerk-Datei, auch Container-Datei genannt: ein Tresor in einer einzigen Datei, mit Ordnern und Dateien darin (Kapitel 8).
   • Gegenstelle: die Person oder das Gerät, mit dem du verbunden bist.
   • Live-Funk: Tropfen sendet und hört direkt über die Soundkarte.
   • Direktverbindung: eine feste Verbindung zweier Tropfen über Ton, mit Chat, Dateien und Sprachnachrichten.
   • Vergleichscode: 6 Ziffern, die beide Seiten beim ersten Verbinden vorlesen und vergleichen.
   • Unterschrift: zeigt, wer von allen, die denselben Schlüsselbund haben, etwas geschrieben hat (Kapitel 9).
   • Kennung: 24 Zeichen, an denen man eine Unterschrift erkennt.
   • Wiederherstellungsschlüssel: 512 Zeichen für den Notfall, wenn ein Schlüsselbund oder Passwort verloren geht.
   • Notfallkarte: ein Blatt Papier, auf dem ein Schlüssel als QR-Code steht (Kapitel 9).
   • Geheimfach: ein zweites, verstecktes Laufwerk im freien Platz eines anderen (Kapitel 8).

TEIL B – SO GEHT'S

5. Nachrichten verschlüsseln und entschlüsseln
   Verschlüsseln: Schlüsselbund und Schutz wählen, Text eintippen, „Verschlüsseln“. Tropfen entschlüsselt das Ergebnis zur Probe gleich wieder; erst dann steht es unter „Ergebnis“.
   Entschlüsseln: den Code einfügen und „Entschlüsseln“ drücken – oder gleich „Einfügen und entschlüsseln“. Passt der gewählte Schlüsselbund nicht, probiert Tropfen alle gespeicherten und stellt den richtigen ein. Wie stark verschlüsselt wurde, erkennt es von selbst.
   Aus anderen Programmen am PC: Text kopieren, dann deine Taste für kopierten Text drücken (Kapitel 17) oder mit der rechten Maustaste auf das Symbol neben der Uhr klicken → „Kopierten Text lesen oder verschlüsseln…“. Ein kleines Fenster liest einen Tropfen-Code gleich; anderen Text verschlüsselt es und kopiert den Code zum Einfügen. Am Handy macht das eine Kachel (Kapitel 15).
   Unterschrift: Hast du eine angelegt (Kapitel 9), unterschreibt Tropfen jede Nachricht, außer bei S1 allein. Beim Empfänger steht dann unter dem Text, von wem er wirklich ist.
   Schutz – die Wahl gilt nur für Nachrichten; Dateien, Ordner und Laufwerke gehen immer durch S1, S2 und S3:
   • S1 + S2 + S3 – höchste Sicherheit: die richtige Wahl für alles Wichtige. Braucht ein paar Sekunden und rund 450 MB freien Arbeitsspeicher.
   • S1 + S2 – schnell und stark: ebenfalls echte Verschlüsselung.
   • S1 – nur Tarnung: sieht verschlüsselt aus, schützt aber nicht.
   „Verschlüsseln als“: Text ist der Normalfall. „Ton-Datei (WAV)“ macht Töne daraus (Kapitel 14), „Bits (0/1)“ ist für Bastler.
   „Gültig“: Auf Wunsch öffnet Tropfen die Nachricht nur bis zu einem Zeitpunkt, von einer Stunde bis 30 Tagen, oder auf jedem Gerät nur einmal. Das geht ab S1 + S2. Ehrlich: Wer sie gelesen hat, kann sie trotzdem abschreiben oder fotografieren.
   Sehr lange Texte ab 100 000 Zeichen verschlüsselst du besser als Datei: Als Text wird das Ergebnis vier- bis siebenmal so lang. Mehr als 16 Millionen Zeichen gehen nur als Datei.
   „Laden…“ öffnet Textdateien und Ton-Aufnahmen, auch mehrere auf einmal. Einmal-QR-Links und Schlüsselbunde erkennt Tropfen beim Einfügen ebenfalls.

6. Dateien, Ordner und Bilder
   „Datei verschlüsseln…“ nimmt jede Art und Größe. Heraus kommt eine Datei mit der Endung .trpf. Name, Größe, Datum und Art stecken verschlüsselt mit darin; von außen sieht man nur, wie groß sie ungefähr ist. Jede Datei geht durch alle drei Schichten: erst S1, dann S2, dann S3.
   „Ordner verschlüsseln…“ packt einen ganzen Ordner in eine .trpf-Datei; auf Wunsch wird jede Datei einzeln verschlüsselt. Beim Entschlüsseln entsteht der Ordner wieder, mit allen Unterordnern. Im Browser und in Discord bekommst du ihn als ZIP-Datei; in Chrome und Edge geht auch „In einen Ordner auspacken…“. Vorher steht da, wie viele Dateien es sind, wie groß sie zusammen sind und wie lange es ungefähr dauert. Dateien, die gerade ein anderes Programm festhält, nennt Tropfen beim Namen.
   Auch Browser und Discord nehmen Dateien jeder Größe; sie lesen sie Stück für Stück. Für das Ergebnis brauchen sie so viel freien Platz auf der Festplatte.
   „Pause“ hält einen Auftrag an, „Weiter“ macht genau dort weiter. Bricht das Verschlüsseln einer großen Datei ab, auch durch einen Absturz oder Stromausfall, bleibt der Anfang liegen: Verschlüssele dieselbe Datei noch einmal an denselben Ort, dann macht die App dort weiter. Browser fangen nach einem Abbruch von vorn an.
   „Datei entschlüsseln…“ prüft erst alles, zuletzt die Prüfsumme des Originals (SHA-256), und legt die Datei dann mit ihrem alten Namen an. Bei einem Fehler entsteht nie eine halbe Datei. Gibt es den Namen schon, bleibt die vorhandene Datei unangetastet.
   „Fehlerschutz“ auf der Seite „Dateien“ legt Zusatzdaten mit in die Datei, wie beim Ton. Geht unterwegs oder auf einem alten USB-Stick etwas kaputt, repariert Tropfen es beim Öffnen von selbst. Voreingestellt ist 5/6: Die Datei wird 20 % größer, und in jedem Abschnitt von knapp 8 MB darf bis zu einem Sechstel zerstört sein. 1/3 macht sie dreimal so groß, dafür dürfen zwei Drittel fehlen. Für das Verstecken im Bild, Ton-Dateien und Dateien im Discord-Chat gilt er nicht.
   „In Teile aufteilen“ macht aus einer großen Datei mehrere kleine, zum Beispiel je 20 MB für Discord oder je 4 GB für alte USB-Sticks. Zum Öffnen wählst du irgendeinen Teil; die anderen müssen im selben Ordner liegen. Im Discord-Chat teilt Tropfen zu große Dateien von selbst auf.
   „Auch für andere…“: Mehrere Personen öffnen dieselbe Datei, jede mit ihrem eigenen Schlüsselbund. Niemand sieht, für wen sie sonst noch ist. Höchstens 128 sind möglich.
   „Gültig“ gibt es auch für Dateien: Danach öffnet Tropfen sie nicht mehr, oder auf jedem Gerät nur einmal. „Notiz dazu“ schickt ein paar Worte mit, der Empfänger liest sie nach dem Öffnen. „Größe verbergen“ füllt die Datei etwas auf, höchstens um 6 %; von außen sieht man dann nur noch ungefähr, wie groß der Inhalt ist.
   „Originale danach löschen“: Nach dem Verschlüsseln vergleicht Tropfen jedes Byte mit dem Original. Nur wenn alles stimmt, wird das Original überschrieben und gelöscht. Auf SSDs und USB-Sticks können trotzdem Reste bleiben. Geht der Schlüsselbund verloren, ist die Datei endgültig weg.
   Schlüsselbund wechseln: „Dateien umschlüsseln…“ und „Ganzen Ordner umschlüsseln…“ stellen fertige .trpf-Dateien auf den Schlüsselbund um, der oben gewählt ist – zum Beispiel, wenn jemand den alten nicht mehr haben soll. Der alte muss dafür noch gespeichert sein. Kopien, die andere schon haben, bleiben mit dem alten lesbar.
   Schneller geht es so:
   • Dateien oder Ordner auf das Fenster ziehen.
   • Windows: Rechtsklick → „Mit Tropfen verschlüsseln“, Doppelklick auf .trpf, „Senden an → Tropfen“. Ein- und ausschalten mit „Rechtsklick einstellen…“.
   • Linux: Doppelklick auf .trpf und Rechtsklick in Dolphin, Nemo und Thunar; in Dateien (GNOME) und Caja unter „Skripte“.
   • macOS: im Finder unter „Schnellaktionen“ oder „Dienste“.
   • Android: in einer anderen App auf „Teilen“ und dann auf „Tropfen“ tippen.
   Im Bild verstecken:
   • „Im Bild verstecken…“ → Datei wählen → ein Foto wählen → speichern. Das Ergebnis ist immer ein PNG-Bild. Zu kleine Fotos werden vergrößert; ein Bild fasst höchstens etwa 14 MB.
   • Öffnen mit „Datei entschlüsseln…“: einfach das Bild wählen.
   • Verschicke das Bild nur auf Wegen, die es nicht verkleinern oder neu speichern. Discord liefert das Original, viele Messenger nicht – dort lieber „als Datei“ senden.
   • Ehrlich: Das Auge sieht nichts. Ein Fachprogramm kann aber merken, dass etwas in dem Bild steckt. Lesen kann es den Inhalt nicht.

7. Dateien prüfen und retten
   „Dateien prüfen…“ auf der Seite „Dateien“ liest .trpf-Dateien ganz durch und probiert alle deine Schlüsselbunde. Verändert wird dabei nichts. Du kannst einzelne Dateien oder einen ganzen Ordner wählen, zum Beispiel deine Sicherungskopie.
   Für jede Datei steht dann da:
   • in Ordnung – vollständig und unverändert, mit dem passenden Schlüsselbund.
   • reparierbar – es gibt kaputte Stellen, aber der Fehlerschutz stellt alles wieder her. „Reparieren…“ schreibt eine heile Kopie, auch ohne Schlüssel.
   • beschädigt oder abgeschnitten – wie viel verloren ist und wie viel noch heil.
   • kein Schlüssel passt – der richtige Schlüsselbund fehlt auf diesem Gerät, oder der Anfang der Datei ist kaputt.
   Ist eine Datei unterschrieben, steht auch dabei, von wem.
   „Retten, was noch heil ist…“ schreibt alles Heile in eine neue Datei. Sie ist so lang wie das Original, aber nicht vollständig: An den kaputten Stellen stehen Nullen. Aus einem Ordner holt Tropfen alle heilen Dateien einzeln heraus.
   Ist nur eine Prüfsumme oder eine Längenangabe kaputt oder hängen am Ende fremde Daten, fehlt vom Inhalt nichts: Retten macht dann wieder eine ganz normale Datei daraus.

8. Laufwerke und Ordner wie mit BitLocker
   Laufwerk-Dateien – überall, auch am Handy, auf dem Mac, im Browser und in Discord:
   • „Neue Laufwerk-Datei…“ legt eine an, „Laufwerk-Datei öffnen…“ zeigt, was darin ist. Du kannst alles ansehen, herausholen, hineinlegen, umbenennen und löschen, ohne Administratorrechte. Geheimfach und Wiederherstellungsschlüssel gehen auch dort.
   • Dieselbe Datei lässt sich am PC als richtiges Laufwerk einbinden und auf dem USB-Stick mitnehmen.
   • Hineinlegen geht mit exFAT und FAT32. Ist darin NTFS oder ext4, kannst du ansehen und herausholen.
   • Im Browser: Chrome und Edge am PC speichern direkt in dieselbe Datei. Andere Browser legen eine neue Fassung in die Downloads.
   • „Sperren und schließen“ räumt auch die Kopien weg, die beim Ansehen entstanden sind.
   USB-Sticks, die am PC ganz verschlüsselt wurden, gehen auch am Handy und auf dem Mac auf: Stick einstecken (am Handy mit USB-C-Stecker oder Adapter), dann Seite „Laufwerke“ → „USB-Stick öffnen…“. Tropfen zeigt, was darauf ist, wie bei einer Laufwerk-Datei. Android und macOS kennen die Verschlüsselung nicht und wollen den Stick vielleicht formatieren: Lehne das immer ab, sonst ist alles darauf gelöscht.
   Laufwerke einbinden – am PC mit Windows und Linux. Handys und macOS erlauben das Programmen nicht. Seite „Laufwerke“ → „Laufwerke öffnen…“ zeigt ein eigenes Fenster; Windows fragt dabei nach Administratorrechten.
   Die Liste zeigt alle Laufwerke des PCs. Klicke auf das richtige und dann auf „… verschlüsseln…“. Tropfen wählt nie selbst eines aus. „Neu verschlüsseln…“ bietet:
   • Laufwerk: Alle Daten bleiben erhalten. Tropfen verschlüsselt im Hintergrund, du kannst dabei weiterarbeiten, anhalten und auch den PC ausschalten.
   • Ordner: Er bleibt an seinem Platz. Entsperrt benutzt du ihn wie immer, gesperrt ist er leer.
   • Container-Datei: eine Datei (.tlw), die sich wie ein USB-Stick benutzen lässt – auch auf C: und auf BitLocker-Laufwerken.
   • Partition oder ganzer Datenträger neu: zum Beispiel ein USB-Stick. Alles darauf wird gelöscht.
   Jeder Sektor geht durch S1 → S2 → S3. Zum Öffnen braucht man den ganzen Schlüsselbund, alle vier Schlüssel. Die öffentlichen Standard-Schlüssel nimmt Tropfen hier nicht an.
   Wie viel? Normal verschlüsselt Tropfen nur, was belegt ist, und alles, was neu dazukommt. „Auch den leeren Platz“ braucht nur, wer dort früher Geheimes gelöscht hat; auf großen Platten dauert das Tage. Beide Zeiten stehen vorher da.
   Dateisystem: Beim neuen Einrichten wählst du es aus. Für Windows ist NTFS am besten; exFAT geht unter Windows und Linux und ist nötig für ein Geheimfach.
   Zusatz-Schichten: Auf Wunsch legt Tropfen beim Einrichten vier weitere Verfahren über S3 (Kapitel 22). Es misst vorher, wie schnell dein PC damit ist. Nachträglich lässt sich das nicht umschalten.
   Zustand der Festplatte: Tropfen fragt sie vorher, wie es ihr geht, und warnt, wenn sie kaputtgeht. Kopiere dann zuerst alles Wichtige auf eine andere.
   „Schonend umwandeln“ lässt anderen Programmen den Vortritt: Der PC bleibt flott, dafür dauert es länger.
   Wiederherstellungsschlüssel: 512 Zeichen aus allen Alphabeten, die Tropfen kennt. Du bestimmst, wohin er kommt: als Datei an einen Ort deiner Wahl, nur auf den Bildschirm, oder gar keiner. Am besten liegt er auf einem USB-Stick, der nicht beim PC ist. Tropfen speichert ihn, bevor es etwas verschlüsselt; geht das nicht, bleibt alles, wie es war. Ohne Schlüsselbund und ohne diesen Schlüssel sind die Daten für immer weg.
   Im Alltag:
   • „Entsperren…“ öffnet das Laufwerk, „Sperren“ schließt es. Auf Wunsch entsperrt sich ein Laufwerk an diesem PC von selbst. Das schützt, wenn die Platte ausgebaut wird – aber nicht vor Programmen, die unter deinem Konto laufen.
   • Lass das Fenster offen, solange etwas entsperrt ist; verkleinert reicht. Beim Schließen und beim Herunterfahren sperrt Tropfen alles ordentlich.
   • „Offene Laufwerke von selbst sperren“ unter der Liste sperrt nach einer Zeit ohne Eingabe, auf Wunsch auch mit dem Bildschirm oder im Schlaf. Laufwerke mit offenen Dateien bleiben offen.
   • „Schlüssel…“ fügt Schlüsselbunde hinzu, entfernt alte und legt einen neuen Wiederherstellungsschlüssel an.
   • „Mehr“ bietet, was man selten braucht: umbenennen, BitLocker darauf einschalten, Tropfen wieder entfernen, den Kopf sichern (die Verwaltungsdaten des Laufwerks) und das Protokoll.
   • Fehlt die Kopf-Sicherung oder passt sie nicht mehr zu den Schlüsseln, erinnert dich Tropfen daran.
   • Im Explorer: Rechtsklick auf ein Laufwerk oder einen Ordner → „Tropfen“. Unter Windows 11 steht es unter „Weitere Optionen anzeigen“; auf Wunsch zeigt Windows das ganze Menü gleich.
   Gut zu wissen:
   • „Wird gerade benutzt“: Tropfen zeigt, welche Programme das Laufwerk offen halten. Schließe sie und versuche es noch einmal. Mit „Trotzdem trennen“ gehen ungespeicherte Änderungen in diesen Programmen verloren.
   • Vor dem Start zeigt Tropfen Buchstabe, Namen, Größe und Seriennummer. Soll etwas gelöscht werden, tippst du den Buchstaben und LÖSCHEN ein. Danach arbeitet es nur mit genau dieser Festplatte, auch wenn Windows die Platten inzwischen anders nummeriert.
   • Hält ein Programm die Platte beim Sperren fest (oft eines, das Festplatten überwacht), ist das Laufwerk trotzdem sofort zu. Tropfen läuft dann kurz weiter, bis Windows die Platte loslässt.
   • Beim Verschlüsseln eines Ordners werden die Originale erst gelöscht, wenn jede Datei verglichen ist. Der gesperrte Ordner darf umbenannt und verschoben werden, auch auf einen USB-Stick.
   • Schlechte Stellen auf der Platte und Stromausfälle übersteht die Umwandlung; sie macht dort weiter, wo sie war. Eine Sicherungskopie ist vorher trotzdem Pflicht.
   Geheimfach: Im freien Platz eines Laufwerks kann ein zweites, verstecktes liegen, mit eigenem Schlüsselbund. Beim Entsperren entscheidet der Schlüsselbund, welches aufgeht. Zwingt dich jemand, das Laufwerk zu öffnen, gibst du ihm den für außen. Dass noch mehr darin ist, steht nirgends; dort liegt nur Zufall, wie im übrigen freien Platz auch.
   1) Lege ein Laufwerk mit exFAT an und speichere außen ein paar Dateien, die jeder sehen darf.
   2) „Mehr“ → „Geheimfach anlegen…“: Größe und einen zweiten Schlüsselbund wählen. Tropfen füllt dabei den freien Platz mit Zufall, das dauert.
   3) Zum Wechseln: sperren und mit dem anderen Schlüsselbund entsperren.
   • Speichere außen danach nur noch wenig: Das Laufwerk zeigt den Platz als frei an und überschreibt das Geheimfach, wenn es voll wird. Willst du außen schreiben, hake beim Entsperren „Ein Geheimfach in diesem Laufwerk schützen“ an.
   • Ehrlich: Windows und andere Programme merken sich geöffnete Dateien, auch die aus dem Geheimfach. Wer dein Laufwerk zweimal kopieren kann, sieht, wo sich etwas geändert hat. Und der zweite Schlüsselbund sollte nicht unter einem Namen gespeichert sein, der ihn verrät.
   Zusammen mit BitLocker: Beides geht, eine Container-Datei auf einem BitLocker-Laufwerk oder BitLocker auf dem Tropfen-Laufwerk. Das Windows-Laufwerk C: selbst kann nur BitLocker verschlüsseln.
   Ehrlich zum Tempo: Tropfen rechnet mit drei Schichten und außerhalb des Windows-Kerns. Für USB-Sticks reicht das meist, auf schnellen SSDs ist BitLocker deutlich schneller.
   Linux: Container-Dateien und einzelne Ordner per Klick, ohne Zusatzpakete. Beim Entsperren fragt Linux nach deinem Passwort. USB-Sticks und Laufwerke, die unter Windows verschlüsselt wurden, stehen von selbst in der Liste. Ganze Laufwerke umwandeln geht nur unter Windows.

9. Schlüsselbunde und Einmal-QR
   Lege für jede Person oder Gruppe einen eigenen Schlüsselbund an. Oben auf den Seiten „Nachricht“ und „Schlüssel“ wählst du, welcher gilt.
   • „Neuer Schlüsselbund…“ würfelt alle vier Schlüssel. Gewürfelte Schlüssel sind viel besser als ausgedachte.
   • „Speichern als…“ speichert, was gerade in den Feldern steht. „Löschen…“ entfernt den gewählten.
   • „In Datei speichern…“ und „Aus Datei laden…“: Die Datei ist nicht verschlüsselt. Wer sie hat, kann alles lesen. Bewahre sie auf wie einen Haustürschlüssel und verschicke sie nie offen.
   • Passt die Prüfsumme einer Datei nicht, fragt Tropfen nach, bevor es sie benutzt.
   • „Papierkorb…“: Gelöschte und überschriebene Schlüsselbunde liegen dort noch 30 Tage und lassen sich zurückholen. Jedes Gerät hat seinen eigenen Papierkorb.
   • „Alle anzeigen…“ listet alle auf, mit Fingerabdruck, Alter und Stärke. Nach ein bis zwei Jahren lohnt sich ein neuer; die Sicherheits-Übersicht erinnert dich daran.
   • Öffnet ein Schlüsselbund noch ein Laufwerk, warnt Tropfen, bevor du ihn löschst oder ersetzt.
   • „Dateien dazu suchen…“ zeigt, welche Dateien und Laufwerk-Dateien in einem Ordner zu einem Schlüsselbund gehören. Gut, bevor du einen löschst.
   • Auch mit hundert Schlüsselbunden findet Tropfen den richtigen sofort: Neue Schlüsselbunde hinterlassen ein verschlüsseltes Merkzeichen, das nur erkennt, wer sie hat.
   Einmal-QR:
   • „Einmal-QR…“ zeigt den gewählten Schlüsselbund als QR-Code, gültig 5, 15 oder 60 Minuten.
   • Dazu gehört ein Code mit 12 Zeichen. Sag ihn am Telefon oder persönlich und schicke ihn nie zusammen mit dem QR-Code. Ein abfotografierter QR allein nützt nichts.
   • Das andere Handy scannt mit der Kamera; es öffnet sich Tropfen im Browser. Oder du fügst den Link in Tropfen ein. Jedes Gerät nimmt ihn nur einmal an.
   Vergleicht danach den Fingerabdruck.
   Kalender: Das Datum wirkt als weiteres Geheimnis für S1. Nur wer dasselbe Datum einträgt, kann lesen. Selten nötig.
   Für den Notfall aufteilen:
   • „Aufteilen…“ macht aus einem Schlüsselbund mehrere Teile, zum Beispiel fünf, von denen drei genügen. Gib jeden einer anderen Person oder lege ihn an einen anderen Ort. Wer zu wenige hat, erfährt nichts über den Schlüsselbund.
   • „Aus Teilen zusammensetzen…“ stellt ihn wieder her, sobald genug Teile da sind.
   • „Notfallkarte…“ druckt einen Schlüssel auf Papier: den Wiederherstellungsschlüssel eines Laufwerks, eines Ordners oder deiner Schlüsselbunde, oder die Teile eines aufgeteilten Schlüsselbunds, jeden auf einer eigenen Karte. Nimm dafür den eigenen Drucker, keinen im Büro oder Copyshop.
   • Zum Zurückholen genügt ein Foto oder Scan der Karte: „Aus Foto oder Scan…“ steht überall, wo Tropfen nach dem Schlüssel fragt.
   Unterschrift:
   • Wozu? Wer deinen Schlüsselbund hat, kann lesen und selbst schreiben. Erst die Unterschrift zeigt, wer von euch es war.
   • Anlegen: „Unterschriften…“ → „Unterschrift anlegen“. Ab dann unterschreibt Tropfen Nachrichten und Dateien von selbst; der Haken „Nachrichten und Dateien unterschreiben“ schaltet es aus.
   • Beim ersten Mal kennt der andere deine Unterschrift noch nicht. Er klickt auf „Merken…“, gibt einen Namen ein und vergleicht mit dir die Kennung, am besten am Telefon.
   • Das Geheimnis dazu bleibt bei dir und kommt nur über den Geräte-Sync auf deine anderen Geräte. Wann etwas unterschrieben wurde, sagt der Absender; prüfen kann Tropfen das nicht.

10. Schlüsselbunde auf dem Gerät schützen
   Ohne Schutz liegen deine Schlüsselbunde lesbar auf dem Gerät. „Schützen…“ auf der Seite „Schlüssel“ verschlüsselt sie, erst mit S1, dann mit S2. Zur Wahl stehen:
   • Benutzerkonto: Du musst nichts eintippen. Schützt vor anderen Benutzern und wenn jemand die Platte ausbaut oder den Ordner kopiert.
   • Passwort: einmal bei jedem Start. Der stärkere Schutz: Solange Tropfen nicht entsperrt ist, kommt niemand an die Schlüsselbunde.
   • Sicherheitsschlüssel (am PC, im Browser und in Discord): ein kleiner Schlüssel wie YubiKey oder Nitrokey. Einstecken, PIN eingeben, berühren. Unter Windows geht auch Windows Hello mit Gesicht, Finger oder PIN, wenn der PC es dafür kann.
   • Fingerabdruck oder Gesicht: am Handy ab Android 11; im Browser und im Discord-Plugin, wenn das Gerät es kann. Im Plugin steht der Eintrag bei Windows unter „discord.com“ und gilt nur für Tropfen in Discord.
   • Wiederherstellungsdatei: hilft, wenn du das Passwort vergisst oder das System neu installierst. Lege sie auf einen USB-Stick, nicht neben die Schlüsselbunde.
   Mehrere davon gehen zusammen, jedes öffnet dann für sich allein. Ein Sicherheitsschlüssel oder Finger allein genügt Tropfen nicht: Geht er verloren, kämst du nie mehr heran. Darum gehört immer ein Passwort oder eine Wiederherstellungsdatei dazu.
   Falsches Passwort? Dreimal darfst du dich vertippen. Danach muss man warten, erst 5 Sekunden, dann jedes Mal doppelt so lange, höchstens 15 Minuten. Das gilt auch für Laufwerke.
   Tropfen kann sich auch von selbst sperren: Kapitel 17.
   Ein gesperrter oder gelöschter Schlüsselbund wird nie still durch die öffentlichen Standard-Schlüssel ersetzt. Gegen ein Schadprogramm auf deinem eigenen Gerät hilft keine Verschlüsselung.

11. Geräte-Sync und Geräte koppeln
   Der Geräte-Sync hält deine Schlüsselbunde auf PC, Handy, im Discord-Plugin und im Browser gleich. Alle teilen sich einen verschlüsselten Tresor; am Ablageort sieht man nur verschlüsselte Daten.
   Einrichten: Seite „Schlüssel“ → „Geräte-Sync…“ → Ablageort und Sync-Passwort wählen → „Jetzt abgleichen“.
   Ablageorte:
   • ein Ordner, den dein Cloud-Programm abgleicht (OneDrive, Dropbox, Google Drive …), oder ein USB-Stick – in der App und am PC auch in Chrome, Edge und Opera.
   • am Handy: eine Datei in deiner Cloud-App (Google Drive, OneDrive …) oder ein Ordner, den zum Beispiel Syncthing abgleicht. Nimm dieselbe Datei „tropfen-sync.trps“ wie am PC.
   • ein privater GitHub-Gist oder ein privates GitHub-Repository.
   • ein eigener Server auf deinem PC: „Server auf diesem PC…“ startet ihn mit einem Klick und trägt alles ein. Deine Geräte erreichen ihn, solange Tropfen dort läuft. Zu Hause genügt das WLAN; über http:// kann jemand im selben Netz das Token mitlesen, den Tresor aber nicht öffnen. Für unterwegs lädt Tropfen das freie Programm Caddy dazu, das für https:// sorgt; dafür brauchst du eine eigene Internet-Adresse.
   • ein eigener Server auf dem Handy: „Server auf diesem Handy…“ – im selben WLAN, solange Tropfen dort offen ist.
   • nur als Datei: „Tresor in Datei speichern…“ und „Tresor aus Datei laden…“.
   Weiteres Gerät koppeln: „Weiteres Gerät koppeln (QR)…“ zeigt einen QR-Code mit allen Angaben. Das andere Gerät scannt ihn, du gibst den Code ein, fertig. Token und Passwort musst du dort nicht abtippen. Genau deshalb gilt: Wer QR-Code und Code zusammen hat, kommt an deinen Geräte-Sync. Hat jemand beides gesehen, ändere das Sync-Passwort und erzeuge das Token neu. „GitHub-Token erneuern…“ öffnet dafür die richtige Seite.
   Änderungen und Löschungen wandern mit; je Schlüsselbund gewinnt die jüngste Änderung. Mit „von selbst abgleichen“ geschieht das beim Start und nach jeder Änderung. Hast du denselben auf zwei Geräten geändert, sagt Tropfen es dir; die ältere Fassung liegt noch 30 Tage im Papierkorb.
   Mit wandern auch deine Unterschrift und die Unterschriften, die du dir gemerkt hast.
   „Ältere Fassungen…“ zeigt die letzten fünf Fassungen des Tresors. Hat ein anderes Gerät etwas gelöscht oder überschrieben, holst du es daraus zurück.
   Wähle ein starkes Sync-Passwort: Wer es errät und an den Tresor kommt, hat alle Schlüsselbunde.

12. Live-Funk und Direktverbindung
   Zwei Tropfen verbinden sich über Ton, zum Beispiel mit Funkgeräten, einem Audiokabel, Lautsprecher und Mikrofon oder über einen Sprach-Chat. Danach könnt ihr schreiben, Dateien schicken und Sprachnachrichten aufnehmen, alles verschlüsselt.
   So geht es:
   1) „Hören von“ und „Senden an“ wählen: Soundkarte, Funk-Schnittstelle oder virtuelles Kabel.
   2) Beide drücken „Live verbinden“. Es reicht auch, wenn eine Seite verbindet und die andere Live schon an hat.
   3) Beim ersten Mal erscheint ein Vergleichscode. Lest ihn euch vor. Steht bei beiden dasselbe: „Code stimmt“. Der neue Schlüsselbund wird gespeichert, beim nächsten Mal ist kein Code mehr nötig.
   4) Oben schreiben und „Text senden“. „Datei senden…“ schickt Dateien jeder Größe, „Sprechen (halten)“ eine Sprachnachricht: gedrückt halten, sprechen, loslassen.
   Was ankommt, steht unter „Ergebnis“; Dateien liegen im Empfangsordner.
   Tempo: „Auto“ misst selbst, in beide Richtungen getrennt. Von Hand gibt es 13 Stufen. „Fehlerschutz“ 1/3 ist am robustesten, 5/6 am schnellsten. „Qualitätstest“ misst neu, auch mitten in einer Datei.
   Ohne Verbindung geht „Text senden“ an alle, die mit demselben Schlüsselbund zuhören.
   Bricht die Verbindung ab, macht Tropfen beim nächsten Mal dort weiter, wo es war.
   „Mehr…“ zeigt das große Fenster mit Chat, Verlauf, Empfangsordner und allen Schaltern, zum Beispiel gleichzeitig senden und hören (nur mit getrennten Wegen, etwa zwei Kabeln). Klemmt es, hilft dort „Ton mitschneiden…“: eine WAV-Datei, links das Gehörte, rechts das Gesendete.
   Ehrlich zum Tempo: Über Funkgeräte sind 2 bis 12 kbit/s normal, über Kabel bis knapp 30. Ein Megabyte dauert bei 10 kbit/s etwa 20 Minuten.
   Recht: Im Amateurfunk ist Verschlüsseln verboten. Bei PMR446, Freenet und CB hängt es vom Land ab, ob Datenfunk erlaubt ist.

13. Spiele und Discord: Tropfen als Mikrofon
   Damit ein Spiel oder Discord Tropfen hört, braucht es ein virtuelles Audiokabel.
   1) „Als Spiel-Mikrofon…“ findet VB-CABLE oder installiert es vom Hersteller; die Unterschrift wird geprüft. Unter Linux legt Tropfen ein virtuelles Mikrofon an. Auf dem Mac hilft „BlackHole“.
   2) Im Spiel oder in Discord als Mikrofon „CABLE Output“ wählen.
   3) Dort Rauschunterdrückung, Echo-Unterdrückung, automatische Lautstärke und Sprachaktivierung ausschalten. Sonst wird der Ton zerstört.
   4) „Einrichten und testen…“ spielt zwei Sekunden Prüftöne und sagt, ob sie ankommen.
   5) „Live verbinden“ – die andere Seite auch.
   Zum Hören leitest du den Ton des Spiels auf ein zweites Kabel oder nimmst „Stereomix“. Sprach-Chats sind für Stimmen gebaut: Für Chat und kleine Dateien reicht es meist, der Qualitätstest zeigt es. Am Handy geht das nicht.

14. Ton-Dateien und Kanaltest
   Statt live zu senden, kannst du Töne speichern und selbst abspielen: Seite „Nachricht“ → „Verschlüsseln als: Ton-Datei (WAV)“ → „Verschlüsseln“. Kleine Dateien macht „Als Ton-Datei für Funk…“ auf der Seite „Dateien“ zu Tönen.
   Die Gegenstelle nimmt die Töne als WAV auf (nicht als MP3) und öffnet die Aufnahme mit „Laden…“. Lange Sendungen verteilt Tropfen auf mehrere Dateien; fehlt etwas, schickt „Nachschub-WAV…“ den Rest nach.
   In der Web-App, der Browser-Erweiterung und in Discord steht alles zusammen auf der Seite „Ton“.
   Auf der Seite „Ton“ stellst du Tempo und Fehlerschutz ein. OFDM ist schnell und robust, BFSK einfach und langsam (etwa 1 kbit/s). Beides, die Bits und die Einzelwerte für Fachleute gibt es in der App, im Browser und in Discord.
   Kanaltest – so findest du das richtige Tempo ohne Live-Funk:
   1) „Kanaltest-WAV erzeugen…“ und über die Funkstrecke abspielen, mit genau der Lautstärke, die du später benutzt.
   2) Beim Empfänger als WAV aufnehmen und dort „Kanaltest auswerten…“ drücken.
   3) Die Empfehlung gilt für die Richtung vom Absender zum Empfänger. „Antwort-WAV: Ergebnis + Gegentest…“ bringt sie zurück und testet dabei gleich die andere Richtung.
   Es gehen nur analoge Strecken. Digitalfunk, Telefon, Bluetooth-Headsets und Sprachnachrichten in Messengern zerstören das Signal.

15. Android
   Die App ist dieselbe wie am PC, nur untereinander angeordnet. Einbinden kann Android keine Laufwerke; Laufwerk-Dateien und verschlüsselte USB-Sticks öffnest du in Tropfen selbst (Kapitel 8).
   • Installieren: die APK aufs Handy laden, antippen und „aus dieser Quelle installieren“ erlauben. Sehr alte Handys brauchen die Datei mit „32bit“ im Namen.
   • Updates installieren sich über die alte App. Beim ersten Mal fragt Android einmal nach.
   • Direkt in anderen Apps: Text kopieren, die Leiste von oben herunterziehen und die Kachel „Kopierter Text“ antippen. Einen Tropfen-Code liest sie gleich; anderen Text verschlüsselt sie und kopiert den Code zum Einfügen. Das geht mit jeder App.
   • Noch kürzer in vielen Apps: Text markieren und im Menü darüber „Tropfen“ antippen (oft hinter den drei Punkten). In einem Eingabefeld wird dein Text gleich durch den Code ersetzt. Ab Android 11 zeigen das nur Apps, die es erlauben.
   • „Teilen → Tropfen“ geht aus jeder App, mit Text, Bildern und Dateien.
   • Kacheln hinzufügen: unter „Einstellungen“. Die zweite, „Tropfen sperren“, sperrt alles mit einem Tipp.
   • Für den Live-Funk eignen sich Mikrofon und Lautsprecher, ein Headset mit Kabel oder eine USB-Soundkarte.
   • Die App richtet sich nach dem Nachtmodus des Handys; ändern kannst du das unter „Einstellungen“.

16. Discord-Plugin, Web-App und Browser-Erweiterung
   Discord-Plugin (BetterDiscord oder Vencord):
   • Installieren: BD_INSTALLIEREN.bat oder VENCORD_INSTALLIEREN.bat doppelklicken; auf Mac und Linux die .sh-Dateien.
   • Klick auf das Schloss neben dem Eingabefeld: Ab dann gehen deine Nachrichten in diesem Kanal verschlüsselt raus. Empfangene Nachrichten und .trpf-Anhänge werden automatisch entschlüsselt, nur für dich sichtbar.
   • Hast du aus Versehen etwas offen geschickt, steht darunter „Löschen und verschlüsselt senden“.
   • Unter „Dieser Kanal“ stellst du mit „Gültig“ ein, dass neue Nachrichten von selbst verschwinden oder nur einmal zu öffnen sind.
   • Rechtsklick auf das Schloss öffnet das Fenster mit denselben Seiten wie in der App, dazu „Dieser Kanal“ und „Suchen“.
   • Der Knopf mit den Funkwellen öffnet den Live-Funk über den Sprachkanal.
   • Das Plugin läuft in Discord selbst. Verschickt wird nur der verschlüsselte Text. Technisch könnten Discord oder ein anderes Plugin aber mitlesen, was du im Chat-Feld tippst oder entschlüsselt siehst. Sehr Geheimes schreibst du besser in der Tropfen-App und fügst in Discord nur den Tropfen-Code ein.
   • Discord erlaubt veränderte Programme offiziell nicht.
   Web-App (chaosmax4-hash.github.io/tropfen):
   • An einem fremden PC: „Einstellungen“ → „Nichts speichern…“. Dann liegt alles nur im Arbeitsspeicher dieses Tabs und ist beim Schließen weg.
   • Läuft ganz im Browser, einmal geladen auch ohne Internet. „Zum Startbildschirm hinzufügen“ macht eine App daraus. Unter „Einstellungen“ stehen dort alle Downloads, nach Geräten sortiert.
   Browser-Erweiterung (Chrome, Edge, Firefox):
   • Auf discord.com startet Tropfen von selbst, genau wie das Plugin.
   • Andere Websites erlaubst du einzeln: Website öffnen, auf das Tropfen-Symbol klicken, „Auf dieser Website erlauben“. Dann gibt es dort ein Schloss an den Textfeldern.
   • In Messengern (WhatsApp Web, Telegram Web, Slack, Teams und andere): Ist die Website erlaubt, stehen Tropfen-Nachrichten im Chat von selbst entschlüsselt da. Das Schloss am Eingabefeld öffnet eine eigene Schreibzeile; die Website bekommt nur den Geheimtext. Baut eine Website etwas um, geht das dort vielleicht vorübergehend nicht; das Tropfen-Fenster geht immer.
   • Schreibe Geheimes gleich im Tropfen-Fenster. Was im Feld einer Website steht, kann sie schon beim Tippen mitlesen; Tropfen warnt dann.
   • Alt + Umschalt + K öffnet Tropfen für den markierten Text oder das Feld, in dem du gerade schreibst, auch auf Websites, die du nicht erlaubt hast. Der Rechtsklick → „Mit Tropfen ver-/entschlüsseln“ tut dasselbe.
   • Einsetzen: In der App am PC unter „Einstellungen“ → „Browser-Erweiterung…“ stehen der Ordner und jeder Schritt für Chrome, Edge und Firefox. Die App hält den Ordner aktuell.
   • Ohne die App: die Zip von GitHub entpacken und in Chrome oder Edge unter „Erweiterungen“ den „Entwicklermodus“ einschalten, dann „Entpackte Erweiterung laden“.
   Was gibt es wo?
   • Überall: Nachrichten, Dateien und Ordner jeder Größe, Pause, Aufteilen, Prüfen und Retten, Schlüsselbund wechseln, Verstecken in Bildern, Laufwerk-Dateien mit Geheimfach, Schlüsselbunde, Unterschriften, Einmal-QR, Geräte-Sync, Schutz mit Passwort, Fingerabdruck oder Sicherheitsschlüssel, Sperren mit einer Taste oder Kachel, Protokoll, einfache Ansicht, Live-Funk, Ton-Dateien, BFSK, Bits und Kanaltest.
   • Nur in der App, am PC und am Handy: nach einem Absturz weitermachen, einen eigenen Sync-Server laufen lassen. Benutzen kann man den Server überall.
   • Gleich im Chat lesen und schreiben: in Discord mit dem Plugin, in anderen Messengern mit der Browser-Erweiterung, in jedem Programm am PC mit der Taste für kopierten Text, am Handy mit der Kachel „Kopierter Text“ oder im Menü über markiertem Text.
   • Nur am PC mit Windows oder Linux: Laufwerke einbinden, ganze Ordner sperren. Ganze Festplatten und USB-Sticks umwandeln: nur unter Windows; öffnen lassen sie sich auch unter Linux, am Handy und auf dem Mac. Browser, Handys und macOS erlauben Programmen kein Einbinden.
   • Auf dem iPhone und iPad gibt es die Web-App.

17. Einstellungen, Updates, Sprachen und Erweiterungen
   Sicherheit: Die Übersicht zeigt auf einen Blick, was gut ist und was du noch verbessern kannst, jeweils mit einem Knopf dafür. Sie sagt auch, ob die Festplatte oder der Speicher deines Geräts selbst verschlüsselt ist; ein Browser darf das nicht nachsehen und nennt nur den Ort.
   Schutz beim Benutzen:
   • Zusatz-Schichten: legt vier oder neun weitere Verfahren über S3 (Kapitel 22). Am Anfang ausgeschaltet.
   • Zwischenablage: Klartext und Schlüssel, die du mit einem Knopf kopierst, löscht Tropfen dort nach 40 Sekunden wieder. Die Zeit kannst du ändern. Verschlüsseltes bleibt liegen.
   • Von selbst sperren: nach einer Zeit ohne Eingabe, auf Wunsch auch mit dem Bildschirm oder im Schlaf. Dann sind Texte und Schlüssel verdeckt. „Sperren“ oben rechts sperrt sofort. Richtig sicher ist das erst mit einem Passwort (Kapitel 10).
   • Von überall sperren: Am PC sitzt Tropfen neben der Uhr; Rechtsklick → „Alles sperren“. Dazu kannst du eine Taste wählen, die in jedem Programm gilt. Am Handy ist es eine Kachel, in der Browser-Erweiterung Alt + Umschalt + L in jedem Tab, in Discord Alt + L. Gesperrt werden Tropfen und alle Tropfen-Laufwerke.
   • Kopierter Text: Eine zweite Taste öffnet in jedem Programm ein kleines Fenster, das den gerade kopierten Text liest oder verschlüsselt (Kapitel 5).
   • Weiterlaufen: Auf Wunsch bleibt Tropfen beim Schließen neben der Uhr (auf dem Mac im Dock), damit Geräte-Sync, Sync-Server und Taste weitergehen. Unter Linux muss der Desktop solche Symbole zeigen, bei GNOME mit der Erweiterung „AppIndicator“.
   • Protokoll: Auf Wunsch schreibt Tropfen auf, wann entsperrt, abgeglichen und gelöscht wurde, und auch, welche Dateien du verschlüsselt hast. Von sich aus schreibt es nichts mit. Es liegt verschlüsselt auf dem Gerät und geht nur, wenn deine Schlüsselbunde geschützt sind.
   • Bildschirmfotos (Windows und Android): Die Seite „Schlüssel“ und Fenster mit QR-Codes oder Wiederherstellungsschlüsseln fehlen darauf, auch wenn du deinen Bildschirm teilst.
   Aussehen: hell, dunkel oder wie das System; Schriftgröße, hoher Kontrast und die einfache Ansicht.
   Sprachen: Deutsch, Englisch, Chinesisch und Japanisch. Weitere kann jeder als Datei hinzufügen (docs/ERWEITERUNGEN.md). Nach dem Wechsel startet Tropfen neu.
   Updates: Tropfen sieht beim Start und alle 6 Stunden nach neuen Versionen, lädt sie im Hintergrund und prüft Prüfsumme und Unterschrift. Eingespielt wird beim Beenden, am Handy beim nächsten Start. „Jetzt nach Updates suchen“ prüft sofort. Du kannst auf „nur Bescheid sagen“ oder „aus“ stellen. Offene Laufwerke werden für ein Update nie getrennt.
   Die Unterschrift kommt vom eigenen PC des Autors. Selbst wer das GitHub-Konto übernimmt, kann dir nichts unterschieben. Am Handy prüft zusätzlich Android, dass jedes Update vom selben Autor kommt.
   Erweiterungen: kleine JSON-Dateien ohne Programmcode, zum Beispiel mit Textbausteinen (aus „:gruss“ wird dein Gruß), mit Ersetzungen vor dem Verschlüsseln und nach dem Entschlüsseln oder mit weiteren Sprachen.
   Reisemodus: „Reisemodus…“ legt Einstellungen, Schlüsselbunde und Updates in einen Ordner neben dem Programm, zum Beispiel auf deinem USB-Stick. An einem fremden PC bleibt von Tropfen nichts zurück. Das geht mit den Fassungen zum Mitnehmen (portable Zip, AppImage, Mac-App). Schütze deine Schlüsselbunde vorher mit einem Passwort, falls der Stick verloren geht.
   „Für andere Geräte…“ öffnet die Seite mit allen Downloads: Windows, macOS, Linux, Android, Browser und Discord.

18. Kommandozeile
   Für Skripte geht alles auch ohne Fenster. „tropfen --hilfe“ zeigt alle Befehle, zum Beispiel:
    |  tropfen verschluesseln --text "Hallo" --bund Anna
    |  tropfen entschluesseln --eingabe nachricht.txt --bund Anna
    |  tropfen datei-verschluesseln film.mkv --bund Anna
    |  tropfen datei-entschluesseln film.mkv.trpf --ordner Videos --bund Anna
    |  tropfen datei-verschluesseln film.mkv --bund Anna --auch-fuer Ben --gueltig-bis 7d     # für zwei, eine Woche lang
    |  tropfen datei-verschluesseln film.mkv --bund Anna --zusatzschichten alle     # mit neun Zusatz-Schichten
    |  tropfen pruefen Sicherung      # alle .trpf-Dateien darin prüfen
    |  tropfen reparieren alt.trpf   # heile Kopie aus dem Fehlerschutz, ohne Schlüssel
    |  tropfen retten kaputt.trpf     # retten, was noch heil ist
    |  tropfen umschluesseln Sicherung --bund Neu     # Dateien auf einen neuen Schlüsselbund
    |  tropfen bund-aufteilen --bund Anna --teile 5 --noetig 3     # Schlüsselbund aufteilen
    |  tropfen unterschrift --neu     # eigene Unterschrift anlegen
    |  tropfen papierkorb             # gelöschte Schlüsselbunde
    |  tropfen sicherheit             # Sicherheits-Übersicht
    |  tropfen sync --ordner PFAD     # Geräte-Sync
    |  tropfen sync-server --token GEHEIM     # eigener Server für den Geräte-Sync
    |  tropfen laufwerke              # Fenster „Laufwerke“
    |  tropfen laufwerk-datei liste tresor.tlw --bund Anna      # was in einer Laufwerk-Datei ist
    |  tropfen sperren                # alles sperren, zum Beispiel für ein eigenes Tastenkürzel
   „--bund“ nimmt den Namen eines gespeicherten Schlüsselbunds oder eine Datei. Ohne Schlüssel bricht Tropfen ab; die öffentlichen Standard-Schlüssel gibt es nur mit „--unsicher“. Auch leicht zu erratende Schlüssel nimmt Tropfen zum Verschlüsseln nur damit.
   Schlüssel nie als Parameter tippen: Sie stünden in der Prozessliste und im Verlauf. Es gibt dafür Umgebungsvariablen (TROPFEN_MASTER1 bis TROPFEN_MASTER3, TROPFEN_ZUSATZ) und „--fragen“.
   Sind die gespeicherten Schlüsselbunde mit einem Passwort geschützt, fragt Tropfen danach. In Skripten nimmt es die Umgebungsvariable TROPFEN_TRESOR_PASSWORT.
   Rückgabewert: 0 = in Ordnung, 1 = Fehler, 2 = falscher Aufruf, 130 = abgebrochen.

TEIL C – WENN ETWAS NICHT KLAPPT

19. Häufige Fragen
   Es lässt sich nicht entschlüsseln: Haben beide denselben Schlüsselbund? Vergleicht den Fingerabdruck. Wurde der Code ganz kopiert? Ist der Kalender an, muss das Datum stimmen.
   S3 ist langsam oder meldet zu wenig Speicher: S3 rechnet absichtlich viel und braucht rund 450 MB freien Arbeitsspeicher. Schließe andere Programme. Für Nachrichten geht auch „S1 + S2“.
   Live verbindet sich nicht: Hat die andere Seite Live an? Sind bei „Hören von“ und „Senden an“ die richtigen Geräte gewählt? „Einrichten und testen…“ prüft den Weg. Rauschunterdrückung und automatische Lautstärke müssen aus sein.
   Die Verbindung ist langsam oder bricht ab: Tempo auf „Auto“, „Qualitätstest“ drücken, Fehlerschutz 1/2 oder 1/3 nehmen, Lautstärke prüfen.
   Im Bild wird nichts gefunden: Unterwegs wurde es verkleinert oder neu gespeichert. Lass dir das Original schicken.
   Windows warnt beim Installieren: „Weitere Informationen“ → „Trotzdem ausführen“. Das Paket hat keine gekaufte Unterschrift. Prüfen kannst du es mit SHA256SUMS.txt.
   Android meldet „App nicht installiert“: Die neue APK hat eine andere Unterschrift. Schlüsselbunde in Dateien speichern, alte App deinstallieren, neue installieren.
   Das Discord-Plugin zeigt nichts: Discord neu laden (Strg+R) und das Plugin in den Einstellungen einschalten.
   Brauche ich Internet? Nein. Nur der Geräte-Sync und die Updates benutzen es.
   Wo liegen meine Schlüssel? Nur auf deinem Gerät. Solange „Schützen…“ aus ist, lesbar (Kapitel 10).
   Schlüsselbund verloren: Dann lässt sich nichts mehr entschlüsseln, eine Hintertür gibt es nicht. Bewahre eine Kopie auf einem USB-Stick auf oder nutze den Geräte-Sync.
   Laufwerke:
   • „Wird gerade benutzt“: Programme schließen, die Tropfen anzeigt, und noch einmal versuchen.
   • Windows fragt „Datenträger formatieren?“: immer Nein. Das ist der verschlüsselte Teil.
   • Das Laufwerk ist nach einem Neustart weg: Laufwerke öffnen und entsperren. Eine angefangene Verschlüsselung geht dort weiter.
   • Schlüsselbund verloren: mit dem Wiederherstellungsschlüssel entsperren, dann unter „Schlüssel…“ einen neuen Schlüsselbund hinzufügen und den alten entfernen.
   • „Kopf beschädigt“: Tropfen hat zwei Kopien. Sind beide kaputt, hilft deine Sicherung unter „Mehr → Kopf-Sicherung einspielen…“.
   • Das Geheimfach geht nicht mehr auf: Außen wurde zu viel gespeichert und es dabei überschrieben. Zurückholen lässt es sich dann nicht.
   • „Ordner noch nicht fertig gesperrt“: Eine Datei war offen. Programm schließen, dann „Mehr → Ordner fertig sperren“. Alles ist schon sicher im Container.
   • Die Umwandlung wurde angehalten: Kabel und Strom prüfen, dann „Umwandlung fortsetzen“. Kommt das öfter vor, geht die Platte vielleicht kaputt – sichere zuerst deine Daten.

20. Meldungen und was sie bedeuten
   Bei vielen Fehlern gibt es den Knopf „Hilfe dazu“. Er öffnet gleich das passende Kapitel.
   • „Kein Schlüsselbund passt“ oder „Prüfsumme stimmt nicht“: Schlüsselbund falsch oder Text beschädigt.
   • „Zu viele falsche Versuche“: kurz warten, dann geht es weiter (Kapitel 10).
   • „S1 passt nicht: Kalender …“: Alles andere stimmt, nur das Datum ist anders als beim Verschlüsseln.
   • „Die Länge passt zu keinem S3-Format“: Der Text ist unvollständig oder wurde anders verschlüsselt.
   • „OFDM-Rahmen erkannt, aber nicht lesbar“: Das Signal war zu schwach für dieses Tempo. Robuster einstellen und Pegel prüfen.
   • „Es fehlen noch …“: weitere Aufnahmen laden oder um Nachschub bitten.
   • „Es fehlt: Teil …“: Die Datei ist aufgeteilt. Lege alle Teile in denselben Ordner.
   • „diese Unterschrift kennst du noch nicht“: Der andere hat unterschrieben. Klicke auf „Merken…“ und vergleicht die Kennung.
   • „abgelaufen“ oder „ließ sich nur einmal öffnen“: Der Absender wollte es so. Bitte ihn, es noch einmal zu schicken.
   • „Die Unterschrift stimmt nicht“: Traue dem Inhalt nicht. Jemand hat ihn verändert oder eine fremde Unterschrift übernommen.
   • „Keine Tropfen-Datei“: In dieser Datei steckt nichts von Tropfen, oder ihr Anfang fehlt.
   • „Tropfen darf noch nicht auf deine Dateien zugreifen“ (Handy): „Zugriff erlauben“ antippen.

TEIL D – SICHERHEIT UND TECHNIK

21. Was Tropfen schützt – und was nicht
   Tropfen schützt den Inhalt deiner Nachrichten, Dateien und Laufwerke, wenn du eigene, gewürfelte Schlüssel benutzt. Die Verfahren sind bekannt und bewährt: XChaCha20-Poly1305, AES-256, Argon2id, scrypt, SHA-3.
   Ehrliche Grenzen:
   • Gegen ein Schadprogramm auf deinem Gerät hilft keine Verschlüsselung.
   • Andere sehen, dass du etwas verschickst und wie groß es ungefähr ist – nur nicht, was.
   • S1 allein ist Tarnung. Echten Schutz geben S2 und S3.
   • Gespeicherte Nachrichten: Wer deinen Schlüsselbund später stiehlt, kann auch alte lesen. Lege ab und zu neue Schlüsselbunde an. Die Direktverbindung hat dieses Problem nicht; dort gelten frische Schlüssel für jede Sitzung.
   • Laufwerke: Solange sie entsperrt sind, sehen alle Programme deines PCs den Inhalt, wie bei BitLocker. Gezielte Änderungen an einzelnen Sektoren werden nicht erkannt.
   • Gelöschte Dateien lassen sich manchmal wiederherstellen.
   • Arbeitsspeicher: Solange Tropfen offen ist, stehen Schlüssel und Texte dort. Stürzt es ab, schreibt das System keinen Speicherinhalt auf die Platte. Im Ruhezustand tut Windows das aber immer; dagegen hilft nur Ausschalten oder BitLocker auf C:.
   • Die Verschlüsselung ist gegen amtliche Testwerte und zwischen allen Fassungen geprüft, aber noch nicht von unabhängigen Fachleuten. Tropfen kommt ohne Gewähr (MIT-Lizenz).
   Quantenrechner: Nachrichten, Dateien, Laufwerke und Sync benutzen nur symmetrische Verfahren mit 256-Bit-Schlüsseln; die gelten auch dann als sicher. Der Schlüsseltausch beim Live-Verbinden kombiniert X25519 mit ML-KEM-1024, dem neuen Standard gegen Quantenrechner. Am sichersten bleibt, den Schlüsselbund persönlich zu übergeben.
   Eine Ausnahme ist die Unterschrift: Ein großer Quantenrechner könnte sie eines Tages fälschen, aber nur, wenn er auch deinen Schlüsselbund hat.
   Beachte die Gesetze zu Verschlüsselung in deinem Land.

22. S1, S2 und S3 im Einzelnen
   Verschlüsselt wird immer in dieser Reihenfolge: S1 → S2 → S3.
   • S1: Tropfens eigenes Alphabet. Vier Schritte: Wörterbuch (jeder Buchstabe wird ein Symbol), Vertauschen, Digraphen (jedes Symbol wird ein Buchstabenpaar) und ein Feistel-Netz mit 10 Runden, Spaltentausch und Maske. Auch bei Dateien und Laufwerken arbeitet das echte S1.
   • S2: XChaCha20-Poly1305. Jede Nachricht bekommt einen eigenen Schlüssel, abgeleitet mit Argon2id (125 MiB) und scrypt (128 MiB). Eine Bindung sorgt dafür, dass jede Nachricht nur zu einem einzigen Schlüsselbund passt.
   • S3: SHAKE256, XChaCha20-Poly1305 und AES-256 hintereinander, mit einem viel teureren Schlüssel (Argon2id mit 320 MiB) aus Master S3 und Zusatzschlüssel. Darüber liegt eine Prüfsumme mit HMAC-SHA-512. Selbst wenn eines dieser Verfahren gebrochen würde, schützen die anderen weiter.
   Laufwerke benutzen S1 und zweimal XTS-AES-256 mit getrennten Schlüsseln, mit Zusatz-Schichten dazu Kalyna, Kuznyechik, SM4 und ARIA, ebenfalls als XTS. Der Zusatzschlüssel ist ein Wort, eine beliebige Datei (zum Beispiel ein Foto) oder leer.
   Zusatz-Schichten: Auf Wunsch liegen über S3 noch vier Verfahren: Kalyna (Ukraine), Kuznyechik (Russland), SM4 (China) und ARIA (Südkorea). Oder alle neun: dazu Camellia (Japan), SEED und LEA (Südkorea), Serpent (Europa) und Twofish (USA). Jedes hat einen eigenen Schlüssel. Hätte eines eine Hintertür, schützen die anderen weiter. Ehrlich: Gegen eine Hintertür im Zufallsgenerator, in der Schlüsselableitung oder im Programm selbst helfen sie nicht. Sie gelten für Nachrichten mit S3 und für Dateien; für Laufwerke gibt es die ersten vier. Große Dateien dauern länger: Am PC schafft ein Prozessorkern mit vier rund 50 MB je Sekunde, mit neun rund 25 MB.
   Unterschrift: Ed25519 über den Inhalt, die Zeit und eine Bindung an den Schlüsselbund. Sie steckt verschlüsselt mit in der Nachricht oder Datei; von außen sieht man nicht, ob und von wem unterschrieben wurde.
   Aufteilen eines Schlüsselbunds: das Verfahren von Shamir über GF(2^8), mit einer Prüfsumme in jedem Teil. Weniger Teile als nötig verraten auch rechnerisch nichts.
   Dateien für mehrere: Die Datei bekommt einen eigenen Zufallsschlüssel. Für jeden Empfänger liegt er einmal verpackt darin, verschlüsselt mit dessen Schlüsselbund, S1 → S2 → S3. Freie Plätze sind mit Zufall gefüllt, die Zahl ist auf 4, 8, 16 und so weiter aufgerundet.
   Zeichenvorrat des Wiederherstellungsschlüssels: 639 Zeichen aus lateinischer, griechischer, kyrillischer, arabischer, hebräischer, indischer, chinesischer und japanischer Schrift und Symbolen; das sind rund 4772 Bit.

23. Installation
   Fertige Pakete ohne Python gibt es unter github.com/chaosmax4-hash/tropfen/releases: Windows (.msi oder portable .zip), macOS (.zip), Linux (.AppImage, .deb oder .tar.gz), Android (.apk). SHA256SUMS.txt enthält die Prüfsummen.
   Mit Python 3.9 oder neuer: „python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow“, dann „Tropfen.pyw“ doppelklicken. Linux braucht dazu eventuell „sudo apt install python3-tk libportaudio2“.
   Deine Einstellungen liegen unter Windows in %APPDATA%\Tropfen, unter Linux in ~/.config/tropfen.

24. Für Fachleute
   • Formate Byte für Byte, mit Testwerten: docs/SPEC.md.
   • Funkmodem, Bitraten, nötiger Störabstand, Schlüsselableitung und Aufbau des Programms: docs/TECHNIK.md.
   • Eigene Sprachen und Erweiterungen: docs/ERWEITERUNGEN.md.
   • Standard-Schlüssel, öffentlich bekannt: Master S1 A1B2C3D4, Master S2 DULLUNGEN, Master S3 DACHADUS, Zusatzschlüssel ÖLLERS55.
   • Laufwerk-Selbsttest nur mit Testdateien: tools\laufwerk_selbsttest.bat.

TEIL E – WAS IST NEU

25. Neu in 3.9.7
   • Neue Oberfläche auf allen Geräten: übersichtliche Seiten statt eines langen Fensters, hell und dunkel, scharf auf hochauflösenden Bildschirmen, alle Texte neu geschrieben.
   • Laufwerke, USB-Sticks, einzelne Ordner und Container-Dateien verschlüsseln wie mit BitLocker, auf Windows und Linux. Du wählst das Laufwerk aus einer Liste, verschlüsselt wird der belegte Platz und alles Neue, und du bestimmst, wo der Wiederherstellungsschlüssel liegt.
   • Geheimfach: ein zweites, verstecktes Laufwerk im freien Platz, mit eigenem Schlüsselbund. Dazu Zusatz-Schichten für Laufwerke, schonendes Umwandeln und eine Warnung, wenn die Festplatte kaputtgeht.
   • Verschlüsselte Ordner kommen auch im Browser und in Discord wieder als Ordner heraus.
   • Ton-Dateien und Kanaltest gibt es jetzt auch in der Web-App, der Browser-Erweiterung und in Discord.
   • Dateien prüfen und retten: Tropfen findet beschädigte .trpf-Dateien, nennt den passenden Schlüsselbund und holt heraus, was noch heil ist.
   • Fehlerschutz für Dateien: Kaputte Stellen repariert Tropfen beim Öffnen von selbst, auf alten USB-Sticks wie nach einem abgebrochenen Download.
   • Dateien in Teile aufteilen, zum Beispiel für Discord oder E-Mail. Fertige Dateien auf einen neuen Schlüsselbund umstellen. Originale nach dem Verschlüsseln löschen, aber erst nach einem Vergleich Byte für Byte.
   • Eine Datei für mehrere Personen, jede mit ihrem eigenen Schlüsselbund. Dazu Ablaufdatum, Notiz und verborgene Größe. Nachrichten können von selbst verschwinden oder nur einmal aufgehen.
   • Unterschrift: zeigt, wer von allen mit demselben Schlüsselbund etwas geschrieben hat.
   • Zusatz-Schichten: Auf Wunsch liegen vier oder neun weitere Verfahren aus vielen Ländern über S3.
   • Schlüsselbund auf mehrere Personen aufteilen, zum Beispiel 3 von 5. Gelöschte und überschriebene bleiben 30 Tage im Papierkorb, und vom Geräte-Sync gibt es die letzten fünf Fassungen.
   • Tropfen sperrt sich auf Wunsch von selbst, löscht Geheimes aus der Zwischenablage und zeigt Schlüssel nicht auf Bildschirmfotos.
   • Tastenkürzel für alles Wichtige (Kapitel 3).
   • Browser-Erweiterung: In Messengern wie WhatsApp Web liest und schreibst du gleich im Chat.
   • Sicherheits-Übersicht unter „Einstellungen“ mit einem Knopf für jede Verbesserung.
   • Geräte koppeln per QR-Code, ohne Token und Passwort abzutippen.
   • Beim Entschlüsseln probiert Tropfen alle gespeicherten Schlüsselbunde und erkennt die Stufe von selbst.
   • S1 kommt überall zuerst: bei Nachrichten, Dateien, Laufwerken, Direktverbindung, Geräte-Sync und Einmal-QR. Dateien, Ordner und Laufwerke gehen immer durch alle drei Schichten: S1, S2 und S3.
   • Schlüsselbunde lassen sich auf dem Gerät verschlüsseln, mit Benutzerkonto oder Passwort.
   • Entsperren mit Fingerabdruck, Gesicht, Windows Hello oder einem Sicherheitsschlüssel wie YubiKey.
   • Notfallkarten auf Papier: Ein Foto davon holt den Schlüssel zurück.
   • Laufwerk-Dateien öffnen und bearbeiten geht jetzt auf jedem Gerät: Handy, Mac, Browser und Discord. Dateien dürfen auch dort beliebig groß sein.
   • USB-Sticks, die am PC ganz verschlüsselt wurden, gehen jetzt auch am Handy und auf dem Mac auf.
   • Verschlüsseln und lesen direkt in anderen Programmen: am PC mit einer Taste, am Handy mit der Kachel „Kopierter Text“ oder im Menü über markiertem Text.
   • Von überall sperren: Symbol neben der Uhr, eine Taste, die in jedem Programm gilt, und eine Kachel am Handy.
   • Pause bei langen Aufträgen; in der App geht es sogar nach einem Absturz weiter.
   • Einfache Ansicht für den Anfang. Auf Wunsch ein verschlüsseltes Protokoll mit den zuletzt benutzten Dateien.
   • Nach drei falschen Passwörtern muss man warten. Die Übersicht sagt auch, ob deine Festplatte verschlüsselt ist.
   • Tropfen zeigt, welche Dateien zu einem Schlüsselbund gehören, und findet auch unter hundert Schlüsselbunden sofort den richtigen.
   • Geräte-Sync über Cloud-Ordner auch im Browser, am Handy über eine Datei in der Cloud-App; eigener Sync-Server auch am Handy.
   • Eigener Sync-Server mit einem Klick, auf Wunsch mit https:// für unterwegs.
   • Reisemodus: Tropfen auf dem USB-Stick, ohne Spuren in den Einstellungen des fremden PCs. Im Browser macht „Nichts speichern…“ dasselbe.
   • Chinesisch und Japanisch, auch diese Hilfe.
   • Rechtsklick und Doppelklick auch unter Linux und macOS.
   • Updates sind unterschrieben. „Jetzt nach Updates suchen“ prüft sofort.
   • Die Browser-Erweiterung läuft nur noch auf Websites, die du erlaubst.
   Ältere Neuerungen: docs/VERLAUF.md und die Release-Seite auf GitHub.
""")
