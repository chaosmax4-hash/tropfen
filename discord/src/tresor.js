// Tresor (3.9.7, Grok „High 1“): gespeicherte Schlüsselbunde und Sync-Einstellungen auf diesem Gerät verschlüsselt ablegen.
// Aufbau, Werte und Format genau wie tropfen/data/tresor.py der App (dort steht die ausführliche Begründung):
//   Tresor-Schlüssel K = 32 Zufallsbytes; jedes Geheimnis = "TRPK" | 01 | Nonce(24) | S2( S1( Inhalt ) ) – erst S1, dann S2.
//   Der Eintrag „tresor“ enthält die Schlösser, eines genügt: Passwort (Argon2id, 256 MiB), Wiederherstellungsschlüssel (512
//   Zeichen aus allen Tropfen-Alphabeten) und – nur in der Discord-App – der Schutz des Benutzerkontos, mit dem Discord auch
//   seine eigene Anmeldung ablegt (safeStorage: Windows DPAPI, macOS Schlüsselbund, Linux Secret Service).
//   Dazu in Web-App und Erweiterung (3.9.7) Fingerabdruck, Windows Hello, Passkey oder Sicherheitsschlüssel: „fido:…“, siehe passkey.js.
// Die Rechenteile laufen im Worker (OPS.tresor), die Klasse Tresor im Fenster.
import { Bremse } from "./bremse.js";
import * as T from "./core.js";
import { schaetzen } from "./staerke.js";
import { eintrag, kurz } from "./passkey.js";

export const FORMAT = "tropfen-tresor", VERSION = 1, MIN_BITS = 50;
export const KDF = { t: 3, m: 256 * 1024, p: 1 }, KDF_MAX = { t: 6, m: 512 * 1024, p: 4, arbeit: 3 * 256 * 1024 };       // Obergrenzen VOR dem Rechnen geprüft
const MAGIC = Uint8Array.of(0x54, 0x52, 0x50, 0x4b, 1), KAPUTT = "Der Schutz-Eintrag der Schlüsselbunde ist beschädigt.";
// alle 639 Zeichen aus allen Alphabeten von Tropfen (tropfen/laufwerk/kopf.py WH2_ALPHABET; der Test vergleicht beide)
export const WH2_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789l⚘⚱⚚⚗⚓⚿⚖⚛✧✲⚑✶⚡✷⟁✺✹✵𓂀◇✦⬤⬥⬣◌◆🜁🜄🜆𝔖⓿①②③④⑤⑥⑦⑧⑨01äöüßIOÄÖÜぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞただちぢつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろわをんァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロワヲンабвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分对成会可主年动同工也能下过子说产种面而方后多定行学法所民得经十三之进等部度家电力里如水化高自二理起小物现实加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天政四日那社义事平形相全表间样与关各重新线内数正心反你明看原又么利比或但质气第向道命此变条只没结解问意建月公无系军很情者最立代想已通并提直题党程展五果料象员革位入常文总次品式活设及管特件אבגדהוזחטיכךלמםנןסעפףצץקרשתअआइईउऊऋएऐओऔकखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहابتثجحخدذرزسشصضطظعغفقكلمنهوي";
export const WH2_LAENGE = 512;

export class TresorFehler extends Error { constructor(m, kind = "tresor") { super(m); this.kind = kind; } }
export class TresorZu extends TresorFehler { constructor() { super("Die gespeicherten Schlüsselbunde sind gesperrt – bitte erst entsperren.", "zu"); } }

const u8 = T.utf8;
export function b64(b) { let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); return btoa(s); }
export function unb64(s, n) {
  let bin;
  try { if (typeof s !== "string" || !/^[A-Za-z0-9+/]*={0,2}$/.test(s)) throw 0; bin = atob(s); } catch { throw new TresorFehler(KAPUTT); }
  const o = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i);
  if (n != null && o.length !== n) throw new TresorFehler(KAPUTT);
  return o;
}

