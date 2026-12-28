// (3.9.7) Geräte-Sync über einen Ordner, den ein Cloud-Programm abgleicht (OneDrive, Dropbox, Google Drive, Syncthing …), oder einen USB-Stick – dieselbe Datei
// und dieselben Regeln wie FolderTarget in tropfen/data/sync.py. Wie man an den Ordner kommt, hängt vom Gastgeber ab: BetterDiscord und Vencord kennen seinen
// Pfad, der Browser bekommt im Klick einen Griff. Den merkt er sich (IndexedDB), will nach einem Neustart aber meist noch einmal gefragt werden.
export const DATEI = "tropfen-sync.trps", GRENZE = 8 << 20;
export const passt = n => /^tropfen-sync.*\.trps$/i.test(n);

/** Ablageort aus einem Zugriff {namen() → [Name], lesen(Name) → Bytes, schreiben(Name, Bytes), weg(Name)}. Liest auch Konfliktkopien („tropfen-sync (1).trps“,
    „tropfen-sync-PC.trps“ …) und räumt sie weg, sobald sie zusammengeführt sind. */
export function ordnerZiel(z) {
  let kopien = [];
  return {
    kind: "ordner",
    async read() {
      kopien = []; const aus = [];
      for (const n of (await z.namen()).filter(passt).sort()) { const b = await z.lesen(n); if (b.length > GRENZE) continue; aus.push(b); if (n !== DATEI) kopien.push(n); }
      return aus;
    },
    async write(b) { await z.schreiben(DATEI, b); for (const n of kopien) await z.weg(n).catch(() => {}); },
  };
}

// ---------------------------------------------------------------- Browser
export const FRAGEN = "Der Browser will noch einmal gefragt werden, ob Tropfen in den Sync-Ordner darf: Klick auf „Jetzt abgleichen“.";
export const FEHLT = "Wähle zuerst den Ordner, den dein Cloud-Programm abgleicht.";
export const NUR_FENSTER = "Einen Ordner gleicht das Tropfen-Fenster der Browser-Erweiterung ab: Klick auf ihr Symbol, dann „Geräte-Sync“. Die Schlüsselbunde hier in Discord sind dieselben.";
export const KEIN_ORDNER = "Dieser Browser gibt Seiten keinen Zugriff auf Ordner (Chrome, Edge und Opera am PC können das). Nimm hier einen anderen Ablageort – oder die Tropfen-App.";
const WEG = "Der Sync-Ordner ist gerade nicht erreichbar. Gibt es ihn noch? Sonst wähle ihn neu.";
const lagerImKopf = () => { const m = new Map(), s = { put: (v, k) => { m.set(k, v); }, get: k => ({ result: m.get(k) }), getAllKeys: () => ({ result: [...m.keys()] }), delete: k => { m.delete(k); } }; return async (_art, tun) => { const r = tun(s); return r && r.result; }; };
function lagerPlatte(art, tun) {
  return new Promise((ja, nein) => {
    const o = indexedDB.open("tropfen-griffe", 1); o.onupgradeneeded = () => o.result.createObjectStore("g"); o.onerror = () => nein(o.error);
    o.onsuccess = () => { const db = o.result, t = db.transaction("g", art), r = tun(t.objectStore("g")); t.oncomplete = () => { db.close(); ja(r.result); }; t.onabort = t.onerror = () => { db.close(); nein(t.error); }; };
  });
}
/** Ordner im Browser: null, wo Seiten keinen Ordner bekommen (Firefox, Safari, eingebettete Fenster). Alle drei Arten: {waehlen() → Einstellungen dazu
    ({ordner: Pfad oder Name, …}) oder null = abgebrochen, zugriff(Einstellungen, fragen)}. fluechtig: den Griff nicht aufheben (web-src/speicher.js) */
