"""3.9.7: Argon2id mit dem Speicher in Stücken (tropfen/core/argonteile.py, android/argon/argonteile.c) – für alte 32-Bit-Handys, wo 320 MiB nicht mehr am Stück frei sind
und S3 deshalb scheiterte. Geprüft: amtlicher Testwert, viele Vergleiche mit der üblichen Bibliothek, die fertigen Dateien in der APK (Byte für Byte aus dem Quelltext
nachgebaut, wirklich ausgeführt: i386 direkt, ARM mit qemu-arm) und dass Tropfen von selbst darauf ausweicht.  Aufruf: python tests/test_argonteile397.py"""
import importlib.util, os, shutil, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools")); fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


from tropfen.core import argonteile as A, backends as B                                         # noqa: E402
import argon_bauen                                                                              # noqa: E402
try: from argon2.low_level import hash_secret_raw as H, Type
except ImportError: H = None
D = tempfile.mkdtemp(prefix="tropfen-argon-"); C = os.path.join(ROOT, "android", "argon", "argonteile.c"); zig = [sys.executable, "-m", "ziglang", "cc"] if importlib.util.find_spec("ziglang") else None
lib = os.path.join(D, "argon64" + (".dll" if os.name == "nt" else ".so")); cc = next(([p] for p in map(shutil.which, ("gcc", "clang", "cc")) if p and sys.platform != "darwin"), zig)
gebaut = cc and subprocess.run([*cc, "-O3", "-shared", *([] if os.name == "nt" else ["-fPIC"]), "-o", lib, C], capture_output=True, text=True)
if not cc: print("(kein C-Übersetzer hier – nur die fertigen Dateien werden geprüft)")
else:
    ok(gebaut.returncode == 0, "Quelltext lässt sich übersetzen " + gebaut.stderr[-300:]); os.environ["TROPFEN_ARGON"] = lib; A._bib[:] = [None, False]
    h = bytes.fromhex; amtlich = {0: "512b391b6f1162975371d30919734294f868e3be3984f3c1a13a4db9fabe4acb", 1: "c814d9d1dc7f37aa13f0d77f2494bda1c8de6b016dd388d29952a4c4672b6ce8", 2: "0d640df58d78766c08c037a34a8b53c9d01ef0452d75b65eb52520e96b01e659"}
    ok(all(A.rechnen(b"\1" * 32, b"\2" * 16, 3, 32, 4, 32, geheim=b"\3" * 8, dazu=b"\4" * 12, art=a) == h(x) for a, x in amtlich.items()), "die drei Testwerte aus RFC 9106 (Argon2d, i und id)")
    if H:
        faelle = [(a, t, m, p, n) for a in (0, 1, 2) for t in (1, 2, 5) for m, p, n in ((8, 1, 16), (32, 4, 64), (777, 5, 65), (1000, 3, 200), (4096, 4, 64), (9000, 7, 33))]
        falsch = [f for f in faelle if A.rechnen(b"Passwort \xc3\xa4", b"salzsalzsalz", *f[1:], art=f[0]) != H(b"Passwort \xc3\xa4", b"salzsalzsalz", f[1], f[2], f[3], f[4], [Type.D, Type.I, Type.ID][f[0]])]
        ok(not falsch, f"gleich wie die übliche Bibliothek ({len(faelle)} Fälle) {falsch[:3]}")
        from tropfen.core import kdf
        ok(A.rechnen(b"x", b"s" * 32, *kdf.KDF_S3_A2, 64) == H(b"x", b"s" * 32, *kdf.KDF_S3_A2, 64, Type.ID), "auch mit den Werten von S3 (320 MiB)")
        # Ausweichen: die Bibliothek bekommt ihren Speicher nicht
        from argon2.exceptions import HashingError
        def voll(*_a, **_k): raise HashingError("Memory allocation error")
        def anders(*_a, **_k): raise HashingError("Time cost is too small")
        alt = B._a2_raw; soll = B._argon2id_raw(b"pw", b"salzsalz", 2, 4096, 4, 64)
        try:
            B._a2_raw = voll; ok(B._argon2id_raw(b"pw", b"salzsalz", 2, 4096, 4, 64) == soll, "kein Platz am Stück: Tropfen rechnet in Stücken weiter, gleiches Ergebnis")
            os.environ["TROPFEN_ARGON"] = os.path.join(D, "fehlt.so"); A._bib[:] = [None, False]
            try: kdf._argon2id(b"pw", b"salzsalz", (1, 4096, 4)); ok(False, "ohne die kleine Bibliothek")
            except RuntimeError as e: ok("4 MiB" in str(e) and "Arbeitsspeicher" in str(e), f"ohne die kleine Bibliothek: ein verständlicher Satz ({e})")
            B._a2_raw = anders
            try: B._argon2id_raw(b"pw", b"salzsalz", 2, 4096, 4, 64); ok(False, "andere Fehler")
            except HashingError: ok(True, "andere Fehler der Bibliothek bleiben, wie sie sind")
        finally: B._a2_raw = alt

