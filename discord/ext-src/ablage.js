// Gemeinsame Ablage der Browser-Erweiterung (chrome.storage.local) für das Erweiterungs-Fenster (panel-init.js) und Tropfen auf
// discord.com (engine-frame.js). Schlüsselbunde, ihren Papierkorb und die Schutz-Angaben teilen sich beide; die Sync-Einstellungen hat jeder für sich.
// (3.9.7) Der Tresor-Schlüssel liegt nur in chrome.storage.session: im Arbeitsspeicher, weg beim Schließen des Browsers, für
// Webseiten nicht erreichbar.
const S = chrome.storage.local, SITZUNG = "tropfen.tresor_sitzung";
const GEMEINSAM = { keyrings: "tropfen.keyrings", keyrings_beschaedigt: "tropfen.keyrings_beschaedigt", papierkorb: "tropfen.papierkorb", papierkorb_beschaedigt: "tropfen.papierkorb_beschaedigt",
  unterschriften: "tropfen.unterschriften", unterschriften_beschaedigt: "tropfen.unterschriften_beschaedigt", tresor: "tropfen.tresor", einmal: "tropfen.einmal", versuche: "tropfen.versuche", protokoll: "tropfen.protokoll" };
const PANEL = { ...GEMEINSAM, sync: "tropfen.sync", sync_beschaedigt: "tropfen.sync_beschaedigt", dc_sync: "tropfen.dc.sync" };
const sauber = k => "tropfen.dc." + String(k).replace(/[^\w.-]/g, "_");

/** Name in der Ablage. seite: "panel" (Erweiterungs-Fenster) oder "discord" (Plugin auf discord.com) */
export const name = (seite, k) => seite === "panel" ? PANEL[k] || "tropfen." + k : k === "panel_sync" ? PANEL.sync : GEMEINSAM[k] || sauber(k);
export async function laden(seite, k) { const n = name(seite, k), v = await S.get(n); return v[n] === undefined ? null : v[n]; }
export async function speichern(seite, k, v) { await S.set({ [name(seite, k)]: v }); }

export const sitzung = chrome.storage.session ? {
  async laden() { return (await chrome.storage.session.get(SITZUNG))[SITZUNG] || null; },
  async speichern(v) { if (v) await chrome.storage.session.set({ [SITZUNG]: v }); else await chrome.storage.session.remove(SITZUNG); },
  /** (3.9.7) Hat der Hintergrund-Teil gesperrt (background.js)? {t, grund} – einmal abgeholt, ist es weg */
  async gesperrt() { const k = "tropfen.gesperrt", g = (await chrome.storage.session.get(k))[k]; if (g) await chrome.storage.session.remove(k); return g || null; },
} : null;

/** Einmalig: Schlüsselbunde und Sync-Einstellungen aus dem bisherigen Fenster-Speicher (localStorage der Erweiterung) in die
 *  gemeinsame Ablage übernehmen – nur hinzufügen – und dort löschen: es bleibt keine zweite, lesbare Fassung liegen. */
export async function umzug() {
  try {
    const kr = localStorage.getItem("tropfen.keyrings"), sy = localStorage.getItem("tropfen.sync");
    if (kr != null) {
      const cur = await laden("panel", "keyrings");
      if (!localStorage.getItem("tropfen.shared_ok")) {
        if (cur && !Array.isArray(cur)) return;                 // schon verschlüsselt (kommt nur vor, wenn der Umzug vorher scheiterte): nichts anfassen
        const ids = new Set((cur || []).map(k => k && k.id));
        await speichern("panel", "keyrings", (cur || []).concat(JSON.parse(kr).filter(k => k && k.id && !ids.has(k.id))));
        localStorage.setItem("tropfen.shared_ok", "1");
      }
      localStorage.removeItem("tropfen.keyrings");
    }
    if (sy != null) {
      if (await laden("panel", "sync") == null) await speichern("panel", "sync", JSON.parse(sy));
      localStorage.removeItem("tropfen.sync");
    }
  } catch (e) { console.warn("[Tropfen] Umzug der Schlüsselbunde:", e); }
}

/** fn(name) bei jeder Änderung durch ein anderes Fenster: "keyrings", "tresor", "sync", "tresor_sitzung", "alles_zu" (Taste) oder ein Name des Plugins */
export function beobachten(seite, fn) {
  chrome.storage.onChanged.addListener((ch, bereich) => {
    for (const n of Object.keys(ch)) {
      if (bereich === "session") { if (n === SITZUNG) fn("tresor_sitzung"); else if (n === "tropfen.alles_zu") fn("alles_zu"); continue; }
      if (bereich !== "local") continue;
      const g = Object.keys(GEMEINSAM).find(k => GEMEINSAM[k] === n);
      if (g) fn(g); else if (seite === "discord" && n.startsWith("tropfen.dc.")) fn(n.slice(11)); else if (seite === "panel" && n === PANEL.sync) fn("sync");
    }
  });
}
