"""Krypto-Schicht (3.9.7): einen Schlüsselbund auf mehrere Personen aufteilen, zum Beispiel „3 von 5“ (Shamir 1979). Mit genug Teilen ist er wieder
   da; mit einem Teil zu wenig verraten sie NICHTS – nicht einmal mit unbegrenzter Rechenzeit, denn jeder Schlüsselbund passt dann gleich gut.

   Inhalt  = SHA-256(Kern)[0:16] | Länge des Kerns u16 | Kern (zlib der JSON-Fassung) | Nullen bis zum nächsten Vielfachen von 64
   Für jedes Byte s des Inhalts eine eigene Gleichung über GF(2^8) (Polynom 0x11B wie bei AES): f(x) = s + a1·x + … + a(k-1)·x^(k-1), a zufällig.
   Teil nr = "TRPA" | 01 | k | n | nr | Kennung (8) | Länge u16 | f(nr) für jedes Byte | SHA-256(alles davor)[0:8]
   Als Text in QWERTZ32 (core/codec.py). Die Prüfsumme im Inhalt zeigt, ob die Teile wirklich zusammengehören; sie wird erst mit k Teilen lesbar."""
import hashlib, itertools, re, secrets, struct, zlib

from tropfen import resources
from tropfen.core.codec import _MAP32_DEC, b32_qwertz_decode, b32_qwertz_encode

MAGIC, KOPF, ENDE = b"TRPA\x01", 18, 8
MAX_TEILE, MAX_KERN = 30, 16000
ANFANG = b32_qwertz_encode(MAGIC)                          # die ersten 8 Zeichen jedes Teils
_EXP, _LOG = [0] * 510, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _EXP[_i + 255] = _x; _LOG[_x] = _i
    _x ^= (_x << 1) ^ (0x11B if _x & 0x80 else 0); _x &= 0xFF      # mal 3 (Erzeuger)


def _mal(a: int) -> bytes:
    """Tabelle: jedes Byte mal a – für bytes.translate"""
    return bytes(_EXP[_LOG[a] + _LOG[b]] if a and b else 0 for b in range(256))


def _plus(a: bytes, b: bytes) -> bytes: return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big")


def aufteilen(text: str, k: int, n: int) -> list:
    """text (JSON eines Schlüsselbunds) → n Teile als QWERTZ32-Text; k davon genügen."""
    if not 2 <= k <= n <= MAX_TEILE: raise ValueError(f"Möglich sind 2 bis {MAX_TEILE} Teile, und mindestens 2 müssen nötig sein.")
    kern = zlib.compress(text.encode("utf-8"), 9)
    if len(kern) > MAX_KERN: raise ValueError("Dieser Schlüsselbund ist zum Aufteilen zu groß.")
    s = hashlib.sha256(kern).digest()[:16] + struct.pack(">H", len(kern)) + kern
    s += bytes(-len(s) % 64)
    a = [s] + [secrets.token_bytes(len(s)) for _ in range(k - 1)]
    kennung, aus = secrets.token_bytes(8), []
    for nr in range(1, n + 1):
        mal, y = _mal(nr), a[-1]
        for c in reversed(a[:-1]): y = _plus(y.translate(mal), c)      # Horner
        t = MAGIC + bytes([k, n, nr]) + kennung + struct.pack(">H", len(s)) + y
        aus.append(b32_qwertz_encode(t + hashlib.sha256(t).digest()[:ENDE]))
    return aus


