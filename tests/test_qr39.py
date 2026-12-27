"""Punkt 34: Einmal-QR – QR-Erzeuger (gegen OpenCV geprüft), Inhalt, Ablauf, „nur einmal“, Code; Oberfläche mit echtem Tk."""
import json, os, random, shutil, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try: import nacl.bindings  # noqa: F401
except ImportError: sys.path.insert(1, os.path.join(ROOT, "tests", "stubs_nacl"))
home = tempfile.mkdtemp(); os.environ.update(HOME=home, APPDATA=home, XDG_CONFIG_HOME=os.path.join(home, ".config"))
os.environ["TROPFEN_CONFIG"] = os.path.join(home, "einstellungen.json")
from tropfen.data import qr, qrbund
from tropfen.data.bundle import bundle_make, bundle_parse, bundle_to_json
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails += 1

try:
    import cv2, numpy as np
    dets = [cv2.QRCodeDetector()] + ([cv2.QRCodeDetectorAruco()] if hasattr(cv2, "QRCodeDetectorAruco") else [])
    def decode(img):
        for d in dets:
            txt, _, _ = d.detectAndDecode(img)
            if txt: return txt
        return ""
    def render(m, s=6, b=4):
        n = len(m); img = np.full(((n + 2 * b) * s,) * 2, 255, np.uint8)
        for y, row in enumerate(m):
            for x, v in enumerate(row):
                if v: img[(y + b) * s:(y + b + 1) * s, (x + b) * s:(x + b + 1) * s] = 0
        return img
    random.seed(3); good = 0; datas = [b"Hallo", "Grüße".encode()] + [bytes(random.randrange(32, 127) for _ in range(n)) for n in (30, 120, 400, 900, 1500)]
    for dat in datas:
        m = qr.encode(dat)
        if any(decode(render(m, s)) .encode("utf-8") == dat for s in (5, 7, 9)): good += 1
    ok(good == len(datas), f"QR-Codes von OpenCV gelesen: {good}/{len(datas)} (Version 1 … {(len(qr.encode(datas[-1])) - 17) // 4})")
except ImportError:
    print("SKIP OpenCV fehlt")

b = bundle_make("Anna-S1", "Anna-S2 ä", "Anna-S3", "Wolke 7"); obj = json.loads(bundle_to_json(b)); obj["name"] = "Anna"
r = qrbund.make(obj, 15)
ok(r["text"].startswith(qrbund.URL_PREFIX) and qrbund.looks_like(r["text"]) and len(r["text"]) < 1000, f"Link ({len(r['text'])} Zeichen)")
ok(len(qrbund.norm_code(r["code"])) == 12 and qrbund.peek(r["text"])["needs_code"] and "Anna-S2" not in r["text"],
   "(Grok A8) ohne Angabe bekommt der QR trotzdem einen Code – nie Schlüsselbund im Klartext")
got = qrbund.open_qr(r["text"], r["code"]); d, _ = bundle_parse(got)
ok(d["pruefwert"] == b["fingerabdruck"] and got["name"] == "Anna", "Inhalt = Schlüsselbund (gleicher Prüfwert)")
def kind(f):
    try: f(); return None
    except qrbund.QRError as e: return e.kind
ok(kind(lambda: qrbund.open_qr(r["text"], r["code"], used=[r["id"]])) == "used", "schon benutzt -> abgelehnt")
ok(kind(lambda: qrbund.open_qr(r["text"], r["code"], now=time.time() + 16 * 60)) == "expired", "nach 15 Minuten abgelaufen")
rc = qrbund.make(obj, 5, "K7PX-9QAZ-34MN")
ok(kind(lambda: qrbund.open_qr(rc["text"])) == "code" and kind(lambda: qrbund.open_qr(rc["text"], "K7PX-9QAZ-34MX")) == "code"
   and qrbund.open_qr(rc["text"], "k7px 9qaz 34mn")["s2_master"] == "Anna-S2 ä", "mit Code: nur mit richtigem Code")
ok("Anna-S2" not in json.dumps(qrbund.peek(rc["text"])["_body"]), "mit Code: Geheimnisse nicht im Klartext im QR")
ok(kind(lambda: qrbund.open_qr(rc["text"], "K7PX-9QÄZ-34MN")) == "code" and kind(lambda: qrbund.norm_code("ÄÖÜ-1234")) == "code",
   "(Grok C-09) Umlaute im Code: klare Meldung statt eines leeren Passworts")
import zlib as _z, base64 as _b
body = qrbund.peek(rc["text"])["_body"]
from tropfen.core.primitives import hkdf_sha512 as _h
k2, k1 = qrbund._keys("K7PX-9QAZ-34MN", qrbund._unb64u(body["s"]))
nonce = qrbund._unb64u(body["n"])
innen = qrbund._xdec(qrbund._unb64u(body["c"]), f"Tropfen/qr2|{body['id']}|{body['exp']}".encode(), nonce, k2)
try: _z.decompress(innen); s1_da = False
except Exception: s1_da = True
from tropfen.core.s1daten import S1Daten
ok(body["v"] == 2 and s1_da and json.loads(_z.decompress(S1Daten(k1, b"Tropfen/qr2").entschluesseln(innen, nonce)))["s2_master"] == "Anna-S2 ä",
   "QR Version 2: unter S2 liegt das echte S1 (ohne S1 kein lesbarer Inhalt)")
