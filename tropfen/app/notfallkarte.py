"""Notfallkarten zum Ausdrucken (3.9.7): Wiederherstellungsschlüssel und Schlüsselbund-Teile auf Papier – das geht nicht kaputt wie ein USB-Stick
   und liegt nicht in einer Cloud. Eine Karte ist eine HTML-Seite ohne Skript und ohne fremde Adressen; gedruckt wird sie aus dem Browser.

   Abtippen muss niemand: Der Inhalt steht in ein oder zwei QR-Codes (data/qr.py). Zum Zurückholen fotografiert oder scannt man die Karte, Tropfen
   liest die Codes aus dem Bild (data/qrlesen.py). Darunter steht derselbe Text noch einmal in Zeichen.
   Inhalt eines Codes: „Tropfen 1/2 a1b2c3d4“, neue Zeile, Text; die Zahl am Ende (CRC-32 des ganzen Textes) sagt, welche Codes zu derselben Karte
   gehören. discord/src/notfallkarte.js macht dieselbe Seite."""
import datetime, html, re, zlib

from tropfen.data import qr
from tropfen.i18n import t as _t
from tropfen.version import VERSION

JE_CODE = 750                                                  # Byte je Code: meist Version 21, höchstens 22 – auch aus der Hand gut zu fotografieren. Damit
                                                               # passt ein Wiederherstellungsschlüssel (512 Zeichen) immer in zwei Codes nebeneinander
_MARKE = re.compile(r"^Tropfen (\d{1,2})/(\d{1,2}) ([0-9a-f]{8})\n")


def codes(zeilen: list) -> list:
    """Zeilen auf möglichst wenige Codes verteilen (nie mitten in einer Zeile) → Inhalte der Codes"""
    teile = [[]]
    for z in zeilen:
        if teile[-1] and len("\n".join([*teile[-1], z]).encode("utf-8")) > JE_CODE: teile.append([])
        teile[-1].append(z)
    kennung = f"{zlib.crc32(chr(10).join(zeilen).encode('utf-8')):08x}"
    return [f"Tropfen {i}/{len(teile)} {kennung}\n" + "\n".join(t) for i, t in enumerate(teile, 1)]


def zusammen(texte: list) -> tuple:
    """Gelesene Codes (auch von mehreren Karten) wieder zu Text machen: (Text, was fehlt). Ohne Marke („Einmal-QR“, fremder Code) gilt der Text, wie
       er ist."""
    karten, aus, fehlt = {}, [], []
    for t in texte:
        m = _MARKE.match(t)
        if m: karten.setdefault((m[3], int(m[2])), {})[int(m[1])] = t[m.end():]
        else: aus.append(t)
    for (_k, n), da in karten.items():
        fehlt += [i for i in range(1, n + 1) if i not in da]; aus.append("\n".join(da[i] for i in sorted(da)))
    return "\n\n".join(aus), sorted(set(fehlt))


def svg(inhalt: str) -> str:
    """QR-Code als Zeichnung, scharf in jeder Größe"""
    m = qr.encode(inhalt.encode("utf-8")); n = len(m); weg = []
    for y, z in enumerate(m):
        x = 0
        while x < n:
            if not z[x]: x += 1; continue
            a = x
            while x < n and z[x]: x += 1
            weg.append(f"M{a} {y}h{x - a}v1h-{x - a}z")
    return f'<svg viewBox="-4 -4 {n + 8} {n + 8}" shape-rendering="crispEdges"><path d="{"".join(weg)}"/></svg>'


_CSS = """@page{size:A4;margin:14mm}*{box-sizing:border-box}body{font:11pt/1.45 "Segoe UI",system-ui,sans-serif;color:#000;background:#fff;margin:0}
.karte{max-width:182mm;margin:0 auto;padding:8mm;border:1.2pt solid #000;break-inside:avoid;break-after:page}.karte:last-of-type{break-after:auto}
h1{font-size:17pt;margin:0 0 1mm}.was{font-size:13pt;font-weight:600;margin:0 0 4mm}.codes{display:flex;gap:6mm;justify-content:center;margin:3mm 0}
.code{width:82mm;text-align:center;font-size:10pt}.code svg{width:100%;display:block}.zeichen{font:8.2pt/1.5 Consolas,"Noto Sans Mono",monospace;white-space:pre-wrap;word-break:break-all;margin:3mm 0;padding:2.5mm;border:.5pt solid #666}
p{margin:0 0 2.5mm}.klein{font-size:9.5pt;color:#333}.feld{border-bottom:.6pt solid #000;display:inline-block;min-width:60mm}
.tun{max-width:182mm;margin:6mm auto;padding:4mm 6mm;background:#eef3ff;border-radius:3mm}@media print{.tun{display:none}}"""


