# Live-Funk über Discord und Spiele auf macOS und Linux

Der Live-Funk (in der App oder im Discord-Plugin) braucht zwei Tonwege: **Tropfen → Discord-Mikrofon** und
**Discord-Ausgabe → Tropfen**. Unter Windows macht das VB-CABLE, hier die Gegenstücke.

## macOS – BlackHole (kostenlos)
1. BlackHole 2ch installieren: `brew install blackhole-2ch` (oder von existential.audio/blackhole).
2. **Tropfen → Discord:** In Tropfen bei „Senden an“ **BlackHole 2ch** wählen; in Discord → Einstellungen → Sprache & Video
   Eingabegerät **BlackHole 2ch**, Rauschunterdrückung/Krisp, Echounterdrückung und automatische Verstärkung **aus**
   (das Plugin schaltet die Filter beim Live-Start selbst aus und danach wieder an).
3. **Discord → Tropfen:** Ein zweites Gerät, z. B. BlackHole 16ch: im Programm „Audio-MIDI-Setup“ ein
   **Gerät mit mehreren Ausgängen** aus Lautsprechern + BlackHole 16ch anlegen, in Discord als Ausgabe wählen; in Tropfen
   bei „Hören von“ **BlackHole 16ch**.

## Linux – PipeWire / PulseAudio (Bordmittel)
```sh
# Tropfen → Discord: virtuelles Mikrofon
pactl load-module module-null-sink sink_name=tropfen_tx sink_properties=device.description=Tropfen-Senden
pactl load-module module-remap-source master=tropfen_tx.monitor source_name=tropfen_mic source_properties=device.description=Tropfen-Mikrofon
# Discord → Tropfen: Discord-Ausgabe zusätzlich an eine zweite Senke
pactl load-module module-null-sink sink_name=tropfen_rx sink_properties=device.description=Tropfen-Hoeren
pactl load-module module-loopback source=tropfen_rx.monitor          # damit du Discord weiter hörst
```
Schneller geht der erste Teil mit dem Knopf „Als Spiel-Mikrofon…“ in der App: Er legt das virtuelle Mikrofon selbst an.
In Tropfen: „Senden an“ = **Tropfen-Senden**, „Hören von“ = **Monitor of Tropfen-Hoeren**. In Discord: Eingabegerät
**Tropfen-Mikrofon**, Ausgabegerät **Tropfen-Hoeren**. (Mit `pavucontrol` lässt sich alles auch klicken.) Die Module
verschwinden beim Neustart – die Befehle in `~/.config/pipewire` bzw. `default.pa` eintragen, wenn sie bleiben sollen.

## Plugin installieren
* BetterDiscord: `discord/BD_INSTALLIEREN.sh`
* Vencord: `discord/VENCORD_INSTALLIEREN.sh` (braucht git und Node.js)
