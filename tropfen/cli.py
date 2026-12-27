"""Kommandozeile (ohne Oberfläche) – für Skripte, Tests und Rechner ohne Bildschirm.

   tropfen --hilfe                        Übersicht      tropfen <befehl> --hilfe     Optionen eines Befehls
   Beispiele:
     tropfen verschluesseln --stufe 2 --text "Hallo" --bund schluessel.json
     tropfen verschluesseln --stufe 3 --eingabe brief.txt --format wav --audio ofdm --ausgabe brief.wav
     tropfen entschluesseln --eingabe brief.wav --bund schluessel.json
     tropfen datei-verschluesseln film.mkv --stufe 3 --bund schluessel.json
     tropfen datei-entschluesseln film.mkv.trpf --ordner ~/Videos --bund schluessel.json
     tropfen kanaltest-erzeugen --ausgabe test.wav
     tropfen kanaltest-auswerten aufnahme.wav --antwort antwort.wav --gegentest
     tropfen bund-erzeugen --ausgabe schluessel.json
     tropfen benchmark | tropfen selbsttest
   Ohne --bund bzw. --master… gelten die öffentlich bekannten Standardwerte (Warnung auf stderr).
   Rückgabewert: 0 = OK, 1 = Fehler (Meldung auf stderr), 2 = falscher Aufruf, 130 = abgebrochen (Strg+C)."""
import argparse, json, os, re, sys, threading, time

from tropfen import deps, resources
from tropfen.version import VERSION, stand_text
from tropfen.errors import Cancelled, klartext

DEF_M = {"master1": "A1B2C3D4", "master2": "DULLUNGEN", "master3": "DACHADUS", "zusatz": "ÖLLERS55"}


class _Parser(argparse.ArgumentParser):
    """Deutsch und mit --hilfe statt --help (beides geht)."""

    def __init__(self, *a, **kw):
        kw.setdefault("add_help", False)
        super().__init__(*a, **kw)
        self._positionals.title = "Argumente"; self._optionals.title = "Optionen"
        self.add_argument("-h", "--hilfe", "--help", action="help", help="diese Hilfe zeigen")

    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write(f"{self.prog}: Fehler: {message}\n")
        sys.exit(2)


ENV_MASTER = {"master1": "TROPFEN_MASTER1", "master2": "TROPFEN_MASTER2", "master3": "TROPFEN_MASTER3", "zusatz": "TROPFEN_ZUSATZ"}


def _immer_alle(p):
    """Dateien und Ordner gehen immer durch S1, S2 und S3. --stufe 3 aus älteren Aufrufen bleibt erlaubt, weniger gibt es nicht."""
    class Stufe(argparse.Action):
        def __call__(self, parser, ns, wert, option=None):
            if wert != "3": parser.error("Dateien gehen immer durch S1, S2 und S3 – weniger gibt es nicht.")
    p.add_argument("--stufe", action=Stufe, help=argparse.SUPPRESS)


def _keys(ap):
    # (3.9.7, Grok C-20) --masterN steht in der Prozessliste und im Verlauf der Shell – darum gibt es sichere Wege:
    # Schlüsselbund-Datei, Umgebungsvariablen, die ersten Zeilen von stdin oder eine verdeckte Abfrage. Die öffentlichen
    # Standard-Schlüssel gibt es nur noch ausdrücklich mit --unsicher (vorher still mit einer Warnung).
    g = ap.add_argument_group("Schlüssel", "Sicher: --bund DATEI, die Umgebungsvariablen TROPFEN_MASTER1/2/3 und TROPFEN_ZUSATZ, "
                              "--master-stdin oder --fragen. --master1 … sind für jeden auf dem Rechner in der Prozessliste sichtbar.")
    g.add_argument("--bund", help="Schlüsselbund: Datei (.json oder .wav) oder der Name eines gespeicherten, z. B. Anna")
    g.add_argument("--master1", help="Master S1 (statt Bund; sichtbar in der Prozessliste)")
    g.add_argument("--master2", help="Master S2")
    g.add_argument("--master3", help="Master S3")
    g.add_argument("--zusatz", help="Zusatzschlüssel (Text, hex:…, datei:…)")
    g.add_argument("--master-stdin", action="store_true",
                   help="die ersten Zeilen von stdin sind Master S1, S2, S3 und der Zusatzschlüssel (leer = keiner); der Rest von stdin ist die Eingabe")
    g.add_argument("--fragen", action="store_true", help="fehlende Master verdeckt abfragen (ohne Anzeige, nicht im Verlauf)")
    g.add_argument("--unsicher", action="store_true", help="öffentliche Standard-Schlüssel erlauben bzw. einen Schlüsselbund mit falscher "
                   "Prüfsumme trotzdem nehmen – schützt NICHT (nur zum Ausprobieren)")
    g.add_argument("--kalender", metavar="DATUM", help="Kalender aktiv mit diesem Datum (YYYY-MM-DD oder DD.MM.YYYY)")


def _audio(ap, ofdm=True):
    g = ap.add_argument_group("Audio")
    g.add_argument("--sr", type=int, default=48000, help="Abtastrate (Standard 48000)")
    g.add_argument("--bps", type=int, default=1000, help="BFSK: Bit/s (Standard 1000)")
    g.add_argument("--f0", type=float, default=750.0, help="BFSK: Ton für 0 (Standard 750)")
    g.add_argument("--f1", type=float, default=2500.0, help="BFSK: Ton für 1 (Standard 2500)")
    if ofdm:
        g.add_argument("--profil", type=int, default=0, choices=[0, 1, 2], help="OFDM-Band: 0 = 3 kHz, 1 = schmal, 2 = 5 kHz")
        g.add_argument("--modulation", default="64-QAM", help="BPSK, QPSK, 16-QAM, 64-QAM, 256-QAM, 1024-QAM")
        g.add_argument("--coderate", default="3/4", choices=["1/3", "1/2", "2/3", "3/4", "5/6"])
        g.add_argument("--pegel", type=float, default=0.0, help="Pegel in dB (0 … −40)")
        g.add_argument("--vorlauf", type=float, default=0.5, help="Vorlauf-Ton in s (VOX/Rauschsperre)")
        g.add_argument("--rahmen", type=float, default=12.0, help="Rahmenlänge in s (längere Nachrichten = Sitzung)")
        g.add_argument("--wav-max", type=float, default=0.0, help="längste WAV in s (0 = frei; gegen die Sendezeitbegrenzung)")
        g.add_argument("--zusatzpakete", type=float, default=10.0, help="Zusatzpakete einer Sitzung in %%")
        g.add_argument("--decoder", default="sp", choices=["sp", "layered"], help="sp = genau, layered = schneller")
        g.add_argument("--spitze", default="leistung", choices=["leistung", "sauber"],
                       help="Spitzenbegrenzung: leistung (Standard) oder sauber (sehr gutes Signal; Kanaltest sagt es)")


def _ersetzen(p):
    p.add_argument("--ueberschreiben", action="store_true", help="eine Zieldatei, die es schon gibt, ersetzen (sonst bricht Tropfen ab)")


def _schutz_wahl(p):
    from tropfen.core.fehlerschutz import STUFEN
    p.add_argument("--fehlerschutz", choices=["aus", *(n for n, _m in STUFEN.values())],
                   help="Zusatzdaten, mit denen Tropfen kaputte Stellen repariert: 5/6 = 20 %% größer, 3/4 = 33 %%, 2/3 = 50 %%, 1/2 = doppelt, "
                        "1/3 = dreimal so groß (Standard: wie in der App eingestellt, sonst 5/6)")


def _schutz(a) -> int:
    from tropfen.core.fehlerschutz import STANDARD, STUFEN
    from tropfen.data.config import load_config
    if a.fehlerschutz is None: return load_config().get("datei_schutz", STANDARD)
    return next((s for s, (n, _m) in STUFEN.items() if n == a.fehlerschutz), 0)


def _zusatz_wahl(p, was: str = "Dateien"):
    p.add_argument("--zusatzschichten", choices=["an", "aus"], help=f"vier Zusatz-Schichten über S3 legen (Kalyna, Kuznyechik, SM4, ARIA) – {was} (Standard: wie in der App eingestellt, sonst aus)")


def _zusatz(a) -> int:
    from tropfen.data.config import load_config
    wahl = getattr(a, "zusatzschichten", None)
    return int(wahl == "an" if wahl else load_config().get("zusatz_schichten", False))


def _unterschrift_wahl(p):
    p.add_argument("--unterschreiben", choices=["an", "aus"], help="mit der eigenen Unterschrift (Standard: wie in der App eingestellt; anlegen: „tropfen unterschrift --neu“)")


def _unterschrift(a):
    """Geheimer Teil der eigenen Unterschrift für diesen Auftrag – oder None."""
    from tropfen.data import signaturen
    from tropfen.data.config import load_config
    wahl = getattr(a, "unterschreiben", None)
    if wahl == "aus" or not wahl and (load_config().get("unterschreiben", True) is False or not signaturen.vorhanden()): return None
    try: _tresor_auf(); g = signaturen.geheim()
    except ValueError as e: raise ValueError(f"{klartext(e)} (oder ohne Unterschrift: --unterschreiben aus)") from None
    if g is None and wahl: raise ValueError("Es gibt noch keine Unterschrift – „tropfen unterschrift --neu“ legt eine an.")
    return g


