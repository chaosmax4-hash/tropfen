// (3.9.7) Ergebnisse jeder Größe speichern, ohne dass sie je ganz im Arbeitsspeicher liegen. Chrome und Edge schreiben Stück für Stück in die Datei, die man
// aussucht. Überall sonst sammelt der Browser auf seiner Platte und legt das Fertige am Ende in die Downloads: Chromium lagert große Blobs selbst aus, Firefox
// und Safari bekommen dafür eine Datei im eigenen Bereich dieser Seite (OPFS), die danach wieder verschwindet.
const oben = () => typeof isSecureContext === "boolean" && isSecureContext && window.top === window;
export const kannWaehlen = () => typeof showSaveFilePicker === "function" && oben();
export const kannOeffnen = () => typeof showOpenFilePicker === "function" && oben();
const TMP = "tropfen-ablage-", GROSS = 1 << 28, STUECK = 1 << 25;
const chromium = () => typeof navigator !== "undefined" && (!!navigator.userAgentData || /Chrome\//.test(navigator.userAgent || ""));

async function eigene(name) {
  const dir = await navigator.storage.getDirectory(), n = TMP + crypto.randomUUID(); let los;
  await new Promise(da => { navigator.locks.request(n, () => { da(); return new Promise(r => { los = r; }); }); });      // solange sie gebraucht wird, räumt sie kein anderer Tab weg
  try {
    const hd = await dir.getFileHandle(n, { create: true }), w = await hd.createWritable(), weg = async () => { await dir.removeEntry(n).catch(() => {}); los(); };
    return { name, direkt: false, schreiben: b => w.write(b), async fertig() { await w.close(); const f = await hd.getFile(); setTimeout(weg, 3600e3); return f; }, async weg() { await w.abort().catch(() => {}); await weg(); } };
  } catch (e) { los(); throw e; }
}
/** Beim Start: was ein geschlossener Tab oder ein Absturz übrig ließ */
export async function aufraeumen() {
  try {
    const dir = await navigator.storage.getDirectory();
    for await (const n of dir.keys()) if (n.startsWith(TMP)) await navigator.locks.request(n, { ifAvailable: true }, async l => { if (l) await dir.removeEntry(n); });
  } catch { /* gibt es hier nicht */ }
}

/** Im Klick aufrufen (sonst erlaubt der Browser keine Auswahl) → {name, direkt, schreiben(Bytes), fertig() → null oder Blob/Datei zum Herunterladen, weg()};
    null = abgebrochen. waehlen: fragen, wohin. groesse: ungefähr, wenn bekannt */
export async function senke(name, { waehlen = true, groesse = 0, arten } = {}) {
  if (waehlen && kannWaehlen()) try {
    const hd = await showSaveFilePicker({ suggestedName: name, ...(arten ? { types: arten } : {}) }), leer = !(await hd.getFile()).size, w = await hd.createWritable();
    return { name: hd.name, griff: hd, direkt: true, schreiben: b => w.write(b), async fertig() { await w.close(); return null; }, async weg() { await w.abort().catch(() => {}); if (leer && hd.remove) await hd.remove().catch(() => {}); } };
  } catch (e) { if (e.name === "AbortError") return null; /* hier nicht erlaubt: über die Downloads */ }
  if (groesse > GROSS && !chromium() && navigator.storage && navigator.storage.getDirectory && navigator.locks) try { return await eigene(name); } catch { /* privates Fenster: dann so */ }
  let teile = [], rest = [], n = 0;
  return { name, direkt: false, schreiben(b) { rest.push(b); n += b.length ?? b.size; if (n > STUECK) { teile.push(new Blob(rest)); rest = []; n = 0; } }, fertig() { const f = new Blob([...teile, ...rest]); teile = rest = null; return f; }, weg() { teile = rest = null; } };
}

/** Datei zum Bearbeiten öffnen → [Datei, Griff zum Zurückschreiben oder null]; null = abgebrochen. sonst(): gewöhnliche Auswahl */
export async function oeffnen(arten, sonst) {
  if (kannOeffnen()) try { const [hd] = await showOpenFilePicker(arten ? { types: arten } : {}); return [await hd.getFile(), hd]; } catch (e) { if (e.name === "AbortError") return null; }
  const [f] = await sonst(); return f ? [f, null] : null;
}
/** Nur Geändertes in eine vorhandene Datei schreiben: [[ab, Bytes | Blob], …]. Der Browser macht dafür eine Kopie und tauscht sie am Ende aus – geht etwas
    schief, bleibt die alte, wie sie war. → die neue Datei */
export async function flicken(griff, stuecke) {
  if (griff.requestPermission && await griff.queryPermission({ mode: "readwrite" }) !== "granted" && await griff.requestPermission({ mode: "readwrite" }) !== "granted") throw new Error("Der Browser darf nicht in diese Datei schreiben. Erlaube es und versuche es noch einmal.");
  const w = await griff.createWritable({ keepExistingData: true });
  try { for (const [ab, d] of stuecke) await w.write({ type: "write", position: ab, data: d }); } catch (e) { await w.abort().catch(() => {}); throw e; }
  await w.close(); return griff.getFile();
}
/** Dasselbe als neue Datei: Unverändertes kommt aus der alten (alt null = lauter Nullen), ohne dass etwas in den Arbeitsspeicher muss */
export function zusammen(alt, groesse, stuecke) {
  const teile = []; let p = 0, null_ = null;
  const bis = e => { if (alt) { if (e > p) teile.push(alt.slice(p, e)); } else for (null_ = null_ || new Blob([new Uint8Array(1 << 20)]); p < e;) { const n = Math.min(1 << 20, e - p); teile.push(n === 1 << 20 ? null_ : null_.slice(0, n)); p += n; } p = e; };
  for (const [ab, d] of stuecke) { bis(ab); teile.push(d); p = ab + (d.length ?? d.size); }
  bis(groesse); return new Blob(teile, { type: "application/octet-stream" });
}