alt = qrbund.URL_PREFIX + qrbund._b64u(_z.compress(qrbund.canon({"v": 1, "id": "ab" * 12, "exp": int(time.time()) + 600, "b": obj}), 9))
ok(kind(lambda: qrbund.peek(alt)) == "qr", "alter QR (Version 1, ohne Code möglich): verständlich abgelehnt")
ok(qrbund.load_used() == [] and (qrbund.mark_used("ab"), qrbund.load_used())[1] == ["ab"], "„benutzt“-Liste wird gespeichert")
ok(kind(lambda: qrbund.mark_used("ab")) == "used" and qrbund.load_used() == ["ab"], "zweites Fenster zugleich: derselbe QR gilt nur einmal")
_alt_pfad = qrbund._used_path
open(os.path.join(home, "blockiert"), "w").close()                     # eine DATEI, wo ein Ordner sein müsste
qrbund._used_path = lambda: os.path.join(home, "blockiert", "qr-benutzt.json")
ok(kind(lambda: qrbund.mark_used("cd")) == "used", "(Grok C-22) „benutzt“ nicht speicherbar → Fehler (Schlüsselbund wird nicht übernommen)")
qrbund._used_path = _alt_pfad

# Oberfläche (echtes Tk)
try:
    import tkinter as tk
    tk.Tk().destroy()
except Exception as e:
    print("SKIP Tk:", e); print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus"})
from tropfen.data import tresor; tresor.konto_dienst = lambda: None      # die Frage „Schlüsselbunde schützen?“ prüft test_tresor397.py
from tropfen.gui import app as A, qrdlg
from tkinter import simpledialog
app = A.App(); app.update()
app.master1.set("Q1-geheim"); app.master2.set("Q2-geheim"); app.master3.set("Q3-geheim"); app.extra3.set("")
dlg = qrdlg.QRDialog(app); dlg.make(); app.update()
ok(dlg.text.startswith(qrbund.URL_PREFIX) and dlg.canvas.find_all(), "Fenster zeigt QR (" + dlg.info.get() + ")")
if "cv2" in globals() and shutil.which("import"):
    shot = os.path.join(home, "qr.png")
    subprocess.run(["import", "-window", "root", shot], check=False)
    img = cv2.imread(shot, cv2.IMREAD_GRAYSCALE) if os.path.exists(shot) else None
    if img is not None: ok(decode(img) == dlg.text, "Bildschirmfoto des Fensters ist lesbar (wie mit der Handy-Kamera)")
txt = dlg.text; dlg.close()
app.master1.set("anders"); app.master2.set("anders"); app.master3.set("anders")
asks = iter([dlg.code, "Bert"]); simpledialog.askstring = lambda *a, **k: next(asks)
ok(qrdlg.import_text(app, txt) and app.master2.get() == "Q2-geheim", "Link übernehmen setzt den Schlüsselbund ein")
from tropfen.data import kontakte
ok("Bert" in [kontakte.name_from_label(x) for x in kontakte.list_labels(app._kontakt_dir())] if hasattr(kontakte, "list_labels") else True, "und speichert ihn unter „Bert“")
fails_before = fails; err = []
app._fail = lambda t, e: err.append(str(e))
asks = iter([dlg.code]); simpledialog.askstring = lambda *a, **k: next(asks)
qrdlg.import_text(app, txt)
ok(err and "schon benutzt" in err[0], "zweites Mal: abgelehnt (" + (err[0] if err else "-") + ")")
# (3.9.7, Grok C-30) QR mit verändertem Schlüsselbund: Rückfrage; „Nein“ = nichts einsetzen, NICHTS speichern
from tropfen.data.bundle import bundle_make
bv = bundle_make("V1", "V2", "V3", ""); bv["fingerabdruck"] = "0" * 16; bv["name"] = "Veränderter"
qv = qrbund.make(bv, 5)
app.master2.set("bleibt"); n_vor = len(kontakte.list_all(app._kontakt_dir()))
alt_ask = A.messagebox.askyesno; fragen = []
A.messagebox.askyesno = lambda *a, **k: fragen.append(a) or False
asks = iter([qv["code"]]); simpledialog.askstring = lambda *a, **k: next(asks)       # kein zweites askstring (Name) erlaubt
try:
    r = qrdlg.import_text(app, qv["text"])
finally:
    A.messagebox.askyesno = alt_ask
ok(r is False and fragen and "Prüfwert" in fragen[0][1] and app.master2.get() == "bleibt"
   and len(kontakte.list_all(app._kontakt_dir())) == n_vor, "C3: veränderter Schlüsselbund im QR, „Nein“: nichts eingesetzt, nichts gespeichert")
asks = iter([qv["code"], None]); simpledialog.askstring = lambda *a, **k: next(asks); fragen.clear()
A.messagebox.askyesno = lambda *a, **k: fragen.append(a) or True
try: r = qrdlg.import_text(app, qv["text"])
finally: A.messagebox.askyesno = alt_ask
ok(r is True and len(fragen) == 1 and app.master2.get() == "V2", "… danach gilt derselbe QR noch: mit „Ja“ übernommen, nur einmal gefragt")
app.destroy()
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
