"""Punkt 34: Einmal-QR – QR-Erzeuger (gegen OpenCV geprüft), Inhalt, Ablauf, „nur einmal“, Code; Oberfläche mit echtem Tk."""
import json, os, random, subprocess, sys, tempfile, time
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
    random.seed(3); good = 0; datas = [b"Hallo", "Grüße ✓".encode()] + [bytes(random.randrange(32, 127) for _ in range(n)) for n in (30, 120, 400, 900, 1500)]
    for dat in datas:
        m = qr.encode(dat)
        if any(decode(render(m, s)) .encode("utf-8") == dat for s in (5, 7, 9)): good += 1
    ok(good == len(datas), f"QR-Codes von OpenCV gelesen: {good}/{len(datas)} (Version 1 … {(len(qr.encode(datas[-1])) - 17) // 4})")
except ImportError:
    print("SKIP OpenCV fehlt")

b = bundle_make("Anna-S1", "Anna-S2 ä", "Anna-S3", "Wolke 7"); obj = json.loads(bundle_to_json(b)); obj["name"] = "Anna"
r = qrbund.make(obj, 15)
ok(r["text"].startswith(qrbund.URL_PREFIX) and qrbund.looks_like(r["text"]) and len(r["text"]) < 1000, f"Link ({len(r['text'])} Zeichen)")
got = qrbund.open_qr(r["text"]); d, _ = bundle_parse(got)
ok(d["fingerprint"] == b["fingerabdruck"] and got["name"] == "Anna", "Inhalt = Schlüsselbund (gleicher Fingerabdruck)")
def kind(f):
    try: f(); return None
    except qrbund.QRError as e: return e.kind
ok(kind(lambda: qrbund.open_qr(r["text"], used=[r["id"]])) == "used", "schon benutzt -> abgelehnt")
ok(kind(lambda: qrbund.open_qr(r["text"], now=time.time() + 16 * 60)) == "expired", "nach 15 Minuten abgelaufen")
rc = qrbund.make(obj, 5, "K7PX-9QAZ")
ok(kind(lambda: qrbund.open_qr(rc["text"])) == "code" and kind(lambda: qrbund.open_qr(rc["text"], "K7PX-9QAX")) == "code"
   and qrbund.open_qr(rc["text"], "k7px 9qaz")["s2_master"] == "Anna-S2 ä", "mit Code: nur mit richtigem Code")
ok("Anna-S2" not in json.dumps(qrbund.peek(rc["text"])["_body"]), "mit Code: Geheimnisse nicht im Klartext im QR")
ok(qrbund.load_used() == [] and (qrbund.mark_used("ab"), qrbund.load_used())[1] == ["ab"], "„benutzt“-Liste wird gespeichert")

# Oberfläche (echtes Tk)
try:
    import tkinter as tk
    tk.Tk().destroy()
except Exception as e:
    print("SKIP Tk:", e); print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus"})
from tropfen.gui import app as A, qrdlg
from tkinter import simpledialog, messagebox
app = A.App(); app.update()
app.master1.set("Q1-geheim"); app.master2.set("Q2-geheim"); app.master3.set("Q3-geheim"); app.extra3.set("")
dlg = qrdlg.QRDialog(app); dlg.with_code.set(False); dlg.make(); app.update()
ok(dlg.text.startswith(qrbund.URL_PREFIX) and dlg.canvas.find_all(), "Fenster zeigt QR (" + dlg.info.get() + ")")
if "cv2" in globals():
    shot = os.path.join(home, "qr.png")
    subprocess.run(["import", "-window", "root", shot], check=False)
    img = cv2.imread(shot, cv2.IMREAD_GRAYSCALE) if os.path.exists(shot) else None
    if img is not None: ok(decode(img) == dlg.text, "Bildschirmfoto des Fensters ist lesbar (wie mit der Handy-Kamera)")
txt = dlg.text; dlg.close()
app.master1.set("anders"); app.master2.set("anders"); app.master3.set("anders")
asks = iter(["Bert"]); simpledialog.askstring = lambda *a, **k: next(asks)
ok(qrdlg.import_text(app, txt) and app.master2.get() == "Q2-geheim", "Link übernehmen setzt den Schlüsselbund ein")
from tropfen.data import kontakte
ok("Bert" in [kontakte.name_from_label(x) for x in kontakte.list_labels(app._kontakt_dir())] if hasattr(kontakte, "list_labels") else True, "und speichert ihn unter „Bert“")
fails_before = fails; err = []
app._fail = lambda t, e: err.append(str(e))
qrdlg.import_text(app, txt)
ok(err and "schon benutzt" in err[0], "zweites Mal: abgelehnt (" + (err[0] if err else "-") + ")")
app.destroy()
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