// ---------- Wiederherstellungsschlüssel ----------
const fidoArt = art => art.startsWith("fido:");
export const ERSATZ = "Ein Sicherheitsschlüssel oder Finger allein genügt nicht: Geht er verloren, kämst du nie mehr heran. Bitte zuerst einen Wiederherstellungsschlüssel oder ein Passwort dazunehmen.";
const WH2 = Array.from(WH2_ALPHABET), WH2_SET = new Set(WH2);
export function wh2Neu() {
  const o = [], r = new Uint32Array(1), grenze = Math.floor(2 ** 32 / WH2.length) * WH2.length;     // gleichmäßig, ohne Rest-Schieflage
  while (o.length < WH2_LAENGE) { crypto.getRandomValues(r); if (r[0] < grenze) o.push(WH2[r[0] % WH2.length]); }
  return Array.from({ length: 8 }, (_, i) => o.slice(i * 64, i * 64 + 64).join("")).join("\n");
}
/** Text -> die 512 Zeichen ohne Leerraum, oder "" (falsche Länge oder fremde Zeichen) */
export function wh2Lesen(text) {
  const k = Array.from(String(text).normalize("NFC")).filter(c => !/\s/.test(c));
  return k.length === WH2_LAENGE && k.every(c => WH2_SET.has(c)) ? k.join("") : "";
}
/** Aus einer gespeicherten Datei (mit Überschrift und Hinweisen) die 512 Zeichen herausholen – oder "" */
export function wh2AusText(text) {
  const z = String(text).split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  for (let a = 0; a < z.length; a++) for (let b = a + 1; b <= Math.min(z.length, a + 12); b++) { const k = wh2Lesen(z.slice(a, b).join("")); if (k) return k; }
  return "";
}

// ---------- Rechenteile (im Worker) ----------
function kek(art, geheim, salt, t, m, p) {
  if (fidoArt(art)) return T.hkdf512(geheim, salt, u8("Tropfen/Tresor/fido"), 32);            // 32 Zufallsbytes aus dem Gerät: nichts zu strecken
  return T.argon2id(T.cat(u8(`Tropfen/Tresor/${art}|`), u8(T.ohneErsatzzeichen(geheim, "Passwort").normalize(art === "passwort" ? "NFKC" : "NFC"))), salt, t, m, p, 32);
}
const schlossTeil = (kk, salt, was) => T.hkdf512(kk, salt, u8(`Tropfen/Tresor/Schloss/${was}`), 32);
export function schlossNeu(art, geheim, tid, k, kdf = KDF) {
  const salt = T.randomBytes(16), nonce = T.randomBytes(24), kk = kek(art, geheim, salt, kdf.t, kdf.m, kdf.p);
  const s1 = new T.S1Daten(schlossTeil(kk, salt, "S1"), u8("Tropfen/Tresor/Schloss")).verschluesseln(k, nonce);
  return { art, ...(fidoArt(art) ? { kdf: "hkdf" } : { kdf: "argon2id", t: kdf.t, m: kdf.m, p: kdf.p }), salt: b64(salt), nonce: b64(nonce), ct: b64(T.xcEnc(s1, u8(`${tid}|${art}`), nonce, schlossTeil(kk, salt, "S2"))) };
}
/** K oder null (falsches Geheimnis) */
export function schlossAuf(s, geheim, tid) {
  const { t, m, p } = s, ganz = Number.isInteger;
  if (fidoArt(s.art) ? s.kdf !== "hkdf" : s.kdf !== "argon2id" || !(ganz(t) && ganz(m) && ganz(p) && t >= 1 && t <= KDF_MAX.t && m >= 8192 && m <= KDF_MAX.m && p >= 1 && p <= KDF_MAX.p && t * m <= KDF_MAX.arbeit)) throw new TresorFehler(KAPUTT);
  const salt = unb64(s.salt, 16), nonce = unb64(s.nonce, 24), ct = unb64(s.ct, 48), kk = kek(s.art, geheim, salt, t, m, p);
  const b = T.xcDec(ct, u8(`${tid}|${s.art}`), nonce, schlossTeil(kk, salt, "S2"));
  return b ? new T.S1Daten(schlossTeil(kk, salt, "S1"), u8("Tropfen/Tresor/Schloss")).entschluesseln(b, nonce) : null;
}
export const probe = (k, tid) => T.hex(T.hkdf512(k, u8(tid), u8("Tropfen/Tresor/Probe"), 16));
const schluessel = (k, tid) => [new T.S1Daten(T.hkdf512(k, u8(tid), u8("Tropfen/Tresor/S1"), 32), u8("Tropfen/Tresor")), T.hkdf512(k, u8(tid), u8("Tropfen/Tresor/S2"), 32)];
export function zu(k, tid, art, data) {
  const [s1, k2] = schluessel(k, tid), n = T.randomBytes(24);
  return T.cat(MAGIC, n, T.xcEnc(s1.verschluesseln(data, n), u8("Tropfen/Tresor/Datei|" + art), n, k2));
}
export function auf(k, tid, art, blob) {
  if (blob.length < MAGIC.length + 40 || MAGIC.some((x, i) => blob[i] !== x)) throw new TresorFehler("Gespeicherte Schlüsselbunde beschädigt.");
  const [s1, k2] = schluessel(k, tid), n = blob.slice(5, 29), b = T.xcDec(blob.slice(29), u8("Tropfen/Tresor/Datei|" + art), n, k2);
  if (!b) throw new TresorFehler("Gespeicherte Schlüsselbunde beschädigt.");
  return s1.entschluesseln(b, n);
}
export const RECHNEN = { schlossNeu, schlossAuf, probe, zu, auf };

