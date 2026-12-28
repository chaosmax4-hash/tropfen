"""Selbsttest auf dem Gerät/Emulator (adb shell am start … --ez selftest true). Prüft Kern, Krypto-Bibliotheken,
   Ton-Verfahren, Direktverbindung und die Android-Audio-Anbindung; schreibt TROPFEN-SELFTEST-Zeilen ins Logcat."""
import json, os, shutil, sys, tempfile, time, traceback

RESULTS = []


def _check(name, fn):
    t0 = time.time()
    try:
        info = fn()
        RESULTS.append((name, True, time.time() - t0, info or ""))
        print(f"TROPFEN-SELFTEST: OK   {name} ({time.time() - t0:.1f} s) {info or ''}", flush=True)
    except Exception:
        tb = traceback.format_exc()
        RESULTS.append((name, False, time.time() - t0, tb))
        print(f"TROPFEN-SELFTEST: FEHLER {name}\n{tb}", flush=True)


def _libs():
    import numpy, cryptography, nacl
    from tropfen.core.backends import CRYPTO_BACKEND, _AES_BACKEND, _HAS_ARGON2, _HAS_SCRYPT, _HAS_X
    from tropfen.core.linkkeys import HAS_KEM, HAS_X25519, KEM_BACKEND
    assert _HAS_X and _HAS_ARGON2 and _HAS_SCRYPT and _AES_BACKEND and HAS_X25519 and HAS_KEM, CRYPTO_BACKEND
    stuecke = ""
    if sys.maxsize < 1 << 32:                                    # 32 Bit: Argon2 auch ohne großes Stück Speicher (tropfen/core/argonteile.py)
        from argon2.low_level import Type, hash_secret_raw
        from tropfen.core import argonteile
        assert argonteile.bibliothek() is not None, "libtropfenargon.so fehlt"
        assert argonteile.rechnen(b"Probe", b"salzsalz", 2, 9000, 4, 64) == hash_secret_raw(b"Probe", b"salzsalz", 2, 9000, 4, 64, Type.ID), "Argon2 in Stücken rechnet falsch"
        t0 = time.time(); argonteile.rechnen(b"Probe", b"salzsalz", 1, 327680, 4, 64); stuecke = f", Argon2 in Stücken: 320 MiB einmal in {time.time() - t0:.1f} s"
    return (f"Python {sys.version.split()[0]}, numpy {numpy.__version__}, cryptography {cryptography.__version__}, "
            f"PyNaCl {getattr(nacl, '__version__', '?')}, {CRYPTO_BACKEND}, KEM={KEM_BACKEND}{stuecke}")


def _base():
    return dict(in_fmt="auto", master1="Selbsttest-M1", master2="Selbsttest-M2", master3="Selbsttest-M3",
                extra3=None, cal_active=False, cal_ts=None, inv=False, rev=False, out_fmt="text", sr=48000, bps=1000,
                f0=750.0, f1=2500.0, audio_mode="bfsk", ofdm=dict(pid=0, b=4, ri=1, level_db=-3.0, lead_s=0.4))


def _text_roundtrip():
    from tropfen.app.jobs import decode_job, encode_job
    msg = "Selbsttest: Grüße aus Android \U0001F600 – Ölkanne"
    out = []
    for u in (1, 2, 3):
        p = dict(_base(), raw=msg, until=u)
        t0 = time.time()
        code = encode_job(p)["code"]
        dec = decode_job(dict(p, raw=code))["plain"]
        assert dec == msg, f"Stufe {u}: {dec!r}"
        out.append(f"S{u} {time.time() - t0:.1f}s")
    return ", ".join(out)


