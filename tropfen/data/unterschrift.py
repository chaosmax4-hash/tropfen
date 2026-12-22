"""Daten-Schicht: Unterschrift der Auto-Updates (3.9.7, Groks Prüfung: „Updates sind nicht unterschrieben“).

   Prüfsummen aus demselben Release schützen vor kaputten Downloads, nicht vor einem übernommenen GitHub-Konto: wer dort
   Dateien austauscht, tauscht SHA256SUMS.txt gleich mit. Darum gibt es im Release zusätzlich UNTERSCHRIFT.txt – die Liste
   der Pakete mit Stand und SHA-256, unterschrieben mit dem Tropfen-Schlüssel, der nur auf dem PC des Autors liegt (derselbe,
   mit dem die Android-App unterschrieben ist; android/selbst-bauen/Unterschreiben.java).

   Regel (data/update.py, discord/src/selfupdate.js): Hat eine Installation einmal eine gültige Unterschrift gesehen, spielt
   sie nie wieder von selbst etwas ein, das nicht unterschrieben ist – sie zeigt dann nur noch den Hinweis mit dem Link.

   Aufbau (UTF-8, LF); unterschrieben sind alle Bytes vor der Zeile „# Unterschrift …“ (RSA 3072, PKCS#1 v1.5, SHA-256):
      # Tropfen-Unterschrift v1
      # Version 3.9.7
      # Commit <40 Hex>
      # Stand 2026122214  Tropfen-3.9.7-windows-x64.msi
      <sha256>  Tropfen-3.9.7-windows-x64.msi
      # Unterschrift RSA-3072 SHA-256
      <Base64>
   Die erste Zeile trennt diese Unterschriften von denen der APK (gleicher Schlüssel, andere Nachricht). Gleiche Rechnung
   in discord/src/unterschrift.js."""
import base64, binascii, hashlib, hmac, re
from typing import Dict, Tuple

NAME = "UNTERSCHRIFT.txt"
HOECHSTENS = 64 << 10
# öffentlicher Schlüssel aus dem Zertifikat der Android-App (SHA-256 881d50ad…5d0d9c), RSA 3072, e = 65537
N = int("927bc69843f890251c32fc1640297b1498ba6eb860e956a3ac73b97baf11b83c33ac8e26014fb3a73e95063be0d88261"
        "bb68f1e25655236bbe8c3c6acc8b6f46aa5c65aa68dc9a2c96fcbed498ee4b432d0f2bc534989aee748af5f14b643332"
        "a46a5c6565d1d6eca3705cdfb1fbc106da27ddc8d2519b64a9b5449b66f0d2929b720b3dfe3d28a9ed9a8f181b15e83b"
        "1c550c9e11212ea03c8fcd3c7bdb5a2294521ab458b45167d1f73a5aebcdf1e55cc2f8146efbde029bbe9cc06ff24436"
        "edf89bcf38b252a7f954f5345605433806b73a04c79b9b6a0880eef0038e64008aa00f68eee1114f6b498fe97b8eed41"
        "211a244ce8a38dfdc1d9ebaca8894b1f8fb5c033f345475ff6b1a55d03e622fdf4f496863f480395eaf57dd09e1761ce"
        "4d6449183360f460267c05a13cd56559942aaef739bdc6731391bb25712a454effd8ce63dc111a724cb9de652f37f681"
        "618baca4ed6a651dbbbaa940bb12dc964f725d45f21605fd987b377d0f40ce0eacb0b21e90ea4e57b39010b66b792773", 16)
E = 65537
_SHA256_INFO = bytes.fromhex("3031300d060960864801650304020105000420")          # DigestInfo SHA-256 (RFC 8017, 9.2)
_ZEILE = re.compile(r"([0-9a-f]{64})  ([\w.()-]{1,120})", re.A)
_STAND = re.compile(r"# Stand (\d{10})  ([\w.()-]{1,120})", re.A)


class UnterschriftFalsch(ValueError):
    pass


def rsa_pruefen(nachricht: bytes, sig: bytes, n: int = N, e: int = E) -> bool:
    """RSASSA-PKCS1-v1_5 mit SHA-256. Der erwartete Block wird ganz aufgebaut und verglichen, nie aus der Unterschrift
       herausgelesen (sonst drohen die bekannten Fälschungen bei kleinem e)."""
    k = (n.bit_length() + 7) // 8
    if len(sig) != k: return False
    zahl = int.from_bytes(sig, "big")
    if zahl >= n: return False
    t = _SHA256_INFO + hashlib.sha256(nachricht).digest()
    return hmac.compare_digest(pow(zahl, e, n).to_bytes(k, "big"), b"\x00\x01" + b"\xff" * (k - 3 - len(t)) + b"\x00" + t)


def lesen(daten: bytes, version: str, n: int = N) -> Dict[str, Tuple[str, int]]:
    """Unterschrift prüfen und die Liste lesen → {Name: (sha256, Stand)}. Wirft UnterschriftFalsch, wenn irgendetwas nicht
       stimmt – auch wenn die Liste zu einer anderen Versionsnummer gehört (sonst ließe sich eine alte neu ausgeben)."""
    if len(daten) > HOECHSTENS: raise UnterschriftFalsch("Update: Unterschrift ist zu groß")
    kopf, trenner, rest = daten.partition(b"\n# Unterschrift ")
    zeilen = rest.split(b"\n")
    try:
        if not trenner or len(zeilen) < 2 or any(z.strip() for z in zeilen[2:]): raise ValueError
        sig = base64.b64decode(zeilen[1].strip(), validate=True)
    except (ValueError, binascii.Error):
        raise UnterschriftFalsch("Update: Unterschrift ist unlesbar") from None
    if not rsa_pruefen(kopf + b"\n", sig, n): raise UnterschriftFalsch("Update: Unterschrift stimmt nicht – nichts eingespielt")
    text = kopf.decode("utf-8", "replace").split("\n")
    if text[:2] != ["# Tropfen-Unterschrift v1", f"# Version {version}"]: raise UnterschriftFalsch("Update: Unterschrift gehört zu einer anderen Version")
    stand, sha = {}, {}
    for z in text[2:]:
        m = _STAND.fullmatch(z)
        if m: stand[m.group(2)] = int(m.group(1)); continue
        m = _ZEILE.fullmatch(z)
        if m: sha[m.group(2)] = m.group(1)
    return {name: (h, stand.get(name, 0)) for name, h in sha.items()}
