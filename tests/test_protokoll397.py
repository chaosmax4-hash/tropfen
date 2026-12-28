"""3.9.7: Protokoll und zuletzt benutzte Dateien – nur auf Wunsch, nur verschlüsselt (data/protokoll.py, gui/protokolldlg.py). Braucht einen Bildschirm (xvfb-run)."""
import json, os, shutil, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="protokoll397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tropfen.core import kdf, s3 as S3
from tropfen.data import kontakte, protokoll, sync, tresor
from tropfen.data.config import load_config, save_config
kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2; tresor.KDF_T, tresor.KDF_M = 1, 8192      # die langsame Ableitung prüfen andere Tests
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
ORT = os.path.join(D, "cfg"); folder = os.path.join(ORT, kontakte.DIR_NAME); PW = "treppe wolke geige salz mond 7"; P = os.path.join(ORT, "protokoll.trpk")
def setz(**k): save_config(dict(load_config(), **k))
arten = lambda: [e["art"] for e in protokoll.lesen(ORT)]
setz(updates="aus", hinweis_gesehen=True, sprache="de"); kontakte.save("Anna", "Anna-S1 mit Wolke 7", "Kätzchen und Treppe 2", "drei mal Drei mit Geige", "", folder=folder); tresor.einrichten(ORT, passwort=PW); tresor.sperren(ORT); tresor.oeffnen(PW, ORT)
ok(not os.path.exists(P) and protokoll.lesen(ORT) == [], "von sich aus schreibt Tropfen nichts mit")
setz(protokoll=True); tresor.sperren(ORT, "Der Bildschirm wurde gesperrt."); [tresor.oeffnen("falsch", ORT) for _ in range(2)]; tresor.oeffnen(PW, ORT); l = protokoll.lesen(ORT)
ok([(e["art"], e["text"]) for e in l] == [("auf", "mit dem Passwort"), ("falsch", "2"), ("zu", "Der Bildschirm wurde gesperrt.")] and abs(l[0]["t"] - time.time()) < 5, "eingeschaltet: gesperrt und warum, falsche Versuche, womit entsperrt wurde")
kontakte.save("Bert", "B1x lang genug hier", "B2x lang genug hier", "B3x lang genug hier", "", folder=folder); kontakte.delete("Bert", folder); protokoll.eintragen("ver", "brief.txt", ORT, pfad="/a/brief.txt", bund="Anna"); ok(arten()[:2] == ["bund_weg", "bund_neu"] and protokoll.zuletzt(5, ORT) == [], "Schlüsselbunde: gespeichert und gelöscht; Dateien erst mit dem zweiten Haken")
setz(protokoll_dateien=True)
for p in ("/a/brief.txt", "/a/film.mkv", "/a/brief.txt"): protokoll.eintragen("ver", os.path.basename(p), ORT, pfad=p, bund="Anna")
z = protokoll.zuletzt(5, ORT); ok([e["pfad"] for e in z] == ["/a/brief.txt", "/a/film.mkv"] and z[0]["bund"] == "Anna", "zuletzt benutzte Dateien: das Neueste zuerst, jede nur einmal")
roh = open(P, "rb").read(); ok(b"brief" not in roh and b"Anna" not in roh and roh.startswith(tresor.MAGIC), "auf der Platte liegt es verschlüsselt")
C = os.path.join(D, "cloud"); os.makedirs(C); other = os.path.join(D, "zwei", kontakte.DIR_NAME); kontakte.save("Carla", "C1x lang genug hier", "C2x lang genug hier", "C3x lang genug hier", "", folder=other); SPW = "gemeinsames Sync-Passwort mit Treppe und Wolke"
sync.sync_once(sync.FolderTarget(C), SPW, other); sync.sync_once(sync.FolderTarget(C), SPW, folder); ok(protokoll.lesen(ORT)[0]["art"] == "sync" and "1 neu" in protokoll.lesen(ORT)[0]["text"], "Geräte-Sync, der etwas geändert hat")
alles = json.dumps([{k: v for k, v in e.items() if k != "art"} for e in protokoll.lesen(ORT)], ensure_ascii=False); ok(not any(x in alles for x in (PW, "falsch", SPW, "Wolke 7", "B1x")), "nie darin: Schlüssel, Passwörter, auch nicht die falschen")
for i in range(protokoll.MAX + 5): protokoll._WARTEN.append(dict(t=1, art="auf", text=str(i)))
protokoll.eintragen("auf", "voll", ORT); ok(len(protokoll.lesen(ORT)) <= protokoll.MAX, "höchstens 1000 Einträge"); protokoll.leeren(ORT); ok(arten() == ["leer"], "geleert – und auch das steht darin")
with open(P, "r+b") as f: f.seek(60); f.write(b"XX")
ok(protokoll.lesen(ORT) == [], "beschädigt: fängt neu an"); protokoll.eintragen("auf", "x", ORT); ok(arten() == ["auf"], "und schreibt weiter")
tresor.ausschalten(ORT); ok(not os.path.exists(P), "Schutz ausgeschaltet: Das Protokoll ist gelöscht"); protokoll.eintragen("auf", "x", ORT); ok(not os.path.exists(P), "ohne Schutz wird nichts mitgeschrieben"); protokoll._WARTEN.clear()

