// (3.9.4) Immer aktuell: neueste Version aus dem GitHub-Release holen – nur mit passender Prüfsumme (SHA256SUMS.txt
// desselben Releases bzw. die von GitHub gemeldete sha256 der Datei). Gemeinsam für Discord-Plugin, Web-App, Erweiterung.
// (3.9.7) Mit UNTERSCHRIFT.txt (unterschrift.js) zählen nur die dort unterschriebenen Prüfsummen; wer einmal eine gültige
// gesehen hat, übernimmt nichts ohne Unterschrift mehr (gleiche Regel wie tropfen/data/update.py, angaben).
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

/** Datei aus dem Release laden und prüfen → Uint8Array (wirft bei fehlender oder falscher Prüfsumme oder Unterschrift).
    merk: {unterschrieben: bool} – hat diese Installation schon einmal eine gültige Unterschrift gesehen? (wird hier gesetzt) */
export async function fetchVerified(http, rel, name, merk = {}, n) {
  const a = assetOf(rel, name);
  if (!a || !ALLOWED.test(a.browser_download_url || "")) throw new Error(`${name} fehlt im Release`);
  const laden = async x => { const r = await http("GET", x.browser_download_url, {}); if (r.status !== 200) throw new Error(`Download fehlgeschlagen (${r.status})`); return r.body; };
  const u = assetOf(rel, UNTERSCHRIFT);
  let want = null;
  if (u && ALLOWED.test(u.browser_download_url || "")) {
    const liste = await unterschriftLesen(await laden(u), String(rel.tag_name).replace(/^v/, ""), n);
    merk.unterschrieben = true;
    want = liste.get(name)?.[0] || null;
  } else if (!merk.unterschrieben) {
    want = /^sha256:([0-9a-f]{64})$/i.exec(a.digest || "")?.[1]?.toLowerCase() || null;
    const s = want ? null : assetOf(rel, "SHA256SUMS.txt");
    if (s && ALLOWED.test(s.browser_download_url || "")) {
      for (const line of dec(await laden(s)).split(/\r?\n/)) { const p = line.trim().split(/\s+/); if (p.length === 2 && p[1].replace(/^\*/, "") === name) want = p[0].toLowerCase(); }
    }
  }
  if (!want) throw new Error(merk.unterschrieben ? `${name} ist noch nicht unterschrieben – nicht übernommen` : `keine Prüfsumme für ${name}`);
  const body = await laden(a);
  if ((await sha256hex(body)) !== want) throw new Error("Prüfsumme stimmt nicht – nicht übernommen");
  return body;
}

export const pluginVersionOf = text => (/@version\s+([\d.]+)/.exec(text) || [])[1] || null;
