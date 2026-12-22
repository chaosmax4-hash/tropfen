"""Direktverbindung (Tropfen 3.6): Verbindungsaufbau mit gleichem Schlüsselbund und per Schlüsseltausch (X25519 +
   ML-KEM-768, Vergleichscode mit Festlegung, gemeinsamer neuer Schlüsselbund), Ablehnungen, Chat in beide Richtungen,
   Datenstrom in Blöcken (Speicher und Empfangsordner, Verlust/Doppel/Umordnung, Manipulation, veränderte Quelldatei,
   Abbruch), 10 Stufen je Funk-Art, Vollduplex (auch mit eigenem Echo), Halbduplex ohne Zusammenstöße, Strecke wird
   mitten in der Datei schlecht und wieder gut, verlorene Quittung, gefälschte Rahmen, Trennen, Live-Funk-Sendungen in
   derselben Engine, LiveRunner-Threads (Halb- und Vollduplex) mit Ersatz-Soundkarte.
   Aufruf: python3 test_link36.py ..  [schnell]"""
import sys, os, time, threading, types, shutil, tempfile, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
import numpy as np
from loadmod import load
import funk_sim as fs_
import live_sim
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
QUICK = len(sys.argv) > 2 and sys.argv[2] == "schnell"
fails = 0
T0 = time.time()
FS = 24000
TMP = tempfile.mkdtemp(prefix="tropfen36l_")


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1


def keys(m1="Master-1", m2="Master-2", m3="Master-3", x=b"\x05" * 16, public=False):
    return N.LinkKeys(m1, m2, m3, x, N.bundle_pruefwert(m1, m2, m3, x), public=public)


class Chan:
    """Walkie-Talkie-FM mit Soundkarten-Taktfehler; CNR lässt sich während der Simulation ändern."""

    def __init__(self, cnr, ppm, seed, kind="walkie", echo=None):
        self.cnr, self.ppm, self.r, self.kind = cnr, ppm, np.random.default_rng(seed), kind

    def __call__(self, x):
        if self.kind == "fm": y = fs_.wfm_dataport(x, FS, self.cnr, rng=self.r)
        elif self.kind == "am": y = fs_.am_channel(x, FS, self.cnr, rng=self.r, fade_db=4.0)
        else: y = fs_.fm_channel(x, FS, self.cnr, rng=self.r)
        return fs_.soundcard(y, FS, ppm=self.ppm, rng=self.r)


def ev(st, kind):
    return [d for _t, (k, d) in st.events if k == kind]


def pair(ka, kb, **kw):
    kwa = {k[2:]: v for k, v in kw.items() if k.startswith("a_")}
    kwb = {k[2:]: v for k, v in kw.items() if k.startswith("b_")}
    common = {k: v for k, v in kw.items() if not k.startswith(("a_", "b_"))}
    return (live_sim.SimStation("A", N.LinkEngine(FS, ka, **dict(common, **kwa))),
            live_sim.SimStation("B", N.LinkEngine(FS, kb, **dict(common, **kwb))))


def connect(A, B, ab, ba, secs=120, duplex=False, sas=False):
    """Verbinden; Rückgabe: Dauer in s (simulierte Zeit)."""
    t0 = getattr(A, "clock", 0) / FS
    A.eng.connect()
    return live_sim.run(A, B, ab, ba, secs, duplex=duplex,
                        until=lambda: A.eng.connected and B.eng.connected and (not sas or (A.eng.sas and B.eng.sas)))  - t0


def quiet(A, B):
    return not (A.eng.out or A.eng.waiting or A.eng.owe_ack or B.eng.out or B.eng.waiting or B.eng.owe_ack
                or A.eng.tx or B.eng.tx or A.eng.inc or B.eng.inc)


rng = np.random.default_rng(3601)
t = time.time(); KA = keys(); KB = keys(); kdt = (time.time() - t) / 2
ok(KA.fp == KB.fp and KA.prs == KB.prs and KA.root == KB.root, f"Verbindungsschlüssel aus dem Schlüsselbund (≈ {kdt:.1f} s je Seite)")
_pw = N.bundle_pruefwert("Master-1", "Master-2", "Master-3", b"\x05" * 16)
ok(len(KA.fp) == 8 and not hasattr(KA, "k_static") and KA.fingerprint == KA.kennung
   and KA.fp != bytes.fromhex(_pw.replace("-", "")) and _pw not in (KA.fingerprint, KA.kennung),
   "(3.9.7, E2/E4) kein statischer Prüfwert mehr; Fingerabdruck = Kennung aus der langsamen Ableitung, nie der schnelle Prüfwert")
ok(N.HAS_X25519 and N.HAS_KEM, f"X25519 und ML-KEM-768 verfügbar ({N.KEX_HINT or 'hybrid'})")

# ---------------------------------------------------------------- 1. Pakete, Kopf, Parser
body = N.data_body(3, N.F_FILE, 70000, 120, 9, [(0, 2), (5, 1)], rng.bytes(720))
pk = N.link_pack(N.K_DATA, N.FL_INIT, b"abcd", 7, body, 2.5, lambda p: b"T" * 16)
u = N.link_unpack(pk)
d = N.parse_data(u["body"])
ok(u["kind"] == N.K_DATA and u["init"] and u["link_id"] == b"abcd" and u["seq"] == 7 and abs(u["rest_s"] - 2.5) < 0.11
   and d["tid"] == 3 and d["runs"] == [(0, 2), (5, 1)] and d["batch"] == 9 and d["meta_len"] == 120 and len(d["payload"]) == 720,
   "Paket packen/zerlegen (Kopf mit Richtung, Sendung, Gesamtlänge u64)")
lastlen = N.parse_data(N.data_body(1, 0, 1000, 50, 1, [(4, 1)], rng.bytes(1000 - 4 * 240)))["payload"]
ok(len(lastlen) == 40, "letztes, kürzeres Segment wird richtig gezählt")
bad = 0
for _ in range(400 if QUICK else 3000):
    blob = rng.bytes(int(rng.integers(0, 160)))
    if rng.random() < 0.5: blob = b"TL\x02" + bytes([int(rng.integers(0, 9)), int(rng.integers(0, 2))]) + blob
    try:
        N.parse_data(N.link_unpack(blob)["body"])
    except ValueError:
        pass
    except Exception:
        bad += 1
