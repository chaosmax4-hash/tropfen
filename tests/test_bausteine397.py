"""Bausteine der Oberfläche mit ECHTEM Tk (3.9.7) – alles, was man sofort sieht, wenn es nicht stimmt:
     Zeilen brechen um, statt Knöpfe abzuschneiden · Beschriftung und Feld bleiben zusammen · Maße auf Bildschirmen mit Skalierung ·
     das Mausrad rollt die Seite und verstellt keine Auswahlliste · Touchpad (Tk 9) · lange Texte passen in Knöpfe und Fenster.
   Dazu zwei stille Fehler von früher: Ziehen und Ablegen (falsche tkdnd-Fassung) und der Ton im Linux-Paket (PortAudio aus dem Paket).
   Braucht tkinter und einen Bildschirm (Linux: xvfb-run -a python tests/test_bausteine397.py)."""
import ctypes.util, os, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
fails, SKALIERT = 0, sys.argv[1:] == ["225"]                             # „225“: ruft sich der Test selbst auf (Bildschirm bei 225 %)


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


def fertig(): print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)


# ------------------------------------------------------------ ohne Bildschirm: Ziehen und Ablegen, Ton
from tropfen import deps
from tropfen.gui import winshell
if not SKALIERT:
  with tempfile.TemporaryDirectory() as d:
      for n in ("linux-x64", "linux-arm64", "win-x64", "win-x86", "win-arm64", "osx-x64", "osx-arm64", "osx-arm64-tcl9"): os.mkdir(os.path.join(d, n))
      faelle = {("linux", "x86_64", 8): "linux-x64", ("linux", "aarch64", 8): "linux-arm64", ("win", "win-amd64", 8): "win-x64", ("win", "win32", 8): "win-x86",
                ("win", "win-arm64", 8): "win-arm64", ("osx", "arm64", 8): "osx-arm64", ("osx", "x86_64", 8): "osx-x64", ("osx", "arm64", 9): "osx-arm64-tcl9",
                ("linux", "x86_64", 9): "", ("linux", "riscv128", 8): ""}
      ist = {k: os.path.basename(winshell.tkdnd_ordner(d, k[2], k[0], k[1])) for k in faelle}
      ok(ist == faelle, "Ziehen und Ablegen: immer die tkdnd-Fassung für dieses System, diesen Prozessor und dieses Tcl – oder keine")
      try:
          import tkinterdnd2
          ok(bool(winshell.tkdnd_ordner(os.path.join(os.path.dirname(tkinterdnd2.__file__), "tkdnd"), 8)), "das echte Paket hat eine Fassung für diesen Rechner")
      except ImportError: print("(tkinterdnd2 ist hier nicht installiert)")
if sys.platform.startswith("linux") and not SKALIERT:
    with tempfile.TemporaryDirectory() as d:
        so, alt, meipass = os.path.join(d, "libportaudio.so.2"), ctypes.util.find_library, getattr(sys, "_MEIPASS", None)
        try:
            sys._MEIPASS = d
            ctypes.util.find_library = leer = lambda name: None
            deps._portaudio_mitgebracht(); ok(ctypes.util.find_library is leer, "Ton: ohne Bibliothek im Paket ändert sich nichts")
            open(so, "wb").close(); deps._portaudio_mitgebracht(); deps._portaudio_mitgebracht()
            ok(ctypes.util.find_library("portaudio") == so and ctypes.util.find_library("c") is None, "Ton: fehlt PortAudio im System, kommt es aus dem Paket (nur PortAudio)")
            ctypes.util.find_library = lambda name: "/usr/lib/eigene.so"
            deps._portaudio_mitgebracht(); ok(ctypes.util.find_library("portaudio") == "/usr/lib/eigene.so", "Ton: die Bibliothek des Systems hat Vorrang")
        finally:
            ctypes.util.find_library = alt
            if meipass is None: del sys._MEIPASS
            else: sys._MEIPASS = meipass

try:
    import tkinter as tk
    from tkinter import ttk
    w = tk.Tk()
except Exception as e:                                                # kein tkinter oder kein Bildschirm
    print(f"Rest ÜBERSPRUNGEN: echtes Tk nicht nutzbar ({type(e).__name__}: {e})")
    fertig()
from tropfen.gui import bausteine as B, mass, theme
theme.start(w, "light", 1.0)
w.geometry("900x700+20+20"); w.update()
print(f"(Tk {tk.TkVersion}, Bildschirm-Faktor {mass.faktor():.2f})")