export function pruefePasswort(pw) {
  const bits = schaetzen(pw || "");
  if (bits < MIN_BITS) throw new TresorFehler(`Passwort zu schwach (geschätzt ${Math.floor(bits)} Bit, nötig sind ${MIN_BITS}) – z. B. 5 zufällige Wörter oder 14 zufällige Zeichen.`, "input");
}

/** Schutz des Benutzerkontos in der Discord-App – oder null (Browser, ältere Discord-Fassung, kein Schlüsselspeicher). */
export function discordKonto(g = globalThis) {
  const s = g.DiscordNative && g.DiscordNative.safeStorage;
  if (!s || typeof s.encryptString !== "function" || typeof s.decryptString !== "function") return null;
  try { if (typeof s.isEncryptionAvailable === "function" && s.isEncryptionAvailable() === false) return null; } catch { return null; }
  return { dienst: "discord",
    async zu(text) { const r = await s.encryptString(text); return typeof r === "string" ? r : { b: b64(Uint8Array.from(r)) }; },
    async auf(daten) { return s.decryptString(typeof daten === "string" ? daten : unb64(daten.b)); } };
}

/** Bleibt etwas, womit man im Alltag hereinkommt, und ein Ersatz dafür? */
function pruefeRest(schloesser) {
  const arten = schloesser.map(s => s.art);
  if (arten.includes("konto") || arten.includes("passwort")) return;
  if (!arten.some(fidoArt)) throw new TresorFehler("Ein Schloss muss bleiben: Konto-Schutz oder Passwort.");
  if (!arten.includes("wiederherstellung")) throw new TresorFehler(ERSATZ);
}

// ---------- Tresor im Fenster ----------
const ART = { keyrings: "bund", papierkorb: "papierkorb", unterschriften: "unterschrift", sync: "sync", protokoll: "protokoll" };
const zuFormat = v => !!v && typeof v === "object" && typeof v.trpk === "string";

/** laden(k)/speichern(k, v): Ablage von Plugin, Web-App oder Erweiterung. sitzung (nur Erweiterung): {laden, speichern} im
 *  Arbeitsspeicher des Browsers – gilt für alle Fenster, bis der Browser schließt. konto: discordKonto(). weitere: zusätzliche
 *  Einträge derselben Ablage, die mit geschützt werden (Sync-Einstellungen des jeweils anderen Fensters). passkey: passkey.js, wo es geht. */
export class Tresor {
  constructor({ engine, laden, speichern, sitzung = null, konto = null, weitere = null, passkey = null }) {
    Object.assign(this, { engine, laden, speichern, sitzung, konto, passkey, namen: ["keyrings", "papierkorb", "unterschriften", "sync", ...(weitere || [])], d: null, k: null, fehler: "", vonHand: false, kdf: KDF });
    this.kette = Promise.resolve(); this.bremse = new Bremse(laden, speichern);
  }
  get zustand() { return this.fehler ? "zu" : !this.d ? "aus" : this.k ? "offen" : "zu"; }
  get arten() { return this.d ? this.d.schloesser.map(s => s.art) : []; }
  _reihe(fn) { const p = this.kette.then(fn, fn); this.kette = p.catch(() => {}); return p; }       // Schreiben und Umschalten nacheinander
  _rechne(was, ...a) { return this.engine.call("tresor", was, ...a); }

