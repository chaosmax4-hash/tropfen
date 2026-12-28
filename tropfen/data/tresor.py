"""Daten-Schicht (3.9.7, Grok „High 1“ / B1): der Tresor – gespeicherte Geheimnisse dieses Geräts verschlüsselt ablegen.

   Geschützt werden: gespeicherte Schlüsselbunde (Ordner „schluesselbuende“) und ihr Papierkorb, der automatische Schlüsselbund samt
   aufbewahrten älteren, der Zustand des Geräte-Syncs (er kann Token und Sync-Passwort enthalten) und die Unterschriften.

   Aufbau
     Tresor-Schlüssel K = 32 Zufallsbytes. Jede Datei:  "TRPK" | 01 | Nonce(24) | S2( S1( Inhalt ) )
        S1 = S1-Daten (1a–1d, core/s1daten.py), S2 = XChaCha20-Poly1305 – wie überall zuerst S1, dann S2.
        Die Art der Datei („bund“, „papierkorb“, „auto“, „sync“, „unterschrift“) steht in den mitgeprüften Daten: keine lässt sich als andere unterschieben.
     tresor.json: die „Schlösser“. Jedes enthält K auf seine Weise verpackt, EINES davon genügt zum Öffnen:
        konto             Schutz des Betriebssystems für das angemeldete Benutzerkonto – nichts eintippen.
                          Windows: DPAPI · macOS: Schlüsselbund-Verwaltung („security“) · Linux: Secret Service („secret-tool“)
                          Android: Schlüsselspeicher des Geräts (Android Keystore – der Schlüssel verlässt den Chip nie)
        passwort          Argon2id (256 MiB) – einmal je Programmstart eingeben; auf jedem System möglich
        fido:…            Sicherheitsschlüssel (USB, NFC) oder Windows Hello, siehe fido.py – einstecken, PIN oder Finger, berühren. Mehrere gehen
        finger            (Android) wie „konto“, aber der Schlüssel im Chip gibt nur nach Fingerabdruck oder Gesicht etwas her
        wiederherstellung 512 Zeichen aus allen Tropfen-Alphabeten (derselbe Aufbau wie bei Laufwerken), als Datei aufheben
     Dateinamen verraten bei eingeschaltetem Tresor keine Namen mehr (HMAC statt „anna_….json“).

   Nichts geht verloren: Beim Einschalten wird jede Datei erst verschlüsselt geschrieben, zurückgelesen und verglichen,
   dann erst die lesbare gelöscht. Bricht der Umzug ab (Stromausfall), sind immer noch beide oder die alte da; er wird
   beim nächsten Öffnen zu Ende geführt. Ausschalten geht genauso rückwärts.

   Ehrliche Grenzen: „konto“ schützt gegen andere Benutzer, ausgebaute Platten und kopierte Ordner – nicht gegen ein
   Programm, das unter demselben Konto läuft. „passwort“ schützt auch davor, solange Tropfen nicht geöffnet ist."""
import base64, hashlib, hmac, json, os, re, secrets, shutil, subprocess, sys, threading, time, unicodedata

from tropfen.core.backends import _argon2id_raw, _xdec, _xenc
from tropfen.core.primitives import hkdf_sha512
from tropfen.core.s1daten import S1Daten
from tropfen.core import merkzeichen
from tropfen.data import bremse, protokoll
from tropfen.data.fileio import write_private_file
from tropfen.i18n import N_
from tropfen.resources import geduldig

FORMAT, VERSION, NAME, ENDUNG = "tropfen-tresor", 1, "tresor.json", ".trpk"
MAGIC = b"TRPK\x01"
KDF_T, KDF_M, KDF_P = 3, 256 << 10, 1                     # Argon2id wie beim Sync-Tresor
KDF_MAX_T, KDF_MAX_M, KDF_MAX_P, KDF_MAX_ARBEIT = 6, 512 << 10, 4, 3 * (256 << 10)      # Obergrenzen, geprüft VOR dem Rechnen
MIN_BITS = 50
MAX_DATEI = 8 << 20
DIENST = "Tropfen-Tresor"
KONTO_NAMEN = {"dpapi": "Windows-Konto", "keychain": "macOS-Schlüsselbund-Verwaltung", "secretservice": "Linux-Schlüsselbund (Secret Service)",
               "android": "Schlüsselspeicher dieses Handys"}


class TresorFehler(ValueError):
    pass


class TresorZu(TresorFehler):
    def __init__(self): super().__init__("Die gespeicherten Schlüsselbunde sind gesperrt – bitte erst entsperren.")


_b64 = lambda b: base64.b64encode(b).decode("ascii")
_OFFEN = {}                                               # {Tresor-Datei: (id, K)} – nur im Arbeitsspeicher
_LOCK = threading.RLock()


