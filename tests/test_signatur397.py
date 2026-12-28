"""3.9.7: Unterschriften (tropfen/core/signatur.py, data/signaturen.py) und Schlüsselbund auf mehrere Personen aufteilen (core/aufteilen.py).

   Geprüft: Ed25519 gegen RFC 8032; Nachrichten (S2, S3) und Dateien (leer, klein, gepackt, viele Blöcke, Fehlerschutz, Teile, Zusatz-Schichten);
   Weiterschicken an andere fällt auf; Prüfen, Retten, Umschlüsseln; Ablage mit und ohne Schutz, Geräte-Sync; Aufteilen k von n; Kommandozeile;
   gespeicherte Vektoren (tests/vectors/signatur.json), die auch JavaScript prüft (discord/test/signatur397.mjs). „--neu“ schreibt sie neu."""
import base64, hashlib, itertools, json, os, re, shutil, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
D = tempfile.mkdtemp(); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
from tropfen import resources
from tropfen.app import jobs, stapel, umschluesseln as UM
from tropfen.core import aufteilen as A, filecheck as C, filecrypt as F, s2, signatur as S
from tropfen.core.codec import b32_qwertz_decode, b32_qwertz_encode
from tropfen.core.kdf import kdf_root, kdf_root2
from tropfen.core.keys import s3_secret
from tropfen.core.primitives import clear_secret_caches
from tropfen.core.s3 import s3_oeffnen, s3_seal
from tropfen.data import kontakte, signaturen as U, sync as Y, tresor
from tropfen.errors import CryptoError, DecodeError
from tropfen.core import kdf, s3 as S3
ECHT = kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT


def tempo(leicht: bool):
    """Die langsame Schlüsselableitung prüfen andere Tests; hier reicht eine leichte (die Vektoren und die Kommandozeile nehmen die echte)."""
    kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2 if leicht else ECHT
    clear_secret_caches()


tempo(True)
n = fails = 0


def ok(c, was):
    global n, fails
    n += 1; print(("PASS " if c else "FAIL ") + was); fails += not c


def fehler(f, *a, **k):
    try: f(*a, **k); return ""
    except (ValueError, CryptoError, DecodeError, RuntimeError, OSError, KeyError) as e: return str(e) or type(e).__name__


# ---------------------------------------------------------------- Ed25519 gegen RFC 8032 (7.1, Test 1–3)
RFC = [("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60", "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
       ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb", "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
       ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7", "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
        "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a")]
ok(all(S.oeffentlich(bytes.fromhex(g)).hex() == pk and S._sign(bytes.fromhex(m), S._paar(bytes.fromhex(g))[1])[:64].hex() == sig for g, pk, m, sig in RFC), "Ed25519: die drei Beispiele aus RFC 8032")

G, G2 = b"\x11" * 32, b"\x22" * 32; PK, PK2 = S.oeffentlich(G).hex(), S.oeffentlich(G2).hex()
bind = S.bindung(b"w" * 64, b"d" * 64); h = hashlib.sha512(b"x").digest(); b = S.unterschreiben(G, S.NACHRICHT, bind, h, 1_800_000_000_123)
ok(len(b) == 102 and S.pruefen(b, S.NACHRICHT, bind, h) == {"pk": PK, "zeit": 1_800_000_000_123, "ok": True}, "unterschreiben und prüfen, mit Zeit")
ok(not any(S.pruefen(b, *x)["ok"] for x in ((S.DATEI, bind, h), (S.NACHRICHT, S.bindung(b"w" * 64), h), (S.NACHRICHT, S.bindung(b"v" * 64, b"d" * 64), h), (S.NACHRICHT, bind, h[::-1])))
   and not any(S.pruefen(b[:i] + bytes([b[i] ^ 1]) + b[i + 1:], S.NACHRICHT, bind, h)["ok"] for i in range(102)), "andere Art, Stufe, anderer Schlüsselbund, Inhalt oder ein verändertes Bit: falsch")
null = b[:6] + bytes([1]) + bytes(31) + bytes([1]) + bytes(63)      # Punkt kleiner Ordnung: gälte sonst für jeden Inhalt
ok(not S.pruefen(null, S.NACHRICHT, bind, h)["ok"] and re.fullmatch(r"([0-9A-F]{4}-){5}[0-9A-F]{4}", S.kennung(PK)) and S.kennung(PK) == S.kennung(bytes.fromhex(PK)) != S.kennung(PK2),
   "ausgeartete Schlüssel gelten nie; Kennung in Vierergruppen")

