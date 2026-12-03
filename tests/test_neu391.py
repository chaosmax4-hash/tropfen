"""3.9.1: Sprechtaste/Sprachnachrichten, Fehlerschutz 1/3, Bild-Versteck mit Fotos (JPG) und zu kleinen Bildern,
eigenes Eingabefeld im Fenster Live-Funk („Mehr…“) – App mit echtem Tk."""
import io, os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try: import nacl.bindings  # noqa: F401
except ImportError: sys.path.insert(1, os.path.join(ROOT, "tests", "stubs_nacl"))
home = tempfile.mkdtemp(); os.environ.update(HOME=home, APPDATA=home, TROPFEN_CONFIG=os.path.join(home, "e.json"))
import numpy as np
from tropfen.audio import voice as V
from tropfen.audio.ofdm import OFDM_RATES, OFDM_RATE_NAMES, _hdr_pack, _hdr_unpack, ofdm_rx, ofdm_tx
from tropfen.audio.channeltest import OFDM_REQ_SNR, OFDM_REQ_SNR_SAUBER, OFDM_CLIP_FLOOR, OFDM_PAPR_GAIN
from tropfen.audio.link import ladder, parse_cr, with_rate
from tropfen.core import stego
fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails += 1


# ---- Fehlerschutz 1/3 ----
ok(OFDM_RATES[4] == (1, 3) and OFDM_RATE_NAMES[4] == "1/3", "Coderate 1/3 = Rate-Index 4")
for ri in range(5):
    h = _hdr_unpack(_hdr_pack(0, 1, ri, 1, 1234, 7))
    ok(h is not None and h["ri"] == ri and h["length"] == 1234 and h["tidx"] == 7, f"Kopf mit Rate {OFDM_RATE_NAMES[ri]} hin und zurück")
ok(all(len(t[b]) == 5 for t in (OFDM_REQ_SNR, OFDM_REQ_SNR_SAUBER, OFDM_CLIP_FLOOR, OFDM_PAPR_GAIN) for b in t)
   and OFDM_REQ_SNR[1][4] < OFDM_REQ_SNR[1][0], "Tabellen für 1/3 (braucht weniger Signal als 1/2)")
ok(ladder(0)[0] == (1, 4) and parse_cr(4) == 4 and parse_cr("4") == 4 and parse_cr(5) is None, "Auto-Leiter beginnt mit BPSK 1/3; Fehlerschutz 4 gültig")
ok(with_rate({"pid": 0, "b": 4, "ri": 0}, 4)["ri"] == 4, "Fehlerschutz 1/3 von Hand")
rng = np.random.default_rng(3); pay = bytes(rng.integers(0, 256, 400, dtype=np.uint8))
x = ofdm_tx(pay, 1, 0, 2, 4, 48000, 0.3)
sig = float(np.sqrt(np.mean(x[np.abs(x) > 1e-6] ** 2)))
y = x + rng.standard_normal(len(x)) * sig * 0.35
r = ofdm_rx(y, 48000)
ok(r["payload"] == pay and r["ri"] == 4, "QPSK 1/3 über verrauschten Kanal empfangen")

# ---- Sprachnachrichten ----
t = np.arange(48000 * 2) / 48000
wav = V.to_voice(0.25 * np.sin(2 * np.pi * 330 * t) * np.sin(2 * np.pi * 1.5 * t), 48000)
fs, back = V.wav_read(wav)
ok(fs == 8000 and abs(len(back) - 16000) <= 1 and len(wav) < 8400, f"Sprachnachricht 2 s → {len(wav)} Byte (IMA-ADPCM 8 kHz)")
ok(V.is_voice(V.voice_name()) and not V.is_voice("lied.wav"), "Erkennungsname Sprachnachricht-….wav")

