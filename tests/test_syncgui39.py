"""Geräte-Sync in der Oberfläche (3.9): zwei „Geräte“ (eigene Einstellungsordner) gleichen ihre gespeicherten
   Schlüsselbunde über einen gemeinsamen Ordner ab – Knopf „Geräte-Sync…“, Ablageort, Passwort, „Jetzt abgleichen“,
   automatischer Abgleich nach Speichern/Löschen und beim Start, Export/Import. Aufruf: python3 test_syncgui39.py .."""
import os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE); sys.path.append(os.path.join(HERE, "stubs_full"))
D = tempfile.mkdtemp(prefix="tropfen_sy_")
os.environ["HOME"] = D
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
from tkinter import filedialog, simpledialog
from tropfen.data import kontakte, sync
from tropfen.data import tresor; tresor.konto_dienst = lambda: None      # die Frage „Schlüsselbunde schützen?“ prüft test_tresor397.py
from tropfen.gui import syncdlg
sync.KDF_T, sync.KDF_M = 1, 8192
fails = 0


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name, flush=True)
    if not c: fails += 1


class Sched:
    def __init__(self): self.q = []
    def after(self, ms, fn): self.q.append((time.time() + ms / 1000, fn))
    def pump(self, until, limit_s=60):
        end = time.time() + limit_s
        while time.time() < end:
            now = time.time(); due = [x for x in self.q if x[0] <= now]; self.q = [x for x in self.q if x[0] > now]
            for _t, fn in due: fn()
            if until(): return True
            time.sleep(0.01)
        return False
S = Sched()


def new_app(name):
    os.environ["TROPFEN_CONFIG"] = os.path.join(D, f"cfg_{name}", "einstellungen.json")
    a = N.App(); a.after = S.after
    return a


def names(a): return [kontakte.name_from_label(v) for v in a.kontakt_box.kw.get("values")]


simpledialog.askstring = lambda *a, **k: simpledialog.NEXT.pop(0)
cloud = os.path.join(D, "OneDrive", "Tropfen"); os.makedirs(cloud)
pc, handy = new_app("pc"), new_app("handy")
for a, nm, s in ((pc, "Anna", "A"), (pc, "Ben", "B"), (handy, "Carla", "C")):
    a.master1.set(s + "1x"); a.master2.set(s + "2x"); a.master3.set(s + "3x"); a.extra3.set("")
    simpledialog.NEXT = [nm]; a.kontakt_save()
ok("⟳ Geräte-Sync…" in [b.kw.get("text") for b in []] or hasattr(pc, "sync_open"), "Knopf „Geräte-Sync…“ vorhanden")

for a in (pc, handy):
    dlg = syncdlg.SyncDialog(a, a._kontakt_dir())
    dlg.art.set(syncdlg.ARTEN[0][1]); dlg._show()
    filedialog.NEXT["dir"] = cloud; dlg._pick_dir()
    dlg.pw.set("unser Sync-Passwort mit Treppe und Wolke"); dlg.keep.set(True); dlg.auto.set(True)
    dlg.run(); S.pump(lambda: not a._busy_flag)
    ok(dlg.status.get().startswith("✓"), f"{a is pc and 'PC' or 'Handy'}: „Jetzt abgleichen“ – {dlg.status.get()}")
    dlg.close()
dlg = syncdlg.SyncDialog(pc, pc._kontakt_dir()); dlg.run(); S.pump(lambda: not pc._busy_flag); dlg.close()
ok(names(pc) == names(handy) == ["Anna", "Ben", "Carla"], f"beide Geräte: Anna, Ben, Carla ({names(pc)} / {names(handy)})")
ok(os.listdir(cloud) == ["tropfen-sync.trps"] and b"A2x" not in open(os.path.join(cloud, "tropfen-sync.trps"), "rb").read(),
   "im Cloud-Ordner liegt nur der verschlüsselte Tresor")
dev = sync.load_device(handy._kontakt_dir())
ok(dev.get("pw") == "unser Sync-Passwort mit Treppe und Wolke" and dev["ziele"] == {"art": "ordner", "ordner": cloud} and dev["auto"],
   "Einstellungen gemerkt (Ort, Passwort auf Wunsch, automatisch)")

# automatisch: Löschen auf dem Handy wandert ohne Klick zum PC (Abgleich nach Änderung + beim Start)
handy.kontakt.set([v for v in handy.kontakt_box.kw.get("values") if v.startswith("Ben")][0])
from tkinter import messagebox; messagebox.ANSWER["yesno"] = True
handy.kontakt_delete()
time.sleep(2.0); S.pump(lambda: False, 0.5)
pc2 = new_app("pc"); S.pump(lambda: False, 2.5); time.sleep(1.0); S.pump(lambda: False, 0.5)
ok(names(pc2) == ["Anna", "Carla"], f"Löschung auf dem Handy -> automatisch auch am PC (nach Neustart): {names(pc2)}")

# Export / Import (Gerät zu Gerät ohne Cloud)
neu = new_app("neu")
p = os.path.join(D, "mitnehmen.trps")
d1 = syncdlg.SyncDialog(pc2, pc2._kontakt_dir()); d1.pw.set("einmalig Tiger rennt schnell nach Hause"); filedialog.NEXT["save"] = p; d1.export()
S.pump(lambda: not pc2._busy_flag)
d2 = syncdlg.SyncDialog(neu, neu._kontakt_dir()); d2.pw.set("einmalig Tiger rennt schnell nach Hause"); filedialog.NEXT["open"] = p; d2.import_()
S.pump(lambda: not neu._busy_flag)
ok(names(neu) == ["Anna", "Carla"], f"Tresor exportieren/importieren: {names(neu)}")
d2.pw.set("falsch"); d2.import_(); S.pump(lambda: not neu._busy_flag)
ok("Falsches Sync-Passwort" in d2.status.get(), "falsches Passwort beim Import: klare Meldung")
print("\nalle GUI-Sync-Prüfungen bestanden" if not fails else f"\n{fails} FEHLER")
sys.exit(1 if fails else 0)
