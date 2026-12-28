"""3.9.7, Grok „High 1“: gespeicherte Schlüsselbunde auf dem Gerät verschlüsselt (tropfen/data/tresor.py).
   1. Passwort + Wiederherstellungsschlüssel: nichts Lesbares bleibt übrig, auch keine Namen; S1 UND S2 sind nötig
   2. gesperrt: klare Meldungen, und der Geräte-Sync meldet nichts als gelöscht
   3. Stromausfall an JEDER Stelle des Ein- und Ausschaltens: kein Schlüsselbund geht verloren
   4. Konto-Schutz: DPAPI, macOS „security“ und Linux „secret-tool“ (Attrappen mit denselben Aufrufen)
   5. gefälschte und beschädigte Dateien
   6. Oberfläche mit echtem Tk: einschalten, sperren, beim Start entsperren, speichern im gesperrten Zustand, Laufwerke-Fenster
   Aufruf: python test_tresor397.py ..            (Linux ohne Bildschirm: xvfb-run)"""
import json, os, stat, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..")))
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(1, os.path.join(HERE, "stubs_nacl"))
D = tempfile.mkdtemp(prefix="tresor397_")
os.environ["TROPFEN_CONFIG"] = os.path.join(D, "start", "einstellungen.json")
from tropfen.core.backends import _xdec
from tropfen.core.primitives import hkdf_sha512
from tropfen.core.s1daten import S1Daten
from tropfen.data import autobund as A, kontakte as K, sync as S, tresor as T
from tropfen.laufwerk import kopf
T.KDF_T, T.KDF_M = 1, 8192                                 # nur im Test: schnelle Ableitung (Aufbau unverändert)
PW, fails = "wolke-treppe-geige-salz-mond", 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


def neu(name, personen=("Anna Müller", "Bert"), auto=2, sync=True):
    d = os.path.join(D, name); kd = os.path.join(d, K.DIR_NAME)
    for p in personen: K.save(p, f"S1-{p}", f"S2-{p}", f"S3-{p}", "zusatz", folder=kd)
    for i in range(auto): A.auto_save(f"a{i}-eins", f"a{i}-zwei", f"a{i}-drei", "", f"Tausch {i}", d)
    if sync:
        dev = S.load_device(kd); dev["ziele"] = {"kind": "gist", "token": "ghp_GEHEIM"}; dev["passwort"] = "sync-passwort-geheim"; S.save_device(dev, kd)
    return d, kd


def dateien(d): return sorted(os.path.relpath(os.path.join(a, f), d) for a, _b, fs in os.walk(d) for f in fs)
def alles(d): return b"".join(open(os.path.join(d, f), "rb").read() for f in dateien(d))
def fehler(fn):
    try: fn(); return ""
    except Exception as e: return type(e).__name__ + ": " + str(e)


# ---------------------------------------------------------------- 1. Passwort + Wiederherstellung
d, kd = neu("eins"); wh = kopf.wh2_neu(); vorher = {n: K.load(n, kd)[0] for n in ("Anna Müller", "Bert")}
ok(T.zustand(d) == "aus" and b"S1-Anna" in alles(d), "ohne Schutz: wie bisher lesbar (Ausgangslage)")
n = T.einrichten(d, passwort=PW, wieder=wh)
ok(n == 5 and T.zustand(d) == "offen" and T.arten(d) == ["passwort", "wiederherstellung"], "eingeschaltet, 5 Dateien umgezogen")
roh = alles(d)
ok(not [g for g in (b"S1-", b"S2-", b"Anna", b"Bert", b"ghp_", b"sync-passwort", b"Tausch", b"eins", b"tropfen-schl") if g in roh]
   and not [f for f in dateien(d) if "anna" in f.lower() or "bert" in f.lower()], "nichts Lesbares mehr da – auch keine Namen in Dateinamen")