def _unterschrift_sagen(erg):
    """Von wem ist es? Auf stderr, mit dem öffentlichen Teil, damit man eine neue merken kann."""
    if not erg: return
    from tropfen.data import signaturen
    satz, art = signaturen.zeile(erg)
    _say(("Achtung: " if art == "err" else "") + satz)
    if erg["ok"] and art == "warn" and erg["pk"] not in signaturen.laden()["bekannt"]: _say(f"  Merken: tropfen unterschrift --merken {erg['pk']} --name NAME")


def _teile_wahl(p):
    p.add_argument("--teile", type=_mb, metavar="GRÖSSE", help="in Dateien höchstens dieser Größe aufteilen, zum Beispiel 20MB (Discord), 18MB (E-Mail) oder 4GB (FAT32); "
                   "zum Öffnen genügt ein Teil, wenn die anderen daneben liegen")


def _mb(text: str) -> int:
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(kb|mb|gb)?", text.strip().lower())
    if not m: raise argparse.ArgumentTypeError("bitte so angeben: 20MB oder 4GB")
    n = int(float(m[1].replace(",", ".")) * {"kb": 1e3, "mb": 1e6, "gb": 1e9}[m[2] or "mb"])
    if n < 65536: raise argparse.ArgumentTypeError("ein Teil muss mindestens 64 KB groß sein")
    return n


def _loesch_wahl(p):
    p.add_argument("--original-loeschen", action="store_true", help="Original nach dem Verschlüsseln Byte für Byte vergleichen, dann überschreiben und löschen "
                   "(auf SSDs und USB-Sticks können Reste bleiben)")


def _mit_schutz(stufe: int) -> str:
    from tropfen.core.fehlerschutz import STUFEN
    return f", Fehlerschutz {STUFEN[stufe][0]}" if stufe else ""


def build_parser():
    ap = _Parser(prog="tropfen", description=f"Tropfen {VERSION} – Kommandozeile. Ohne Befehl startet die Oberfläche.",
                 formatter_class=argparse.RawDescriptionHelpFormatter,
                 epilog="Befehle mit „tropfen <befehl> --hilfe“ im Detail. Rückgabe: 0 OK, 1 Fehler, 2 Aufruf, 130 Abbruch.")
    ap._positionals.title = "Befehle"; ap._optionals.title = "Optionen"
    ap.add_argument("--version", action="version", version=f"Tropfen {VERSION} (Stand {stand_text()})", help="Versionsnummer zeigen")
    ap.add_argument("--fortschritt", action="store_true", help="Fortschritt und Restzeit auf stderr anzeigen")
    sub = ap.add_subparsers(dest="befehl", metavar="BEFEHL", parser_class=_Parser)

    p = sub.add_parser("verschluesseln", help="Text verschlüsseln")
    p.add_argument("--stufe", type=int, default=3, choices=[1, 2, 3], help="3 = S1 + S2 + S3 (Standard), 2 = S1 + S2, 1 = S1 (nur Tarnung)")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--text", help="Klartext (sonst --eingabe oder stdin)")
    src.add_argument("--eingabe", help="Klartext aus Datei (UTF-8)")
    p.add_argument("--format", default="text", choices=["text", "bin", "wav"], help="Ausgabe: Text/Code, Bits oder WAV")
    p.add_argument("--audio", default="ofdm", choices=["bfsk", "ofdm"], help="WAV-Verfahren (Standard OFDM)")
    p.add_argument("--ausgabe", help="Ausgabedatei (bei WAV Pflicht; sonst stdout)")
    _zusatz_wahl(p, "nur mit Stufe 3"); _unterschrift_wahl(p); _keys(p); _audio(p)

    p = sub.add_parser("entschluesseln", help="Text, Bits oder WAV-Aufnahmen entschlüsseln")
    p.add_argument("--stufe", type=int, default=0, choices=[0, 1, 2, 3], help="0 = automatisch (Standard)")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--text", help="Code/Bits direkt")
    src.add_argument("--eingabe", nargs="+", help="Text-/Bits-Datei oder eine bzw. mehrere WAV-Aufnahmen")
    p.add_argument("--ausgabe", help="Klartext in diese Datei (sonst stdout)")
    p.add_argument("--ordner", help="Zielordner für eine per Funk empfangene Datei (Standard: aktueller Ordner)")
    p.add_argument("--ohne-autokorrektur", action="store_true", help="BFSK: keine Auto-Suche/Bitkorrektur")
    _keys(p); _audio(p)

    p = sub.add_parser("datei-verschluesseln", help="Dateien (jede Art und Größe) als .trpf verschlüsseln")
    p.add_argument("datei", nargs="+", help="eine oder mehrere Dateien"); p.add_argument("--ziel", help="Ausgabedatei (Standard: <datei>.trpf); bei mehreren Dateien ein Ordner")
    _immer_alle(p)
    p.add_argument("--kompression", choices=["auto", "an", "aus"], default="auto", help="nur bei einer einzelnen Datei")
    _ersetzen(p); _schutz_wahl(p); _zusatz_wahl(p); _teile_wahl(p); _unterschrift_wahl(p); _loesch_wahl(p); _keys(p)

    p = sub.add_parser("ordner-verschluesseln", help="(3.9) ganzen Ordner verschlüsseln – als ein Strom (beliebig groß) oder einzeln")
    p.add_argument("ordner"); p.add_argument("--ziel", help="Ausgabe: .trpf (Strom) bzw. Zielordner (--einzeln)")
    p.add_argument("--einzeln", action="store_true", help="jede Datei einzeln als .trpf (gleiche Unterordner)")
    _immer_alle(p)
    _ersetzen(p); _schutz_wahl(p); _zusatz_wahl(p); _teile_wahl(p); _unterschrift_wahl(p); _loesch_wahl(p); _keys(p)

    p = sub.add_parser("umschluesseln", help="(3.9.7) vorhandene .trpf-Dateien auf einen neuen Schlüsselbund umstellen (--bund: der neue; geöffnet werden sie mit "
                                             "den gespeicherten)")
    p.add_argument("datei", nargs="+", help="Dateien oder Ordner (mit allen Unterordnern)"); _zusatz_wahl(p); _keys(p)

    p = sub.add_parser("zusammensetzen", help="(3.9.7) aus den Teilen einer aufgeteilten .trpf wieder eine Datei machen (braucht keinen Schlüssel)")
    p.add_argument("datei", help="irgendein Teil; die anderen liegen daneben"); p.add_argument("--ziel", help="Ausgabedatei"); _ersetzen(p)

    p = sub.add_parser("datei-entschluesseln", help=".trpf entschlüsseln (Originalname wird wiederhergestellt)")
    p.add_argument("datei", nargs="+", help="eine oder mehrere .trpf"); p.add_argument("--ordner", help="Zielordner (Standard: neben der .trpf)")
    p.add_argument("--ziel", help="genauer Zielpfad (statt Originalname; nur bei einer einzelnen Datei)")
    p.add_argument("--nicht-entpacken", action="store_true", help="verschlüsselten Ordner als .tar ausgeben statt auszupacken")
    _ersetzen(p); _keys(p)

    p = sub.add_parser("pruefen", help="(3.9.7) .trpf-Dateien prüfen: heil? welcher Schlüsselbund passt? (ändert nichts)")
    p.add_argument("datei", nargs="+", help="Dateien oder Ordner (mit allen Unterordnern)")
    _keys(p)

    p = sub.add_parser("reparieren", help="(3.9.7) beschädigte .trpf mit Fehlerschutz wieder ganz machen (braucht keinen Schlüssel)")
    p.add_argument("datei"); p.add_argument("--ziel", help="Ausgabedatei (Standard: „<name> (repariert).trpf“ daneben)"); _ersetzen(p)

    p = sub.add_parser("retten", help="(3.9.7) aus einer beschädigten .trpf alles holen, was noch heil ist")
    p.add_argument("datei"); p.add_argument("--ordner", help="Zielordner (Standard: neben der Datei)")
    _keys(p)

    p = sub.add_parser("sicherheit", help="(3.9.7) Übersicht: was an diesem Tropfen sicher ist und was noch offen (ohne --bund: der zuletzt benutzte Schlüsselbund)")
    _keys(p)

    p = sub.add_parser("datei-funk", help="Datei verschlüsseln und als OFDM-WAV(s) für den Funk ausgeben")
    p.add_argument("datei"); p.add_argument("--ausgabe", required=True, help="WAV-Datei (bei mehreren Teilen _1von3 …)")
    _immer_alle(p)
    _zusatz_wahl(p); _unterschrift_wahl(p); _keys(p); _audio(p)

    p = sub.add_parser("kanaltest-erzeugen", help="Kanaltest-WAV erzeugen")
    p.add_argument("--ausgabe", required=True); p.add_argument("--sr", type=int, default=48000)
    p.add_argument("--vorlauf", type=float, default=0.5)

    p = sub.add_parser("kanaltest-auswerten", help="Aufnahme eines Kanaltests auswerten (+ Antwort-WAV)")
    p.add_argument("aufnahme"); p.add_argument("--abstand", type=float, default=2.0, help="Sicherheitsabstand in dB")
    p.add_argument("--antwort", help="Antwort-WAV mit dem Ergebnis für die Gegenstelle schreiben")
    p.add_argument("--gegentest", action="store_true", help="in die Antwort gleich den Gegentest packen")
    p.add_argument("--sr", type=int, default=48000); p.add_argument("--vorlauf", type=float, default=0.5)

    p = sub.add_parser("bund-erzeugen", help="neuen Schlüsselbund mit Zufallsgeheimnissen schreiben")
    p.add_argument("--ausgabe", required=True, help=".json oder .wav (BFSK)")
    p.add_argument("--ueberschreiben", action="store_true")

    p = sub.add_parser("bund-aufteilen", help="(3.9.7) Schlüsselbund auf mehrere Personen aufteilen, zum Beispiel 3 von 5")
    p.add_argument("--teile", type=int, default=5, help="so viele Teile (Standard 5)"); p.add_argument("--noetig", type=int, default=3, help="so viele davon genügen (Standard 3)")
    p.add_argument("--ordner", default=".", help="Zielordner für die Textdateien"); _keys(p)

    p = sub.add_parser("bund-zusammensetzen", help="(3.9.7) Schlüsselbund aus seinen Teilen wiederherstellen")
    p.add_argument("teil", nargs="+", help="Textdateien mit den Teilen")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ausgabe", help="als Schlüsselbund-Datei schreiben (.json, lesbar)"); g.add_argument("--name", help="unter diesem Namen bei den gespeicherten ablegen")
    p.add_argument("--ueberschreiben", action="store_true")

    p = sub.add_parser("unterschrift", help="(3.9.7) eigene Unterschrift und die der anderen (ohne Angabe: auflisten)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--neu", action="store_true", help="eigene Unterschrift anlegen (eine vorhandene nur mit --ueberschreiben)")
    g.add_argument("--loeschen", action="store_true", help="eigene Unterschrift löschen")
    g.add_argument("--merken", metavar="ÖFFENTLICHER_TEIL", help="Unterschrift eines anderen merken (steht beim Entschlüsseln dabei)")
    g.add_argument("--entfernen", metavar="NAME", help="Unterschrift eines anderen vergessen")
    p.add_argument("--name", help="Name dazu"); p.add_argument("--verglichen", action="store_true", help="die Kennung ist verglichen und bei beiden gleich")
    p.add_argument("--ueberschreiben", action="store_true")

    p = sub.add_parser("sync", help="(3.9) gespeicherte Schlüsselbunde mit anderen Geräten abgleichen (verschlüsselter Tresor)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--ordner", help="Cloud-/USB-Ordner für tropfen-sync.trps")
    g.add_argument("--gist", nargs="?", const="", metavar="GIST_ID", help="privater GitHub-Gist (ohne ID: neu anlegen)")
    g.add_argument("--repo", metavar="BESITZER/NAME", help="privates GitHub-Repository")
    g.add_argument("--server", metavar="URL", help="eigener Sync-Server (tools/sync_server.py)")
    g.add_argument("--export", metavar="DATEI", help="Tresor in eine Datei schreiben (Gerät zu Gerät)")
    g.add_argument("--import", dest="import_", metavar="DATEI", help="Tresor aus einer Datei übernehmen")
    g.add_argument("--fassungen", action="store_true", help="(3.9.7) die letzten 5 überschriebenen Tresore auflisten")
    g.add_argument("--fassung", type=int, metavar="NR", help="fehlende und geänderte Schlüsselbunde aus einer dieser Fassungen zurückholen")
    p.add_argument("--token", default=os.environ.get("TROPFEN_SYNC_TOKEN", ""), help="GitHub-/Server-Token (oder $TROPFEN_SYNC_TOKEN)")
    p.add_argument("--passwort", default=os.environ.get("TROPFEN_SYNC_PASSWORT"), help="Sync-Passwort (oder $TROPFEN_SYNC_PASSWORT, sonst Abfrage)")

    p = sub.add_parser("papierkorb", help="(3.9.7) gelöschte und überschriebene Schlüsselbunde (30 Tage): auflisten, zurückholen, endgültig löschen")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--zurueck", type=int, metavar="NR", help="diesen Eintrag zurückholen")
    g.add_argument("--weg", type=int, metavar="NR", help="diesen Eintrag endgültig löschen")
    g.add_argument("--leeren", action="store_true", help="alle endgültig löschen")

    sub.add_parser("benchmark", help="Geschwindigkeit messen (Schlüsselableitung, LDPC, Modem, Fountain)")
    sub.add_parser("selbsttest", help="kurzer Rundweg aller Stufen, Datei-Container und OFDM")
    return ap


