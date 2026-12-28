# Tropfen für Android – Übergabe für die Weiterarbeit

Stand: Tropfen 3.8.6, Android-App 3.8.6 (versionCode 3860). Diese Datei erklärt Aufbau, Prüfungen und offene Punkte,
damit eine spätere Sitzung (Mensch oder Claude) ohne Vorwissen weitermachen kann.

## Idee

Die PC-Oberfläche ist mit **tkinter** geschrieben (≈ 4 000 Zeilen in `tropfen/gui/`). Statt sie für Android neu zu
schreiben, läuft sie **unverändert** in Python auf dem Handy (Chaquopy). Android hat kein Tk; deshalb bildet
**tkweb** die benutzte tkinter-API nach und überträgt den Widgetbaum als JSON an eine **WebView**, die ihn als
HTML zeichnet. Klicks und Eingaben gehen als Ereignisse zurück. Ergebnis: eine Codebasis für PC und Handy.

```
WebView (assets/web: index.html, tk.css, tk.js)
   ▲ tkRecv(json)                 │ TkBridge.post(json)
MainActivity.java ── Chaquopy ──► tropfen_android/main.py ─► tkweb (tkinter-Ersatz) ─► tropfen/gui (unverändert)
   Berechtigungen, Zwischenablage, Öffnen/Teilen, LiveService (Vordergrund), UsbPtt (RTS/DTR)
```

## Dateien

| Pfad | Inhalt |
|---|---|
| `tropfen/` | Kern + PC-Oberfläche (gemeinsam). Wird beim Gradle-Build nach `app/build/tropfen-py/` kopiert (Task `syncTropfen`). |
| `android/app/src/main/python/tkweb/` | tkinter-Ersatz: `core.py` (Ereignisschleife, after, Abgleich), `base.py` (Variablen, Misc/Wm/Widget, pack/grid/place), `widgets.py`, `textmodel.py` (Text-Indizes wie Tk), `dialogs.py` (messagebox, filedialog, simpledialog), `platform.py`, `devserver.py` (Test am PC). |
| `android/app/src/main/python/tkinter/` | dünnes Paket `tkinter` (+ ttk, messagebox, filedialog, simpledialog, font, constants), leitet auf tkweb. `tkinter.TKWEB = True`. |
| `android/app/src/main/python/tropfen_android/` | `main.py` (Start, Brücke, Berechtigungen, ACCESS_LOCAL_NETWORK), `platform.py` (Orte, Zwischenablage), `selftest.py` (Selbsttest im Emulator), `live_sim.py`. |
| `android/app/src/main/python/sounddevice.py` | sounddevice-Ersatz: AudioRecord (UNPROCESSED → VOICE_RECOGNITION → MIC) / AudioTrack, Geräteauswahl. |
| `android/app/src/main/python/serial/` | pyserial-Ersatz nur für RTS/DTR über `UsbPtt.java`. |
| `android/app/src/main/assets/web/` | Darsteller: `tk.js` (pack als Flex-„Kavitäten“, grid mit Umbruch bei schmaler Breite, Text, Canvas→SVG, Treeview, Dialoge, Dateiauswahl), `tk.css`. |
| `android/app/src/main/java/de/tropfen/app/` | `MainActivity`, `FileShareProvider` (nur lesend, für Öffnen/Teilen), `LiveService` (Vordergrund-Dienst Mikrofon/Wiedergabe), `UsbPtt` (CP210x, FTDI, CH34x, PL2303, CDC-ACM). |
| `android/ci/` | `app-test.sh`: fertige APK im laufenden Emulator installieren, Selbsttest, Bildschirmfotos (Ablauf `fertig.yml`). |
| `android/devtools/` | `run_dev.py` (Oberfläche im Browser), `ui.py` + `test_ui.py` (Playwright-Ende-zu-Ende in 412×915), `test_android_py.py` (Android-Schicht mit nachgebautem `java`-Modul). |
| `tests/test_android37.py` | ML-KEM-Ersatz gegen OpenSSL, tkweb-Grundlagen, ganze Oberfläche auf tkweb. |
| `android/selbst-bauen/` | baut die APKs auf einem Windows-PC (GitHub baut nichts); alles auf einmal: `packaging/selbst-bauen/`. |