  /** Eintrag „tresor“ (erneut) lesen – ein zweites Fenster kann ihn geändert haben. */
  async _beschreibung() {
    const d = await this.laden("tresor");
    this.fehler = "";
    if (d == null) { this.d = this.k = null; return; }
    const gut = typeof d === "object" && d.format === FORMAT && /^[0-9a-f]{32}$/.test(d.id) && /^[0-9a-f]{32}$/.test(d.probe) && Array.isArray(d.schloesser)
      && d.schloesser.every(s => s && typeof s === "object" && typeof s.art === "string") && new Set(d.schloesser.map(s => s.art)).size === d.schloesser.length;
    if (!gut || d.v !== VERSION) {
      this.k = null; this.fehler = gut ? "Der Schutz der Schlüsselbunde stammt von einer neueren Fassung – bitte Tropfen aktualisieren." : KAPUTT;
      throw new TresorFehler(this.fehler);
    }
    if (!this.d || this.d.id !== d.id) this.k = null;
    this.d = d;
  }
  /** Einlesen und, wenn möglich, ohne Eingabe öffnen (laufende Browser-Sitzung oder Benutzerkonto). -> Zustand */
  async start() {
    try { await this._beschreibung(); } catch { return this.zustand; }
    if (this.vonHand) return this.zustand;                   // „Jetzt sperren“ gilt, bis man selbst entsperrt
    if (this.d && !this.k && this.sitzung) {
      try { const x = await this.sitzung.laden(); if (x && x.id === this.d.id) await this._offen(unb64(x.k, 32)); } catch {}
    }
    if (this.d && !this.k) await this.oeffnenKonto();
    return this.zustand;
  }
  /** womit: fürs Protokoll; leer, wenn ein anderes Fenster entsperrt hat */
  async _offen(k, womit = "") {
    if (!k || await this._rechne("probe", k, this.d.id) !== this.d.probe) return false;
    this.k = k; this.vonHand = false; const falsche = await this.bremse.anzahl("tresor"); await this.bremse.ergebnis("tresor", true);
    if (this.sitzung) { try { await this.sitzung.speichern({ id: this.d.id, k: b64(k) }); } catch {} }
    await this._reihe(() => this._umziehen());
    if (womit && this.melden) {
      if (this.sitzung && this.sitzung.gesperrt) { const g = await this.sitzung.gesperrt().catch(() => null); if (g) this.melden("zu", g.grund, { t: g.t }); }      // der Browser hatte gesperrt, als kein Fenster offen war
      if (falsche) this.melden("falsch", falsche); this.melden("auf", womit);
    }
    return true;
  }
  async oeffnenKonto() {
    const s = this.d && this.d.schloesser.find(x => x.art === "konto");
    if (!s || !this.konto || s.dienst !== this.konto.dienst) return false;
    try { return await this._offen(await this._kontoAuf(s.daten), "mit dem Benutzerkonto"); } catch { return false; }
  }
  async _kontoAuf(daten) {
    const [marke, id, k] = String(await this.konto.auf(daten)).split("|");
    if (marke !== "Tropfen-Tresor" || id !== this.d.id) throw new TresorFehler("Der Konto-Schutz passt nicht.");
    return unb64(k, 32);
  }
  /** Mit Passwort oder Wiederherstellungsschlüssel öffnen. Nach drei falschen muss man warten (bremse.js) */
  async oeffnen(geheim) {
    if (!this.d) return true;
    await this.bremse.pruefen("tresor"); const wh = wh2Lesen(geheim);
    for (const s of this.d.schloesser) {
      const g = s.art === "wiederherstellung" ? wh : s.art === "passwort" && !wh ? geheim : "";
      if (g && await this._offen(await this._rechne("schlossAuf", s, g, this.d.id), wh ? "mit dem Wiederherstellungsschlüssel" : "mit dem Passwort")) return true;
    }
    await this.bremse.ergebnis("tresor", false); return false;
  }
  /** Eingerichtete Sicherheitsschlüssel und Passkeys */
  get schluessel() { return this.d ? this.d.schloesser.filter(s => fidoArt(s.art)).map(eintrag) : []; }
  /** Mit Fingerabdruck, Windows Hello, Passkey oder Sicherheitsschlüssel öffnen. Wirft TresorFehler mit dem Grund. */
  async oeffnenFido() {
    if (!this.d) return true;
    const da = this.schluessel; if (!da.length || !this.passkey) return false;
    const { kennung, geheim } = await this.passkey.rechnen(this.d.id, da.map(x => x.kennung)), art = await kurz(kennung), s = this.d.schloesser.find(x => x.art === art);
    return !!s && this._offen(await this._rechne("schlossAuf", s, geheim, this.d.id), "mit dem Sicherheitsschlüssel");
  }
  async _fidoSchloss(tid, k, da, name) {
    if (!this.passkey) throw new TresorFehler("Das geht hier nicht.");
    const { kennung, geheim } = await this.passkey.anlegen(tid, da), z = new Date(), zwei = n => String(n).padStart(2, "0");
    return { ...await this._rechne("schlossNeu", await kurz(kennung), geheim, tid, k, this.kdf), kennung: b64(kennung), name: String(name || "Sicherheitsschlüssel").trim().slice(0, 40),
      zeit: `${z.getFullYear()}-${zwei(z.getMonth() + 1)}-${zwei(z.getDate())} ${zwei(z.getHours())}:${zwei(z.getMinutes())}` };
  }
  /** Einen (weiteren) einrichten; der Tresor muss offen sein. */
  async fidoDazu(name) {
    if (!this.d) throw new TresorFehler("Der Schutz ist ausgeschaltet.");
    if (!this.k) throw new TresorZu();
    if (this.schluessel.length >= 8) throw new TresorFehler("Es sind schon acht Sicherheitsschlüssel eingerichtet.");
    const neu = await this._fidoSchloss(this.d.id, this.k, this.schluessel.map(x => x.kennung), name);      // wartet auf den Menschen – darum nicht in der Reihe
    return this._reihe(async () => {
      await this._beschreibung(); if (!this.d || !this.k) throw new TresorZu();
      const schloesser = [...this.d.schloesser, neu]; pruefeRest(schloesser);
      const d = { ...this.d, schloesser }; await this.speichern("tresor", d); this.d = d;
    });
  }
  /** grund: fürs Protokoll. Das darf das Sperren nicht aufhalten: Dauert der Eintrag länger, kommt er beim nächsten Entsperren hinein */
  async sperren(grund = "") {
    if (this.k && this.melden) await Promise.race([this.melden("zu", grund), new Promise(r => setTimeout(r, 400))]);
    this.k = null; this.vonHand = !!this.d; if (this.sitzung) { try { await this.sitzung.speichern(null); } catch {} } }

