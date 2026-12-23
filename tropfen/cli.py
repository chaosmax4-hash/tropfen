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
import argparse, os, sys, threading, time

from tropfen import deps, resources
from tropfen.version import VERSION, stand_text
from tropfen.errors import Cancelled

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


def _keys(ap):
    # (3.9.7, Grok C-20) --masterN steht in der Prozessliste und im Verlauf der Shell – darum gibt es sichere Wege:
    # Schlüsselbund-Datei, Umgebungsvariablen, die ersten Zeilen von stdin oder eine verdeckte Abfrage. Die öffentlichen
    # Standard-Schlüssel gibt es nur noch ausdrücklich mit --unsicher (vorher still mit einer Warnung).
    g = ap.add_argument_group("Schlüssel", "Sicher: --bund DATEI, die Umgebungsvariablen TROPFEN_MASTER1/2/3 und TROPFEN_ZUSATZ, "
                              "--master-stdin oder --fragen. --master1 … sind für jeden auf dem Rechner in der Prozessliste sichtbar.")
    g.add_argument("--bund", help="Schlüsselbund (.json oder .wav) laden")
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


def build_parser():
    ap = _Parser(prog="tropfen", description=f"Tropfen {VERSION} – Kommandozeile. Ohne Befehl startet die Oberfläche.",
                 formatter_class=argparse.RawDescriptionHelpFormatter,
                 epilog="Befehle mit „tropfen <befehl> --hilfe“ im Detail. Rückgabe: 0 OK, 1 Fehler, 2 Aufruf, 130 Abbruch.")
    ap._positionals.title = "Befehle"; ap._optionals.title = "Optionen"
    ap.add_argument("--version", action="version", version=f"Tropfen {VERSION} (Stand {stand_text()})", help="Versionsnummer zeigen")
    ap.add_argument("--fortschritt", action="store_true", help="Fortschritt und Restzeit auf stderr anzeigen")
    sub = ap.add_subparsers(dest="befehl", metavar="BEFEHL", parser_class=_Parser)

    p = sub.add_parser("verschluesseln", help="Text verschlüsseln (Encodieren)")
    p.add_argument("--stufe", type=int, default=2, choices=[1, 2, 3])
    src = p.add_mutually_exclusive_group()
    src.add_argument("--text", help="Klartext (sonst --eingabe oder stdin)")
    src.add_argument("--eingabe", help="Klartext aus Datei (UTF-8)")
    p.add_argument("--format", default="text", choices=["text", "bin", "wav"], help="Ausgabe: Text/Code, Bits oder WAV")
    p.add_argument("--audio", default="ofdm", choices=["bfsk", "ofdm"], help="WAV-Verfahren (Standard OFDM)")
    p.add_argument("--ausgabe", help="Ausgabedatei (bei WAV Pflicht; sonst stdout)")
    _keys(p); _audio(p)

    p = sub.add_parser("entschluesseln", help="Text, Bits oder WAV(s) entschlüsseln (Decodieren)")
    p.add_argument("--stufe", type=int, default=0, choices=[0, 1, 2, 3], help="0 = automatisch (Standard)")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--text", help="Code/Bits direkt")
    src.add_argument("--eingabe", nargs="+", help="Text-/Bits-Datei oder eine bzw. mehrere WAV-Aufnahmen")
    p.add_argument("--ausgabe", help="Klartext in diese Datei (sonst stdout)")
    p.add_argument("--ordner", help="Zielordner für eine per Funk empfangene Datei (Standard: aktueller Ordner)")
    p.add_argument("--ohne-autokorrektur", action="store_true", help="BFSK: keine Auto-Suche/Bitkorrektur")
    _keys(p); _audio(p)

    p = sub.add_parser("datei-verschluesseln", help="Datei (jede Art und Größe) als .trpf verschlüsseln")
    p.add_argument("datei"); p.add_argument("--ziel", help="Ausgabedatei (Standard: <datei>.trpf)")
    p.add_argument("--stufe", type=int, default=2, choices=[2, 3])
    p.add_argument("--kompression", choices=["auto", "an", "aus"], default="auto")
    _keys(p)

    p = sub.add_parser("ordner-verschluesseln", help="(3.9) ganzen Ordner verschlüsseln – als ein Strom (beliebig groß) oder einzeln")
    p.add_argument("ordner"); p.add_argument("--ziel", help="Ausgabe: .trpf (Strom) bzw. Zielordner (--einzeln)")
    p.add_argument("--einzeln", action="store_true", help="jede Datei einzeln als .trpf (gleiche Unterordner)")
    p.add_argument("--stufe", type=int, default=2, choices=[2, 3])
    _keys(p)

    p = sub.add_parser("datei-entschluesseln", help=".trpf entschlüsseln (Originalname wird wiederhergestellt)")
    p.add_argument("datei"); p.add_argument("--ordner", help="Zielordner (Standard: neben der .trpf)")
    p.add_argument("--ziel", help="genauer Zielpfad (statt Originalname)")
    p.add_argument("--nicht-entpacken", action="store_true", help="verschlüsselten Ordner als .tar ausgeben statt auszupacken")
    _keys(p)

    p = sub.add_parser("datei-funk", help="Datei verschlüsseln und als OFDM-WAV(s) für den Funk ausgeben")
    p.add_argument("datei"); p.add_argument("--ausgabe", required=True, help="WAV-Datei (bei mehreren Teilen _1von3 …)")
    p.add_argument("--stufe", type=int, default=2, choices=[2, 3])
    _keys(p); _audio(p)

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

    p = sub.add_parser("sync", help="(3.9) gespeicherte Schlüsselbunde mit anderen Geräten abgleichen (verschlüsselter Tresor)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--ordner", help="Cloud-/USB-Ordner für tropfen-sync.trps")
    g.add_argument("--gist", nargs="?", const="", metavar="GIST_ID", help="privater GitHub-Gist (ohne ID: neu anlegen)")
    g.add_argument("--repo", metavar="BESITZER/NAME", help="privates GitHub-Repository")
    g.add_argument("--server", metavar="URL", help="eigener Sync-Server (tools/sync_server.py)")
    g.add_argument("--export", metavar="DATEI", help="Tresor in eine Datei schreiben (Gerät zu Gerät)")
    g.add_argument("--import", dest="import_", metavar="DATEI", help="Tresor aus einer Datei übernehmen")
    p.add_argument("--token", default=os.environ.get("TROPFEN_SYNC_TOKEN", ""), help="GitHub-/Server-Token (oder $TROPFEN_SYNC_TOKEN)")
    p.add_argument("--passwort", default=os.environ.get("TROPFEN_SYNC_PASSWORT"), help="Sync-Passwort (oder $TROPFEN_SYNC_PASSWORT, sonst Abfrage)")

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