def _unb64(s, n=None) -> bytes:
    try: b = base64.b64decode(s, validate=True)
    except (TypeError, ValueError): raise TresorFehler("Die Schutz-Datei „tresor.json“ ist beschädigt.") from None
    if n is not None and len(b) != n: raise TresorFehler("Die Schutz-Datei „tresor.json“ ist beschädigt.")
    return b


# ---------------------------------------------------------------- Betriebssystem-Schutz („konto“)
def _lauf(args, eingabe: str = None) -> str:
    r = subprocess.run(args, input=eingabe, capture_output=True, text=True, timeout=60)
    if r.returncode: raise TresorFehler((r.stderr or r.stdout or "Fehler").strip()[:200])
    return r.stdout


def konto_dienst():
    """Welcher Schutz des Betriebssystems ist hier nutzbar? "dpapi" | "keychain" | "secretservice" | "android" | None"""
    if sys.platform == "android" or os.environ.get("ANDROID_ROOT"):
        try: from java import jclass; jclass("android.security.keystore.KeyGenParameterSpec$Builder"); return "android"
        except Exception: return None                      # Termux o. Ä.: keine Android-App
    if sys.platform.startswith("win"): return "dpapi"
    if sys.platform == "darwin" and shutil.which("security"): return "keychain"
    if sys.platform.startswith("linux") and shutil.which("secret-tool") and os.environ.get("DBUS_SESSION_BUS_ADDRESS"): return "secretservice"
    return None


FINGER = "|finger"                                        # Zusatz am Namen des Schlüssels im Android Keystore


def finger_geht() -> bool:
    """Android: Gibt es einen eingerichteten Fingerabdruck oder ein Gesicht, das als sicher genug gilt (Klasse 3)? Ab Android 11 (davor kann das System
       einen Schlüssel nicht zuverlässig nur an die Biometrie binden)."""
    if konto_dienst() != "android": return False
    try:
        from java import jclass
        from tropfen_android import main as handy
        return bool(jclass("de.tropfen.app.Finger").geht(handy.ACT))
    except Exception: return False


def _finger_fragen(chiffre, daten: bytes) -> bytes:
    """Das System fragt nach Finger oder Gesicht, dann rechnet die Chiffre. Aufrufen aus einem Hintergrund-Faden: Er wartet so lange."""
    from java import jclass
    from tropfen_android import main as handy
    from tropfen.i18n import t
    F = jclass("de.tropfen.app.Finger")
    aus = F.rechnen(handy.ACT, chiffre, daten, t("Tropfen entsperren"), t("Gespeicherte Schlüsselbunde öffnen"), t("Abbrechen"))
    if aus is None: raise TresorFehler(str(F.grund()) or "Abgebrochen.")
    return bytes(aus)


def _android(tid: str, neu: bool = False, zusatz: str = ""):
    """AES-256-GCM-Schlüssel im Android Keystore (nicht auslesbar) und die passende Chiffre: (Chiffre, Schlüssel, Speicher)"""
    from java import jclass
    ks = jclass("java.security.KeyStore").getInstance("AndroidKeyStore"); ks.load(None)
    if neu:                                               # 3 = ver- und entschlüsseln (KeyProperties.PURPOSE_*)
        b = jclass("android.security.keystore.KeyGenParameterSpec$Builder")(DIENST + tid + zusatz, 3)
        b.setBlockModes("GCM"); b.setEncryptionPaddings("NoPadding"); b.setKeySize(256)
        if zusatz: b.setUserAuthenticationRequired(True); b.setUserAuthenticationParameters(0, 2); b.setInvalidatedByBiometricEnrollment(True)      # 0 = jedes Mal, 2 = nur Biometrie
        g = jclass("javax.crypto.KeyGenerator").getInstance("AES", "AndroidKeyStore"); g.init(b.build()); g.generateKey()
    return jclass("javax.crypto.Cipher").getInstance("AES/GCM/NoPadding"), ks.getKey(DIENST + tid + zusatz, None), ks


def _konto_ablegen(dienst: str, tid: str, k: bytes):
    """K beim Betriebssystem schützen. Rückgabe: Feld „daten“ (DPAPI) oder None (der Dienst hebt K selbst auf)."""
    if dienst == "dpapi":
        from tropfen.laufwerk.windows import dpapi
        return _b64(dpapi(k, True, b"Tropfen-Tresor|" + tid.encode()))
    if dienst == "finger":
        c, key, _ks = _android(tid, True, FINGER); c.init(1, key); ct = _finger_fragen(c, k)
        return _b64(bytes(c.getIV()) + ct)
    if dienst == "android":
        c, key, _ks = _android(tid, neu=True); c.init(1, key)              # die Zufallszahl (IV, 12 Byte) wählt Android selbst
        ct = bytes(c.doFinal(k)); return _b64(bytes(c.getIV()) + ct)
    if dienst == "keychain":                              # über die Eingabe statt als Argument: nicht in der Prozessliste sichtbar
        _lauf(["security", "-i"], f'add-generic-password -U -a "{tid}" -s "{DIENST}" -w "{_b64(k)}"\n')
    elif dienst == "secretservice":
        _lauf(["secret-tool", "store", f"--label={DIENST}", "tropfen-tresor", tid], _b64(k))
    else: raise TresorFehler("Hier gibt es keinen Konto-Schutz – bitte ein Passwort nehmen.")
    if _konto_holen(dienst, tid, None) != k: raise TresorFehler("Der Konto-Schutz hat den Schlüssel nicht behalten – bitte ein Passwort nehmen.")
    return None


