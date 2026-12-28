// (3.9.7) „Was gehört zu diesem Schlüsselbund?“ in Web-App, Erweiterung und Discord – wie tropfen/app/zuordnen.py: einen Ordner nach verschlüsselten Dateien und
// Laufwerk-Dateien durchsuchen und den Schlüsselbund probieren. Gelesen wird nur ihr Anfang, gerechnet im Rechen-Thread (worker.js gehoert).
import { ordnerWaehlen } from "./ordner.js";
import { ENDE, KOPF, istTeil } from "./teile.js";
const pfad = f => f.webkitRelativePath || f.name;
/** [{f: Datei (bei einer aufgeteilten ihr erster Teil), daten: Datei oder Blob}] – die Prüfsummen der Teile sind hier egal, es geht nur um den Anfang */
export async function sammeln(files) {
  const aus = [], sets = new Map();
  for (const f of files.filter(f => /\.(trpf|tlw)$/i.test(f.name)).sort((a, b) => pfad(a).localeCompare(pfad(b)))) {
    const k = new Uint8Array(await f.slice(0, KOPF).arrayBuffer().catch(() => new ArrayBuffer(0))); if (!istTeil(k)) { aus.push({ f, daten: f }); continue; }
    const id = k.slice(8, 16).join(), nr = new DataView(k.buffer).getUint32(16); let l = sets.get(id); if (!l) { sets.set(id, l = []); aus.push({ l }); } l.push([nr, f]);
  }
  for (const x of aus) if (x.l) { x.l.sort((a, b) => a[0] - b[0]); x.f = x.l[0][1]; x.daten = new Blob(x.l.map(([, f]) => f.slice(KOPF, f.size - ENDE))); }
  return aus;
}

/** kr: der Schlüsselbund (mit name). engine: für jede Datei ein Auftrag. laeuft(p, text): zeigt „Abbrechen“ (Plugin), sonst null */
export function suchView({ h, T, fill, say, note, engine, kr, fmtSize, laeuft = null }) {
  const liste = h("ul", { class: "list", style: "max-height:50vh;overflow:auto" }), kopier = h("button", { hidden: true, onclick: async () => { try { await navigator.clipboard.writeText(treffer.map(pfad).join("\n")); say("Liste kopiert."); } catch { say("Kopieren nicht erlaubt.", true); } } }, "Liste kopieren"), roh = s => document.createTextNode(String(s));
  let treffer = [];
  const suchen = async () => {
    const alle = await sammeln(await ordnerWaehlen(h));
    treffer = []; liste.replaceChildren(); kopier.hidden = true; if (!alle.length) return say("Dort liegen keine Tropfen-Dateien.", true);
    let unlesbar = 0;
    for (const [i, { f, daten }] of alle.entries()) {
      say(`${fill("{0} von {1}", i + 1, alle.length)}: ${f.name}`);
      try {
        const p = engine.call("gehoert", daten, kr, /\.tlw$/i.test(f.name)); if (laeuft) laeuft(p, f.name);
        if (await p) { treffer.push(f); liste.append(h("li", {}, h("span", { style: "overflow-wrap:anywhere" }, roh(pfad(f))), h("span", { class: "fpw" }, roh(fmtSize(daten.size))))); }
      } catch (e) { if (e.kind === "abbruch") { kopier.hidden = !treffer.length; return say(fill("Abgebrochen. Bis dahin gefunden: {0}.", treffer.length)); } unlesbar++; }
    }
    kopier.hidden = !treffer.length; say(fill("{0} von {1} Dateien gehören dazu.", treffer.length, alle.length) + (unlesbar ? " " + fill("{0} ließen sich nicht lesen.", unlesbar) : ""));
  };
  return h("div", {}, note("Tropfen sucht in einem Ordner und allen Unterordnern nach verschlüsselten Dateien und Laufwerk-Dateien und probiert diesen Schlüsselbund. Nichts wird verändert. Jede Datei dauert ein paar Sekunden, weil ihre Schlüssel absichtlich langsam zu berechnen sind."),
    h("div", { class: "row" }, h("button", { class: "pri", onclick: () => suchen().catch(e => say(e.message, true)) }, "Ordner durchsuchen…"), kopier), liste);
}