ok({n: K.load(n, kd)[0] for n in vorher} == vorher and [x[0] for x in K.list_all(kd)] == ["Anna Müller", "Bert"], "offen: alle Schlüsselbunde unverändert lesbar")
ok(A.auto_load(d)[0]["s1_master"] == "a1-eins" and S.load_device(kd)["ziele"]["token"] == "ghp_GEHEIM", "automatischer Schlüsselbund und Sync-Einstellungen auch")
p = K._file_for("Bert", kd); b = open(p, "rb").read(); tid, k = T._k(d); nonce = b[5:29]
innen = _xdec(b[29:], b"Tropfen/Tresor/Datei|bund", nonce, hkdf_sha512(k, tid.encode(), b"Tropfen/Tresor/S2", 32))
ok(b"Bert" not in innen and b"S1-" not in innen and b"Bert" in S1Daten(hkdf_sha512(k, tid.encode(), b"Tropfen/Tresor/S1", 32), b"Tropfen/Tresor").entschluesseln(innen, nonce),
   "erst S1, dann S2: ohne S2 bleibt S1-Geheimtext stehen")
K.save("Cara", "S1-c", "S2-c", "S3-c", "", folder=kd); K.save("bert", "neu1", "neu2", "neu3", "", folder=kd)
ok([x[0] for x in K.list_all(kd)] == ["Anna Müller", "Bert", "Cara"] and K.load("BERT", kd)[0]["s1_master"] == "neu1"
   and all(f.endswith((".trpk", "tresor.json")) for f in dateien(d)), "speichern und überschreiben im Schutz: verschlüsselt, keine doppelten")
K.delete("Cara", kd); ok([x[0] for x in K.list_all(kd)] == ["Anna Müller", "Bert"], "löschen geht")
T.sperren(d)
ok(T.zustand(d) == "zu" and not T.oeffnen("falsches-passwort-123", d) and not T.oeffnen(kopf.wh2_neu(), d) and T.zustand(d) == "zu", "falsches Passwort und falscher Wiederherstellungsschlüssel öffnen nicht")
ok(T.oeffnen(" ".join(wh.split()), d) and T.zustand(d) == "offen", "Wiederherstellungsschlüssel öffnet (auch mit Zeilenumbrüchen)")
T.sperren(d); ok(T.oeffnen(PW, d), "Passwort öffnet")
T.schloss_setzen("passwort", "anderes-langes-passwort-77", d); T.sperren(d)
ok(not T.oeffnen(PW, d) and T.oeffnen("anderes-langes-passwort-77", d), "Passwort ändern: das alte gilt nicht mehr")
ok("Ein Schloss muss bleiben" in fehler(lambda: T.schloss_setzen("passwort", None, d)), "das letzte Schloss lässt sich nicht entfernen")
ok("zu schwach" in fehler(lambda: T.schloss_setzen("passwort", "kurz", d)), "schwaches Passwort wird abgelehnt")

# ---------------------------------------------------------------- 2. gesperrt
T.sperren(d); dev = {"base": {S.item_id("Anna Müller"): {}}, "id": "x"}
ok(K.list_all(kd) == [] and all("gesperrt" in fehler(f) for f in (lambda: K.load("bert", kd), lambda: K.save("Neu", "1", "2", "3", "", folder=kd), lambda: A.auto_load(d),
   lambda: S.load_device(kd), lambda: S.local_state(dev, kd))), "gesperrt: überall „bitte erst entsperren“, der Sync hält nichts für gelöscht")
ok("Neu" not in "".join(dateien(d)) and T.zustand(d) == "zu", "gesperrt wird nichts lesbar danebengelegt")
T.oeffnen("anderes-langes-passwort-77", d); n = T.ausschalten(d)
ok(n == 7 and T.zustand(d) == "aus" and K.load("Anna Müller", kd)[0] == vorher["Anna Müller"] and A.auto_load(d)[0]["s1_master"] == "a1-eins"
   and not [f for f in dateien(d) if f.endswith(".trpk") or "tresor" in f], "ausschalten: alles wieder wie vorher (auch die zwei im Papierkorb)")


# ---------------------------------------------------------------- 3. Stromausfall an jeder Stelle
class Strom(BaseException): pass


