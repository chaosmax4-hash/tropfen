"""3.9.7: geladenes Update einspielen – beim Beenden, nie halb, auch wenn das Fenster „Laufwerke“ (dieselbe Tropfen.exe) noch läuft.
   Überall: Aufschreiben, Wiederfinden nach einem Neustart, höchstens drei Versuche, der Text des Windows-Skripts.
   Unter Windows (GitHub): wirklich durchgespielt mit einem kleinen Test-Programm statt Tropfen – in einem Ordner mit Leerzeichen,
   Umlaut, Prozentzeichen, & und Klammern. Mit „msi“ dahinter (nur GitHub, braucht WiX): dasselbe mit dem Windows-Installer."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from tropfen.data import update as U
from tropfen.version import STAND, VERSION
WIN = sys.platform.startswith("win")
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
def lies(*t):
    try:
        with open(os.path.join(*t), encoding="utf-8") as f: return f.read()
    except OSError: return None
def leg(text, *t):
    os.makedirs(os.path.dirname(os.path.join(*t)), exist_ok=True)
    with open(os.path.join(*t), "w", encoding="utf-8") as f: f.write(text)
def bis(was, sek):
    t0 = time.time()
    while not was() and time.time() - t0 < sek: time.sleep(0.25)
    return bool(was())

TMP = tempfile.mkdtemp(prefix="tropfen test 100% ä & (x)-"); tempfile.tempdir = os.path.join(TMP, "temp"); os.makedirs(tempfile.tempdir)
CFG = os.path.join(TMP, "Einstellungen & (50%) ä"); os.makedirs(CFG); os.environ["TROPFEN_CONFIG"] = os.path.join(CFG, "einstellungen.json")
os.environ.pop("TROPFEN_NACH_UPDATE", None)
BEREIT, LAEUFT = os.path.join(CFG, U.BEREIT), os.path.join(CFG, U.LAEUFT)
prog = [""]; U.program_dir = lambda: prog[0]
INFO = {"version": VERSION, "stand": STAND + 1, "sha256": "0" * 64}

# ---------------------------------------------------------------- Python-Fassung, überall: aufschreiben, wiederfinden, einspielen
def quelle(stand=STAND + 1):
    prog[0] = tempfile.mkdtemp(prefix="Tropfen Python ", dir=TMP); leg("alt", prog[0], "Tropfen.pyw"); leg("alt", prog[0], "tropfen", "a.py"); leg("bleibt", prog[0], "meins.txt")
    d = tempfile.mkdtemp(prefix="tropfen-update-"); neu = os.path.join(d, "neu", "Tropfen_x")
    leg("neu", neu, "Tropfen.pyw"); leg("neu", neu, "tropfen", "b.py")
    U.merken(dict(INFO, stand=stand), neu, "quelle"); return d
d = quelle()
ok(U.bereit()["pfad"].startswith(d) and U.bereit()["ordner"] == d, "geladenes Update ist aufgeschrieben und wird nach einem Neustart wiedergefunden (nicht noch einmal laden)")
os.utime(d, (1, 1)); U.aufraeumen()
ok(os.path.isdir(d), "… und wird nicht als alter Rest weggeräumt")
anders = prog[0]; prog[0] = os.path.join(TMP, "andere Kopie")
ok(U.bereit() is None and os.path.exists(BEREIT), "eine andere Tropfen-Kopie auf demselben PC lässt es in Ruhe"); prog[0] = anders
ok(U.beim_beenden() and lies(prog[0], "Tropfen.pyw") == "neu" and lies(prog[0], "tropfen", "b.py") == "neu" and not os.path.exists(os.path.join(prog[0], "tropfen", "a.py"))
   and lies(prog[0], "meins.txt") == "bleibt" and not os.path.exists(d) and not os.path.exists(BEREIT) and not os.path.exists(LAEUFT),
   "beim Beenden eingespielt: alte Teile weg, eigene Dateien bleiben, nichts bleibt liegen")
d = quelle(); alt = U.STAND; U.STAND = STAND + 1
ok(U.bereit() is None and not os.path.exists(d) and not os.path.exists(BEREIT), "neue Fassung läuft schon: Aufgeschriebenes und Dateien sind weg"); U.STAND = alt
d = quelle(); d2 = quelle(STAND + 2)
ok(not os.path.exists(d) and U.bereit()["stand"] == STAND + 2, "noch neueres geladen: das ältere wird gelöscht")
gezaehlt = []
for _ in range(4):
    if not os.path.exists(BEREIT): break
    os.replace(BEREIT, LAEUFT); gezaehlt.append(U.bereit())
    os.utime(LAEUFT, (time.time() - 400,) * 2); gezaehlt.append((U.bereit() or {}).get("versuche"))
ok(gezaehlt == [None, 1, None, 2, None, None] and not os.path.exists(d2) and not os.path.exists(LAEUFT), f"danebengegangen: fünf Minuten in Ruhe lassen, nach drei Versuchen aufgeben {gezaehlt}")
leg("{kaputt", BEREIT); ok(U.bereit() is None, "beschädigte Merkdatei: kein Update, kein Absturz"); os.remove(BEREIT)
leg(json.dumps({"art": "quelle", "pfad": prog[0], "ordner": prog[0], "programm": prog[0], "version": VERSION, "stand": 1, "sha256": "x", "versuche": 0}), BEREIT)
ok(U.bereit() is None and os.path.isdir(prog[0]), "gelöscht werden nur Ordner, die Tropfen selbst angelegt hat (tropfen-update-…)")

# ---------------------------------------------------------------- der Text des Windows-Skripts, überall
neu = os.path.join(TMP, "neu"); leg("x", neu, "Tropfen.exe"); leg("x", neu, "_internal", "x"); leg("x", neu, "ZZZ.txt")
D = {"art": "portable", "pfad": neu, "ordner": "E:\\tropfen-update-1", "programm": "E:\\"}
s = U.win_skript(D, "C:\\50% ä"); z = s.split("\r\n")
ok(s.endswith("\r\n") and "\n" not in s.replace("\r\n", ""), "Zeilenenden wie Windows sie braucht")
ok('ren "C:\\50%% ä\\update-bereit.json" "update-laeuft.json" 2>nul || goto ende' in z and '>>"C:\\50%% ä\\update-laeuft.json" echo.' in z and '2>nul (>>"E:\\Tropfen.exe" (call )) || goto warte' in z, "Prozentzeichen verdoppelt; Tropfen direkt auf einem USB-Stick: der Pfad bleibt heil")
ok(s.index("goto warte") < s.index("\r\nren ") < s.index("move /y") and "if %N% gtr 120 goto ende" in z and "start" not in s, "wartet erst, tauscht dann, hört nach zwei Minuten auf, startet nichts")
ok([x.split('"')[1][3:] for x in z if x.startswith("if exist") and "zurueck" in x] == ["ZZZ.txt", "_internal", "Tropfen.exe"], "das Programm selbst kommt zuletzt")
s = U.win_skript(dict(D, art="msi", pfad="C:\\a & b\\t.msi"), "C:\\x", ["laufwerke", "--auto"])
ok('msiexec.exe" /i "C:\\a & b\\t.msi" /passive /norestart' in s and "gtr 20 " in s and s.endswith('\r\nif exist "E:\\Tropfen.exe" start "" "E:\\Tropfen.exe" laufwerke --auto\r\n(goto) 2>nul & rd /s /q "%~dp0"\r\n')
   and s.index("TROPFEN_NACH_UPDATE=1") < s.index("start \"\" \"E:"), "beim Anmelden: höchstens 20 Sekunden warten, danach startet das Laufwerke-Fenster auf jeden Fall")
os.environ["TROPFEN_NACH_UPDATE"] = "1"
ok(U.vor_dem_start(["laufwerke"]) is False and "TROPFEN_NACH_UPDATE" not in os.environ, "vom Skript gestartet: nie im Kreis")

# ---------------------------------------------------------------- das Hauptfenster: wiederfinden, nicht doppelt laden, Laufwerke in Ruhe lassen
import threading
from tropfen.gui import laufwerke as LW
from tropfen.gui.app import App
class Fenster:                                               # nur was update_check und _finish_close brauchen
    update_check, _update_bereit, _finish_close = App.update_check, App._update_bereit, App._finish_close
    sync_server = type("S", (), {"ende": lambda _s: None})()
    def __init__(self, **werte): self._config, self.sagt, self.zu = dict(werte), [], False
    def after(self, ms, f): f()
    def winfo_children(self): return []
    ueberall = None
    def save_settings(self): pass
    def _set_status(self, t, art): self.sagt.append(t)
    def destroy(self): self.zu = True
def nachsehen(f, angebot, info=None):
    """f.update_check() mit einem Server, der `angebot` (Prüfsumme) im Release hat; wartet, bis die Prüfung fertig ist"""
    geladen = []
    def check(st, force=False):
        if angebot is None: raise OSError("kein Netz")
        st["angebot"] = angebot; return info
    def laden(i, folder=None): geladen.append(i["sha256"]); return "zip"
    def fertig(p, k):
        d = tempfile.mkdtemp(prefix="tropfen-update-"); leg("neu", d, "neu", "Tropfen.pyw"); return os.path.join(d, "neu")
    alt = {n: getattr(U, n) for n in ("check", "download", "prepare", "kind", "sync_extension")}
    U.check, U.download, U.prepare, U.kind, U.sync_extension = check, laden, fertig, lambda: "quelle", lambda *a, **k: None
    vorher = set(threading.enumerate())
    try:
        f.update_check(force=True)
        for t in set(threading.enumerate()) - vorher: t.join(20)
    finally:
        for n, x in alt.items(): setattr(U, n, x)
    return geladen
offen, gerufen = [False], []; LW.laeuft_schon = lambda: offen[0]; echt = U.beim_beenden; U.beim_beenden = lambda *a: gerufen.append(1)
NEU = {"version": VERSION, "stand": STAND + 1, "sha256": "0" * 64, "asset": {"name": "x", "url": "y"}, "gleich": True, "url": "u"}
d = quelle(); f = Fenster(updates="auto")
ok(nachsehen(f, None) == [] and "wird beim Beenden still eingespielt" in f.sagt[0] and "(neuer Stand)" in f.sagt[0], f"beim letzten Mal geladen, jetzt kein Netz: wird trotzdem eingespielt {f.sagt[:1]}")
f._finish_close(); ok(f.zu and gerufen == [1], "… beim Beenden")
offen[0] = True; f = Fenster(updates="auto"); nachsehen(f, "0" * 64, NEU); f._finish_close()
ok(gerufen == [1] and "sobald auch das Fenster „Laufwerke“ zu ist" in f.sagt[0] and os.path.exists(BEREIT), "Fenster „Laufwerke“ offen: das Update wartet und sagt es"); offen[0] = False
f = Fenster(updates="auto"); ok(nachsehen(f, "0" * 64, NEU) == [] and os.path.isdir(d), "dasselbe Paket ist noch im Release: nicht noch einmal laden")
f = Fenster(updates="aus"); f._finish_close(); ok(gerufen == [1], "Einstellung „aus“: auch ein schon geladenes Update bleibt liegen")
shutil.copy(BEREIT, LAEUFT); f = Fenster(updates="auto"); ok(nachsehen(f, "1" * 64, dict(NEU, sha256="1" * 64, stand=STAND + 2)) == [] and f.sagt == ["Tropfen wird aktualisiert …"], "wird gerade eingespielt: nicht noch einmal laden")
U.STAND = STAND + 1; f = Fenster(updates="auto"); ok(nachsehen(f, "0" * 64) == [] and not os.path.exists(LAEUFT) and "aktuell" in f.sagt[0], "gleich danach die neue Fassung gestartet: aufgeräumt, normale Prüfung"); U.STAND = alt; d = quelle()
f = Fenster(updates="auto"); ok(nachsehen(f, "1" * 64, dict(NEU, sha256="1" * 64, stand=STAND + 2)) == ["1" * 64] and not os.path.exists(d) and U.bereit()["stand"] == STAND + 2, "im Release ersetzt: das alte wird verworfen, das neue geladen")
d = U.bereit()["ordner"]; f = Fenster(updates="auto"); nachsehen(f, "", None); f._finish_close()
ok(U.bereit() is None and not os.path.exists(d) and gerufen == [1], "aus dem Release genommen: wird nicht mehr eingespielt")
U.beim_beenden = echt

# ---------------------------------------------------------------- das Fenster „Laufwerke“ sieht auch selbst nach (wer das Hauptfenster nie öffnet)
from tropfen.data import config
class Lw:
    _updates_bg = LW.Fenster._updates_bg
    def __init__(self): self.sagt, self._geholt = [], None
    def _log_bg(self, t): self.sagt.append(t)
def lw_sehen(f, info, vor, **werte):
    config.save_config(dict({"updates": "auto", "update_geprueft": time.time() - vor * 3600, "sprache": "de"}, **werte)); U.verwerfen() if info == "leer" else None
    geladen = []
    def check(st, force=False): st.update(angebot=info["sha256"], geprueft=time.time()); return info
    def fertig(p, k): d = tempfile.mkdtemp(prefix="tropfen-update-"); leg("neu", d, "neu", "Tropfen.pyw"); return os.path.join(d, "neu")
    alt = {n: getattr(U, n) for n in ("check", "download", "prepare", "kind")}
    U.check, U.download, U.prepare, U.kind = check, lambda i, folder=None: geladen.append(1) or "zip", fertig, lambda: "quelle"
    try: f._updates_bg()
    finally:
        for n, x in alt.items(): setattr(U, n, x)
    return geladen
prog[0] = tempfile.mkdtemp(prefix="Tropfen Python ", dir=TMP); f = Lw()
ok(lw_sehen(f, NEU, 1) == [] and not f.sagt, "Laufwerke-Fenster: das Hauptfenster hat vor einer Stunde nachgesehen – nichts zu tun")
ok(lw_sehen(f, NEU, 7, update_paket="a" * 64 + " 1") == [1] and U.bereit() and "sobald auch das Fenster „Laufwerke“ zu ist" in f.sagt[0], "… nach sechs Stunden sieht es selbst nach und lädt")
c = config.load_config(); ok(time.time() - c["update_geprueft"] < 60 and c["update_paket"] == "0" * 64 + " 1", "… und schreibt es in die Einstellungen")
ok(lw_sehen(f, NEU, 7) == [], "… nicht zweimal dasselbe"); ok(lw_sehen(Lw(), NEU, 7, updates="aus") == [] and lw_sehen(Lw(), NEU, 7, updates="hinweis") == [], "… nur mit der Einstellung „auto“")
U.verwerfen(); os.remove(os.environ["TROPFEN_CONFIG"])
ok(not os.listdir(tempfile.tempdir), f"nichts bleibt im Temp-Ordner liegen {os.listdir(tempfile.tempdir)}")

def ende():
    shutil.rmtree(TMP, ignore_errors=True)
    print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
if not WIN:
    print("(der echte Durchlauf braucht Windows – übersprungen)"); ende()

# ---------------------------------------------------------------- Windows: kleines Test-Programm statt Tropfen
CSC = os.path.join(os.environ["SystemRoot"], "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
def programm(ordner, text, nummer="1.0.0.0"):
    """„warte N“: so lange laufen; „sag“: ALT oder NEU; sonst: Aufruf neben dem Programm aufschreiben"""
    os.makedirs(os.path.join(ordner, "_internal"), exist_ok=True); q = os.path.join(TMP, "p.cs"); kopf = f'[assembly: System.Reflection.AssemblyVersion("{nummer}")] [assembly: System.Reflection.AssemblyFileVersion("{nummer}")] '
    leg(kopf + 'class P { static void Main(string[] a) { if (a.Length > 1 && a[0] == "warte") System.Threading.Thread.Sleep(int.Parse(a[1]) * 1000); else if (a.Length > 0 && a[0] == "sag") System.Console.Write("' + text + '"); '
        'else System.IO.File.WriteAllText(System.IO.Path.Combine(System.AppDomain.CurrentDomain.BaseDirectory, "gestartet.txt"), string.Join(" ", a) + "|" + System.Environment.GetEnvironmentVariable("TROPFEN_NACH_UPDATE")); } }', q)
    subprocess.run([CSC, "/nologo", "/out:" + os.path.join(ordner, "Tropfen.exe"), q], check=True)
    leg(kopf + 'public class L { public static string T = "' + text + '"; }', q)
    subprocess.run([CSC, "/nologo", "/target:library", "/out:" + os.path.join(ordner, "_internal", "lib.dll"), q], check=True)
    leg(text, ordner, "_internal", "daten.txt"); leg(text, ordner, "_internal", f"nur-{text}.txt")
def stand():
    """'ALT' oder 'NEU', wenn ALLE Teile zusammenpassen – sonst eine Beschreibung der Mischung"""
    p = prog[0]
    try: exe = subprocess.run([os.path.join(p, "Tropfen.exe"), "sag"], capture_output=True, text=True, timeout=120).stdout
    except OSError as e: exe = type(e).__name__
    try: dll = "NEU" if "NEU".encode("utf-16-le") in open(os.path.join(p, "_internal", "lib.dll"), "rb").read() else "ALT"
    except OSError: dll = "fehlt"
    nur = "".join(x for x in ("ALT", "NEU") if os.path.exists(os.path.join(p, "_internal", f"nur-{x}.txt")))
    teile = (exe, dll, lies(p, "_internal", "daten.txt"), nur)
    return exe if len(set(teile)) == 1 else f"gemischt {teile}"
laeuft = lambda sek: subprocess.Popen([os.path.join(prog[0], "Tropfen.exe"), "warte", str(sek)])

if sys.argv[1:] == ["msi"]:                                  # ------------ Windows Installer (nur GitHub: installiert wirklich)
    prog[0] = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Tropfen")
    if not os.environ.get("GITHUB_ACTIONS") or os.path.exists(prog[0]): print("nur auf GitHub, und nur wenn kein Tropfen installiert ist"); sys.exit(1)
    def msi(text, nummer):
        dist = os.path.join(TMP, "dist-" + text); programm(dist, text, nummer); ziel = os.path.join(tempfile.mkdtemp(prefix="tropfen-update-"), f"Tropfen-{VERSION}-windows-x64.msi")
        r = subprocess.run(["wix", "build", os.path.join(ROOT, "packaging", "windows", "tropfen.wxs"), "-d", "Version=" + VERSION, "-d", "Dist=" + dist, "-arch", "x64", "-o", ziel], capture_output=True, text=True)
        if r.returncode: print(r.stdout[-1500:], r.stderr[-500:])
        return ziel
    import ctypes, re
    k32 = ctypes.WinDLL("kernel32"); k32.OpenMutexW.restype = ctypes.c_void_p; k32.CloseHandle.argtypes = [ctypes.c_void_p]
    def fertig():                                            # diese Sperre hält der Windows Installer während jeder Installation
        h = k32.OpenMutexW(0x00100000, False, "Global\\_MSIExecute")
        if h: k32.CloseHandle(h)
        return not h
    U.kind = lambda: "msi"
    # dieselbe Tropfen-Nummer, und eine Datei hat in der neuen Fassung die KLEINERE Dateiversion (z. B. auf einem anderen PC gebaut)
    m1, m2 = msi("ALT", "2.0.0.0"), msi("NEU", "1.0.0.0")
    r = subprocess.run(["msiexec", "/i", m1, "/passive", "/norestart"], timeout=180)
    ok(r.returncode == 0 and stand() == "ALT", f"MSI installiert ({r.returncode}, {stand()})")
    U.merken(dict(INFO, sha256=hashlib.sha256(open(m2, "rb").read()).hexdigest()), m2, "msi")
    l = laeuft(9); time.sleep(0.5); t0 = time.time()
    ok(U.beim_beenden(), "MSI: beim Beenden"); time.sleep(5)
    ok(l.poll() is None and stand() == "ALT" and os.path.exists(BEREIT), "das Laufwerke-Fenster läuft noch: der Installer wartet, nichts ist ausgetauscht")
    ok(bis(lambda: os.path.exists(LAEUFT) and stand() == "NEU", 90) and l.poll() is not None, f"danach ist alles neu, auch bei gleicher Nummer und kleinerer Dateiversion ({stand()}, {time.time() - t0:.0f} s)")
    ok(bis(fertig, 60), "der Installer ist fertig")
    alt = U.STAND; U.STAND = STAND + 1; ok(U.bereit() is None and not os.path.exists(m2) and not os.listdir(CFG), "nächster Start: aufgeräumt"); U.STAND = alt
    m3 = msi("ALT", "3.0.0.0"); U.merken(dict(INFO, sha256=hashlib.sha256(open(m3, "rb").read()).hexdigest()), m3, "msi")
    ok(U.vor_dem_start(["laufwerke", "--auto"]) and bis(lambda: lies(prog[0], "gestartet.txt"), 90) and lies(prog[0], "gestartet.txt") == "laufwerke --auto|1" and stand() == "ALT",
       f"beim Anmelden: erst einspielen, dann startet das Laufwerke-Fenster ({lies(prog[0], 'gestartet.txt')}, {stand()})")
    ok(bis(fertig, 60), "der Installer ist fertig"); U.verwerfen(); d = tempfile.mkdtemp(prefix="tropfen-update-"); shutil.copy(m1, os.path.join(d, "t.msi"))
    U.merken(INFO, os.path.join(d, "t.msi"), "msi"); ok(U.beim_beenden() is False and not os.path.exists(d), "Paket passt nicht mehr zur Prüfsumme: wird gelöscht, nicht installiert")
    # alle Pakete mit dem UpgradeCode von Tropfen – es darf nur eins sein
    code = re.search(r'UpgradeCode="([^"]+)"', lies(ROOT, "packaging", "windows", "tropfen.wxs")).group(1); kennung, buf = [], ctypes.create_unicode_buffer(39)
    while ctypes.windll.msi.MsiEnumRelatedProductsW("{" + code.upper() + "}", 0, len(kennung), buf) == 0: kennung.append(buf.value)
    ok(len(kennung) == 1, f"nach drei Installationen ist Tropfen genau einmal eingetragen ({kennung})")
    for n in kennung: subprocess.run(["msiexec", "/x", n, "/passive", "/norestart"], timeout=180)
    ok(not os.path.exists(os.path.join(prog[0], "Tropfen.exe")) and not os.path.exists(os.path.join(prog[0], "_internal")), "entfernt: keine Programmdatei bleibt übrig")
    ende()

# ---------------------------------------------------------------- portable Fassung
U.kind = lambda: "portable"
PRG = os.path.join(TMP, "Tropfen portabel & (Stick) 5% ö"); prog[0] = PRG
dist = os.path.join(TMP, "dist", "Tropfen"); programm(dist, "NEU"); leg("neu", dist, "LIESMICH.txt")
def laden():
    shutil.rmtree(PRG, ignore_errors=True); programm(PRG, "ALT"); leg("eigene Datei", PRG, "Notizen.txt"); U.verwerfen()
    subprocess.run(["icacls", PRG, "/grant", "*S-1-1-0:(OI)(CI)(RX)"], capture_output=True, check=True)      # „Jeder darf lesen“, wie auf einem USB-Stick
    z = os.path.join(tempfile.mkdtemp(prefix="tropfen-update-"), "p.zip")
    with zipfile.ZipFile(z, "w") as f:
        for w, _d, fs in os.walk(dist):
            for n in fs: f.write(os.path.join(w, n), os.path.relpath(os.path.join(w, n), os.path.dirname(dist)))
    p = U.prepare(z, "portable"); U.merken(INFO, p, "portable"); return p, z
rest = lambda: [n for n in os.listdir(PRG) if n.startswith("tropfen-update-")]
p, z = laden()
ok(p.startswith(PRG + os.sep) and stand() == "ALT" and not os.path.exists(z) and len(rest()) == 1, "neue Fassung liegt schon fertig neben der alten (gleiches Laufwerk), die alte ist unverändert")
l = laeuft(6); time.sleep(0.5)
ok(U.beim_beenden() and U.beim_beenden(), "beim Beenden (zwei Fenster fast gleichzeitig: zwei Skripte)"); time.sleep(3)
ok(l.poll() is None and stand() == "ALT", "ein zweites Tropfen läuft noch: nichts ist ausgetauscht, auch keine einzelne Datei")
l.wait(60); t0 = time.time()
ok(bis(lambda: stand() == "NEU" and not rest(), 30), f"danach ist alles ausgetauscht ({time.time() - t0:.1f} s später): {stand()} {rest()}")
da = lambda: (lies(PRG, "Notizen.txt"), lies(PRG, "LIESMICH.txt"), lies(PRG, "gestartet.txt"))      # der Virenscanner hält neue Dateien kurz fest, dann liest lies() nichts
ok(bis(lambda: da() == ("eigene Datei", "neu", None), 10), f"eigene Dateien bleiben, neue Teile sind da, nichts wurde gestartet {da()}")
subprocess.run(["icacls", os.path.join(PRG, "_internal", "lib.dll"), "/save", os.path.join(TMP, "rechte.txt")], capture_output=True)
r = open(os.path.join(TMP, "rechte.txt"), encoding="utf-16-le").read()      # in jeder Sprache gleich (SDDL): WD = „Jeder“
ok(";;;WD)" in r, f"die neuen Dateien haben die Rechte des Programmordners (auch an einem anderen PC lesbar) {r.split()}")
alt = U.STAND; U.STAND = STAND + 1; ok(U.bereit() is None and not os.listdir(CFG), "nächster Start: aufgeräumt"); U.STAND = alt
ok(bis(lambda: not os.listdir(tempfile.tempdir), 15), f"auch das Skript ist weg {os.listdir(tempfile.tempdir)}")

p, z = laden()
with open(os.path.join(PRG, "_internal", "daten.txt")):      # ein Teil klemmt: der Ordner lässt sich nicht umbenennen
    U.beim_beenden(); ok(bis(lambda: os.path.exists(LAEUFT), 20), "ein Teil klemmt (z. B. Virenscanner)"); time.sleep(1.5)
    ok(stand() == "ALT" and lies(PRG, "LIESMICH.txt") is None, f"alles steht wieder wie vorher ({stand()})")
ok(bis(lambda: stand() == "NEU" and not rest(), 30), f"… und beim nächsten Anlauf klappt es ({stand()}, {rest()})")

p, z = laden()
ok(U.vor_dem_start(["laufwerke", "--auto"]) and bis(lambda: lies(PRG, "gestartet.txt"), 30) and lies(PRG, "gestartet.txt") == "laufwerke --auto|1" and stand() == "NEU",
   f"beim Anmelden: erst einspielen, dann startet das Laufwerke-Fenster ({lies(PRG, 'gestartet.txt')}, {stand()})")
time.sleep(1); ende()
