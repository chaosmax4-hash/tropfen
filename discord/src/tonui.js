// (3.9.7) Seite „Ton“ in Web-App, Browser-Erweiterung und Discord: Nachrichten und kleine Dateien als Ton-Datei (WAV), Aufnahmen lesen, Kanaltest.
// Gerechnet wird im Rechen-Thread (funk/ton.js), die Töne sind dieselben wie in der App.
import { HAND_STUFEN, handText } from "./funk/presets.js";
import { dateiLesen, kopieren, kopiertSatz } from "./helfer.js";

const RATEN = ["1/2 (Standard)", "2/3", "3/4", "5/6", "1/3 (am robustesten)"], LAENGEN = [[0, "beliebig lang"], [30, "30 Sekunden"], [60, "60 Sekunden"], [120, "2 Minuten"]];
export const TON_STANDARD = { stufe: 6, rate: 0, level_db: 0, max_wav_s: 0 };

/** ctx: {h, T, fill, say(text, schlecht), karte(titel, …), note(text), rufe(aufgabe, …) → Promise, kr(), stufe(), wahl, merken(wahl), entwurf: {ton}, download, pick,
    fmtSize, zahl(x), nachricht(code) → {plain, stage, kr, unterschrift}, wer(Unterschrift) → Element (signaturen.js), ich() → eigene Unterschrift oder null, datei(trpf) → entschlüsselte Datei, zeigeDatei(datei) → Element, bund(k) → gespeicherter Schlüsselbund} */
