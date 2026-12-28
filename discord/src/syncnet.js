// Geräte-Sync: Ablageorte (GitHub-Gist, GitHub-Repository, eigener Server) über host.http – Netz läuft im Discord-Hauptteil, der Ordner in syncordner.js,
// Kryptografie und Zusammenführen im Rechen-Thread (worker.js: sync_run / sync_export).
import { ordnerZiel } from "./syncordner.js";
export const FILE_NAME = "tropfen-sync.trps";
const TE = new TextEncoder(), TD = new TextDecoder();
const b64 = b => { let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); return btoa(s); };
const unb64 = s => Uint8Array.from(atob(s.replace(/\s+/g, "")), c => c.charCodeAt(0));
export class Conflict extends Error { constructor() { super("Ein anderes Gerät hat gleichzeitig gespeichert – nochmal …"); } }

const gh = t => ({ Authorization: "Bearer " + t.trim(), Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" });

/** ordner: Zugriff auf den gewählten Ordner (syncordner.js), nur für art „ordner“ */
export function target(http, z, ordner = null) {
  if (z.art === "ordner" && ordner) return ordnerZiel(ordner);
  if (z.art === "gist") {
    let id = (z.gist_id || "").trim();
    return {
      kind: "gist", get id() { return id; },
      async read() {
        if (!id) return [];
        const r = await http("GET", "https://api.github.com/gists/" + id, gh(z.token));
        if (r.status === 404) return [];
        if (r.status !== 200) throw new Error(`GitHub-Gist: Fehler ${r.status} (Token/Gist-ID prüfen).`);
        const f = JSON.parse(TD.decode(r.body)).files?.[FILE_NAME];
        if (!f) return [];
        if (f.truncated) { const x = await http("GET", f.raw_url, { Authorization: "Bearer " + z.token.trim() }); return x.status === 200 ? [x.body] : []; }
        return [TE.encode(f.content)];
      },
      async write(blob) {
        const body = { files: { [FILE_NAME]: { content: TD.decode(blob) } } };
        if (!id) Object.assign(body, { description: "Tropfen-Sync (verschlüsselt)", public: false });
        const r = await http(id ? "PATCH" : "POST", "https://api.github.com/gists" + (id ? "/" + id : ""), { ...gh(z.token), "Content-Type": "application/json" }, TE.encode(JSON.stringify(body)));
        if (r.status !== 200 && r.status !== 201) throw new Error(`GitHub-Gist: Speichern fehlgeschlagen (${r.status}).`);
        if (!id) id = JSON.parse(TD.decode(r.body)).id;
      },
    };
  }
  if (z.art === "repo") {
    if (!/^[\w.-]+\/[\w.-]+$/.test(z.repo || "")) throw new Error("Repository bitte als „besitzer/name“ angeben.");
    const url = `https://api.github.com/repos/${z.repo}/contents/${FILE_NAME}`;
    let sha = null;
    return {
      kind: "repo",
      async read() {
        const r = await http("GET", url, gh(z.token));
        if (r.status === 404) { sha = null; return []; }
        if (r.status !== 200) throw new Error(`GitHub-Repository: Fehler ${r.status} (Token/Name prüfen).`);
        const o = JSON.parse(TD.decode(r.body)); sha = o.sha; return [unb64(o.content || "")];
      },
      async write(blob) {
        const body = { message: "Tropfen-Sync", content: b64(blob) }; if (sha) body.sha = sha;
        const r = await http("PUT", url, { ...gh(z.token), "Content-Type": "application/json" }, TE.encode(JSON.stringify(body)));
        if (r.status === 409) throw new Conflict();
        if (r.status !== 200 && r.status !== 201) throw new Error(`GitHub-Repository: Speichern fehlgeschlagen (${r.status}).`);
        sha = JSON.parse(TD.decode(r.body)).content?.sha || null;
      },
    };
  }
  if (z.art === "server") {
    if (!/^https?:\/\//.test(z.url || "")) throw new Error("Server-Adresse muss mit http:// oder https:// beginnen.");
    const auth = z.token ? { Authorization: "Bearer " + z.token.trim() } : {};
    let etag = null;
    return {
      kind: "server",
      async read() {
        const r = await http("GET", z.url, auth);
        if (r.status === 404) { etag = "*new"; return []; }
        if (r.status !== 200) throw new Error(`Sync-Server: Fehler ${r.status}.`);
        etag = r.headers.etag || null; return [r.body];
      },
      async write(blob) {
        const hd = { ...auth, "Content-Type": "application/octet-stream" };
        if (etag === "*new") hd["If-None-Match"] = "*"; else if (etag) hd["If-Match"] = etag;
        const r = await http("PUT", z.url, hd, blob);
        if (r.status === 412) throw new Conflict();
        if (![200, 201, 204].includes(r.status)) throw new Error(`Sync-Server: Speichern fehlgeschlagen (${r.status}).`);
        etag = r.headers.etag || null;
      },
    };
  }
  throw new Error("Bitte einen Ablageort wählen.");
}

/** ein Abgleich: lesen -> (Worker) entschlüsseln+zusammenführen -> schreiben; bei Konflikt bis zu 3 Versuche. ordner: siehe target.
 *  merken(blobs): hebt vor dem Überschreiben auf, was bisher am Ablageort lag (papierkorb.js, die letzten 5 Fassungen) */
export async function syncOnce({ http, engine, cfg, keyrings, dev, pw, merken = null, sig = null, ordner = null }) {
  const t = target(http, cfg, ordner);
  for (let i = 0; i < 3; i++) {
    const blobs = await t.read();
    const r = await engine.call("sync_run", keyrings, dev, blobs, pw, sig);
    if (r.upload && merken) { try { await merken(blobs); } catch (e) { console.warn("[Tropfen] ältere Fassung nicht aufgehoben:", e); } }
    try { if (r.upload) await t.write(r.upload); }
    catch (e) { if (e instanceof Conflict && i < 2) continue; throw e; }
    return { ...r, gist_id: t.kind === "gist" ? t.id : undefined, uploaded: !!r.upload };
  }
}
