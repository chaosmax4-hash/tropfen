"""Krypto-Schicht: Schlüsselableitung Argon2id -> scrypt -> HKDF (Wurzelschlüssel S1/S2)."""
from tropfen import resources
from tropfen.core.backends import _HAS_SCRYPT, _argon2id_raw, _need_argon2, _scrypt
from tropfen.core.primitives import _lp, _secret_cache, hkdf_sha512, nfkc, sha256


# =====================================================================================================
# Schlüsselableitung v3:  Geheimnis -> Argon2id -> scrypt (oben drauf) -> HKDF-SHA-512
# =====================================================================================================
# Für S1/S2 (deterministisch, Master -> Wurzelschlüssel; gecacht):
KDF_ROOT_A2 = (2, 128000, 4)          # t, m (KiB = 125 MiB, +25 % gegenüber 2.x), p
KDF_ROOT_SCRYPT = (1 << 17, 8, 1)     # N, r, p  -> 128 MiB
# Für S3 (pro Nachricht mit Zufalls-Salt):
KDF_S3_A2 = (4, 327680, 4)            # 320 MiB (+25 % gegenüber 2.x)
KDF_S3_SCRYPT = (1 << 17, 8, 1)


def _argon2id(pw: bytes, salt: bytes, params, length: int = 64) -> bytes:
    _need_argon2()
    t, m, p = params
    try:
        return _argon2id_raw(pw, salt, t, m, p, length)
    except MemoryError:
        raise RuntimeError(f"Argon2id ({m // 1024} MiB) braucht mehr freien Arbeitsspeicher.") from None


def _kdf_chain(secret: bytes, salt: bytes, label: bytes, a2_params, sc_params) -> bytes:
    """Zwei unabhängige speicherharte Verfahren HINTEREINANDER: wer rät, muss pro Versuch beide rechnen.
       Läuft über resources.kdf_slot: höchstens eine Ableitung gleichzeitig, Speicherprüfung, Fortschritt/Abbruch."""
    if not _HAS_SCRYPT: _scrypt(b"", b"", 2, 1, 1, 1)               # wirft die passende Fehlermeldung
    n, r, p = sc_params
    name = label.decode("ascii", "replace").rsplit("/", 1)[-1]
    big = a2_params[1] >= KDF_S3_A2[1]
    mem = (a2_params[1] << 10) + 128 * r * n
    with resources.kdf_slot("chain_s3" if big else "chain_root", "kdf:" + name,
                            f"Schlüsselableitung {name}: Argon2id {a2_params[1] >> 10} MiB + scrypt {128 * r * n >> 20} MiB",
                            mem):
        a = _argon2id(_lp(label, secret), salt, a2_params, 64)
        s = _scrypt(_lp(label, a, secret), salt, n, r, p, 64)
    return hkdf_sha512(a + s, salt, b"Tropfen3/kdf|" + label, 64)


@_secret_cache(maxsize=8)
def kdf_root(stage: str, master: str) -> bytes:
    """Wurzelschlüssel (512 Bit) für S1 – und für S2 bis Generation 3 (nur noch lesen). Fester, stufenspezifischer Salt
       (deterministisch). Nur innerhalb eines Auftrags zwischengespeichert (siehe _secret_cache).
       S1 allein (Stufe 1) hat keine andere Eingabe als den Master S1, darum bleibt dort der feste Salt."""
    label = b"Tropfen3/" + stage.encode()
    return _kdf_chain(nfkc(master), sha256(label + b"/salt")[:16], label, KDF_ROOT_A2, KDF_ROOT_SCRYPT)


@_secret_cache(maxsize=8)
def kdf_root2(master2: str, master1: str) -> bytes:
    """(3.9.7, Grok E1) Wurzelschlüssel S2 ab Generation 4: der Salt kommt aus Master S1, ist also bei jedem
       Schlüsselbund ein anderer. Vorher war er für alle Menschen gleich: eine einmal gerechnete Liste häufiger
       Passwörter (Argon2id + scrypt je Eintrag) hätte gegen JEDEN Tropfen-Nutzer gepasst. Jetzt muss ein Angreifer
       Master S1 und Master S2 zusammen raten und für jeden Schlüsselbund neu rechnen. Beide Seiten kommen ohne
       zusätzliche Daten auf denselben Schlüssel – S1 wird ab Stufe 2 ohnehin immer gebraucht."""
    label = b"Tropfen4/S2"
    return _kdf_chain(nfkc(master2), sha256(label + b"/salt|" + _lp(nfkc(master1)))[:16], label, KDF_ROOT_A2, KDF_ROOT_SCRYPT)
