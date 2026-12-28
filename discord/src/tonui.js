// (3.9.7) Seite „Ton“ in Web-App, Browser-Erweiterung und Discord: Nachrichten und kleine Dateien als Ton-Datei (WAV), Aufnahmen lesen, Kanaltest.
// Gerechnet wird im Rechen-Thread (funk/ton.js), die Töne sind dieselben wie in der App.
import { BFSK_STANDARD, istBits } from "./funk/bfsk.js";
import { OFDM_MODS, OFDM_MOD_NAMES, OFDM_PROFILE_DEFS, OFDM_RATE_NAMES } from "./funk/ofdm.js";
import { HAND_STUFEN, handText } from "./funk/presets.js";
import { dateiLesen, kopieren, kopiertSatz } from "./helfer.js";

const RATEN = ["1/2 (Standard)", "2/3", "3/4", "5/6", "1/3 (am robustesten)"], LAENGEN = [[0, "beliebig lang"], [30, "30 Sekunden"], [60, "60 Sekunden"], [120, "2 Minuten"]];
export const TON_STANDARD = { stufe: 6, rate: 0, level_db: 0, max_wav_s: 0, verfahren: "ofdm" };
const SPITZEN = { leistung: "Leistung (Standard)", sauber: "Sauber (sehr gutes Signal)" }, PEGEL = [0, -2, -4, -6, -8, -10, -12, -15, -18, -21, -24];

/** ctx: {h, T, fill, say(text, schlecht), karte(titel, …), note(text), rufe(aufgabe, …) → Promise, kr(), stufe(), wahl, merken(wahl), entwurf: {ton}, download, pick,
    fmtSize, zahl(x), bunde() → alle Schlüsselbunde, der gewählte zuerst, nachricht(code) → {plain, stage, kr, unterschrift}, wer(Unterschrift) → Element (signaturen.js), ich() → eigene Unterschrift oder null, datei(trpf) → entschlüsselte Datei, zeigeDatei(datei) → Element, bund(k) → gespeicherter Schlüsselbund} */
