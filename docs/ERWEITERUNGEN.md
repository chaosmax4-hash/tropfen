# Tropfen-Erweiterungen (3.9)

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

Muster sind reguläre Ausdrücke; bitte einfach halten (keine benannten Gruppen, kein Lookbehind), dann verhalten sie sich in
Python und JavaScript gleich. `\1` … `\9` im Ersatztext setzen Gruppen ein.

**Installieren:** App – Datei in den Ordner `erweiterungen` im Einstellungsordner legen („🧩 Erweiterungen…“ öffnet ihn),
Tropfen neu starten. Plugin – Einstellungen → „🧩 Erweiterung laden …“. Web-App/Erweiterung – ℹ Info → „🧩 Erweiterung laden …“.

Beispiel: [`beispiel-erweiterung.json`](beispiel-erweiterung.json).
