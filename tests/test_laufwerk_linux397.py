"""3.9.7: Laufwerke unter Linux – Tropfen hängt selbst ein (linux.py: FUSE + Loop, Skript mit Systemrechten, arbeit.py).
   Echt geprüft: Container anlegen, einhängen, schreiben, „wird benutzt“, trennen, wieder öffnen, Absturz, Passwort-Frage
   abgebrochen, Ordner wie BitLocker mit Links, Rechten und Zeiten hin und zurück, ein untergeschobener Link statt des Ordners.
   Braucht Linux mit /dev/fuse und root oder „sudo -n“ (GitHub: ja); sonst laufen nur die Prüfungen ohne Einhängen."""
import os, random, shutil, stat, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
if not sys.platform.startswith("linux"):
    print("(nur Linux – übersprungen)\nALLE OK"); sys.exit(0)
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import arbeit as A, dienst as D, kopf as K, linux as X, ordner as O, traeger as T
from tropfen.laufwerk.volume import Laufwerk
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
BUND = {"s1_master": "Ox4#Pk9!Lm", "s2_master": "Qz7$Wr2@Vn", "s3_master": "Yt5%Hb8&Jc", "extra": parse_extra("Zusatz-Gf3?Kd6")}
MiB = 1 << 20
WEG = [] if os.geteuid() == 0 else ["sudo", "-n"]
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
def sh(cmd): return subprocess.run(cmd, shell=True, capture_output=True, text=True)
def wirft(f, art):
    try: f()
    except art as ex: return ex
    return None


if len(sys.argv) > 1 and sys.argv[1] == "kind":                # Absturz-Prüfung: dieser Prozess wird gleich hart beendet
    X.ROOT_WEG = WEG
    v = D.Verwaltung(log=lambda *a: None, kdf=KDF); e, _wh = v.neu_container(sys.argv[2], 200 * MiB, "Absturz", BUND)
    subprocess.run(["sh", "-c", 'printf fest > "$1/fest"; sync -f "$1"', "x", e.vpfad]); print(e.vpfad, flush=True); time.sleep(120); sys.exit(1)

TMP = tempfile.mkdtemp(prefix="lwlinux-"); os.chmod(TMP, 0o755)
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "cfg")

# ---------------------------------------------------------------- ohne Einhängen
c = os.path.join(TMP, "a.tlw"); T.container_anlegen(c, 80 * MiB); t = T.oeffnen(c)
lw, _wh = Laufwerk.anlegen(t, "a", [("bund", BUND, "x")], "fertig", {"art": "container"}, kdf=KDF)
dd = X.Dateidienst(lw, -1, os.getuid(), os.getgid()); ref = bytearray(1 * MiB); dd.schreiben(0, bytes(ref)); rnd = random.Random(397)
for _ in range(120):                                           # auch Stellen, die nicht auf Sektorgrenzen passen
    a = rnd.randrange(len(ref) - 5000); d = rnd.randbytes(rnd.choice((1, 17, 511, 512, 513, 4096, 4999)))
    dd.schreiben(a, d); ref[a:a + len(d)] = d
ok(all(dd.lesen(a, n) == bytes(ref[a:a + n]) for a, n in ((0, len(ref)), (1, 3), (511, 2), (512, 512), (4095, 4097), (99999, 12345))),
   "Datei-Sicht: Lesen und Schreiben an beliebigen Stellen (120 zufällige) wie im Speicher")
ok(dd.lesen(dd.groesse - 10, 100) == dd.lesen(dd.groesse - 10, 10) and dd.lesen(dd.groesse, 5) == b""
   and wirft(lambda: dd.schreiben(dd.groesse - 1, b"xx"), OSError), "Datei-Sicht: am Ende ist Schluss (kürzer gelesen, nicht darüber geschrieben)")
