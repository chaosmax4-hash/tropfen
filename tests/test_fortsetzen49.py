"""Punkt 49: Übertragungen über die Direktverbindung lassen sich immer fortsetzen – Teile bleiben auf der Platte (auch nach
Trennung oder Neustart), beim nächsten Senden derselben Datei geht es an der Stelle weiter; abgebrochene ausgehende
Dateien sendet Tropfen nach dem Wiederverbinden automatisch weiter."""
import json, os, random, sys, tempfile, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try: import nacl.bindings  # noqa: F401
except ImportError: sys.path.insert(1, os.path.join(ROOT, "tests", "stubs_nacl"))
from tropfen.audio import link as L
from tropfen.core.linkkeys import LinkSession
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails += 1
rnd = random.Random(49)
TMP = tempfile.mkdtemp(); rd = os.path.join(TMP, "empfang"); os.makedirs(rd)
src = os.path.join(TMP, "film.mkv")
with open(src, "wb") as f:
    for _ in range(10): f.write(rnd.randbytes(1 << 20))
size = os.path.getsize(src)


def run(path, tid, link_id, stop_after=None, loss=0.0):
    okm = os.urandom(192); sa, sb = LinkSession(okm, True), LinkSession(okm, False)
    meta = json.dumps({"art": "datei", "name": "film.mkv", "groesse": size, "typ": "", "zlib": False,
                       "fid": L.file_fid("film.mkv", size, path=path)}).encode()
    out = L.OutTransfer(tid, "datei", "film.mkv", "", size, meta, sa, link_id, True, path=path)
    inn = L.InTransfer(types.SimpleNamespace(recv_dir=rd, link_id=link_id), tid, out.lay.total, out.lay.meta_len, L.F_FILE)
    sent = batch = 0
    while inn.state == L.ST_RUN and not inn.complete and batch < 20000:
        batch += 1
        for _ in range(20):
            if not out.can_send(): break
            take = out.take(60); runs = L.to_runs(take)[:L.RUNS_PER_FRAME]
            take = [i for s, c in runs for i in range(s, s + c)]
            payload = b"".join(out.seg(i) for i in take)
            for i in take: out.inflight[i] = batch
            sent += len(take)
            if rnd.random() < loss: continue
            d = L.parse_data(L.data_body(tid, L.F_FILE, out.lay.total, out.lay.meta_len, batch, runs, payload))
            inn.add(d["runs"], d["payload"], sb, link_id, True)
        u, r, hi = inn.report(); out.on_ack(u, r, inn.count, hi, None)
        if stop_after and sent >= stop_after: break
    return out, inn, sent


out1, inn1, sent1 = run(src, 3, b"aaaa", stop_after=None if False else 25000)
total = out1.n
ok(not inn1.complete and inn1.ndone > 3, f"erste Verbindung bricht nach {sent1} von {total} Segmenten ab")
inn1.cleanup(keep=True); out1.close()
lst = L.resume_list(rd)
ok(len(lst) == 1 and lst[0]["name"] == "film.mkv" and lst[0]["fertig_bytes"] > 1 << 20, f"Teil aufgehoben ({lst[0]['fertig_bytes'] >> 20 if lst else 0} MiB fertig)")
ok(not [n for n in os.listdir(rd) if n.endswith(".part")], "kein halber Rest im Empfangsordner selbst")
# „Neustart“: neue Verbindung (andere Schlüssel, andere Nummer), dieselbe Datei
out2, inn2, sent2 = run(src, 1, b"bbbb", loss=0.1)
ok(inn2.complete and inn2.resumed > 0, f"zweite Verbindung setzt fort ab {inn2.resumed >> 20} MiB")
ok(sent2 < total * 0.75, f"gesendet nur noch {sent2} statt {total} Segmente")
inn2.fh.flush()
with open(inn2.part, "rb") as a, open(src, "rb") as b: same = a.read() == b.read()
ok(same, "Ergebnis byte-gleich mit dem Original")
ok(L.resume_list(rd) == [], "Aufzeichnung zum Fortsetzen ist danach weg")
# geänderte Datei: keine falsche Fortsetzung
o3, i3, _ = run(src, 4, b"cccc", stop_after=20000); i3.cleanup(keep=True); o3.close()
with open(src, "r+b") as f: f.write(b"X" * 100)
os.utime(src, (1, 1))
out4, inn4, sent4 = run(src, 5, b"dddd")
ok(inn4.complete and inn4.resumed == 0 and sent4 >= total, "Datei geändert -> neu von vorn (keine falsche Fortsetzung)")
# Engine: abgebrochene ausgehende Datei wird nach dem Wiederverbinden weitergesendet
from tropfen.core.linkkeys import LinkKeys
K = LinkKeys("m1", "m2", "m3", b"\x01" * 16, "AAAA")
eng = L.LinkEngine(24000, K)
eng.state, eng.sess, eng.link_id, eng.initiator = "verbunden", LinkSession(os.urandom(192), True), b"eeee", True
tid = eng.send_file("film.mkv", path=src)
eng._drop("Verbindung weg.")
ok(eng.out == [] and len(eng.resend) == 1, "Trennung: ausgehende Datei zum Weitersenden gemerkt")
eng.sess, eng.link_id = LinkSession(os.urandom(192), True), b"ffff"
eng._set_state("verbunden", "verbunden ✓")
ok(len(eng.out) == 1 and eng.out[0].name == "film.mkv" and json.loads(eng.out[0].meta)["fid"], "Wiederverbunden: sendet automatisch weiter (mit Kennung zum Fortsetzen)")
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