def _konto_holen(dienst: str, tid: str, daten) -> bytes:
    if dienst == "dpapi":
        from tropfen.laufwerk.windows import dpapi
        return dpapi(_unb64(daten), False, b"Tropfen-Tresor|" + tid.encode())
    if dienst in ("android", "finger"):
        from java import jclass
        b = _unb64(daten, 60); c, key, _ks = _android(tid, zusatz=FINGER if dienst == "finger" else ""); c.init(2, key, jclass("javax.crypto.spec.GCMParameterSpec")(128, b[:12]))
        return _finger_fragen(c, b[12:]) if dienst == "finger" else bytes(c.doFinal(b[12:]))
    if dienst == "keychain": return _unb64(_lauf(["security", "find-generic-password", "-a", tid, "-s", DIENST, "-w"]).strip(), 32)
    if dienst == "secretservice": return _unb64(_lauf(["secret-tool", "lookup", "tropfen-tresor", tid]).strip(), 32)
    raise TresorFehler("unbekannter Konto-Schutz")


def _konto_vergessen(dienst: str, tid: str) -> None:
    try:
        if dienst == "keychain": _lauf(["security", "delete-generic-password", "-a", tid, "-s", DIENST])
        elif dienst == "secretservice": _lauf(["secret-tool", "clear", "tropfen-tresor", tid])
        elif dienst == "android": _android(tid)[2].deleteEntry(DIENST + tid)
        elif dienst == "finger": _android(tid)[2].deleteEntry(DIENST + tid + FINGER)
    except Exception: pass                                # (auch Java-Fehler) – ohne tresor.json nützt der Rest niemandem


# ---------------------------------------------------------------- Schlösser
ALLTAG = ("konto", "passwort")                            # eines davon muss bleiben – oder ein Sicherheitsschlüssel/Finger mit einem Ersatz
_kurz = lambda kennung: "fido:" + hashlib.sha256(kennung).hexdigest()[:12]


def _kek(art: str, geheim, salt: bytes, t: int, m: int, p: int) -> bytes:
    if art.startswith("fido:"): return hkdf_sha512(geheim, salt, b"Tropfen/Tresor/fido", 32)       # 32 Zufallsbytes aus dem Schlüssel: nichts zu strecken
    pw = b"Tropfen/Tresor/" + art.encode() + b"|" + unicodedata.normalize("NFKC" if art == "passwort" else "NFC", geheim).encode("utf-8")
    return _argon2id_raw(pw, salt, t, m, p, 32)


def _schloss_neu(art: str, geheim, tid: str, k: bytes) -> dict:
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(24)
    kek = _kek(art, geheim, salt, KDF_T, KDF_M, KDF_P)
    s1 = S1Daten(hkdf_sha512(kek, salt, b"Tropfen/Tresor/Schloss/S1", 32), b"Tropfen/Tresor/Schloss").verschluesseln(k, nonce)
    ct = _xenc(s1, f"{tid}|{art}".encode(), nonce, hkdf_sha512(kek, salt, b"Tropfen/Tresor/Schloss/S2", 32))
    ableitung = {"kdf": "hkdf"} if art.startswith("fido:") else {"kdf": "argon2id", "t": KDF_T, "m": KDF_M, "p": KDF_P}
    return {"art": art, **ableitung, "salt": _b64(salt), "nonce": _b64(nonce), "ct": _b64(ct)}


def _schloss_auf(s: dict, geheim, tid: str) -> bytes:
    t, m, p = s.get("t"), s.get("m"), s.get("p")
    if s["art"].startswith("fido:"):
        if s.get("kdf") != "hkdf": raise TresorFehler("Die Schutz-Datei „tresor.json“ ist beschädigt.")
    elif s.get("kdf") != "argon2id" or not all(type(x) is int for x in (t, m, p)) \
            or not (1 <= t <= KDF_MAX_T and 8192 <= m <= KDF_MAX_M and 1 <= p <= KDF_MAX_P and t * m <= KDF_MAX_ARBEIT):
        raise TresorFehler("Die Schutz-Datei „tresor.json“ ist beschädigt.")    # vor dem Rechnen: eine Datei darf keine Riesen-Rechnung erzwingen
    salt, nonce, ct = _unb64(s.get("salt"), 16), _unb64(s.get("nonce"), 24), _unb64(s.get("ct"), 48)
    kek = _kek(s["art"], geheim, salt, t, m, p)
    try: b = _xdec(ct, f"{tid}|{s['art']}".encode(), nonce, hkdf_sha512(kek, salt, b"Tropfen/Tresor/Schloss/S2", 32))
    except ValueError: return None
    return S1Daten(hkdf_sha512(kek, salt, b"Tropfen/Tresor/Schloss/S1", 32), b"Tropfen/Tresor/Schloss").entschluesseln(b, nonce)