def mit_ausfall(n, fn):
    """fn() ausführen und beim n-ten Schreiben, Umbenennen oder Löschen abbrechen – mal davor, mal danach."""
    z, echt = [0], (T.write_private_file, os.remove, os.replace)
    def huelle(f):
        def g(*a, **kw):
            z[0] += 1
            if z[0] == n: raise Strom()
            r = f(*a, **kw)
            if z[0] == n + 0.5: raise Strom()
            return r
        return g
    T.write_private_file, os.remove, os.replace = map(huelle, echt)
    try: fn(); return False
    except Strom: return True
    finally: T.write_private_file, os.remove, os.replace = echt


def heil(d, kd, w):
    if T.zustand(d) != "aus":
        T._OFFEN.clear()
        if not T.oeffnen(PW, d): return "geht nicht auf"
    if [x[0] for x in K.list_all(kd)] != ["Anna Müller", "Bert"]: return f"Personen: {[x[0] for x in K.list_all(kd)]}"
    if any(K.load(x, kd)[0] != w[x] for x in w): return "Inhalt anders"
    if A.auto_load(d)[0]["s1_master"] != "a1-eins" or S.load_device(kd)["ziele"]["token"] != "ghp_GEHEIM": return "auto/sync"
    if T.zustand(d) == "offen" and (b"S1-" in alles(d) or [f for f in dateien(d) if f.endswith(".json") and f != "tresor.json"]): return "Lesbares übrig"
    if T.zustand(d) == "aus" and [f for f in dateien(d) if f.endswith(".trpk")]: return "Verschlüsseltes übrig"
    return ""


schlecht, stellen = [], 0
for i in range(1, 60):
    d, kd = neu(f"ein{i}")
    if not mit_ausfall(i, lambda: T.einrichten(d, passwort=PW)): break
    stellen += 1; f = heil(d, kd, vorher)
    if f: schlecht.append((i, f))
ok(stellen >= 11 and not schlecht, f"Einschalten: Abbruch an {stellen} Stellen – nichts verloren, nichts Lesbares übrig {schlecht or ''}")
schlecht, stellen = [], 0
for i in range(1, 60):
    d, kd = neu(f"aus{i}"); T.einrichten(d, passwort=PW)
    if not mit_ausfall(i, lambda: T.ausschalten(d)): break
    stellen += 1; f = heil(d, kd, vorher)
    if f: schlecht.append((i, f))
ok(stellen >= 11 and not schlecht, f"Ausschalten: Abbruch an {stellen} Stellen – nichts verloren, kein Mischzustand {schlecht or ''}")
d, kd = neu("rest"); alt = os.path.join(kd, ".anna_12345678.json.0a1b2c3d.tmp"); open(alt, "w").write("S1-Anna halb geschrieben"); os.utime(alt, (1, 1))
fremd = os.path.join(d, ".etwas.0a1b2c3d.tmp"); open(fremd, "w").write("fremd"); os.utime(fremd, (1, 1)); T.einrichten(d, passwort=PW)
ok(not os.path.exists(alt) and os.path.exists(fremd), "halb geschriebene Reste mit Geheimnissen verschwinden, fremde Dateien bleiben")
d, kd = neu("zwei"); T.einrichten(d, passwort=PW); k0 = json.loads(K.text_lesen(K._file_for("Bert", kd))); k0["s1_master"] = "von Hand kopiert"
open(K.datei_klar("Bert", kd), "w", encoding="utf-8").write(json.dumps({x: v for x, v in k0.items() if x not in ("check", "pruef")})); os.utime(K.datei_klar("Bert", kd), (time.time() + 9, time.time() + 9))
T.sperren(d); T.oeffnen(PW, d)
ok(not os.path.exists(K.datei_klar("Bert", kd)) and len([f for f in dateien(d) if ".alt-" in f]) == 1, "zwei verschiedene Fassungen: die neuere gilt, die ältere bleibt verschlüsselt daneben")