# ---------- Hilfen ----------
def _say(*a):
    print(*a, file=sys.stderr, flush=True)


def ausgabe_utf8():
    """Umgeleitet (in eine Datei oder ein anderes Programm) schreibt Tropfen immer UTF-8, wie in seine eigenen Dateien. Windows nähme sonst
       die alte Codepage: Umlaute kommen falsch an, und bei „→“, Chinesisch oder Emojis bricht die Ausgabe ab. Im Fenster der
       Konsole ändert sich nichts."""
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure") and not s.isatty(): s.reconfigure(encoding="utf-8")


def _stdin(zeile: bool = False) -> str:
    """Von stdin lesen: alles oder nur eine Zeile. Umgeleitet sind es fast immer UTF-8-Bytes – Windows nähme sie als alte Codepage, und aus
       „ö“ würde still „Ã¶“, auch in den Schlüsseln von --master-stdin. Ist es kein UTF-8, gilt die Codierung des Systems."""
    s = sys.stdin
    if s is None: raise ValueError("Keine Eingabe – bitte --text oder --eingabe angeben.")
    if s.isatty() or not hasattr(s, "buffer"): return s.readline() if zeile else s.read()
    b = s.buffer.readline() if zeile else s.buffer.read()
    try: t = b.decode("utf-8-sig")
    except UnicodeDecodeError: t = b.decode(s.encoding or "utf-8", s.errors or "strict")
    return t.replace("\r\n", "\n").replace("\r", "\n")


class _Progress:
    """Fortschritt auf stderr (nur mit --fortschritt)."""

    def __init__(self, job, on: bool):
        self.job, self.on, self.stop = job, on, threading.Event()
        self.th = threading.Thread(target=self._run, daemon=True) if on else None

    def __enter__(self):
        if self.th: self.th.start()
        return self

    def __exit__(self, *a):
        self.stop.set()
        if self.th: self.th.join(1); sys.stderr.write("\r" + " " * 100 + "\r")

    def _run(self):
        while not self.stop.wait(0.5):
            f, text, eta, _el = self.job.snapshot()
            sys.stderr.write(f"\r{f * 100:5.1f} %  {text[:60]:60s} {resources.fmt_eta(eta)}"[:120]); sys.stderr.flush()


def _run(args, fn, plan=None):
    job = resources.Job(plan)
    with _Progress(job, args.fortschritt), resources.running(job):
        return fn()


def _tresor_auf():
    """Sind die gespeicherten Schlüsselbunde auf diesem Gerät geschützt: über das Benutzerkonto öffnen, sonst mit $TROPFEN_TRESOR_PASSWORT oder fragen."""
    from tropfen.data import tresor
    if tresor.zustand() != "zu" or tresor.oeffnen_konto(): return
    pw = os.environ.get("TROPFEN_TRESOR_PASSWORT")
    if pw is None and sys.stdin is not None and sys.stdin.isatty():
        import getpass
        pw = getpass.getpass("Passwort für die gespeicherten Schlüsselbunde: ")
    if pw is None: raise ValueError("Die gespeicherten Schlüsselbunde sind geschützt. Das Passwort dafür kommt in $TROPFEN_TRESOR_PASSWORT.")
    if not tresor.oeffnen(pw): raise ValueError("Das Passwort für die gespeicherten Schlüsselbunde stimmt nicht.")


def _gespeichert(name: str):
    """Genauer Name eines gespeicherten Schlüsselbunds (Groß-/Kleinschreibung egal) – oder None."""
    from tropfen.data import kontakte
    _tresor_auf()
    try: return next((n for n, _pw, _p in kontakte.list_all() if n.casefold() == name.casefold()), None)
    except (ValueError, OSError): return None


def _angegeben(a) -> bool:
    """Stehen Schlüssel im Aufruf (--bund, --masterN, --fragen, --master-stdin) oder in der Umgebung?"""
    return bool(a.bund or a.master1 or a.master2 or a.master3 or a.fragen or getattr(a, "stdin_master", None) or os.environ.get(ENV_MASTER["master1"]))


def _alle_bunde(a) -> list:
    """Für „pruefen“ und „retten“: angegebene Schlüssel zuerst, dann alle gespeicherten Schlüsselbunde – [(Name, S1, S2, S3, Zusatz)]."""
    from tropfen.core.keys import parse_extra
    from tropfen.data import kontakte
    aus = []
    try: _tresor_auf()
    except ValueError as e:
        if not (_angegeben(a) or a.unsicher): raise
        _say(f"Hinweis: {e}")
    if _angegeben(a) or a.unsicher:
        k = _secrets(a); aus.append(("angegeben", k["master1"], k["master2"], k["master3"], k["extra3"]))
    for n, _pw, _p in kontakte.list_all():
        try: d, _w = kontakte.load(n)
        except (KeyError, ValueError, OSError): continue
        aus.append((n, d["s1_master"], d["s2_master"], d["s3_master"], parse_extra(d["extra_text"])))
    if not aus: raise ValueError("Kein Schlüsselbund: --bund DATEI angeben (oder in der App einen speichern).")
    return aus