def seite(karten: list, lang: str = "de") -> str:
    """HTML-Seite aus mehreren Karten: [{"titel", "was", "zeilen", "erklaerung": [Sätze]}]"""
    e, stueck, heute = html.escape, [], datetime.date.today().strftime("%d.%m.%Y")
    gedruckt = _t(f"Gedruckt mit Tropfen {VERSION} am {heute}.")
    for k in karten:
        c = codes(k["zeilen"]); n = len(c)
        stueck.append(f'<section class="karte"><h1>{e(k["titel"])}</h1><p class="was">{e(k["was"])}</p>'
                      + "".join(f"<p>{e(s)}</p>" for s in k["erklaerung"])
                      + '<div class="codes">' + "".join(f'<div class="code">{svg(x)}{e(_t(f"QR-Code {i} von {n}")) if n > 1 else ""}</div>' for i, x in enumerate(c, 1)) + "</div>"
                      + f'<p class="klein">{e(_t("Derselbe Inhalt in Zeichen (Leerzeichen und Zeilen zählen nicht):"))}</p><div class="zeichen">{e(chr(10).join(k["zeilen"]))}</div>'
                      + f'<p class="klein">{e(gedruckt)} {e(_t("Liegt bei:"))} <span class="feld">&nbsp;</span></p></section>')
    return (f'<!DOCTYPE html>\n<html lang="{e(lang)}"><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>{e(karten[0]["titel"])}</title>'
            f'<style>{_CSS}</style></head><body><div class="tun">{e(_t("Jetzt drucken: Strg + P. Danach in Tropfen auf „Fertig“ klicken, dann löscht Tropfen diese Seite wieder."))}</div>'
            + "".join(stueck) + "</body></html>\n")


def wieder_karte(schluessel: str, wofuer: str) -> dict:
    """Wiederherstellungsschlüssel (512 Zeichen). wofuer: Name des Laufwerks oder Ordners – „“ = gespeicherte Schlüsselbunde"""
    k = "".join(schluessel.split())
    return {"titel": _t("Tropfen – Notfallkarte"), "zeilen": [k[i:i + 64] for i in range(0, len(k), 64)],
            "was": _t(f"Wiederherstellungsschlüssel für „{wofuer}“") if wofuer else _t("Wiederherstellungsschlüssel für die gespeicherten Schlüsselbunde"),
            "erklaerung": [_t("Damit kommst du an deine Daten, wenn der Schlüsselbund verloren ist.") if wofuer else _t("Damit öffnest du deine Schlüsselbunde, wenn du das Passwort vergessen hast oder das System neu ist."),
                           _t("So geht es: die Karte gerade von oben fotografieren oder scannen. In Tropfen beim Entsperren „Wiederherstellungsschlüssel“ wählen, dann „Aus Foto oder Scan…“."),
                           _t("Wer diese Karte hat, braucht kein Passwort mehr. Bewahre sie auf wie Bargeld, am besten an einem anderen Ort als den Rechner.")]}


def teil_karte(code: str, nr: int, n: int, k: int, kennung: str) -> dict:
    """Ein Teil eines aufgeteilten Schlüsselbunds (core/aufteilen.py)"""
    return {"titel": _t("Tropfen – Notfallkarte"), "was": _t(f"Teil {nr} von {n} eines Schlüsselbunds") + f" ({kennung})", "zeilen": [code[i:i + 64] for i in range(0, len(code), 64)],
            "erklaerung": [_t(f"Das ist ein Teil eines Schlüsselbunds. {k} von {n} Teilen ergeben ihn wieder, einer allein verrät nichts."),
                           _t("So geht es: die Karten gerade von oben fotografieren oder scannen. In Tropfen: Seite „Schlüssel“, „Aus Teilen zusammensetzen…“, dann „Aus Foto oder Scan…“.")]}