_probe = lambda k, tid: hkdf_sha512(k, tid.encode(), b"Tropfen/Tresor/Probe", 16).hex()


def pruefe_passwort(pw: str) -> None:
    from tropfen.core.staerke import schaetzen
    bits = schaetzen(pw or "")
    if bits < MIN_BITS:
        raise TresorFehler(f"Passwort zu schwach (geschätzt {int(bits)} Bit, nötig sind {MIN_BITS}) – z. B. 5 zufällige Wörter oder 14 zufällige Zeichen.")


# ---------------------------------------------------------------- Tresor-Datei
def tresor_ordner(ordner: str = None) -> str:
    from tropfen.data.config import config_path
    return os.path.abspath(ordner or os.path.dirname(os.path.abspath(config_path())))


def _pfad(ordner: str = None) -> str: return os.path.join(tresor_ordner(ordner), NAME)


def _lesen(ordner: str = None):
    """Tresor-Beschreibung (geprüft) oder None, wenn es keinen gibt."""
    p = _pfad(ordner)
    try:
        if os.path.getsize(p) > 1 << 16: raise TresorFehler("Die Schutz-Datei „tresor.json“ ist beschädigt.")
        with open(p, encoding="utf-8") as f: o = json.load(f)
    except FileNotFoundError: return None
    except (OSError, ValueError, RecursionError) as e: raise TresorFehler(f"Die Schutz-Datei „tresor.json“ ist nicht lesbar ({e}).") from None
    if not isinstance(o, dict) or o.get("format") != FORMAT: raise TresorFehler("Die Schutz-Datei „tresor.json“ ist beschädigt.")
    if o.get("v") != VERSION: raise TresorFehler(f"Die Schutz-Datei „tresor.json“ hat Version {o.get('v')!r} – bitte Tropfen aktualisieren.")
    s = o.get("schloesser")                                # höchstens eines je Art – sonst ließe sich mit vielen Schlössern endlos rechnen lassen
    if not re.fullmatch(r"[0-9a-f]{32}", str(o.get("id"))) or not re.fullmatch(r"[0-9a-f]{32}", str(o.get("probe"))) or not isinstance(s, list) \
            or not all(isinstance(x, dict) and isinstance(x.get("art"), str) for x in s) or len({x["art"] for x in s}) != len(s):
        raise TresorFehler("Die Schutz-Datei „tresor.json“ ist beschädigt.")
    return o