def _secrets(a) -> dict:
    from tropfen.core.keys import parse_extra
    from tropfen.core.s1 import parse_human_date
    m = {"master1": a.master1, "master2": a.master2, "master3": a.master3, "zusatz": a.zusatz}
    for k, v in zip(("master1", "master2", "master3", "zusatz"), getattr(a, "stdin_master", None) or ()):
        if m[k] is None: m[k] = v                            # --master-stdin (vor dem Befehl gelesen, siehe main)
    for k, env in ENV_MASTER.items():
        if m[k] is None and os.environ.get(env): m[k] = os.environ[env]
    cal = (a.kalender is not None, a.kalender or "")
    if a.bund:
        from tropfen.data.bundle import bundle_load
        d, warn, how = bundle_load(a.bund, getattr(a, "bps", 1000), getattr(a, "f0", 750.0), getattr(a, "f1", 2500.0))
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
            "cal_active": bool(cal[0]), "cal_ts": ts}


def _ofdm_opts(a) -> dict:
    from tropfen.audio.ofdm import OFDM_MODS, OFDM_MOD_NAMES, OFDM_RATE_NAMES
    names = {v.upper(): k for k, v in OFDM_MOD_NAMES.items()}
    b = names.get(a.modulation.strip().upper())
    if b not in OFDM_MODS: raise ValueError(f"unbekannte Modulation „{a.modulation}“ (BPSK, QPSK, 16-QAM, 64-QAM, 256-QAM, 1024-QAM)")
    return {"pid": a.profil, "b": b, "ri": OFDM_RATE_NAMES.index(a.coderate), "level_db": a.pegel, "lead_s": a.vorlauf,
            "frame_s": a.rahmen, "max_wav_s": a.wav_max, "extra_pct": a.zusatzpakete, "decoder": a.decoder,
            "spitze": a.spitze}