def lesen(text: str) -> list:
    """Alle Teile aus einem Text holen (Datei, Nachricht, mehrere hintereinander): [{k, n, nr, kennung, werte}]. Teile mit falscher Prüfsumme
       kommen als {"fehler": …}. Ein Text ohne Teil gibt []."""
    t, aus, ab = re.sub(r"\s+", "", text.lower()), [], 0
    while True:
        ab = t.find(ANFANG, ab)
        if ab < 0: return aus
        ende = ab
        while ende < len(t) and t[ende] in _MAP32_DEC: ende += 1
        roh = b32_qwertz_decode(t[ab:ab + (ende - ab) // 8 * 8])      # der Kopf (18 Byte) steckt sicher in vollen Achtergruppen
        if len(roh) < KOPF: aus.append({"fehler": "Ein Teil ist unvollständig."}); ab = ende; continue
        k, n, nr = roh[5:8]; laenge = struct.unpack(">H", roh[16:18])[0]; ganz = KOPF + laenge + ENDE; z = -(-ganz * 8 // 5)
        roh = b32_qwertz_decode(t[ab:ab + z]) if ab + z <= ende else b""
        if len(roh) != ganz or hashlib.sha256(roh[:-ENDE]).digest()[:ENDE] != roh[-ENDE:] or not 2 <= k <= n <= MAX_TEILE or not 1 <= nr <= n or not laenge or laenge % 64:
            aus.append({"fehler": "Ein Teil ist beschädigt oder unvollständig."}); ab += len(ANFANG); continue
        aus.append({"k": k, "n": n, "nr": nr, "kennung": roh[8:16].hex(), "werte": roh[KOPF:-ENDE]}); ab += z


def kennung_text(t: dict) -> str: return "-".join(re.findall(".{4}", t["kennung"][:8].upper()))


def dateiname(nr: int, n: int, kennung: str) -> str:
    from tropfen.i18n import t as _t
    return _t(f"Tropfen-Teil {nr} von {n}") + f" ({kennung}).txt"


def als_text(code: str, nr: int, n: int, k: int, kennung: str) -> bytes:
    """Ein Teil als Textdatei zum Weitergeben oder Ausdrucken, mit kurzer Anleitung in der eingestellten Sprache."""
    from tropfen.i18n import t as _t
    gruppen = [code[i:i + 8] for i in range(0, len(code), 8)]
    zeilen = [_t(f"TROPFEN – TEIL {nr} VON {n}") + f"  ({kennung})", "",
              _t(f"Das ist ein Teil eines Schlüsselbunds. {k} von {n} Teilen ergeben ihn wieder, einer allein verrät nichts."),
              _t("So geht es: Tropfen öffnen, Seite „Schlüssel“, „Aus Teilen zusammensetzen…“."), "",
              "-----", *(" ".join(gruppen[i:i + 6]) for i in range(0, len(gruppen), 6)), "-----", ""]
    return "\r\n".join(zeilen).encode("utf-8-sig")


def stand(teile: list) -> dict:
    """Welche Teile sind da? {kennung: {"k","n","da": [nr]}}"""
    aus = {}
    for t in teile:
        if "fehler" in t: continue
        x = aus.setdefault(t["kennung"], {"k": t["k"], "n": t["n"], "da": []})
        if t["nr"] not in x["da"]: x["da"].append(t["nr"])
    return aus


def zusammensetzen(teile: list) -> str:
    """Teile (aus lesen) → der ursprüngliche Text. ValueError sagt, was fehlt oder nicht passt."""
    da = {}
    for t in teile:
        if "fehler" not in t: da.setdefault((t["kennung"], t["k"], t["n"], len(t["werte"])), {}).setdefault(t["nr"], t["werte"])
    if not da: raise ValueError(next((t["fehler"] for t in teile), "Hier ist kein Teil eines Schlüsselbunds."))
    fertig = [(x, w) for x, w in da.items() if len(w) >= x[1]]
    if not fertig:
        if len(da) > 1: raise ValueError("Diese Teile gehören zu verschiedenen Schlüsselbunden.")
        (_kennung, k, _n, _l), w = next(iter(da.items()))
        raise ValueError(f"Es fehlen noch {k - len(w)} Teile. Nötig sind {k}." if k - len(w) > 1 else f"Es fehlt noch ein Teil. Nötig sind {k}.")
    if len(fertig) > 1: raise ValueError("Das sind Teile von mehreren Schlüsselbunden. Bitte nur die von einem nehmen.")
    (_kennung, k, _n, _l), w = fertig[0]
    for auswahl in itertools.islice(itertools.combinations(sorted(w), k), 300):       # ist einer absichtlich falsch, geht es mit den anderen
        s = None
        for i in auswahl:
            l = 0                                          # Lagrange bei x = 0: Produkt aus j / (j + i)
            for j in auswahl:
                if j != i: l += _LOG[j] - _LOG[i ^ j]
            y = w[i].translate(_mal(_EXP[l % 255])); s = y if s is None else _plus(s, y)
        n = struct.unpack(">H", s[16:18])[0]; kern = s[18:18 + n]
        if len(kern) == n and hashlib.sha256(kern).digest()[:16] == s[:16] and not any(s[18 + n:]): return resources.entpacken(kern, 1 << 20).decode("utf-8")
    raise ValueError("Diese Teile passen nicht zusammen – mindestens einer ist falsch.")