def _secrets(a, zusatz_text: bool = False) -> dict:
    from tropfen.core.keys import parse_extra
    from tropfen.core.s1 import parse_human_date
    m = {"master1": a.master1, "master2": a.master2, "master3": a.master3, "zusatz": a.zusatz}
    for k, v in zip(("master1", "master2", "master3", "zusatz"), getattr(a, "stdin_master", None) or ()):
        if m[k] is None: m[k] = v                            # --master-stdin (vor dem Befehl gelesen, siehe main)
    for k, env in ENV_MASTER.items():
        if m[k] is None and os.environ.get(env): m[k] = os.environ[env]
    cal = (a.kalender is not None, a.kalender or "")
    if a.bund:
        from tropfen.data import kontakte
        from tropfen.data.bundle import bundle_load
        if not os.path.exists(a.bund) and _gespeichert(a.bund): d, warn = kontakte.load(_gespeichert(a.bund))
        elif not os.path.exists(a.bund):
            namen = [n for n, _pw, _p in kontakte.list_all()]
            raise ValueError(f"Den Schlüsselbund „{a.bund}“ gibt es nicht – weder als Datei noch unter den gespeicherten. "
                             + (f"Gespeichert sind: {', '.join(namen)}." if namen else "Gespeichert ist noch keiner."))
        else: d, warn, _how = bundle_load(a.bund, getattr(a, "bps", 1000), getattr(a, "f0", 750.0), getattr(a, "f1", 2500.0))
        if warn and not getattr(a, "unsicher", False):         # (Grok C-30) verändert/beschädigt: nicht still benutzen
            raise ValueError(f"Schlüsselbund: {warn} Nicht benutzt – mit --unsicher trotzdem.".replace("\n", " "))
        if warn: _say(f"Achtung: Schlüsselbund: {warn}".replace("\n", " "))
        for k, b in (("master1", "s1_master"), ("master2", "s2_master"), ("master3", "s3_master"), ("zusatz", "extra_text")):
            if m[k] is None: m[k] = d[b]
        if a.kalender is None and d["calendar"] is not None: cal = d["calendar"]
    if getattr(a, "fragen", False):
        import getpass
        for k, was in (("master1", "Master S1"), ("master2", "Master S2"), ("master3", "Master S3")):
            if m[k] is None: m[k] = getpass.getpass(f"{was}: ") or None
        if m["zusatz"] is None: m["zusatz"] = getpass.getpass("Zusatzschlüssel (leer = keiner): ")
    fehlen = [k for k in ("master1", "master2", "master3") if m[k] is None]
    if fehlen and not getattr(a, "unsicher", False):
        raise ValueError("Schlüssel fehlen (" + ", ".join(fehlen) + "): --bund DATEI, TROPFEN_MASTER1/2/3, --master-stdin oder "
                         "--fragen. Die öffentlichen Standard-Schlüssel nur ausdrücklich mit --unsicher – sie schützen NICHT.")
    used_default = [k for k in m if m[k] is None]
    for k in used_default: m[k] = DEF_M[k]
    if used_default:
        _say("Achtung: Standardwerte (öffentlich bekannt, schützen nicht) für: " + ", ".join(used_default))
    ts = parse_human_date(cal[1]) if cal[0] else None
    if cal[0] and ts is None: raise ValueError("Kalender aktiv, aber ohne Datum.")
    return {"master1": m["master1"], "master2": m["master2"], "master3": m["master3"], "extra3": parse_extra(m["zusatz"]),
            "cal_active": bool(cal[0]), "cal_ts": ts, **({"zusatz": m["zusatz"]} if zusatz_text else {})}


def _ofdm_opts(a) -> dict:
    from tropfen.audio.ofdm import OFDM_MODS, OFDM_MOD_NAMES, OFDM_RATE_NAMES
    names = {v.upper(): k for k, v in OFDM_MOD_NAMES.items()}
    b = names.get(a.modulation.strip().upper())
    if b not in OFDM_MODS: raise ValueError(f"unbekannte Modulation „{a.modulation}“ (BPSK, QPSK, 16-QAM, 64-QAM, 256-QAM, 1024-QAM)")
    return {"pid": a.profil, "b": b, "ri": OFDM_RATE_NAMES.index(a.coderate), "level_db": a.pegel, "lead_s": a.vorlauf,
            "frame_s": a.rahmen, "max_wav_s": a.wav_max, "extra_pct": a.zusatzpakete, "decoder": a.decoder,
            "spitze": a.spitze}


def _write(path: str, data: bytes) -> bool:
    from tropfen.data.fileio import write_private_file
    return write_private_file(path, data)


# ---------- Befehle ----------
def cmd_verschluesseln(a):
    from tropfen.app.jobs import encode_job
    from tropfen.app.ofdm_settings import check_ofdm_settings, ofdm_wav_text
    from tropfen.app.radio import wav_names
    from tropfen.audio.bfsk import check_audio_encodable
    if a.text is not None: raw = a.text
    elif a.eingabe:
        with open(a.eingabe, "r", encoding="utf-8-sig") as f: raw = f.read()
    else: raw = _stdin()
    p = dict(_secrets(a), raw=raw, in_fmt="text", until=a.stufe, inv=False, rev=False, out_fmt=a.format, auto_fix=True,
             sr=a.sr, bps=a.bps, f0=a.f0, f1=a.f1, audio_mode=a.audio, zusatz=_zusatz(a), unterschrift=_unterschrift(a) if a.stufe >= 2 else None)
    if a.format == "wav":
        if not a.ausgabe: raise ValueError("WAV braucht --ausgabe DATEI.wav")
        if a.audio == "ofdm":
            p["ofdm"] = _ofdm_opts(a); check_ofdm_settings(a.sr, p["ofdm"])
        else:
            check_audio_encodable(a.sr, a.bps, a.f0, a.f1)
    from tropfen.app.jobs import text_plan
    res = _run(a, lambda: encode_job(p), text_plan(a.stufe, len(p["raw"]), True))
    for h in ([res["note"]] if res["note"] else []) + res["hinweise"]: _say(f"Hinweis: {h}")
    if a.format == "wav":
        paths = wav_names(a.ausgabe, len(res["wavs"]))
        for path, data in zip(paths, res["wavs"]): _write(path, data)
        _say(f"WAV gespeichert: {', '.join(paths)}" + (f" – {ofdm_wav_text(res['wav_info'])}" if res.get("wav_info") else ""))
        return 0
    out = res["bits"] if a.format == "bin" else res["code"]
    if a.ausgabe: _write(a.ausgabe, out.encode("utf-8")); _say(f"gespeichert: {a.ausgabe}")
    else: print(out)
    return 0


def _decode_text(a, raw: str, until: int, extra=None) -> str:
    from tropfen.app.jobs import decode_auto, decode_job, text_plan
    p = dict(_secrets(a), raw=raw, in_fmt="auto", until=until, inv=False, rev=False, out_fmt="text",
             auto_fix=not a.ohne_autokorrektur, sr=a.sr, bps=a.bps, f0=a.f0, f1=a.f1, audio_mode="bfsk", **(extra or {}))
    job = decode_job if a.stufe else decode_auto           # --stufe 0: passt die vermutete Stufe nicht, die andere probieren
    res = _run(a, lambda: job(p), text_plan(until, len(raw), False))
    _say(f"OK – {res['info']}" + ("  (Altformat 2.x)" if res.get("legacy") else ""))
    _unterschrift_sagen(res["unterschrift"])
    return res["plain"]


def _until_guess(raw: str, given: int) -> int:
    if given: return given
    from tropfen.app.jobs import looks_like_s1_text
    return 1 if looks_like_s1_text(raw) else 2          # Stufe 2 erkennt auch Stufe 3 selbst


def cmd_entschluesseln(a):
    outs = []
    files = a.eingabe or []
    wavs = [f for f in files if f.lower().endswith(".wav")]
    if a.text is not None or (files and not wavs):
        if a.text is not None: raw = a.text
        else:
            if len(files) > 1: raise ValueError("bitte nur EINE Text-/Bits-Datei")
            with open(files[0], "r", encoding="utf-8-sig") as f: raw = f.read()
        outs.append(_decode_text(a, raw, _until_guess(raw, a.stufe)))
    elif wavs:
        if len(wavs) != len(files): raise ValueError("bitte entweder WAV-Aufnahmen oder eine Textdatei")
        outs += _decode_wavs(a, wavs)
    else:
        raw = _stdin()
        outs.append(_decode_text(a, raw, _until_guess(raw, a.stufe)))
    text = "\n".join(outs)
    if a.ausgabe: _write(a.ausgabe, text.encode("utf-8")); _say(f"gespeichert: {a.ausgabe}")
    elif text: print(text)
    return 0


