#!/usr/bin/env python3
"""SHA256SUMS.txt für alle Dateien eines Releases schreiben – mit dem Stand jeder Datei. Letzter Schritt vor dem Unterschreiben (ALLES_BAUEN.bat,
packaging/pakete.py summen); gezählt werden nur Dateien, deren Name mit „Tropfen“ anfängt – so heißen alle Pakete.

   python3 tools/release_pruefsummen.py <ordner mit allen Release-Dateien>

Aufbau (Kommentarzeilen mit „#“ überspringt sha256sum -c; ältere Tropfen-Versionen lesen nur die Zeilen mit zwei Teilen):
   # Tropfen 3.9.7
   # Stand 2026122213  Tropfen-3.9.7-windows-x64.msi
   <sha256>  Tropfen-3.9.7-windows-x64.msi
Der Stand gehört zur einzelnen Datei: Hat sich eine Datei nicht geändert (gleiche Prüfsumme wie in der bisherigen
SHA256SUMS.txt im Ordner), behält sie ihren alten Stand. Neue Dateien bekommen den Stand des Quelltexts (tropfen/version.py),
APKs ihren eigenen (versionCode), denn sie können älter sein als der Quelltext."""
import hashlib, os, re, struct, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tropfen.version import STAND, VERSION
SUMS = "SHA256SUMS.txt"                                   # dazu gehört UNTERSCHRIFT.txt (android/selbst-bauen/Unterschreiben.java)
STAND_RX = re.compile(r"^# Stand (\d{10}) [ *](.+?)\s*$")
VERSION_CODE = 0x0101021B                                 # Android: android:versionCode


def sha256(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def lesen(text: str) -> dict:
    """{Name: (sha256, Stand)} aus einer vorhandenen SHA256SUMS.txt (Stand 0 = unbekannt)."""
    stand, out = {}, {}
    for z in text.splitlines():
        m = STAND_RX.match(z)
        if m: stand[m.group(2)] = int(m.group(1)); continue
        t = z.split()
        if len(t) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", t[0]): out[t[1].lstrip("*")] = t[0].lower()
    return {n: (h, stand.get(n, 0)) for n, h in out.items()}


def version_code(manifest: bytes) -> int:
    """android:versionCode aus dem binären AndroidManifest.xml einer APK (0 = nicht gefunden)."""
    ids, pos = [], struct.unpack_from("<HHI", manifest, 0)[1]
    while pos + 8 <= len(manifest):
        art, kopf, laenge = struct.unpack_from("<HHI", manifest, pos)
        if laenge < 8 or pos + laenge > len(manifest): break
        if art == 0x0180:                                 # Tabelle: Name-Nummer -> Android-Kennung
            ids = list(struct.unpack_from(f"<{(laenge - kopf) // 4}I", manifest, pos + kopf))
        elif art == 0x0102:                               # erstes Element = <manifest …>
            p = pos + kopf
            start, groesse, zahl = struct.unpack_from("<HHH", manifest, p + 8)
            for i in range(zahl):
                _ns, name, _roh, _gr, _null, typ, wert = struct.unpack_from("<IIIHBBI", manifest, p + start + i * groesse)
                if name < len(ids) and ids[name] == VERSION_CODE and typ in (0x10, 0x11): return wert
            return 0
        pos += laenge
    return 0


def apk_stand(p: str) -> int:
    """Stand einer APK: ihr versionCode (32-Bit-APKs tragen Stand - 1). Alte APKs (versionCode 3970) -> 0 = unbekannt."""
    try:
        with zipfile.ZipFile(p) as z: code = version_code(z.read("AndroidManifest.xml"))
    except (OSError, KeyError, zipfile.BadZipFile, struct.error, IndexError):
        return 0
    if code < 2020010100: return 0
    return code + 1 if "-32bit" in os.path.basename(p) else code


def schreiben(ordner: str, stand: int = STAND) -> str:
    ziel = os.path.join(ordner, SUMS)
    alt = {}
    if os.path.isfile(ziel):
        with open(ziel, encoding="utf-8", errors="replace") as f: alt = lesen(f.read())
    kopf, zeilen = [f"# Tropfen {VERSION}"], []
    for n in sorted(os.listdir(ordner)):
        p = os.path.join(ordner, n)
        if not os.path.isfile(p) or not n.startswith("Tropfen") or n.endswith((".neu", ".teil", ".part")): continue
        h = sha256(p); a = alt.get(n)
        s = a[1] if a and a[0] == h and a[1] else apk_stand(p) if n.endswith(".apk") else stand if not a or a[0] != h else 0
        if s: kopf.append(f"# Stand {s}  {n}")
        zeilen.append(f"{h}  {n}")
    text = "\n".join(kopf + zeilen) + "\n"
    with open(ziel, "w", encoding="utf-8", newline="\n") as f: f.write(text)
    return text


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]): sys.exit(__doc__)
    print(schreiben(sys.argv[1]), end="")
