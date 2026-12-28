"""Wie viel zusammenhängender Platz ist im Adressraum der App frei? (adb root, /proc/<pid>/maps)  Aufruf: python3 loecher.py <Ausgabe> <Sekunden>"""
import re, subprocess, sys, time
adb = lambda *a: subprocess.run(["adb", *a], capture_output=True, text=True, errors="replace").stdout
aus = open(sys.argv[1], "w"); ende = time.time() + float(sys.argv[2]); erstes = True; print(adb("shell", "getprop | grep -E 'heapsize|heapgrowth|ro.product.cpu.abi'"), adb("shell", "cat /proc/meminfo | head -3"), file=aus)
while time.time() < ende:
    pid = adb("shell", "pidof", "de.tropfen.app").split()
    if pid:
        z = [re.match(r"([0-9a-f]+)-([0-9a-f]+) (\S+) \S+ \S+ \S+\s*(.*)", x) for x in adb("shell", "cat", f"/proc/{pid[0]}/maps").splitlines()]
        z = [(int(m[1], 16), int(m[2], 16), m[3], m[4]) for m in z if m]
        if len(z) > 20:
            l = sorted(((b[0] - a[1], a[1]) for a, b in zip([(0, 0x10000, "", "")] + z, z)), reverse=True); art = {}
            for a, b, _r, n in z: k = re.sub(r"\d+", "#", n or "(ohne Namen)")[:50]; art[k] = art.get(k, 0) + b - a
            print(time.strftime("%H:%M:%S"), "Löcher MiB:", [(g >> 20, hex(w)) for g, w in l[:5]], "frei gesamt", sum(g for g, _w in l) >> 20, "belegt", sum(b - a for a, b, _r, _n in z) >> 20, "Ende", hex(z[-1][1]), file=aus)
            print("    ", sorted(((v >> 20, k) for k, v in art.items()), reverse=True)[:9], file=aus, flush=True)
            if erstes: erstes = False; print("     große Bereiche:", [(hex(a), (b - a) >> 20, r, n[:40]) for a, b, r, n in z if b - a > 30 << 20], file=aus, flush=True)
    time.sleep(2)