  async _auspacken(name, v) {
    if (!zuFormat(v)) return v;
    if (!this.k) throw new TresorZu();
    return JSON.parse(T.fromUtf8(await this._rechne("auf", this.k, this.d.id, ART[name] || "sync", unb64(v.trpk))));
  }
  async _einpacken(name, text) { return { trpk: b64(await this._rechne("zu", this.k, this.d.id, ART[name] || "sync", u8(text))) }; }
  /** Geheimnis lesen (TresorZu, wenn gesperrt). */
  lesen(name, vorgabe) { return this._reihe(async () => { const v = await this._auspacken(name, await this.laden(name)); return v == null ? vorgabe : v; }); }
  /** Geheimnis schreiben: Schutz an → verschlüsselt, gesperrt → TresorZu (nie lesbar über Verschlüsseltes). */
  schreiben(name, wert) {
    const text = JSON.stringify(wert);                       // Stand von jetzt, auch wenn der Aufrufer weiter ändert
    return this._reihe(async () => {
      await this._beschreibung();
      if (this.d && !this.k) throw new TresorZu();
      if (this.d) {                                          // ein beschädigter Eintrag wird aufgehoben, nicht überschrieben
        const alt = await this.laden(name);
        if (zuFormat(alt)) { try { await this._auspacken(name, alt); } catch { await this.speichern(name + "_beschaedigt", alt); } }
      }
      await this.speichern(name, this.d ? await this._einpacken(name, text) : JSON.parse(text));
    });
  }
  /** Noch lesbare Einträge verschlüsseln; jeder wird zurückgelesen und verglichen. */
  async _umziehen() {
    let n = 0;
    for (const name of this.namen) {
      const v = await this.laden(name);
      if (v == null || zuFormat(v)) continue;
      const text = JSON.stringify(v), neu = await this._einpacken(name, text);
      if (JSON.stringify(await this._auspacken(name, neu)) !== text) throw new TresorFehler("Verschlüsseln der Schlüsselbunde: Gegenprobe fehlgeschlagen – es bleibt alles, wie es war.");
      await this.speichern(name, neu); n++;
    }
    return n;
  }
  /** Schutz einschalten. Mindestens konto oder pw, oder fido (Name) zusammen mit wh; wh = neuer Wiederherstellungsschlüssel (wh2Neu). */
  einrichten({ konto = false, pw = "", wh = "", fido = "" }) {
    return this._reihe(async () => {
      await this._beschreibung();
      if (this.d) throw new TresorFehler("Der Schutz ist schon eingeschaltet.");
      if (!konto && !pw && !(fido && wh)) throw new TresorFehler(fido ? ERSATZ : "Bitte Konto-Schutz oder Passwort wählen.");
      if (pw) pruefePasswort(pw);
      if (wh && !wh2Lesen(wh)) throw new TresorFehler("Der Wiederherstellungsschlüssel ist ungültig.");
      const k = crypto.getRandomValues(new Uint8Array(32)), id = Array.from(crypto.getRandomValues(new Uint8Array(16)), x => x.toString(16).padStart(2, "0")).join("");
      const d = { format: FORMAT, v: VERSION, id, probe: await this._rechne("probe", k, id), schloesser: [] };
      if (konto) d.schloesser.push(await this._kontoSchloss(d, k));
      if (fido) d.schloesser.push(await this._fidoSchloss(id, k, [], fido));
      if (pw) d.schloesser.push(await this._rechne("schlossNeu", "passwort", pw, id, k, this.kdf));
      if (wh) d.schloesser.push(await this._rechne("schlossNeu", "wiederherstellung", wh2Lesen(wh), id, k, this.kdf));
      await this.speichern("tresor", d);                     // zuerst die Schlösser: bricht es danach ab, zieht das nächste Öffnen den Rest um
      this.d = d; this.k = k;
      if (this.sitzung) { try { await this.sitzung.speichern({ id, k: b64(k) }); } catch {} }
      return this._umziehen();
    });
  }
  async _kontoSchloss(d, k) {
    if (!this.konto) throw new TresorFehler("Hier gibt es keinen Konto-Schutz – bitte ein Passwort nehmen.");
    const s = { art: "konto", dienst: this.konto.dienst, daten: await this.konto.zu(`Tropfen-Tresor|${d.id}|${b64(k)}`) };
    const alt = this.d; this.d = d;                          // Gegenprobe: gibt der Dienst denselben Schlüssel zurück?
    try { if (b64(await this._kontoAuf(JSON.parse(JSON.stringify(s.daten)))) !== b64(k)) throw 0; }
    catch { throw new TresorFehler("Der Konto-Schutz hat den Schlüssel nicht behalten – bitte ein Passwort nehmen."); }
    finally { this.d = alt; }
    return s;
  }
  /** Schloss hinzufügen oder ersetzen; geheim leer = entfernen. */
  schlossSetzen(art, geheim) {
    return this._reihe(async () => {
      await this._beschreibung();
      if (!this.d) throw new TresorFehler("Der Schutz ist ausgeschaltet.");
      if (!this.k) throw new TresorZu();
      const rest = this.d.schloesser.filter(s => s.art !== art);
      if (geheim) {
        if (art === "konto") rest.push(await this._kontoSchloss(this.d, this.k));
        else {
          if (art === "passwort") pruefePasswort(geheim); else if (!wh2Lesen(geheim)) throw new TresorFehler("Der Wiederherstellungsschlüssel ist ungültig.");
          rest.push(await this._rechne("schlossNeu", art, art === "passwort" ? geheim : wh2Lesen(geheim), this.d.id, this.k, this.kdf));
        }
      }
      pruefeRest(rest);
      const d = { ...this.d, schloesser: rest };
      await this.speichern("tresor", d); this.d = d;
    });
  }
  /** Alles wieder lesbar ablegen, dann die Schlösser entfernen. */
  ausschalten() {
    return this._reihe(async () => {
      await this._beschreibung();
      if (!this.d) return 0;
      if (!this.k) throw new TresorZu();
      const klar = []; await this.speichern("protokoll", null);                 // (protokoll.js) nie lesbar ablegen: Mit dem Schutz geht auch das Protokoll
      for (const name of this.namen) { const v = await this.laden(name); if (zuFormat(v)) klar.push([name, await this._auspacken(name, v)]); }   // erst ALLE öffnen
      for (const [name, v] of klar) await this.speichern(name, v);
      await this.speichern("tresor", null);                  // zuletzt: bricht es vorher ab, verschlüsselt das nächste Öffnen wieder
      this.d = this.k = null;
      if (this.sitzung) { try { await this.sitzung.speichern(null); } catch {} }
      return klar.length;
    });
  }
}
