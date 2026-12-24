"""Einmaliger Großtest (Tropfen 3.6): Dateien von mindestens 5 GB.
   1. 5 GiB als .trpf verschlüsseln (Stufe 2) und wieder entschlüsseln – Inhalt per SHA-256 verglichen, Speicherbedarf
      gemessen (Datenstrom: wenige MiB statt GB).
   2. 5 GiB durch den Datenstrom der Direktverbindung (Sender liest stückweise von der Platte, Empfänger schreibt in eine
      Teil-Datei; 0,1 % Segmentverlust mit Wiederholung) – ohne Funk, nur die Übertragungsschicht.
   Braucht ≈ 15 GB freien Platz im Temp-Ordner und einige Minuten.   Aufruf: python3 test_gross36.py ..  [GiB]"""
import hashlib, json, os, shutil, sys, tempfile, time, types
try:
    import resource
except ImportError:                                  # Windows
    resource = None
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
GIB = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
SIZE = int(GIB * (1 << 30))
fails = 0
T0 = time.time()


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b: return h.hexdigest()
            h.update(b)


def rss_mib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 if resource is not None else 0.0


D = tempfile.mkdtemp(prefix="tropfen36gross_")
free = shutil.disk_usage(D).free
if free < 3.2 * SIZE:
    print(f"ÜBERSPRUNGEN: zu wenig Platz in {D} ({free >> 30} GiB frei, nötig ≈ {3.2 * SIZE / (1 << 30):.0f} GiB)")
    shutil.rmtree(D, ignore_errors=True); sys.exit(0)
src = os.path.join(D, "gross.bin")
block = os.urandom(64 << 20)
with open(src, "wb") as f:                     # 64-MiB-Zufallsblock, je Block anders angefangen (nicht komprimierbar)
    done = 0; i = 0
    while done < SIZE:
        n = min(len(block), SIZE - done)
        f.write(i.to_bytes(8, "big") + block[8:n] if n > 8 else block[:n]); done += n; i += 1
h_src = sha(src)
ok(os.path.getsize(src) == SIZE, f"Quelldatei {GIB:g} GiB angelegt ({time.time() - T0:.0f} s)")

# ---------------------------------------------------------------- 1. .trpf
dst = src + ".trpf"
rss0 = rss_mib()
t = time.time()
info = N.encrypt_file(src, dst, "Großtest-Master-S1", "Großtest-Master-S2", "Großtest-Master-S3", None, file_type=N.detect_file(src))
t_enc = time.time() - t
ok(info["size"] == SIZE and os.path.getsize(dst) > SIZE, f".trpf verschlüsselt: {info['out_size'] / (1 << 30):.2f} GiB in "
   f"{t_enc:.0f} s ({SIZE / t_enc / 1e6:.0f} MB/s), Speicher +{rss_mib() - rss0:.0f} MiB")
outd = os.path.join(D, "aus"); os.makedirs(outd)
t = time.time()
r = N.decrypt_file(dst, outd, "Großtest-Master-S2", "Großtest-Master-S3", None, master1="Großtest-Master-S1")
t_dec = time.time() - t
ok(os.path.getsize(r["path"]) == SIZE and sha(r["path"]) == h_src,
   f".trpf entschlüsselt und geprüft in {t_dec:.0f} s – identisch (SHA-256), Speicher-Spitze {rss_mib():.0f} MiB")
os.remove(r["path"]); os.remove(dst)
try:
    N.decrypt_file(src, outd, "x", "", None, master1="x"); bad = False
except Exception:
    bad = True
ok(bad, "keine .trpf-Datei: saubere Ablehnung")

# ---------------------------------------------------------------- 2. Datenstrom der Direktverbindung
import random
rnd = random.Random(36)
okm = os.urandom(192)
sa, sb = N.LinkSession(okm, True), N.LinkSession(okm, False)
meta = json.dumps({"art": "datei", "name": "gross.bin", "groesse": SIZE, "typ": "", "zlib": False}).encode()
out = N.OutTransfer(7, "datei", "gross.bin", "", SIZE, meta, sa, b"gr05", True, path=src)
rd = os.path.join(D, "empfang"); os.makedirs(rd)
inn = N.InTransfer(types.SimpleNamespace(recv_dir=rd, link_id=b"gr05"), 7, out.lay.total, out.lay.meta_len, N.F_FILE)
ok(inn.state == N.ST_RUN and inn.fh is not None,
   f"Empfänger: Teil-Datei angelegt, Platzprüfung bestanden ({format(out.n, ',').replace(',', '.')} Segmente)")
t = time.time(); batch = 0; lost = 0; sent = 0; peak_got = peak_buf = 0; last = t
while not inn.complete and inn.state == N.ST_RUN:
    batch += 1
    for _ in range(40):                              # 40 Rahmen à 200 Segmente je Sendung
        if not out.can_send(): break
        take = out.take(200)
        runs = N.to_runs(take)
        if len(runs) > N.RUNS_PER_FRAME:
            keep = {i for s, c in runs[:N.RUNS_PER_FRAME] for i in range(s, s + c)}
            out.retx.update(i for i in take if i not in keep); take = sorted(keep); runs = N.to_runs(take)
        payload = b"".join(out.seg(i) for i in take)
        for i in take: out.inflight[i] = batch
        sent += len(take)
        if rnd.random() < 0.001:
            lost += 1; continue
        inn.add(runs, payload, sb, b"gr05", True)
    peak_got = max(peak_got, len(inn.got)); peak_buf = max(peak_buf, len(inn.cbuf))
    upto, rr, hi = inn.report()
    out.on_ack(upto, rr, inn.count, hi, None)
    if time.time() - last > 30:
        last = time.time()
        print(f"   … {inn.upto / out.n * 100:.0f} %  ({(time.time() - t):.0f} s)", flush=True)
t_link = time.time() - t
part = inn.part
inn.fh.close(); inn.fh = None
ok(inn.complete and os.path.getsize(part) == SIZE and sha(part) == h_src,
   f"{GIB:g} GiB durch den Datenstrom der Direktverbindung in {t_link:.0f} s, {lost} verlorene Rahmen wiederholt, identisch")
ok(peak_got <= N.SPAN and peak_buf <= 2 + N.SPAN * 240 // N.resources.LINK_CHUNK and len(out.cache) <= N.CACHE_CHUNKS,
   f"Speicher bleibt klein: höchstens {peak_got} offene Segmente, {peak_buf} Blöcke beim Empfänger, "
   f"{len(out.cache)} beim Sender; Prozess-Spitze {rss_mib():.0f} MiB")
ok(sent < out.n * 1.01,
   f"Wiederholungen: {format(sent - out.n, ',').replace(',', '.')} Segmente zusätzlich ({(sent - out.n) / out.n * 100:.2f} %)")
out.close()
shutil.rmtree(D, ignore_errors=True)
print(f"\n{'ALLE TESTS BESTANDEN' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
