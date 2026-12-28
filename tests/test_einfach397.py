"""3.9.7: einfache Ansicht (gui/bausteine.py Ansicht, Grok 87) – versteckt nur Bedienung, jedes Teil kommt an seine Stelle zurück, was gilt, bleibt sichtbar. Braucht einen Bildschirm (xvfb-run)."""
import os, shutil, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="einfach397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tkinter import messagebox, ttk
from tropfen.data.config import load_config, save_config
save_config({"hinweis_gesehen": True, "updates": "aus", "schutz_gefragt": True, "sprache": "de"})
from tropfen.gui import app as M
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
a = M.App(); a.geometry("1000x900"); a.update(); messagebox.askyesno = lambda *x, **k: True
def alle(w):
    yield w
    for k in w.winfo_children(): yield from alle(k)
def sicht(seite):
    """Aufschriften, die auf dieser Seite wirklich da sind, in ihrer Reihenfolge von oben nach unten"""
    a.reiter.zeige(seite); a.update(); a.update_idletasks(); aus = []
    for w in alle(a.reiter.seiten[seite]):
        if w.winfo_ismapped() and "text" in w.keys() and str(w.cget("text")): aus.append((w.winfo_rooty(), w.winfo_rootx(), str(w.cget("text"))))
    return [t for _y, _x, t in sorted(aus)]
SEITEN = ("text", "datei", "laufwerke", "schluessel", "einstellungen"); [sicht(s) for s in SEITEN]; ende = time.time() + 60
while time.time() < ende and any("wird berechnet" in t for s in SEITEN for t in sicht(s)): time.sleep(0.2)      # der Fingerabdruck entsteht im Hintergrund: erst danach vergleichen
vorher = {s: sicht(s) for s in SEITEN}; a.reiter.zeige("text"); ton = a.reiter.knoepfe["ton"]
ok(not a.ansicht.an and ton.winfo_ismapped() and "Alle Funktionen zeigen" not in str(vorher), "von sich aus: alles zu sehen, wie bisher")
a.ansicht_um(True); a.update(); jetzt = {s: sicht(s) for s in SEITEN}; a.update()
ok(load_config().get("einfach") is True and not ton.winfo_ismapped(), "einfach: gemerkt, die Seite „Ton“ ist weg")
da = lambda s, *t: all(any(x in y for y in jetzt[s]) for x in t); weg = lambda s, *t: not any(any(x in y for y in jetzt[s]) for x in t)
ok(da("text", "Verschlüsseln", "Entschlüsseln", "Kopieren", "Schlüsselbund:") and weg("text", "Gültig:", "Verschlüsseln als:", "Live-Funk", "Laden…", "Schutz:"), "Nachricht: Text, Knöpfe, Schlüsselbund – sonst nichts")
ok(da("datei", "Datei verschlüsseln…", "Ordner verschlüsseln…", "Datei entschlüsseln…") and weg("datei", "Fehlerschutz:", "In Teile aufteilen:", "Notiz dazu:", "Schlüsselbund wechseln", "Verstecken und senden", "Auch für andere…", "Rechtsklick"), "Dateien: nur ver- und entschlüsseln")
ok(da("laufwerke", "Laufwerk-Datei öffnen…") and da("schluessel", "Neuer Schlüsselbund…", "Einmal-QR…", "Geräte-Sync…", "Schützen…") and weg("schluessel", "Master S1:", "Unterschrift", "Kalender", "Aufteilen…"), "Laufwerke und Schlüsselbunde: anlegen, weitergeben, schützen")
ok(da("einstellungen", "Sicherheit", "Farben:", "Ansicht:", "Neue Versionen:") and weg("einstellungen", "Zusatz-Schichten über S3:", "Protokoll führen", "Erweiterungen und mehr") and all(da(s, "Alle Funktionen zeigen") for s in SEITEN), "Einstellungen: das Wichtige; auf jeder Seite ein Weg zurück")
ok(sum(map(len, jetzt.values())) < 0.6 * sum(map(len, vorher.values())), f"viel weniger zu sehen: {sum(map(len, jetzt.values()))} statt {sum(map(len, vorher.values()))} Aufschriften")
a.taste("5", False); a.update(); ok(a.reiter.offen == "einstellungen", "Strg + 5 öffnet die versteckte Seite nicht")
# was gilt, bleibt sichtbar
a.until.set(1); a.outFormat.set("wav"); a.cal_active.set(True); a.datei_teile.set(M.DATEI_TEILE[20]); a.zusatz.set(1); a.master2.set("eigener Schlüssel mit Wolke 7"); a.kontakt.set(M.BUND_EIGEN); a.update(); jetzt = {s: sicht(s) for s in SEITEN}
ok(da("text", "Schutz:", "Verschlüsseln als:") and da("schluessel", "Master S1:", "Kalender") and da("datei", "In Teile aufteilen:") and weg("datei", "Notiz dazu:") and da("einstellungen", "Zusatz-Schichten über S3:"), "Stufe S1, Ton, Kalender, Teile, Zusatz-Schichten, eigene Schlüssel: Was gilt, bleibt sichtbar")
a.until.set(3); a.outFormat.set("text"); a.cal_active.set(False); a.datei_teile.set(M.DATEI_TEILE[0]); a.zusatz.set(0); a.master2.set(M.DEFAULT_MASTER2); a.kontakt.set(M.BUND_STANDARD); a.update(); jetzt = {s: sicht(s) for s in SEITEN}; ok(weg("text", "Schutz:") and weg("schluessel", "Master S1:"), "wieder normal: wieder versteckt")
knopf = next(w for w in alle(a.reiter.seiten["datei"]) if isinstance(w, ttk.Button) and str(w.cget("text")) == "Alle Funktionen zeigen"); knopf.invoke(); a.update(); danach = {s: sicht(s) for s in SEITEN}
for s in SEITEN:
    if danach[s] != vorher[s]: print(s, [x for x in vorher[s] if x not in danach[s]], [x for x in danach[s] if x not in vorher[s]])
ok(danach == vorher and ton.winfo_ismapped() and load_config().get("einfach") is False, "„Alle Funktionen zeigen“: jedes Teil steht wieder genau an seiner Stelle")
a.ansicht_um(True); a.save_settings(); a.destroy(); b = M.App(); b.update(); ok(b.ansicht.an and not b.reiter.knoepfe["ton"].winfo_ismapped() and b.ansicht_wahl.get() == M.ANSICHT[1], "nach dem Neustart gilt sie noch"); b.destroy()
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