def _file_roundtrip():
    from tropfen.core.filecrypt import decrypt_file, encrypt_file
    d = tempfile.mkdtemp(prefix="tropfen-selbsttest-")
    src = os.path.join(d, "probe.bin")
    data = os.urandom(3 * 1024 * 1024 + 17)
    with open(src, "wb") as f: f.write(data)
    encrypt_file(src, src + ".trpf", "Selbsttest-M1", "Selbsttest-M2", "Selbsttest-M3")
    out = os.path.join(d, "aus"); os.makedirs(out)
    r = decrypt_file(src + ".trpf", out, "Selbsttest-M2", "Selbsttest-M3", master1="Selbsttest-M1")
    path = r.get("path") if isinstance(r, dict) else None
    if not path:
        files = [os.path.join(out, x) for x in os.listdir(out)]
        path = files[0] if files else None
    with open(path, "rb") as f: assert f.read() == data
    return f"3 MiB, S1 + S2 + S3, {os.path.basename(path)}"


def _neues_397():
    """Neue Wege der 3.9.7 mit den Bibliotheken des Handys: eine Datei für zwei Schlüsselbunde mit neun Zusatz-Schichten, Fehlerschutz, Ablauf, Notiz, verborgener
       Größe und Unterschrift; dazu der QR-Code einer Notfallkarte, von einem verrauschten Bild wieder gelesen"""
    import numpy as np
    from tropfen.core import filecrypt as F, signatur
    from tropfen.data import qr, qrlesen
    d = tempfile.mkdtemp(prefix="tropfen-selbsttest-"); src = os.path.join(d, "neu.bin"); data = os.urandom(200_000) + "Grüße ".encode() * 9000
    with open(src, "wb") as f: f.write(data)
    ich, anna = ("Selbsttest-M1", "Selbsttest-M2", "Selbsttest-M3"), ("Anna-M1", "Anna-M2", "Anna-M3"); zeiten = []
    F.encrypt_file(src, src + ".trpf", *ich, mehr=[(*anna, None)], schutz=2, zusatz=2, fuellen=True, unterschrift=signatur.neu(), angaben={"bis": int((time.time() + 3600) * 1000), "notiz": "Hallo"})
    for i, m in enumerate((ich, anna)):
        t0 = time.time(); r = F.decrypt_file(src + ".trpf", None, m[1], m[2], master1=m[0], dst=os.path.join(d, f"aus{i}")); zeiten.append(f"{time.time() - t0:.1f}s")
        with open(r["path"], "rb") as f: assert f.read() == data
    text = "TROPFEN-KARTE 1/2 " + "ABCD-EFGH-" * 12; feld = np.array(qr.encode(text), dtype=np.uint8)
    bild = np.pad(np.kron(1 - feld, np.ones((5, 5), np.uint8)) * 200, 30, constant_values=200) + np.random.default_rng(7).integers(0, 40, dtype=np.uint8, size=[(n + 8) * 5 + 20 for n in feld.shape])
    assert text.encode() in qrlesen.finden(bild), "QR-Code nicht gelesen"
    return f"zwei Schlüsselbunde, neun Zusatz-Schichten, Unterschrift ({', '.join(zeiten)}), QR-Code vom Bild gelesen"


def _direkt_im_text():
    """„Tropfen“ über markiertem Text (main.im_text, ImText.java): mit einem Schlüsselbund aus einem Wegwerf-Ordner verschlüsseln und wieder lesen"""
    from tropfen.data import kontakte
    from tropfen_android import main
    alt = os.environ.get("TROPFEN_CONFIG"); d = tempfile.mkdtemp(prefix="tropfen-selbsttest-"); os.environ["TROPFEN_CONFIG"] = os.path.join(d, "einstellungen.json")
    try:
        ruf = lambda *a: json.loads(main.im_text("{}", *a)); leer = ruf("lage", "Hallo"); assert leer["tun"] == "nichts", leer
        kontakte.save("Selbsttest", "Anfang-Qz7!kT2#vLp9", "Mitte-Rw4$hN8%xJd3", "Ende-Mb6&yC1*sGf5", ""); r = ruf("lage", "Hallo"); assert r["tun"] == "schreiben" and r["namen"] == ["Selbsttest"], r
        t0 = time.time(); code = ruf("schreiben", "Grüße 😀", "Selbsttest")["text"]; t1 = time.time(); r = ruf("lesen", code); assert r.get("text") == "Grüße 😀", r
        return f"{len(code)} Zeichen, schreiben {t1 - t0:.1f}s, lesen {time.time() - t1:.1f}s"
    finally:
        if alt is None: os.environ.pop("TROPFEN_CONFIG", None)
        else: os.environ["TROPFEN_CONFIG"] = alt
        shutil.rmtree(d, ignore_errors=True)