ok(dd.lesen(0, 4096) == lw.lesen(lw.lay["pad"], 4096 // lw.bs), "Datei-Sicht = Datenbereich der Tropfen-Partition")
t.close()
ok([X._name(x) for x in ("Privat", "a/b", "..", " x. ", "", "a\nb", "日本")] == ["Privat", "a_b", "Tropfen", "x", "Tropfen", "a_b", "日本"], "Namen für den Einhängepunkt ohne Schrägstriche und Steuerzeichen")
r = sh(f"env ANDROID_ROOT=/system {sys.executable} -c \"import sys; sys.path.insert(0, '{ROOT}'); from tropfen.laufwerk import linux as X; print(X.geht())\"")
ok(r.stdout.strip() == "False", "Android: nie")
w = tempfile.mkdtemp(dir=TMP); q = os.path.join(w, "q"); z = os.path.join(w, "z"); os.makedirs(q + "/u"); open(q + "/kaputt-" + "\udcff", "w").write("x"); os.symlink("u", q + "/l")
ar = A.Arbeiter(); dat, ords = ar.bestand(q); meld = []; ar.kopieren(q, z, meld.append)
ok(set(dat) == {"kaputt-\udcff", "l"} and ords == {"u"} and ar.vergleichen(q, z, dat, ords, meld.append) == [] and os.readlink(z + "/l") == "u",
   "Kopieren und Vergleichen im eigenen Prozess (auch Dateinamen, die kein UTF-8 sind)")
open(z + "/kaputt-\udcff", "w").write("y"); ok(ar.vergleichen(q, z, dat, ords) == [("kaputt-\udcff", "Inhalt anders")], "… und eine andere Datei fällt auf")
ok(isinstance(wirft(lambda: ar.kopieren(q + "/gibt-es-nicht/x", "/proc/nein"), O.OrdnerFehler), (O.OrdnerFehler, type(None))), "… Fehler kommen als Meldung an")

falsch = os.path.join(TMP, "bin"); os.makedirs(falsch); alt_pfad = os.environ["PATH"]
open(falsch + "/lsblk", "w").write("""#!/bin/sh
cat <<'J'
{"blockdevices": [{"name": "/dev/sda", "parttype": null, "size": 500107862016, "log-sec": 512, "model": "Samsung SSD", "children": [
  {"name": "/dev/sda1", "parttype": "c12a7328-f81f-11d2-ba4b-00a0c93ec93b", "size": 536870912, "log-sec": 512, "model": null}]},
 {"name": "/dev/sdb", "parttype": null, "size": 64023257088, "log-sec": 4096, "model": "SanDisk Ultra ", "children": [
  {"name": "/dev/sdb2", "parttype": "045826eb-5fc4-44b8-b2ca-223fc7fb4a7b", "size": 64000000000, "log-sec": 4096, "model": null}]},
 {"name": "/dev/sdc", "parttype": null, "size": "8000000000", "log-sec": "512", "model": null, "children": [{"name": "/dev/sdc1", "parttype": "0x7f", "size": "7900000000", "log-sec": "512"}]}]}
J
"""); os.chmod(falsch + "/lsblk", 0o755); os.environ["PATH"] = falsch + ":" + alt_pfad
ok([(x["pfad"], x["groesse"], x["bs"], x["modell"]) for x in X.partitionen()] == [("/dev/sdb2", 64000000000, 4096, "SanDisk Ultra"), ("/dev/sdc1", 7900000000, 512, "")],
   "unter Windows verschlüsselte Laufwerke werden am Partitionstyp erkannt (GPT und MBR), andere nicht")
open(falsch + "/lsblk", "w").write("#!/bin/sh\necho kaputt\nexit 1\n"); ok(X.partitionen() == [], "… lsblk ohne Ergebnis: einfach keine"); os.environ["PATH"] = alt_pfad

if not os.access("/dev/fuse", os.W_OK) or (WEG and subprocess.run(WEG + ["true"], capture_output=True).returncode) or sh("ls /dev/loop-control").returncode:
    print("(kein /dev/fuse, kein Loop oder keine Systemrechte – Einhängen übersprungen)")
    shutil.rmtree(TMP, ignore_errors=True); print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)

# ---------------------------------------------------------------- Container
X.ROOT_WEG = WEG
ICH, NICHT_ROOT = os.getuid(), os.geteuid() != 0
fremd = (lambda pf: subprocess.run((["sudo", "-n"] if NICHT_ROOT else []) + ["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", "ls", pf], capture_output=True).returncode != 0)
reste = lambda: sh("pgrep -f tropfen-laufwer[k]; ls -d /run/tropfen.* 2>/dev/null; losetup -a | grep platte.img").stdout
log = []
lsblk = X.partitionen; X.partitionen = lambda: []            # Laufwerke dieses Rechners gehen den Test nichts an
v = D.Verwaltung(log=log.append, kdf=KDF)
ok(v.linux and v.selbst and not v.anbinden and v.fs_standard == "ext4", "Linux: Tropfen bindet selbst ein, neue Laufwerke mit ext4")
c = os.path.join(TMP, "Mein Laufwerk.tlw"); e, wh = v.neu_container(c, 300 * MiB, "Bilder/2026", BUND)
pf = e.vpfad
ok(stat.S_IMODE(os.stat(c).st_mode) == 0o600 and e.eingebunden and os.path.ismount(pf) and os.path.basename(pf) == "Bilder_2026" and pf.startswith(("/media/", "/run/media/")) and K.wh2_lesen(wh) is not None, f"Container angelegt und eingehängt ({pf})")
st = os.stat(pf); ok((st.st_uid, stat.S_IMODE(st.st_mode), os.listdir(pf)) == (ICH, 0o700, []), "gehört dem Benutzer, nur er darf hinein, kein „lost+found“")
z = [x.split() for x in open("/proc/self/mounts") if "tropfen" in x or x.split()[1].replace("\\040", " ") == pf]
ok(len(z) >= 2 and all({"nosuid", "nodev"} <= set(x[3].split(",")) for x in z), "alles mit nosuid und nodev eingehängt")
daten = os.urandom(30 * MiB); open(pf + "/x.bin", "wb").write(daten); os.makedirs(pf + "/Ordner"); open(pf + "/Ordner/ä 日本.txt", "w").write("hallo")
ok(fremd(pf) and fremd(os.path.dirname(e.platte.bild)) or os.geteuid() == 0 and fremd(pf), "andere Benutzer kommen weder an das Laufwerk noch an die Platte")
f = open(pf + "/x.bin", "rb"); ex = wirft(lambda: v.trennen(e), X.Benutzt)
ok(ex is not None and "benutzt" in str(ex) and "python" in str(ex) and e.eingebunden and os.path.ismount(pf), "offene Datei: „wird benutzt“ mit dem Programm, nichts getrennt")
f.close(); v.trennen(e)
ok(not e.eingebunden and not e.lw.offen and not os.path.exists(pf) and not reste(), "getrennt: Schlüssel vergessen, Einhängepunkt, Gerät und Hilfsprogramm weg")
roh = open(c, "rb").read(); ok(daten[:4096] not in roh and b"hallo" not in roh and b"ext4" not in roh[:4096], "im Container steht nur Geheimtext")
v2 = D.Verwaltung(log=log.append, kdf=KDF); e2 = next(x for x in v2.suchen(None) if x.pfad == c)
ok(not v2.entsperren(e2, dict(BUND, s2_master="falsch falsch")), "falscher Schlüsselbund: bleibt zu")
v2.einbinden(e2, wh); ok(open(e2.vpfad + "/x.bin", "rb").read() == daten and open(e2.vpfad + "/Ordner/ä 日本.txt").read() == "hallo", "mit dem Wiederherstellungsschlüssel geöffnet: alle Daten da")
f = open(e2.vpfad + "/x.bin", "rb"); v2.trennen(e2, erzwingen=True); ok(not e2.eingebunden and not os.path.ismount(pf), "erzwungen getrennt, obwohl noch eine Datei offen ist"); f.close()
bis = time.time() + 15
while reste() and time.time() < bis: time.sleep(0.1)
ok(not reste(), "… und danach bleibt nichts übrig")

v2.einbinden(e2, BUND); pf2 = e2.vpfad; subprocess.run(WEG + ["umount", pf2], check=True); v2.suchen(None)
ok(not e2.eingebunden and not e2.lw.offen and e2.platte is None and not reste(), "von Hand ausgehängt: Tropfen merkt es, sperrt und räumt auf")
for _ in range(15): v2.einbinden(e2, BUND); v2.trennen(e2)
ok(not reste(), "15-mal schnell nacheinander ein- und ausgehängt: kein Hilfsprogramm bleibt übrig")
if T.belegt(c) >= os.path.getsize(c) * 0.99: print("PASS der Platz für den Container ist gleich fest belegt")
else: print("(dieses Dateisystem kann keinen Platz im Voraus belegen – übersprungen)")
frei = shutil.disk_usage(TMP).free; ex = wirft(lambda: v2.neu_container(os.path.join(TMP, "zu gross.tlw"), frei + 1024 * MiB, "x", BUND), T.TraegerFehler)
ok(ex is not None and "Zu wenig freier Platz" in str(ex) and not os.path.exists(os.path.join(TMP, "zu gross.tlw")), "kein Container, der größer ist als der freie Platz")
n5 = os.path.join(TMP, "Zeile\nzwei \\n"); os.makedirs(n5); open(n5 + "/a", "w").write("1"); e9, _w = v2.ordner_verschluesseln(n5, "x", BUND)
ok(e9.vpfad == n5 and os.path.ismount(n5) and open(n5 + "/a").read() == "1", "Ordner mit Zeilenumbruch und \\n im Namen"); v2.trennen(e9)

# ---------------------------------------------------------------- Passwort-Frage abgebrochen, kein Passwort-Fenster
c3 = os.path.join(TMP, "nein.tlw"); n = len(v2.eintraege)
X.ROOT_WEG = ["sh", "-c", "exit 126", "x"]; ex = wirft(lambda: v2.neu_container(c3, 100 * MiB, "nein", BUND), X.Abgebrochen)
ok(ex is not None and not os.path.exists(c3) and len(v2.eintraege) == n and v2.linux, "Passwort-Frage abgebrochen: klare Meldung, der leere Container ist wieder weg")
X.ROOT_WEG = ["sh", "-c", "echo No authentication agent found. >&2; exit 127", "x"]; e3, _w = v2.neu_container(c3, 100 * MiB, "nein", BUND)
ok(e3.ziel is not None and e3.platte is None and not v2.linux and "iscsiadm" in v2.linux_befehle(e3), "kein Passwort-Fenster: wie früher mit Befehlen"); v2.trennen(e3)
X.ROOT_WEG = WEG

# ---------------------------------------------------------------- Absturz
c4 = os.path.join(TMP, "absturz.tlw"); k = subprocess.Popen([sys.executable, os.path.abspath(__file__), "kind", c4], stdout=subprocess.PIPE, text=True); pk = k.stdout.readline().strip()
sch = subprocess.Popen(["dd", "if=/dev/zero", f"of={pk}/wild", "bs=1M", "count=60", "status=none"], stderr=subprocess.DEVNULL); time.sleep(0.3)
war = os.path.ismount(pk); k.kill(); k.wait(10); t0 = time.time()
while (os.path.ismount(pk) or reste()) and time.time() - t0 < 20: time.sleep(0.1)
ok(war and not os.path.ismount(pk) and not reste() and sch.wait(20) is not None, f"Tropfen hart beendet, während geschrieben wird: aufgeräumt ({time.time() - t0:.1f} s)")
v4 = D.Verwaltung(log=log.append, kdf=KDF); v4.container_hinzufuegen(c4); e4 = v4.eintraege[-1]; v4.einbinden(e4, BUND)
ok(open(e4.vpfad + "/fest").read() == "fest", "… und das Laufwerk ist danach heil"); v4.trennen(e4)

# ---------------------------------------------------------------- Ordner wie BitLocker
o = os.path.join(TMP, "Mein Ordner"); os.makedirs(o + "/unter/tief"); os.makedirs(o + "/zu")
open(o + "/a.txt", "w").write("hallo"); open(o + "/unter/tief/b.bin", "wb").write(daten[:3 * MiB]); open(o + "/start.sh", "w").write("#!/bin/sh\n"); os.chmod(o + "/start.sh", 0o755)
open(o + "/nurlesen", "w").write("x"); os.chmod(o + "/nurlesen", 0o444); open(o + "/zu/drin", "w").write("y"); os.chmod(o + "/zu", 0o555)
os.link(o + "/a.txt", o + "/unter/a-nochmal.txt"); os.symlink("a.txt", o + "/link"); os.symlink("unter/tief", o + "/ordnerlink"); os.symlink("/gibt/es/nicht", o + "/kaputt"); os.utime(o + "/unter", (1e9, 1e9)); os.chmod(o, 0o750)
def bild(p):
    out = {}
    for d, ds, fs in os.walk(p):
        for x in [""] + ds + fs:
            q = os.path.join(d, x) if x else d; s = os.lstat(q); r = os.path.relpath(q, p); zeit = 0 if stat.S_ISDIR(s.st_mode) and r != "unter" else int(s.st_mtime)
            out[r] = (oct(s.st_mode), zeit, os.readlink(q) if stat.S_ISLNK(s.st_mode) else open(q, "rb").read() if stat.S_ISREG(s.st_mode) else None)
    return out
vorher = bild(o); v5 = D.Verwaltung(log=log.append, kdf=KDF); e5, wh5 = v5.ordner_verschluesseln(o, "Mein Ordner", BUND)
ok(e5.vordner == o == e5.vpfad and os.path.ismount(o) and bild(o) == vorher, "Ordner verschlüsselt: am selben Platz, Inhalt, Rechte, Zeiten und Links genau gleich")
ok(os.path.samefile(o + "/a.txt", o + "/unter/a-nochmal.txt"), "… eine Datei mit zwei Namen bleibt eine Datei")
open(o + "/neu", "w").write("neu"); v5.trennen(e5)
ok(os.listdir(o) == [O.HINWEIS] and not os.path.ismount(o) and stat.S_IMODE(os.stat(o).st_mode) == 0o500 and "Rechtsklick" not in open(o + "/" + O.HINWEIS, encoding="utf-8-sig").read(), "gesperrt: nur der Hinweis, Ordner schreibgeschützt")
if NICHT_ROOT: ok(isinstance(wirft(lambda: open(o + "/x", "w"), OSError), PermissionError), "gesperrt: es lässt sich nichts hineinschreiben")
v5.einbinden(e5, BUND); ok(open(o + "/neu").read() == "neu", "entsperrt: Neues ist da"); os.remove(o + "/neu"); v5.trennen(e5)
opfer = os.path.join(TMP, "opfer"); os.makedirs(opfer); O.hinweis_entfernen(o); os.rmdir(o); os.symlink(opfer, o)
ex = wirft(lambda: v5.einbinden(e5, BUND), O.OrdnerFehler)
ok(ex is not None and "Link" in str(ex) and not os.path.ismount(opfer) and os.listdir(opfer) == [] and not e5.eingebunden and not reste(), "statt des Ordners liegt da ein Link: klare Meldung, nichts eingehängt")
v5.entsperren(e5, BUND); pl = X.Platte(e5.lw, "x", o).start(); ex = wirft(lambda: pl.einhaengen(im_ordner=True), X.LinuxFehler); pl.ende(); e5.lw.sperren()
ok(ex is not None and not os.path.ismount(opfer) and not reste(), "… auch das Skript mit Systemrechten hängt nichts durch einen Link hindurch ein")
if ICH:
    v5.entsperren(e5, BUND); pl = X.Platte(e5.lw, "x", "/usr/local/share").start(); ex = wirft(lambda: pl.einhaengen(im_ordner=True), X.LinuxFehler); pl.ende(); e5.lw.sperren()
    ok(ex is not None and not os.path.ismount("/usr/local/share") and not reste(), "… und nichts über einen Ordner, der einem anderen Benutzer gehört")
os.remove(o); os.makedirs(o); v5.einbinden(e5, BUND)
os.makedirs(o + "/System Volume Information"); open(o + "/System Volume Information/WPSettings.dat", "w").write("x"); os.chmod(o + "/System Volume Information", 0); os.makedirs(o + "/$RECYCLE.BIN/S-1")   # legt Windows auf jedem Laufwerk an
v5.ordner_zurueck(e5)
ok(bild(o) == vorher and not os.path.ismount(o) and not os.path.exists(O.container_fuer(o)) and not reste(), "Ordnerschutz entfernt: alles wie vorher (ohne die Systemordner des Laufwerks), Container gelöscht")
# Der Vergleich muss wirklich aus dem Container lesen: Kippt dort nach dem Kopieren etwas, darf kein Original verschwinden
h = os.path.join(TMP, "Heikel"); os.makedirs(h); open(h + "/wichtig.bin", "wb").write(daten[:MiB]); echt_k = A.Arbeiter.kopieren
def gekippt(self, q, z, say=print):
    echt_k(self, q, z, say); subprocess.run(["sync", "-f", z], check=True); lw = v5.eintraege[-1].lw; a = lw.lay["pad"]
    n = next(i for i in range(0, lw.lay["daten"], 2048) if any(lw.lesen(a + i + k * 8, 1) == daten[:512] for k in range(256)))
    k = next(k for k in range(256) if lw.lesen(a + n + k * 8, 1) == daten[:512]); lw.t.write((n + k * 8) * lw.bs, os.urandom(lw.bs))
A.Arbeiter.kopieren = gekippt; ex = wirft(lambda: v5.ordner_verschluesseln(h, "Heikel", BUND), O.OrdnerFehler); A.Arbeiter.kopieren = echt_k
ok(ex is not None and "NICHTS gelöscht" in str(ex) and open(h + "/wichtig.bin", "rb").read() == daten[:MiB] and not os.path.exists(O.container_fuer(h)) and not reste(),
   "Fehler im Container nach dem Kopieren: fällt beim Vergleichen auf, kein Original gelöscht")

# ---------------------------------------------------------------- umbenannt, verschoben, an einem anderen PC
u1, u2 = os.path.join(TMP, "alt"), os.path.join(TMP, "neu ä"); os.makedirs(u1 + "/Akten"); open(u1 + "/Akten/a", "w").write("A"); eu, _w = v5.ordner_verschluesseln(u1 + "/Akten", "Akten", BUND)
os.rename(u1, u2); v5.suchen(None); open(u2 + "/Akten/b", "w").write("B")
ok(eu.eingebunden and eu.vpfad == eu.ordner == u2 + "/Akten" and eu.pfad == u2 + "/Akten.tropfen.tlw", "Ordner darüber umbenannt, während offen: Tropfen findet den neuen Ort")
os.rename(u2, u1); v5.trennen(eu)
ok(os.listdir(u1 + "/Akten") == [O.HINWEIS] and eu.pfad == u1 + "/Akten.tropfen.tlw" and not reste() and not os.path.exists(u2), "… und trennt richtig, auch wenn er gleich noch einmal umbenannt wird")
v6 = D.Verwaltung(log=log.append, kdf=KDF); os.rename(u1, u2); e6 = v6.ordner_finden(u2 + "/Akten")
ok(e6 is not None and e6.ordner == u2 + "/Akten" and v6.ordner_finden(u2) is None, "gesperrt umgezogen (z. B. USB-Stick an einem anderen PC): der Container daneben wird gefunden")
v6.einbinden(e6, BUND); ok(sorted(os.listdir(u2 + "/Akten")) == ["a", "b"] and e6.vpfad == u2 + "/Akten", "… und geht dort auf, wo er jetzt liegt"); v6.trennen(e6)
os.rename(u2 + "/Akten", u2 + "/Belege"); e7 = v6.ordner_finden(u2 + "/Belege")
ok(e7 is not None and e7.ordner == u2 + "/Belege" and sorted(os.listdir(u2)) == ["Belege", "Belege.tropfen.tlw"] and e6 not in v6.eintraege, "nur der gesperrte Ordner umbenannt: sein Container kommt mit")
v6.einbinden(e7, BUND); ok(open(u2 + "/Belege/a").read() == "A", "… und geht auf"); v6.trennen(e7)
shutil.copytree(u2 + "/Belege", u2 + "/Kopie"); ok(v6.ordner_finden(u2 + "/Kopie") is None and os.path.exists(u2 + "/Belege.tropfen.tlw"), "Kopie des gesperrten Ordners: ist kein Tropfen-Ordner, der echte bleibt unberührt")
os.chmod(u2 + "/Kopie", 0o700); shutil.copy(u2 + "/Belege.tropfen.tlw", u2 + "/Sicherung.tlw"); ek = v6.container_hinzufuegen(u2 + "/Sicherung.tlw"); v6.einbinden(ek, BUND)
ok(ek.ordner == "" and ek.vpfad.startswith(("/media/", "/run/media/")) and open(ek.vpfad + "/a").read() == "A", "Sicherungskopie des Containers: geht als normales Laufwerk auf, nicht im Ordner des Originals"); v6.trennen(ek)
for x in ("/etc", "/usr/share", "/var/lib"): ex = wirft(lambda: O.pruefen(x), O.OrdnerFehler); ok(ex is not None and "das System" in str(ex), f"{x}: Systemordner werden nie gesperrt")
ok(not any(O._geschuetzt(x) for x in ("/run/media/anna/Stick/Fotos", "/var/home/anna/Fotos", "/media/anna/Stick/Fotos")), "USB-Sticks und Benutzerordner unter /run/media und /var/home gehen")
g = os.path.join(TMP, "Rest"); os.makedirs(g); open(g + "/a", "w").write("1"); echt = O.originale_loeschen
def geaendert(w, dateien, say=None): open(os.path.join(w, "a"), "w").write("neu geschrieben"); return echt(w, dateien, say)
O.originale_loeschen = geaendert; ex = wirft(lambda: v5.ordner_verschluesseln(g, "Rest", BUND), O.OrdnerRest); O.originale_loeschen = echt
e6 = v5.eintraege[-1]; ok(ex is not None and e6.lw.kopf["ordner_zustand"] == "kopiert" and not e6.eingebunden and not reste() and open(g + "/a").read() == "neu geschrieben", "während des Kopierens geändert: Original bleibt, nichts verloren")
v5.ordner_fertig(e6); ok(os.path.ismount(g) and open(g + "/a").read() == "neu geschrieben", "„Ordner fertig sperren“: neue Fassung übernommen"); v5.trennen(e6)
os.mkfifo(o + "/pipe"); ex = wirft(lambda: O.pruefen(o), O.OrdnerFehler); ok(ex is not None and ex.liste == ["pipe"], "Pipes und Gerätedateien: klare Meldung"); os.remove(o + "/pipe")

# ---------------------------------------------------------------- NTFS (auch für Windows), wenn dieser Rechner es kann
if "NTFS" in X.dateisysteme() and (shutil.which("mount.ntfs-3g", path=X.SUCHPFAD) or sh(" ".join(WEG + ["modprobe", "-n", "ntfs3"])).returncode == 0):
    c7 = os.path.join(TMP, "n.tlw"); e7, _w = v5.neu_container(c7, 120 * MiB, "Für Windows", BUND, fs="NTFS"); open(e7.vpfad + "/w.txt", "w").write("win"); tr = e7.platte.treiber; v5.trennen(e7)
    v5.entsperren(e7, BUND); erster = e7.lw.lesen(e7.lw.lay["pad"], 1); v5.einbinden(e7); inhalt = open(e7.vpfad + "/w.txt").read(); v5.trennen(e7)
    ok(erster[3:11] == b"NTFS    " and inhalt == "win", f"Container mit NTFS für Linux und Windows ({tr})")
    # ---------------------------------------------------------------- USB-Stick, der unter Windows verschlüsselt wurde
    if all(shutil.which(x, path=os.environ["PATH"] + ":" + X.SUCHPFAD) for x in ("sfdisk", "partx", "ntfscp")):
        st1 = os.path.join(TMP, "stick.img"); open(st1, "wb").truncate(170 * MiB)
        subprocess.run(["sfdisk", "-q", st1], input=f"label: gpt\nstart=2048, size={150 * 2048}, type={K.GPT_TROPFEN}\nstart={151 * 2048}, size={10 * 2048}, type={K.GPT_BASIC}\n", text=True, check=True, env=dict(os.environ, PATH=os.environ["PATH"] + ":" + X.SUCHPFAD))
        t = T.oeffnen(st1, base=MiB, size=150 * MiB); lw8, wh8 = Laufwerk.anlegen(t, "Windows-Stick", [("bund", BUND, "x")], "fertig", {"art": "partition", "fs": "NTFS"}, kdf=KDF)
        nt, wt = os.path.join(TMP, "ntfs.img"), os.path.join(TMP, "w.txt"); open(nt, "wb").truncate(lw8.lay["daten"] * 512); open(wt, "w").write("aus Windows")
        umg = dict(os.environ, PATH=os.environ["PATH"] + ":" + X.SUCHPFAD); subprocess.run(["mkntfs", "-F", "-Q", "-q", nt], check=True, capture_output=True, env=umg); subprocess.run(["ntfscp", "-f", nt, wt, "w.txt"], check=True, capture_output=True, env=umg)
        lw8.schreiben(lw8.lay["pad"], open(nt, "rb").read()); t.close()
        dev = subprocess.run(WEG + ["losetup", "--find", "--show", "--partscan", st1], capture_output=True, text=True, check=True).stdout.strip(); time.sleep(0.3)
        if not os.path.exists(dev + "p1"): subprocess.run(WEG + ["partx", "-a", dev], check=True)
        if shutil.which("udevadm", path=umg["PATH"]): subprocess.run(["udevadm", "settle", "--timeout=20"], env=umg)      # erst jetzt hat das System den Besitzer gesetzt
        g = dev + "p1"; besitzer = lambda x: (os.stat(x).st_uid, os.stat(x).st_gid); vor = besitzer(g)
        X.partitionen = lambda: [{"pfad": g, "groesse": 150 * MiB, "bs": 512, "modell": "SanDisk Ultra"}]
        v8 = D.Verwaltung(log=log.append, kdf=KDF); e8 = next(x for x in v8.suchen(None) if x.quelle == "partition")
        ok(e8.ort == g and ((e8.name, e8.fehler_art, e8.lw) == ("SanDisk Ultra", "rechte", None) if NICHT_ROOT else e8.name == "Windows-Stick"), "verschlüsselter Stick steht in der Liste" + (", noch ohne Rechte" if NICHT_ROOT else ""))
        ok(not v8.entsperren(e8, dict(BUND, s1_master="falsch falsch")) and besitzer(g) == vor, "falscher Schlüsselbund: bleibt zu, das Gerät gehört wieder dem System")
        erstes = e8.platte; v8.einbinden(e8, BUND); ok((not NICHT_ROOT or e8.platte is erstes) and e8.name == "Windows-Stick" and open(e8.vpfad + "/w.txt").read() == "aus Windows", "danach mit dem richtigen – ohne neue Passwort-Frage: Dateien aus Windows da")
        open(e8.vpfad + "/l.txt", "w").write("aus Linux"); v8.trennen(e8); ok(not e8.eingebunden and e8.platte is None and besitzer(g) == vor and (e8.t is None or not NICHT_ROOT), "getrennt: Tropfen hält das Gerät nicht mehr fest")
        if NICHT_ROOT:                                        # gerade erst eingesteckt: Das System setzt die Gruppe, während Tropfen das Gerät geliehen hat
            geoeffnet = X.Platte.geoeffnet
            def spaet(p): subprocess.run(WEG + ["chgrp", "24", g], check=True); geoeffnet(p)
            X.Platte.geoeffnet = spaet; v8.einbinden(e8, BUND); v8.trennen(e8); X.Platte.geoeffnet = geoeffnet
            ok(besitzer(g) == (vor[0], 24), "Tropfen gibt nur den Besitzer zurück, die neue Gruppe bleibt"); subprocess.run(WEG + ["chgrp", str(vor[1]), g], check=True)
        v8.einbinden(e8, wh8); ok(open(e8.vpfad + "/l.txt").read() == "aus Linux", "wieder geöffnet (Wiederherstellungsschlüssel): Geschriebenes ist da"); v8.trennen(e8); e8.schliessen()
        vor2 = besitzer(dev + "p2"); ex = wirft(lambda: X.Platte(None, "x", "", print, partition=dev + "p2").start(), X.LinuxFehler)
        ok(ex is not None and besitzer(dev + "p2") == vor2 and not reste().replace(dev, ""), "andere Partitionen rührt das Hilfsprogramm nicht an")
        subprocess.run(WEG + ["partx", "-d", dev], capture_output=True); ok(subprocess.run(WEG + ["losetup", "-d", dev]).returncode == 0, "der Stick lässt sich abziehen")
else: print("(NTFS kann dieser Rechner nicht – übersprungen)")
ok(not reste(), "am Ende ist alles aufgeräumt")
shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
