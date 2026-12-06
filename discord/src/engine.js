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
  /** Aufträge nacheinander (Argon2id 320 MiB nie doppelt gleichzeitig) */
  call(op, ...args) {
    const run = async () => {
      this.busy++;
      try {
        if (this.worker) return await this._post(op, args);
        await new Promise(r => setTimeout(r, 30));            // Oberfläche kurz zeichnen lassen
        return await runOp(op, args);
      } finally { this.busy--; }
    };
    const p = this.chain.then(run, run);
    this.chain = p.catch(() => {});
    return p;
  }
  /** ohne Antwort (Audio für den Live-Link) */
  post(op, args, transfer) { if (this.worker) this.worker.postMessage({ op, args }, transfer || []); }
  /** direkt, nicht hinter anderen Aufträgen eingereiht (Live-Befehle) */
  direct(op, ...args) { if (!this.worker) return Promise.reject(new Error("Live-Link braucht den eigenen Rechen-Thread (Web Worker) – in dieser Discord-Version nicht verfügbar.")); return this._post(op, args); }
  stop() {
    try { this.worker && this.worker.terminate(); } catch {}
    for (const w of this.wait.values()) w.rej(new Error("beendet"));
    this.wait.clear(); this.worker = null;
  }
}