# ---------------------------------------------------------------- Oberfläche
setz(protokoll=False, protokoll_dateien=False, stand=2026010100); from tkinter import filedialog, messagebox
from tropfen.gui import app as M, protokolldlg; a = M.App(); a.update(); fragen = []; messagebox.showinfo = lambda *x, **k: fragen.append(x[1]) or "ok"; messagebox.askyesno = lambda *x, **k: fragen.append(x[1]) or True
def warten(bis, zeit=60):
    t = time.time() + zeit
    while time.time() < t and not bis(): a.update(); time.sleep(0.01)
    return bis()
S = a.protokoll_schalter; S.an.set(True); S._um(); ok(not S.an.get() and "geschützt sein" in fragen[-1], "Haken ohne „Schützen…“: sagt, was dafür nötig ist"); tresor.einrichten(ORT, passwort=PW)
S.an.set(True); S._um(); S.dateien.set(True); S._um(); c = load_config(); ok(c.get("protokoll") and c.get("protokoll_dateien") and str(S.knopf.cget("state")) == "normal", "mit Schutz: beide Haken gehen und sind gemerkt")
a.kontakte_refresh(select="Anna"); a.kontakt_use(); a.update(); src = os.path.join(D, "urlaub.txt"); open(src, "w").write("Strand " * 500); filedialog.asksaveasfilename = lambda **k: k["initialdir"] + "/" + k["initialfile"]; a.file_encrypt(src); warten(lambda: not a._busy_flag)
def texte(w): return ([str(w.cget("text"))] if "text" in w.keys() else []) + [t for k in w.winfo_children() for t in texte(k)]
t = texte(a.verlauf.halter); ok(any("urlaub.txt" in x and "Anna" in x for x in t) and "Noch einmal verschlüsseln…" in t, "Seite „Dateien“: die Datei steht unter „Zuletzt benutzte Dateien“")
gerufen = []; echt = a.file_encrypt; a.file_encrypt = lambda p=None: gerufen.append((p, a._bund_name())); a.kontakte_refresh(select=""); a.kontakt.set(M.BUND_STANDARD); a.kontakt_use(); e = protokoll.zuletzt(1, ORT)[0]; protokolldlg.noch_einmal(a, e); ok(gerufen == [(src, "Anna")], "„Noch einmal“: dieselbe Datei mit demselben Schlüsselbund"); a.file_encrypt = echt
os.rename(src, src + ".weg"); protokolldlg.noch_einmal(a, e); ok("gibt es dort nicht mehr" in a.status.get() and len(gerufen) == 1, "die Datei ist verschoben: klarer Satz")
w = protokolldlg.oeffnen(a); a.update(); zeilen = [w.tab.item(i, "values") for i in w.tab.get_children()]; ok(any(z[1] == "Verschlüsselt" and "urlaub.txt" in z[2] for z in zeilen) and any(z[1] == "Schlüsselbund gespeichert" or z[1] == "Verschlüsselt" for z in zeilen), f"Fenster „Protokoll“: {len(zeilen)} Zeilen"); w.leeren(); a.update()
ok(len(w.tab.get_children()) == 1 and a.verlauf.karte is None, "leeren: auch die Liste auf der Seite „Dateien“ ist weg"); w.destroy(); S.an.set(False); S._um(); ok(not os.path.exists(P) and "löschen" in fragen[-1] and not load_config().get("protokoll_dateien"), "ausschalten löscht alles")
ok(load_config().get("stand") == M.STAND, "neuer Stand gemerkt (für „Update eingespielt“)"); a.destroy(); shutil.rmtree(D, ignore_errors=True)
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