export function browserOrdner(fluechtig = false) {
  if (typeof showDirectoryPicker !== "function" || !isSecureContext || window.top !== window) return null;
  const lager = fluechtig ? lagerImKopf() : lagerPlatte;
  return {
    /** nur im Klick, sonst erlaubt es der Browser nicht */
    async waehlen() {
      let g; try { g = await showDirectoryPicker({ id: "tropfen-sync", mode: "readwrite" }); } catch (e) { if (e.name === "AbortError") return null; throw e; }
      const ordner_id = crypto.randomUUID(); await lager("readwrite", s => s.put(g, ordner_id)); if (!fluechtig && navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
      return { ordner: g.name, ordner_id };
    },
    /** Nach einem gelungenen Abgleich: Griffe zu früheren Ordnern vergessen */
    async nurDiesen(cfg) { const da = await lager("readonly", s => s.getAllKeys()); for (const k of da) if (k !== cfg.ordner_id) await lager("readwrite", s => s.delete(k)); },
    /** fragen: Es war ein Klick, der Browser darf um Erlaubnis bitten */
    async zugriff(cfg, fragen) {
      const g = cfg.ordner_id && await lager("readonly", s => s.get(cfg.ordner_id)).catch(() => null); if (!g) throw new Error(FEHLT);
      const d = { mode: "readwrite" }; let darf = await g.queryPermission(d);
      if (darf !== "granted" && fragen) darf = await g.requestPermission(d).catch(() => "denied");
      if (darf !== "granted") throw Object.assign(new Error(FRAGEN), { kind: "erlaubnis" });
      const ruf = async p => { try { return await p; } catch { throw new Error(WEG); } };
      return {
        namen: () => ruf((async () => { const aus = []; for await (const [n, x] of g.entries()) if (x.kind === "file") aus.push(n); return aus; })()),
        lesen: n => ruf((async () => { const f = await (await g.getFileHandle(n)).getFile(); return new Uint8Array(await f.slice(0, GRENZE + 1).arrayBuffer()); })()),
        async schreiben(n, b) { await ruf((async () => { const w = await (await g.getFileHandle(n, { create: true })).createWritable(); await w.write(b); await w.close(); })()); },      // erst beim Schließen tauscht der Browser die alte aus
        async weg(n) { await g.removeEntry(n); },
      };
    },
  };
}

// ---------------------------------------------------------------- Oberfläche
/** Zeilen für die Seite „Geräte-Sync“. o: Ordner-Zugriff des Gastgebers oder null, dann steht grund da. wahl: die Einstellungen, in die eine neue Wahl kommt */
export function ordnerZeilen({ h, T, o, grund, wahl, say, note }) {
  if (!o) return [note(grund)];
  const name = h("span", { "data-notr": "1", style: "overflow-wrap:anywhere" }), zeig = () => { name.textContent = wahl.ordner || T()("noch keiner gewählt"); };
  zeig();
  return [h("div", { style: "display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0" }, h("button", { onclick: async () => { try { const n = await o.waehlen(); if (n) { delete wahl.ordner_id; Object.assign(wahl, n); zeig(); } } catch (e) { say(e.message, true); } } }, "Ordner wählen…"), name),
    note("Nimm einen Ordner, den dein Cloud-Programm auf allen Geräten abgleicht (z. B. OneDrive\\Tropfen) – oder einen USB-Stick. Tropfen legt dort die Datei „tropfen-sync.trps“ an.")];
}

// ---------------------------------------------------------------- Programme mit Dateizugriff
/** fs, path: wie in Node (BetterDiscord). waehlen() → Pfad oder "" */
export function pfadOrdner(fs, path, waehlen) {
  const ruf = tun => { try { return tun(); } catch { throw new Error(WEG); } };
  return {
    async waehlen() { const ordner = await waehlen(); return ordner ? { ordner } : null; },
    async zugriff(cfg) {
      const d = cfg.ordner; if (!d) throw new Error(FEHLT);
      return {
        namen: async () => ruf(() => fs.readdirSync(d)), lesen: async n => ruf(() => new Uint8Array(fs.readFileSync(path.join(d, n)))),
        async schreiben(n, b) { ruf(() => { const p = path.join(d, n); fs.writeFileSync(p + ".neu", b); fs.renameSync(p + ".neu", p); }); },
        async weg(n) { fs.unlinkSync ? fs.unlinkSync(path.join(d, n)) : fs.rmSync(path.join(d, n)); },
      };
    },
  };
}
/** Vencord: Der Teil im Hauptprogramm (native.ts) liest und schreibt, und nur Dateien „tropfen-sync….trps“ */
export function nativOrdner(n) {
  const ruf = async p => { try { return await p; } catch { throw new Error(WEG); } };
  return {
    async waehlen() { const ordner = await n.ordnerWaehlen(); return ordner ? { ordner } : null; },
    async zugriff(cfg) {
      const d = cfg.ordner; if (!d) throw new Error(FEHLT);
      return { namen: () => ruf(n.ordnerNamen(d)), lesen: async f => new Uint8Array(await ruf(n.ordnerLesen(d, f))), schreiben: (f, b) => ruf(n.ordnerSchreiben(d, f, b)), weg: f => ruf(n.ordnerWeg(d, f)) };
    },
  };
}