def _schreiben(o: dict, ordner: str = None) -> None:
    os.makedirs(tresor_ordner(ordner), exist_ok=True)
    write_private_file(_pfad(ordner), (json.dumps(o, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))


def zustand(ordner: str = None) -> str:
    """"aus" (kein Tresor, Dateien lesbar) | "zu" (gesperrt) | "offen" """
    o = _lesen(ordner)
    if o is None: return "aus"
    return "offen" if _OFFEN.get(_pfad(ordner), ("",))[0] == o["id"] else "zu"


def arten(ordner: str = None) -> list:
    o = _lesen(ordner); return [s["art"] for s in o["schloesser"]] if o else []


def _k(ordner: str = None) -> tuple:
    """(id, K) des offenen Tresors – TresorZu, wenn gesperrt; (None, None), wenn es keinen gibt."""
    o = _lesen(ordner)
    if o is None: return None, None
    x = _OFFEN.get(_pfad(ordner))
    if not x or x[0] != o["id"]: raise TresorZu()
    return x


def _auf(ordner, o, k: bytes, womit: str) -> bool:
    if k is None or not hmac.compare_digest(_probe(k, o["id"]), o["probe"]): return False
    with _LOCK: _OFFEN[_pfad(ordner)] = (o["id"], k)
    falsche = bremse.anzahl("tresor"); bremse.ergebnis("tresor", True)      # auch über Konto, Finger oder Sicherheitsschlüssel: Hier sitzt der Richtige
    if falsche: protokoll.eintragen("falsch", str(falsche), ordner)
    protokoll.eintragen("auf", womit, ordner)
    _umziehen(ordner)                                     # einen abgebrochenen Umzug zu Ende führen
    return True


def oeffnen_konto(ordner: str = None) -> bool:
    """Ohne Eingabe über das Benutzerkonto öffnen. False, wenn es dieses Schloss nicht gibt oder es hier nicht passt."""
    o = _lesen(ordner)
    if o is None or zustand(ordner) == "offen": return o is not None
    for s in o["schloesser"]:
        if s["art"] == "konto":
            try: return _auf(ordner, o, _konto_holen(s.get("dienst"), o["id"], s.get("daten")), N_("mit dem Benutzerkonto"))
            except Exception: return False                # anderes Konto, kein Schlüsselspeicher, Java-Fehler … → Passwort/Wiederherstellung
    return False


def oeffnen(geheim: str, ordner: str = None) -> bool:
    """Mit Passwort oder Wiederherstellungsschlüssel (512 Zeichen) öffnen. Wirft bremse.Bremst, wenn es vorher zu oft das falsche war."""
    o = _lesen(ordner)
    if o is None: return True
    from tropfen.laufwerk.kopf import wh2_lesen
    bremse.pruefen("tresor"); wh = wh2_lesen(geheim); gut = False
    for s in o["schloesser"]:
        g = wh if s["art"] == "wiederherstellung" else geheim if s["art"] == "passwort" and not wh else None
        if g and _auf(ordner, o, _schloss_auf(s, g, o["id"]), N_("mit dem Wiederherstellungsschlüssel") if wh else N_("mit dem Passwort")): gut = True; break
    if not gut: bremse.ergebnis("tresor", False)
    return gut


def oeffnen_finger(ordner: str = None) -> bool:
    """Android: mit Fingerabdruck oder Gesicht. Wirft TresorFehler mit dem Grund, wenn es nicht klappt (abgebrochen, neue Finger eingerichtet …)."""
    o = _lesen(ordner)
    s = next((x for x in o["schloesser"] if x["art"] == "finger"), None) if o else None
    if s is None: return o is None
    try: return _auf(ordner, o, _konto_holen("finger", o["id"], s.get("daten")), N_("mit Fingerabdruck oder Gesicht"))
    except TresorFehler: raise
    except Exception:                                     # der Schlüssel im Chip gilt nicht mehr: Neue Finger oder keine Bildschirmsperre mehr
        raise TresorFehler("Der Fingerabdruck passt nicht mehr dazu (es wurde ein neuer eingerichtet oder die Bildschirmsperre entfernt). Bitte anders entsperren und ihn dann neu dazunehmen.") from None


def fido_liste(ordner: str = None) -> list:
    """Eingerichtete Sicherheitsschlüssel: [{"art", "kennung" (Bytes), "name", "zeit"}]"""
    o = _lesen(ordner); aus = []
    for s in o["schloesser"] if o else ():
        if s["art"].startswith("fido:"): aus.append({"art": s["art"], "kennung": _unb64(s.get("kennung")), "name": str(s.get("name") or "")[:40], "zeit": str(s.get("zeit") or "")[:20]})
    return aus


def oeffnen_fido(frage=None, halt=None, ordner: str = None) -> bool:
    """Mit einem der eingerichteten Sicherheitsschlüssel (fido.py). Wirft FidoFehler mit dem Grund."""
    from tropfen.data import fido
    o, liste = _lesen(ordner), fido_liste(ordner)
    if o is None or not liste: return o is None
    kennung, geheim = fido.rechnen(o["id"], [x["kennung"] for x in liste], frage, halt)
    s = next((x for x in o["schloesser"] if x["art"] == _kurz(kennung)), None)
    return s is not None and _auf(ordner, o, _schloss_auf(s, geheim, o["id"]), N_("mit dem Sicherheitsschlüssel"))


def sperren(ordner: str = None, grund: str = "") -> None:
    if zustand(ordner) == "offen": protokoll.eintragen("zu", grund or N_("von Hand"), ordner)
    merkzeichen.vergessen()
    with _LOCK: _OFFEN.pop(_pfad(ordner), None)


# ---------------------------------------------------------------- Dateien
def _schluessel(tid: str, k: bytes): return S1Daten(hkdf_sha512(k, tid.encode(), b"Tropfen/Tresor/S1", 32), b"Tropfen/Tresor"), \
    hkdf_sha512(k, tid.encode(), b"Tropfen/Tresor/S2", 32)


def verpacken(data: bytes, art: str, ordner: str = None) -> bytes:
    tid, k = _k(ordner)
    if k is None: raise TresorFehler("Der Schutz ist ausgeschaltet.")
    s1, k2 = _schluessel(tid, k); n = secrets.token_bytes(24)
    return MAGIC + n + _xenc(s1.verschluesseln(data, n), b"Tropfen/Tresor/Datei|" + art.encode(), n, k2)


def auspacken(blob: bytes, art: str, ordner: str = None) -> bytes:
    if not blob.startswith(MAGIC) or len(blob) < len(MAGIC) + 40: raise TresorFehler("Schlüsselbund-Datei beschädigt.")
    tid, k = _k(ordner)
    if k is None: raise TresorFehler("Die Schutz-Datei „tresor.json“ dazu fehlt – ohne sie lässt sich diese Datei nicht öffnen.")
    s1, k2 = _schluessel(tid, k); n = blob[len(MAGIC):len(MAGIC) + 24]
    try: b = _xdec(blob[len(MAGIC) + 24:], b"Tropfen/Tresor/Datei|" + art.encode(), n, k2)
    except ValueError: raise TresorFehler("Schlüsselbund-Datei beschädigt oder von einem anderen Gerät.") from None
    return s1.entschluesseln(b, n)


def name_im_tresor(name: str, ordner: str = None):
    """Dateiname eines Schlüsselbunds im Tresor – verrät den Namen der Person nicht. None, wenn der Tresor aus ist."""
    tid, k = _k(ordner)
    return None if k is None else "p_" + hmac.new(hkdf_sha512(k, tid.encode(), b"Tropfen/Tresor/Namen", 32),
                                                  name.casefold().encode("utf-8"), hashlib.sha256).hexdigest()[:24] + ENDUNG


def lesen(path: str, art: str, ordner: str = None, grenze: int = MAX_DATEI) -> bytes:
    """Geheime Datei lesen – verschlüsselt oder (Tresor aus) wie sie ist. (Grok O-9) Ist der Tresor gesperrt, wird eine
       lesbare Datei daneben nicht still benutzt (abgebrochener Umzug oder untergeschoben): erst entsperren – dabei zieht
       _umziehen sie in den Tresor."""
    if os.path.getsize(path) > grenze + 64: raise ValueError("zu groß")
    with open(path, "rb") as f: b = f.read()
    if b.startswith(MAGIC): return auspacken(b, art, ordner)
    if zustand(ordner) == "zu": raise TresorZu()
    return b


def schreiben(path: str, data: bytes, art: str, ordner: str = None) -> str:
    """Geheime Datei schreiben: Tresor aus → lesbar (nur für dich, Rechte wie bisher); offen → verschlüsselt mit Endung
       .trpk (eine lesbare Fassung daneben verschwindet erst danach); gesperrt → TresorZu. Rückgabe: wirklicher Pfad."""
    tid, _x = _k(ordner)
    stamm, ext = os.path.splitext(path)
    if tid is None:
        write_private_file(path, data); return path
    ziel = stamm + ENDUNG
    write_private_file(ziel, verpacken(data, art, ordner))
    if ext != ENDUNG and os.path.exists(path): geduldig(os.remove, path)
    return ziel


def vorhanden(path: str) -> str:
    """Pfad der vorhandenen Fassung (verschlüsselt geht vor) oder None."""
    v = os.path.splitext(path)[0] + ENDUNG
    return v if os.path.exists(v) else path if os.path.exists(path) else None


# ---------------------------------------------------------------- Ein- und Ausschalten, Umzug
def _geheime(ordner: str) -> list:
    """[(Pfad, Art)] aller Geheimnis-Dateien im Einstellungsordner – lesbare und verschlüsselte."""
    from tropfen.data import autobund, kontakte, papierkorb, signaturen, sync
    o = tresor_ordner(ordner); aus = []
    kd = os.path.join(o, kontakte.DIR_NAME)
    for d, passt, art in ((kd, lambda n: True, "bund"), (os.path.join(o, papierkorb.DIR_NAME), lambda n: n.startswith("w_"), papierkorb.ART), (o, lambda n: n.startswith(os.path.splitext(autobund.AUTO_NAME)[0]), "auto"),
                          (o, lambda n: os.path.splitext(n)[0] == os.path.splitext(sync.STATE_NAME)[0], "sync"),
                          (o, lambda n: os.path.splitext(n)[0] == os.path.splitext(signaturen.DATEI)[0], signaturen.ART)):
        try: namen = sorted(os.listdir(d))
        except OSError: continue
        aus += [(os.path.join(d, n), art) for n in namen if n.lower().endswith((".json", ENDUNG)) and passt(n)]
    return aus


def _reste_weg(ordner: str = None) -> None:
    """Übrig gebliebene Temp-Dateien von Schlüsselbunden löschen (Stromausfall mitten im Schreiben): Sie können lesbare
       Geheimnisse enthalten, sind aber nie die einzige Fassung – umbenannt wird erst, wenn alles geschrieben ist."""
    from tropfen.data import autobund, kontakte, papierkorb, signaturen, sync
    o = tresor_ordner(ordner); stamm = tuple("." + os.path.splitext(n)[0] for n in (autobund.AUTO_NAME, sync.STATE_NAME, signaturen.DATEI))
    for d in (os.path.join(o, kontakte.DIR_NAME), os.path.join(o, papierkorb.DIR_NAME), o):
        try: namen = os.listdir(d)
        except OSError: continue
        for n in namen:
            p = os.path.join(d, n)
            if not re.fullmatch(r"\..+\.[0-9a-f]{8}\.tmp", n) or (d == o and not n.startswith(stamm)): continue
            try:
                if time.time() - os.path.getmtime(p) > 60: os.remove(p)      # jünger: schreibt gerade ein zweites Tropfen-Fenster?
            except OSError: pass


def _umziehen(ordner: str = None) -> int:
    """Alle noch lesbaren Geheimnis-Dateien verschlüsseln (Tresor offen). Jede wird zurückgelesen und verglichen, bevor
       die lesbare Fassung gelöscht wird. Unlesbare/kaputte bleiben unberührt liegen. Rückgabe: Anzahl."""
    from tropfen.data import kontakte
    _reste_weg(ordner)
    n = 0
    for p, art in _geheime(ordner):
        if p.endswith(ENDUNG): continue
        try:
            with open(p, "rb") as f: data = f.read()
            if art == "bund":
                name = kontakte._read_text(data.decode("utf-8-sig"), p)[0]
                ziel = os.path.join(os.path.dirname(p), name_im_tresor(name, ordner))
            else: ziel = os.path.splitext(p)[0] + ENDUNG
        except (OSError, ValueError, TypeError, RecursionError):
            continue
        if os.path.exists(ziel):                          # schon verschlüsselt da: nur aufräumen, wenn gleich – sonst beide behalten
            try: gleich = lesen(ziel, art, ordner) == data
            except (OSError, ValueError): gleich = False
            if not gleich:                                # zwei Fassungen: die neuere gilt, die ältere bleibt verschlüsselt daneben
                alt = f"{ziel}.alt-{secrets.token_hex(3)}"
                if os.path.getmtime(p) > os.path.getmtime(ziel): geduldig(os.replace, ziel, alt)
                else: ziel = alt
                write_private_file(ziel, verpacken(data, art, ordner))
        else: write_private_file(ziel, verpacken(data, art, ordner))
        if lesen(ziel, art, ordner) != data: raise TresorFehler("Verschlüsseln der Schlüsselbunde: Gegenprobe fehlgeschlagen – die lesbare Datei bleibt.")
        geduldig(os.remove, p); n += 1
    return n


def einrichten(ordner: str = None, konto: bool = False, passwort: str = None, wieder: str = None, finger: bool = False, fido=None) -> int:
    """Tresor einschalten. Mindestens „konto“ oder „passwort“ – oder ein Sicherheitsschlüssel bzw. Finger, dann mit wieder. wieder: Text eines neuen
       512-Zeichen-Schlüssels (kopf.wh2_neu). fido: (Name, fido.Rueckfrage, threading.Event). Rückgabe: Anzahl umgezogener Dateien."""
    from tropfen.laufwerk.kopf import wh2_lesen
    if zustand(ordner) != "aus": raise TresorFehler("Der Schutz ist schon eingeschaltet.")
    if not konto and not passwort and not ((finger or fido) and wieder): raise TresorFehler(ERSATZ if finger or fido else "Bitte Konto-Schutz oder Passwort wählen.")
    if passwort: pruefe_passwort(passwort)
    if wieder and not wh2_lesen(wieder): raise TresorFehler("Der Wiederherstellungsschlüssel ist ungültig.")
    tid, k = secrets.token_hex(16), secrets.token_bytes(32)
    o = {"format": FORMAT, "v": VERSION, "id": tid, "probe": _probe(k, tid), "schloesser": []}
    if konto:
        d = konto_dienst()
        if not d: raise TresorFehler("Hier gibt es keinen Konto-Schutz – bitte ein Passwort nehmen.")
        o["schloesser"].append({"art": "konto", "dienst": d, "daten": _konto_ablegen(d, tid, k)})
        if not hmac.compare_digest(_konto_holen(d, tid, o["schloesser"][-1]["daten"]), k): raise TresorFehler("Der Konto-Schutz passt nicht.")
    if finger: o["schloesser"].append(_finger_neu(tid, k))
    if fido: o["schloesser"].append(_fido_neu(tid, k, [], *fido))
    if passwort: o["schloesser"].append(_schloss_neu("passwort", passwort, tid, k))
    if wieder: o["schloesser"].append(_schloss_neu("wiederherstellung", wh2_lesen(wieder), tid, k))
    _schreiben(o, ordner)
    with _LOCK: _OFFEN[_pfad(ordner)] = (tid, k)
    return _umziehen(ordner)


ERSATZ = "Ein Sicherheitsschlüssel oder Finger allein genügt nicht: Geht er verloren, kämst du nie mehr heran. Bitte zuerst einen Wiederherstellungsschlüssel oder ein Passwort dazunehmen."


def _finger_neu(tid: str, k: bytes) -> dict:
    if not finger_geht(): raise TresorFehler("Auf diesem Handy ist kein Fingerabdruck oder Gesicht eingerichtet, das sicher genug dafür ist (Android 11 oder neuer).")
    try: d = _konto_ablegen("finger", tid, k)
    except TresorFehler: _konto_vergessen("finger", tid); raise
    except Exception as ex: _konto_vergessen("finger", tid); raise TresorFehler(f"Der Fingerabdruck ließ sich nicht einrichten ({ex}).") from None
    return {"art": "finger", "dienst": "finger", "daten": d}


def _fido_neu(tid: str, k: bytes, da: list, name: str, frage, halt) -> dict:
    from tropfen.data import fido
    kennung, geheim = fido.anlegen(tid, [x["kennung"] for x in da], frage, halt)
    return dict(_schloss_neu(_kurz(kennung), geheim, tid, k), kennung=_b64(kennung), name=str(name or "Sicherheitsschlüssel").strip()[:40], zeit=time.strftime("%Y-%m-%d %H:%M"))


def fido_dazu(name: str, frage=None, halt=None, ordner: str = None) -> None:
    """Einen (weiteren) Sicherheitsschlüssel einrichten. Der Tresor muss offen sein."""
    tid, k = _k(ordner); liste = fido_liste(ordner)
    if k is None: raise TresorFehler("Der Schutz ist ausgeschaltet.")
    if len(liste) >= 8: raise TresorFehler("Es sind schon acht Sicherheitsschlüssel eingerichtet.")
    neu = _fido_neu(tid, k, liste, name, frage, halt)      # dauert (Berührung) – die Datei erst danach frisch lesen
    o = _lesen(ordner); _pruefe_rest(o["schloesser"] + [neu]); _schreiben(dict(o, schloesser=[*o["schloesser"], neu]), ordner)


def _pruefe_rest(schloesser: list) -> None:
    """Bleibt etwas, womit man im Alltag hereinkommt, und ein Ersatz dafür?"""
    arten_ = [s["art"] for s in schloesser]
    if any(a in ALLTAG for a in arten_): return
    if not any(a == "finger" or a.startswith("fido:") for a in arten_): raise TresorFehler("Ein Schloss muss bleiben: Konto-Schutz oder Passwort.")
    if "wiederherstellung" not in arten_: raise TresorFehler(ERSATZ)


def schloss_setzen(art: str, geheim: str = None, ordner: str = None) -> None:
    """Schloss hinzufügen oder ersetzen (Tresor muss offen sein); geheim=None entfernt es. Das letzte Schloss, das man
       im Alltag benutzt (konto/passwort), lässt sich nicht entfernen – dafür gibt es ausschalten()."""
    from tropfen.laufwerk.kopf import wh2_lesen
    tid, k = _k(ordner); o = _lesen(ordner)
    if k is None: raise TresorFehler("Der Schutz ist ausgeschaltet.")
    alt = [s for s in o["schloesser"] if s["art"] == art]; rest = [s for s in o["schloesser"] if s["art"] != art]
    if art == "konto":
        if geheim:
            d = konto_dienst()
            if not d: raise TresorFehler("Hier gibt es keinen Konto-Schutz – bitte ein Passwort nehmen.")
            rest.append({"art": "konto", "dienst": d, "daten": _konto_ablegen(d, tid, k)})
    elif art == "passwort":
        if geheim: pruefe_passwort(geheim); rest.append(_schloss_neu(art, geheim, tid, k))
    elif art == "wiederherstellung":
        if geheim:
            if not wh2_lesen(geheim): raise TresorFehler("Der Wiederherstellungsschlüssel ist ungültig.")
            rest.append(_schloss_neu(art, wh2_lesen(geheim), tid, k))
    elif art == "finger":
        if geheim: rest.append(_finger_neu(tid, k))
    elif not (art.startswith("fido:") and not geheim): raise TresorFehler("unbekanntes Schloss")
    _pruefe_rest(rest)
    _schreiben(dict(o, schloesser=rest), ordner)
    if art in ("konto", "finger") and not geheim and alt: _konto_vergessen(alt[0].get("dienst"), tid)


def ausschalten(ordner: str = None) -> int:
    """Alles wieder lesbar ablegen (zurückgelesen und verglichen), dann den Tresor entfernen. Rückgabe: Anzahl.
       tresor.json geht zuletzt: Bricht es vorher ab, ist der Schutz noch an und das nächste Öffnen räumt auf."""
    from tropfen.data import kontakte
    tid, k = _k(ordner)
    if k is None: return 0
    fertig, n = [], 0
    for p, art in _geheime(ordner):
        if not p.endswith(ENDUNG): continue
        data = lesen(p, art, ordner)                      # scheitert eine, bleibt alles beim Alten (nichts gelöscht)
        ziel = kontakte.datei_klar(kontakte._read_text(data.decode("utf-8-sig"), p)[0], os.path.dirname(p)) if art == "bund" else os.path.splitext(p)[0] + ".json"
        write_private_file(ziel, data)
        with open(ziel, "rb") as f:
            if f.read() != data: raise TresorFehler("Schutz ausschalten: Gegenprobe fehlgeschlagen – der Schutz bleibt an.")
        fertig.append(p); n += 1
    o = _lesen(ordner)
    for p in fertig: geduldig(os.remove, p)
    protokoll.leeren(ordner, ganz=True); geduldig(os.remove, _pfad(ordner)); sperren(ordner)
    for s in o["schloesser"]:
        if s["art"] in ("konto", "finger"): _konto_vergessen(s.get("dienst"), tid)
    return n