def _decode_wavs(a, wavs):
    from tropfen.app.radio import load_recordings, load_summary, save_received_file
    from tropfen.audio.bfsk import wav_load
    from tropfen.audio.bits import clean_bits
    from tropfen.audio.ofdm import PTYPE_BUNDLE, PTYPE_RAW, PTYPE_TEXT
    from tropfen.audio.session import ITYPE_BUNDLE, ITYPE_FILE, ITYPE_RAW, ITYPE_TEXT, SessionCollector
    from tropfen.core.codec import b32_qwertz_encode
    outs = []
    if deps.HAS_NP:
        res = _run(a, lambda: load_recordings(wavs, SessionCollector(), a.decoder))
        _say(load_summary(res))
        items = [(m["ptype"], m["payload"]) for m in res["messages"]]
        for s in res["sessions"]:
            if s["itype"] == ITYPE_FILE:
                k = _secrets(a)
                info = _run(a, lambda: save_received_file(s["payload"], a.ordner or os.getcwd(), k["master2"],
                                                          k["master3"], k["extra3"], master1=k["master1"]))
                _say(f"Datei empfangen, entschlüsselt und geprüft: {info['path']}")
                continue
            items.append(({ITYPE_RAW: PTYPE_RAW, ITYPE_TEXT: PTYPE_TEXT, ITYPE_BUNDLE: PTYPE_BUNDLE}[s["itype"]], s["payload"]))
        for pt, payload in items:
            if pt == PTYPE_BUNDLE:
                _say("Schlüsselbund-Rahmen gefunden – mit „--bund AUFNAHME.wav“ verwenden."); continue
            if pt == PTYPE_RAW:
                outs.append(_decode_text(a, b32_qwertz_encode(payload), a.stufe or 2))
            else:
                outs.append(_decode_text(a, payload.decode("utf-8"), 1))
        if outs or res["sessions"] or res["tests"] or len(wavs) > 1:
            if res["tests"]: _say("Kanaltest-Aufnahme: mit „tropfen kanaltest-auswerten“ öffnen.")
            if not outs and not res["sessions"] and res["partial"]:
                raise ValueError("Sitzung unvollständig – weitere Aufnahmen oder Nachschub nötig.")
            return outs
        if res["errors"]:
            raise ValueError(f"OFDM-Rahmen erkannt, aber nicht lesbar: {res['errors'][0]}")
    cands, info, rep = wav_load(wavs[0], not a.ohne_autokorrektur, a.bps, a.f0, a.f1)
    _say(f"BFSK: {info}")
    bits = clean_bits(cands[0][1])
    from tropfen.audio.bits import bits_as_text
    guess = a.stufe or (1 if (bits_as_text(bits) and _until_guess(bits_as_text(bits), 0) == 1) else 2)
    outs.append(_decode_text(a, bits, guess, {"wav_cands": cands, "wav_report": rep}))
    return outs


def _nicht_da(ziel: str, a) -> str:
    """Es wird nichts still überschrieben, auch nicht mit --ziel."""
    if os.path.lexists(ziel) and not a.ueberschreiben:
        raise ValueError(f"„{ziel}“ gibt es schon (mit --ueberschreiben ersetzen)")
    return ziel


def _viele(a, r: dict, wort: str) -> int:
    """Ergebnis von app/stapel.py melden: Zielpfade auf stdout, Fehler auf stderr."""
    for _q, z in r["fertig"]: print(z)
    for q, grund in r["fehler"]: _say(f"FEHLER {q}: {grund}")
    if r.get("unterschriften"):
        from tropfen.data import signaturen
        _say(signaturen.zusammen(list(r["unterschriften"].values()), len(r["fertig"]))[0])
    _say(f"{len(r['fertig'])} von {len(a.datei)} Dateien {wort}" + (f", {r['geloescht']} Originale verglichen und gelöscht" if r.get("geloescht") else ""))
    return 1 if r["fehler"] else 0


def cmd_datei_verschluesseln(a):
    from tropfen.core.filecrypt import FILE_EXT, encrypt_file
    from tropfen.data.filetypes import detect_file, human_size
    if len(a.datei) > 1:
        from tropfen.app import stapel
        ziel = a.ziel or "."
        if not os.path.isdir(ziel): raise ValueError(f"„{ziel}“ ist kein Ordner – bei mehreren Dateien muss --ziel ein Ordner sein")
        k = _secrets(a)
        return _viele(a, _run(a, lambda: stapel.verschluesseln(a.datei, ziel, k["master1"], k["master2"], k["master3"], k["extra3"], _schutz(a), _zusatz(a),
                                                               a.original_loeschen, a.teile or 0, _unterschrift(a))), "verschlüsselt (S1 + S2 + S3)")
    a.datei = a.datei[0]
    dst = a.ziel or a.datei + FILE_EXT
    from tropfen.data.fileio import same_file
    if same_file(dst, a.datei): raise ValueError("Ziel und Quelle sind dieselbe Datei")   # vor dem (evtl. fragenden) Schlüssel
    _nicht_da(dst, a)
    k = _secrets(a)
    from tropfen.app.jobs import file_plan
    kind = detect_file(a.datei)
    comp = None if a.kompression == "auto" else (a.kompression == "an")
    t0 = time.monotonic()
    info = _run(a, lambda: encrypt_file(a.datei, dst, k["master1"], k["master2"], k["master3"], k["extra3"], comp, kind, schutz=_schutz(a), zusatz=_zusatz(a),
                                        teile=a.teile or 0, unterschrift=_unterschrift(a)),
                file_plan(3, os.path.getsize(a.datei), "enc", _zusatz(a)))
    dst = info["path"]
    _say(f"verschlüsselt ({STUFE3[info['zusatz']]}): {info['name']} – {info['typ']}, {human_size(info['size'])} → {dst} "
         f"({human_size(info['out_size'])}{', komprimiert' if info['komprimiert'] else ''}{_mit_schutz(info['schutz'])}{', unterschrieben' if info.get('unterschrift') else ''}) in {time.monotonic() - t0:.1f} s")
    _teile_sagen(info)
    if a.original_loeschen:
        from tropfen.app.stapel import original_loeschen
        _run(a, lambda: original_loeschen(a.datei, dst, k["master1"], k["master2"], k["master3"], k["extra3"])); _say("Original verglichen und gelöscht")
    return 0


def _teile_sagen(info: dict):
    if info["teile"]:
        _say(f"aufgeteilt in {len(info['teile'])} Teile – zum Öffnen müssen alle im selben Ordner liegen:")
        for t in info["teile"]: print(t)


def cmd_umschluesseln(a):
    from tropfen.app import umschluesseln as U
    if not _angegeben(a): raise ValueError("Der neue Schlüsselbund fehlt: --bund NAME (oder --masterN, --fragen).")
    k = _secrets(a); neu = ("", k["master1"], k["master2"], k["master3"], k["extra3"])
    pfade = U.dateien(a.datei)
    if not pfade: raise ValueError("Dort liegen keine .trpf-Dateien.")
    from tropfen.data import signaturen
    r = _run(a, lambda: U.umschluesseln(pfade, neu, _alle_bunde(a), _zusatz(a), signaturen.geheim() if signaturen.vorhanden() else None))
    for p in r["fertig"]: print(p)
    for p, grund in r["fehler"]: _say(f"FEHLER {p}: {grund}")
    _say(f"{len(r['fertig'])} Dateien umgeschlüsselt, {len(r['schon'])} hatten den neuen Schlüsselbund schon, {len(r['fehler'])} gingen nicht")
    if r["ohne"]: _say(f"Bei {len(r['ohne'])} fiel die Unterschrift eines anderen weg: Sie galt nur mit dem alten Schlüsselbund.")
    return 1 if r["fehler"] else 0


def cmd_zusammensetzen(a):
    from tropfen.core import teile
    if a.ziel: _nicht_da(a.ziel, a)
    print(_run(a, lambda: teile.zusammensetzen(a.datei, a.ziel))); return 0


STUFE3 = ("S1 + S2 + S3", "S1 + S2 + S3 + Zusatz-Schichten")


def cmd_ordner_verschluesseln(a):
    from tropfen.core import folder as F
    from tropfen.core.filecrypt import FILE_EXT
    from tropfen.data.filetypes import human_size
    from tropfen.app.jobs import file_plan
    out = a.ziel or a.ordner.rstrip("/\\") + ("_verschluesselt" if a.einzeln else FILE_EXT)
    if not a.einzeln: _nicht_da(out, a)
    k = _secrets(a)
    if a.einzeln:
        info = F.encrypt_folder_each(a.ordner, out, k["master1"], k["master2"], k["master3"], k["extra3"], log=_say, schutz=_schutz(a), ueberschreiben=a.ueberschreiben, zusatz=_zusatz(a),
                                     teile=a.teile or 0, unterschrift=_unterschrift(a))
        _say(f"{info['dateien']} Dateien einzeln verschlüsselt → {out}")
        if a.original_loeschen:
            from tropfen.app.stapel import einzeln_loeschen
            r = _run(a, lambda: einzeln_loeschen(a.ordner, info["pfade"], k["master1"], k["master2"], k["master3"], k["extra3"]))
            _say(f"{r['geloescht']} Originale verglichen und gelöscht, {r['geblieben']} geblieben")
        return 0
    p = F.plan(a.ordner)
    info = _run(a, lambda: F.encrypt_folder(a.ordner, out, k["master1"], k["master2"], k["master3"], k["extra3"], schutz=_schutz(a), geplant=p, zusatz=_zusatz(a), teile=a.teile or 0,
                                               unterschrift=_unterschrift(a)),
                file_plan(3, p[1], "enc", _zusatz(a)))
    out = info["path"]
    _say(f"Ordner verschlüsselt ({STUFE3[info['zusatz']]}): {info['dateien']} Dateien, {human_size(info['size'])} → {out}{_mit_schutz(info['schutz'])}")
    _teile_sagen(info)
    if info["geaendert"]: _say("Achtung: Währenddessen hat ein Programm in diese Dateien geschrieben, das Neueste fehlt darin: " + ", ".join(info["geaendert"][:20]))
    elif a.original_loeschen:
        from tropfen.app.stapel import ordner_loeschen
        r = _run(a, lambda: ordner_loeschen(a.ordner, p, out, k["master1"], k["master2"], k["master3"], k["extra3"]))
        _say(f"{r['geloescht']} Originale verglichen und gelöscht, {r['geblieben']} geblieben")
    return 0