# ---------------------------------------------------------------- Nachrichten
P = dict(in_fmt="auto", master1="Anna-S1 ÄÖÜ", master2="Kätzchen 2", master3="drei×Drei", extra3=b"\x07" * 64, cal_active=False, cal_ts=None, inv=False, rev=False)
auf = lambda c, **k: jobs.decode_auto(dict(P, raw=c, **k))
codes = {}
for u in (2, 3):
    codes[u] = c = jobs.encode_job(dict(P, raw="Hallo Teng, bis morgen um acht. äöü €", until=u, unterschrift=G))["code"]; r = auf(c)
    ok(r["plain"] == "Hallo Teng, bis morgen um acht. äöü €" and r["unterschrift"]["ok"] and r["unterschrift"]["pk"] == PK and abs(r["unterschrift"]["zeit"] / 1000 - time.time()) < 60
       and PK not in c, f"Nachricht Stufe {u}: Text und Unterschrift kommen an")
ok(auf(jobs.encode_job(dict(P, raw="ohne", until=2))["code"])["unterschrift"] is None and auf(jobs.encode_job(dict(P, raw="S1", until=1, unterschrift=G))["code"])["unterschrift"] is None,
   "ohne Unterschrift und bei Stufe 1: keine")
z = jobs.encode_job(dict(P, raw="mit Schichten", until=3, unterschrift=G, zusatz=1))["code"]; ok(auf(z)["unterschrift"]["ok"] and auf(z)["zusatz"] == 1, "zusammen mit den Zusatz-Schichten")


def umpacken(code, von, nach, stufe_nach):
    """Ein Empfänger (kennt beide Schlüsselbunde) schickt eine unterschriebene Nachricht weiter, als wäre sie dafür geschrieben."""
    roh = b32_qwertz_decode(code); w = lambda x: kdf_root2(x["master2"], x["master1"])
    if F.fehlerschutz and len(roh) > 400: roh = s3_oeffnen(roh, s3_secret(von["master3"], von["extra3"]))[0]
    c1, sig, _ang = s2.s2_oeffnen(roh, w(von)); neu = s2.s2_seal(c1, w(nach), sig)
    return b32_qwertz_encode(s3_seal(neu, s3_secret(nach["master3"], nach["extra3"])) if stufe_nach == 3 else neu)


andere = dict(P, master2="für Carla"); drei = dict(P, master3="anderes S3")
c = umpacken(codes[2], P, andere, 2); r = jobs.decode_auto(dict(andere, raw=c)); ok(r["plain"].startswith("Hallo Teng") and r["unterschrift"]["ok"] is False and r["unterschrift"]["pk"] == PK, "weitergeschickt unter einem anderen Schlüsselbund: lesbar, aber die Unterschrift ist falsch")
c = umpacken(codes[3], P, drei, 3); r = jobs.decode_auto(dict(drei, raw=c)); ok(r["unterschrift"]["ok"] is False, "auch wenn nur S3 anders ist")
c = umpacken(codes[2], P, P, 3); ok(auf(c)["unterschrift"]["ok"] is False, "S2-Nachricht nachträglich in S3 gesteckt: falsch")
c = umpacken(codes[3], P, P, 3); ok(auf(c)["unterschrift"]["ok"] is True, "derselbe Schlüsselbund, dieselbe Stufe: bleibt richtig (die Zeit zeigt, von wann sie ist)")
roh = b32_qwertz_decode(codes[2]); ok("S2" in fehler(auf, b32_qwertz_encode(roh[:-1] + bytes([roh[-1] ^ 1]))), "verändert: gar nicht erst lesbar")
laengen = {len(b32_qwertz_decode(jobs.encode_job(dict(P, raw="a" * i, until=2, unterschrift=x))["code"])) % 64 for i in (1, 9, 30) for x in (None, G)}; ok(laengen == {40}, "von außen nicht zu sehen: gleiche 64er-Schritte mit und ohne")

# ---------------------------------------------------------------- Dateien
W = os.path.join(D, "dateien"); os.makedirs(W); K = ("a1", "a2", "a3", b"x"); N = ("n1", "n2", "n3", None)
resources.FILE_CHUNK, CHUNK = 1 << 16, resources.FILE_CHUNK


