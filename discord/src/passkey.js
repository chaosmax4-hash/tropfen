// (3.9.7) Fingerabdruck, Gesicht, Windows Hello oder Sicherheitsschlüssel (YubiKey …) als Schloss für die gespeicherten Schlüsselbunde (tresor.js) in der
// Web-App und der Browser-Erweiterung. Der Browser fragt danach; heraus kommt über die WebAuthn-Erweiterung „prf“ ein Geheimnis, das es ohne genau dieses
// Gerät nicht gibt. Derselbe Aufbau wie am PC (tropfen/data/fido.py). Ein solcher Schlüssel gehört immer zu einer Internetadresse: in der Web-App und der
// Erweiterung zu ihrer eigenen, im Plugin für BetterDiscord und Vencord zu discord.com – das sagt Tropfen dort dazu (DISCORD).
import { hex, utf8 } from "./core.js";
import { unb64, TresorFehler } from "./tresor.js";

const ZEIT = 120000, zufall = n => crypto.getRandomValues(new Uint8Array(n));
const KANN_NICHT = "Das kann dieses Gerät oder dieser Browser leider nicht (ihm fehlt „prf“). Es geht mit aktuellem Chrome, Edge, Firefox oder Safari und einem neueren Gerät oder Sicherheitsschlüssel.";
const sha256 = async b => new Uint8Array(await crypto.subtle.digest("SHA-256", b));
export const kurz = async kennung => "fido:" + hex(await sha256(kennung)).slice(0, 12);
/** Der feste Wert, aus dem das Gerät das Geheimnis dieses Tresors rechnet (nicht geheim) */
export const wert = tid => sha256(utf8("Tropfen/Tresor/Sicherheitsschluessel|" + tid));

function deutsch(e) {
  const n = e && e.name;
  if (n === "InvalidStateError") return new TresorFehler("Dieses Gerät oder dieser Sicherheitsschlüssel ist schon eingerichtet.");
  if (n === "NotAllowedError" || n === "AbortError") return new TresorFehler("Abgebrochen, zu lange gewartet, oder dieser Schlüssel gehört nicht zu diesen Schlüsselbunden.");
  if (n === "NotSupportedError" || n === "SecurityError") return new TresorFehler(KANN_NICHT);
  return e instanceof TresorFehler ? e : new TresorFehler(`Der Browser meldet einen Fehler: ${(e && e.message) || e}`);
}

export const DISCORD = "Gut zu wissen: Hier im Plugin gehört dieser Schlüssel technisch zu discord.com und gilt nur für Tropfen in Discord. Ohne deinen Finger, dein Gesicht oder die PIN gibt das Gerät nichts heraus. Löschst du ihn bei Windows oder auf dem Sicherheitsschlüssel (Eintrag „discord.com“), öffnet nur noch der Ersatz.";

/** null, wenn es hier nicht geht (alter Browser, unsichere Adresse). Sonst { anlegen(tid, vorhandene), rechnen(tid, kennungen) } → {kennung, geheim}.
 *  discord: im Plugin – auf dem Gerät soll er nicht unter den Anmeldungen für Discord erscheinen */
export function passkey(g = globalThis, { discord = false } = {}) {
  const c = g.navigator && g.navigator.credentials;
  if (!g.isSecureContext || typeof g.PublicKeyCredential !== "function" || !c || typeof c.create !== "function") return null;
  const ort = discord && /(^|\.)discord\.com$/.test(g.location && g.location.hostname || "") ? { id: "discord.com" } : {}, wo = ort.id ? { rpId: ort.id } : {};      // gilt so auch für ptb. und canary.
  const mit = async tid => ({ prf: { eval: { first: await wert(tid) } } });
  const geheim = r => { const p = r.getClientExtensionResults().prf, x = p && p.results && p.results.first; return x ? new Uint8Array(x.buffer || x, x.byteOffset || 0, x.byteLength).slice() : null; };
  async function rechnen(tid, kennungen) {
    let r; const extensions = await mit(tid);
    try {
      r = await c.get({ publicKey: { challenge: zufall(32), timeout: ZEIT, ...wo, userVerification: "required", allowCredentials: kennungen.map(id => ({ type: "public-key", id })), extensions } });
    } catch (e) { throw deutsch(e); }
    const x = geheim(r); if (!x || x.length !== 32) throw new TresorFehler(KANN_NICHT);
    return { kennung: new Uint8Array(r.rawId), geheim: x };
  }
  async function anlegen(tid, vorhandene = []) {
    let r; const extensions = await mit(tid);
    try {
      r = await c.create({ publicKey: { challenge: zufall(32), rp: { name: "Tropfen", ...ort }, user: { id: zufall(16), name: "Tropfen", displayName: "Tropfen" }, timeout: ZEIT,
        pubKeyCredParams: [-7, -8, -257].map(alg => ({ type: "public-key", alg })), excludeCredentials: vorhandene.map(id => ({ type: "public-key", id })),
        authenticatorSelection: { userVerification: "required", residentKey: discord ? "discouraged" : "preferred" }, extensions } });
    } catch (e) { throw deutsch(e); }
    const p = r.getClientExtensionResults().prf; if (!p || !p.enabled) throw new TresorFehler(KANN_NICHT);
    const x = geheim(r), kennung = new Uint8Array(r.rawId);
    return x && x.length === 32 ? { kennung, geheim: x } : rechnen(tid, [kennung]);        // ältere Browser geben es erst beim ersten Benutzen heraus
  }
  return { anlegen, rechnen, hinweis: discord ? DISCORD : "" };
}

/** Schloss-Eintrag → { art, kennung (Bytes), name, zeit } */
export const eintrag = s => ({ art: s.art, kennung: unb64(s.kennung), name: String(s.name || "").slice(0, 40), zeit: String(s.zeit || "").slice(0, 20) });