for _ in range(300 if QUICK else 2000):
    b = bytearray(body); b[int(rng.integers(0, 20))] ^= 1 << int(rng.integers(0, 8))
    try: N.parse_data(bytes(b))
    except ValueError: pass
    except Exception: bad += 1
ok(bad == 0, "Zufallsdaten und verfälschte Köpfe gegen die Paket-Parser: nur saubere Ablehnung")

# ---------------------------------------------------------------- 2. Datenstrom: Aufteilung (auch > 5 GB)
CH = N.resources.LINK_CHUNK
good = True
for content in (0, 1, CH - 1, CH, CH + 1, 5 * CH + 17, 5_368_709_120, 6 << 30):
    for ml in (2, 37, 4096):
        tot = N.Layout.total_for(ml, content)
        L = N.Layout(tot, ml)
        spans = [L.chunk_span(c) for c in range(min(L.nchunks, 50))]
        good &= L.content == content and spans[0] == (0, ml + 16) and L.chunk_span(L.nchunks - 1)[1] == tot
        good &= all(spans[i][1] == spans[i + 1][0] for i in range(len(spans) - 1))
        good &= L.chunk_at(tot - 1) == L.nchunks - 1 and L.chunk_at(ml + 15) == 0 and (L.nchunks == 1 or L.chunk_at(ml + 16) == 1)
        good &= L.nseg == -(-tot // 240) and L.nseg < 1 << 32
for tot, ml in ((10, 2), (2 + 16 + 16, 2), (5, 4097), (-1, 10)):
    try:
        N.Layout(tot, ml); good = False
    except ValueError:
        pass
ok(good, "Blockaufteilung stimmt für 0 Byte … 6 GiB (Segmentnummern passen in 32 Bit); unmögliche Längen abgelehnt")


# ---------------------------------------------------------------- 3. Datenstrom ohne Funk: Verlust, Doppel, Umordnung
def stream(data=None, path=None, recv_dir=None, loss=0.0, dup=0.0, art="datei", comp=False, flip_at=None, per=12,
           frames=6, max_rounds=10000, change_src=None):
    okm = os.urandom(192)
    sa, sb = N.LinkSession(okm, True), N.LinkSession(okm, False)
    size = len(data) if data is not None else os.path.getsize(path)
    meta = json.dumps({"art": art, "name": "x.bin", "groesse": size, "typ": "", "zlib": comp}).encode()
    out = N.OutTransfer(5, art, "x.bin", "", size, meta, sa, b"wxyz", True, data=data, path=path, comp=comp)
    flags = (N.F_FILE if art == "datei" else 0) | (N.F_COMP if comp else 0)
    fake = types.SimpleNamespace(recv_dir=recv_dir, link_id=b"wxyz")
    inn = N.InTransfer(fake, 5, out.lay.total, out.lay.meta_len, flags)
    batch, rounds, sent = 0, 0, 0
    while inn.state == N.ST_RUN and not inn.complete and rounds < max_rounds:
        rounds += 1; batch += 1
        pend = []
        for _f in range(frames):
            if not out.can_send(): break
            take = out.take(per)
            runs = N.to_runs(take)
            if len(runs) > N.RUNS_PER_FRAME:
                keep = {i for s, c in runs[:N.RUNS_PER_FRAME] for i in range(s, s + c)}
                out.retx.update(i for i in take if i not in keep); take = sorted(keep); runs = N.to_runs(take)
            if change_src is not None and rounds == 3: change_src()
            try:
                payload = b"".join(out.seg(i) for i in take)
            except ValueError as e:
                return dict(err=str(e), out=out, inn=inn)
            for i in take: out.inflight[i] = batch
            sent += len(take)
            if rng.random() < loss: continue
            pend.append(N.parse_data(N.data_body(5, flags, out.lay.total, out.lay.meta_len, batch, runs, payload)))
            if rng.random() < dup: pend.append(pend[-1])
        rng.shuffle(pend)
        for d_ in pend:
            pl = d_["payload"]
            if flip_at is not None and d_["runs"][0][0] <= flip_at < d_["runs"][0][0] + d_["runs"][0][1]:
                b_ = bytearray(pl); b_[(flip_at - d_["runs"][0][0]) * 240 + 3] ^= 4; pl = bytes(b_)
            inn.add(d_["runs"], pl, sb, b"wxyz", True)
        upto, runs, hi = inn.report()
        out.on_ack(upto, runs, inn.count, hi, None)
    return dict(out=out, inn=inn, rounds=rounds, sent=sent)


r = stream(data=rng.bytes(300_000), loss=0.25, dup=0.2)
ok(r["inn"].complete and r["inn"].mem is not None and r["inn"].meta["groesse"] == 300_000 and r["out"].remaining() == 0,
   f"300 KB im Speicher trotz 25 % Verlust, Doppeln und Umordnung ({r['rounds']} Runden, {r['sent']} Segmente für "
   f"{r['out'].n})")
data = rng.bytes(250_000)
r = stream(data=data)
ok(r["inn"].complete and bytes(r["inn"].mem) == data, "Inhalt identisch (Blöcke einzeln entschlüsselt und geprüft)")
for sz in (0, 1, CH, CH + 1):
    dd = rng.bytes(sz); r = stream(data=dd, loss=0.3)
    good = r["inn"].complete and bytes(r["inn"].mem) == dd
    if not good: break
ok(good, "Grenzfälle: leere Datei, 1 Byte, genau ein Block, ein Block + 1")
r = stream(data=rng.bytes(100_000), flip_at=200)
ok(r["inn"].state == N.ST_REJ and "entschlüssel" in r["inn"].grund, "verfälschtes Segment: Block-Prüfung schlägt an, Empfang abgelehnt")
rd = os.path.join(TMP, "empfang"); os.makedirs(rd)
big = os.path.join(TMP, "gross.bin")
with open(big, "wb") as f:
    for _ in range(12): f.write(rng.bytes(1 << 20))
r = stream(path=big, recv_dir=rd, loss=0.1, per=80, frames=40)
part = r["inn"].part
same = False
if r["inn"].complete:
    r["inn"].fh.close(); r["inn"].fh = None
    with open(part, "rb") as a, open(big, "rb") as b: same = a.read() == b.read()
ok(r["inn"].complete and part and os.path.exists(part) and same and r["inn"].mem is None and len(r["inn"].cbuf) == 0,
   f"12 MiB von der Platte in eine Teil-Datei im Empfangsordner (10 % Verlust, {r['rounds']} Runden), identisch")
ok(len(r["out"].cache) <= N.CACHE_CHUNKS and len(r["out"].inflight) == 0, "Sender hält nur wenige Blöcke im Speicher")
os.remove(part)
chg = os.path.join(TMP, "aendert.bin")
with open(chg, "wb") as f: f.write(rng.bytes(400_000))


def touch():
    with open(chg, "ab") as f: f.write(b"!")
    os.utime(chg, ns=(time.time_ns(), time.time_ns() + 10_000_000))


r = stream(path=chg, recv_dir=rd, change_src=touch, per=10, frames=4)
ok("verändert" in r.get("err", ""), "Quelldatei ändert sich während des Sendens: sauberer Abbruch (keine Nonce doppelt)")
r["inn"].cleanup()
ok(not [f for f in os.listdir(rd) if f.endswith(".part")], "abgebrochene Teil-Datei wird gelöscht")
fake = types.SimpleNamespace(recv_dir=rd, link_id=b"wxyz")
huge = N.InTransfer(fake, 9, N.Layout.total_for(30, 200 << 30), 30, N.F_FILE)
ok(huge.state == N.ST_REJ and "Speicherplatz" in huge.grund, f"zu wenig Platz für 200 GiB: abgelehnt ({huge.grund[:60]}…)")
mem = N.InTransfer(types.SimpleNamespace(recv_dir=None, link_id=b"wxyz"), 9, N.Layout.total_for(30, 100 << 20), 30, N.F_FILE)
ok(mem.state == N.ST_REJ, "ohne Empfangsordner höchstens 64 MiB im Speicher")
lay5 = N.Layout(N.Layout.total_for(60, 5 << 30), 60)
ok(lay5.nseg == -(-lay5.total // 240) and lay5.content == 5 << 30, "5 GiB: Aufteilung in Segmente und Blöcke")

# ---------------------------------------------------------------- 4. Aufbau (gleicher Schlüsselbund), Chat, Datei, Halbduplex
A, B = pair(KA, KB)
ab, ba = Chan(30, 80, 1), Chan(30, -80, 2)
T = connect(A, B, ab, ba)
ok(A.eng.connected and B.eng.connected and A.eng.modus == "psk" and T < 32 and N.link_mode_kbps(A.eng.tx_mode) >= 6,
   f"verbunden nach {T:.0f} s (gleicher Schlüsselbund, X25519 dazu): A sendet mit {N.link_mode_text(A.eng.tx_mode)}, "
   f"B mit {N.link_mode_text(B.eng.tx_mode)}")
data = rng.bytes(40000 if QUICK else 120000)
A.eng.send_file("Bild 1.jpg", data, "Bild: JPEG")
A.eng.send_text("Hallo B – Grüße 😀")
B.eng.send_text("Hallo A, hier B.")
t1 = A.clock / FS
live_sim.run(A, B, ab, ba, 400, until=lambda: ev(B, "link_datei") and ev(A, "link_text") and len(ev(A, "link_gesendet")) >= 2)
files = ev(B, "link_datei")
ok(bool(files) and files[0]["data"] == data and files[0]["name"] == "Bild 1.jpg" and files[0]["typ"] == "Bild: JPEG",
   f"Datei ({len(data) // 1000} KB) kommt vollständig und geprüft an ({A.clock / FS - t1:.0f} s)")
ok([x["text"] for x in ev(B, "link_text")] == ["Hallo B – Grüße 😀"] and [x["text"] for x in ev(A, "link_text")] == ["Hallo A, hier B."],
   "Chat in beide Richtungen (gleichzeitig angestoßen)")
over = [(round(ta, 1), round(tb, 1)) for ta, wa, da in A.sent for tb, wb, db in B.sent if ta < tb + db and tb < ta + da]
ok(not over, f"Halbduplex: keine Zusammenstöße – beide Seiten wechseln sich ab {over}")
ok(sorted(x["art"] for x in ev(A, "link_gesendet")) == ["datei", "text"], "der Absender erfährt die Zustellung von Datei und Text")
ok(not ev(A, "fehler") and not ev(B, "fehler"), "keine Fehlermeldungen")

# ---------------------------------------------------------------- 5. Strecke wird mitten in der Datei schlecht, dann wieder gut
data2 = rng.bytes(60000 if QUICK else 150000)
A.events.clear(); B.events.clear()
A.eng.send_file("gross.bin", data2)
live_sim.run(A, B, ab, ba, 35)
kb_good = N.link_mode_kbps(A.eng.tx_mode)
A.eng.send_text("Zwischendurch: alles klar?")        # Chat während der Datei läuft
ab.cnr = 13
live_sim.run(A, B, ab, ba, 75, until=lambda: ev(B, "link_datei"))
kb_bad = N.link_mode_kbps(A.eng.tx_mode)
ab.cnr = 32
live_sim.run(A, B, ab, ba, 500, until=lambda: ev(B, "link_datei") and ev(A, "link_gesendet"))
kb_after = N.link_mode_kbps(A.eng.tx_mode)
files = ev(B, "link_datei")
ok(bool(files) and files[0]["data"] == data2, "Datei trotz Einbruch der Strecke vollständig")
t_txt = [t for t, (k, d) in B.events if k == "link_text" and d["text"].startswith("Zwischendurch")]
t_file = [t for t, (k, d) in B.events if k == "link_datei"]
ok(t_txt and t_file and t_txt[0] < t_file[0] - 10,
   f"Chat-Text während der Datei kommt sofort an, nicht erst danach ({t_txt[0] if t_txt else 0:.0f} s vs. Datei "
   f"{t_file[0] if t_file else 0:.0f} s)")
ok(kb_bad < kb_good * 0.6 and kb_after > kb_bad * 1.8,
   f"Tempo passt sich mitten in der Datei an: {kb_good:.1f} → {kb_bad:.1f} → {kb_after:.1f} kbit/s "
   f"({len(ev(A, 'link_tempo'))} Wechsel)")

# ---------------------------------------------------------------- 6. Quittung geht verloren
live_sim.run(A, B, ab, ba, 60, until=lambda: quiet(A, B))
A.events.clear(); B.events.clear()
data3 = rng.bytes(15000)
A.eng.send_file("klein.bin", data3)
live_sim.run(A, B, ab, ba, 200, until=lambda: any(x["name"] == "klein.bin" for x in ev(A, "link_gesendet")),
             drop=lambda name, nr, what: name == "B" and nr == 1)              # B's erste Sendung (die Quittung) fehlt
ok(ev(B, "link_datei") and ev(B, "link_datei")[0]["data"] == data3 and ev(A, "link_gesendet"),
   "verlorene Quittung: der Absender wiederholt, die Gegenstelle quittiert erneut")
ok(len(ev(B, "link_datei")) == 1, "keine doppelte Zustellung")

# ---------------------------------------------------------------- 7. gefälschte und zurückgespielte Rahmen
fake = N.link_pack(N.K_DATA, N.FL_INIT, A.eng.link_id, 999, N.data_body(77, 0, 300, 40, 1, [(0, 1)], b"X" * 240), 0.0,
                   lambda p: b"\0" * 16)
B.events.clear()
B.eng._handle({"ptype": N.PTYPE_LINK, "payload": fake, "pid": 0, "b": 2, "ri": 0, "t_start": 0.0, "t_end": 0.0, "hdr": {}})
ok(77 not in B.eng.inc and any(k == "fehler" and "falscher Prüfsumme" in str(d.get("error")) for k, d in B.eng.events),
   "Rahmen ohne gültigen Schlüssel-Tag wird verworfen")
own = N.link_pack(N.K_ACK, 0, B.eng.link_id, 5, N._js({"acks": []}), 0.0, B.eng.sess.tag)     # B's eigener Rahmen
refl = N.link_pack(N.K_ACK, N.FL_INIT, B.eng.link_id, 5, N._js({"acks": []}), 0.0, B.eng.sess.tag)  # mit A-Flag
B.eng.events.clear()
for p_ in (own, refl):
    B.eng._handle({"ptype": N.PTYPE_LINK, "payload": p_, "pid": 0, "b": 2, "ri": 0, "t_start": 0.0, "t_end": 0.0, "hdr": {}})
ok(not [e for e in B.eng.events if e[0] == "link_gesendet"] and B.eng.connected
   and sum(1 for k, d in B.eng.events if k == "fehler") == 1,
   "eigenes Echo still ignoriert; zurückgespielter Rahmen scheitert am Richtungs-Schlüssel")
old = b"TL\x01\x04" + bytes(40)
B.eng.events.clear()
B.eng._handle({"ptype": N.PTYPE_LINK, "payload": old, "pid": 0, "b": 2, "ri": 0, "t_start": 0.0, "t_end": 0.0, "hdr": {}})
ok(any("Tropfen 3.5" in str(d.get("error")) for k, d in B.eng.events if k == "fehler"), "Rahmen von Tropfen 3.5: klarer Hinweis")

# ---------------------------------------------------------------- 8. Trennen
A.eng.disconnect()
live_sim.run(A, B, ab, ba, 15, until=lambda: B.eng.state == "getrennt")
ok(A.eng.state == "getrennt" and B.eng.state == "getrennt", "Trennen: beide Seiten getrennt")

# ---------------------------------------------------------------- 9. fremder Schlüsselbund ohne Tausch: Ablehnung
C, D = pair(keys(m2="ANDERER"), keys())
C.eng.connect()
live_sim.run(C, D, Chan(30, 0, 5), Chan(30, 0, 6), 90, until=lambda: C.eng.state == "getrennt" and D.eng.state == "getrennt")
cmsg = " ".join(d["text"] for d in ev(C, "link")); dmsg = " ".join(d["text"] for d in ev(D, "link"))
ok(C.eng.state == "getrennt" and D.eng.state == "getrennt" and not D.eng.connected
   and "ANDEREN Schlüsselbund" in cmsg and "ANDEREN Schlüsselbund" in dmsg and "Abgelehnt" in dmsg
   and C.eng.keys.fingerprint in cmsg and D.eng.keys.fingerprint in dmsg and "Schlüsseltausch" in cmsg
   and "Hier ist „Schlüssel beim Verbinden tauschen“ aus" in cmsg and "Dort ist „Schlüssel beim Verbinden tauschen“ aus" in dmsg
   and D.eng.keys.kennung not in cmsg and C.eng.keys.kennung not in dmsg,
   "fremder Schlüsselbund, Tausch aus: beide Seiten getrennt mit Grund + eigenem Fingerabdruck – keine Kennung mehr über die Luft")
C, D = pair(keys(m2="ANDERER"), keys(), a_kex=True)
C.eng.connect()
live_sim.run(C, D, Chan(30, 0, 5), Chan(30, 0, 6), 150, until=lambda: C.eng.state == "getrennt")
cmsg = " ".join(d["text"] for d in ev(C, "link"))
ok(C.eng.state == "getrennt" and "Dort ist „Schlüssel beim Verbinden tauschen“ aus" in cmsg and "jetzt mit Schlüsseltausch" in cmsg,
   "Tausch nur auf einer Seite erlaubt: erst CPace (passt nicht), dann Tausch-Ruf – Ablehnung sagt, wo er aus ist")

# ---------------------------------------------------------------- 10. Schlüsseltausch: Vergleichscode, neuer Schlüsselbund
E, F = pair(keys(m1="nur-A", m2="nur-A"), keys(m1="nur-B", m2="nur-B"), kex=True, a_stufen="walkie")
ab, ba = Chan(30, 60, 21), Chan(30, -60, 22)
T = connect(E, F, ab, ba, 240, sas=True)
ok(E.eng.connected and F.eng.connected and E.eng.modus == F.eng.modus == "kex" and E.eng.kem_used and F.eng.kem_used
   and any("jetzt mit Schlüsseltausch" in d["text"] for d in ev(E, "link")),
   f"verbunden ohne gemeinsamen Schlüsselbund nach {T:.0f} s (erst CPace, passt nicht -> Tausch X25519 + ML-KEM-768)")
ok(E.eng.sas and E.eng.sas == F.eng.sas and len(E.eng.sas) == 7 and E.eng.sas[3] == " ",
   f"beide zeigen denselben Vergleichscode „{E.eng.sas}“")
bA, bB = ev(E, "link_sas"), ev(F, "link_sas")
ok(bA and bB and bA[0]["bund"] == bB[0]["bund"] and len(set(bA[0]["bund"])) == 4
   and all(len(x.replace("-", "")) in (30, 45) for x in bA[0]["bund"]),
   f"gemeinsamer neuer Schlüsselbund (S1/S2 30 Zeichen, S3/Zusatz 45): {bA[0]['bund'][0][:11]}…")
ok(E.eng.sess_stufen == F.eng.sess_stufen == "walkie", "Funk-Art der rufenden Seite gilt für beide (walkie)")
dd = rng.bytes(20000)
E.eng.send_file("tausch.bin", dd); F.eng.send_text("Code stimmt: " + F.eng.sas)
live_sim.run(E, F, ab, ba, 300, until=lambda: ev(F, "link_datei") and ev(E, "link_text"))
ok(ev(F, "link_datei") and ev(F, "link_datei")[0]["data"] == dd and ev(E, "link_text"), "Datei und Chat über die getauschten Schlüssel")
lad = set(N.FUNK_LEITERN["walkie"])
modes = [(d["senden"]["pid"], d["senden"]["b"], d["senden"]["ri"]) for d in ev(E, "link_tempo") + ev(F, "link_tempo")]
modes += [(s.eng.tx_mode["pid"], s.eng.tx_mode["b"], s.eng.tx_mode["ri"]) for s in (E, F)]
ok(all(m in lad for m in modes if m != (0, 2, 0)), f"nur Stufen aus der Walkie-Leiter benutzt: {sorted(set(modes))}")
m1, m2_, m3, x3 = bA[0]["bund"]
KE2, KF2 = keys(m1, m2_, m3, N.parse_extra(x3)), keys(m1, m2_, m3, N.parse_extra(x3))
E.eng.disconnect(); live_sim.run(E, F, ab, ba, 15, until=lambda: F.eng.state == "getrennt")
E.eng.set_keys(KE2); F.eng.set_keys(KF2); E.events.clear(); F.events.clear()
T = connect(E, F, ab, ba, 100)
ok(E.eng.connected and E.eng.modus == "psk" and F.eng.modus == "psk" and not ev(E, "link_sas"),
   f"nächste Verbindung mit dem gemerkten Schlüsselbund: gleich „gleicher Schlüsselbund“, kein Code ({T:.0f} s)")
E.eng.disconnect(); live_sim.run(E, F, ab, ba, 15, until=lambda: F.eng.state == "getrennt")

# Festlegung: B (F) ändert seine Zufallszahl nachträglich -> A (E) muss trennen
G, H = pair(keys(m2="g"), keys(m2="h"), kex=True)
G.eng.connect()
patched = {"done": False}
orig_send_accept = H.eng._send_accept


def evil_accept(t):
    orig_send_accept(t)
    H.eng.nb = os.urandom(16); patched["done"] = True          # deckt später eine ANDERE Zahl auf als festgelegt
H.eng._send_accept = evil_accept
live_sim.run(G, H, Chan(30, 0, 31), Chan(30, 0, 32), 150, until=lambda: G.eng.state == "getrennt" or G.eng.sas)
ok(patched["done"] and G.eng.state == "getrennt" and G.eng.sas is None
   and any("Festlegung" in d["text"] for d in ev(G, "link")),
   "Zufallszahl passt nicht zur Festlegung (Angriff in der Mitte): Verbindung wird getrennt, kein Code")

# öffentlicher Standard-Schlüsselbund + Tausch erlaubt -> trotzdem Tausch
P_, Q_ = pair(keys(public=True), keys(public=True), kex=True)
T = connect(P_, Q_, Chan(30, 0, 41), Chan(30, 0, 42), 150)
ok(P_.eng.connected and P_.eng.modus == "kex" and Q_.eng.modus == "kex",
   "beide mit Standard-Schlüsseln (öffentlich) und Tausch erlaubt: es wird getauscht statt der öffentlichen Schlüssel")
P_.eng.disconnect()
P_, Q_ = pair(keys(public=True), keys(public=True))
connect(P_, Q_, Chan(30, 0, 43), Chan(30, 0, 44), 100)
ok(P_.eng.connected and P_.eng.modus == "psk" and "Standard-Schlüssel" in " ".join(d["text"] for d in ev(P_, "link")),
   "Standard-Schlüssel ohne Tausch: verbindet wie 3.5, mit deutlicher Warnung")
P_.eng.disconnect()

# ---------------------------------------------------------------- 11. Funk-Arten: 10 Stufen
for art, kind, cnr in (("fm", "fm", 40), ("am", "am", 30)):
    S1_, S2_ = pair(KA, KB, a_stufen=art)
    c1, c2 = Chan(cnr, 30, 51, kind), Chan(cnr, -30, 52, kind)
    T = connect(S1_, S2_, c1, c2, 100)
    S1_.eng.send_file("f.bin", rng.bytes(30000)); S2_.eng.send_file("g.bin", rng.bytes(15000))
    live_sim.run(S1_, S2_, c1, c2, 400, until=lambda: ev(S2_, "link_datei") and ev(S1_, "link_datei"))
    used = {(s.eng.tx_mode["pid"], s.eng.tx_mode["b"], s.eng.tx_mode["ri"]) for s in (S1_, S2_)}
    used |= {(d["senden"]["pid"], d["senden"]["b"], d["senden"]["ri"]) for s in (S1_, S2_) for d in ev(s, "link_tempo")}
    lad = set(N.FUNK_LEITERN[art])
    ok(S1_.eng.connected and ev(S2_, "link_datei") and ev(S1_, "link_datei") and all(m in lad or m == (0, 2, 0) for m in used)
       and (art != "fm" or any(m[0] == 2 for m in used)),
       f"Funk-Art {art}: Dateien in beide Richtungen, nur Stufen der Leiter ({sorted(used)}), "
       f"Stufe {S1_.eng.status()['stufe']} von 10")
    S1_.eng.disconnect()
lad = N.FUNK_LEITERN["fm"]
mm = {"pid": 2, "b": 4, "ri": 0, "spitze": "leistung", "level_db": 0.0}
dn = [N.link_step_down(mm, k, "fm") for k in (1, 2, 4, 9)]
ok([(x["pid"], x["b"], x["ri"]) for x in dn] == [lad[3], lad[2], lad[0], lad[0]],
   "langsamer schalten entlang der Leiter (auch über den Bandwechsel P2 → P0)")

# ---------------------------------------------------------------- 12. Vollduplex
A, B = pair(KA, KB, duplex=True)
ab, ba = Chan(30, 80, 61), Chan(30, -80, 62)
T = connect(A, B, ab, ba, 100, duplex=True)
ok(A.eng.duplex and B.eng.duplex, f"Vollduplex auf beiden Seiten vereinbart ({T:.0f} s)")
size = 30000 if QUICK else 60000
da, db = rng.bytes(size), rng.bytes(size)
A.eng.send_file("a.bin", da); B.eng.send_file("b.bin", db)
t1 = A.clock / FS
live_sim.run(A, B, ab, ba, 600, duplex=True, until=lambda: ev(B, "link_datei") and ev(A, "link_datei")
             and ev(A, "link_gesendet") and ev(B, "link_gesendet"))
dt_full = A.clock / FS - t1
over = sum(1 for ta, wa, da_ in A.sent for tb, wb, db_ in B.sent if ta < tb + db_ and tb < ta + da_)
ok(ev(B, "link_datei") and ev(B, "link_datei")[0]["data"] == da and ev(A, "link_datei") and ev(A, "link_datei")[0]["data"] == db,
   f"Vollduplex: beide Dateien gleichzeitig unterwegs und vollständig ({dt_full:.0f} s, {over} überlappende Sendungen)")
A2, B2 = pair(KA, KB, a_duplex=True)
connect(A2, B2, Chan(30, 80, 63), Chan(30, -80, 64), 100)
ok(A2.eng.connected and not A2.eng.duplex and not B2.eng.duplex, "nur eine Seite will Vollduplex: es bleibt beim Halbduplex")
A2.eng.send_file("a.bin", da); B2.eng.send_file("b.bin", db)
t1 = A2.clock / FS
live_sim.run(A2, B2, Chan(30, 80, 65), Chan(30, -80, 66), 900, until=lambda: ev(B2, "link_datei") and ev(A2, "link_datei")
             and ev(A2, "link_gesendet") and ev(B2, "link_gesendet"))
dt_half = A2.clock / FS - t1
ok(ev(B2, "link_datei") and ev(A2, "link_datei") and dt_full < dt_half * 0.7,
   f"Vollduplex ist schneller: {dt_full:.0f} s statt {dt_half:.0f} s für beide Richtungen")


class EchoChan(Chan):
    """Vollduplex über einen Weg, auf dem man sich selbst mithört (z. B. Lautsprecher und Mikrofon im selben Raum)."""
    station = None

    def __call__(self, x):
        y = super().__call__(x)
        if self.station is not None: self.station.incoming.append((self.station.eng.rx.total, 0.15 * y))
        return y


A, B = pair(KA, KB, duplex=True)
e1, e2 = EchoChan(32, 40, 71), EchoChan(32, -40, 72)
e1.station, e2.station = A, B
connect(A, B, e1, e2, 100, duplex=True)
A.eng.send_text("Echo-Test"); B.eng.send_text("zurück")
live_sim.run(A, B, e1, e2, 200, duplex=True, until=lambda: ev(B, "link_text") and ev(A, "link_text"))
ok(ev(B, "link_text") and ev(A, "link_text") and not [d for d in ev(A, "fehler") + ev(B, "fehler") if "Prüfsumme" in str(d)],
   "eigenes Echo im Vollduplex: wird still ignoriert, Chat kommt an")
A.eng.disconnect()

# ---------------------------------------------------------------- 12b. Schlüsseltausch + Vollduplex + FM; Tausch ohne ML-KEM
G, H = pair(keys(m3="g3"), keys(m3="h3"), kex=True, duplex=True, a_stufen="fm")
c1, c2 = Chan(38, 20, 101, "fm"), Chan(38, -20, 102, "fm")
T = connect(G, H, c1, c2, 150, duplex=True, sas=True)
dg, dh = rng.bytes(25000), rng.bytes(25000)
G.eng.send_file("g.bin", dg); H.eng.send_file("h.bin", dh)
live_sim.run(G, H, c1, c2, 400, duplex=True, until=lambda: ev(H, "link_datei") and ev(G, "link_datei"))
ok(G.eng.modus == "kex" and G.eng.duplex and H.eng.duplex and G.eng.sas == H.eng.sas and G.eng.sess_stufen == "fm"
   and ev(H, "link_datei") and ev(H, "link_datei")[0]["data"] == dg and ev(G, "link_datei")[0]["data"] == dh,
   f"Schlüsseltausch + Vollduplex + FM-Stufen zusammen: verbunden nach {T:.0f} s, Dateien in beide Richtungen")
G.eng.disconnect()
import tropfen.audio.link as _lm
G, H = pair(keys(m3="g4"), keys(m3="h4"), kex=True)
_g_connect = G.eng.connect


def _ruf_ohne_kem():                                  # A hat kein ML-KEM (alte „cryptography“) – auch beim 2. Ruf
    _lm.HAS_KEM = False                               # (E2: erst CPace, dann der Tausch-Ruf)
    try: _g_connect()
    finally: _lm.HAS_KEM = True
G.eng.connect = _ruf_ohne_kem
G.eng.connect()
live_sim.run(G, H, Chan(30, 0, 103), Chan(30, 0, 104), 150, until=lambda: G.eng.sas and H.eng.sas)
ok(G.eng.connected and G.eng.sas == H.eng.sas and not G.eng.kem_used and not H.eng.kem_used
   and "ohne Post-Quanten-Schutz" in " ".join(d["text"] for d in ev(G, "link")),
   "eine Seite ohne ML-KEM: Tausch nur mit X25519, gleicher Code, ehrlicher Hinweis")
G.eng.disconnect()

# ---------------------------------------------------------------- 13. Empfangsordner, Abbruch, Trennen mitten in der Datei
rd2 = os.path.join(TMP, "ordner"); os.makedirs(rd2)
A, B = pair(KA, KB, b_recv_dir=rd2)
ab, ba = Chan(30, 20, 81), Chan(30, -20, 82)
connect(A, B, ab, ba)
fpath = os.path.join(TMP, "Bericht 2026.pdf")
with open(fpath, "wb") as f: f.write(b"%PDF-1.7\n" + rng.bytes(50000))
A.eng.send_file("Bericht 2026.pdf", path=fpath, typ="PDF")
live_sim.run(A, B, ab, ba, 300, until=lambda: ev(B, "link_datei"))
got = ev(B, "link_datei")
ok(got and "path" in got[0] and os.path.basename(got[0]["path"]) == "Bericht 2026.pdf"
   and open(got[0]["path"], "rb").read() == open(fpath, "rb").read() and not [f for f in os.listdir(rd2) if f.endswith(".part")],
   "Datei von der Platte direkt in den Empfangsordner (Originalname, keine Teil-Datei übrig)")
A.eng.send_file("Bericht 2026.pdf", path=fpath)
live_sim.run(A, B, ab, ba, 300, until=lambda: len(ev(B, "link_datei")) >= 2)
ok(len(ev(B, "link_datei")) == 2 and os.path.basename(ev(B, "link_datei")[1]["path"]) == "Bericht 2026 (2).pdf",
   "gleicher Name noch einmal: „Bericht 2026 (2).pdf“ statt überschreiben")
bigp = os.path.join(TMP, "lang.bin")
with open(bigp, "wb") as f: f.write(rng.bytes(400_000))
tid = A.eng.send_file("lang.bin", path=bigp)
live_sim.run(A, B, ab, ba, 60, until=lambda: any(f.endswith(".part") for f in os.listdir(rd2)))
had_part = any(f.endswith(".part") for f in os.listdir(rd2))
A.eng.cancel(tid)
live_sim.run(A, B, ab, ba, 120, until=lambda: any("abgebrochen" in str(d.get("error")) for d in ev(B, "fehler")))
ok(had_part and any("vom Absender abgebrochen" in str(d.get("error")) for d in ev(B, "fehler"))
   and not [f for f in os.listdir(rd2) if f.endswith(".part")], "Absender bricht ab: Gegenstelle erfährt es, Teil-Datei gelöscht")
tid = A.eng.send_file("lang.bin", path=bigp)
live_sim.run(A, B, ab, ba, 60, until=lambda: any(f.endswith(".part") for f in os.listdir(rd2)))
A.eng.disconnect()
live_sim.run(A, B, ab, ba, 20, until=lambda: B.eng.state == "getrennt")
ok(B.eng.state == "getrennt" and not [f for f in os.listdir(rd2) if f.endswith(".part")]
   and any("unvollständig" in d["text"] for d in ev(B, "link")), "Trennen mitten in der Datei: Teil-Datei gelöscht, klare Meldung")

# ---------------------------------------------------------------- 14. niemand antwortet; Senden ohne Verbindung
E, F = pair(keys(), keys(), b_accept=False)
E.eng.connect()
live_sim.run(E, F, Chan(30, 0, 7), Chan(30, 0, 8), 150, until=lambda: E.eng.state == "getrennt")
ok(E.eng.state == "getrennt" and E.eng.connect_tries == 0 and any("antwortet nicht" in d["text"] for d in ev(E, "link")),
   "keine Gegenstelle: drei Rufe, dann klare Meldung")
e = None
try:
    E.eng.send_text("x")
except ValueError as ex:
    e = ex
ok(e is not None and "Nicht verbunden" in str(e), "Senden ohne Verbindung: klare Meldung")

# ---------------------------------------------------------------- 15. Live-Funk in derselben Engine
A, B = pair(KA, KB)
B.eng.auto_reply = True
payload = rng.bytes(3000)
A.eng.start_sender(N.LiveSender(A.eng, payload, N.ITYPE_RAW, mode=(0, 4, 2, "leistung"), probe=True))
live_sim.run(A, B, Chan(30, 0, 91), Chan(30, 0, 92), 200, until=lambda: A.eng.sender.finished)
sess = ev(B, "sitzung")
ok(A.eng.sender.state == "fertig" and sess and sess[0]["payload"] == payload and B.eng.state == "frei",
   "Live-Funk-Sendung (Auto-Rate, Bestätigung) zwischen zwei Direktverbindungs-Engines: kommt an, „OK“ zurück")

# ---------------------------------------------------------------- 16. echte LiveRunner-Threads mit Ersatz-Soundkarte


class Air:
    def __init__(self, duplex=False):
        self.t = 0; self.cbs = {}; self.inc = {"A": [], "B": []}; self.lock = threading.Lock(); self.run = True
        self.chan = {"A": Chan(28, 50, 11), "B": Chan(28, -50, 12)}
        self.rng = np.random.default_rng(13); self.processed = {}; self.tx_active = {"A": False, "B": False}
        self.delivered = {"A": 0, "B": 0}; self.duplex = duplex; self.overlap = 0
        self.blocked = {"A": False, "B": False}     # Halbduplex: der Empfangs-Thread selbst sendet (und wartet)
        self.play_end = {"A": 0, "B": 0}
        self.th = threading.Thread(target=self._loop, daemon=True); self.th.start()

    def attach(self, name, eng):
        orig = eng.step

        def step():
            r = orig(); self.processed[name] = eng.rx.total; return r
        eng.step = step

    def _ready(self, name):
        # sendet der Empfangs-Thread selbst (Halbduplex), läuft die Zeit bis zum Ende seiner Sendung ohne ihn weiter –
        # danach wartet die Luft wieder, bis er alles verarbeitet hat (Gleichschritt, keine Zeitsprünge)
        return (self.blocked[name] and self.t < self.play_end[name]) or self.processed.get(name, -1) >= self.delivered[name]

    def _loop(self):
        n = int(0.1 * FS)
        while self.run:
            limit = time.time() + 10
            while self.run and time.time() < limit and not all(self._ready(nm) for nm in list(self.cbs)):
                time.sleep(0.0005)
            with self.lock:
                if all(self.tx_active.values()): self.overlap += 1
                for name, cb in list(self.cbs.items()):
                    blk = self.rng.normal(0, 3e-4, n)
                    for st, y in self.inc[name]:
                        a, b = max(st, self.t), min(st + len(y), self.t + n)
                        if a < b: blk[a - self.t:b - self.t] += y[a - st:b - st]
                    self.inc[name] = [(st, y) for st, y in self.inc[name] if st + len(y) > self.t + n]
                    cb(blk.astype(np.float32)[:, None], n, None, None)
                    self.delivered[name] += n
                self.t += n
            time.sleep(0.0005)

    def play(self, src, sig):
        self.tx_active[src] = True
        self.blocked[src] = threading.current_thread().name == "Tropfen-Live"
        try:
            y = self.chan[src](np.asarray(sig, dtype=np.float64)); y[:int(0.15 * FS)] = 0
            with self.lock:
                other = "B" if src == "A" else "A"; self.inc[other].append((self.t, y)); end = self.t + len(sig)
                self.play_end[src] = end
            while self.run and self.t < end: time.sleep(0.0005)
        finally:
            self.tx_active[src] = False; self.blocked[src] = False


class FakeSD:
    def __init__(self, air, name):
        self.air, self.name, self.pending = air, name, None

    def InputStream(self, samplerate, channels, device, dtype, blocksize, callback):
        sd = self

        class St:
            def start(self_): sd.air.cbs[sd.name] = callback

            def stop(self_): sd.air.cbs.pop(sd.name, None)

            def close(self_): pass
        return St()

    def play(self, data, fs, device=None):
        self.pending = data

    def wait(self):
        d, self.pending = self.pending, None
        if d is not None: self.air.play(self.name, d)


sys.modules.setdefault("sounddevice", types.ModuleType("sounddevice"))
for dup in (False, True):
    air = Air(duplex=dup)
    runners = {}
    for name, k in (("A", KA), ("B", KB)):
        eng = N.LinkEngine(FS, k, duplex=dup)
        r = N.LiveRunner(eng, pre_s=0.0, post_s=0.0); r.sd = FakeSD(air, name); runners[name] = r
        air.attach(name, eng); r.start()
    runners["A"].call(lambda eng: eng.connect())
    d4a, d4b = rng.bytes(12000), rng.bytes(12000)
    got = {"A": [], "B": []}
    t_end = time.time() + 400
    sent = False
    while time.time() < t_end and not (got["A"] and got["B"]):
        time.sleep(0.2)
        if not sent and runners["A"].eng.connected and runners["B"].eng.connected:
            runners["A"].call(lambda eng: eng.send_file("x.bin", d4a)); runners["B"].call(lambda eng: eng.send_file("y.bin", d4b))
            sent = True
        for nm in ("A", "B"):
            while not runners[nm].events.empty():
                k_, dd_ = runners[nm].events.get()
                if k_ == "link_datei": got[nm].append(dd_)
    for r in runners.values(): r.stop()
    air.run = False
    ok(got["B"] and got["B"][0]["data"] == d4a and got["A"] and got["A"][0]["data"] == d4b
       and runners["A"].eng.duplex == dup and (not dup or air.overlap > 20),
       f"LiveRunner-Threads ({'Vollduplex: eigener Sende-Thread, ' + str(air.overlap) + ' Blöcke beide gleichzeitig' if dup else 'Halbduplex'}"
       f", Ersatz-Soundkarte ±50 ppm): verbinden + Dateien in beide Richtungen ({air.t / FS:.0f} s Funkzeit)")
del sys.modules["sounddevice"]

# (3.9.7) Inhalte immer S1 → S2 → S3: eine alte Gegenstelle (ohne „schichten“) wird abgelehnt – in beiden Richtungen
LM = sys.modules[N.LinkEngine.__module__]
OA, OB = pair(keys(), keys())
_echt_js = LM._js
def _alter_ruf():
    LM._js = lambda d: _echt_js({k: v for k, v in d.items() if k != "schichten"})
    try: OA.eng.connect()
    finally: LM._js = _echt_js
_alter_ruf()
live_sim.run(OA, OB, Chan(30, 0, 61), Chan(30, 0, 62), 120, until=lambda: OA.eng.state == "getrennt")
ok(not OB.eng.connected and OA.eng.state == "getrennt"
   and any("alten Tropfen-Version" in d["text"] for d in ev(OB, "link"))
   and any("neuere Verschlüsselung" in d["text"] for d in ev(OA, "link")),
   "alte Version ruft (ohne echtes S1): wird abgelehnt, beide Seiten sagen warum")
NA, NB = pair(keys(), keys())
_echt_accept, _echt_meta = NB.eng._send_accept, LM._with_meta
def _alte_annahme(t):
    LM._with_meta = lambda m: _echt_meta({k: v for k, v in m.items() if k != "schichten"})
    try: _echt_accept(t)
    finally: LM._with_meta = _echt_meta
NB.eng._send_accept = _alte_annahme
NA.eng.connect()
live_sim.run(NA, NB, Chan(30, 0, 63), Chan(30, 0, 64), 120, until=lambda: NA.eng.state == "getrennt")
ok(not NA.eng.connected and any("alte Tropfen-Version" in d["text"] for d in ev(NA, "link")),
   "alte Version nimmt an (ohne echtes S1): die rufende Seite trennt mit klarer Meldung")

shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{'ALLE TESTS BESTANDEN' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