def lese(p, k=K):
    ziel = os.path.join(W, "aus.bin"); i = F.decrypt_file(p, None, k[1], k[2], k[3], dst=ziel, master1=k[0], extract_folder=False)
    with open(ziel, "rb") as f: return f.read(), i


daten = {"leer.txt": b"", "klein.txt": b"Hallo " * 9, "block.bin": os.urandom(1 << 16), "gross.bin": os.urandom(300_000), "text.txt": b"abc\n" * 90_000}
gut = []
for name, d in daten.items():
    q = os.path.join(W, name); open(q, "wb").write(d)
    for sch, teile, zus in ((0, 0, 0), (1, 0, 1), (2, 100_000, 0)):
        i = F.encrypt_file(q, q + ".trpf", *K, schutz=sch, teile=teile, zusatz=zus, unterschrift=G); inhalt, r = lese(i["path"]); p = C.pruefen(i["path"], [("A", *K)])
        gut.append(inhalt == d and r["unterschrift"]["ok"] and r["unterschrift"]["pk"] == PK and p["zustand"] == "ok" and p["unterschrift"]["ok"] and p["bloecke"] == -(-len(d) // (1 << 16)))
        for t in i["teile"] or [i["path"]]: os.remove(t)
ok(all(gut) and len(gut) == 15, "Dateien: leer, klein, genau ein Block, viele Blöcke, gepackt – je mit Fehlerschutz, Teilen, Zusatz-Schichten")
q = os.path.join(W, "gross.bin"); t = q + ".trpf"; F.encrypt_file(q, t, *K, unterschrift=G); F.encrypt_file(q, t + "0", *K)
ok(lese(t + "0")[1]["unterschrift"] is None and C.pruefen(t + "0", [("A", *K)])["unterschrift"] is None, "ohne Unterschrift: keine")
roh = open(t, "rb").read(); open(t + "x", "wb").write(roh.replace(roh[-60:-50], bytes(10))); ok("beschädigt" in fehler(lese, t + "x"), "Unterschrift am Ende beschädigt: nichts gespeichert")
p = C.pruefen(t + "x", [("A", *K)]); ok(p["zustand"] == "beschaedigt" and p["unterschrift"] is None, "„Prüfen“ sagt es auch")
r = C.retten(t + "x", W, ("A", *K)); ok(open(r["path"], "rb").read() == daten["gross.bin"] and r["verloren"] == 0, "„Retten“: der Inhalt ist ganz, die Unterschrift gehört nicht dazu")


def faelschen(ziel, **anders):
    """Datei neu bauen, wie es jemand mit dem Schlüsselbund könnte: gleiche Unterschrift, anderer Inhalt."""
    orig = S.unterschreiben; S.unterschreiben = lambda *a, **k: anders["block"]
    try: F.encrypt_file(anders["src"], ziel, *anders.get("k", K), unterschrift=G)
    finally: S.unterschreiben = orig


kopf = None
with F.lesen(t) as f:
    kopf = F.read_header(f); KK = F._schluessel_zu(kopf, *K); ok(F.unterzeichner(f, kopf, KK) == PK, "wer unterschrieben hat, steht im letzten Block")
    f.seek(len(kopf.head)); i = 0
    while True:
        l = int.from_bytes(f.read(4), "big")
        if not l: break
        letzter = f.read(l); i += 1
    block = F._open_block(KK, kopf.n2, i - 1, True, letzter, hashlib.sha512(F._CTX + b"/head|" + kopf.head).digest()[:32])[len(F.SIEGEL):]
q2 = os.path.join(W, "anders.bin"); open(q2, "wb").write(daten["gross.bin"][:-1] + b"!"); faelschen(t + "f", src=q2, block=block); inhalt, r = lese(t + "f")
ok(r["unterschrift"] == {"pk": PK, "zeit": r["unterschrift"]["zeit"], "ok": False}, "Unterschrift an einen anderen Inhalt gehängt: falsch")
os.utime(q, (1, os.path.getmtime(q))); faelschen(t + "f", src=q, block=block); gleich = lese(t + "f")[1]["unterschrift"]["ok"]
faelschen(t + "f", src=q, block=block, k=N); ok(gleich and lese(t + "f", N)[1]["unterschrift"]["ok"] is False, "gleiche Datei unter einem anderen Schlüsselbund: falsch (im selben bleibt sie richtig)")

u = F.umschluesseln(t, t + "n", K, N, unterschrift=G); ok(u["unterschrift_weg"] is None and lese(t + "n", N)[1]["unterschrift"] | {"zeit": 0} == {"pk": PK, "zeit": 0, "ok": True}, "neuer Schlüsselbund: die eigene Unterschrift wird neu gesetzt")
u = F.umschluesseln(t, t + "n", K, N, unterschrift=G2); ok(u["unterschrift_weg"] == PK and lese(t + "n", N)[1]["unterschrift"] is None and lese(t + "n", N)[0] == daten["gross.bin"], "eine fremde fällt weg, und das Ergebnis sagt es")
ok("stimmt nicht" in fehler(F.umschluesseln, t + "f", t + "n2", N, K, unterschrift=G) and not os.path.exists(t + "n2"), "falsche Unterschrift: Umschlüsseln lässt die Datei, wie sie ist")
os.makedirs(os.path.join(W, "o", "u")); open(os.path.join(W, "o", "u", "a.txt"), "w").write("A"); r = stapel.verschluesseln([os.path.join(W, "o"), q], W, *K, unterschrift=G); r2 = stapel.entschluesseln([z for _q, z in r["fertig"]], W, [("", *K)])
ok(len(r2["unterschriften"]) == 2 and all(x["ok"] and x["pk"] == PK for x in r2["unterschriften"].values()), "Ordner und mehrere Dateien auf einmal: alle unterschrieben")
r = UM.umschluesseln([r["fertig"][1][1]], ("", *N), [("alt", *K)], 0, G2); ok(len(r["fertig"]) == 1 == len(r["ohne"]), "Umschlüsseln über die Anwendung zählt weggefallene Unterschriften")
b = F.encrypt_bytes(b"klein", "x.txt", *K, unterschrift=G); open(t + "b", "wb").write(b); ok(lese(t + "b")[1]["unterschrift"]["ok"], "auch Dateien, die im Bild versteckt werden (im Speicher)")
resources.FILE_CHUNK = CHUNK

# ---------------------------------------------------------------- Ablage, Schutz, Sync
a_, b_, o_ = [os.path.join(D, x) for x in "abo"]; fa, fb = os.path.join(a_, "schluesselbuende"), os.path.join(b_, "schluesselbuende"); os.makedirs(a_); os.makedirs(b_); os.makedirs(o_)
ok(U.laden(fa) == {"ich": None, "bekannt": {}} and not U.vorhanden(fa) and U.geheim(fa) is None, "am Anfang: nichts")
pk = U.anlegen(fa); U.merken(PK, "Anna", folder=fa); ok(S.oeffentlich(U.geheim(fa)).hex() == pk and U.laden(fa)["bekannt"] == {PK: {"name": "Anna", "verglichen": False}}, "anlegen und merken")
ok("eigene" in fehler(U.merken, pk, "ich", folder=fa) and "schon" in fehler(U.merken, PK2, "anna", folder=fa) and "keine Unterschrift" in fehler(U.merken, "xyz", "Bert", folder=fa), "eigene, doppelter Name, Unsinn: klare Meldung")
erg = {"pk": PK, "zeit": 1_800_000_000_000, "ok": True}; z = lambda e, f=fa: U.zeile(e, f)
ok(z(erg)[1] == "warn" and "Anna" in z(erg)[0] and S.kennung(PK) in z(erg)[0] and (U.merken(PK, "Anna", True, fa) and z(erg)[1] == "ok") and z(dict(erg, pk=pk))[0].startswith("Von dir")
   and z(dict(erg, pk=PK2))[1] == "warn" and S.kennung(PK2) in z(dict(erg, pk=PK2))[0] and z(dict(erg, ok=False))[1] == "err" and "angeblich Anna" in z(dict(erg, ok=False))[0] and z(None) == ("", ""), "Sätze: bekannt, verglichen, von dir, unbekannt, falsch")
ok(U.zusammen([erg, erg, dict(erg, pk=PK2)], 5, fa)[1] == "warn" and "3 von 5" in U.zusammen([erg, erg, dict(erg, pk=PK2)], 5, fa)[0] and "Anna (2)" in U.zusammen([erg, erg, dict(erg, pk=PK2)], 5, fa)[0]
   and U.zusammen([erg, dict(erg, ok=False)], 2, fa)[1] == "err" and U.zusammen([erg], 1, fa) == z(erg) and U.zusammen([], 3, fa) == ("", ""), "Satz für viele Dateien")
Y.KDF_T, Y.KDF_M, PW = 1, 8192, "treppe-wolke-geige-salz-mond"; ort = Y.FolderTarget(o_); kontakte.save("Bert", "1", "2", "3", "", folder=fa)
r = Y.sync_once(ort, PW, fa); ok(r["eintraege"] == 1 and (Y.sync_once(ort, PW, fb), U.laden(fa) == U.laden(fb))[1] and kontakte.list_all(fb)[0][0] == "Bert", "Geräte-Sync: Unterschriften und Schlüsselbunde sind auf dem zweiten Gerät")
ok(not Y.sync_once(ort, PW, fa)["hochgeladen"] and not Y.sync_once(ort, PW, fb)["hochgeladen"], "nichts geändert: nichts hochgeladen")
U.merken(PK, "Anna Maria", folder=fb); U.merken(PK2, "Dora", True, fb); Y.sync_once(ort, PW, fb); Y.sync_once(ort, PW, fa)
ok(U.laden(fa)["bekannt"] == {PK: {"name": "Anna Maria", "verglichen": True}, PK2: {"name": "Dora", "verglichen": True}}, "umbenannt und neu gemerkt: wandert")
U.vergessen(PK2, fa); U.loeschen(fa); Y.sync_once(ort, PW, fa); Y.sync_once(ort, PW, fb); ok(U.laden(fb)["ich"] is None and list(U.laden(fb)["bekannt"]) == [PK], "gelöscht: auf dem anderen Gerät auch")
pk = U.anlegen(fb); Y.sync_once(ort, PW, fb); Y.sync_once(ort, PW, fa); ok(S.oeffentlich(U.geheim(fa)).hex() == pk, "wieder angelegt: kommt zurück")
p = os.path.join(a_, U.DATEI); gut = open(p, "rb").read(); open(p, "wb").write(b"{kaputt"); ok("beschädigt" in fehler(U.laden, fa), "Datei beschädigt: klare Meldung")
Y.sync_once(ort, PW, fa); Y.sync_once(ort, PW, fb); ok(U.geheim(fb) is not None and len(U.laden(fb)["bekannt"]) == 1 and open(p, "rb").read() == b"{kaputt", "beschädigt gilt beim Abgleich nicht als gelöscht, und nichts wird überschrieben")
open(p, "wb").write(gut); state = Y.unseal(open(os.path.join(o_, Y.FILE_NAME), "rb").read(), PW)
schlecht = json.loads(json.dumps(state)); iid = Y._u_id(PK); schlecht["items"][iid]["wert"]["pk"] = PK2; schlecht["items"][Y.U_ICH]["wert"]["geheim"] = "AAAA"; schlecht["items"]["bund:x"] = dict(schlecht["items"][iid], k="bund")
ok(not any(i in Y.check_state(schlecht)["items"] for i in (iid, Y.U_ICH, "bund:x")) and len(Y.check_state(state)["items"]) == len(state["items"]), "falsche Einträge im Tresor werden weggelassen")
ok(all(it["k"] == "bund" for i, it in state["items"].items() if i.startswith("bund:")) and Y.fassung_vergleich(Y.fassungen(fa)[0]["id"], PW, fa)["gleich"] >= 0, "ältere Fassungen: stören sich nicht an Unterschriften")
tresor.KDF_T, tresor.KDF_M = 1, 8192; vor = U.laden(fa); tresor.einrichten(a_, passwort=PW); ok(U.laden(fa) == vor and not os.path.exists(p) and b"geheim" not in b"".join(open(os.path.join(a_, x), "rb").read() for x in os.listdir(a_) if x.endswith(".trpk")), "Schutz an: verschlüsselt abgelegt")
tresor.sperren(a_); ok("gesperrt" in fehler(U.laden, fa) and U.vorhanden(fa) and "gesperrt" in fehler(U.merken, PK2, "x", folder=fa) and z(erg)[1] == "warn", "gesperrt: nicht lesbar, und die Zeile nennt nur die Kennung")
tresor.oeffnen(PW, a_); U.merken(PK2, "Dora", folder=fa); tresor.ausschalten(a_); ok(len(U.laden(fa)["bekannt"]) == 2 and os.path.exists(p), "Schutz aus: wieder da")

# ---------------------------------------------------------------- Aufteilen
T = json.dumps({"name": "Anna", "s1_master": "Ä€漢😀 " * 40}, ensure_ascii=False); L = [A.lesen(x)[0] for x in A.aufteilen(T, 3, 5)]
ok(all(A.zusammensetzen([L[i] for i in c]) == T for c in itertools.permutations(range(5), 3)) and A.zusammensetzen(L) == T, "3 von 5: jede Auswahl und Reihenfolge")
ok(all(A.zusammensetzen([A.lesen(x)[0] for x in A.aufteilen(T, k, m)][-k:]) == T for k, m in ((2, 2), (2, 30), (30, 30), (7, 9))), "2 von 2 bis 30 von 30")
ok("noch 2 Teile" in fehler(A.zusammensetzen, L[:1]) and "noch ein Teil" in fehler(A.zusammensetzen, [L[0], L[1], L[1]]) and "kein Teil" in fehler(A.zusammensetzen, []), "zu wenige: sagt, wie viele fehlen (derselbe zählt nur einmal)")
fremd = [A.lesen(x)[0] for x in A.aufteilen(T, 3, 5)]; ok("verschiedenen" in fehler(A.zusammensetzen, [L[0], L[1], fremd[2]]) and "mehreren" in fehler(A.zusammensetzen, L[:3] + fremd[:3]) and A.zusammensetzen(L[:3] + fremd[:1]) == T, "Teile verschiedener Schlüsselbunde")
falsch = dict(L[2], werte=bytes(len(L[2]["werte"]))); ok("falsch" in fehler(A.zusammensetzen, [L[0], L[1], falsch]) and A.zusammensetzen([L[0], L[1], falsch, L[3]]) == T, "ein absichtlich falscher Teil fällt auf; mit einem mehr geht es trotzdem")
# mit k-1 Teilen passt JEDES Geheimnis gleich gut: für zwei Teile gibt es zu jedem Wert genau eine Gleichung
mal = {x: (A._mal(x), A._mal(A._mal(x)[x])) for x in (1, 2)}; teil = lambda s, a1, a2, x: s ^ mal[x][0][a1] ^ mal[x][1][a2]
ok(all(sum(teil(s, a1, a2, 1) == 7 and teil(s, a1, a2, 2) == 99 for a1 in range(256) for a2 in range(256)) == 1 for s in (0, 1, 77, 255)), "zwei von drei nötigen Teilen verraten nichts (jeder Wert passt gleich oft)")
eins = A.aufteilen(T, 2, 3)[0]; text = A.als_text(eins, 1, 3, 2, "ABCD-1234").decode("utf-8-sig")
ok(A.lesen(text) == A.lesen(eins) and A.lesen(eins.upper()) == A.lesen(eins) and "TEIL 1 VON 3" in text and len(A.lesen(text + text)) == 2 and A.dateiname(1, 3, "X") == "Tropfen-Teil 1 von 3 (X).txt", "als Textdatei mit Anleitung, auch zwei hintereinander und in Großbuchstaben")
ok(all("fehler" in A.lesen(x)[0] for x in (eins[:-9], eins[:20], eins[:50] + ("q" if eins[50] != "q" else "w") + eins[51:])) and A.lesen("nur Text") == [], "abgeschnitten oder ein Zeichen falsch: beschädigt")
ok(all(fehler(A.aufteilen, T, k, m) for k, m in ((1, 3), (4, 3), (2, 31), (0, 0))) and "zu groß" in fehler(A.aufteilen, os.urandom(20000).hex(), 2, 3), "unsinnige Zahlen und zu Großes: abgelehnt")

# ---------------------------------------------------------------- gespeicherte Vektoren (auch für JavaScript)
V = os.path.join(ROOT, "tests", "vectors", "signatur.json"); tempo(False)


def neu_vektoren():
    kr = {"s1_master": "Anna-S1 ÄÖÜ", "s2_master": "Kätzchen 2", "s3_master": "drei×Drei", "s3_zusatzschluessel": "Wolke 7"}
    from tropfen.core.keys import parse_extra
    x = parse_extra(kr["s3_zusatzschluessel"]); r1, r2 = kdf_root("S1", kr["s1_master"]), kdf_root2(kr["s2_master"], kr["s1_master"]); g3 = s3_secret(kr["s3_master"], x)
    q = dict(P, master1=kr["s1_master"], master2=kr["s2_master"], master3=kr["s3_master"], extra3=x); c1 = "Qwertz. S1-Text äß"
    dat = {}
    for name, inhalt, sch in (("notiz.txt", b"Hallo Welt. " * 30, 0), ("zufall.bin", hashlib.shake_256(b"v").digest(3000), 1), ("leer.bin", b"", 0)):
        dat[name] = {"trpf": base64.b64encode(F.encrypt_bytes(inhalt, name, kr["s1_master"], kr["s2_master"], kr["s3_master"], x, mtime=1_800_000_000, schutz=sch, unterschrift=G)).decode(), "sha256": hashlib.sha256(inhalt).hexdigest()}
    return {"geheim": G.hex(), "pk": PK, "kennung": S.kennung(PK), "root1": r1.hex(), "root2": r2.hex(), "s3_geheim": g3.hex(), "bindung2": S.bindung(r2).hex(), "bindung3": S.bindung(r2, g3).hex(), "zeit": 1_800_000_000_123,
            "inhalt": h.hex(), "block": S.unterschreiben(G, S.DATEI, S.bindung(r2, g3), h, 1_800_000_000_123).hex(), "c1": c1, "in_nachricht": S.in_nachricht(G, c1, r1, S.bindung(r2), 1_800_000_000_123).hex(), "bund": kr,
            "nachrichten": [{"stufe": u, "zusatz": zz, "text": tt, "code": jobs.encode_job(dict(q, raw=tt, until=u, unterschrift=G, zusatz=zz))["code"]} for u, zz, tt in ((2, 0, "Hallo Teng ✓"), (3, 0, "Zwei\nZeilen"), (3, 1, "mit Schichten"))],
            "dateien": dat, "aufteilen": {"text": T, "k": 3, "n": 5, "teile": A.aufteilen(T, 3, 5)}, "rfc8032": [list(x) for x in RFC]}


if "--neu" in sys.argv: json.dump(neu_vektoren(), open(V, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("Vektoren geschrieben")
v = json.load(open(V, encoding="utf-8")); x = {k: bytes.fromhex(v[k]) for k in ("geheim", "root1", "root2", "s3_geheim", "inhalt", "bindung2", "bindung3")}
ok(S.kennung(v["pk"]) == v["kennung"] and S.bindung(x["root2"]) == x["bindung2"] and S.bindung(x["root2"], x["s3_geheim"]) == x["bindung3"] and S.unterschreiben(x["geheim"], S.DATEI, x["bindung3"], x["inhalt"], v["zeit"]).hex() == v["block"]
   and S.in_nachricht(x["geheim"], v["c1"], x["root1"], x["bindung2"], v["zeit"]).hex() == v["in_nachricht"], "Vektoren: Kennung, Bindung, Unterschrift")
from tropfen.core.keys import parse_extra
kr = v["bund"]; q = dict(P, master1=kr["s1_master"], master2=kr["s2_master"], master3=kr["s3_master"], extra3=parse_extra(kr["s3_zusatzschluessel"]))
ok(all((r := jobs.decode_auto(dict(q, raw=m["code"])))["plain"] == m["text"] and r["unterschrift"]["ok"] and r["unterschrift"]["pk"] == v["pk"] and r["zusatz"] == m["zusatz"] for m in v["nachrichten"]), "Vektoren: Nachrichten")
gut = []
for name, m in v["dateien"].items():
    open(t + "v", "wb").write(base64.b64decode(m["trpf"])); i, r = lese(t + "v", (kr["s1_master"], kr["s2_master"], kr["s3_master"], q["extra3"])); gut.append(hashlib.sha256(i).hexdigest() == m["sha256"] and r["unterschrift"]["ok"] and r["name"] == name)
ok(all(gut), "Vektoren: Dateien"); ok(A.zusammensetzen([A.lesen(x)[0] for x in v["aufteilen"]["teile"][2:]]) == v["aufteilen"]["text"], "Vektoren: Teile eines Schlüsselbunds")

# ---------------------------------------------------------------- Kommandozeile
C_, umg = os.path.join(D, "cli"), dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [ROOT, os.environ.get("PYTHONPATH")])), PYTHONIOENCODING="utf-8"); os.makedirs(C_); umg["TROPFEN_CONFIG"] = os.path.join(C_, "einstellungen.json"); umg.pop("TROPFEN_TRESOR_PASSWORT", None)
sch = {"TROPFEN_MASTER1": "Anna-S1", "TROPFEN_MASTER2": "Anna-S2", "TROPFEN_MASTER3": "Anna-S3", "TROPFEN_ZUSATZ": "Wolke"}


def cli(*arg, ein=None, **mehr):
    r = subprocess.run([sys.executable, "-m", "tropfen.cli", *arg], capture_output=True, text=True, encoding="utf-8", env=dict(umg, **mehr), cwd=C_, input=ein); return r.returncode, r.stdout.strip(), r.stderr


r = cli("unterschrift", "--neu"); r2 = cli("unterschrift"); ok(r[0] == 0 == r2[0] and r[2].split("Kennung: ")[1].strip() in r2[1] and cli("unterschrift", "--neu")[0] == 1, "unterschrift --neu, auflisten, nicht aus Versehen ersetzen")
r = cli("verschluesseln", "--stufe", "2", "--text", "Hallo", "--unsicher", **sch); r2 = cli("entschluesseln", "--text", r[1], **sch); ok(r2[1] == "Hallo" and "Von dir unterschrieben" in r2[2], "Text: unterschreibt von selbst und sagt, von wem")
r = cli("verschluesseln", "--stufe", "2", "--text", "Hallo", "--unterschreiben", "aus", "--unsicher", **sch); ok("unterschrieben" not in cli("entschluesseln", "--text", r[1], **sch)[2], "--unterschreiben aus")
fr = jobs.encode_job(dict(P, raw="von Bert", until=2, unterschrift=G2, master1="Anna-S1", master2="Anna-S2"))["code"]; r = cli("entschluesseln", "--text", fr, **sch); m = re.search(r"--merken ([0-9a-f]{64})", r[2]); ok(m and m[1] == PK2 and cli("unterschrift", "--merken", m[1], "--name", "Bert", "--verglichen")[0] == 0
   and "Unterschrieben von Bert" in cli("entschluesseln", "--text", fr, **sch)[2], "unbekannt: zeigt den Befehl zum Merken, danach den Namen")
open(os.path.join(C_, "a.txt"), "w").write("A" * 99); r = cli("datei-verschluesseln", "a.txt", "--unsicher", **sch); r2 = cli("datei-entschluesseln", "a.txt.trpf", "--ziel", "b.txt", **sch); r3 = cli("pruefen", "a.txt.trpf", **sch)
ok("unterschrieben" in r[2] and "Von dir" in r2[2] and "Von dir" in r3[2] and r3[0] == 0, "Dateien: verschlüsseln, entschlüsseln, prüfen")
r = cli("bund-aufteilen", "--teile", "4", "--noetig", "2", **sch); teile = r[1].splitlines(); r2 = cli("bund-zusammensetzen", teile[3], teile[0], "--name", "Anna"); r3 = cli("entschluesseln", "--text", fr, "--bund", "Anna")
ok(len(teile) == 4 and r2[0] == 0 and r3[1] == "von Bert" and cli("bund-zusammensetzen", teile[1], "--name", "X")[0] == 1 and cli("bund-zusammensetzen", *teile, "--name", "anna")[0] == 1, "Schlüsselbund aufteilen und wieder zusammensetzen")
r = cli("bund-zusammensetzen", *teile, "--name", "anna", "--ueberschreiben"); ok(r[0] == 0 and "überschrieben" in cli("papierkorb")[1], "ersetzen nur ausdrücklich, der alte liegt im Papierkorb")
os.environ["TROPFEN_CONFIG"] = umg["TROPFEN_CONFIG"]; tresor.einrichten(C_, passwort=PW)
ok("geschützt" in cli("entschluesseln", "--text", fr, "--bund", "Anna")[2] and cli("entschluesseln", "--text", fr, "--bund", "Anna", TROPFEN_TRESOR_PASSWORT=PW)[1] == "von Bert" and "stimmt nicht" in cli("unterschrift", TROPFEN_TRESOR_PASSWORT="falsch")[2]
   and "--unterschreiben aus" in cli("verschluesseln", "--text", "x", "--unsicher", **sch)[2], "geschützte Schlüsselbunde: mit dem Passwort aus der Umgebung geht auch die Kommandozeile")
shutil.rmtree(D)
print(f"\n{'ALLE ' + str(n) + ' OK' if not fails else str(fails) + ' FEHLER'}"); sys.exit(1 if fails else 0)
