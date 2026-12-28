// (3.9.6) Unsichtbarer Erweiterungs-Rahmen auf discord.com: Rechen-Threads (WebAssembly), Speicher und Downloads für Tropfen
// in der Seite. Antwortet nur der Discord-Seite, in der er steckt. Speicher: ablage.js.
import * as A from "./ablage.js";
(() => {
  const OK = /^https:\/\/((ptb|canary)\.)?discord\.com$/;
  const CDN = /^(cdn\.discordapp\.com|media\.discordapp\.net)$/;
  let peer = null, origin = "";
  const workers = new Map();
  const send = m => { if (peer) peer.postMessage(m, origin); };
  const MAX = 600 * 1024 * 1024;
  const ops = {
    async load(k) {
      if (k === "tresor_sitzung") return A.sitzung ? A.sitzung.laden() : null;
      if (k === "tresor_gesperrt") return A.sitzung ? A.sitzung.gesperrt() : null;
      if (k === "keyrings") await A.umzug();
      return A.laden("discord", k);
    },
    async save(k, v) { if (k === "tresor_sitzung") { if (A.sitzung) await A.sitzung.speichern(v); } else await A.speichern("discord", k, v); return true; },
    async fetch(url) {
      const u = new URL(url);
      if (u.protocol !== "https:" || !CDN.test(u.hostname)) throw new Error("Nur Anhänge von Discord");
      const r = await fetch(u.toString());
      if (!r.ok) throw new Error(`Download fehlgeschlagen (${r.status})`);
      const b = new Uint8Array(await r.arrayBuffer());
      if (b.length > MAX) throw new Error("zu groß");
      return b;
    },
    async http(method, url, headers, body) {                 // Geräte-Sync (GitHub/eigener Server), Inhalt immer verschlüsselt
      const u = new URL(url);
      if (!/^https?:$/.test(u.protocol)) throw new Error("Nur http(s)");
      if (!["GET", "PUT", "PATCH", "POST"].includes(method)) throw new Error("Methode nicht erlaubt");
      if (body && body.length > 8 * 1024 * 1024) throw new Error("zu groß");
      const r = await fetch(u.toString(), { method, headers: headers || {}, body: body || undefined });
      const b = new Uint8Array(await r.arrayBuffer());
      if (b.length > 8 * 1024 * 1024) throw new Error("Antwort zu groß");
      const h = {}; r.headers.forEach((v, k) => { h[k.toLowerCase()] = v; });
      return { status: r.status, headers: h, body: b };
    },
  };
  addEventListener("message", async e => {
    const d = e.data;
    if (!d || typeof d !== "object" || typeof d.trpf !== "string") return;
    if (d.trpf === "hello") {
      if (e.source !== parent || !OK.test(e.origin)) return;
      peer = e.source; origin = e.origin; send({ trpf: "ready" }); return;
    }
    if (!peer || e.source !== peer || e.origin !== origin) return;
    if (d.trpf === "req") {
      try {
        if (!Object.prototype.hasOwnProperty.call(ops, d.op)) throw new Error(`unbekannte Aufgabe: ${d.op}`);
        send({ trpf: "res", id: d.id, ok: true, v: await ops[d.op](...(Array.isArray(d.a) ? d.a : [])) });
      } catch (err) { send({ trpf: "res", id: d.id, ok: false, err: String((err && err.message) || err) }); }
    } else if (d.trpf === "wstart") {
      const w = new Worker("worker.js");
      w.onmessage = ev => send({ trpf: "w", wid: d.wid, m: ev.data });
      w.onerror = ev => send({ trpf: "werr", wid: d.wid, msg: ev.message || "Worker-Fehler" });
      workers.set(d.wid, w);
    } else if (d.trpf === "w") { const w = workers.get(d.wid); w && w.postMessage(d.m); }
    else if (d.trpf === "wstop") { const w = workers.get(d.wid); if (w) { w.terminate(); workers.delete(d.wid); } }
  });
  A.beobachten("discord", k => send({ trpf: "change", k }));
})();
