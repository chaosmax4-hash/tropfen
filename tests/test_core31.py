"""Tropfen 3.1: Funktion, Sicherheit, Fehlerkorrektur, Kompatibilität zu 2.0 / 2.1 / 3.0 / „3.0-fixed“."""
import sys, os, random, time, itertools, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))   # PyNaCl-API über cryptography (Testvektor-geprüft)
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), ".."), "NEW")
V30 = load(os.path.join(HERE, "ref", "Tropfen_3_0.pyw"), "V30")
GROK = load(os.path.join(HERE, "ref", "Tropfen_3_0_fixed_grok.pyw"), "GROK")
V21 = load(os.path.join(HERE, "ref", "Tropfen_2_1.pyw"), "V21")
from orig_loader import load_orig
O = load_orig()
print("Backends 3.1:", N.CRYPTO_BACKEND)
R = random.Random(11); fails = 0
def ok(c, name):
    global fails
    if not c: fails += 1; print("FAIL", name)
    return c
def raises(fn, exc, contains=""):
    try: fn()
    except exc as e: return contains in str(e)
    return False

ALPH = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZäöüÄÖÜß0123456789"
        " .,;:!?-_()[]{}\"'@#%&*/\\+=<>|\n\t€éèñçÉЖжあア中😀ẞK")
rtext = lambda n: "".join(R.choice(ALPH) for _ in range(n))
TEXTS = ["Hallo Welt", "a", "7", "Straße ÄÖÜ äöü 2026!", "  Rand  \n\n", "wort wort wort"] + [rtext(R.randrange(1, 120)) for _ in range(30)]
CALS = [(False, None), (True, N.parse_human_date("2026-10-30")), (True, N.parse_human_date("29.02.2024"))]
base = dict(in_fmt="auto", master1="Erster Master", master2="Zweiter Master", master3=N.DEFAULT_MASTER3,
            extra3=N.parse_extra(N.DEFAULT_EXTRA3), cal_active=False, cal_ts=None, inv=False, rev=False, out_fmt="text",
            sr=48000, bps=1000, f0=750.0, f1=2500.0, auto_fix=True, wav_cands=None)

# ---------- 1) Zusatzschlüssel-Feld und Standardwerte ----------
ok(N.DEFAULT_MASTER3 == "DACHADUS" and N.DEFAULT_EXTRA3 == "ÖLLERS55", "Standardwerte S3")
ok(N.parse_extra("") is None, "leer = kein Zusatzschlüssel")
ok(len(N.parse_extra("ÖLLERS55")) == 64 and N.parse_extra("ÖLLERS55") != N.parse_extra("ÖLLERS56"), "Text -> 64 Byte")
ok(N.parse_extra("ÖLLERS55") == N.parse_extra("ÖLLERS55"), "NFKC: Ö zerlegt == Ö")
h = os.urandom(64)
ok(N.parse_extra("hex:" + h.hex()) == h and N.parse_extra("  HEX:" + h.hex().upper() + " ") == h, "hex: exakt")
ok(N.parse_extra("datei:" + h.hex()) == h, "datei: exakt")
ok(raises(lambda: N.parse_extra("hex:abc"), ValueError, "128"), "hex: zu kurz -> Meldung")
ok(raises(lambda: N.parse_extra("hex:" + "zz" * 64), ValueError, "Hex"), "hex: kein Hex -> Meldung")
print("[1] Zusatzschlüssel-Formate + Standardwerte DACHADUS/ÖLLERS55 OK")

# ---------- 2) Alle Stufen × Bit-Optionen × Text/Bits; Caches nach jedem Auftrag leer ----------
t = time.time()
for u in (1, 2, 3):
    for inv, rev in itertools.product([False, True], repeat=2):
        p = dict(base, raw="Job-Test\nZeile 2  ", until=u, inv=inv, rev=rev)
        r = N.encode_job(p)
        ok(N.kdf_root.cache_info().currsize == 0 and N.kdf_s3.cache_info().currsize == 0, "Cache nach Encodieren leer")
        for src in (r["code"], r["bits"]):
            d = N.decode_job(dict(p, raw=src))
            ok(d["plain"] == "Job-Test\nZeile 2  " and not d["legacy"], f"Job u={u} {inv} {rev}")