# ---------------------------------------------------------------- 4. Konto-Schutz
if T.konto_dienst() in ("dpapi", "keychain"):              # Windows/macOS (auch auf GitHub): der ECHTE Schutz des Systems
    d, kd = neu("echt"); T.einrichten(d, konto=True); T.sperren(d); auf_ = T.oeffnen_konto(d)
    ok(auf_ and K.load("Bert", kd)[0] == vorher["Bert"] and b"S1-" not in alles(d), f"echter Konto-Schutz dieses Systems ({T.KONTO_NAMEN[T.konto_dienst()]}): verschlüsselt und ohne Eingabe wieder offen")
    T.ausschalten(d); ok(T.zustand(d) == "aus" and K.load("Bert", kd)[0] == vorher["Bert"], "… und wieder ausgeschaltet")
BIN = os.path.join(D, "bin"); os.makedirs(BIN); LAGER = os.path.join(D, "lager.json"); PFAD = os.environ["PATH"]
ATTRAPPE = f'''#!{sys.executable}
import json, os, shlex, sys
L = {LAGER!r}; d = json.load(open(L)) if os.path.exists(L) else {{}}; a = sys.argv[1:]; art = os.path.basename(sys.argv[0])
def ende(): json.dump(d, open(L, "w")); sys.exit(0)
if art == "security":
    if a == ["-i"]:
        z = shlex.split(sys.stdin.read()); assert z[:2] == ["add-generic-password", "-U"], z
        o = dict(zip(z[2::2], z[3::2])); d["mac|" + o["-a"] + "|" + o["-s"]] = o["-w"]; ende()
    o = dict(zip(a[1::2], a[2::2])); s = "mac|" + o["-a"] + "|" + o["-s"]
    if a[0] == "find-generic-password" and a[-1] == "-w" and s in d: print(d[s]); sys.exit(0)
    if a[0] == "delete-generic-password" and d.pop(s, None): ende()
elif a[0] == "store": assert a[1].startswith("--label="); d["linux|" + "|".join(a[2:])] = sys.stdin.read(); ende()
elif a[0] == "lookup" and "linux|" + "|".join(a[1:]) in d: sys.stdout.write(d["linux|" + "|".join(a[1:])]); sys.exit(0)
elif a[0] == "clear": d.pop("linux|" + "|".join(a[1:]), None); ende()
print("The specified item could not be found in the keychain.", file=sys.stderr); sys.exit(44)
'''
if os.name == "posix":
    for prog, plattform, dienst in (("security", "darwin", "keychain"), ("secret-tool", "linux", "secretservice")):
        p = os.path.join(BIN, prog); open(p, "w").write(ATTRAPPE); os.chmod(p, 0o755)
        os.environ["PATH"] = BIN + os.pathsep + PFAD; os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/nirgends"
        echt, T.sys.platform = sys.platform, plattform
        try:
            d, kd = neu("konto_" + dienst); T.einrichten(d, konto=True)
            t = open(os.path.join(d, T.NAME)).read(); lager = json.load(open(LAGER))
            ok(T.konto_dienst() == dienst and len(lager) == 1 and list(lager.values())[0] not in t and json.loads(t)["schloesser"][0]["daten"] is None,
               f"{prog}: der Schlüssel liegt nur beim Betriebssystem")
            T.sperren(d); ok(T.oeffnen_konto(d) and K.load("Bert", kd)[0] == vorher["Bert"], f"{prog}: öffnet ohne Eingabe")
            T.schloss_setzen("passwort", PW, d); T.schloss_setzen("konto", None, d); T.sperren(d)
            ok(json.load(open(LAGER)) == {} and not T.oeffnen_konto(d) and T.oeffnen(PW, d), f"{prog}: abgeschaltet – der Eintrag ist weg, das Passwort öffnet")
            T.schloss_setzen("konto", "an", d); T.ausschalten(d); ok(json.load(open(LAGER)) == {} and T.zustand(d) == "aus", f"{prog}: beim Ausschalten bleibt nichts zurück")
            d, kd = neu("weg_" + dienst); T.einrichten(d, konto=True, wieder=wh); open(LAGER, "w").write("{}"); T.sperren(d)
            ok(not T.oeffnen_konto(d) and T.zustand(d) == "zu" and T.oeffnen(wh, d) and K.load("Bert", kd)[0] == vorher["Bert"], f"{prog}: Eintrag verloren (neues System) – der Wiederherstellungsschlüssel öffnet")
        finally:
            T.sys.platform = echt; os.environ["PATH"] = PFAD; os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
