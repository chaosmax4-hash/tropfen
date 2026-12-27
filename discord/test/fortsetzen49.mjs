// Punkt 49 im Plugin: unterbrochene Übertragung geht nach dem Wiederverbinden weiter (Teile im Speicher), automatisches Weitersenden
import fs from 'fs';
import * as T from '../src/core.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const L = await import('../src/funk/link.js');
const { LinkSession } = await import('../src/funk/linkkeys.js');
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const data = T.randomBytes(3 << 20), eng = { parked: null };
function run(tid, linkId, stopAfter, loss = 0) {
  const okm = T.randomBytes(192), sa = new LinkSession(okm, true), sb = new LinkSession(okm, false);
  const meta = T.utf8(JSON.stringify({ art: 'datei', name: 'x.bin', groesse: data.length, typ: '', zlib: false, fid: L.fileFid('x.bin', data.length, data) }));
  const out = new L.OutTransfer(tid, 'datei', 'x.bin', '', data.length, meta, sa, linkId, true, data, false);
  const inn = new L.InTransfer(eng, tid, out.lay.total, out.lay.metaLen, 2);
  let sent = 0, batch = 0;
  while (inn.state === 0 && !inn.complete && batch < 20000) {
    batch++;
    for (let f = 0; f < 20 && out.canSend(); f++) {
      const take = out.take(60), runs = L.toRuns(take).slice(0, 8), t2 = runs.flatMap(([s, c]) => Array.from({ length: c }, (_, i) => s + i));
      const payload = T.cat(...t2.map(i => out.seg(i))); for (const i of t2) out.inflight.set(i, batch); sent += t2.length;
      if (Math.random() < loss) continue;
      const d = L.parseData(L.dataBody(tid, 2, out.lay.total, out.lay.metaLen, batch, runs, payload));
      inn.add(d.runs, d.payload, sb, linkId, true);
    }
    const [u, r, hi] = inn.report(); out.onAck(u, r, inn.count, hi, null);
    if (stopAfter && sent >= stopAfter) break;
  }
  return { out, inn, sent };
}
const a = run(3, T.utf8('aaaa'), 7000);
ok(!a.inn.complete && a.inn.ndone > 1, `erste Verbindung bricht ab nach ${a.sent} von ${a.out.n} Segmenten`);
a.inn.cleanup(true);
ok(eng.parked && eng.parked.size === 1, 'Fertiges im Speicher aufgehoben');
const b = run(1, T.utf8('bbbb'), 0, 0.1);
ok(b.inn.complete && b.inn.resumed > 0 && b.sent < b.out.n * 0.8, `fortgesetzt ab ${(b.inn.resumed / 1048576).toFixed(1)} MiB, nur ${b.sent} von ${b.out.n} Segmenten`);
ok(Buffer.compare(Buffer.from(b.inn.mem), Buffer.from(data)) === 0, 'Ergebnis byte-gleich');
// gleiche Kennung wie die App (Python, Inhalt aus dem Speicher)
import { execFileSync } from 'child_process';
const ROOT = new URL("../..", import.meta.url).pathname.replace(/\/$/, "");
const small = T.randomBytes(200000);
const FIDF = (await import('os')).tmpdir() + '/tropfen-fid.bin'; fs.writeFileSync(FIDF, small);
const pyFid = execFileSync('python3', ['-c', "import sys;sys.path.insert(0,'" + ROOT + "')\nsys.path.insert(1,'" + ROOT + "/tests/stubs_full')\nfrom tropfen.audio.link import file_fid\nd=open('" + FIDF + "','rb').read();print(file_fid('a b.bin',len(d),data=d))"]).toString().trim();
ok(pyFid === L.fileFid('a b.bin', small.length, small), 'gleiche Datei-Kennung wie die App');
// (3.9.7) nur in der Mitte geändert: andere Kennung; gefälschte Kennungen werden nicht aufgehoben; Speichergrenze für alle zusammen
const mitte = small.slice(); mitte[100000] ^= 1;
ok(L.fileFid('a b.bin', small.length, small) !== L.fileFid('a b.bin', small.length, mitte), 'eine Änderung in der Mitte ändert die Kennung');
for (const boese of ['../../x', '__proto__', '', 'A'.repeat(32), 7, null]) {
  const e2 = { parked: null }, t = new L.InTransfer(e2, 1, new L.Layout(L.Layout.totalFor(10, 100000), 10).total, 10, 2); t.meta = { fid: boese }; t.cdone.fill(1); t.cleanup(true);
  if (e2.parked && e2.parked.size) ok(false, `Kennung ${boese} aufgehoben`);
}
const voll = { inc: new Map(), parked: null };
for (let i = 0; i < 6; i++) voll.inc.set(i, new L.InTransfer(voll, i, L.Layout.totalFor(100, 20 << 20), 100, 2));
ok([...voll.inc.values()].filter(t => t.mem).length === 3, 'sechs Dateien zu 20 MiB auf einmal: höchstens 64 MiB belegt');
// zlib-Bombe: aus 60 KB würden 60 MB – es hört auf, bevor so viel Speicher belegt ist
const { entpacken } = await import('../src/entpacken.js'); const pako = (await import('pako')).default;
const bombe = pako.deflate(new Uint8Array(60 << 20), { level: 9 }); let grund = '';
try { entpacken(bombe, 1 << 20); } catch (e) { grund = e.message; }
ok(grund === 'entpackt zu groß' && entpacken(pako.deflate(small), 1 << 20).length === small.length, `zlib-Bombe (${bombe.length >> 10} KB statt 60 MB): abgebrochen`);
try { entpacken(pako.deflate(small).subarray(0, 100000), 1 << 20); ok(false, 'abgeschnittene Daten'); } catch (e) { ok(e.message === 'unlesbar', 'abgeschnittene Daten: Fehler statt halbem Inhalt'); }
console.log(fails ? `${fails} FEHLER` : 'ALLES OK'); process.exit(fails ? 1 : 0);