def cmd_datei_entschluesseln(a):
    from tropfen.core.filecrypt import decrypt_file
    from tropfen.data.filetypes import human_size
    from tropfen.app.jobs import file_plan
    from tropfen.core.filecrypt import peek_file
    from tropfen.core.teile import nur_erste
    from tropfen.data.fileio import same_file
    a.datei = nur_erste(a.datei)                             # alle Teile einer Datei angegeben: eine genügt
    if len(a.datei) > 1:
        from tropfen.app import stapel
        if a.ziel: raise ValueError("--ziel geht nur bei einer einzelnen Datei – bei mehreren bitte --ordner")
        k = _secrets(a)
        return _viele(a, _run(a, lambda: stapel.entschluesseln(a.datei, a.ordner, [("", k["master1"], k["master2"], k["master3"], k["extra3"])])), "entschlüsselt und geprüft")
    a.datei = a.datei[0]
    if a.ziel and same_file(a.ziel, a.datei): raise ValueError("Ziel und Quelle sind dieselbe Datei")
    if a.ziel: _nicht_da(a.ziel, a)
    k = _secrets(a)
    head = peek_file(a.datei)
    info = _run(a, lambda: decrypt_file(a.datei, a.ordner, k["master2"], k["master3"], k["extra3"], dst=a.ziel,
                                             extract_folder=not a.nicht_entpacken, master1=k["master1"]),
                file_plan(head["stage"], head["size"], "dec"))
    _say(f"entschlüsselt und geprüft (Stufe {info['stage']}): {info['path']} ({info.get('typ') or 'Datei'}, "
         f"{human_size(int(info.get('size', 0)))})" + (f" – {info['repariert']} beschädigte Stellen repariert" if info["repariert"] else ""))
    _unterschrift_sagen(info["unterschrift"])
    print(info["path"])
    return 0


def cmd_datei_funk(a):
    from tropfen.app.ofdm_settings import check_ofdm_settings, ofdm_wav_text
    from tropfen.app.radio import file_radio_payload, message_signals, wav_names
    from tropfen.audio.session import ITYPE_FILE
    from tropfen.audio.wavio import to_wav_bytes
    k = _secrets(a)
    o = _ofdm_opts(a); check_ofdm_settings(a.sr, o)

    def work():
        data, info = file_radio_payload(a.datei, k["master1"], k["master2"], k["master3"], k["extra3"], _zusatz(a), _unterschrift(a))
        sigs, w, _sess = message_signals(data, ITYPE_FILE, a.sr, o)
        return [to_wav_bytes(x, a.sr) for x in sigs], w
    wavs, w = _run(a, work)
    paths = wav_names(a.ausgabe, len(wavs))
    for path, data in zip(paths, wavs): _write(path, data)
    _say(f"{len(paths)} WAV-Datei(en): {', '.join(paths)} – {ofdm_wav_text(w)}")
    return 0


def cmd_kanaltest_erzeugen(a):
    deps._need_numpy()
    from tropfen.audio.channeltest import ofdm_test_tx
    from tropfen.audio.wavio import to_wav_bytes
    x = ofdm_test_tx(a.sr, a.vorlauf)
    _write(a.ausgabe, to_wav_bytes(x, a.sr))
    _say(f"Kanaltest-WAV: {a.ausgabe} ({len(x) / a.sr:.1f} s) – über die Funkstrecke senden und beim Empfänger aufnehmen.")
    return 0


def cmd_kanaltest_auswerten(a):
    deps._need_numpy()
    from tropfen.app.radio import load_recordings, test_reply_wav
    from tropfen.audio.channeltest import ofdm_rec_text, ofdm_recommend, ofdm_test_notes, ofdm_test_rx, report_text
    from tropfen.audio.ofdm import OFDM_MOD_NAMES, OFDM_RATE_NAMES, ofdm_profile_label
    from tropfen.audio.session import SessionCollector
    from tropfen.audio.wavio import read_wav_np
    from tropfen.textutil import fmt_level
    res = load_recordings([a.aufnahme], SessionCollector())
    for _n, rep in res["reports"]: print("Bericht der Gegenstelle: " + report_text(rep))
    if not res["tests"]:
        x, sr = read_wav_np(a.aufnahme); meas = ofdm_test_rx(x, sr)
    else:
        meas = res["tests"][0][1]
    rec = ofdm_recommend(meas, a.abstand)
    print(f"{'Band':28s} {'Pegel':>7s} {'SNR':>7s}  {'schnellste sichere Einstellung':32s} {'kbit/s':>7s} {'Reserve':>8s}")
    for r in rec["rows"]:
        mode = f"{OFDM_MOD_NAMES[r['b']]} {OFDM_RATE_NAMES[r['ri']]}" if r["b"] else "– keine –"
        print(f"{ofdm_profile_label(r['pid'])[:28]:28s} {fmt_level(r['level_db']):>7s} {r['snr_db']:6.1f}  {mode:32s} "
              f"{r['kbps']:7.2f} {('%.1f dB' % r['reserve']) if r['b'] else '–':>8s}")
    print(ofdm_rec_text(rec))
    for n in ofdm_test_notes(meas, rec): print("• " + n)
    if a.antwort:
        data, rep, secs = test_reply_wav(meas, a.abstand, a.sr, a.vorlauf, a.gegentest)
        _write(a.antwort, data)
        _say(f"Antwort-WAV: {a.antwort} ({secs:.1f} s{', mit Gegentest' if a.gegentest else ''})")
    return 0 if rec["best"] else 1


def cmd_bund_erzeugen(a):
    from tropfen.core.keys import GEN_GROUPS, generate_secret
    from tropfen.core.keys import parse_extra
    from tropfen.data.bundle import bundle_fingerprint, bundle_make, bundle_to_json, bundle_to_wav
    if os.path.exists(a.ausgabe) and not a.ueberschreiben:
        raise ValueError(f"{a.ausgabe} gibt es schon (--ueberschreiben)")
    b = bundle_make(generate_secret(GEN_GROUPS["S1"]), generate_secret(GEN_GROUPS["S2"]), generate_secret(GEN_GROUPS["S3"]),
                    generate_secret(GEN_GROUPS["S3"]))
    data = bundle_to_wav(b, 48000, 1000, 750.0, 2500.0) if a.ausgabe.lower().endswith(".wav") else bundle_to_json(b).encode()
    privat = _write(a.ausgabe, data)
    fp = bundle_fingerprint(b["s1_master"], b["s2_master"], b["s3_master"], parse_extra(b["s3_zusatzschluessel"]))   # (E4) langsam
    _say(f"Schlüsselbund geschrieben: {a.ausgabe} – Fingerabdruck {fp}. NICHT verschlüsselt: gut verwahren.")
    if not privat:
        from tropfen.data.fileio import OHNE_RECHTE
        _say(OHNE_RECHTE)
    return 0


