# Erweiterungen und eigene Sprachen

Eine Erweiterung ist **eine JSON-Datei** und läuft gleich in der App (PC/Android), im Discord-Plugin, in der Web-App und
in der Browser-Erweiterung. Sie enthält **keinen ausführbaren Code** – nur Beschreibungen. So kann eine Erweiterung nie
an Schlüssel oder Dateien kommen.

| Feld | Wirkung |
|---|---|
| `format`, `v`, `id` | `"tropfen-erweiterung"`, `1`, kurzer Name aus a–z, 0–9, `-`, `_` |
| `name`, `version`, `beschreibung` | Anzeige |
| `textbausteine` | `{"gruss": "Viele Grüße …"}` – `:gruss` im Klartext wird vor dem Verschlüsseln ersetzt |
| `vor_verschluesseln` | Liste `{"suche": Muster, "ersetze": Text, "gross_klein_egal": true}` – vor dem Verschlüsseln |
| `nach_entschluesseln` | wie oben – auf den entschlüsselten Text, nur für die Anzeige |
| `sprache` | eine ganze Sprachdatei (`tropfen-sprache`, siehe `tools/i18n_extract.py`) – erscheint in der Sprachauswahl |

**Sprachdateien** (`sprache`, oder eine Datei im Ordner `sprachen`): `{"format": "tropfen-sprache", "v": 1, "sprache": "nl",
"name": "Nederlands", "texte": {"Deutscher Text": "Übersetzung", …}}`. `{0}`, `{1}` … stehen für eingesetzte Werte. Optional:
`"dezimal": ","` – Dezimalzeichen der Sprache (ohne Angabe ein Punkt wie im Englischen: „7.1 kbit/s“); der Text-Schlüssel
`„“` legt die Anführungszeichen um Namen fest (Englisch: `“”`). Vorlage mit allen Texten: `python tools/i18n_extract.py vorlage`.
Fehlt ein Text oder ist er leer, steht dort der englische. Eingebaut sind Deutsch, Englisch, Chinesisch (vereinfacht) und
Japanisch (`tropfen/i18n/*.json`); eine eigene Datei mit demselben Kürzel (z. B. `zh.json`) geht vor.

**Muster** (3.9.7) laufen in Tropfens eigener Mustersprache (`tropfen/data/muster.py` = `discord/src/muster.js`): wie
übliche reguläre Ausdrücke, aber in **linearer Zeit** – kein Muster und kein Text (auch keine empfangene Nachricht) kann
Tropfen einfrieren, und App, Plugin und Web liefern **genau dasselbe** (gemeinsame Prüfwerte `tests/vectors/muster.json`).

| Schreibweise | Bedeutung |
|---|---|
| `abc`, `\.` `\*` `\(` … | Zeichen; Sonderzeichen `\ . [ ] ( ) \| * + ? { } ^ $` mit `\` davor |
| `.` | jedes Zeichen außer Zeilenumbruch (ein Emoji ist EIN Zeichen) |
| `\d` `\w` `\s` (und `\D` `\W` `\S`) | Ziffer 0–9 · Wortzeichen (Buchstabe/Ziffer jeder Schrift, auch ä ö ü ß, oder `_`) · Leerraum |
| `\b` `\B` | Wortgrenze / keine Wortgrenze |
| `\n \t \r`, `\xHH`, `\uHHHH` | Steuerzeichen, Zeichen nach Nummer |
| `[abc]` `[^abc]` `[a-z]` | Zeichenklasse (`]` darin als `\]`) |
| `( … )` `(?: … )` | Gruppe (höchstens 9) / ohne Nummer |
| `a\|b` | oder |
| `*` `+` `?` `{m}` `{m,}` `{m,n}` (+ `?` = so wenig wie möglich) | wiederholen (m, n ≤ 1000) |
| `^` `$` | Anfang / Ende des **ganzen** Textes |

Nicht erlaubt (klare Fehlermeldung statt stiller Abweichung): Vorschau/Rückschau `(?=` `(?<=`, benannte Gruppen,
Schalter wie `(?i)`, Rückverweise im Muster. „Groß/klein egal“: ein Zeichen passt, wenn es selbst, sein Klein- oder sein
Großbuchstabe passt (`ß` passt zu `ẞ`, nicht zu `SS`). Im Ersatztext setzen `\1` … `\9` Gruppen ein, `\0` den ganzen
Treffer. Ersetzt wird von links nach rechts; nach einem leeren Treffer geht es ein Zeichen weiter. Ist ein Text länger
als 200 000 Zeichen oder für die Regeln zu aufwendig (feste Obergrenze an Rechenschritten), bleibt er unverändert und
Tropfen sagt es in der Statuszeile.

**Installieren:** App – Datei in den Ordner `erweiterungen` im Einstellungsordner legen („Erweiterungen…“ öffnet ihn),
Tropfen neu starten. Plugin – Einstellungen → „Erweiterung laden …“. Web-App/Erweiterung – Info → „Erweiterung laden …“.

Beispiel: [`beispiel-erweiterung.json`](beispiel-erweiterung.json).