def lage(x): return x.winfo_x(), x.winfo_y(), x.winfo_width(), x.winfo_height()


if SKALIERT:                                                             # Tengs Bildschirm: 3840 × 2160 bei 225 %
    k = ttk.Frame(w); b = ttk.Button(k, text="X"); b.pack(padx=(8, 0), pady=4); info = b.pack_info(); l = ttk.Label(k, text="Text", wraplength=100)
    zahlen = [int(x) for x in str(info["padx"]).strip("()").replace(",", " ").split()]
    ok(mass.faktor() == 2.25 and mass.px(16) == 36 and int(str(info["pady"])) == 9 and zahlen == [18, 0], f"Abstände wachsen mit (pady {info['pady']}, padx {info['padx']})")
    ok(int(str(l.cget("wraplength"))) == 225, "Umbruchbreite wächst mit")
    fe = tk.Toplevel(w); mass.groesse(fe, 5000, 5000, mindest=(4000, 4000)); w.update(); fe.update()
    ok(fe.winfo_width() <= w.winfo_screenwidth() and fe.winfo_height() <= w.winfo_screenheight() and fe.minsize()[0] <= w.winfo_screenwidth(), f"ein Fenster wird nie größer als der Bildschirm ({fe.winfo_width()} × {fe.winfo_height()})")
    w.destroy(); fertig()