export function tonSeite(ctx) {
  const { h, T, fill, say, karte, note, rufe, download, entwurf } = ctx, roh = s => document.createTextNode(String(s)), wahl = () => ({ ...TON_STANDARD, ...ctx.wahl });
  const dez = s => (T.dez === "." ? s.replace(/(\d),(\d)/g, "$1.$2") : s);      // „4,1 kbit/s“ kommt fertig aus dem Rechenteil
  const stufe = h("select", {}), rate = h("select", {}, RATEN.map((t, i) => h("option", { value: String(i) }, t))), lang = h("select", {}, LAENGEN.map(([s, t]) => h("option", { value: String(s) }, t)));
  const zeichnen = () => {
    const w = wahl(); stufe.replaceChildren(...HAND_STUFEN.map((_, i) => h("option", { value: String(i + 1) }, roh(dez(T(handText(i + 1, w.rate)))))));
    stufe.value = String(w.stufe); rate.value = String(w.rate); lang.value = String(w.max_wav_s);
  };
  const merken = neu => { ctx.merken({ ...wahl(), ...neu }); zeichnen(); werteZeigen(); };
  stufe.onchange = () => merken({ stufe: +stufe.value }); rate.onchange = () => merken({ rate: +rate.value }); lang.onchange = () => merken({ max_wav_s: +lang.value }); zeichnen();
  // ---- Verfahren und Einzelwerte (wie „Alle Einzelwerte zeigen“ in der App). Sie gelten nur, solange der Haken gesetzt ist
  const einzel = () => { const w = wahl(), [pid, b] = HAND_STUFEN[w.stufe - 1]; return { pid, b, ri: w.rate, level_db: w.level_db, lead_s: 0.5, frame_s: 12, max_wav_s: w.max_wav_s, extra_pct: 10, spitze: "leistung", sr: 48000, ...w.werte }; };
  const zumSenden = () => { const w = wahl(); return { ...w, einzeln: w.details ? einzel() : null, bfsk: w.details ? { ...BFSK_STANDARD, ...w.bfsk } : null }; };
  const verfahren = h("select", { onchange: () => merken({ verfahren: verfahren.value }) }, h("option", { value: "ofdm" }, "OFDM-Funkmodem (schnell, empfohlen)"), h("option", { value: "bfsk" }, "BFSK (einfach, etwa 1 kbit/s)")); verfahren.value = wahl().verfahren;
  const alle = h("input", { type: "checkbox", checked: !!wahl().details, onchange: () => merken({ details: alle.checked }) }), werte = h("div", {}), tempoZeile = h("div", { class: "row" });
  const setz = (art, k) => v => merken({ [art]: { ...(art === "werte" ? einzel() : { ...BFSK_STANDARD, ...wahl().bfsk }), [k]: v } });
  const auswahl = (name, liste, wert, tun) => { const s = h("select", { onchange: () => tun(typeof liste[0][0] === "number" ? +s.value : s.value) }, liste.map(([w, t]) => h("option", { value: String(w) }, t))); s.value = String(wert); return h("label", {}, name, " ", s); };
  const zahlfeld = (name, wert, tun) => { const f = h("input", { type: "text", inputmode: "decimal", style: "width:84px", value: String(wert).replace(".", T.dez === "." ? "." : ",") }); f.onchange = () => { const v = parseFloat(f.value.replace(",", ".")); if (Number.isFinite(v)) tun(v); else werteZeigen(); }; return h("label", {}, name, " ", f); };
  function werteZeigen() {
    const w = wahl(), e = einzel(), b = { ...BFSK_STANDARD, ...w.bfsk }, ofdm = w.verfahren !== "bfsk"; verfahren.value = w.verfahren; tempoZeile.hidden = !ofdm; tempoZeile.style.display = ofdm ? "" : "none"; for (const x of [stufe, rate, lang]) x.disabled = !!w.details;
    if (!w.details) { werte.replaceChildren(ofdm ? "" : note("BFSK hat ein festes Tempo; „Tempo“ und „Fehlerschutz“ gelten nur für OFDM.")); return; }
    const o = k => setz("werte", k), f = k => setz("bfsk", k);
    werte.replaceChildren(h("div", { class: "row" }, ...(ofdm ? [auswahl("Band", Object.entries(OFDM_PROFILE_DEFS).map(([p, [n]]) => [+p, `P${p} · ${T(n)}`]), e.pid, o("pid")), auswahl("Modulation", OFDM_MODS.map(m => [m, `${OFDM_MOD_NAMES[m]} (${fill("{0} Bit/Symbol", m)})`]), e.b, o("b")),
      auswahl("Fehlerschutz (Coderate)", OFDM_RATE_NAMES.map((n, i) => [i, n]), e.ri, o("ri")), auswahl("Pegel", PEGEL.map(p => [p, `${p} dB`.replace("-", "−")]), PEGEL.reduce((a, p) => (Math.abs(p - e.level_db) < Math.abs(a - e.level_db) ? p : a)), o("level_db")),
      zahlfeld("Vorlauf (s)", e.lead_s, o("lead_s")), auswahl("Spitzenbegrenzung", Object.entries(SPITZEN), e.spitze, o("spitze")), zahlfeld("Rahmenlänge (s)", e.frame_s, o("frame_s")), zahlfeld("Länge je WAV (s, 0 = frei)", e.max_wav_s, o("max_wav_s")),
      zahlfeld("Zusatzpakete (%)", e.extra_pct, o("extra_pct")), zahlfeld("Abtastrate (Hz)", e.sr, o("sr"))]
      : [zahlfeld("Bits je Sekunde", b.bps, f("bps")), zahlfeld("Ton für 0 (Hz)", b.f0, f("f0")), zahlfeld("Ton für 1 (Hz)", b.f1, f("f1")), zahlfeld("Abtastrate (Hz)", b.sr, f("sr"))])),
      ofdm ? "" : h("label", {}, (() => { const m = h("input", { type: "checkbox", checked: w.messen !== false, onchange: () => merken({ messen: m.checked }) }); return m; })(), " ", "Aufnahmen automatisch messen und Bitfehler korrigieren"));
  }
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
    const r = await rufe("ton_lesen", liste, ctx.bunde(), zumSenden()), dazu = (...e) => gelesen.append(h("div", { class: "row" }, ...e)); let gut = 0, probleme = [...r.fehler];
    for (const n of r.nachrichten) {
      try {
        const d = await ctx.nachricht(n.code), feld = h("textarea", { rows: 3, readOnly: true, value: d.plain }); gut++;
        gelesen.append(h("label", {}, roh(fill("Nachricht (S{0}, „{1}“):", d.stage, d.kr)), feld)); if (n.info) gelesen.append(note(roh(n.info))); if (d.unterschrift) gelesen.append(ctx.wer(d.unterschrift)); dazu(h("button", { onclick: async () => { const r = await kopieren(d.plain, feld, true); if (r) say(kopiertSatz(r, T, fill)); else say("Kopieren nicht erlaubt – der Text ist markiert (Strg+C).", true); } }, "Kopieren"));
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
  const uebernehmen = b => () => { merken({ stufe: b.stufe, rate: b.rate, level_db: b.level_db, werte: null, verfahren: "ofdm" }); say("Übernommen. Lass die Lautstärke jetzt so wie beim Test."); };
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

  // ---- Bits
  const bits = h("textarea", { rows: 4, spellcheck: "false", placeholder: "0110100001101001 …" }), inv = h("input", { type: "checkbox" }), rev = h("input", { type: "checkbox" }), ausBits = h("div", {});
  const bitKarte = karte("Bits (für Fortgeschrittene)", note("Dieselbe Nachricht als Nullen und Einsen – für eigene Geräte und Versuche. Beim Entschlüsseln findet Tropfen selbst heraus, wie herum sie gehören, und korrigiert einzelne Bitfehler."),
    h("div", { class: "row" }, h("label", {}, inv, " ", "Invertieren (0 und 1 tauschen)"), h("label", {}, rev, " ", "Rückwärts (Bits umkehren)")), bits,
    h("div", { class: "row" }, h("button", { onclick: versuche("Verschlüssele …", async () => { if (!text.value) throw new Error("Erst Text eingeben."); bits.value = await rufe("bits_aus", text.value, ctx.kr(), ctx.stufe(), { inv: inv.checked, rev: rev.checked }, ctx.zusatz(), ctx.ich()); ausBits.replaceChildren(); say(fill("Dein Text als {0} Bits.", bits.value.length)); }) }, "Text oben in Bits umwandeln"),
      h("button", { onclick: async () => { const r = bits.value && await kopieren(bits.value, bits); if (r) say(kopiertSatz(r, T, fill)); } }, "Kopieren"),
      h("button", { onclick: versuche("Entschlüssele …", async () => {
        if (!istBits(bits.value)) throw new Error("Hier gehören nur Nullen und Einsen hinein, mindestens acht."); ausBits.replaceChildren();
        const f = await rufe("bits_lesen", bits.value, ctx.bunde(), { inv: inv.checked, rev: rev.checked }), d = await ctx.nachricht(f.code), feld = h("textarea", { rows: 3, readOnly: true, value: d.plain });
        ausBits.append(h("label", {}, roh(fill("Nachricht (S{0}, „{1}“):", d.stage, d.kr)), feld), note(roh(f.info))); if (d.unterschrift) ausBits.append(ctx.wer(d.unterschrift)); say("Entschlüsselt.");
      }) }, "Bits entschlüsseln")), ausBits);
  werteZeigen();

  return [karte("Als Ton-Datei speichern", note("Für Funkgeräte, Kabel und alles, was Töne überträgt: Tropfen macht aus einer Nachricht oder einer kleinen Datei Töne. Du spielst sie ab, die Gegenstelle nimmt sie auf und öffnet die Aufnahme."),
      h("label", {}, "Dein Text:", text),
      h("div", { class: "row" }, h("label", {}, "Verfahren:", " ", verfahren), h("label", {}, alle, " ", "Alle Einzelwerte zeigen")),
      (tempoZeile.append(h("label", {}, "Tempo der Ton-Datei:", " ", stufe), h("label", {}, "Fehlerschutz:", " ", rate), h("label", {}, "Höchstens je Datei:", " ", lang)), tempoZeile), werte,
      h("div", { class: "row" },
        h("button", { class: "pri", onclick: versuche("Verschlüssele und mache Töne daraus …", async () => {
          if (!text.value) throw new Error("Erst Text eingeben.");
          const r = await rufe("ton_text", text.value, ctx.kr(), ctx.stufe(), zumSenden(), ctx.zusatz(), ctx.ich()); hin(ton, r.wavs, "Tropfen_Nachricht"); say(T("Ton-Datei gespeichert und zur Probe gelesen:") + " " + satz(r));
        }) }, "Text als Ton-Datei…"),
        h("button", { onclick: versuche("", async () => {
          const [f] = await ctx.pick("*/*"); if (!f) return; say("Verschlüssele und mache Töne daraus …");
          const r = await rufe("ton_datei", await dateiLesen(f), f.name, ctx.kr(), zumSenden(), ctx.zusatz(), ctx.ich()); hin(ton, r.wavs, f.name.replace(/\.[^.]*$/, "") + "_funk"); say(T("Ton-Datei gespeichert und zur Probe gelesen:") + " " + satz(r));
        }) }, "Datei als Ton-Datei…"),
        h("button", { onclick: versuche("Mache Nachschub …", async () => { const r = await rufe("ton_nachschub", 0); hin(ton, r.wavs, "Tropfen_Nachschub"); say(fill("Nachschub gespeichert: {0} neue Pakete. Jedes hilft, egal welche unterwegs verloren gingen.", r.pakete)); }) }, "Nachschub…")),
      note("Langsamer ist sicherer. Dateien gehen bis 4 MB, je kleiner, desto besser. Meldet die Gegenstelle fehlende Pakete, hilft „Nachschub“."), ton),
    karte("Aufnahme öffnen", h("div", { class: "row" }, h("button", { class: "pri", onclick: aufnahme }, "Aufnahme öffnen…")),
      note("WAV-Dateien, auch mehrere auf einmal. Nachrichten und Dateien entschlüsselt Tropfen gleich, einen Kanaltest wertet es aus."), gelesen),
    karte("Kanaltest", h("div", { class: "row" }, h("button", { onclick: versuche("Mache den Kanaltest …", async () => { const r = await rufe("ton_test"); hin(test, [r.wav], "Tropfen_Kanaltest"); say("Kanaltest gespeichert. Spiele ihn so laut ab, wie du später sendest."); }) }, "Kanaltest-WAV erzeugen…")),
      note("Findet das schnellste sichere Tempo: Du spielst den Kanaltest über eure Strecke ab. Die Gegenstelle öffnet ihre Aufnahme davon und schickt dir die Antwort. Öffnest du die, stellt Tropfen das beste Tempo ein."), test), bitKarte];
}