def _write(path: str, data: bytes):
    from tropfen.data.fileio import write_private_file
    write_private_file(path, data)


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
             sr=a.sr, bps=a.bps, f0=a.f0, f1=a.f1, audio_mode=a.audio)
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
            raise ValueError(f"OFDM-Rahmen erkannt, aber nicht decodierbar: {res['errors'][0]}")
    cands, info, rep = wav_load(wavs[0], not a.ohne_autokorrektur, a.bps, a.f0, a.f1)
    _say(f"BFSK: {info}")
    bits = clean_bits(cands[0][1])
    from tropfen.audio.bits import bits_as_text
    guess = a.stufe or (1 if (bits_as_text(bits) and _until_guess(bits_as_text(bits), 0) == 1) else 2)
    outs.append(_decode_text(a, bits, guess, {"wav_cands": cands, "wav_report": rep}))
    return outs


def cmd_datei_verschluesseln(a):
    from tropfen.core.filecrypt import FILE_EXT, encrypt_file
    from tropfen.data.filetypes import detect_file, human_size
    dst = a.ziel or a.datei + FILE_EXT
    from tropfen.data.fileio import same_file
    if same_file(dst, a.datei): raise ValueError("Ziel und Quelle sind dieselbe Datei")   # vor dem (evtl. fragenden) Schlüssel
    k = _secrets(a)
    from tropfen.app.jobs import file_plan
    kind = detect_file(a.datei)
    comp = None if a.kompression == "auto" else (a.kompression == "an")
    t0 = time.monotonic()
    info = _run(a, lambda: encrypt_file(a.datei, dst, a.stufe, k["master2"], k["master3"], k["extra3"], comp, kind,
                                                 master1=k["master1"]),
                file_plan(a.stufe, os.path.getsize(a.datei), "enc"))
    _say(f"verschlüsselt (Stufe {a.stufe}): {info['name']} – {info['typ']}, {human_size(info['size'])} → {dst} "
         f"({human_size(info['out_size'])}{', komprimiert' if info['komprimiert'] else ''}) in {time.monotonic() - t0:.1f} s")
    return 0


def cmd_ordner_verschluesseln(a):
    from tropfen.core import folder as F
    from tropfen.core.filecrypt import FILE_EXT
    from tropfen.data.filetypes import human_size
    from tropfen.app.jobs import file_plan
    k = _secrets(a)
    if a.einzeln:
        out = a.ziel or a.ordner.rstrip("/\\") + "_verschluesselt"
        info = F.encrypt_folder_each(a.ordner, out, a.stufe, k["master2"], k["master3"], k["extra3"], log=_say,
                                     master1=k["master1"])
        _say(f"{info['dateien']} Dateien einzeln verschlüsselt → {out}"); return 0
    dst = a.ziel or a.ordner.rstrip("/\\") + FILE_EXT
    total = F.plan(a.ordner)[1]
    info = _run(a, lambda: F.encrypt_folder(a.ordner, dst, a.stufe, k["master2"], k["master3"], k["extra3"], master1=k["master1"]),
                file_plan(a.stufe, total, "enc"))
    _say(f"Ordner verschlüsselt (Stufe {a.stufe}): {info['dateien']} Dateien, {human_size(info['size'])} → {dst}")
    return 0


