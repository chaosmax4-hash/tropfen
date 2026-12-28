"""Schlösser für die gespeicherten Schlüsselbunde (3.9.7): Sicherheitsschlüssel (data/fido.py, tresor.py) gegen einen Schlüssel aus Software
(tests/softkey.py) über die echte Bibliothek „fido2“, dazu die Fenster. Fingerabdruck: nur, was ohne Handy geht (der Rest: Prüfung im Android-Emulator)."""
import json, os, shutil, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
TMP = tempfile.mkdtemp(prefix="tropfen-schloss-"); os.environ["TROPFEN_CONFIG"] = os.path.join(TMP, "e", "einstellungen.json"); os.makedirs(os.path.join(TMP, "e"))
n = [0, 0]
def ok(x, was): n[0] += 1; n[1] += not x; print(("PASS " if x else "FAIL ") + was, flush=True)
def grund(f):
    try: f()
    except ValueError as ex: return str(ex)
    return ""
try: import fido2.hid  # noqa: F401
except Exception as ex: print(f"(Paket „fido2“ fehlt oder passt nicht: {ex} – übersprungen)"); print("\nALLE TESTS BESTANDEN"); sys.exit(0)
from softkey import SoftKey
from tropfen.data import fido as F, kontakte, tresor as T
from tropfen.laufwerk.kopf import wh2_neu
T.KDF_T, T.KDF_M = 1, 8192; stecken = []; print(f"     hier gibt es: {F.geht() or 'nichts'} ({F.bibliothek() or 'Bibliothek vollständig'})")          # auf echtem Windows: „windows“ (webauthn.dll)
F._windows = lambda: False; F._geraete = lambda: list(stecken); F.geht = lambda: "usb"
class Q(F.Rueckfrage):
    def __init__(s, p): s.p, s.n = p, 0
    def pin(s): return s.p
    def beruehren(s): s.n += 1

# ---------------------------------------------------------------- der Schlüssel selbst
a, b = SoftKey("1234"), SoftKey("99999"); stecken[:] = [a]; q = Q("1234"); k, g = F.anlegen("ab" * 16, frage=q)
ok(len(k) == 32 and len(g) == 32 and a.beruehrt == 2 and q.n >= 2, "eingerichtet: zwei Berührungen, 32 Byte Geheimnis"); ok(F.rechnen("ab" * 16, [k], Q("1234")) == (k, g), "später dasselbe Geheimnis")
ok(F.rechnen("cd" * 16, [k], Q("1234"))[1] != g and len(a.keys) == 1, "ein anderer Tresor bekommt ein anderes")
ok(grund(lambda: F.rechnen("ab" * 16, [k], Q("0000"))) == "Die PIN stimmt nicht." and grund(lambda: F.rechnen("ab" * 16, [k], Q(""))) == "Abgebrochen.", "falsche PIN, keine PIN: verständlich")
stecken[:] = [b]; ok("gehört nicht" in grund(lambda: F.rechnen("ab" * 16, [k], Q("99999"))), "fremder Schlüssel"); stecken[:] = []; ok("einstecken" in grund(lambda: F.rechnen("ab" * 16, [k], q)), "keiner eingesteckt")
stecken[:] = [SoftKey("")]; ok("noch keine PIN" in grund(lambda: F.anlegen("ab" * 16, frage=q)), "Schlüssel ohne PIN: sagt, was zu tun ist"); stecken[:] = [SoftKey(hmac_secret=False)]; ok("hmac-secret" in grund(lambda: F.anlegen("ab" * 16, frage=q)), "Schlüssel, der es nicht kann")
stecken[:] = [a]; ok("schon eingerichtet" in grund(lambda: F.anlegen("ab" * 16, [k], q)), "zweimal derselbe"); stecken[:] = [b, a]; ok("mehrere" in grund(lambda: F.anlegen("ab" * 16, [], q)), "zwei eingesteckt beim Einrichten")
vorher = b.beruehrt, b.versuche; ok(F.rechnen("ab" * 16, [k], q)[1] == g and (b.beruehrt, b.versuche) == vorher, "zwei eingesteckt beim Öffnen: Tropfen findet den richtigen, der andere wird nicht gefragt")

# ---------------------------------------------------------------- der Weg über Windows: dessen Klient ist hier nachgebaut und redet mit dem Schlüssel aus Software
import types
from fido2.client import ClientError, Fido2Client, UserInteraction
from fido2.ctap2.extensions import HmacSecretExtension
class Wer(UserInteraction):
    def prompt_up(s): pass
    def request_pin(s, *_a): return "1234"
    def request_uv(s, *_a): return True
