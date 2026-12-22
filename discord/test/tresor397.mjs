// 3.9.7, Grok „High 1“: Schlüsselbunde auf dem Gerät verschlüsselt (src/tresor.js) – gleiche Werte wie die App (tresor.py),
// Ablage nie mehr lesbar, gesperrt wird nichts überschrieben, Abbruch an jeder Stelle verliert nichts, zwei Fenster, Konto-Schutz.
import fs from 'fs'; import os from 'os'; import path from 'path'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js'; import * as TR from '../src/tresor.js'; import { OPS, runOp } from '../src/worker.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const py = jobs => JSON.parse(execFileSync('python3', [new URL('./py_tresor.py', import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 26 })).map(x => x.ok ? x.r : { fehler: x.err });
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const b64 = b => Buffer.from(b).toString('base64'), unb = s => new Uint8Array(Buffer.from(s, 'base64'));
const PW = 'wolke-treppe-geige-salz-mond', SCHNELL = { t: 1, m: 8192, p: 1 }, fehler = async fn => { try { await fn(); return ''; } catch (e) { return e.message; } };

// ---------- gleiche Werte wie die App
const k = T.randomBytes(32), id = 'ab'.repeat(16), ordner = fs.mkdtempSync(path.join(os.tmpdir(), 'tresor397-')), wh = TR.wh2Neu();
const datei = 'Überschrift der Datei:\n' + wh + '\n\nSicher aufheben.\n';
const [alphabet, pw2, sPw, sWh, pr, blob] = py([{ op: 'alphabet' }, { op: 'wh2', text: datei }, { op: 'schloss_neu', art: 'passwort', geheim: 'Größe ﬁn Ⅳ', id, k: b64(k), schnell: 1 },
  { op: 'schloss_neu', art: 'wiederherstellung', geheim: TR.wh2Lesen(wh), id, k: b64(k), schnell: 1 }, { op: 'probe', id, k: b64(k) }, { op: 'zu', id, k: b64(k), art: 'bund', text: '{"name":"Anna Ä"}', ordner }]);
ok(alphabet === TR.WH2_ALPHABET && Array.from(alphabet).length === 639, 'Wiederherstellungsschlüssel: dieselben 639 Zeichen wie die App');
ok(Array.from(TR.wh2Lesen(wh)).length === 512 && pw2[2] === TR.wh2Lesen(wh) && TR.wh2AusText('Kopf\n' + pw2[0] + '\nFuß') === TR.wh2Lesen(pw2[0]) && !TR.wh2Lesen(wh.slice(1)), 'App und JS lesen die Wiederherstellungsdatei des anderen');
ok(new Set(Array.from(TR.wh2Neu() + TR.wh2Neu() + TR.wh2Neu())).size > 400, 'gewürfelt aus dem ganzen Alphabet');
ok(b64(TR.schlossAuf(sPw, 'Größe ﬁn Ⅳ', id)) === b64(k) && b64(TR.schlossAuf(sPw, 'Größe fin IV', id)) === b64(k) && TR.schlossAuf(sPw, 'falsch', id) === null, 'JS öffnet ein Passwort-Schloss der App (auch andere Schreibweise derselben Zeichen)');
ok(b64(TR.schlossAuf(sWh, TR.wh2Lesen(wh), id)) === b64(k) && pr === TR.probe(k, id), 'Wiederherstellungs-Schloss und Prüfwert der App passen');
ok(T.fromUtf8(TR.auf(k, id, 'bund', unb(blob))) === '{"name":"Anna Ä"}', 'JS öffnet eine Datei der App');
const [z1, z2, z3] = py([{ op: 'schloss_auf', s: TR.schlossNeu('passwort', PW, id, k, SCHNELL), geheim: PW, id }, { op: 'schloss_auf', s: TR.schlossNeu('wiederherstellung', TR.wh2Lesen(wh), id, k, SCHNELL), geheim: TR.wh2Lesen(wh), id },
  { op: 'auf', id, k: b64(k), art: 'sync', blob: b64(TR.zu(k, id, 'sync', T.utf8('{"token":"x"}'))), ordner }]);
ok(z1 === b64(k) && z2 === b64(k) && z3 === '{"token":"x"}', 'die App öffnet Schlösser und Dateien von JS');
const b1 = TR.zu(k, id, 'bund', T.utf8('geheim')), kaputt = b1.slice(); kaputt[40] ^= 1;
ok((await fehler(() => TR.auf(k, id, 'sync', b1))).includes('beschädigt') && (await fehler(() => TR.auf(k, id, 'bund', kaputt))).includes('beschädigt') && (await fehler(() => TR.auf(k, id, 'bund', b1.slice(0, 20)))).includes('beschädigt'), 'falsche Art, veränderte und abgeschnittene Einträge fallen auf');
const t0 = Date.now(), boese = [{ m: 1 << 24 }, { t: 1e6 }, { p: 64 }, { m: true }, { m: 8192.5 }, { salt: 'AA==' }, { ct: 'zz' }];
let abgelehnt = 0; for (const x of boese) abgelehnt += (await fehler(() => TR.schlossAuf({ ...sPw, ...x }, 'egal', id))).includes('beschädigt');
ok(abgelehnt === boese.length && Date.now() - t0 < 1500, 'übertriebene Rechenwerte: abgelehnt, bevor gerechnet wird');

// ---------- Tresor im Fenster
const engine = { call: async (op, ...a) => structuredClone(await OPS[op](...structuredClone(a))) };      // wie über den Worker: alles kopiert
class Ablage {                                                                                             // Plugin-Speicher als JSON-Text
  constructor(o = {}) { this.o = Object.fromEntries(Object.entries(o).map(([x, v]) => [x, JSON.stringify(v)])); this.n = 0; this.stop = 0; }
  laden = async x => this.o[x] === undefined ? null : JSON.parse(this.o[x]);
  speichern = async (x, v) => { if (this.stop && ++this.n === this.stop) throw new Error('STROM'); this.o[x] = JSON.stringify(v); };
  get text() { return Object.values(this.o).join('\n'); }
}
const BUNDE = [{ id: 'k1', name: 'Anna Müller', s1_master: 'S1-anna', s2_master: 'S2-anna', s3_master: 'S3-anna', s3_zusatzschluessel: 'x' }, { id: 'k2', name: 'Bert', s1_master: 'S1-bert', s2_master: 'S2-bert', s3_master: 'S3-bert' }];
const SYNC = { art: 'gist', token: 'ghp_GEHEIM', pw: 'sync-passwort', dev: { dev: 'aa', known: { x: { name: 'Anna Müller' } } } };
const neu = (a, o = {}) => { const t = new TR.Tresor({ engine, laden: a.laden, speichern: a.speichern, ...o }); t.kdf = SCHNELL; return t; };
const lesbar = a => ['S1-', 'Anna', 'Bert', 'ghp_', 'sync-passwort'].filter(x => a.text.includes(x));
const a = new Ablage({ keyrings: BUNDE, sync: SYNC, channels: { c: { on: true } } }), t = neu(a);
ok(await t.start() === 'aus' && (await t.lesen('keyrings', [])).length === 2 && lesbar(a).length === 5, 'ohne Schutz: wie bisher lesbar');
ok((await fehler(() => t.einrichten({ pw: 'kurz' }))).includes('zu schwach') && (await fehler(() => t.einrichten({}))).includes('wählen') && t.zustand === 'aus', 'schwaches Passwort wird abgelehnt, nichts passiert');
ok(await t.einrichten({ pw: PW, wh }) === 2 && t.zustand === 'offen' && lesbar(a).length === 0 && a.text.includes('"on":true'), 'eingeschaltet: nichts Geheimes mehr lesbar, der Rest unberührt');
ok(JSON.stringify(await t.lesen('keyrings')) === JSON.stringify(BUNDE) && (await t.lesen('sync')).token === 'ghp_GEHEIM', 'offen: alles unverändert da');
const liste = BUNDE.concat({ id: 'k3', name: 'Cara', s1_master: 'S1-cara' }), warte = t.schreiben('keyrings', liste); liste.pop(); await warte;
ok((await t.lesen('keyrings')).length === 3 && !a.text.includes('Cara'), 'schreiben: verschlüsselt, und zwar der Stand beim Aufruf');
const t2 = neu(a), vorher = a.text;
ok(await t2.start() === 'zu' && (await fehler(() => t2.lesen('keyrings'))).includes('gesperrt') && (await fehler(() => t2.schreiben('keyrings', []))).includes('gesperrt') && a.text === vorher, 'nächster Start: gesperrt – nichts lesbar, nichts überschrieben');
ok(!await t2.oeffnen('falsch') && !await t2.oeffnen(TR.wh2Neu()) && t2.zustand === 'zu' && await t2.oeffnen(PW) && (await t2.lesen('keyrings')).length === 3, 'falsches Passwort nein, richtiges ja');
await t2.sperren(); ok(t2.zustand === 'zu' && await t2.oeffnen(wh) && t2.zustand === 'offen', 'Wiederherstellungsschlüssel öffnet');
await t2.schlossSetzen('passwort', 'ganz-anderes-passwort-4711'); const t3 = neu(a); await t3.start();
ok(!await t3.oeffnen(PW) && await t3.oeffnen('ganz-anderes-passwort-4711'), 'Passwort ändern: das alte gilt nicht mehr');
ok((await fehler(() => t3.schlossSetzen('passwort', ''))).includes('muss bleiben'), 'das letzte Schloss lässt sich nicht entfernen');
ok(await t3.ausschalten() === 2 && t3.zustand === 'aus' && lesbar(a).length === 5 && (await t3.lesen('keyrings')).length === 3, 'ausschalten: alles wieder wie vorher');
ok(t2.zustand === 'offen' && await t2.schreiben('keyrings', BUNDE) === undefined && t2.zustand === 'aus' && Array.isArray(await a.laden('keyrings')), 'zweites Fenster merkt das Ausschalten');
await t3.einrichten({ pw: PW }); ok((await fehler(() => t2.schreiben('keyrings', []))).includes('gesperrt') && lesbar(a).length === 0, 'zweites Fenster schreibt nach dem Einschalten nichts Lesbares darüber');

// Abbruch an jeder Stelle (Speichern schlägt fehl)
const ganz = async x => { const u = neu(x); await u.start(); if (u.zustand === 'zu' && !await u.oeffnen(PW)) return 'geht nicht auf';
  if (JSON.stringify(await u.lesen('keyrings')) !== JSON.stringify(BUNDE) || (await u.lesen('sync')).token !== 'ghp_GEHEIM') return 'verloren'; return u.zustand === 'offen' && lesbar(x).length ? 'lesbar' : ''; };
for (const [name, tun, an] of [['Einschalten', u => u.einrichten({ pw: PW, wh }), false], ['Ausschalten', u => u.ausschalten(), true], ['Passwort ändern', u => u.schlossSetzen('passwort', PW), true]]) {
  let n = 0; const schlecht = [];
  for (let i = 1; i < 20; i++) {
    const x = new Ablage({ keyrings: BUNDE, sync: SYNC }), u = neu(x); await u.start(); if (an) await u.einrichten({ pw: PW });
    x.stop = i; x.n = 0; const f = await fehler(() => tun(u)); x.stop = 0; if (!f) break;
    n++; const g = await ganz(x); if (g) schlecht.push([i, g]);
  }
  ok(n >= 1 && !schlecht.length, `${name}: Abbruch an ${n} Stellen – nichts verloren ${JSON.stringify(schlecht)}`);
}

// Browser-Sitzung (Erweiterung) und zwei Ablagen
{
  const x = new Ablage({ keyrings: BUNDE, sync: SYNC, panel_sync: { token: 'ghp_ZWEI' } }); let s = null; const sitzung = { laden: async () => s, speichern: async v => { s = v; } };
  const u = neu(x, { sitzung, weitere: ['panel_sync'] }); await u.start(); await u.einrichten({ pw: PW }); ok(!x.text.includes('ghp_'), 'Einträge des anderen Fensters werden mit geschützt');
  const w = neu(x, { sitzung }); ok(await w.start() === 'offen' && (await w.lesen('keyrings')).length === 2, 'zweites Fenster derselben Browser-Sitzung: ohne Passwort offen');
  await w.sperren(); ok(s === null && await neu(x, { sitzung }).start() === 'zu', 'sperren gilt für die ganze Sitzung');
  s = { id: 'ff'.repeat(16), k: b64(k) }; ok(await neu(x, { sitzung }).start() === 'zu', 'Schlüssel eines anderen Tresors in der Sitzung: passt nicht'); s = { id: u.d.id, k: b64(k) }; ok(await neu(x, { sitzung }).start() === 'zu', 'falscher Schlüssel in der Sitzung: bleibt zu');
}
// Konto-Schutz der Discord-App
{
  const native = (kann = true, binaer = false) => ({ DiscordNative: { safeStorage: { isEncryptionAvailable: () => kann, encryptString: s => binaer ? Uint8Array.from(Buffer.from('v10' + s)) : Buffer.from('v10' + s).toString('base64'),
    decryptString: x => { const s = (typeof x === 'string' ? Buffer.from(x, 'base64') : Buffer.from(x)).toString(); if (!s.startsWith('v10')) throw new Error('nein'); return s.slice(3); } } } });
  ok(TR.discordKonto({}) === null && TR.discordKonto(native(false)) === null && TR.discordKonto({ DiscordNative: { safeStorage: {} } }) === null, 'ohne Discords Schlüsselspeicher wird er nicht angeboten');
  for (const bin of [false, true]) {
    const x = new Ablage({ keyrings: BUNDE, sync: SYNC }), konto = TR.discordKonto(native(true, bin)), u = neu(x, { konto }); await u.start(); await u.einrichten({ konto: true, wh });
    const w = neu(x, { konto }); ok(await w.start() === 'offen' && (await w.lesen('keyrings')).length === 2, `Benutzerkonto: öffnet ohne Eingabe${bin ? ' (Binärform)' : ''}`);
    const ohne = neu(x); ok(await ohne.start() === 'zu' && await ohne.oeffnen(wh), 'anderes Konto oder anderer PC: nur der Wiederherstellungsschlüssel öffnet');
    await w.schlossSetzen('passwort', PW); await w.schlossSetzen('konto', ''); ok(await neu(x, { konto }).start() === 'zu', 'Benutzerkonto wieder abgeschaltet: Passwort nötig');
  }
  const luege = { dienst: 'discord', zu: async () => 'x', auf: async () => 'Tropfen-Tresor|' + id + '|' + b64(k) }, x = new Ablage({ keyrings: BUNDE }), u = neu(x, { konto: luege }); await u.start();
  ok((await fehler(() => u.einrichten({ konto: true }))).includes('nicht behalten') && u.zustand === 'aus' && Array.isArray(await x.laden('keyrings')), 'Schlüsselspeicher gibt etwas anderes zurück: gar nicht erst eingeschaltet');
}
// beschädigter oder neuerer Eintrag
{
  const x = new Ablage({ keyrings: BUNDE }), u = neu(x); await u.start(); await u.einrichten({ pw: PW }); const d = await x.laden('tresor'), v = x.text;
  await x.speichern('tresor', { ...d, v: 2 }); const w = neu(x); ok(await w.start() === 'zu' && w.fehler.includes('aktualisieren') && (await fehler(() => w.schreiben('keyrings', []))).includes('aktualisieren'), 'neuere Fassung: Hinweis, nichts wird überschrieben');
  await x.speichern('tresor', { ...d, id: 5 }); ok(await neu(x).start() === 'zu', 'beschädigter Eintrag: gesperrt statt „aus“'); await x.speichern('tresor', d); const g = neu(x); await g.start(); ok(await g.oeffnen(PW) && x.text === v, 'Eintrag wieder heil: alles da');
}
// Der Rechen-Teil führt nur Aufgaben aus seiner festen Liste aus – nichts Geerbtes und nichts Unbekanntes
for (const name of ["constructor", "toString", "__proto__", "hasOwnProperty", "gibtsnicht", ""]) {
  const a = await runOp(name, []).then(() => "", e => e.message), b = await runOp("tresor", [name]).then(() => "", e => e.message);
  ok(a === "unbekannte Aufgabe: " + name && b === a, `Aufgabe „${name}“ abgelehnt`);
}
ok(await runOp("ping", []) === "pong", "bekannte Aufgabe geht");
console.log(fails ? fails + ' FEHLER' : 'Tresor: ALLE OK'); process.exit(fails ? 1 : 0);