export function tonSeite(ctx) {
  const { h, T, fill, say, karte, note, rufe, download, entwurf } = ctx, roh = s => document.createTextNode(String(s)), wahl = () => ({ ...TON_STANDARD, ...ctx.wahl });
  const dez = s => (T.dez === "." ? s.replace(/(\d),(\d)/g, "$1.$2") : s);      // „4,1 kbit/s“ kommt fertig aus dem Rechenteil
  const stufe = h("select", {}), rate = h("select", {}, RATEN.map((t, i) => h("option", { value: String(i) }, t))), lang = h("select", {}, LAENGEN.map(([s, t]) => h("option", { value: String(s) }, t)));
  const zeichnen = () => {
    const w = wahl(); stufe.replaceChildren(...HAND_STUFEN.map((_, i) => h("option", { value: String(i + 1) }, roh(dez(T(handText(i + 1, w.rate)))))));
    stufe.value = String(w.stufe); rate.value = String(w.rate); lang.value = String(w.max_wav_s);
  };
  const merken = neu => { ctx.merken({ ...wahl(), ...neu }); zeichnen(); };
  stufe.onchange = () => merken({ stufe: +stufe.value }); rate.onchange = () => merken({ rate: +rate.value }); lang.onchange = () => merken({ max_wav_s: +lang.value }); zeichnen();
  const ton = h("div", {}), gelesen = h("div", {}), test = h("div", {});
  const versuche = (text, f) => async () => { try { if (text) say(text); await f(); } catch (e) { say(e.message, true); } };
  const zeit = s => (s >= 90 ? fill("{0} Minuten", ctx.zahl(s / 60)) : fill("{0} Sekunden", ctx.zahl(s)));
  /** WAVs speichern und zum Abspielen anbieten */
  const hin = (ziel, wavs, name) => {
    const namen = wavs.map((_, i) => name + (wavs.length > 1 ? `_${i + 1}-${wavs.length}` : "") + ".wav");
    ziel.replaceChildren(...wavs.map((w, i) => h("div", {}, h("div", {}, roh(namen[i])), h("audio", { controls: true, src: URL.createObjectURL(new Blob([w], { type: "audio/wav" })) }))));
    wavs.forEach((w, i) => setTimeout(() => download(w, namen[i], "audio/wav"), i * 400));
  };
  const satz = r => fill("{0} bei {1} kbit/s", zeit(r.sekunden), ctx.zahl(r.kbps)) + (r.wavs.length > 1 ? ", " + fill("verteilt auf {0} Dateien", r.wavs.length) : "") + "."
    + (r.laengste > 60 ? " " + T("Achtung: Viele Funkgeräte beenden das Senden nach 60 bis 180 Sekunden. Stelle „Höchstens je Datei“ ein.") : "");
  const text = h("textarea", { rows: 4, value: entwurf.ton || "" }); text.addEventListener("input", () => { entwurf.ton = text.value; });

  // ---- Aufnahmen
  const aufnahme = versuche("", async () => {
    const files = await ctx.pick(".wav,audio/wav,audio/x-wav", true); if (!files.length) return;
    const liste = []; for (const f of files) { say(fill("Lese {0} ({1}) …", f.name, ctx.fmtSize(f.size))); liste.push({ name: f.name, data: await dateiLesen(f) }); }
    say("Höre die Aufnahme ab …"); gelesen.replaceChildren();
    const r = await rufe("ton_lesen", liste), dazu = (...e) => gelesen.append(h("div", { class: "row" }, ...e)); let gut = 0, probleme = [...r.fehler];
    for (const n of r.nachrichten) {
      try {
        const d = await ctx.nachricht(n.code), feld = h("textarea", { rows: 3, readOnly: true, value: d.plain }); gut++;
        gelesen.append(h("label", {}, roh(fill("Nachricht (S{0}, „{1}“):", d.stage, d.kr)), feld)); if (d.unterschrift) gelesen.append(ctx.wer(d.unterschrift)); dazu(h("button", { onclick: async () => { const r = await kopieren(d.plain, feld, true); if (r) say(kopiertSatz(r, T, fill)); else say("Kopieren nicht erlaubt – der Text ist markiert (Strg+C).", true); } }, "Kopieren"));
      } catch (e) { probleme.push(T(e.message)); }
    }
    for (const trpf of r.dateien) { try { gelesen.append(ctx.zeigeDatei(await ctx.datei(trpf))); gut++; } catch (e) { probleme.push(T(e.message)); } }
    for (const k of r.bunde) { gelesen.append(bund(k)); gut++; }
    for (const b of r.berichte) { gelesen.append(empfehlung(T("Bericht der Gegenstelle: Sende ihr so."), b.beste)); gut++; }
    for (const t of r.tests) { gelesen.append(ergebnis(t)); gut++; }
    for (const t of r.teile) probleme.push(fill("{0}: {1} von {2} Paketen da, es fehlen noch {3}. Öffne die übrigen Aufnahmen oder bitte um Nachschub.", T(t.art), t.da, t.noetig, t.fehlen));
    if (r.leer.length) probleme.push(fill("Kein Tropfen-Ton gefunden in: {0}", r.leer.join(", ")));
    say((gut ? T("Aufnahme gelesen.") + " " : "") + probleme.slice(0, 3).join(" "), probleme.length > 0);
  });
  const bund = k => {
    const n = k.name || T("Schlüsselbund aus einer Aufnahme");
    return h("div", {}, h("p", {}, roh(fill("In der Aufnahme steckt der Schlüsselbund „{0}“.", n))), k.warn ? h("div", { class: "warnung" }, k.warn) : null,
      h("div", { class: "row" }, h("button", { class: "pri", onclick: versuche("", async () => { const neu = await ctx.bund({ ...k, name: n }); say(fill("Schlüsselbund „{0}“ übernommen ({1}).", neu.name, neu.fingerabdruck)); }) }, k.warn ? "Trotzdem übernehmen" : "Übernehmen")));
  };
  const uebernehmen = b => () => { merken({ stufe: b.stufe, rate: b.rate, level_db: b.level_db }); say("Übernommen. Lass die Lautstärke jetzt so wie beim Test."); };
  const empfehlung = (kopf, b, eigene = true) => h("div", {}, h("p", {}, h("b", {}, roh(kopf)), " ", b ? roh(dez(b.text)) : T("Auf dieser Strecke ist keine Einstellung sicher. Das Signal ist zu schwach oder zu stark gestört.")),
    b && eigene ? h("div", { class: "row" }, h("button", { class: "pri", onclick: uebernehmen(b) }, "Empfehlung übernehmen")) : null);
  // ---- Kanaltest
  const ergebnis = t => {
    const antwort = gegen => versuche("Mache die Antwort …", async () => { hin(aus, [(await rufe("ton_antwort", t.bericht, gegen)).wav], "Tropfen_Kanaltest_Antwort"); say("Antwort gespeichert. Spiele sie über dieselbe Strecke ab; die Gegenstelle öffnet ihre Aufnahme davon."); }), aus = h("div", {});
    return h("div", {}, empfehlung(fill("Kanaltest „{0}“: Die Gegenstelle kann dir so senden:", t.name), t.beste, false), t.uebersteuert ? h("div", { class: "warnung" }, "Die Aufnahme ist übersteuert. Nimm sie leiser auf.") : null,
      h("div", { class: "tab" }, h("table", {}, h("thead", {}, h("tr", {}, ["Band (Profil)", "Pegel", "Störabstand", "schnellste sichere Einstellung"].map(x => h("th", {}, x)))),
        h("tbody", {}, t.zeilen.map(z => h("tr", {}, h("td", {}, z.band), h("td", {}, roh(`${z.level_db} dB`)), h("td", {}, roh(`${ctx.zahl(z.snr)} dB`)), h("td", {}, z.text ? roh(dez(z.text)) : "– keine –")))))),
      note("Die Empfehlung gilt für die andere Richtung: Schicke sie der Gegenstelle als Antwort zurück."),
      h("div", { class: "row" }, h("button", { class: "pri", onclick: antwort(true) }, "Antwort-WAV: Ergebnis + Gegentest…"), h("button", { onclick: antwort(false) }, "Antwort-WAV: nur Ergebnis…"),
        t.beste ? h("button", { onclick: uebernehmen(t.beste) }, "Auch für mein Senden übernehmen") : null), aus);
  };

  return [karte("Als Ton-Datei speichern", note("Für Funkgeräte, Kabel und alles, was Töne überträgt: Tropfen macht aus einer Nachricht oder einer kleinen Datei Töne. Du spielst sie ab, die Gegenstelle nimmt sie auf und öffnet die Aufnahme."),
      h("label", {}, "Dein Text:", text),
      h("div", { class: "row" }, h("label", {}, "Tempo der Ton-Datei:", " ", stufe), h("label", {}, "Fehlerschutz:", " ", rate), h("label", {}, "Höchstens je Datei:", " ", lang)),
      h("div", { class: "row" },
        h("button", { class: "pri", onclick: versuche("Verschlüssele und mache Töne daraus …", async () => {
          if (!text.value) throw new Error("Erst Text eingeben.");
          const r = await rufe("ton_text", text.value, ctx.kr(), ctx.stufe(), wahl(), ctx.zusatz(), ctx.ich()); hin(ton, r.wavs, "Tropfen_Nachricht"); say(T("Ton-Datei gespeichert und zur Probe gelesen:") + " " + satz(r));
        }) }, "Text als Ton-Datei…"),
        h("button", { onclick: versuche("", async () => {
          const [f] = await ctx.pick("*/*"); if (!f) return; say("Verschlüssele und mache Töne daraus …");
          const r = await rufe("ton_datei", await dateiLesen(f), f.name, ctx.kr(), wahl(), ctx.zusatz(), ctx.ich()); hin(ton, r.wavs, f.name.replace(/\.[^.]*$/, "") + "_funk"); say(T("Ton-Datei gespeichert und zur Probe gelesen:") + " " + satz(r));
        }) }, "Datei als Ton-Datei…"),
        h("button", { onclick: versuche("Mache Nachschub …", async () => { const r = await rufe("ton_nachschub", 0); hin(ton, r.wavs, "Tropfen_Nachschub"); say(fill("Nachschub gespeichert: {0} neue Pakete. Jedes hilft, egal welche unterwegs verloren gingen.", r.pakete)); }) }, "Nachschub…")),
      note("Langsamer ist sicherer. Dateien gehen bis 4 MB, je kleiner, desto besser. Meldet die Gegenstelle fehlende Pakete, hilft „Nachschub“."), ton),
    karte("Aufnahme öffnen", h("div", { class: "row" }, h("button", { class: "pri", onclick: aufnahme }, "Aufnahme öffnen…")),
      note("WAV-Dateien, auch mehrere auf einmal. Nachrichten und Dateien entschlüsselt Tropfen gleich, einen Kanaltest wertet es aus."), gelesen),
    karte("Kanaltest", h("div", { class: "row" }, h("button", { onclick: versuche("Mache den Kanaltest …", async () => { const r = await rufe("ton_test"); hin(test, [r.wav], "Tropfen_Kanaltest"); say("Kanaltest gespeichert. Spiele ihn so laut ab, wie du später sendest."); }) }, "Kanaltest-WAV erzeugen…")),
      note("Findet das schnellste sichere Tempo: Du spielst den Kanaltest über eure Strecke ab. Die Gegenstelle öffnet ihre Aufnahme davon und schickt dir die Antwort. Öffnest du die, stellt Tropfen das beste Tempo ein."), test)];
}