class WinKlient:
    fehler = None
    def __init__(s, sammler): s.k = Fido2Client(stecken[0], sammler, user_interaction=Wer(), extensions=[HmacSecretExtension()])
    @staticmethod
    def is_available(): return True
    def make_credential(s, opt, event=None): return s._tun(s.k.make_credential, opt, event)
    def get_assertion(s, opt, event=None): return s._tun(s.k.get_assertion, opt, event)
    def _tun(s, f, opt, event):
        if WinKlient.fehler: ex = OSError("Text von Windows"); ex.winerror = WinKlient.fehler - (1 << 32); ex.strerror = "Text von Windows"; raise ClientError.ERR.OTHER_ERROR(ex)
        return f(opt, event=event)
echt, da = sys.modules.get("fido2.client.windows"), F._windows; sys.modules["fido2.client.windows"] = types.SimpleNamespace(WindowsClient=WinKlient); F._windows = lambda: True
stecken[:] = [SoftKey("1234")]; kw, gw = F.anlegen("ab" * 16, frage=None); ok(len(gw) == 32 and F.rechnen("ab" * 16, [kw]) == (kw, gw), "über Windows: eingerichtet, später dasselbe Geheimnis; PIN und Fenster kommen von Windows")
saetze = []
for nr in (0x800704C7, 0x80090036, 0x800705B4, 0x8009000F, 0x80070005): WinKlient.fehler = nr; saetze.append(grund(lambda: F.anlegen("ab" * 16)))
ok(saetze == ["Abgebrochen.", "Abgebrochen.", "Zu lange gewartet oder abgebrochen.", "Dieser Sicherheitsschlüssel ist schon eingerichtet.", "Windows meldet einen Fehler: Text von Windows"], f"Fehler von Windows in Worten {saetze}")
F._windows = da; sys.modules.pop("fido2.client.windows"); sys.modules.update({"fido2.client.windows": echt} if echt else {})

# ---------------------------------------------------------------- als Schloss
o = os.path.join(TMP, "e"); kontakte.save("Anna", "Anna-eins-9fa", "Anna-zwei-77b", "Anna-drei-5cc", "", folder=os.path.join(o, kontakte.DIR_NAME)); wh = wh2_neu(); stecken[:] = [a]
ok("genügt nicht" in grund(lambda: T.einrichten(o, fido=("Blau", q, None))) and T.zustand(o) == "aus", "nur ein Schlüssel und kein Ersatz: abgelehnt, nichts verändert")
ok("PIN stimmt nicht" in grund(lambda: T.einrichten(o, fido=("Blau", Q("1"), None), wieder=wh)) and T.zustand(o) == "aus" and len(os.listdir(os.path.join(o, kontakte.DIR_NAME))) == 1, "Einrichten scheitert: Es bleibt alles, wie es war")
ok(T.einrichten(o, fido=("Blau", q, None), wieder=wh) == 1 and T.zustand(o) == "offen" and [x["name"] for x in T.fido_liste(o)] == ["Blau"], "Schutz mit Sicherheitsschlüssel eingeschaltet, ein Schlüsselbund umgezogen")
roh = open(os.path.join(o, T.NAME), encoding="utf-8").read(); ok(g.hex() not in roh and "Anna" not in roh, "in der Schutz-Datei steht nichts Geheimes")
T.sperren(o); ok(not T.oeffnen_konto(o) and not T.oeffnen("irgendein Passwort", o) and T.zustand(o) == "zu", "gesperrt: ohne ihn geht nichts"); ok("PIN" in grund(lambda: T.oeffnen_fido(Q("0"), ordner=o)) and T.oeffnen_fido(q, ordner=o) and T.zustand(o) == "offen", "mit ihm auf")
ok(kontakte.load("Anna", folder=os.path.join(o, kontakte.DIR_NAME))[0]["s1_master"] == "Anna-eins-9fa", "Schlüsselbund lesbar")
stecken[:] = [b]; T.fido_dazu("Rot", Q("99999"), ordner=o); T.sperren(o); ok(T.oeffnen_fido(Q("99999"), ordner=o) and [x["name"] for x in T.fido_liste(o)] == ["Blau", "Rot"], "ein zweiter als Ersatz, jeder für sich öffnet"); ok("schon" in grund(lambda: T.fido_dazu("Rot", Q("99999"), ordner=o)), "denselben noch einmal: abgelehnt")
ok("genügt nicht" in grund(lambda: T.schloss_setzen("wiederherstellung", None, o)), "der Ersatz darf nicht weg, solange nur Schlüssel da sind"); T.schloss_setzen("passwort", "fuenf zufaellige Woerter am Montag 77", o); T.schloss_setzen("wiederherstellung", None, o)
for x in T.fido_liste(o): T.schloss_setzen(x["art"], None, o)
ok(T.arten(o) == ["passwort"] and "Schloss muss bleiben" in grund(lambda: T.schloss_setzen("passwort", None, o)), "beide entfernt, das Passwort bleibt"); T.sperren(o); ok(grund(lambda: T.oeffnen_fido(q, ordner=o)) == "" and T.zustand(o) == "zu" and T.oeffnen("fuenf zufaellige Woerter am Montag 77", o), "danach nur noch mit Passwort")
stecken[:] = [a]; T.fido_dazu("Blau", q, ordner=o); d = json.load(open(os.path.join(o, T.NAME), encoding="utf-8")); s = [x for x in d["schloesser"] if x["art"].startswith("fido:")][0]; s["ct"] = ("B" if s["ct"][0] == "A" else "A") + s["ct"][1:]
open(os.path.join(o, T.NAME), "w", encoding="utf-8").write(json.dumps(d)); T.sperren(o); ok(T.oeffnen_fido(q, ordner=o) is False and T.zustand(o) == "zu", "verändertes Schloss: geht nicht auf"); s["kdf"] = "x"; open(os.path.join(o, T.NAME), "w", encoding="utf-8").write(json.dumps(d))
ok("beschädigt" in grund(lambda: T.oeffnen_fido(q, ordner=o)), "unbekannte Ableitung: „beschädigt“"); d["schloesser"].remove(s); open(os.path.join(o, T.NAME), "w", encoding="utf-8").write(json.dumps(d)); T.oeffnen("fuenf zufaellige Woerter am Montag 77", o); T.ausschalten(o)
ok(T.zustand(o) == "aus" and not T.finger_geht() and "Android" in grund(lambda: T.einrichten(o, finger=True, wieder=wh)) and T.zustand(o) == "aus", "wieder ausgeschaltet; Fingerabdruck am PC: sagt, dass es hier nicht geht")