Kern-Änderungen für Android (am PC wirkungsgleich): `core/mlkem_py.py` (ML-KEM-768 in Python, da Chaquopy nur
cryptography 42 hat; gegen OpenSSL kreuzgeprüft), Rückfall in `core/linkkeys.py`; `resources.available_memory` kennt
`sys.platform == "android"`; `gui/linkchat.py`: Empfangsordner aus `TROPFEN_DOWNLOAD_DIR`, „Öffnen“ über
`filedialog.browse`, falls vorhanden; `gui/hilfefenster.py`: Inhaltsverzeichnis im Text statt der Spalte links.

## Versionen (bewusst festgelegt)

AGP 9.5.1 · Gradle 9.6.0 · Chaquopy 17.2.0 (AGP 7.3–9.5) · Python 3.13 · compileSdk/targetSdk 37 · minSdk 24 ·
ABIs arm64-v8a + x86_64 · Pakete aus dem Chaquopy-Index: numpy 1.26.2, cryptography 42.0.8, pynacl 1.5.0,
argon2-cffi-bindings 21.2.0 (+ argon2-cffi 23.1.0). Signatur: `android/keystore/tropfen.jks`
(Passwort `tropfen-android`, Alias `tropfen`).

## Prüfen

```bash
# PC-Testsuiten (wie bisher) und Android-Teile
cd tests && python -u test_android37.py .. ../android
cd android/devtools && python -u test_android_py.py ../..
cd android/devtools && python -u test_ui.py ../..          # pip install playwright; playwright install chromium
# Oberfläche von Hand im Browser:
python android/devtools/run_dev.py . 8765 -                # dann http://127.0.0.1:8765/ (Handy-Ansicht im Browser)
```

Im Emulator (CI): `am start … --ez selftest true` schreibt `TROPFEN-SELFTEST: …` ins Logcat (Tag `python.stdout`),
danach `TROPFEN-UI: gezeichnet …`. Ergebnisse als Artefakt „emulator-ergebnis“ (Logcat, Bildschirmfotos).

## Bekannte Risiken / offene Punkte

* Erstbau auf GitHub ist ungeprüft (hier gab es kein Android-SDK): AGP 9.5.1 + Chaquopy 17.2.0 + compileSdk 37,
  Name des Emulator-Abbilds für API 37 (das Skript sucht es per `sdkmanager --list`, sonst API 36).
* Chaquopy: Umwandlung zwischen Java-`float[]` und numpy über das Puffer-Protokoll, sonst langsamer Rückfall
  (`sounddevice._to_np/_to_java`); der Selbsttest misst und meldet die Zeit.
* Nicht auf echten Handys/USB-Soundkarten/USB-PTT-Adaptern geprüft.
* **Alte Handys:** Die Seite (assets/web) läuft ab „Android System WebView“ 57, also auch auf Handys, die nie Updates bekamen. `tk.js` benutzt deshalb nur
  Schreibweisen und Funktionen von 2016, rüstet `replaceChildren` nach und ersetzt fehlendes „gap“ durch Ränder (Klasse `ohne-gap`). Noch ältere Anzeigen
  bekommen in `index.html` einen Satz und einen Knopf zum Play Store. `tests/test_altehandys397.py` prüft das im Quelltext, `test_ui.py` mit nachgebauter
  alter WebView, `fertig.yml` im Emulator mit Android 15, 11 und 8. Platznummern für numpy immer als `np.intp`: Auf 32-Bit-Handys (numpy 1.26) scheitert `int64`.
* tkweb deckt die von Tropfen benutzte tkinter-API ab; neue tkinter-Aufrufe in `tropfen/gui` ggf. in tkweb ergänzen
  (`tests/test_android37.py` baut die ganze Oberfläche auf und fällt bei fehlenden Methoden auf).
