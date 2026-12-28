"""3.9.7: ganze USB-Sticks am Handy und auf dem Mac öffnen, die Tropfen am PC verschlüsselt hat – Aufteilung des Datenträgers (laufwerk/platte.py), das Gerät auf dem
Mac (mac.py; auf einem echten Mac mit einem echten Datenträger-Abbild), der Weg übers USB-Kabel (Massenspeicher.java an einem nachgebauten Stick) und das Fenster."""
import os, plistlib, shutil, struct, subprocess, sys, tempfile, time, types
HERE = os.path.dirname(os.path.abspath(__file__)); WURZEL = os.path.join(HERE, ".."); sys.path.insert(0, WURZEL)
D = tempfile.mkdtemp(prefix="us397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tropfen.data import kontakte
from tropfen.data.config import save_config
from tropfen.laufwerk import datei, inhalt as I, kopf as K, mac, platte as P, traeger as T
fails, MAC, MB = 0, sys.platform == "darwin", 1 << 20
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
save_config({"hinweis_gesehen": True, "updates": "aus", "schutz_gefragt": True, "sprache": "de"}); KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
ANNA = ("Anfang-a-Qz7!kT2#vLp9", "Mitte-a-Rw4$hN8%xJd3", "Ende-a-Mb6&yC1*sGf5", "Zusatz-a-Vt0?zK9+aHe2"); kontakte.save("Anna", *ANNA); BUND = dict(kontakte.alle()[0][1], name="Anna")
BUND = dict(name="Anna", s1_master=ANNA[0], s2_master=ANNA[1], s3_master=ANNA[2], extra=BUND["extra"])

# ---------------------------------------------------------------- Aufteilung
def mbr(eintraege, kennung=0x55AA):
    b = bytearray(512)
    for i, (art, ab, n) in enumerate(eintraege): struct.pack_into("<BBBBBBBBII", b, 446 + 16 * i, 0x80 if i == 0 else 0, 0, 2, 0, art, 0, 0, 0, ab, n)
    b[510:512] = b"\x55\xaa"; return bytes(b)
GUID = "11111111-2222-3333-4444-555555555555"
def gpt(t, teile):
    """teile: [(Typ, erster Sektor, letzter Sektor)] – wie Windows: Tabelle vorn und hinten"""
    nent, esz, esec = 128, 128, 128 * 128 // t.bs; total = t.size // t.bs; e = bytearray(nent * esz)
    for i, (typ, a, z) in enumerate(teile): struct.pack_into("<16s16sQQQ72s", e, i * esz, __import__("uuid").UUID(typ).bytes_le, __import__("uuid").UUID(GUID).bytes_le, a, z, 0, "Teil".encode("utf-16-le"))
    def kopf(hier, dort, tab):
        h = bytearray(92); struct.pack_into("<8sIIIIQQQQ16sQIII", h, 0, b"EFI PART", 0x10000, 92, 0, 0, hier, dort, 2 + esec, total - 2 - esec, bytes(16), tab, nent, esz, K._crc(bytes(e))); struct.pack_into("<I", h, 16, K._crc(bytes(h))); return bytes(h).ljust(t.bs, b"\0")
    t.write(0, mbr([(0xEE, 1, min(total - 1, 0xFFFFFFFF))]).ljust(t.bs, b"\0")); t.write(t.bs, kopf(1, total - 1, 2)); t.write(2 * t.bs, bytes(e)); t.write((total - 1 - esec) * t.bs, bytes(e)); t.write((total - 1) * t.bs, kopf(total - 1, 1, total - 1 - esec))
for bs in (512, 4096):
    t = T.SpeicherTraeger(8 * MB, bs); gpt(t, [(K.GPT_BASIC, 64, 127), (K.GPT_TROPFEN, 128, 1000)]); soll = [(K.GPT_BASIC, 64 * bs, 64 * bs), (K.GPT_TROPFEN, 128 * bs, 873 * bs)]
    ok(P.partitionen(t) == soll, f"GPT mit {bs}er Sektoren"); t.write(bs, bytes(bs)); ok(P.partitionen(t) == soll, "Kopf vorn kaputt: nimmt den am Ende"); t.write(t.size - bs, bytes(bs)); ok(P.partitionen(t) == [], "beide kaputt: rät nicht")
t = T.SpeicherTraeger(8 * MB); t.write(0, mbr([(0x0C, 2048, 4096), (K.MBR_TROPFEN, 8192, 2048)])); ok(P.partitionen(t) == [(0x0C, 2048 * 512, 4096 * 512), (0x7F, 8192 * 512, 2048 * 512)], "klassische Tabelle (MBR)")
t.write(0, mbr([(7, 63, 1000), (0x0F, 2048, 8000)])); t.write(2048 * 512, mbr([(7, 63, 500), (5, 1000, 700)])); t.write(3048 * 512, mbr([(K.MBR_TROPFEN, 63, 600)])); ok(P.partitionen(t) == [(7, 63 * 512, 1000 * 512), (7, 2111 * 512, 500 * 512), (0x7F, 3111 * 512, 600 * 512)], "erweiterte Partition mit einer Kette darin")
t.write(3048 * 512, mbr([(5, 1000, 700)])); ok(len(P.partitionen(t)) == 2, "eine Kette, die im Kreis läuft, hält nichts auf")
fat = bytearray(512); fat[:3] = b"\xeb\x58\x90"; fat[446:510] = os.urandom(64); fat[446] = 0x33; fat[510:512] = b"\x55\xaa"; t.write(0, bytes(fat)); ok(P.partitionen(t) == [("", 0, t.size)], "ohne Tabelle: der ganze Stick"); ok(P.laufwerke(t) == [], "zu klein und unverschlüsselt: nichts gefunden, kein Fehler")

# ---------------------------------------------------------------- ein Stick, den Windows verschlüsselt hat: zwei Partitionen, die zweite von Tropfen
def stick(t, name="Reise-Stick"):
    """t so füllen, wie ein Stick aussieht, den Windows mit Tropfen verschlüsselt hat"""
    n = t.size // t.bs; gpt(t, [(K.GPT_BASIC, 2048, 2048 + 8191), (K.GPT_TROPFEN, 16384, n - 40)]); a = P.Abschnitt(t, 16384 * t.bs, (n - 40 - 16384 + 1) * t.bs)
    lw, _wh = datei.Laufwerk.anlegen(a, name, [("bund", BUND, "Schlüsselbund Anna")], "fertig", {"art": "partition", "fs": "exFAT"}, kdf=KDF, mit_wh=False); fs = I.formatieren(lw, name)
    with open(os.path.join(D, "brief.txt"), "w", encoding="utf-8") as f: f.write("Hallo vom PC " * 5000)
    I.hineinlegen(fs, [os.path.join(D, "brief.txt")]); lw.sperren(); t.flush()
def pruefen(auf, was):
    """auf(): den ganzen Datenträger öffnen. Finden, entsperren, lesen, schreiben, noch einmal öffnen"""
    t = auf(); teile = P.laufwerke(t); ok(len(teile) == 1 and teile[0].ab == 16384 * t.bs, f"{was}: das verschlüsselte Laufwerk gefunden"); d = datei.LaufwerkDatei("Probe Stick", traeger=teile[0])
    ok(d.info["name"] == "Reise-Stick" and not d.offen and not d.entsperren(dict(BUND, s3_master="falsch falsch")) and d.probieren([BUND]) == "Anna", f"{was}: falscher Schlüsselbund geht nicht, der richtige schon"); ok(b"".join(d.fs.strom(d.fs.finden("brief.txt"))).startswith(b"Hallo vom PC Hallo"), f"{was}: lesen")
    with open(os.path.join(D, "neu.bin"), "wb") as f: f.write(bytes(range(256)) * 9000)
    I.hineinlegen(d.fs, [os.path.join(D, "neu.bin")]); d.schliessen(); t = auf(); d = datei.LaufwerkDatei("Probe Stick", traeger=P.laufwerke(t)[0]); ok(d.probieren([BUND]) == "Anna" and b"".join(d.fs.strom(d.fs.finden("neu.bin"))) == bytes(range(256)) * 9000, f"{was}: schreiben, abziehen, wieder einstecken, lesen")
    ok(_gleich(t), f"{was}: die Partition daneben ist unberührt"); d.schliessen()
def _gleich(t): return t.read(2048 * t.bs, 8192 * t.bs) == bytes(8192 * t.bs)
bild = os.path.join(D, "stick.img")
with open(bild, "wb") as f: f.truncate(160 * MB)
if not MAC: t = T.oeffnen(bild); stick(t); t.close(); pruefen(lambda: T.oeffnen(bild), "Abbild")

# ---------------------------------------------------------------- Mac
if MAC:
    subprocess.run(["hdiutil", "attach", "-nomount", "-imagekey", "diskimage-class=CRawDiskImage", bild], check=True, capture_output=True); r = plistlib.loads(subprocess.run(["hdiutil", "info", "-plist"], capture_output=True, check=True).stdout)
    k = next(e["dev-entry"] for i in r["images"] if os.path.realpath(i["image-path"]) == os.path.realpath(bild) for e in i["system-entities"] if e["dev-entry"].count("s") == 1 + "disk".count("s")).split("/")[-1]
    try:
        ok(k in [x[0] for x in mac.sticks(())], f"echter Mac: der Datenträger {k} steht in der Liste {mac.sticks(())}"); t = mac.oeffnen(k); ok(t.size == 160 * MB and t.bs == 512 and not t.nur_lesen, "Größe und Sektoren stimmen"); stick(t); t.close(); pruefen(lambda: mac.oeffnen(k), "echter Mac")
    finally: subprocess.run(["hdiutil", "detach", k, "-force"], capture_output=True)
elif os.name != "nt":
    # „diskutil“ und „authopen“, gespielt: authopen gibt das geöffnete Gerät über den Socket heraus, an dem seine Ausgabe hängt
    skript = os.path.join(D, "authopen"); du = os.path.join(D, "diskutil"); liste = plistlib.dumps({"WholeDisks": ["disk4"]}); eins = plistlib.dumps({"MediaName": "Probe Stick", "Size": 160 * MB, "DeviceBlockSize": 512, "WritableMedia": True})
    open(skript, "w").write(f"#!{sys.executable}\nimport os, socket, sys\nif 'nein' in sys.argv[-1]: sys.exit(1)\nassert sys.argv[1:3] == ['-stdoutpipe', '-o']\nfd = os.open(sys.argv[-1], int(sys.argv[3])); s = socket.socket(fileno=1)\nsocket.send_fds(s, [b'x'], [fd]); s.detach()\n")
    open(du, "w").write(f"#!{sys.executable}\nimport sys\nsys.stdout.buffer.write({liste!r} if sys.argv[1] == 'list' else {eins!r} if sys.argv[1] == 'info' and sys.argv[-1] == 'disk4' else b'')\n"); os.chmod(skript, 0o755); os.chmod(du, 0o755)
    mac.AUTHOPEN, mac.DISKUTIL, mac.GERAET = skript, du, os.path.join(D, "r"); os.link(bild, os.path.join(D, "rdisk4")); ok(mac.sticks() == [("disk4", "Probe Stick (0 GB)")], "Mac: Liste der USB-Sticks")
    echt, auf = os.open, []
    def zu(p, *a, **k):
        if str(p).endswith("rdisk4"): auf.append(1); raise PermissionError(13, "Permission denied")
        return echt(p, *a, **k)
    os.open = zu; pruefen(lambda: mac.oeffnen("disk4"), "Mac über authopen"); os.open = echt; ok(auf, "wirklich über authopen")
    try: mac._authopen(os.path.join(D, "nein"), True); ok(False, "abgelehnt")
    except PermissionError as e: ok("nicht erlaubt" in str(e), "Passwort abgebrochen: klarer Satz")
    for falsch in ("disk4s1", "../disk4", "disk", ""):
        try: mac.oeffnen(falsch); ok(False, "falsche Kennung")
        except ValueError: pass
    try: mac.oeffnen("disk9"); ok(False, "weg")
    except T.TraegerFehler as e: ok("nicht mehr da" in str(e), "abgezogen: klarer Satz")

# ---------------------------------------------------------------- Handy: das Protokoll auf dem Kabel, dann der Träger darüber
javac, java = shutil.which("javac"), shutil.which("java")
if not (javac and java): print("SKIP USB-Kabel: kein Java hier")
else:
    aus = os.path.join(D, "java"); q = os.path.join(WURZEL, "android", "app", "src", "main", "java", "de", "tropfen", "app", "Massenspeicher.java")
    r = subprocess.run([javac, "-encoding", "UTF-8", "-d", aus, q, os.path.join(HERE, "java", "Stick.java")], capture_output=True, text=True); ok(r.returncode == 0, "Massenspeicher.java lässt sich übersetzen " + (r.stderr[-500:] if r.returncode else ""))
    r = subprocess.run([java, "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-cp", aus, "de.tropfen.app.Stick"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120); print("".join("     " + z + "\n" for z in r.stdout.splitlines()), end=""); ok(r.returncode == 0 and "ALLE OK" in r.stdout, "nachgebaute Sticks mit den Eigenheiten echter")
class Java:
    """UsbPlatte.java, gespielt mit dem Abbild"""
    offen, erlaubt, weg = {}, True, False
    def liste(self, ctx): return ["/dev/bus/usb/001/002|SanDisk Ultra"]
    def oeffnen(self, ctx, k, ms):
        if not self.erlaubt: return 0
        self.offen[7] = T.oeffnen(bild); return 7
    def masse(self, nr): return [512, self.offen[nr].size // 512, 0]
    def lesen(self, nr, ab, n):
        if self.weg: raise RuntimeError("Der USB-Stick ist nicht mehr da.")
        if self.weg is None: raise RuntimeError("SCSI 3/1100")
        return self.offen[nr].read(ab * 512, n * 512)
    def schreiben(self, nr, ab, d): assert isinstance(d, bytes); self.offen[nr].write(ab * 512, d)
    def sichern(self, nr): self.offen[nr].flush()
    def schliessen(self, nr): self.offen.pop(nr).close()
if not MAC:
    J = Java(); sys.modules["java"] = types.SimpleNamespace(jclass=lambda n: J); sys.path.insert(0, os.path.join(WURZEL, "android", "app", "src", "main", "python"))
    from tropfen_android import usbplatte as X
    ok(X.sticks(None) == [("/dev/bus/usb/001/002", "SanDisk Ultra")], "Handy: Liste der USB-Sticks"); pruefen(lambda: X.UsbTraeger(None, "/dev/bus/usb/001/002", "SanDisk Ultra"), "Handy"); ok(not J.offen, "alles wieder geschlossen")
    J.erlaubt = False
    try: X.UsbTraeger(None, "x"); ok(False, "nicht erlaubt")
    except PermissionError as e: ok("Erlaubnis von Android" in str(e), "Android nicht erlaubt: klarer Satz")
    J.erlaubt = True; t = X.UsbTraeger(None, "x"); saetze = []
    for J.weg in (True, None):
        try: t.read(0, 512)
        except T.TraegerFehler as e: saetze.append(str(e))
    J.weg = False; t.close(); ok(saetze[0] == "Der USB-Stick ist nicht mehr da." and "sichere zuerst deine Daten" in saetze[1], "abgezogen und kaputte Stelle: klare Sätze")

# ---------------------------------------------------------------- das Fenster
if os.name != "nt" and not MAC and os.environ.get("DISPLAY"):
    from tkinter import messagebox, ttk
    from tropfen.gui import app as M, inhaltdlg as G
    M.App._laufwerke_da = staticmethod(lambda: False); a = M.App(); M.CURRENT = a; a.update(); da = []; P.sticks = lambda: da; P.oeffnen = lambda k: T.oeffnen(bild if k == "gut" else leer); leer = os.path.join(D, "leer.img")
    with open(leer, "wb") as f: f.truncate(80 * MB)
    def warten(bis, zeit=30):
        t = time.time() + zeit
        while time.time() < t and not bis(): a.update(); time.sleep(0.02)
        return bis()
    def alle(w, art): return [x for k in w.winfo_children() for x in ([k] if isinstance(k, art) else []) + alle(k, art)]
    gesagt = []; messagebox.showinfo = lambda t, s="", **k: gesagt.append(s); a._fail = lambda t, e, *x, **k: gesagt.append(str(e)); a.reiter.zeige("laufwerke"); a.update()
    knopf = [b for b in alle(a, ttk.Button) if b.cget("text") == "USB-Stick öffnen…"]; ok(len(knopf) == 1 and any("trotzdem" in str(x.cget("text")) for x in alle(a, ttk.Label)), "Seite „Laufwerke“ am Mac und am Handy: der Knopf ist da")
    knopf[0].invoke(); ok(warten(lambda: gesagt) and "kein USB-Stick angeschlossen" in gesagt[0], "keiner da: sagt es"); da[:] = [("leer", "Alter Stick")]; gesagt.clear(); a.stick_open(); ok(warten(lambda: gesagt) and "nichts, was Tropfen als Ganzes verschlüsselt hat" in gesagt[0], "unverschlüsselt: erklärt, was zu tun ist")
    da[:] = [("leer", "Alter Stick"), ("gut", "SanDisk Ultra")]; a.stick_open(); ok(warten(lambda: any(b.cget("text") == "SanDisk Ultra" for b in alle(a, ttk.Button))), "mehrere: fragt, welcher"); next(b for b in alle(a, ttk.Button) if b.cget("text") == "SanDisk Ultra").invoke()
    ok(warten(lambda: G.offene(a), 60), "geht mit dem gespeicherten Schlüsselbund von selbst auf"); w = G.offene(a)[0]; ok({"brief.txt", "neu.bin"} <= {e.name for e in w.zeilen.values()} and w.name == "Reise-Stick" and "USB-Stick offen" in a.status.get(), f"zeigt, was darauf ist: {sorted(e.name for e in w.zeilen.values())} in {w.name}, „{a.status.get()}“"); w.zumachen(); warten(lambda: not G.offene(a)); ok(not G.offene(a), "geschlossen"); a._finish_close()
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
