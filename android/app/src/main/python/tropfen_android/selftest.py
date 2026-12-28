"""Selbsttest auf dem Gerät/Emulator (adb shell am start … --ez selftest true). Prüft Kern, Krypto-Bibliotheken,
   Ton-Verfahren, Direktverbindung und die Android-Audio-Anbindung; schreibt TROPFEN-SELFTEST-Zeilen ins Logcat."""
import os, sys, tempfile, time, traceback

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
    return (f"Python {sys.version.split()[0]}, numpy {numpy.__version__}, cryptography {cryptography.__version__}, "
            f"PyNaCl {getattr(nacl, '__version__', '?')}, {CRYPTO_BACKEND}, KEM={KEM_BACKEND}")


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
