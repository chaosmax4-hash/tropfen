// Rechenwerk: Web Worker (Discord bleibt flüssig) – geht das nicht, ersatzweise im Hauptthread.
import WORKER_SRC from "tropfen:worker-src";
import { runOp } from "./worker.js";

export class Engine {
  constructor() { this.mode = null; this.worker = null; this.seq = 0; this.wait = new Map(); this.chain = Promise.resolve(); this.busy = 0; this.halt = null; }
  /** makeWorker (optional): eigener Rechen-Thread vom Gastgeber – z. B. (3.9.6) die Browser-Erweiterung auf discord.com,
   *  deren Thread nicht an die Sicherheitsregeln der Seite gebunden ist. Sonst Blob-Worker, sonst Hauptthread. */
  async start(makeWorker) {
    this.mk = makeWorker;                              // für den Neustart nach „Abbrechen“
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
          if (ev.data.f !== undefined) { if (this.wait.has(ev.data.id) && this.onFort) this.onFort(ev.data.f, ev.data.menge); return; }      // Fortschritt
          const w = this.wait.get(ev.data.id); if (!w) return;
          this.wait.delete(ev.data.id);
          if (ev.data.ok) w.res(ev.data.r);
          else { const e = new Error(ev.data.err); e.kind = ev.data.kind; w.rej(e); }
        };
        this.worker.onerror = ev => { for (const w of this.wait.values()) w.rej(new Error(ev.message || "Worker-Fehler")); this.wait.clear(); };
        await Promise.race([this._post("init", []), new Promise((_, rej) => setTimeout(() => rej(new Error("Worker antwortet nicht")), 10000))]);
        this.mode = "worker";
        return this.mode;
      } catch (e) {
        try { this.worker && this.worker.terminate(); } catch {}
        this.worker = null; this.wait.clear();
      }
    }
    await runOp("init", []);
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
      this.busy++; this.laeuft = p; p.beginn && p.beginn(); this.onLauf && this.onLauf(p);
      try {
        while (this.halt) await this.halt.p;
        if (ab) throw ab;
        if (this.mode === "worker" && !this.worker) await this.start(this.mk);
        if (ab) throw ab;
        if (this.worker) { const q = this._post(op, args); id = this.seq; return await q; }
        await new Promise(r => setTimeout(r, 30));            // Oberfläche kurz zeichnen lassen
        return await runOp(op, args);
      } finally { this.busy--; id = 0; this.laeuft = null; this.onLauf && this.onLauf(null); if (this.halt) setTimeout(() => { if (!this.busy) this.pause(false); }, 10000); }
    };
    const kette = this.chain.then(run, run);
    this.chain = kette.catch(() => {});
    const p = new Promise((res, rej) => { ablehnen = rej; kette.then(res, rej); });
    p.abbrechen = () => {
      if (ab) return;
      ab = Object.assign(new Error("Abgebrochen."), { kind: "abbruch" }); this.pause(false);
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
  /** „Pause“ und „Weiter“: Der Rechen-Thread hält zwischen zwei Blöcken an, und der nächste Auftrag (die nächste von vielen Dateien) beginnt erst danach. Kommt
   *  keiner mehr, endet die Pause von selbst – sonst stünde irgendwann ein ganz anderer Auftrag still. */
  pause(an) {
    if (!an === !this.halt) return;
    if (an) { const x = {}; x.p = new Promise(r => { x.los = r; }); this.halt = x; } else { const x = this.halt; this.halt = null; x.los(); }
    if (this.worker) this.worker.postMessage({ pause: !!an });
  }
  /** ohne Antwort (Audio für den Live-Link) */
  post(op, args, transfer) { if (this.worker) this.worker.postMessage({ op, args }, transfer || []); }
  /** direkt, nicht hinter anderen Aufträgen eingereiht (Live-Befehle) */
  direct(op, ...args) { if (!this.worker) return Promise.reject(new Error("Live-Funk braucht einen eigenen Rechen-Thread (Web Worker) – den gibt es hier nicht.")); return this._post(op, args); }
  stop() {
    try { this.worker && this.worker.terminate(); } catch {}
    for (const w of this.wait.values()) w.rej(new Error("beendet"));
    this.wait.clear(); this.worker = null; this.mode = null;   // (kein Neustart mehr durch call)
  }
}
