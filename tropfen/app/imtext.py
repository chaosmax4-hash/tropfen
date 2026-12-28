"""Direkt im Text einer anderen App (3.9.7): Am Handy steht „Tropfen“ im Menü über markiertem Text. Ein Tropfen-Code wird dort gleich gelesen; aus eigenem Text in
   einem Eingabefeld wird ein Code, der ihn an derselben Stelle ersetzt. Ab Android 11 zeigen das nur Apps, die danach fragen; mit jeder App geht die Kachel „Kopierter
   Text“ (TextKachel.java) mit dem, was in der Zwischenablage liegt. Am PC tut eine Taste dasselbe, die in jedem Programm gilt. Hier ist nur, was dabei zu tun ist –
   das kleine Fenster zeichnen Android (ImText.java) und gui/kopiertdlg.py.
   Dieselben Regeln wie im Hauptfenster: Schlüsselbund, Schutzstufe, Unterschrift und Erweiterungen kommen aus den Einstellungen, S1 ist immer dabei."""
import os, sys

from tropfen.app.jobs import DEFAULT_EXTRA3, DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3, encode_job, sieht_nach_code, unter_vielen
from tropfen.core.angaben import datum
from tropfen.core.keys import estimate_bits, parse_extra, s3_bits
from tropfen.core.s1 import parse_human_date
from tropfen.data import erweiterungen, kontakte, signaturen, tresor
from tropfen.data.config import load_config
from tropfen.errors import klartext
from tropfen.i18n import N_, t as _t, zitat

GRENZE, ANFANG = 100_000, 160                                      # Zeichen: mehr gibt Android zwischen zwei Apps ohnehin nicht weiter; so viel vom eigenen Text zeigt das Fenster


def gesperrt() -> bool:
    """Ist Tropfen gerade zu (Passwort, Finger, „Von selbst sperren“)? Dann geht hier nichts: Entsperren kann man nur in Tropfen selbst"""
    app = getattr(sys.modules.get("tropfen.gui.app"), "CURRENT", None)
    if app is not None and app.wache.zu: return True
    return tresor.zustand() == "zu" and not tresor.oeffnen_konto()


def _job(raw: str, **mehr) -> dict:
    return dict(dict(raw=raw, inv=False, rev=False, out_fmt="text", auto_fix=True, sr=48000, bps=1000, f0=750.0, f1=2500.0, audio_mode="bfsk", cal_active=False, cal_ts=None, wav_cands=None, wav_report=None), **mehr)


def _schwach(d: dict) -> bool:
    return any(m == s or estimate_bits(m) < 40 for m, s in ((d["s1_master"], DEFAULT_MASTER1), (d["s2_master"], DEFAULT_MASTER2))) or s3_bits(d["s3_master"], d["extra_text"])[0] < 40


def vorschau(text: str) -> str:
    """Der Anfang des Textes in einer Zeile: Vielleicht hat man zuletzt etwas ganz anderes kopiert"""
    z = " ".join(text.split()); return zitat(z if len(z) <= ANFANG else z[:ANFANG].rstrip() + " …")


def lage(text: str, nur_lesen: bool) -> dict:
    """Womit das kleine Fenster beginnt: tun = „auf“ (Tropfen öffnen und dort entsperren), „lesen“, „schreiben“ oder „nichts“ (dazu ein Satz)"""
    texte = {k: _t(v) for k, v in (("ver", N_("Verschlüsseln")), ("fuer", N_("Schlüsselbund:")), ("kopieren", N_("Kopieren")), ("zu", N_("Schließen")), ("auf", N_("Tropfen öffnen")), ("warte", N_("Einen Moment …")), ("kopiert", N_("Kopiert.")), ("fertig", N_("Verschlüsselt und kopiert. Füge den Code jetzt in der anderen App ein.")),
                                         ("schwach", N_("Achtung: Dieser Schlüsselbund ist leicht zu erraten.")))}
    r = dict(texte=texte, namen=[], schwach=[], gewaehlt=0, satz="")
    if not text.strip(): return dict(r, tun="nichts", satz=_t("In der Zwischenablage ist kein Text."))
    if len(text) > GRENZE:
        return dict(r, tun="nichts", satz=_t("Das ist zu viel Text auf einmal. Teile ihn über „Teilen → Tropfen“.") if "ANDROID_ROOT" in os.environ else _t("Das ist zu viel Text auf einmal. Füge ihn in Tropfen auf der Seite „Nachricht“ ein."))
    code = sieht_nach_code(text)
    if not code and nur_lesen: return dict(r, tun="nichts", satz=_t("Das ist kein Tropfen-Code. Verschlüsseln geht dort, wo du selbst schreibst: Markiere deinen Text im Eingabefeld."))
    if gesperrt(): return dict(r, tun="auf", satz=_t("Tropfen ist gesperrt. Öffne es und entsperre dort – der Text wartet dann schon."))
    if code: return dict(r, tun="lesen")
    bunde = kontakte.alle(); namen = [n for n, _d in bunde]
    if not namen: return dict(r, tun="nichts", satz=_t("Es gibt noch keinen eigenen Schlüsselbund. Lege in Tropfen auf der Seite „Schlüssel“ einen an."))
    w = load_config().get("bund_name", ""); return dict(r, tun="schreiben", vorschau=vorschau(text), namen=namen, schwach=[_schwach(d) for _n, d in bunde], gewaehlt=namen.index(w) if w in namen else 0)