# ---------------------------------------------------------------- die fertigen Dateien
for abi, maschine in (("armeabi-v7a", 40), ("x86", 3)):
    with open(argon_bauen.fertig(abi), "rb") as f: d = f.read()
    phoff, phnum = struct.unpack_from("<I", d, 28)[0], struct.unpack_from("<H", d, 44)[0]; teile = [struct.unpack_from("<8I", d, phoff + 32 * i) for i in range(phnum)]
    dyn = next(t for t in teile if t[0] == 2); marken = [struct.unpack_from("<2I", d, dyn[1] + 8 * i) for i in range(dyn[4] // 8)]; m = {k for k, _v in marken}
    ok(d[:5] == b"\x7fELF\x01" and struct.unpack_from("<HH", d, 16) == (3, maschine) and {4, 14, 0x6FFFFEF5} <= m and not m & {1, 22, 23} and not [t for t in teile if t[0] == 1 and t[6] & 3 == 3]
       and all(t[2] % 4096 == t[1] % 4096 for t in teile if t[0] == 1), f"{abi}: braucht nichts vom System, und Android lädt sie (Marken {sorted(m)[:6]}, {len(d)} Byte)")
if not zig: print("(ziglang fehlt – das Nachbauen und Ausführen der fertigen Dateien entfällt)")
else:
    for abi in argon_bauen.ZIELE:
        with open(argon_bauen.fertig(abi), "rb") as f: ok(f.read() == argon_bauen.bauen(abi), f"{abi}: Byte für Byte aus dem Quelltext nachgebaut")
    soll = {}
    for abi, ziel, vor in (("x86", "x86-linux-musl", []), ("armeabi-v7a", "arm-linux-musleabi", [shutil.which("qemu-arm") or shutil.which("qemu-arm-static")])):
        if None in vor or not sys.platform.startswith("linux"): print(f"({abi} lässt sich hier nicht ausführen – übersprungen)"); continue
        prog = os.path.join(D, "lader-" + abi); r = subprocess.run([*zig, "-target", ziel, "-static", "-O2", "-Wno-everything", "-o", prog, os.path.join(HERE, "argon_lader.c")], capture_output=True, text=True); ok(r.returncode == 0, f"{abi}: Prüfprogramm gebaut {r.stderr[-200:]}")
        gleich = []
        for art, t, m, p in ((2, 1, 32, 4), (2, 3, 1000, 3), (1, 2, 777, 5), (0, 2, 4096, 4), (2, 4, 16384, 4)):
            pw, salz, n = b"Passwort", b"salzsalz", 64; q = m // (4 * p)
            h0 = __import__("hashlib").blake2b(A._le(p, n, m, t, 0x13, art, len(pw)) + pw + A._le(len(salz)) + salz + A._le(0, 0)).digest()
            r = subprocess.run([*vor, prog, argon_bauen.fertig(abi), str(p), str(q), str(t), str(art)], input=b"".join(A._lang(h0 + A._le(i, b), 1024) for b in range(p) for i in (0, 1)), capture_output=True); x = 0
            for b in range(p): x ^= int.from_bytes(r.stdout[1024 * b:1024 * b + 1024], "little")
            gleich.append(r.returncode == 0 and H is not None and A._lang(x.to_bytes(1024, "little"), n) == H(pw, salz, t, m, p, n, [Type.D, Type.I, Type.ID][art]))
        ok(all(gleich), f"{abi}: die fertige Datei wirklich ausgeführt, gleiche Ergebnisse, danach leer {gleich}")
shutil.rmtree(D, ignore_errors=True)
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