import tropfen.laufwerk.windows as W


def dpapi(b, schuetzen, entropie=b"Tropfen-Laufwerk"):     # wie Windows: ohne dieselbe Entropie kein Öffnen
    if schuetzen: return b"DP" + bytes(x ^ 0x5A for x in entropie + b"\0" + b)
    k = bytes(x ^ 0x5A for x in b[2:])
    if not k.startswith(entropie + b"\0"): raise OSError("DPAPI-Fehler 13")
    return k[len(entropie) + 1:]


echt_dp, W.dpapi, echt_kd, T.konto_dienst = W.dpapi, dpapi, T.konto_dienst, lambda: "dpapi"
d, kd = neu("konto_dpapi"); T.einrichten(d, konto=True); d2, kd2 = neu("konto_dpapi2"); T.einrichten(d2, konto=True)
T.sperren(d); T.sperren(d2); ok(T.oeffnen_konto(d) and T.zustand(d) == "offen" and T.zustand(d2) == "zu", "DPAPI: öffnet ohne Eingabe")
o1, o2 = (json.load(open(os.path.join(x, T.NAME))) for x in (d, d2)); o2["schloesser"][0]["daten"] = o1["schloesser"][0]["daten"]
open(os.path.join(d2, T.NAME), "w").write(json.dumps(o2)); ok(not T.oeffnen_konto(d2), "DPAPI: ein geschützter Wert passt nur zu seinem eigenen Tresor")
W.dpapi = echt_dp


# Android: Attrappe von Chaquopys „java“-Modul mit genau den benutzten Aufrufen (AES-GCM über die Test-Chiffre ersetzt)
class Keystore:
    SP = {}
    def load(self, _p): pass
    def getKey(self, alias, _pw): return self.SP.get(alias)
    def deleteEntry(self, alias): self.SP.pop(alias, None)
class Bauer:
    def __init__(self, alias, zweck): self.d = {"alias": alias, "zweck": zweck}
    def setBlockModes(self, x): self.d["modus"] = x
    def setEncryptionPaddings(self, x): self.d["pad"] = x
    def setKeySize(self, n): self.d["bits"] = n
    def build(self): return self.d
class Erzeuger:
    def init(self, d): assert (d["zweck"], d["modus"], d["pad"], d["bits"]) == (3, "GCM", "NoPadding", 256); self.d = d
    def generateKey(self): Keystore.SP[self.d["alias"]] = os.urandom(32)
class Chiffre:
    def init(self, art, key, spec=None):
        if key is None: raise RuntimeError("java.security.InvalidKeyException")
        self.art, self.key, self.iv = art, key, spec[1] if spec else os.urandom(12)
        assert not spec or spec[0] == 128
    def getIV(self): return bytearray(self.iv)
    def doFinal(self, b):
        from tropfen.core.backends import _xdec, _xenc
        return bytearray((_xenc if self.art == 1 else _xdec)(bytes(b), b"gcm", self.iv + bytes(12), self.key))
KLASSEN = {"java.security.KeyStore": type("K", (), {"getInstance": staticmethod(lambda n: Keystore() if n == "AndroidKeyStore" else 1 / 0)}),
           "android.security.keystore.KeyGenParameterSpec$Builder": Bauer, "javax.crypto.spec.GCMParameterSpec": lambda t, iv: (t, bytes(iv)),
           "javax.crypto.KeyGenerator": type("G", (), {"getInstance": staticmethod(lambda a, p: Erzeuger() if (a, p) == ("AES", "AndroidKeyStore") else 1 / 0)}),
           "javax.crypto.Cipher": type("C", (), {"getInstance": staticmethod(lambda n: Chiffre() if n == "AES/GCM/NoPadding" else 1 / 0)})}