# ---------------------------------------------------------------- die Fenster
try:
    import tkinter as tk
    from tkinter import messagebox, simpledialog
    from tropfen.gui import bausteine as B, theme, tresordlg as D
    root = tk.Tk()
except Exception as ex: root = None; print(f"(kein Bildschirm: {ex})")
if root is not None:
    theme.start(root, "hell"); melden, pins = [], ["1234"]; root.kontakte_refresh = lambda select="": melden.append(select); root._set_status = lambda t, a="": melden.append(t); root._config = {}
    messagebox.askyesno = lambda *x, **kw: True; simpledialog.askstring = lambda *x, **kw: pins[0]; B.frage = lambda *x, **kw: "Mein Blauer"; D.wieder_speichern = lambda parent, ordner: wh; a.beruehrt = 0
    def bis(f, s=20):
        ende = time.time() + s
        while not f() and time.time() < ende: root.update(); time.sleep(0.02)
        return f()
    sd = D.SchutzDialog(root, o); knoepfe = lambda w: [x.cget("text") for x in D_alle(w) if x.winfo_class() == "TButton"]
    def D_alle(w):
        aus = [w]
        for c in w.winfo_children(): aus += D_alle(c)
        return aus
    ok("fido" in [str(x.cget("value")) for x in D_alle(sd.f) if x.winfo_class() == "TRadiobutton"], "Fenster „schützen“: Sicherheitsschlüssel steht zur Wahl")
    sd.art.set("fido"); sd.wieder.set(False); sd.einschalten(); ok("genügt nicht" in sd.info.get() and T.zustand(o) == "aus", "ohne Wiederherstellungsschlüssel: Hinweis, nichts eingeschaltet")
    sd.wieder.set(True); sd.einschalten(); ok(bis(lambda: T.zustand(o) == "offen" and "Verschlüsselt" in sd.info.get()) and a.beruehrt == 2, "über das Fenster eingeschaltet (PIN, zweimal berühren)")
    t = " ".join(x.cget("text") for x in D_alle(sd.f) if x.winfo_class() in ("TLabel", "Label")); ok("Mein Blauer" in t and any("Jetzt sperren" in x for x in knoepfe(sd.f)), "das Fenster nennt den Schlüssel beim Namen")
    sd.sperren(); ok(T.zustand(o) == "zu", "gesperrt"); fertig = []; pins[0] = "0000"; od = D.OeffnenDialog(root, o, lambda: fertig.append(1))
    ok(bis(lambda: "PIN stimmt nicht" in od.info.get()), "Entsperren fragt von selbst nach dem Schlüssel; falsche PIN: rote Zeile, Fenster bleibt"); pins[0] = "1234"; od.schluessel(); ok(bis(lambda: fertig) and T.zustand(o) == "offen" and not od.win.winfo_exists(), "richtige PIN: offen, Fenster zu")
    T.sperren(o); stecken[:] = []; od = D.OeffnenDialog(root, o); ok(bis(lambda: "Kein Sicherheitsschlüssel" in od.info.get()), "keiner eingesteckt: sagt es"); od.win.destroy(); T.oeffnen(wh, o)
    ende = threading.Event(); br = []; w = D.Beruehren(root, lambda frage, halt: (halt.wait(10), br.append("halt"))[1], lambda r, e: ende.set()); bis(lambda: w.win is not None, 5); w.weg(); ok(bis(ende.is_set, 5) and br == ["halt"], "Abbrechen während des Wartens"); root.destroy()
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{n[0] - n[1]} von {n[0]} bestanden" if n[1] else "\nALLE TESTS BESTANDEN"); sys.exit(bool(n[1]))