# ------------------------------------------------------------ Zeilen, die umbrechen
rahmen = ttk.Frame(w); rahmen.place(x=0, y=0, width=800, height=300)
f = B.Fluss(rahmen); f.pack(fill="x")
knoepfe = [f.dazu(ttk.Button(f, text=t)) for t in ("Verschlüsseln", "Entschlüsseln", "Leeren")]
schild = f.dazu(ttk.Label(f, text="Schutz:"), mit=True)
wahl = f.dazu(ttk.Combobox(f, values=["S1", "S1 + S2 + S3"], state="readonly", width=16)); wahl.set("S1 + S2 + S3")
hilfe = f.dazu(ttk.Button(f, text="Hilfe"), rechts=True)
alle = knoepfe + [schild, wahl, hilfe]
w.update()
breit = {str(x): lage(x) for x in alle}
ok(len({breit[str(x)][1] + breit[str(x)][3] // 2 for x in alle}) <= 2 and lage(hilfe)[0] + lage(hilfe)[2] in range(798, 801), "genug Platz: alles in einer Zeile, der letzte Knopf rechts außen")
ueber = lambda: [x for x in alle if lage(x)[0] < 0 or lage(x)[0] + lage(x)[2] > rahmen.winfo_width() + 1]
for breite in (560, 420, 300, 200):
    rahmen.place_configure(width=breite); w.update(); w.update()
    s, c = lage(schild), lage(wahl)
    ok(not ueber() and abs((s[1] + s[3] / 2) - (c[1] + c[3] / 2)) <= 2 and s[0] < c[0], f"{breite} Pixel: nichts abgeschnitten, „Schutz:“ steht noch neben seiner Auswahl")
paare = [(a, b) for i, a in enumerate(alle) for b in alle[i + 1:]]
def stoesst(a, b): (ax, ay, ab, ah), (bx, by, bb, bh) = lage(a), lage(b); return ax < bx + bb and bx < ax + ab and ay < by + bh and by < ay + ah
ok(not any(stoesst(a, b) for a, b in paare), "schmal: nichts liegt übereinander")
hoch = f.winfo_height(); f.weg(knoepfe[2]); f.weg(schild); f.weg(wahl); w.update(); w.update()
ok(not knoepfe[2].winfo_ismapped() and f.winfo_height() < hoch, "Ausblenden: der Platz wird frei")
f.zeigen(schild); f.zeigen(wahl); f.zeigen(knoepfe[2]); rahmen.place_configure(width=800); w.update(); w.update()
ok({str(x): lage(x) for x in alle} == breit, "wieder eingeblendet und breit: alles genau wie am Anfang")

# ------------------------------------------------------------ Maße bei Skalierung
if sys.platform != "darwin":                                             # der Mac skaliert selbst
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "225"], capture_output=True, env={**os.environ, "TROPFEN_SKALIERUNG": "2.25", "PYTHONIOENCODING": "utf-8"}, timeout=120)
    aus = r.stdout.decode("utf-8", "replace"); print("".join("   225 %: " + z + "\n" for z in aus.splitlines() if z[:4] in ("PASS", "FAIL")), end="")
    ok(r.returncode == 0 and aus.count("PASS") == 3, "Bildschirm mit 225 % (4K): alle Maße wachsen mit" + ("" if r.returncode == 0 else " – " + r.stderr.decode("utf-8", "replace")[-400:]))

# ------------------------------------------------------------ Mausrad und Touchpad
seite = ttk.Frame(w); seite.place(x=0, y=310, width=600, height=300)
innen, leinwand = B.roller(seite)
liste = ttk.Combobox(innen, values=["Eins", "Zwei", "Drei"], state="readonly"); liste.set("Zwei"); liste.pack()
zahl = ttk.Spinbox(innen, from_=1, to=9); zahl.set(5); zahl.pack()
for i in range(60): ttk.Label(innen, text=f"Zeile {i}").pack()
w.update(); w.update()
stand = lambda: leinwand.canvasy(0)
gerollt = []
def rollen(e): gerollt.append(e); B.rad(leinwand, e)
B.rad_binden(w, rollen)
linux = sys.platform.startswith("linux") and tk.TkVersion < 8.7        # älteres Tk unter Linux: das Rad kommt als Taste 4 und 5
def drehen(ziel, runter=True):
    if linux: ziel.event_generate("<Button-5>" if runter else "<Button-4>")
    else: ziel.event_generate("<MouseWheel>", delta=-120 if runter else 120)
    w.update()
drehen(innen); eine = stand()
ok(abs(eine - mass.px(60)) <= 1, f"eine Raste rollt {eine:.0f} Pixel weit")
drehen(innen, False); ok(stand() == 0, "und wieder zurück")
for _ in range(3): drehen(liste); drehen(zahl)
ok(liste.get() == "Zwei" and str(zahl.get()) == "5" and stand() > 0, "Mausrad über einer Auswahlliste: die Seite rollt, die Auswahl bleibt")
leinwand.yview_moveto(0); w.update()
for _ in range(200): drehen(innen)
ende = stand(); drehen(innen)
ok(stand() == ende and leinwand.yview()[1] >= 0.999, "am Ende bleibt die Seite stehen")
if tk.TkVersion >= 9:
    leinwand.yview_moveto(0); w.update(); vorher = len(gerollt)
    innen.event_generate("<TouchpadScroll>", delta=(-37) & 0xFFFF); w.update()
    ok(abs(stand() - 37) <= 1 and len(gerollt) == vorher + 1 and not B.hinauf(gerollt[-1]), f"Touchpad: rollt genau so weit wie die Finger ({stand():.0f} Pixel)")
    innen.event_generate("<TouchpadScroll>", delta=20); w.update()
    ok(abs(stand() - 17) <= 1 and B.hinauf(gerollt[-1]), "Touchpad: zurück geht es genauso")
    innen.event_generate("<TouchpadScroll>", delta=(5 << 16)); w.update(); ok(len(gerollt) == vorher + 2, "Touchpad: seitliches Wischen rollt die Seite nicht")
class Ereignis:
    def __init__(self, **kw): self.__dict__.update(kw)
ok(B.hinauf(Ereignis(num=4, delta=0)) and not B.hinauf(Ereignis(num=5, delta=0)) and B.hinauf(Ereignis(num="??", delta=120)) and not B.hinauf(Ereignis(num="??", delta=-1)), "Richtung stimmt bei jeder Art von Mausrad")

# ------------------------------------------------------------ Fenster
fe = B.Fenster(w, "Probe", 420)
SATZ = "Ein langer Satz, der im schmalen Fenster umbrechen muss, damit nichts am Rand verschwindet. "
satz = B.text(fe.innen, SATZ * 3); satz.pack(fill="x")
knopfreihe = B.knopfzeile(fe.innen, ("Abbrechen", fe.destroy, "rechts"), ("Weiter", fe.destroy, "haupt"))["Weiter"].master
for _ in range(100):                                                   # ein ausgelasteter Rechner zeigt das Fenster etwas später
    w.update(); time.sleep(0.03)
    if _ > 5 and fe.winfo_viewable(): break
teile = []
def sammeln(x):
    teile.append(x)
    for y in x.winfo_children(): sammeln(y)
sammeln(fe)
rechts, unten = fe.winfo_rootx() + fe.winfo_width(), fe.winfo_rooty() + fe.winfo_height()
ok(fe.winfo_viewable() and all(x.winfo_rootx() + x.winfo_width() <= rechts and x.winfo_rooty() + x.winfo_height() <= unten for x in teile if x.winfo_ismapped()), "neues Fenster: der Text bricht um, alle Knöpfe sind zu sehen")
ok(satz.winfo_height() >= satz.winfo_reqheight() and satz.winfo_y() + satz.winfo_height() <= knopfreihe.winfo_y(), "der Text steht ganz da, seine letzte Zeile liegt nicht unter den Knöpfen")
fe.destroy()
fe = B.Fenster(w, "Probe zum Rollen", 420, rollen=True); texte = [B.text(fe.innen, SATZ * 2) for _ in range(3)]
for x in texte: x.pack(fill="x", pady=4)
for _ in range(100):
    w.update(); time.sleep(0.03)
    if _ > 5 and fe.winfo_viewable(): break
ok(fe.leinwand.yview() == (0.0, 1.0) and all(x.winfo_height() >= x.winfo_reqheight() for x in texte), f"kurzer Inhalt in einem Fenster zum Rollen: alles zu sehen, keine Leiste ({fe.winfo_width()} × {fe.winfo_height()})")
fe.destroy()

# ------------------------------------------------------------ einfache Fragen (statt der grauen Fenster von tkinter mit „Cancel“)
from tkinter import simpledialog
ok(simpledialog.askstring.__module__ == simpledialog.askinteger.__module__ == "tropfen.gui.bausteine", "Fragen öffnen ein Fenster im Aussehen des Programms")
def beantworten(tun, fragen):
    """Die Frage öffnen und kurz darauf „tun“ mit ihrem Fenster, dem Feld und den Knöpfen ausführen."""
    gesehen = []
    def los():
        t = [x for x in w.winfo_children() if isinstance(x, tk.Toplevel) and x.winfo_viewable()][-1]; teile.clear(); sammeln(t)
        knoepfe = {str(x.cget("text")): x for x in teile if x.winfo_class() == "TButton"}; feld = next(x for x in teile if x.winfo_class() == "TEntry")
        gesehen.extend(knoepfe); tun(t, feld, knoepfe)
    w.after(500, los); return fragen(), gesehen
def tippen(feld, s): feld.delete(0, "end"); feld.insert(0, s)
r, k = beantworten(lambda t, f, k: (tippen(f, "Änne"), k["OK"].invoke()), lambda: simpledialog.askstring("Neuer Schlüsselbund", "Für wen ist er?", parent=w))
ok(r == "Änne" and k == ["Abbrechen", "OK"], f"Antwort kommt an, die Knöpfe heißen {k}")
r, _k = beantworten(lambda t, f, k: k["Abbrechen"].invoke(), lambda: simpledialog.askstring("Frage", "Name?", parent=w, initialvalue="Anna")); ok(r is None, "abgebrochen: keine Antwort")
r, _k = beantworten(lambda t, f, k: k["OK"].invoke(), lambda: simpledialog.askstring("Frage", "Name?", parent=w, initialvalue="Anna")); ok(r == "Anna", "die Vorgabe steht schon da")
zwischen = []
def zahl(t, f, k):
    for s in ("abc", "0", "99"): tippen(f, s); k["OK"].invoke(); zwischen.append(bool(t.winfo_exists()))
    w.update(); zwischen.append(all(x.winfo_rooty() + x.winfo_height() <= t.winfo_rooty() + t.winfo_height() for x in k.values())); tippen(f, " 7 "); k["OK"].invoke()
r, _k = beantworten(zahl, lambda: simpledialog.askinteger("Nachschub", "Wie viele Pakete?", parent=w, minvalue=1, maxvalue=20, initialvalue=3))
ok(r == 7 and zwischen == [True] * 4, "Zahlen: Unsinn und Werte außerhalb der Grenzen werden erklärt, erst eine gute Zahl schließt das Fenster")
from tropfen import i18n
def tk_sagt(s): return str(w.tk.call("namespace", "eval", "::tk", ("::msgcat::mc", s)))
gesagt = {}
for sprache in ("de", "en", "zh", "ja"):
    i18n.set_language(sprache); i18n.tk_dialoge(w); gesagt[sprache] = [tk_sagt(x) for x in ("&Yes", "&Cancel", "Files of &type:")]
i18n.set_language("de"); i18n.tk_dialoge(w)
ok(gesagt["de"] == ["&Ja", "&Abbrechen", "Art der &Dateien:"] and gesagt["en"] == ["&Yes", "&Cancel", "Files of &type:"]
   and gesagt["zh"][0] == "是(&Y)" and gesagt["ja"][1] == "キャンセル(&C)", f"Tks eigene Fenster (Linux) in der gewählten Sprache: {gesagt}")
w.destroy()
fertig()