import types
T.konto_dienst = echt_kd; os.environ["ANDROID_ROOT"] = "/system"
ok(T.konto_dienst() is None, "Android ohne App-Umgebung (Termux): kein Konto-Schutz angeboten")
sys.modules["java"] = types.SimpleNamespace(jclass=KLASSEN.__getitem__)
d, kd = neu("konto_android"); T.einrichten(d, konto=True, wieder=wh)
ok(T.konto_dienst() == "android" and len(Keystore.SP) == 1 and list(Keystore.SP.values())[0] not in alles(d), "Android: der Schlüssel liegt im Schlüsselspeicher des Handys")
T.sperren(d); ok(T.oeffnen_konto(d) and K.load("Bert", kd)[0] == vorher["Bert"], "Android: öffnet ohne Eingabe")
k_alt = dict(Keystore.SP); Keystore.SP.clear(); T.sperren(d)
ok(not T.oeffnen_konto(d) and T.oeffnen(wh, d), "Android: Schlüsselspeicher geleert (neues Handy) – der Wiederherstellungsschlüssel öffnet")
Keystore.SP.update(k_alt); T.schloss_setzen("passwort", PW, d); T.schloss_setzen("konto", None, d); ok(not Keystore.SP, "Android: abgeschaltet – der Eintrag im Schlüsselspeicher ist weg")
del sys.modules["java"], os.environ["ANDROID_ROOT"]

