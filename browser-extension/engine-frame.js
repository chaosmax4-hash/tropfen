(() => {
  // ext-src/ablage.js
  var S = chrome.storage.local;
  var SITZUNG = "tropfen.tresor_sitzung";
  var GEMEINSAM = {
    keyrings: "tropfen.keyrings",
    keyrings_beschaedigt: "tropfen.keyrings_beschaedigt",
    papierkorb: "tropfen.papierkorb",
    papierkorb_beschaedigt: "tropfen.papierkorb_beschaedigt",
    unterschriften: "tropfen.unterschriften",
    unterschriften_beschaedigt: "tropfen.unterschriften_beschaedigt",
    tresor: "tropfen.tresor",
    einmal: "tropfen.einmal",
    versuche: "tropfen.versuche",
    protokoll: "tropfen.protokoll"
  };
  var PANEL = { ...GEMEINSAM, sync: "tropfen.sync", sync_beschaedigt: "tropfen.sync_beschaedigt", dc_sync: "tropfen.dc.sync" };
  var sauber = (k) => "tropfen.dc." + String(k).replace(/[^\w.-]/g, "_");
  var name = (seite, k) => seite === "panel" ? PANEL[k] || "tropfen." + k : k === "panel_sync" ? PANEL.sync : GEMEINSAM[k] || sauber(k);
  async function laden(seite, k) {
    const n = name(seite, k), v = await S.get(n);
    return v[n] === void 0 ? null : v[n];
  }
  async function speichern(seite, k, v) {
    await S.set({ [name(seite, k)]: v });
  }
  var sitzung = chrome.storage.session ? {
    async laden() {
      return (await chrome.storage.session.get(SITZUNG))[SITZUNG] || null;
    },
    async speichern(v) {
      if (v) await chrome.storage.session.set({ [SITZUNG]: v });
      else await chrome.storage.session.remove(SITZUNG);
    },
    /** (3.9.7) Hat der Hintergrund-Teil gesperrt (background.js)? {t, grund} – einmal abgeholt, ist es weg */
    async gesperrt() {
      const k = "tropfen.gesperrt", g = (await chrome.storage.session.get(k))[k];
      if (g) await chrome.storage.session.remove(k);
      return g || null;
    }
  } : null;
  async function umzug() {
    try {
      const kr = localStorage.getItem("tropfen.keyrings"), sy = localStorage.getItem("tropfen.sync");
      if (kr != null) {
        const cur = await laden("panel", "keyrings");
        if (!localStorage.getItem("tropfen.shared_ok")) {
          if (cur && !Array.isArray(cur)) return;
          const ids = new Set((cur || []).map((k) => k && k.id));
          await speichern("panel", "keyrings", (cur || []).concat(JSON.parse(kr).filter((k) => k && k.id && !ids.has(k.id))));
          localStorage.setItem("tropfen.shared_ok", "1");
        }
        localStorage.removeItem("tropfen.keyrings");
      }
      if (sy != null) {
        if (await laden("panel", "sync") == null) await speichern("panel", "sync", JSON.parse(sy));
        localStorage.removeItem("tropfen.sync");
      }
    } catch (e) {
      console.warn("[Tropfen] Umzug der Schlüsselbunde:", e);
    }
  }
  function beobachten(seite, fn) {
    chrome.storage.onChanged.addListener((ch, bereich) => {
      for (const n of Object.keys(ch)) {
        if (bereich === "session") {
          if (n === SITZUNG) fn("tresor_sitzung");
          else if (n === "tropfen.alles_zu") fn("alles_zu");
          continue;
        }
        if (bereich !== "local") continue;
        const g = Object.keys(GEMEINSAM).find((k) => GEMEINSAM[k] === n);
        if (g) fn(g);
        else if (seite === "discord" && n.startsWith("tropfen.dc.")) fn(n.slice(11));
        else if (seite === "panel" && n === PANEL.sync) fn("sync");
      }
    });
  }

  // ext-src/engine-frame.js
  (() => {
    const OK = /^https:\/\/((ptb|canary)\.)?discord\.com$/;
    const CDN = /^(cdn\.discordapp\.com|media\.discordapp\.net)$/;
    let peer = null, origin = "";
    const workers = /* @__PURE__ */ new Map();
    const send = (m) => {
      if (peer) peer.postMessage(m, origin);
    };
    const MAX = 600 * 1024 * 1024;
    const ops = {
      async load(k) {
        if (k === "tresor_sitzung") return sitzung ? sitzung.laden() : null;
        if (k === "tresor_gesperrt") return sitzung ? sitzung.gesperrt() : null;
        if (k === "keyrings") await umzug();
        return laden("discord", k);
      },
      async save(k, v) {
        if (k === "tresor_sitzung") {
          if (sitzung) await sitzung.speichern(v);
        } else await speichern("discord", k, v);
        return true;
      },
      async fetch(url) {
        const u = new URL(url);
        if (u.protocol !== "https:" || !CDN.test(u.hostname)) throw new Error("Nur Anhänge von Discord");
        const r = await fetch(u.toString());
        if (!r.ok) throw new Error(`Download fehlgeschlagen (${r.status})`);
        const b = new Uint8Array(await r.arrayBuffer());
        if (b.length > MAX) throw new Error("zu groß");
        return b;
      },
      async http(method, url, headers, body) {
        const u = new URL(url);
        if (!/^https?:$/.test(u.protocol)) throw new Error("Nur http(s)");
        if (!["GET", "PUT", "PATCH", "POST"].includes(method)) throw new Error("Methode nicht erlaubt");
        if (body && body.length > 8 * 1024 * 1024) throw new Error("zu groß");
        const r = await fetch(u.toString(), { method, headers: headers || {}, body: body || void 0 });
        const b = new Uint8Array(await r.arrayBuffer());
        if (b.length > 8 * 1024 * 1024) throw new Error("Antwort zu groß");
        const h = {};
        r.headers.forEach((v, k) => {
          h[k.toLowerCase()] = v;
        });
        return { status: r.status, headers: h, body: b };
      }
    };
    addEventListener("message", async (e) => {
      const d = e.data;
      if (!d || typeof d !== "object" || typeof d.trpf !== "string") return;
      if (d.trpf === "hello") {
        if (e.source !== parent || !OK.test(e.origin)) return;
        peer = e.source;
        origin = e.origin;
        send({ trpf: "ready" });
        return;
      }
      if (!peer || e.source !== peer || e.origin !== origin) return;
      if (d.trpf === "req") {
        try {
          if (!Object.prototype.hasOwnProperty.call(ops, d.op)) throw new Error(`unbekannte Aufgabe: ${d.op}`);
          send({ trpf: "res", id: d.id, ok: true, v: await ops[d.op](...Array.isArray(d.a) ? d.a : []) });
        } catch (err) {
          send({ trpf: "res", id: d.id, ok: false, err: String(err && err.message || err) });
        }
      } else if (d.trpf === "wstart") {
        const w = new Worker("worker.js");
        w.onmessage = (ev) => send({ trpf: "w", wid: d.wid, m: ev.data });
        w.onerror = (ev) => send({ trpf: "werr", wid: d.wid, msg: ev.message || "Worker-Fehler" });
        workers.set(d.wid, w);
      } else if (d.trpf === "w") {
        const w = workers.get(d.wid);
        w && w.postMessage(d.m);
      } else if (d.trpf === "wstop") {
        const w = workers.get(d.wid);
        if (w) {
          w.terminate();
          workers.delete(d.wid);
        }
      }
    });
    beobachten("discord", (k) => send({ trpf: "change", k }));
  })();
})();
