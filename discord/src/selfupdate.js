// (3.9.4) Immer aktuell: neueste Version aus dem GitHub-Release holen. Gemeinsam für Discord-Plugin, Web-App, Erweiterung.
// (3.9.7) Es zählen nur die Prüfsummen, die in UNTERSCHRIFT.txt (unterschrift.js) unterschrieben sind (gleiche Regel wie
// tropfen/data/update.py, angaben).
import { NAME as UNTERSCHRIFT, unterschriftLesen } from "./unterschrift.js";
export const API = "https://api.github.com/repos/chaosmax4-hash/tropfen/releases/latest";
export const RELEASES = "https://github.com/chaosmax4-hash/tropfen/releases/latest";
export const INTERVAL = 6 * 3600 * 1000;

// (3.9.7, Grok C-21) wie update.py: nur DIESES Repository (Besitzer/Name fest, nicht nur github.com); Versionsnummer
// muss eine Zahlenfolge sein; auch SHA256SUMS.txt nur von dort
const ALLOWED = /^https:\/\/github\.com\/chaosmax4-hash\/tropfen\/releases\/download\//;
export const VERSION_RX = /^v?\d+(\.\d+){1,3}$/;
export const erlaubt = url => ALLOWED.test(url || "");
const dec = b => new TextDecoder().decode(b);

export function vcmp(a, b) {
  const x = String(a || "").match(/\d+/g) || [], y = String(b || "").match(/\d+/g) || [];
  for (let i = 0; i < Math.max(x.length, y.length); i++) { const d = (+x[i] || 0) - (+y[i] || 0); if (d) return d > 0 ? 1 : -1; }
  return 0;
}

export async function sha256hex(bytes) {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return Array.from(h, b => b.toString(16).padStart(2, "0")).join("");
}

/** http(method, url, headers) → {status, body: Uint8Array} */
export async function latestRelease(http) {
  const r = await http("GET", API, { Accept: "application/vnd.github+json" });
  if (r.status !== 200) throw new Error(`GitHub antwortet nicht (${r.status})`);
  const rel = JSON.parse(dec(r.body));
  if (!rel || rel.draft || rel.prerelease || !VERSION_RX.test(String(rel.tag_name || ""))) throw new Error("kein gültiges Release");
  return rel;
}

export const assetOf = (rel, name) => (rel.assets || []).find(a => a && a.name === name) || null;
export const assetLike = (rel, rx) => (rel.assets || []).find(a => a && rx.test(a.name || "")) || null;

/** Datei aus dem Release laden und prüfen → Uint8Array (wirft bei fehlender oder falscher Unterschrift oder Prüfsumme). */
export async function fetchVerified(http, rel, name, n) {
  const a = assetOf(rel, name);
  if (!a || !ALLOWED.test(a.browser_download_url || "")) throw new Error(`${name} fehlt im Release`);
  const laden = async x => { const r = await http("GET", x.browser_download_url, {}); if (r.status !== 200) throw new Error(`Download fehlgeschlagen (${r.status})`); return r.body; };
  const u = assetOf(rel, UNTERSCHRIFT);
  const liste = u && ALLOWED.test(u.browser_download_url || "") ? await unterschriftLesen(await laden(u), String(rel.tag_name).replace(/^v/, ""), n) : new Map();
  const want = liste.get(name)?.[0];
  if (!want) throw new Error(`${name} ist noch nicht unterschrieben – nicht übernommen`);
  const body = await laden(a);
  if ((await sha256hex(body)) !== want) throw new Error("Prüfsumme stimmt nicht – nicht übernommen");
  return body;
}

export const pluginVersionOf = text => (/@version\s+([\d.]+)/.exec(text) || [])[1] || null;