def cmd_benchmark(a):
    import numpy as _np  # noqa: F401  (Benchmark braucht numpy)
    from tropfen.core.kdf import kdf_root
    from tropfen.core.primitives import clear_secret_caches
    from tropfen.core.s3 import kdf_s3
    from tropfen.audio.ldpc import ldpc_code
    from tropfen.audio.ofdm import LDPC_N, ofdm_rx, ofdm_tx
    from tropfen.audio.fountain import FountainDecoder, encode_symbol
    np = deps.np
    rows = []

    def t(name, fn, n=1):
        t0 = time.perf_counter()
        for _ in range(n): fn()
        dt = (time.perf_counter() - t0) / n
        rows.append((name, dt)); print(f"{name:66s} {dt * 1000:9.1f} ms", flush=True)
    clear_secret_caches()
    t("Schlüsselableitung S1/S2 (Argon2id 125 MiB + scrypt)", lambda: (clear_secret_caches(), kdf_root("S2", "bench")))
    t("Schlüsselableitung S3 (Argon2id 320 MiB + scrypt)", lambda: (clear_secret_caches(), kdf_s3(b"bench" * 8, bytes(32))))
    rng = np.random.default_rng(1)
    code = ldpc_code(LDPC_N, LDPC_N // 2)
    info = rng.integers(0, 2, (64, LDPC_N // 2)).astype(np.uint8)
    cw = code.encode(info)
    llr = (1 - 2.0 * cw) * 2.0 / 0.8 ** 2 + rng.normal(0, 2.0 / 0.8, cw.shape)
    for m in ("sp", "layered"):
        t(f"LDPC 64 Codewörter (n=2304, Rate 1/2, nahe Schwelle) – {m}", lambda m=m: code.decode(llr, method=m))
    pl = rng.bytes(20000)
    x = ofdm_tx(pl, 1, 0, 6, 2, fs_out=48000, lead_s=0.1)
    t(f"OFDM senden 20 KB (64-QAM 3/4, {len(x) / 48000:.1f} s Audio)", lambda: ofdm_tx(pl, 1, 0, 6, 2, fs_out=48000, lead_s=0.1))
    t("OFDM empfangen 20 KB", lambda: ofdm_rx(x, 48000))
    src = rng.integers(0, 256, (100, 1000)).astype(np.uint8); sid = b"benchmrk"

    def fountain():
        d = FountainDecoder(100, 1000, sid)
        for e in range(20, 120): d.add(e, encode_symbol(src, sid, e))
        assert d.result is not None
    t("Fountain: 100 Pakete à 1000 Byte, 80 fehlend (Gauß über GF(256))", fountain)
    return 0


def cmd_selbsttest(a):
    import tempfile
    from tropfen.app.jobs import decode_job, encode_job
    fails = 0

    def ok(c, name):
        nonlocal fails
        print(("OK     " if c else "FEHLER ") + name, flush=True)
        if not c: fails += 1
    base = dict(master1="selbst1", master2="selbst2", master3="selbst3", extra3=b"x" * 16, cal_active=False, cal_ts=None,
                inv=False, rev=False, auto_fix=True, sr=48000, bps=1000, f0=750.0, f1=2500.0, audio_mode="bfsk", in_fmt="auto")
    msg = f"Selbsttest Tropfen {VERSION} – äöü ß \U0001F600"
    for u in (1, 2, 3):
        try:
            code = encode_job(dict(base, raw=msg, until=u, out_fmt="text"))["code"]
            ok(decode_job(dict(base, raw=code, until=u, out_fmt="text"))["plain"] == msg, f"Stufe {u}: Text hin und zurück")
        except Exception as e:
            ok(False, f"Stufe {u}: {e}")
    try:
        from tropfen.core.filecrypt import decrypt_file, encrypt_file
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "probe.bin"); data = os.urandom(300000)
            with open(src, "wb") as f: f.write(data)
            encrypt_file(src, src + ".trpf", "selbst1", "selbst2", "selbst3", b"x" * 16)
            os.mkdir(os.path.join(d, "aus"))
            info = decrypt_file(src + ".trpf", os.path.join(d, "aus"), "selbst2", "selbst3", b"x" * 16, master1="selbst1")
            with open(info["path"], "rb") as f: ok(f.read() == data, "Datei: durch S1, S2 und S3 und wieder zurück")
    except Exception as e:
        ok(False, f"Datei-Container: {e}")
    if deps.HAS_NP:
        try:
            from tropfen.app.radio import message_signals
            from tropfen.audio.session import ITYPE_RAW
            o = {"pid": 0, "b": 6, "ri": 2, "level_db": 0.0, "lead_s": 0.3, "frame_s": 4.0}
            sigs, info, sess = message_signals(os.urandom(12000), ITYPE_RAW, 48000, o)
            ok(sess is not None and info["K"] > 1, f"OFDM-Sitzung ({info['K']} Pakete) mit Selbsttest")
        except Exception as e:
            ok(False, f"OFDM: {e}")
    else:
        print("–      OFDM übersprungen (numpy fehlt)")
    try:
        deps.optional("sounddevice", deps.SOUNDDEVICE_HINT); ok(True, "Ton: PortAudio geladen")
    except RuntimeError as e:                                      # in den Paketen für Windows und macOS ist sie immer dabei
        if getattr(sys, "frozen", False) and sys.platform in ("win32", "darwin"): ok(False, f"Ton: {e}")
        else: print(f"–      Ton: {e}")
    from tropfen.laufwerk import kern                              # (3.9.7) Laufwerke gibt es unter Windows und Linux
    if kern.bibliothek() is not None:
        ok(True, "Laufwerke: schnelle Verschlüsselung (S1 → S2 → S3 in C) rechnet wie Python")
    elif getattr(sys, "frozen", False) and sys.maxsize > 1 << 32 and sys.platform in ("win32", "linux"):
        ok(False, f"Laufwerke: schnelle Verschlüsselung fehlt ({kern.GRUND}) – es rechnet Python, langsamer")
    else:
        print(f"–      Laufwerke: es rechnet Python ({kern.GRUND})")
    print("Selbsttest: " + ("alles OK" if not fails else f"{fails} Fehler"))
    return 0 if not fails else 1


def cmd_pruefen(a):
    """Rückgabe 0 = alle in Ordnung, 1 = mindestens eine nicht."""
    from tropfen.core import filecheck
    from tropfen.core.filecrypt import FILE_EXT
    from tropfen.data.filetypes import human_size
    liste = []
    for p in a.datei:
        if os.path.isdir(p): liste += [os.path.join(w, n) for w, _o, namen in os.walk(p) for n in sorted(namen) if n.lower().endswith(FILE_EXT)]
        else: liste.append(p)
    if not liste: raise ValueError("Dort liegen keine .trpf-Dateien.")
    from tropfen.core.teile import nur_erste
    bunde, gut, passend, liste = _alle_bunde(a), 0, None, nur_erste(liste)
    for p in liste:
        b = _run(a, lambda: filecheck.pruefen(p, sorted(bunde, key=lambda s: s[0] != passend)))
        passend = b["bund"] or passend; gut += b["zustand"] == "ok"
        wort = {"ok": "in Ordnung", "reparierbar": "BESCHÄDIGT, ABER REPARIERBAR", "beschaedigt": "BESCHÄDIGT", "abgeschnitten": "ABGESCHNITTEN", "schluessel": "KEIN SCHLÜSSEL PASST", "keine": "keine Tropfen-Datei"}[b["zustand"]]
        print(f"{wort}: {p}" + (f" – Schlüsselbund „{b['bund']}“" if b["bund"] else "") + (f", {b['name']} ({human_size(b['groesse'])})" if b["name"] else "")
              + (f" – {b['grund']}" if b["grund"] else "") + (f" Verloren: {human_size(b['verloren'])}." if b["verloren"] else ""))
        _unterschrift_sagen(b["unterschrift"])
    _say(f"{gut} von {len(liste)} Dateien in Ordnung.")
    return 0 if gut == len(liste) else 1


def cmd_reparieren(a):
    from tropfen.core import filecheck
    from tropfen.core.filecrypt import _free_name
    from tropfen.data.fileio import same_file
    stamm, ext = os.path.splitext(a.datei)
    ziel = a.ziel or _free_name(f"{stamm} (repariert){ext}")
    if same_file(ziel, a.datei): raise ValueError("Ziel und Quelle sind dieselbe Datei")
    _nicht_da(ziel, a)
    r = _run(a, lambda: filecheck.reparieren(a.datei, ziel))
    _say(f"{r['repariert']} beschädigte Stellen repariert." if r["repariert"] else "Die Datei war heil – die Kopie ist es auch.")
    print(r["path"])
    return 0


def cmd_retten(a):
    from tropfen.core import filecheck
    from tropfen.data.filetypes import human_size
    bunde = _alle_bunde(a); name = filecheck.welcher_bund(a.datei, bunde)
    if name is None: raise ValueError("Kein Schlüsselbund passt – oder der Anfang der Datei ist beschädigt.")
    r = _run(a, lambda: filecheck.retten(a.datei, a.ordner or os.path.dirname(os.path.abspath(a.datei)), next(b for b in bunde if b[0] == name)))
    if r["ordner"]: _say(f"gerettet: {r.get('dateien', 0)} Dateien" + (f"; nicht mehr heil: {', '.join(r['fehlend'][:10])}" if r.get("fehlend") else ""))
    else: _say(f"gerettet: {human_size(r['heil'])}" + (f"; es fehlen {human_size(r['verloren'])} (dort stehen Nullen)" if r["verloren"] else ""))
    print(r["path"])
    return 0 if not r["verloren"] else 1


def cmd_sicherheit(a):
    """Dieselbe Übersicht wie auf der Seite „Einstellungen“. Rückgabe 0 = alles gut, 1 = etwas ist unsicher."""
    from tropfen.app import sicherheit
    from tropfen.data.autobund import auto_dir
    from tropfen.data.config import load_config
    c, m = load_config(), DEF_M
    if not _angegeben(a) and c.get("bund_name"): a.bund = _gespeichert(c["bund_name"])      # wie im Hauptfenster: der zuletzt benutzte
    if _angegeben(a): m = _secrets(a, zusatz_text=True)
    else: _say("Kein eigener Schlüsselbund gefunden – geprüft werden die Standard-Schlüssel, mit denen Tropfen startet. Einen anderen prüft --bund.")
    if a.bund: _say(f"Schlüsselbund: {a.bund}")
    liste = sicherheit.punkte(m["master1"], m["master2"], m["master3"], m["zusatz"] or "", c.get("until", 3) if c.get("s3_standard") else 3, c, auto_dir())
    stufe, satz = sicherheit.fazit(liste)
    for x in liste: print(f"{ {'ok': '[ok]', 'warn': '[!]', 'err': '[X]', 'info': '[-]'}[x['stufe']]:5}{x['titel']}: {x['text']}")
    _say(satz)
    return 1 if stufe == "err" else 0


def _wann(ms: int) -> str: return time.strftime("%d.%m.%Y %H:%M", time.localtime(ms / 1000))


def _nummer(nr: int, liste: list) -> dict:
    if not 1 <= nr <= len(liste): raise ValueError(f"Nummer {nr} gibt es nicht (1 bis {len(liste)})." if liste else "Die Liste ist leer.")
    return liste[nr - 1]


def cmd_papierkorb(a):
    from tropfen.data import papierkorb
    _tresor_auf()
    if a.leeren: _say(f"{papierkorb.leeren()} Einträge endgültig gelöscht."); return 0
    l = papierkorb.liste()
    if a.zurueck is not None: _say(f"Zurückgeholt: {papierkorb.zurueck(_nummer(a.zurueck, l)['id'])}"); return 0
    if a.weg is not None: x = _nummer(a.weg, l); papierkorb.endgueltig(x["id"]); _say(f"Endgültig gelöscht: {x['name']}"); return 0
    if not l: _say("Der Papierkorb ist leer.")
    for i, x in enumerate(l, 1): print(f"{i:3}  {x['name']} – {papierkorb.GRUENDE[x['grund']]} am {_wann(x['zeit'])}, noch {x['noch']} Tage")
    return 0


def cmd_unterschrift(a):
    from tropfen.core import signatur
    from tropfen.data import signaturen
    if (a.name or a.verglichen) and not a.merken: raise ValueError("--name und --verglichen gehören zu --merken")
    _tresor_auf()
    d = signaturen.laden()
    if a.neu:
        if d["ich"] and not a.ueberschreiben: raise ValueError("Es gibt schon eine Unterschrift. Eine neue kennen die anderen noch nicht (trotzdem: --ueberschreiben).")
        _say(f"Unterschrift angelegt. Kennung: {signatur.kennung(signaturen.anlegen())}"); return 0
    if a.loeschen: signaturen.loeschen(); _say("Unterschrift gelöscht."); return 0
    if a.merken:
        if not a.name: raise ValueError("Bitte mit --name NAME.")
        _say(f"Gemerkt: {signaturen.merken(a.merken.strip().lower(), a.name, a.verglichen or None)}"); return 0
    if a.entfernen:
        pk = next((pk for pk, x in d["bekannt"].items() if x["name"].casefold() == a.entfernen.strip().casefold()), None)
        if not pk: raise ValueError(f"„{a.entfernen}“ ist nicht in der Liste.")
        signaturen.vergessen(pk); _say("Entfernt."); return 0
    print(f"Eigene: {signatur.kennung(signatur.oeffentlich(d['ich']['geheim']))}" if d["ich"] else "Eigene: noch keine")
    for pk, x in sorted(d["bekannt"].items(), key=lambda kv: kv[1]["name"].casefold()): print(f"{x['name']}: {signatur.kennung(pk)}" + ("" if x["verglichen"] else "  (noch nicht verglichen)"))
    return 0


def cmd_bund_aufteilen(a):
    from tropfen.core import aufteilen
    from tropfen.data import kontakte
    from tropfen.data.bundle import bundle_make, bundle_to_json
    m = _secrets(a, zusatz_text=True); name = (_gespeichert(a.bund) if a.bund and not os.path.exists(a.bund) else None) or ""
    kal = kontakte.load(name)[0]["calendar"] if name and a.kalender is None else (True, a.kalender) if a.kalender is not None else None
    b = bundle_make(m["master1"], m["master2"], m["master3"], m["zusatz"] or "", cal_active=kal[0] if kal else None, cal_date=kal[1] if kal else "")
    teile = aufteilen.aufteilen(bundle_to_json(dict(b, **({"name": name} if name else {}))), a.noetig, a.teile); kennung = aufteilen.kennung_text(aufteilen.lesen(teile[0])[0])
    for nr, code in enumerate(teile, 1):
        p = os.path.join(a.ordner, aufteilen.dateiname(nr, a.teile, kennung)); _write(p, aufteilen.als_text(code, nr, a.teile, a.noetig, kennung)); print(p)
    _say(f"{a.noetig} von {a.teile} Teilen ergeben den Schlüsselbund wieder. Gib jedem nur einen."); return 0


def cmd_bund_zusammensetzen(a):
    from tropfen.core import aufteilen
    from tropfen.data import kontakte
    from tropfen.data.bundle import bundle_from_json_text, bundle_to_json
    if a.ausgabe: _nicht_da(a.ausgabe, a)
    teile = []
    for p in a.teil:
        with open(p, "rb") as f: t = aufteilen.lesen(f.read(1 << 20).decode("utf-8-sig", "replace"))
        if not t: raise ValueError(f"{p}: Das ist kein Teil eines Schlüsselbunds.")
        teile += t
    text = aufteilen.zusammensetzen(teile); d, warn = bundle_from_json_text(text)
    if warn: _say("Achtung: " + warn.replace("\n", " "))
    if a.ausgabe: _write(a.ausgabe, text.encode("utf-8")); _say(f"gespeichert: {a.ausgabe} (lesbar – wer die Datei hat, kann alles lesen)"); return 0
    da, name = _gespeichert(a.name), kontakte.clean_name(a.name)
    if da and not a.ueberschreiben: raise ValueError(f"„{da}“ ist schon gespeichert (mit --ueberschreiben ersetzen).")
    if da: kontakte.delete(da, grund="ersetzt")               # der bisherige kommt in den Papierkorb
    ziel = kontakte._file_for(name); os.makedirs(os.path.dirname(ziel), exist_ok=True)
    kontakte.schreiben(ziel, bundle_to_json(dict({k: v for k, v in json.loads(text).items() if k != "pruefsumme"}, name=name)))
    _say(f"Schlüsselbund „{name}“ gespeichert."); return 0


def cmd_sync(a):
    from tropfen.data import sync
    if a.fassungen:
        l = sync.fassungen()
        if not l: _say("Noch keine ältere Fassung vorhanden.")
        for i, x in enumerate(l, 1): print(f"{i:3}  {_wann(x['zeit'])}")
        return 0
    _tresor_auf(); pw = a.passwort
    if not pw:
        import getpass
        pw = getpass.getpass("Sync-Passwort: ")
    try:
        if a.fassung is not None:
            r = sync.fassung_zurueck(_nummer(a.fassung, sync.fassungen())["id"], pw); namen = r["fehlt"] + r["anders"]
            _say("Zurückgeholt: " + ", ".join(namen) if namen else "Nichts zurückzuholen: Alles daraus ist schon da."); return 0
        if a.export:
            with open(a.export, "wb") as f: f.write(sync.export_blob(pw))
            _say(f"Tresor geschrieben: {a.export}"); return 0
        if a.import_:
            with open(a.import_, "rb") as f: st = sync.import_blob(f.read(), pw)
        else:
            dev = sync.load_device()
            if a.ordner: z = {"art": "ordner", "ordner": a.ordner}
            elif a.gist is not None: z = {"art": "gist", "token": a.token, "gist_id": a.gist}
            elif a.repo: z = {"art": "repo", "token": a.token, "repo": a.repo}
            elif a.server: z = {"art": "server", "url": a.server, "token": a.token}
            elif dev.get("ziele"): z = dev["ziele"]
            else: raise ValueError("Ablageort fehlt: --ordner, --gist, --repo, --server, --export oder --import.")
            st = sync.sync_once(sync.target_from_config(z), pw, log=_say)
            if st.get("gist_id") and z.get("art") == "gist" and not z.get("gist_id"):
                _say(f"Neuer Gist angelegt – auf den anderen Geräten eintragen: {st['gist_id']}")
    except sync.SyncError as e:
        raise ValueError(str(e)) from None
    _say(f"Abgeglichen: {st['neu']} neu, {st['geaendert']} geändert, {st['geloescht']} gelöscht.")
    return 0


COMMANDS = {"unterschrift": cmd_unterschrift, "bund-aufteilen": cmd_bund_aufteilen, "bund-zusammensetzen": cmd_bund_zusammensetzen,
            "ordner-verschluesseln": cmd_ordner_verschluesseln, "sync": cmd_sync, "papierkorb": cmd_papierkorb, "umschluesseln": cmd_umschluesseln, "zusammensetzen": cmd_zusammensetzen, "verschluesseln": cmd_verschluesseln, "entschluesseln": cmd_entschluesseln,
            "datei-verschluesseln": cmd_datei_verschluesseln, "datei-entschluesseln": cmd_datei_entschluesseln,
            "datei-funk": cmd_datei_funk, "kanaltest-erzeugen": cmd_kanaltest_erzeugen,
            "kanaltest-auswerten": cmd_kanaltest_auswerten, "bund-erzeugen": cmd_bund_erzeugen,
            "pruefen": cmd_pruefen, "retten": cmd_retten, "reparieren": cmd_reparieren, "sicherheit": cmd_sicherheit,
            "benchmark": cmd_benchmark, "selbsttest": cmd_selbsttest}


def main(argv=None) -> int:
    ausgabe_utf8()
    ap = build_parser()
    a = ap.parse_args(argv)
    if not a.befehl:
        ap.print_help(); return 0
    try:
        if getattr(a, "master_stdin", False):               # zuerst die Schlüssel-Zeilen, der Rest von stdin bleibt Eingabe
            zeilen = [_stdin(zeile=True) for _ in range(4)]
            if not all(z.endswith("\n") for z in zeilen[:3]):
                raise ValueError("--master-stdin: die ersten drei Zeilen von stdin müssen Master S1, S2 und S3 sein "
                                 "(die vierte der Zusatzschlüssel, leer = keiner).")
            a.stdin_master = [z.rstrip("\r\n") for z in zeilen]          # 4. Zeile leer = kein Zusatzschlüssel
        return COMMANDS[a.befehl](a)
    except BrokenPipeError:                               # z. B. „| head“: Ausgabe wurde nicht mehr gelesen
        try:
            devnull = os.open(os.devnull, os.O_WRONLY); os.dup2(devnull, sys.stdout.fileno())
        except OSError:
            pass
        return 1
    except KeyboardInterrupt:
        _say("abgebrochen."); return 130
    except Cancelled:
        _say("abgebrochen."); return 130
    except (ValueError, RuntimeError, OSError, MemoryError) as e:
        _say(f"Fehler: {klartext(e)}"); return 1
    except Exception as e:                                # Krypto-/Decodierfehler u. a. – immer verständlich melden
        _say(f"Fehler ({type(e).__name__}): {e}"); return 1


def gui_main():
    from tropfen.gui.app import run
    run({"--einfach": "einfach", "--erweitert": "erweitert"}.get(sys.argv[1]) if len(sys.argv) == 2 else None)


if __name__ == "__main__":
    sys.exit(main())