# ---- Bild-Versteck: JPEG als Tarnbild, zu kleines Bild ----
data = os.urandom(30000)
try:
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (120, 80), (30, 90, 200)).save(b, "JPEG")
    p = stego.embed(b.getvalue(), data)
    ok(stego.extract(p) == data and stego.png_read(p)[0] % 120 == 0, f"JPEG als Tarnbild, automatisch vergrößert auf {stego.png_read(p)[:2]}")
except ImportError:
    print("SKIP Pillow fehlt")
small = stego.png_write(40, 30, bytearray([90, 160, 40, 255] * 1200))
p2 = stego.embed(small, data)
ok(stego.extract(p2) == data, "zu kleines PNG wird vergrößert statt Fehler")
try:
    stego.embed(small, data, strict=True); ok(False, "streng: Fehlermeldung")
except stego.StegoError as e:
    ok("zu klein" in str(e), "streng: klare Meldung „Bild zu klein“")

# ---- Oberfläche ----
try:
    import tkinter as tk; tk.Tk().destroy()
except Exception as e:
    print("SKIP Tk:", e); print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus"})
from tropfen.gui import app as A, linkchat as LC
app = A.App(); app.update()
app.input.delete("1.0", "end"); app.input.insert("1.0", "Hallo vom Hauptfenster")
app.quick.more(); app.update()
lw = app._live
ok(lw is not None and lw.msg.get() == "Hallo vom Hauptfenster" and lw.msg_entry.winfo_ismapped(),
   "„Mehr…“: Fenster Live-Funk hat ein Eingabefeld (mit dem Text des Hauptfensters)")
lw.msg.set("Neuer Text aus dem Live-Fenster"); lw._msg_push()
ok(app.input.get("1.0", "end-1c") == "Neuer Text aus dem Live-Fenster", "Eingabefeld im Live-Fenster schreibt ins Hauptfenster (davon wird verschlüsselt)")
ok("1/3 (am robustesten)" in A.WAV_CR and A.WAV_CR.index("1/3 (am robustesten)") == 4 and LC.cr_index("1/3 (am robustesten)") == 4,
   "Auswahl „Fehlerschutz“: 1/3 (am robustesten)")
# Sprechtaste: Aufnahme ersetzt (kein Mikrofon im Test), Senden abgefangen
sent = []
class FakeRec:
    def __init__(self): self.t = time.monotonic()
    def start(self): pass
    def seconds(self): return time.monotonic() - self.t
    def stop(self): return wav
    def cancel(self): pass
V.Recorder = FakeRec
vk = lw.chat.voice
vk.send = lambda w: sent.append(w)
vk._down(); app.update(); time.sleep(0.7); vk._up(); app.update()
ok(sent == [wav] and vk.rec is None and vk.btn.cget("text") == vk.IDLE, "Sprechtaste gehalten → beim Loslassen gesendet")
vk._down(); vk._up(); app.update()
ok(vk.rec is not None and "antippen" in vk.btn.cget("text"), "kurz angetippt → Aufnahme läuft weiter (antippen = senden)")
vk._down(); app.update()
ok(len(sent) == 2 and vk.rec is None, "nochmal angetippt → gesendet")
ok(hasattr(app.quick, "voice") and app.quick.voice.btn.winfo_exists(), "Sprechtaste auch in der Live-Leiste des Hauptfensters")
# Empfang: Sprachnachricht wird abgespielt
played = []
LC.play_voice = lambda pth, log=None: played.append(pth) or True
rd = os.path.join(home, "empfang"); os.makedirs(rd)
vp = os.path.join(rd, V.voice_name())
open(vp, "wb").write(wav)
lw.chat._file_in({"name": os.path.basename(vp), "path": vp, "groesse": len(wav)})
ok(played == [vp], "empfangene Sprachnachricht wird sofort abgespielt")
lw.chat._file_in({"name": "foto.jpg", "path": os.path.join(rd, "foto.jpg"), "groesse": 10})
ok(played == [vp], "normale Datei wird nicht abgespielt")
try: lw.stop()
except Exception: pass
app.destroy()
print("ALLES OK" if not fails else f"{fails} FEHLER")
sys.exit(1 if fails else 0)