def _audio_roundtrip():
    from tropfen.app.jobs import decode_job, encode_job, load_audio_message
    from tropfen.audio.ofdm import PTYPE_RAW
    from tropfen.core.codec import b32_qwertz_encode
    d = tempfile.mkdtemp(prefix="tropfen-selbsttest-")
    out = []
    for mode in ("bfsk", "ofdm"):
        p = dict(_base(), raw=f"Funk-Selbsttest {mode}", until=2, out_fmt="wav", audio_mode=mode)
        res = encode_job(p)
        wp = os.path.join(d, f"{mode}.wav")
        with open(wp, "wb") as f: f.write(res["wav"])
        kind, val = load_audio_message(wp, True, 1000, 750.0, 2500.0)
        if kind == "ofdm":
            text = b32_qwertz_encode(val["payload"]) if val["ptype"] == PTYPE_RAW else val["payload"].decode()
            dec = decode_job(dict(p, raw=text, out_fmt="text"))
        else:
            dec = decode_job(dict(p, raw=val[0][0][1], wav_cands=val[0], wav_report=val[2], out_fmt="text"))
        assert kind == mode and dec["plain"] == p["raw"], (kind, dec.get("plain"))
        out.append(f"{mode.upper()} {len(res['wav']) // 1024} KiB")
    return ", ".join(out)


def _link():
    import numpy as np
    from tropfen.audio.link import LinkEngine
    from tropfen.core.linkkeys import LinkKeys
    from tropfen.data.bundle import bundle_pruefwert
    from tropfen_android import live_sim
    fs = 24000

    def keys(m):
        return LinkKeys(m, m, m, b"\x05" * 16, bundle_pruefwert(m, m, m, b"\x05" * 16))
    chan = lambda x: np.asarray(x, dtype=np.float64) * 0.7
    A = live_sim.SimStation("A", LinkEngine(fs, keys("Android-A"), kex=True))
    B = live_sim.SimStation("B", LinkEngine(fs, keys("Android-B"), kex=True))
    A.eng.connect()
    live_sim.run(A, B, chan, chan, 150, until=lambda: A.eng.connected and B.eng.connected and A.eng.sas and B.eng.sas)
    assert A.eng.connected and B.eng.connected, "keine Verbindung"
    assert A.eng.sas == B.eng.sas and A.eng.kem_used, "Vergleichscode/ML-KEM"
    A.eng.send_text("Hallo B, hier Android \U0001F600")
    live_sim.run(A, B, chan, chan, 120, until=lambda: live_sim.kinds(B, "link_text"))
    got = [d.get("text") for d in live_sim.kinds(B, "link_text")]
    assert "Hallo B, hier Android \U0001F600" in got, got
    return f"Schlüsseltausch X25519+ML-KEM, Code {A.eng.sas}, Chat ok"


