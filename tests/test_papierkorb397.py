"""Papierkorb für Schlüsselbunde (30 Tage) und die letzten 5 Fassungen des Sync-Tresors: löschen, überschreiben, Geräte-Sync, Schutz an/gesperrt/aus,
zurückholen, endgültig löschen, Kommandozeile."""
import contextlib, io, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
T = tempfile.mkdtemp(prefix="papierkorb397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(T, "cfg", "einstellungen.json"); os.environ["HOME"] = T
from tropfen import cli
from tropfen.data import kontakte as K, papierkorb as P, sync as S, tresor as TR
fails = n = 0
def ok(c, was):
    global fails, n
    n += 1; fails += not c; print(("PASS " if c else "FAIL ") + was, flush=True)
def fehler(f):
    try: f(); return ""
    except Exception as e: return f"{type(e).__name__}: {e}"
def geraet(name): d = os.path.join(T, name, "schluesselbuende"); os.makedirs(d); return d
def alles(d): return b"".join(open(os.path.join(a, f), "rb").read() for a, _b, fs in os.walk(os.path.dirname(d)) for f in fs)
wer = lambda d: [x[0] for x in K.list_all(d)]
korb = lambda d, **kw: [(x["name"], x["grund"]) for x in P.liste(d, **kw)]
TAG = P.TAG_MS

# ---------------------------------------------------------------- löschen und überschreiben
A = geraet("a"); K.save("Anna", "A1-eins", "A2", "A3", "Foto", "Beispiel", folder=A); K.save("Bert", "B1", "B2", "B3", "", folder=A)
ok(P.liste(A) == [] and P.anzahl(A) == 0, "am Anfang leer")
ok(K.delete("anna", A) and wer(A) == ["Bert"] and korb(A) == [("Anna", "geloescht")], "gelöscht: liegt im Papierkorb"); x = P.liste(A)[0]
ok(x["noch"] == 30 and "Anna" not in "".join(os.listdir(P.ordner(A))), "bleibt 30 Tage, der Dateiname verrät keinen Namen")
ok(P.zurueck(x["id"], A) == "Anna" and wer(A) == ["Anna", "Bert"] and P.anzahl(A) == 0 and K.load("Anna", A)[0]["extra_text"] == "Foto", "zurückgeholt: alles wieder da, auch der Zusatzschlüssel")
ok(json.loads(K.text_lesen(K.list_all(A)[0][2])).get("herkunft") == "Beispiel", "auch die Herkunft bleibt")
K.save("anna", "A1-neu", "A2", "A3", "Foto", folder=A)
ok(wer(A) == ["Anna", "Bert"] and korb(A) == [("Anna", "ersetzt")] and K.load("Anna", A)[0]["s1_master"] == "A1-neu", "überschrieben: der alte liegt im Papierkorb")
K.save("Anna", "A1-neu", "A2", "A3", "Foto", folder=A); ok(P.anzahl(A) == 1, "noch einmal dasselbe gespeichert: kein Eintrag")
ok(P.zurueck(P.liste(A)[0]["id"], A) == "Anna (2)" and K.load("Anna (2)", A)[0]["s1_master"] == "A1-eins" and K.load("Anna", A)[0]["s1_master"] == "A1-neu", "den Namen gibt es inzwischen anders: kommt als „Anna (2)“ zurück")
K.delete("Bert", A); K.save("Bert", "B1", "B2", "B3", "", folder=A); ok(P.zurueck(P.liste(A)[0]["id"], A) == "Bert" and wer(A).count("Bert") == 1 and P.anzahl(A) == 0, "gibt es ihn schon genauso, wird nur der Eintrag aufgeräumt")
lang = "Ein sehr langer Name für eine Gruppe mit genau sechzig Zeich"; ok(len(lang) == 60, "(Name mit 60 Zeichen)")
K.save(lang, "1", "2", "3", "", folder=A); K.delete(lang, A); K.save(lang, "9", "2", "3", "", folder=A); name = P.zurueck(P.liste(A)[0]["id"], A)
ok(name.endswith("(2)") and len(name) <= 60 and K.load(name, A)[0]["s1_master"] == "1", "langer Name: passt mit „(2)“ noch in die Grenze"); K.delete(lang, A); K.delete(name, A); P.leeren(A)

# ---------------------------------------------------------------- 30 Tage
K.delete("Anna (2)", A); jetzt = P.liste(A)[0]["zeit"]
ok(P.liste(A, now=jetzt + 29 * TAG)[0]["noch"] == 1 and P.liste(A, now=jetzt + 30 * TAG)[0]["noch"] == 1, "am letzten Tag ist er noch da")
ok(P.liste(A, now=jetzt + 30 * TAG + 1) == [] and P.anzahl(A) == 0, "danach verschwindet er von selbst")
K.save("Uhr", "U1", "U2", "U3", "", folder=A); b = json.loads(K.text_lesen(K._file_for("Uhr", A))); P.hinein(b, "geloescht", A, now=4102444800000)        # Uhr stand auf 2100
ok(korb(A, now=jetzt) == [("Uhr", "geloescht")] and P.liste(A, now=jetzt)[0]["zeit"] == jetzt and P.liste(A, now=jetzt + 31 * TAG) == [], "Uhr ging vor: zählt ab jetzt, bleibt nicht für immer"); K.delete("Uhr", A); P.leeren(A)
for i in range(P.MAX + 3): P.hinein(dict(b, name=f"N{i}"), "geloescht", A, now=jetzt + i)
ok(P.anzahl(A) == P.MAX and P.liste(A, now=jetzt + 500)[0]["name"] == f"N{P.MAX + 2}", "höchstens 200, die ältesten gehen zuerst")
ok(P.leeren(A) == P.MAX and os.listdir(P.ordner(A)) == [], "Papierkorb leeren"); K.delete("Bert", A); P.endgueltig(P.liste(A)[0]["id"], A)
ok(P.anzahl(A) == 0 and b"B1" not in alles(A), "endgültig löschen: nichts bleibt"); ok("KeyError" in fehler(lambda: P.zurueck("w_1_x", A)), "unbekannter Eintrag: klarer Fehler")
echt, P.tresor.schreiben = P.tresor.schreiben, lambda *a, **k: (_ for _ in ()).throw(OSError(28, "No space left on device"))
ok("OSError" in fehler(lambda: K.delete("Anna", A)) and "Anna" in wer(A) and "OSError" in fehler(lambda: K.save("Anna", "x", "y", "z", "", folder=A)), "kein Platz für den Papierkorb: nichts wird gelöscht"); P.tresor.schreiben = echt
ok(K.load("Anna", A)[0]["s1_master"] == "A1-neu", "und nichts überschrieben")
open(os.path.join(P.ordner(A), "w_1700000000000_00000000.json"), "w").write("kaputt"); open(os.path.join(P.ordner(A), "fremd.txt"), "w").write("x")
ok(P.liste(A, now=1700000000000 + TAG) == [] and os.path.exists(os.path.join(P.ordner(A), "fremd.txt")), "Beschädigtes und Fremdes stört nicht"); P.leeren(A)

# ---------------------------------------------------------------- mit eingeschaltetem Schutz
d = os.path.dirname(A); K.save("Cara", "Cara-geheim-1", "C2", "C3", "", folder=A); K.delete("Cara", A)
ok(b"Cara-geheim-1" in alles(A), "(ohne Schutz liegt er lesbar da)"); TR.einrichten(d, passwort="langes-pferd-stapelt-batterien-77")
ok(b"Cara" not in alles(A) and korb(A) == [("Cara", "geloescht")], "Schutz an: der Papierkorb wird mit verschlüsselt")
K.save("Anna", "Anna-geheim-9", "A2", "A3", "", folder=A); ok(korb(A)[0] == ("Anna", "ersetzt") and b"Anna" not in alles(A) and b"A1-neu" not in alles(A), "auch Neues kommt verschlüsselt hinein")
p = [os.path.join(P.ordner(A), f) for f in os.listdir(P.ordner(A)) if f.endswith(".trpk")]; ziel = os.path.join(A, "p_" + "0" * 24 + ".trpk"); shutil.copy(p[0], ziel)
ok(wer(A) == ["Anna"] and any("beschädigt" in g for _f, g, _n in K.kaputte(A)), "ein Eintrag lässt sich nicht als gespeicherter Schlüsselbund unterschieben"); os.remove(ziel)
TR.sperren(d); ok("TresorZu" in fehler(lambda: P.liste(A)) and P.anzahl(A) == 2 and "TresorZu" in fehler(lambda: P.zurueck(os.path.splitext(os.path.basename(p[0]))[0], A)), "gesperrt: nichts zu lesen, die Anzahl schon")
ok(P.aufraeumen(A, now=P._dateien(A)[0][0] + 31 * TAG) == 2 and P.anzahl(A) == 0, "auch gesperrt verschwindet Altes nach 30 Tagen")
TR.oeffnen("langes-pferd-stapelt-batterien-77", d); K.delete("Anna", A); TR.ausschalten(d); ok(P.zurueck(P.liste(A)[0]["id"], A) == "Anna" and K.load("Anna", A)[0]["s1_master"] == "Anna-geheim-9", "Schutz aus: der Papierkorb ist noch da")

# ---------------------------------------------------------------- Geräte-Sync: Papierkorb auf jedem Gerät, die letzten 5 Fassungen
S.KDF_T, S.KDF_M = 1, 8192; PW = "treppe-wolke-geige-salz-mond"; ort = S.FolderTarget(os.path.join(T, "cloud")); os.makedirs(ort.folder)
G, H = geraet("g"), geraet("h"); K.save("Anna", "S1-anna", "2", "3", "", folder=G); K.save("Bert", "S1-bert", "2", "3", "", folder=G); S.sync_once(ort, PW, G); S.sync_once(ort, PW, H)
ok(wer(H) == ["Anna", "Bert"] and P.anzahl(H) == 0 and S.fassungen(G) == [], "zwei Geräte, erster Abgleich: nichts im Papierkorb, noch keine ältere Fassung")
K.delete("Bert", G); K.save("Anna", "S1-anders", "2", "3", "", folder=G); S.sync_once(ort, PW, G); st = S.sync_once(ort, PW, H)
ok(wer(H) == ["Anna"] and st["geloescht"] == 1 and st["geaendert"] == 1 and sorted(korb(H)) == [("Anna", "sync-ersetzt"), ("Bert", "sync")], "vom Geräte-Sync gelöscht und ersetzt: liegt dort im Papierkorb")
bert = next(x for x in P.liste(H) if x["name"] == "Bert"); P.zurueck(bert["id"], H); S.sync_once(ort, PW, H); S.sync_once(ort, PW, G)
ok(wer(G) == wer(H) == ["Anna", "Bert"] and K.load("Bert", G)[0]["s1_master"] == "S1-bert", "auf einem Gerät zurückgeholt: nach dem Abgleich wieder auf allen")
ok(len(S.fassungen(G)) == 1 and len(S.fassungen(H)) == 1 and b"S1-" not in b"".join(open(x["pfad"], "rb").read() for x in S.fassungen(G)), "beim Überschreiben am Ablageort bleibt die alte Fassung hier, verschlüsselt")
f = S.fassungen(G)[0]["id"]; v = S.fassung_vergleich(f, PW, G); ok(v == {"fehlt": [], "anders": ["Anna"], "gleich": 1} and K.load("Anna", G)[0]["s1_master"] == "S1-anders", "Vergleich sagt, was sie zurückbrächte, und ändert nichts")
K.delete("Bert", G); vorher = P.anzahl(G); r = S.fassung_zurueck(f, PW, G)
ok(r == {"fehlt": ["Bert"], "anders": ["Anna"], "gleich": 0} and K.load("Anna", G)[0]["s1_master"] == "S1-anna" and P.anzahl(G) == vorher + 1, "Fassung zurückgeholt: Fehlendes und Geändertes, das jetzige liegt im Papierkorb")
S.sync_once(ort, PW, G); S.sync_once(ort, PW, H); ok(K.load("Anna", H)[0]["s1_master"] == "S1-anna" and wer(H) == ["Anna", "Bert"], "und wandert beim Abgleich auf das andere Gerät")
ok("Falsches Sync-Passwort" in fehler(lambda: S.fassung_vergleich(f, "falsch", G)) and "nicht mehr" in fehler(lambda: S.fassung_zurueck("1-x", PW, G)), "falsches Passwort und unbekannte Fassung: klare Meldung")
for i in range(7): K.save("Anna", f"runde-{i}", "2", "3", "", folder=G); S.sync_once(ort, PW, G)
zeiten = [x["zeit"] for x in S.fassungen(G)]; ok(len(zeiten) == 5 and zeiten == sorted(zeiten, reverse=True) and S.fassung_vergleich(S.fassungen(G)[0]["id"], PW, G)["anders"] == ["Anna"], "es bleiben genau die letzten 5")
S.sync_once(ort, PW, G); ok([x["zeit"] for x in S.fassungen(G)] == zeiten, "nichts geändert: keine neue Fassung")

# ---------------------------------------------------------------- Kommandozeile
def tropfen(*a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): rc = cli.main(list(a))
    return rc, o.getvalue(), e.getvalue()
rc, o, _e = tropfen("papierkorb"); ok(rc == 0 and "leer" in (o + _e), "papierkorb: leer")
K.save("Zoe", "Z1-geheim", "Z2", "Z3", ""); K.save("Yan", "Y1-geheim", "Y2", "Y3", ""); K.delete("Zoe"); K.delete("Yan")
rc, o, _e = tropfen("papierkorb"); ok(rc == 0 and "1" in o and "Yan" in o and "Zoe" in o and "geheim" not in o + _e and "noch 30 Tage" in o, "papierkorb: Liste mit Nummer, Name, Grund und Rest – ohne Schlüssel")
rc, o, _e = tropfen("papierkorb", "--zurueck", "2"); ok(rc == 0 and wer(None) == ["Zoe"], "papierkorb --zurueck 2")
rc, o, _e = tropfen("papierkorb", "--zurueck", "7"); ok(rc != 0 and "7" in _e, "falsche Nummer: klare Meldung")
rc, o, _e = tropfen("papierkorb", "--weg", "1"); ok(rc == 0 and P.anzahl() == 0, "papierkorb --weg 1")
tropfen("sync", "--ordner", ort.folder, "--passwort", PW); K.delete("Anna"); tropfen("sync", "--ordner", ort.folder, "--passwort", PW)
rc, o, _e = tropfen("sync", "--fassungen"); ok(rc == 0 and o.count("\n") >= 1 and "1" in o, "sync --fassungen: Liste")
rc, o, _e = tropfen("sync", "--fassung", "1", "--passwort", PW); ok(rc == 0 and "Anna" in wer(None) and "Anna" in o + _e, "sync --fassung 1: holt Anna zurück")
shutil.rmtree(T); print(f"\n{fails} FEHLER" if fails else f"\nALLE {n} OK"); sys.exit(1 if fails else 0)