ok(all(c.cache_info().currsize == 0 for c in N._SECRET_CACHES), "alle Geheimnis-Caches nach dem Auftrag leer")
for u in (1, 2, 3):
    p = dict(base, raw="leer", until=u, master1="", master2="", master3="", extra3=None)
    ok(N.decode_job(dict(p, raw=N.encode_job(p)["code"]))["plain"] == "leer", f"leere Geheimnisse u={u}")
print(f"[2] Jobs alle Stufen OK, Caches nach jedem Auftrag geleert ({time.time()-t:.1f}s)")

# ---------- 3) S1: harte Fehler statt Zeichensalat, Hinweise bei falscher Stufe ----------
det = tot = 0
for tx in TEXTS:
    if not any(ch.isascii() and ch.isalnum() for ch in tx): continue
    p = dict(base, raw=tx, until=1, cal_active=True, cal_ts=CALS[1][1]); code = N.encode_job(p)["code"]
    for q in (dict(p, master1="Falsch"), dict(p, cal_ts=CALS[2][1]), dict(p, cal_active=False, cal_ts=None)):
        tot += 1; det += raises(lambda: N.decode_job(dict(q, raw=code)), N.DecodeError, "Prüfung S1")
print(f"[3] Stufe 1: falscher Master/Datum -> harte Meldung {det}/{tot}"); ok(det / tot > 0.9, "Erkennungsrate")
c2 = N.encode_job(dict(base, raw="Stufe zwei", until=2))["code"]
ok(raises(lambda: N.decode_job(dict(base, raw=c2, until=1)), N.DecodeError, "S2- oder S3-Text"), "S2-Text bei Stufe 1 -> Hinweis")
c3 = N.encode_job(dict(base, raw="Stufe drei", until=3))["code"]
d = N.decode_job(dict(base, raw=c3, until=2)); ok(d["plain"] == "Stufe drei" and "Stufe 3 erkannt" in d["info"], "S3-Text bei Stufe 2 automatisch erkannt")
d = N.decode_job(dict(base, raw=c2, until=3)); ok(d["plain"] == "Stufe zwei" and "Stufe 2 erkannt" in d["info"], "S2-Text bei Stufe 3 automatisch erkannt")
ok(raises(lambda: N.decode_job(dict(base, raw=c3, until=3, master1="x")), N.DecodeError, "Master S1 oder Master S2 falsch"),
   "S3 ok, Master S1 falsch -> klare Meldung")

# ---------- 4) S3: Manipulation, Salt-Mehrheit, Schwelle, None-Semantik ----------
raw = N.b32_qwertz_decode(c3); secret = N.s3_secret(N.DEFAULT_MASTER3, N.parse_extra(N.DEFAULT_EXTRA3))
for pos in [96, 120, 152, len(raw) - 1]:
    bad = bytearray(raw); bad[pos] ^= 1
    ok(raises(lambda: N.s3_open(bytes(bad), secret), N.DecodeError, "HMAC"), f"Manipulation {pos}")
bad = bytearray(raw)
for k in range(16): bad[k] ^= 0x01; bad[32 + 16 + k] ^= 0x02          # 32 gestörte Salt-Bits, nie zwei Kopien gleich
ok(N.s3_salt(bytes(bad))[1] == 64 and N.s3_open(bytes(bad), secret) == N.s3_open(raw, secret),
   "32 Salt-Bitfehler per Mehrheit behoben (Abweichung 64 ≤ 96)")
