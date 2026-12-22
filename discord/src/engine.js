// Rechenwerk: Web Worker (Discord bleibt flüssig) – geht das nicht, ersatzweise im Hauptthread.
import WORKER_SRC from "tropfen:worker-src";
import WASM_B64 from "tropfen:wasm";
import { runOp } from "./worker.js";

function b64(s) { const bin = atob(s), o = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i); return o; }

export class Engine {
  constructor() { this.mode = null; this.worker = null; this.seq = 0; this.wait = new Map(); this.chain = Promise.resolve(); this.busy = 0; }
  /** makeWorker (optional): eigener Rechen-Thread vom Gastgeber – z. B. (3.9.6) die Browser-Erweiterung auf discord.com,
   *  deren Thread nicht an die Sicherheitsregeln der Seite gebunden ist. Sonst Blob-Worker, sonst Hauptthread. */
  async start(makeWorker) {
    this.mk = makeWorker;                              // für den Neustart nach „Abbrechen“
    const wasm = b64(WASM_B64);
    const tries = [];
    if (makeWorker) tries.push(() => makeWorker());
    tries.push(() => {
      const url = URL.createObjectURL(new Blob([WORKER_SRC], { type: "text/javascript" }));
      try { return new Worker(url); } finally { URL.revokeObjectURL(url); }
    });
    for (const mk of tries) {
      try {
        this.worker = await mk();
        this.worker.onmessage = ev => {
          if (ev.data.live) { this.onLive && this.onLive(ev.data.live); return; }
          const w = this.wait.get(ev.data.id); if (!w) return;
          this.wait.delete(ev.data.id);
          if (ev.data.ok) w.res(ev.data.r);
          else { const e = new Error(ev.data.err); e.kind = ev.data.kind; w.rej(e); }
        };
        this.worker.onerror = ev => { for (const w of this.wait.values()) w.rej(new Error(ev.message || "Worker-Fehler")); this.wait.clear(); };
        await Promise.race([this._post("init", [wasm]), new Promise((_, rej) => setTimeout(() => rej(new Error("Worker antwortet nicht")), 10000))]);
        this.mode = "worker";
        return this.mode;
      } catch (e) {
        try { this.worker && this.worker.terminate(); } catch {}
        this.worker = null; this.wait.clear();
      }
    }
    await runOp("init", [wasm]);
    this.mode = "local";
    return this.mode;
  }
  _post(op, args) {
    const id = ++this.seq;
    return new Promise((res, rej) => { this.wait.set(id, { res, rej }); this.worker.postMessage({ id, op, args }); });
  }
  /** Aufträge nacheinander (Argon2id 320 MiB nie doppelt gleichzeitig). Das Versprechen hat .abbrechen() (3.9.7, Grok
   *  C-23, wie „Abbrechen“ in der PC-App): wartet der Auftrag noch, wird er übersprungen; rechnet er schon, wird der
   *  Rechen-Thread beendet – anders lässt sich eine laufende Rechnung nicht unterbrechen – und beim nächsten Auftrag neu
   *  gestartet. Der Live-Funk hat seinen eigenen Rechen-Thread und läuft weiter. */
  call(op, ...args) {
    let id = 0, ab = null, ablehnen;
    const run = async () => {
      if (ab) throw ab;
      this.busy++; this.onLauf && this.onLauf(p);
      try {
        if (this.mode === "worker" && !this.worker) await this.start(this.mk);
        if (ab) throw ab;
        if (this.worker) { const q = this._post(op, args); id = this.seq; return await q; }
        await new Promise(r => setTimeout(r, 30));            // Oberfläche kurz zeichnen lassen
        return await runOp(op, args);
      } finally { this.busy--; id = 0; this.onLauf && this.onLauf(null); }
    };
    const kette = this.chain.then(run, run);
    this.chain = kette.catch(() => {});
    const p = new Promise((res, rej) => { ablehnen = rej; kette.then(res, rej); });
    p.abbrechen = () => {
      if (ab) return;
      ab = Object.assign(new Error("Abgebrochen."), { kind: "abbruch" });
      const w = id && this.wait.get(id);
      if (w) {
        this.wait.delete(id);
        try { this.worker.terminate(); } catch {}
        this.worker = null;
        for (const x of this.wait.values()) x.rej(ab);        // (direct-Aufträge desselben Threads)
        this.wait.clear(); w.rej(ab);
      }
      ablehnen(ab);
    };
    return p;
  }
  /** ohne Antwort (Audio für den Live-Link) */
  post(op, args, transfer) { if (this.worker) this.worker.postMessage({ op, args }, transfer || []); }
  /** direkt, nicht hinter anderen Aufträgen eingereiht (Live-Befehle) */
  direct(op, ...args) { if (!this.worker) return Promise.reject(new Error("Live-Link braucht den eigenen Rechen-Thread (Web Worker) – in dieser Discord-Version nicht verfügbar.")); return this._post(op, args); }
  stop() {
    try { this.worker && this.worker.terminate(); } catch {}
    for (const w of this.wait.values()) w.rej(new Error("beendet"));
    this.wait.clear(); this.worker = null; this.mode = null;   // (kein Neustart mehr durch call)
  }
}