# ---------------------------------------------------------------- 5. Fälschungen und Schäden
d, kd = neu("falsch"); T.einrichten(d, passwort=PW)
if os.name == "posix": ok(all(stat.S_IMODE(os.stat(os.path.join(d, f)).st_mode) == 0o600 for f in dateien(d)), "Dateirechte 600")
pa, pb = K._file_for("Anna Müller", kd), K._file_for("Bert", kd); ba, bb = open(pa, "rb").read(), open(pb, "rb").read()
auto = os.path.join(d, "schluesselbund_auto.trpk"); echt_auto = open(auto, "rb").read(); open(auto, "wb").write(bb)
ok("beschädigt" in fehler(lambda: T.lesen(auto, "auto", d)), "ein Schlüsselbund lässt sich nicht als automatischer unterschieben"); open(auto, "wb").write(echt_auto)
gut = 0
for i in (0, 4, 5, 28, 29, len(bb) // 2, len(bb) - 1):
    x = bytearray(bb); x[i] ^= 1; open(pb, "wb").write(x); f = fehler(lambda: K.text_lesen(pb)); gut += "beschädigt" in f or i < 5 and bool(fehler(lambda: K._read(pb)))
ok(gut == 7 and [x[0] for x in K.list_all(kd)] == ["Anna Müller"] and len(K.kaputte(kd)) == 1, "jede Veränderung fällt auf; die kaputte Datei wird gemeldet, nicht verschwiegen"); open(pb, "wb").write(bb)
o = json.load(open(os.path.join(d, T.NAME))); T.sperren(d)
def mit(**kw):
    x = json.loads(json.dumps(o)); x["schloesser"][0].update(kw); open(os.path.join(d, T.NAME), "w").write(json.dumps(x)); t = time.time(); f = fehler(lambda: T.oeffnen(PW, d)); return f, time.time() - t
f = [mit(m=1 << 24), mit(t=10 ** 6), mit(p=64), mit(m=True), mit(salt="AA=="), mit(ct="zz")]
ok(all("beschädigt" in a and s < 1 for a, s in f), "übertriebene oder kaputte Rechenwerte: abgelehnt, bevor gerechnet wird")
open(os.path.join(d, T.NAME), "w").write(json.dumps(dict(o, v=2))); ok("bitte Tropfen aktualisieren" in fehler(lambda: T.zustand(d)), "neuere Fassung: verständlicher Hinweis")
os.remove(os.path.join(d, T.NAME)); ok("tresor.json" in fehler(lambda: T.lesen(pb, "bund", d)) and "ohne sie" in fehler(lambda: T.lesen(pb, "bund", d)), "Schutz-Datei gelöscht: klare Meldung")
open(os.path.join(d, T.NAME), "w").write(json.dumps(o)); ok(T.oeffnen(PW, d) and K.load("Bert", kd)[0] == vorher["Bert"], "Schutz-Datei zurück: alles wieder da")

# ---------------------------------------------------------------- 6. Oberfläche (echtes Tk)
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk
    tk.Tk().destroy()
except Exception as e:
    print(f"(Oberfläche übersprungen: {type(e).__name__}: {e})"); tk = None
if tk:
    LOG, NEXT, FEHL = [], {}, []
    for a in ("showerror", "showwarning", "showinfo"): setattr(messagebox, a, lambda t, m="", _a=a, **kw: LOG.append((_a, str(t), str(m))))
    from tropfen.gui import bausteine as _B
    _B.fehler = lambda _app, titel, satz, kapitel=None, eltern=None: messagebox.showerror(titel, satz)      # das echte Fenster wartet auf einen Klick
    messagebox.askyesno = lambda t, m="", **kw: (LOG.append(("ask", str(t), str(m))), NEXT.get("ja", True) and "Papier" not in str(m))[1]      # Notfallkarte: test_fenster397.py
    filedialog.asksaveasfilename = lambda **kw: NEXT.get("save", ""); filedialog.askopenfilename = lambda **kw: NEXT.get("open", "")
    simpledialog.askstring = lambda *a, **kw: NEXT.get("text")
    tk.Tk.report_callback_exception = lambda self, *a: FEHL.append(a[1])
    T.konto_dienst = lambda: None
    from tropfen.data import fido; fido.geht = lambda: ""                    # Sicherheitsschlüssel: test_schloss397.py
    d, kd = neu("gui"); os.environ["TROPFEN_CONFIG"] = os.path.join(d, "einstellungen.json")
    open(os.environ["TROPFEN_CONFIG"], "w").write(json.dumps({"update_check": False}))
    from tropfen.gui import app as G, tresordlg as TD, laufwerke as L

    def pump(a, bis, grenze=60):
        t = time.time()
        while time.time() - t < grenze:
            a.update()
            if bis(): return True
            time.sleep(0.01)
        return False

    def finde(w, typ, text=None):
        aus = []
        for c in w.winfo_children():
            if isinstance(c, typ) and (text is None or str(c.cget("text")).startswith(text)): aus.append(c)
            aus += finde(c, typ, text)
        return aus
    fenster = lambda a, titel: [w for w in finde(a, tk.Toplevel) if titel in w.title()]
    a = G.App(); a.update()
    ok(finde(a, ttk.Button, "Schützen") and "lesbar" in a.kontakt_txt.get(), "Hauptfenster: Knopf „Schützen…“, und da steht ehrlich „lesbar“")
    a.schutz_open(); a.update(); s = fenster(a, "schützen")[0]; dlg = [x for x in finde(s, ttk.Entry)]
    ok(len(finde(s, ttk.Radiobutton)) == 1 and len(dlg) == 2, "ohne Konto-Schutz (z. B. Linux ohne Schlüsselbund-Dienst): nur das Passwort wird angeboten")
    s.destroy(); sd = TD.SchutzDialog(a, d); sd.p1.set("kurz"); sd.einschalten(); ok("zu schwach" in sd.info.get() and T.zustand(d) == "aus", "schwaches Passwort: Hinweis, nichts passiert")
    sd.p1.set(PW); sd.p2.set(PW + "x"); sd.einschalten(); ok("verschieden" in sd.info.get(), "Tippfehler bei der Wiederholung fällt auf")
    sd.p2.set(PW); NEXT["save"] = ""; sd.einschalten(); ok("Nicht verschlüsselt" in sd.info.get() and T.zustand(d) == "aus", "Speichern der Wiederherstellung abgebrochen: es bleibt alles, wie es ist")
    NEXT["save"] = os.path.join(d, "wieder.txt"); sd.einschalten(); ok(any("USB-Stick" in m for _t, _x, m in LOG) and T.zustand(d) == "aus", "Wiederherstellungsdatei im selben Ordner: Warnung statt falscher Sicherheit")
    WH = NEXT["save"] = os.path.join(D, "wieder.txt"); sd.einschalten()
    if not pump(a, lambda: T.zustand(d) == "offen" and "Verschlüsselt:" in sd.info.get(), 20): print("  ", repr(sd.info.get()), T.zustand(d), LOG[-2:], FEHL)
    ok( "verschlüsselt" in a.kontakt_txt.get() and "2 gespeichert" in a.kontakt_txt.get(), "einschalten: fertig, und das Hauptfenster zeigt es")
    ok(finde(sd.win, ttk.Button, "Jetzt sperren") and finde(sd.win, ttk.Button, "Schutz ausschalten") and not finde(sd.win, ttk.Button, "None"), "danach: sperren, ändern, ausschalten")
    sd.sperren(); a.update(); ok("gesperrt" in a.kontakt_txt.get() and [str(v) for v in a.kontakt_box.cget("values")] == ["Standard (öffentlich bekannt)"], "gesperrt: Liste leer, Hinweis steht da")
    a.master1.set("G1x"); a.master2.set("G2x"); a.master3.set("G3x"); a.extra3.set(""); a.kontakt_save("Gustav"); a.update()
    w = fenster(a, "entsperren"); ok(len(w) == 1 and "Gustav" not in str(dateien(d)), "speichern im gesperrten Zustand: erst entsperren")
    e = finde(w[0], ttk.Entry)[0]; e.insert(0, "falsches-passwort-1"); finde(w[0], ttk.Button, "Entsperren")[0].invoke()
    ok(pump(a, lambda: any("stimmt nicht" in str(l.cget("text")) for l in finde(w[0], ttk.Label))), "falsches Passwort: Meldung im Fenster")
    e.delete(0, "end"); e.insert(0, PW); finde(w[0], ttk.Button, "Entsperren")[0].invoke()
    ok(pump(a, lambda: "Gustav" in [x[0] for x in K.list_all(kd)]) and T.zustand(d) == "offen" and "verschlüsselt" in a.status_var.get() if hasattr(a, "status_var")
       else pump(a, lambda: "Gustav" in [x[0] for x in K.list_all(kd)]), "nach dem Entsperren wird das Speichern zu Ende geführt")
    a._on_close() if hasattr(a, "_on_close") else a.destroy()
    T._OFFEN.clear()
    a = G.App(); ok(pump(a, lambda: fenster(a, "entsperren")), "nächster Start: fragt nach dem Passwort")
    NEXT["open"] = WH; finde(fenster(a, "entsperren")[0], ttk.Button, "Wiederherstellungsdatei")[0].invoke()
    ok(pump(a, lambda: T.zustand(d) == "offen" and not fenster(a, "entsperren")) and len(a.kontakt_box.cget("values")) == 4, "Wiederherstellungsdatei öffnet, die Liste ist da")
    T.sperren(d); r = ttk.Frame(a); bw = L.BundWahl(r); a.update()
    ok(bw.gesperrt and bw.liste == [] and bw.auf is not None, "Laufwerke-Fenster: gesperrt – Knopf „Gespeicherte entsperren…“")
    def tippen():                                                            # das Entsperren-Fenster wartet: Passwort eintippen, Knopf drücken
        w = fenster(a, "entsperren")
        if not w: a.after(100, tippen); return
        finde(w[0], ttk.Entry)[0].insert(0, PW); finde(w[0], ttk.Button, "Entsperren")[0].invoke()
    a.after(100, tippen); bw._entsperren(); ok(bw.liste == ["Anna Müller", "Bert", "Gustav"] and bw.auto, "Laufwerke-Fenster: entsperrt, alle Schlüsselbunde wählbar")
    sd = TD.SchutzDialog(a, d); sd.ausschalten(); ok(pump(a, lambda: "Ausgeschaltet" in sd.info.get()) and T.zustand(d) == "aus" and len(K.list_all(kd)) == 3, "ausschalten in der Oberfläche")
    a._on_close() if hasattr(a, "_on_close") else a.destroy()
    ok(not FEHL, f"keine Tk-Fehler {FEHL or ''}")
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
