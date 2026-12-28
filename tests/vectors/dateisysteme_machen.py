"""So entstand dateisysteme.json (nur unter Linux mit root, mkfs.*, ntfs-3g, exfat-fuse und mtools; zum Prüfen braucht es das nicht): kleine Abbilder, gefüllt von den
Treibern des Systems. Was darin steht, haben ebenfalls sie gelesen – nicht Tropfen. Aufruf: python3 dateisysteme_machen.py ZIEL.json"""
import base64, hashlib, json, os, subprocess, sys, tempfile, zlib

W = tempfile.mkdtemp(); MNT = W + "/m"; os.mkdir(MNT)


def sh(*a): return subprocess.run(a, check=True, capture_output=True, text=True).stdout.strip()


def fuellen(d, art):
    fat = art in ("exfat", "vfat"); os.makedirs(d + "/Fotos/2024/tief"); lang = "Ein sehr langer Name mit Leerzeichen, Umlauten äöü und 你好 – " + "x" * 90 + ".txt"
    for pfad, inhalt in (("klein.txt", b"Hallo Welt\n"), ("leer", b""), ("Fotos/" + lang, b"lang"), ("Fotos/2024/tief/☂.bin" if art == "vfat" else "Fotos/2024/tief/😀.bin", bytes(range(256)) * 40)      # mtools kann keine Zeichen über U+FFFF
                          , ("Fotos/GROSS.DAT", b"\x07" * 70001), ("Fotos/groß klein.dat", b"\x08" * 513)):
        with open(f"{d}/{pfad}", "wb") as f: f.write(inhalt)
    # zerstückelt: abwechselnd zwei Dateien anfügen
    with open(d + "/a.teil", "wb", buffering=0) as a, open(d + "/b.teil", "wb", buffering=0) as b:
        for i in range(12): a.write(bytes([i]) * 9000); b.write(bytes([100 + i]) * 5000); os.fsync(a.fileno()); os.fsync(b.fileno())
    os.mkdir(d + "/viele")
    for i in range(60 if fat else 90):
        with open(f"{d}/viele/Datei Nummer {i:03}.txt", "w") as f: f.write(str(i) * i)
    if not fat:
        with open(d + "/loch.bin", "wb") as f: f.write(b"vorn"); f.seek(600000); f.write(b"hinten")
        if art != "ntfs": os.symlink("klein.txt", d + "/verweis")
        os.link(d + "/klein.txt", d + "/zweiter Name.txt")
    if art == "ntfs":
        os.mkdir(d + "/gepackt"); os.setxattr(d + "/gepackt", "system.ntfs_attrib_be", bytes.fromhex("00000800"))
        with open(d + "/gepackt/text.txt", "wb") as f: f.write(b"".join(b"Zeile %d: immer wieder fast dasselbe\n" % i for i in range(6000)))
    for p, o, n in os.walk(d, topdown=False):
        for x in n + o:
            if not os.path.islink(os.path.join(p, x)): os.utime(os.path.join(p, x), (1750000000, 1750000000 + 2 * len(x)))


def baum(d):
    aus = {}
    for p, o, n in os.walk(d):
        for x in o: aus[os.path.relpath(os.path.join(p, x), d)] = None
        for x in n:
            q = os.path.join(p, x)
            if os.path.islink(q): continue
            with open(q, "rb") as f: b = f.read()
            aus[os.path.relpath(q, d)] = [len(b), hashlib.sha256(b).hexdigest(), int(os.stat(q).st_mtime)]
    aus.pop("lost+found", None); return aus


alle = {}
for name, mib, mk, art in (("NTFS", 6, ["mkfs.ntfs", "-F", "-Q", "-L", "Bücher"], "ntfs"), ("NTFS, 1-KB-Cluster", 6, ["mkfs.ntfs", "-F", "-Q", "-c", "1024"], "ntfs"), ("ext4", 8, ["mkfs.ext4", "-q", "-F", "-L", "bilder", "-O", "^has_journal"], "ext"),
                           ("ext4, inline_data", 8, ["mkfs.ext4", "-q", "-F", "-O", "inline_data,^has_journal"], "ext"), ("ext2, 1-KB-Blöcke", 6, ["mkfs.ext2", "-q", "-F", "-b", "1024"], "ext"), ("exFAT", 8, ["mkfs.exfat", "-c", "4K", "-L", "STICK"], "exfat"),
                           ("FAT12", 4, ["mkfs.vfat", "-F", "12", "-n", "KLEIN"], "vfat"), ("FAT16", 20, ["mkfs.vfat", "-F", "16"], "vfat"), ("FAT32", 36, ["mkfs.vfat", "-F", "32", "-s", "1"], "vfat")):
    img = f"{W}/x.img"
    with open(img, "wb") as f: f.truncate(mib << 20)
    sh(*mk, img); schleife = sh("losetup", "-f", "--show", img) if art == "exfat" else ""
    if art == "vfat":                                                       # mtools schreibt lange Namen genauso, ohne einzuhängen
        q = tempfile.mkdtemp(dir=W); fuellen(q, art); soll = baum(q); os.environ.update(MTOOLS_SKIP_CHECK="1", TZ="UTC"); sh("mcopy", "-s", "-m", "-Q", "-i", img, *(f"{q}/{n}" for n in sorted(os.listdir(q))), "::")
    else:
        sh(*{"ntfs": ["ntfs-3g", "-o", "rw,compression", img, MNT], "exfat": ["mount.exfat-fuse", schleife, MNT]}.get(art, ["mount", "-o", "loop", img, MNT]))
        try: fuellen(MNT, art); os.sync(); soll = baum(MNT)
        finally: sh("umount", MNT)
    if schleife: sh("losetup", "-d", schleife)
    with open(img, "rb") as f: roh = f.read()
    alle[name] = {"abbild": base64.b64encode(zlib.compress(roh, 9)).decode(), "inhalt": soll}; print(name, len(alle[name]["abbild"]) >> 10, "KiB", len(soll), "Einträge")
with open(sys.argv[1], "w", encoding="utf-8") as f: json.dump(alle, f, ensure_ascii=False, separators=(",", ":"))