def cmd_datei_entschluesseln(a):
    from tropfen.core.filecrypt import decrypt_file
    from tropfen.data.filetypes import human_size
    from tropfen.app.jobs import file_plan
    from tropfen.core.filecrypt import peek_file
    from tropfen.data.fileio import same_file
    if a.ziel and same_file(a.ziel, a.datei): raise ValueError("Ziel und Quelle sind dieselbe Datei")
    k = _secrets(a)
    head = peek_file(a.datei)
    info = _run(a, lambda: decrypt_file(a.datei, a.ordner, k["master2"], k["master3"], k["extra3"], dst=a.ziel,
                                             extract_folder=not a.nicht_entpacken, master1=k["master1"]),
                file_plan(head["stage"], head["size"], "dec"))
    _say(f"entschlüsselt und geprüft (Stufe {info['stage']}): {info['path']} ({info.get('typ') or 'Datei'}, "
         f"{human_size(int(info.get('size', 0)))})")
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
        data, info = file_radio_payload(a.datei, a.stufe, k["master2"], k["master3"], k["extra3"], master1=k["master1"])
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
    _write(a.ausgabe, data)
    fp = bundle_fingerprint(b["s1_master"], b["s2_master"], b["s3_master"], parse_extra(b["s3_zusatzschluessel"]))   # (E4) langsam
    _say(f"Schlüsselbund geschrieben: {a.ausgabe} – Fingerabdruck {fp}. NICHT verschlüsselt: gut verwahren.")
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
            encrypt_file(src, src + ".trpf", 3, "selbst2", "selbst3", b"x" * 16, master1="selbst1")
            os.mkdir(os.path.join(d, "aus"))
            info = decrypt_file(src + ".trpf", os.path.join(d, "aus"), "selbst2", "selbst3", b"x" * 16, master1="selbst1")
            with open(info["path"], "rb") as f: ok(f.read() == data, "Datei-Container Stufe 3 hin und zurück")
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
    from tropfen.laufwerk import kern                              # (3.9.7) Laufwerke gibt es unter Windows und Linux
    if kern.bibliothek() is not None:
        ok(True, "Laufwerke: schnelle Verschlüsselung (S1 → S2 → S3 in C) rechnet wie Python")
    elif getattr(sys, "frozen", False) and sys.maxsize > 1 << 32 and sys.platform in ("win32", "linux"):
        ok(False, f"Laufwerke: schnelle Verschlüsselung fehlt ({kern.GRUND}) – es rechnet Python, langsamer")
    else:
        print(f"–      Laufwerke: es rechnet Python ({kern.GRUND})")
    print("Selbsttest: " + ("alles OK" if not fails else f"{fails} Fehler"))
    return 0 if not fails else 1


def cmd_sync(a):
    from tropfen.data import sync
    pw = a.passwort
    if not pw:
        import getpass
        pw = getpass.getpass("Sync-Passwort: ")
    try:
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


COMMANDS = {"ordner-verschluesseln": cmd_ordner_verschluesseln, "sync": cmd_sync, "verschluesseln": cmd_verschluesseln, "entschluesseln": cmd_entschluesseln,
            "datei-verschluesseln": cmd_datei_verschluesseln, "datei-entschluesseln": cmd_datei_entschluesseln,
            "datei-funk": cmd_datei_funk, "kanaltest-erzeugen": cmd_kanaltest_erzeugen,
            "kanaltest-auswerten": cmd_kanaltest_auswerten, "bund-erzeugen": cmd_bund_erzeugen,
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
        _say(f"Fehler: {e}"); return 1
    except Exception as e:                                # Krypto-/Decodierfehler u. a. – immer verständlich melden
        _say(f"Fehler ({type(e).__name__}): {e}"); return 1


def gui_main():
    from tropfen.gui.app import run
    run({"--einfach": "einfach", "--erweitert": "erweitert"}.get(sys.argv[1]) if len(sys.argv) == 2 else None)


if __name__ == "__main__":
    sys.exit(main())