def _audio_device():
    import numpy as np
    import sounddevice as sd
    devs = sd.query_devices()
    t0 = time.time()
    sd.play(np.zeros(4800, dtype=np.float32), 48000)
    sd.wait()
    info = f"{len(devs)} Geräte, Wiedergabe {time.time() - t0:.2f} s"
    from tropfen_android import main
    if main.ACT is not None and main.ACT.hasPermission("android.permission.RECORD_AUDIO"):
        got = []
        st = sd.InputStream(samplerate=48000, channels=1, dtype="float32", blocksize=4800,
                            callback=lambda d, n, t, s: got.append(d.copy()))
        st.start(); time.sleep(1.0); st.stop(); st.close()
        assert got and got[0].shape[1] == 1 and got[0].dtype == np.float32, "keine Aufnahmedaten"
        info += f", Aufnahme {sum(len(g) for g in got)} Werte über {st.source}"
    else:
        info += ", Aufnahme übersprungen (keine Mikrofon-Berechtigung)"
    a = np.random.default_rng(1).standard_normal(48000).astype(np.float32)
    t0 = time.time(); j = sd._to_java(a); b = sd._to_np(j, len(a)); dt = time.time() - t0
    assert np.array_equal(a, b)
    return info + f", Umwandlung 48000 Werte {dt * 1000:.0f} ms"


def _gui_build():
    import tkinter
    assert hasattr(tkinter, "Tk") and tkinter.Tk.__module__.startswith("tkweb")
    import tropfen.gui.app  # noqa: F401  (lässt sie sich hier laden?)
    from tropfen.gui import help as H
    assert len(H.HELP_TEXT) > 10000
    return "tkweb + tropfen.gui importiert"


def _finger():
    """Schloss „Fingerabdruck“ mit dem echten Android Keystore – nur, wenn hier ein Finger eingerichtet ist (im Emulator: android/ci/finger.py)"""
    from tropfen.data import tresor
    from tropfen.laufwerk.kopf import wh2_neu
    if not tresor.finger_geht(): return "übersprungen (kein Finger eingerichtet oder Android vor 11)"
    d = tempfile.mkdtemp(prefix="tropfen-selbsttest-"); print("TROPFEN-FINGER: warten auf den Finger", flush=True)
    try:
        tresor.einrichten(d, finger=True, wieder=wh2_neu())
        x = tresor.verpacken(b"geheim", "bund", d); tresor.sperren(d)
        assert tresor.zustand(d) == "zu" and not tresor.oeffnen("falsch", d) and tresor.zustand(d) == "zu"
        assert tresor.oeffnen_finger(d) and tresor.auspacken(x, "bund", d) == b"geheim"
        tresor.schloss_setzen("passwort", "fuenf zufaellige Woerter am Montag 77", d); tresor.schloss_setzen("finger", None, d)
        tresor.sperren(d); assert not tresor.oeffnen_konto(d) and tresor.arten(d) == ["wiederherstellung", "passwort"]
    finally: print("TROPFEN-FINGER: fertig", flush=True)
    return "eingerichtet, gesperrt, mit dem Finger geöffnet, wieder entfernt"


def run(args=None):
    print("TROPFEN-SELFTEST: START", flush=True)
    t0 = time.time()
    _check("Bibliotheken", _libs)
    _check("Text S1/S2/S3", _text_roundtrip)
    _check("Datei 3 MiB", _file_roundtrip)
    _check("Neues aus 3.9.7", _neues_397)
    _check("Direkt im Text", _direkt_im_text)
    _check("Ton BFSK/OFDM", _audio_roundtrip)
    _check("Direktverbindung", _link)
    _check("Android-Audio", _audio_device)
    _check("Oberfläche", _gui_build)
    _check("Fingerabdruck", _finger)
    bad = [r for r in RESULTS if not r[1]]
    if bad:
        print(f"TROPFEN-SELFTEST: ERGEBNIS FEHLER ({len(bad)} von {len(RESULTS)}: "
              f"{', '.join(r[0] for r in bad)}) nach {time.time() - t0:.0f} s", flush=True)
    else:
        print(f"TROPFEN-SELFTEST: ERGEBNIS OK ({len(RESULTS)} Prüfungen, {time.time() - t0:.0f} s)", flush=True)
    return not bad
