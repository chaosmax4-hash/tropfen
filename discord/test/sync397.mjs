// (3.9.7) Sicherheits-Prüfung E3 (Grok): Geräte-Sync im Plugin, in der Web-App und in der Erweiterung wie in der App -
// stärkerer Tresor, Obergrenzen VOR der Schlüsselableitung, neue Tresore nur mit starkem Sync-Passwort.
import fs from 'fs';
import * as T from '../src/core.js';
import * as S from '../src/sync.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const PW = 'treppe-wolke-geige-salz-mond';
ok(S.KDF.t === 3 && S.KDF.m === 256 * 1024 && S.KDF.p === 1, 'neue Tresore: Argon2id 256 MiB, 3 Durchgänge (wie die App)');
const klein = S.seal({ items: {} }, 'pass wort', { t: 1, m: 8192, p: 1 });
ok(S.sameState(S.unseal(klein, 'pass wort'), { items: {} }), 'Tresor mit anderen (kleinen) Werten öffnet weiter');
const o = JSON.parse(T.fromUtf8(klein));
for (const [t, m, p, was] of [[10, 1 << 20, 1, '1 GiB, 10 Durchgänge'], [7, 8192, 1, '7 Durchgänge'], [1, 1 << 20, 1, '1 GiB'],
                              [4, 256 * 1024, 1, 'mehr Arbeit als 3 x 256 MiB'], [3, 65536, 8, '8 Threads']]) {
  const bad = T.utf8(JSON.stringify({ ...o, t, m, p })); const t0 = Date.now(); let msg = '';
  try { S.unseal(bad, 'pass wort'); } catch (e) { msg = e.message; }
  ok(msg.includes('Schlüssel-Parameter') && Date.now() - t0 < 2000, `manipulierte Werte (${was}) abgelehnt, bevor gerechnet wird`);
}
for (const pw of ['pw', 'Sommer2024!', 'hund katze maus baum']) {
  let msg = ''; try { S.checkNewPassword(pw); } catch (e) { msg = e.message; }
  ok(msg.includes('zu schwach') && msg.includes(`${S.MIN_SYNC_BITS} Bit`), `neuer Tresor mit „${pw}“ abgelehnt`);
}
let fehler = null; try { S.checkNewPassword(PW); } catch (e) { fehler = e; }
ok(!fehler, 'starkes Sync-Passwort wird angenommen');
const t0 = Date.now(); const neu = S.seal({ items: {} }, PW);
ok(JSON.parse(T.fromUtf8(neu)).m === 256 * 1024 && S.sameState(S.unseal(neu, PW), { items: {} }), `Tresor mit 256 MiB: zu und auf (${Date.now() - t0} ms)`);
console.log(fails ? `\n${fails} FEHLER` : '\nE3 (Sync-Tresor): ALLE OK');
process.exit(fails ? 1 : 0);