def lesen(text: str) -> dict:
    """→ {text, satz (wessen Schlüsselbund, Unterschrift, Ablauf)}. Wirft ValueError mit einem Satz für den Benutzer"""
    bunde = [(n, d["s1_master"], d["s2_master"], d["s3_master"], d["extra"]) for n, d in kontakte.alle()]
    w = load_config().get("bund_name", ""); bunde.sort(key=lambda b: b[0] != w)      # zuerst der, den man gerade benutzt
    bunde.append((_t("Standard (öffentlich bekannt)"), DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3, parse_extra(DEFAULT_EXTRA3)))
    r = unter_vielen(_job(text, in_fmt="auto", until=3), bunde); a, hinweise = r["angaben"], []
    klar = erweiterungen.after_decrypt(erweiterungen.load_all()[0], r["plain"], hinweise)
    satz = [_t(f"Schlüsselbund: {r['bund'] or bunde[0][0]}")]
    if r["stufe"] < 2: satz.append(_t("Der Text war nur mit S1 getarnt, nicht wirklich verschlüsselt."))
    if r["unterschrift"]: satz.append(signaturen.zeile(r["unterschrift"])[0])
    if a.get("bis"): satz.append(_t(f"Tropfen öffnet sie noch bis {datum(a['bis'])}."))
    if a.get("einmal"): satz.append(_t("Sie war nur für einmal gedacht: Noch einmal zeigt Tropfen sie hier nicht."))
    return dict(text=klar, satz="\n".join(satz + [_t(h) for h in hinweise]))


def schreiben(text: str, name: str) -> dict:
    """→ {text: der Code}. Verschlüsselt wie im Hauptfenster, mindestens mit S1 + S2"""
    d = dict(kontakte.alle()).get(name)
    if d is None: raise ValueError(_t(f"Den Schlüsselbund „{name}“ gibt es nicht mehr."))
    kal = d["calendar"] or (False, ""); ts = parse_human_date(kal[1]) if kal[0] else None
    if kal[0] and ts is None: raise ValueError(_t("Der Kalender dieses Schlüsselbunds ist an, aber ohne Datum. Trage es in Tropfen auf der Seite „Schlüssel“ ein."))
    c = load_config(); stufe = max(2, c.get("until", 3) if c.get("s3_standard") else 3)
    klar = erweiterungen.before_encrypt(erweiterungen.load_all()[0], text, [])
    p = _job(klar, in_fmt="text", until=stufe, master1=d["s1_master"], master2=d["s2_master"], master3=d["s3_master"], extra3=d["extra"], zusatz=int(c.get("zusatz_schichten", 0)),
             unterschrift=signaturen.geheim() if c.get("unterschreiben", True) is not False and signaturen.vorhanden() else None, angaben=None, cal_active=bool(kal[0]), cal_ts=ts)
    return dict(text=encode_job(p)["code"])


def auftrag(was: str, text: str, name: str = "", nur_lesen: bool = False) -> dict:
    """Einer der drei Schritte, für Android: Fehler kommen als {„fehler“: Satz} zurück"""
    try: return lage(text, nur_lesen) if was == "lage" else lesen(text) if was == "lesen" else schreiben(text, name)
    except Exception as e: return dict(fehler=_t(klartext(e)))
