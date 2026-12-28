"""Laufwerke (3.9.7): vier Zusatz-Schichten (zusatzxts.py, kern/zusatzxts.h, Laufwerk-Format 6), Geheimfach (geheimfach.py), Zustand der Festplatte
(gesundheit.py) und schonendes Umwandeln. Amtliche Testwerte in beide Richtungen, Python gegen numpy gegen C, echte Dateisysteme (exFAT, FAT32, FAT16),
falsche Schlüssel, kaputte Kopien des Kopfes, Schutz beim Schreiben, Sicherung und Rückweg, der Dienst mit Container-Dateien, die Fenster."""
import ctypes, json, os, re, shutil, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
TMP = tempfile.mkdtemp(prefix="tropfen-fach-"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = os.path.join(TMP, "e"); os.environ.pop("TROPFEN_CONFIG", None)
from tropfen import deps
from tropfen.core import zusatz as Z
from tropfen.laufwerk import dienst as D, geheimfach as G, gesundheit as H, kern, kopf as K, traeger as T, volume as V, zusatzxts as X
from tropfen.laufwerk.xts import XTS, Kaskade

n = [0, 0]
def ok(x, was): n[0] += 1; n[1] += not x; print(("PASS " if x else "FAIL ") + was, flush=True)
def wirft(f, art=Exception):
    try: f()
    except art as ex: return ex
    return None
h, KDF = bytes.fromhex, {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
AUSSEN = dict(s1_master="aussen eins", s2_master="aussen zwei", s3_master="aussen drei", extra=b"x" * 16, extra_text="", name="Aussen")
INNEN = dict(s1_master="innen eins", s2_master="innen zwei", s3_master="innen drei", extra=None, extra_text="", name="")

# ---------------------------------------------------------------- Zusatz-Schichten: amtliche Testwerte
klein = lambda *w: struct.pack("<%dQ" % len(w), *w)
rk = X.kalyna_schluessel(bytes(range(32))); klar, geheim = bytes(range(0x20, 0x30)), h("58EC3E091000158A1148F7166F334F14")
ok(X.kalyna_ver(rk, klar) == geheim and X.kalyna_ent(rk, geheim) == klar, "Kalyna-128/256: Testwert aus DSTU 7624:2014 (Verschlüsseln), auch zurück")
rk = X.kalyna_schluessel(klein(0x18191a1b1c1d1e1f, 0x1011121314151617, 0x08090a0b0c0d0e0f, 0x0001020304050607)); geheim, klar = klein(0x28292a2b2c2d2e2f, 0x2021222324252627), klein(0xe1dffdce56b46df3, 0x96d9ca30705f5bb4)
ok(X.kalyna_ent(rk, geheim) == klar and X.kalyna_ver(rk, klar) == geheim, "Kalyna-128/256: der zweite Testwert (dort fürs Entschlüsseln)")
rk = Z.kuznyechik_schluessel(h("8899aabbccddeeff0011223344556677fedcba98765432100123456789abcdef"))
ok(X.kuznyechik_ent(rk, h("7f679d90bebc24305a468d42b9d4edcd")) == h("1122334455667700ffeeddccbbaa9988"), "Kuznyechik zurück: Testwert aus RFC 7801")
k = h("0123456789abcdeffedcba9876543210"); ok(Z.sm4_block(Z.sm4_schluessel(k)[::-1], h("681edf34d206965e86b3e94f536e4246")) == k, "SM4 zurück: Testwert aus GB/T 32907-2016")
ok(Z.aria_block(X.aria_rueck(Z.aria_schluessel(bytes(range(32)))), h("f92bd7c79fb72e2f2b8f80c1972d24fc")) == h("00112233445566778899aabbccddeeff"), "ARIA-256 zurück: Testwert aus RFC 5794")

# XTS drumherum: mit AES dieselbe Rechnung wie cryptography, mit SM4 und ARIA wie OpenSSL (wo es das kann)
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
key, daten, sektor = os.urandom(64), os.urandom(512), 0x123456789A
aes = lambda kk: (lambda b: (lambda c: c.update(b) + c.finalize())(Cipher(algorithms.AES(kk), modes.ECB()).encryptor()))
ok(X.xts_python(aes(key[:32]), aes(key[32:]), daten, sektor) == XTS(key, 512).encrypt(daten, sektor), "XTS mit AES: gleich wie die geprüfte Fassung für S2 und S3")

mat, gut = os.urandom(X.LAENGE), True
for bs, m in ((512, 3), (4096, 1)):
    x, e = os.urandom(bs * m), int.from_bytes(os.urandom(7), "big"); p = X.mit_python(mat, e, bs, x, False)
    gut &= p != x and X.mit_python(mat, e, bs, p, True) == x and (not deps.HAS_NP or X.mit_numpy(mat, e, bs, x, False) == p and X.mit_numpy(mat, e, bs, p, True) == x)
ok(gut, "vier Schichten: reines Python und numpy gleich, hin und zurück")
d = kern.bibliothek(); print("     C:", "ja" if d else kern.GRUND)
if d is not None:
    def in_c(e, bs, x, ent): b = ctypes.create_string_buffer(x, len(x)); r = d.lwk_zxts(ctypes.create_string_buffer(mat, 256), e, len(x) // bs, bs, b, int(ent)); return b.raw if r == 0 else None
    gut = True
    for bs in (512, 1024, 2048, 4096):
        for m in (1, 2, 3, 4, 5, 7, 8, 9, 33):
            x, e = os.urandom(bs * m), int.from_bytes(os.urandom(7), "big"); p = X.rechnen(mat, e, bs, x, False); gut &= in_c(e, bs, x, False) == p and in_c(e, bs, p, True) == x
    ok(gut, "C rechnet genau wie Python (vier Sektorgrößen, neun Längen)"); ok(d.lwk_zxts(mat, 0, 1, 500, ctypes.create_string_buffer(500), 0) != 0, "C lehnt eine falsche Sektorgröße ab")
ks, x = K.master_neu(6), os.urandom(512 * 21); c, p = Kaskade(ks, 512), Kaskade(ks, 512, schnell=False)
ok(c.encrypt(x, 5) == p.encrypt(x, 5) and c.decrypt(p.encrypt(x, 5), 5) == x and p.decrypt(c.encrypt(x, 5), 5) == x, "ganze Kaskade S1 → S2 → S3 → vier Schichten: C und Python gleich")
ohne = Kaskade(ks[:192], 512); ok(X.rechnen(ks[192:], 5, 512, ohne.encrypt(x, 5), False) == c.encrypt(x, 5), "die ersten drei Schichten sind genau die von Format 3")
ok(len({ks[i:i + 32] for i in range(0, 448, 32)}) == 14, "vierzehn verschiedene Schlüssel")
alle = kern.FAEDEN; kern.FAEDEN = 3; kern._zustand.pop("pool", None); x = os.urandom(3 << 20); y = c.encrypt(x, 9); kern.FADEN.allein = True
ok(c.encrypt(x, 9) == y and c.decrypt(y, 9) == x, "auf mehreren Fäden und in einem: dasselbe"); kern.FADEN.allein = False; kern.FAEDEN = alle; kern._zustand.pop("pool", None)

# ---------------------------------------------------------------- Format 6 im Laufwerk
for bs in (512, 4096):
    t = T.SpeicherTraeger(84 << 20, bs); inhalt = os.urandom(52 << 20); t.buf[:52 << 20] = inhalt
    lw, wh = V.Laufwerk.anlegen(t, "X", [("bund", AUSSEN, "b")], "verschluesseln", kdf=KDF, fmt=6)
    ok(lw.kopf["v"] == 6 and lw.kopf["chiffre"] == K.CIPHER6 and len(lw.master) == 448 and "v_fertig" not in lw.kopf, f"Format 6, Sektoren zu {bs}: angelegt")
    lw.schritt(); lw.sperren(); lw = V.Laufwerk(t); ok(not lw.entsperren(dict(AUSSEN, extra=None)) and lw.entsperren(AUSSEN) and lw.wandelt, "mitten im Umwandeln gesperrt und wieder geöffnet")
    while lw.schritt(): pass
    a = lw.lay["pad"]; ok(lw.kopf["zustand"] == "fertig" and lw.kopf["v"] == 6 and lw.lesen(a, (52 << 20) // bs) == inhalt and t.buf[:4096] != inhalt[:4096], "fertig verschlüsselt, Inhalt stimmt")
    z = V.Laufwerk(t); ok(z.entsperren(wh) and z.lesen(a, 8) == inhalt[:8 * bs], "auch mit dem Wiederherstellungsschlüssel")
    lw.entschluesseln_starten()
    while lw.schritt(): pass
    ok(lw.kopf["zustand"] == "klar" and t.buf[:52 << 20] == inhalt, "und wieder zurück")
b = bytearray(K.kopf_bytes(dict(lw.kopf), lw.master)); ok(not K.kopf_zu_neu(bytes(b)), "Format 6 kennt diese Fassung"); struct.pack_into("<H", b, 16, 7); ok(K.kopf_zu_neu(bytes(b)), "Format 7 wäre zu neu")
ok(wirft(lambda: K.slot_neu(b"v" * 16, bytes(range(200)), "bund", AUSSEN, "", KDF), K.KopfFehler) is not None, "Hauptschlüssel mit falscher Länge: abgelehnt")

# ---------------------------------------------------------------- Geheimfach auf echten Dateisystemen
def bild(art, size):
    p = os.path.join(TMP, "bild.img")
    with open(p, "wb") as f: f.truncate(size)
    r = subprocess.run({"exfat": ["mkfs.exfat", p], "fat32": ["mkfs.fat", "-F", "32", p], "fat16": ["mkfs.fat", "-F", "16", p]}[art], capture_output=True, text=True)
    return p if r.returncode == 0 else ""
def einspielen(lw, p):
    """Das Dateisystem hinein, ohne den leeren Rest zu beschreiben (so wie mkfs es täte)"""
    with open(p, "rb") as f: roh = f.read()
    for i in range(0, len(roh.rstrip(b"\0")), 1 << 20): lw.schreiben(lw.lay["pad"] + i // lw.bs, roh[i:i + (1 << 20)])
for art in ("exfat", "fat32", "fat16"):
    if not shutil.which("mkfs.exfat" if art == "exfat" else "mkfs.fat"): print(f"     ({art}: kein mkfs hier)"); continue
    t = T.SpeicherTraeger(360 << 20); lw, _ = V.Laufwerk.anlegen(t, "Außen", [("bund", AUSSEN, "b")], "fertig", kdf=KDF, mit_wh=False); ENDE = lw.lay["daten"] * 512; p = bild(art, ENDE); einspielen(lw, p)
    b = G.belegung(lw); frei = list(b.freie()); belegt = b.belegt.count(1)
    ok(b.art.lower().startswith(art[:3]) and 0 < belegt < len(b.belegt) / 5 or art == "fat16" and belegt == 0, f"{art}: Belegung gelesen ({b.art}, {len(b.belegt)} Cluster, {belegt} belegt)")
    ok(sum(m for _a, m in frei) + belegt * b.cluster + b.anfang == ENDE and b.hoechstens <= ENDE - b.letztes, "freie Stücke, belegte und Verwaltung ergeben zusammen das ganze Laufwerk")
    ok(not G.freier_platz_zufall(lw, b), "frisch angelegt steht im freien Platz noch kein Zufall")
    ok("anderen" in str(wirft(lambda: G.anlegen(lw, 180 << 20, dict(AUSSEN), KDF), G.FachFehler)), "derselbe Schlüsselbund wie außen: abgelehnt")
    ok("nicht frei" in str(wirft(lambda: G.anlegen(lw, b.hoechstens + (2 << 20), dict(INNEN), KDF), G.FachFehler)), "größer als der freie Platz: abgelehnt")
    vorne, verwaltung, meldungen = lw.lesen(lw.lay["pad"], b.anfang // 512), bytes(t.buf[ENDE:]), []
    wh = K.wh2_neu(); f = G.anlegen(lw, 180 << 20, dict(INNEN), KDF, zusatz=art == "fat32", wh=wh, fortschritt=lambda a, g: meldungen.append((a, g)))
    ok(meldungen and meldungen[-1][0] == meldungen[-1][1] and G.freier_platz_zufall(lw, b), "vorher den freien Platz mit Zufall gefüllt")
    ok(lw.lesen(lw.lay["pad"], b.anfang // 512) == vorne and bytes(t.buf[ENDE:]) == verwaltung, "Dateisystem und Verwaltung des äußeren Laufwerks unverändert")
    ok(f.fach and f.format == (6 if art == "fat32" else 3) and f.kopf["uuid"] == lw.kopf["uuid"] and f.kopf["disk_guid"] == lw.kopf["disk_guid"] and f.t.size >= 180 << 20, "gleiche Kennung wie außen, richtige Größe")
    x = os.urandom(5 << 20); f.schreiben(f.lay["pad"] + 100, x); f.sperren(); lw.sperren(); lw = V.Laufwerk(t)
    ok(not lw.entsperren(INNEN) and (g := G.oeffnen(lw, INNEN, KDF)) is not None and g.lesen(g.lay["pad"] + 100, len(x) // 512) == x, "wieder geöffnet, Inhalt da")
    ok(G.oeffnen(lw, AUSSEN, KDF, beide=True) is None and G.oeffnen(lw, dict(INNEN, extra=b"1" * 16), KDF, beide=True) is None and G.oeffnen(lw, "nur ein Passwort", KDF) is None, "andere Schlüssel öffnen nichts")
    ok(G.oeffnen(lw, wh, KDF) is not None, "der Wiederherstellungsschlüssel auch")
    hinten, vorn = [bytes(t.buf[q:q + K.HDR]) for q in G.stellen(lw)]; bl = lambda y: {y[i:i + 16] for i in range(0, len(y), 16)}
    ok(not bl(hinten) & bl(vorn) and len(bl(hinten)) == K.HDR // 16 and all(G._wie_zufall(y[i:i + 4096]) for y in (hinten, vorn) for i in range(0, K.HDR, 4096)) and
       all(w not in hinten + vorn for w in (b"TROPFEN", b"tropfen", b"chiffre", lw.kopf["uuid"].encode())), "beide Köpfe sehen aus wie Zufall, und kein Block kommt zweimal vor")
    q = G.stellen(lw)[0]; t.buf[q:q + K.HDR] = os.urandom(K.HDR); ok(G.oeffnen(lw, INNEN, KDF) is None, "hintere Kopie überschrieben: Der erste Versuch findet nichts")
    g = G.oeffnen(lw, INNEN, KDF, beide=True); ok(g is not None and g.lesen(g.lay["pad"] + 100, 64) == x[:32768], "der zweite Versuch nimmt die andere Kopie"); ok(G.oeffnen(lw, INNEN, KDF) is not None, "und heilt die kaputte gleich")
    s = G.sicherung(lw); ok(len(s) == 3 * K.HDR and K.kopf_parsen(s)["uuid"] == lw.kopf["uuid"], "Kopf-Sicherung: drei Teile, der erste wie bisher")
    for q in G.stellen(lw): t.buf[q:q + K.HDR] = os.urandom(K.HDR)
    ok(G.oeffnen(lw, INNEN, KDF, beide=True) is None and not G.einspielen(t, s, AUSSEN, KDF) and G.einspielen(t, s, INNEN, KDF) and G.oeffnen(lw, INNEN, KDF).lesen(g.lay["pad"] + 100, 64) == x[:32768], "beide Köpfe weg: aus der Sicherung zurück")
    ok(lw.entsperren(AUSSEN), "außen geht wie immer auf"); fach = G.oeffnen(lw, INNEN, KDF); lw.schutz = fach.t.ab // 512, fach.t.size // 512; fach.sperren(); lw.schreiben(lw.lay["pad"] + b.letztes // 512, b"\1" * 512); davor = bytes(t.buf[lw.schutz[0] * 512:ENDE])
    ok(isinstance(wirft(lambda: lw.schreiben(lw.lay["pad"] + lw.schutz[0] - 1, b"\0" * 1024)), V.Geschuetzt) and lw.schutz_an and bytes(t.buf[lw.schutz[0] * 512:ENDE]) == davor, "geschützt: Schreiben ins Geheimfach verhindert, nichts verändert")
    ok(isinstance(wirft(lambda: lw.schreiben(lw.lay["pad"], b"\0" * 512)), V.Geschuetzt) and lw.lesen(lw.lay["pad"], 8) == vorne[:4096], "danach nimmt das Laufwerk nichts mehr an, lesen geht")
    lw.schutz, lw.schutz_an = None, False; g = G.oeffnen(lw, INNEN, KDF); drei = dict(INNEN, s1_master="ein dritter"); alt = [s["id"] for s in g.kopf["slots"] if s["art"] == "bund"][0]
    g.slot_hinzufuegen("bund", drei, "Drei", KDF); g.slot_entfernen(alt); wh2 = g.wh_erneuern()
    ok(G.oeffnen(lw, INNEN, KDF, beide=True) is None and G.oeffnen(lw, wh, KDF, beide=True) is None and G.oeffnen(lw, drei, KDF) is not None and G.oeffnen(lw, wh2, KDF) is not None, "Schlüssel im Geheimfach: hinzufügen, entfernen, erneuern")
    ok(wirft(lambda: g.slot_hinzufuegen("auto", b"x" * 32), K.KopfFehler) is not None and wirft(lambda: [g.slot_entfernen(s["id"]) for s in list(g.kopf["slots"])], K.KopfFehler) is not None, "kein „Dieser PC“, und der letzte Schlüssel bleibt")
    g.loeschen(); ok(G.oeffnen(lw, drei, KDF, beide=True) is None and lw.lesen(lw.lay["pad"], b.anfang // 512) == vorne, "gelöscht: für immer weg, außen unberührt")
t = T.SpeicherTraeger(300 << 20); lw, _ = V.Laufwerk.anlegen(t, "N", [("bund", AUSSEN, "b")], "fertig", kdf=KDF, mit_wh=False); lw.schreiben(lw.lay["pad"], (b"\xeb\x52\x90NTFS    " + bytes(501)))
ok("exFAT" in str(wirft(lambda: G.anlegen(lw, 100 << 20, INNEN, KDF), G.FachFehler)), "NTFS: abgelehnt, mit Erklärung")
t = T.SpeicherTraeger(200 << 20); lw, _ = V.Laufwerk.anlegen(t, "N", [("bund", AUSSEN, "b")], "verschluesseln", kdf=KDF, mit_wh=False); s = G.sicherung(lw); q = G.stellen(lw)[0]
ok(s[K.HDR:2 * K.HDR] != bytes(t.buf[q:q + K.HDR]) and G._wie_zufall(s[K.HDR:K.HDR + 4096]), "Sicherung mitten im Umwandeln: Zufall statt des Klartexts, der dort noch steht")

# ---------------------------------------------------------------- der Dienst mit einer Container-Datei
if shutil.which("mkfs.exfat"):
    log = []; v = D.Verwaltung(log=log.append, kdf=KDF, anbinden=False); v.linux = False; c = os.path.join(TMP, "Urlaub.tlw"); e, _wh = v.neu_container(c, 400 << 20, "Urlaub", AUSSEN, fs="exFAT", mit_wh=False, zusatz=True)
    ok(e.lw.format == 6 and e.eingebunden, "Container mit Zusatz-Schichten angelegt"); einspielen(e.lw, bild("exfat", e.lw.lay["daten"] * 512)); platz = v.fach_platz(e)
    ok(300 << 20 < platz < 368 << 20 and not e.eingebunden and e.lw.offen, f"Platz für ein Geheimfach: {platz >> 20} MiB (dafür getrennt, Schlüssel noch da)")
    einst = lambda: {x: re.sub(r'"zeit": \d+', "", open(os.path.join(os.path.dirname(D._cfg_pfad()), x), encoding="utf-8").read()) for x in sorted(os.listdir(os.path.dirname(D._cfg_pfad()))) if x.endswith(".json")}
    vorher = einst(); log.clear(); gesichert = []
    e2, wh = v.fach_anlegen(e, 150 << 20, INNEN, sichern=gesichert.append); ok(e2 is e and e.fach and e.eingebunden and e.aussen is not None and not e.aussen.offen and gesichert == [wh], "Geheimfach angelegt und offen, außen gesperrt")
    ok(e.name == "Urlaub" and e.ziel.seriennr == e.aussen.kopf["uuid"], "zeigt sich dem System mit derselben Kennung und demselben Namen")
    e.lw.schreiben(e.lw.lay["pad"] + 50, b"geheim!!" * 64); v.trennen(e); ok(not e.fach and e.aussen is None and not e.lw.offen and e.lw.format == 6, "gesperrt: Der Eintrag steht wieder für das äußere Laufwerk")
    ok(not v.entsperren(e, dict(INNEN, s1_master="falsch")) and v.entsperren(e, INNEN) and e.fach and e.lw.lesen(e.lw.lay["pad"] + 50, 1) == b"geheim!!" * 64, "derselbe Knopf, anderer Schlüsselbund: Geheimfach auf"); v.einbinden(e); v.trennen(e)
    ok(v.entsperren(e, AUSSEN) and not e.fach, "und mit dem anderen wieder der äußere Teil"); v.zusperren(e)
    ok(len(vorher) >= 2 and einst() == vorher and not any("fach" in x.lower() or "versteckt" in x.lower() or "zufall" in x.lower() for x in log),
       "nichts davon in den Einstellungen oder im Protokoll")
    ok("keinem Geheimfach" in str(wirft(lambda: v.entsperren(e, AUSSEN, dict(INNEN, s3_master="anders")), K.KopfFehler)) and not e.lw.offen, "Schützen mit falschem zweiten Schlüsselbund: bleibt gesperrt")
    ok(v.entsperren(e, AUSSEN, INNEN) and e.lw.schutz and e.lw.schutz[1] * 512 >= 150 << 20, "außen auf, Geheimfach geschützt"); v.einbinden(e); 
    ok(isinstance(wirft(lambda: e.lw.schreiben(e.lw.lay["pad"] + e.lw.schutz[0] + 5, bytes(512))), V.Geschuetzt) and e.lw.schutz_an, "Schreiben dorthin: verhindert"); v.trennen(e); ok(e.lw.schutz is None and not e.lw.schutz_an, "nach dem Sperren ist der Schutz wieder weg")
    s = v.kopf_sicherung(e); ok(len(s) == 192 << 10, "Kopf sichern: 192 KiB")
    ok("in Ordnung" in str(wirft(lambda: v.kopf_wiederherstellen(e, s, AUSSEN), K.KopfFehler)), "heiler Kopf: nichts einzuspielen"); v.kopf_wiederherstellen(e, s, INNEN); ok(v.entsperren(e, INNEN) and e.fach, "aber der Kopf des Geheimfachs geht zurück")
    ok(wirft(lambda: v.entfernen_starten(e), K.KopfFehler) is not None, "„Tropfen entfernen“ geht nicht, solange das Geheimfach offen ist"); v.fach_loeschen(e); ok(not e.fach and not v.entsperren(e, INNEN) and v.entsperren(e, AUSSEN), "Geheimfach gelöscht, außen geht weiter"); v.zusperren(e)
    v.entsperren(e, AUSSEN); b = G.belegung(e.lw); e.t.write(b.letztes + (8 << 20) >> 20 << 20, bytes(32 << 20))
    ok(isinstance(wirft(lambda: v.fach_anlegen(e, 100 << 20, INNEN, mit_wh=False, abbruch=lambda: True)), InterruptedError), "leere Stellen im freien Platz: werden zuerst gefüllt, und das lässt sich abbrechen")
    ok(e.lw.offen and not e.fach, "danach ist alles wie vorher"); v.zusperren(e); v.ende()

# ---------------------------------------------------------------- Zustand der Festplatte, schonend
UD = """/org/freedesktop/UDisks2/drives/X:
  org.freedesktop.UDisks2.Drive:
    Model:                      WDC WD10EZEX
  org.freedesktop.UDisks2.Drive.Ata:
    SmartFailing:                                       %s
    SmartNumBadSectors:                                 %s
    SmartPowerOnSeconds:                                36000000
    SmartSupported:                                     true
    SmartTemperature:                                   310.15
    SmartUpdated:                                       1766800000
"""
a, b = H.urteil(H._aus_udisks(UD % ("false", "0"))), H.urteil(H._aus_udisks(UD % ("false", "12"))); ok(a["stand"] == "gut" and a["stunden"] == 10000 and round(a["temperatur"]) == 37 and b["stand"] == "achtung" and "12" in H.satz(b)[0], "Linux (udisksctl): gut und mit defekten Stellen")
ok(H.urteil(H._aus_udisks(UD % ("true", "3000")))["stand"] == "schlecht" and H.urteil(H._aus_udisks("nichts"))["stand"] == "unbekannt", "Linux: geht kaputt, und ohne Angaben „unbekannt“")
sm = {"smart_status": {"passed": True}, "power_on_time": {"hours": 77}, "temperature": {"current": 41}, "ata_smart_attributes": {"table": [{"id": 5, "raw": {"value": 0}}, {"id": 197, "raw": {"value": 8}}]}}
ok(H.urteil(H._aus_smartctl(json.dumps(sm))) == {"stand": "achtung", "gruende": [("{0} Stellen sind defekt oder warten auf Ersatz.", 8)], "stunden": 77, "temperatur": 41}, "smartctl: wartende Sektoren")
ok(H.urteil(dict(da=True, urteil="Healthy", vorhersage=None, verschleiss=None, stunden=None))["stand"] == "gut" and H.urteil(dict(urteil="Healthy", vorhersage=True))["stand"] == "schlecht" and H.urteil(dict(urteil="Warning", verschleiss=95))["stand"] == "achtung" and H.urteil({})["stand"] == "unbekannt", "Windows: Urteil, Vorhersage, Verschleiß")
warm = lambda **w: H.urteil(dict(urteil="Healthy", **w))
ok(warm(art="SSD", temperatur=72)["stand"] == "gut" and warm(art="HDD", temperatur=59)["stand"] == "gut" and warm(art="SSD", temperatur=78, grenze=85)["stand"] == "gut" and warm(art="Unspecified", temperatur=66)["stand"] == "gut",
   "Temperatur: 72 °C ist für eine SSD normal (so auf einem echten Windows gemessen), und was der Datenträger selbst verträgt, zählt")
x, y = warm(art="HDD", temperatur=63, grenze=0), warm(art="SSD", temperatur=80, lesen=4)
ok(H.nur_heiss(x) and H.satz(x) == ("Achtung, die Festplatte ist gerade sehr heiß: 63 °C.", "warn") and not H.nur_heiss(y) and "nicht mehr gesund" in H.satz(y)[0] and "80 °C" in H.satz(y)[0], "nur heiß ist nicht dasselbe wie krank")
ok(H.lesen("/dev/gibtsnicht")["stand"] == "unbekannt" and isinstance(H.geraet_von(TMP), str), "wirft nie")
v = D.Verwaltung(anbinden=False); ok(not v.schonend(), "schonend ist von selbst aus"); v.schonend_setzen(True); ok(v.schonend() and D.cfg_laden()["schonend"] is True, "Einstellung gemerkt")
import threading; erg = []; f = threading.Thread(target=lambda: (v._vorrang(True), erg.append((getattr(kern.FADEN, "allein", False), os.getpriority(os.PRIO_PROCESS, threading.get_native_id()) if hasattr(os, "getpriority") else 19)))); f.start(); f.join()
ok(erg == [(True, 19)] and not getattr(kern.FADEN, "allein", False), "gilt nur für den Umwandlungs-Faden"); v.schonend_setzen(False)
ok(v.tempo_krypto() > 1e5 and v.tempo_krypto(zusatz=True) > 1e5, "Tempo gemessen: ohne %.0f MB/s, mit Zusatz-Schichten %.0f MB/s" % (v.tempo_krypto() / 1e6, v.tempo_krypto(zusatz=True) / 1e6))

shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{n[0] - n[1]} von {n[0]} bestanden" if n[1] else "\nALLE TESTS BESTANDEN"); sys.exit(bool(n[1]))