ok(N.s3_open(raw, secret, max_salt_diff=None) == N.s3_open(raw, secret), "max_salt_diff=None wieder erlaubt")
garbage = bytes(os.urandom(96)) + raw[96:]
ok(raises(lambda: N.s3_open(garbage, secret), N.DecodeError, "Salt-Kopien"), "Zufalls-Salt -> Abbruch vor Argon2id")
try:
    GROK.s3_open(raw, secret, max_salt_diff=None); grok_none = "ok"
except TypeError: grok_none = "TypeError"
print(f"[4] S3 Manipulation/Mehrheit/Schwelle OK  (3.0-fixed bei max_salt_diff=None: {grok_none})")

# ---------- 5) Auto-Korrektur S2/S3 (3.1 gegen 3.0-fixed) ----------
def flip(b, j): return b[:j] + ("1" if b[j] == "0" else "0") + b[j + 1:]
def scenario(bits, M, n_vis, n_sil, rnd):
    by = M.bits_to_bytes(bits); A = M._ALPHA_BYTES; used = set(); b = bits
    while n_vis or n_sil:
        j = rnd.randrange(len(bits))
        if j // 8 in used: continue
        sil = (by[j // 8] ^ (0x80 >> (j % 8))) in A
        if sil and n_sil: n_sil -= 1
        elif not sil and n_vis: n_vis -= 1
        else: continue
        used.add(j // 8); b = flip(b, j)
    return b
for u in (2, 3):
    p = dict(base, raw=f"Fehlerkorrektur Stufe {u}", until=u); bits = N.encode_job(p)["bits"]
    for name, nv, ns in [("1 sichtbar", 1, 0), ("1 unsichtbar", 0, 1), ("2 sichtbar", 2, 0), ("1+1", 1, 1), ("4 sichtbar", 4, 0)]:
        good = 0; t = time.time()
        for trial in range(3):
            b = scenario(bits, N, nv, ns, random.Random(trial * 7 + nv * 3 + ns))
            try: good += N.decode_job(dict(p, raw=b))["plain"] == p["raw"]
            except N.DecodeError: pass
        ok(good == 3, f"Stufe {u} {name}")
        print(f"[5] Stufe {u}, {name:11}: {good}/3 korrigiert ({(time.time()-t)/3:.1f}s je Fall)")
p = dict(base, raw="Grok-Vergleich", until=3, pass3=N.DEFAULT_MASTER3); bits = GROK.encode_job(p)["bits"]
b = scenario(bits, GROK, 0, 1, random.Random(5)); t = time.time()
try: GROK.decode_job(dict(p, raw=b)); res = "korrigiert"
except GROK.DecodeError: res = "gescheitert"
print(f"    zum Vergleich 3.0-fixed, Stufe 3, 1 unsichtbar: {res} nach {time.time()-t:.0f}s")

# ---------- 6) Kompatibilität: 3.0- und „3.0-fixed“-Nachrichten + 3.0-Schlüsselbund ----------
ex30 = os.urandom(64)
for M, name in ((V30, "3.0"), (GROK, "3.0-fixed")):
    for u in (1, 2, 3):
        for extra in (None, ex30):
            p_old = dict(base, raw=f"Nachricht aus {name} äöü", until=u, pass3="alte Passphrase", extra3=extra)
            p_old.pop("master3")
            code = M.encode_job(p_old)["code"]
            text = ("hex:" + extra.hex()) if extra else ""
            d = N.decode_job(dict(base, raw=code, until=u, master3="alte Passphrase", extra3=N.parse_extra(text)))
            ok(d["plain"] == p_old["raw"], f"{name} Stufe {u} extra={extra is not None}")
b30 = V30.bundle_make("M1", "M2", "alte Passphrase", ex30, cal_active=True, cal_date="2026-10-30",
                      audio={"sr": 44100, "bps": 600, "f0": 900.0, "f1": 2100.0})
d, w = N.bundle_from_json_text(V30.bundle_to_json(b30))
ok(w is None and d["s3_master"] == "alte Passphrase" and d["extra_text"] == "hex:" + ex30.hex() and d["extra"] == ex30
   and d["pruefwert"] == b30["fingerabdruck"] and d["calendar"] == (True, "2026-10-30"), "3.0-Schlüsselbund (v3) geladen")
wav30 = os.path.join(HERE, "_b30.wav"); open(wav30, "wb").write(V30.bundle_to_wav(b30, 48000, 1000, 750.0, 2500.0))
d, w, how = N.bundle_load(wav30, 1000, 750.0, 2500.0)
ok(d["extra"] == ex30 and d["pruefwert"] == b30["fingerabdruck"], "3.0-Schlüsselbund als WAV geladen")
print("[6] 3.0- und 3.0-fixed-Nachrichten (alle Stufen, mit/ohne Zusatzschlüssel) + 3.0-Schlüsselbund lesbar")

# ---------- 7) Altformat 2.0 / 2.1 ----------
t = time.time(); m1, m2, pw = "A1B2C3D4", "DULLUNGEN", "Korrekt-Pferd-Batterie"
kpath = os.path.join(HERE, "_kf.bin"); open(kpath, "wb").write(os.urandom(64)); kd = N.keyfile_digest(kpath)
for M, name in ((O, "2.0"), (V21, "2.1")):
    seeds = tuple(M.derive_long_seed_s14(m1, l) for l in ("S2-seed", "S3-seed", "S4-seed"))
    l5 = M.derive_long_seed_s5(m2, "S5-seed")
    for cal, ts in CALS[:2]:
        for extra in (None, kd):
            sec = M.s6_composite_secret(pw, extra)
            for old_u, new_u in ((4, 1), (5, 2), (6, 3)):
                if old_u < 6 and extra is not None: continue
                code = M.encode_chain("Alte Nachricht ÄÖÜ 123", *seeds, cal_active=cal, cal_ts64=ts, until=old_u, long_seed5=l5, s6_secret=sec)
                d = N.decode_job(dict(base, raw=code, until=new_u, master1=m1, master2=m2, master3=pw,
                                      extra3=N.parse_extra("datei:" + kd.hex()) if extra else None, cal_active=cal, cal_ts=ts))
                ok(d["plain"] == "Alte Nachricht ÄÖÜ 123" and d["legacy"], f"Alt {name} {old_u}->{new_u}")
print(f"[7] Altformat 2.0 + 2.1 lesbar, Schlüsseldatei als „datei:…“ ({time.time()-t:.1f}s)")

# ---------- 8) Schlüsselbund v4 ----------
bd = N.bundle_make("M1 ÄÖÜ", "M2", "DACHADUS", "ÖLLERS55", cal_active=None, audio=None)
d, w = N.bundle_from_json_text(N.bundle_to_json(bd))
ok(w is None and d["s3_master"] == "DACHADUS" and d["extra_text"] == "ÖLLERS55" and d["calendar"] is None
   and d["extra"] == N.parse_extra("ÖLLERS55"), "Bund v4 JSON (ohne Kalender/Audio)")
ok(json.loads(N.bundle_to_json(bd))["version"] == 4, "Bund-Version 4")
wavp = os.path.join(HERE, "_b31.wav"); open(wavp, "wb").write(N.bundle_to_wav(bd, 48000, 1000, 750.0, 2500.0))
ok(N.bundle_load(wavp, 1000, 750.0, 2500.0)[0]["extra_text"] == "ÖLLERS55", "Bund v4 WAV")
obj = json.loads(N.bundle_to_json(bd)); obj["s3_zusatzschluessel"] = "hex:12"
ok(raises(lambda: N.bundle_parse(obj), ValueError, "Zusatzschlüssel"), "kaputter Zusatzschlüssel im Bund -> Meldung")
print("[8] Schlüsselbund v4 OK")

print("\nERGEBNIS:", "ALLE TESTS BESTANDEN" if fails == 0 else f"{fails} FEHLER")
for f in ("_b30.wav", "_b31.wav", "_kf.bin"):
    try: os.remove(os.path.join(HERE, f))
    except OSError: pass
sys.exit(1 if fails else 0)
