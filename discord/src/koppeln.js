// (3.9.7) Geräte koppeln: Ein QR-Code bringt ein weiteres Gerät in den Geräte-Sync, ohne dort etwas einzutippen – gleiches Format und
// gleiche Regeln wie tropfen/data/koppeln.py. Umschlag wie der Einmal-QR (qrbund.js): mit Code, kurz gültig, je Gerät nur einmal.
export const FORMAT = "tropfen-koppeln", VERSION = 1;
export const TOKEN_SEITE = "https://github.com/settings/tokens";
export const TOKEN_HINWEIS = "Im QR-Code steckt auch dein GitHub-Token. Hat jemand Fremdes QR-Code und Code gesehen, erneuere den Token auf GitHub und trage den neuen auf deinen Geräten ein.";
const FELDER = { gist: ["token", "gist_id"], repo: ["token", "repo"], server: ["url", "token"], ordner: [] };
const PFLICHT = { gist: ["token", "gist_id"], repo: ["token", "repo"], server: ["url"], ordner: [] };
export const NAMEN = { gist: "Privater GitHub-Gist", repo: "Privates GitHub-Repository", server: "Eigener Sync-Server", ordner: "Ordner (OneDrive, Dropbox, Google Drive, USB …)" };
const kennt = a => typeof a === "string" && Object.hasOwn(FELDER, a), leer = v => !String(v || "").trim();

export const istPaket = o => !!o && typeof o === "object" && o.format === FORMAT;

/** Ein Ordner liegt auf jedem Gerät woanders: Das neue Gerät wählt ihn selbst */
export const ORDNER_WAEHLEN = "Verbunden. Wähle jetzt noch den Ordner, den dein Cloud-Programm auf diesem Gerät abgleicht, und klicke auf „Jetzt abgleichen“.";
/** Inhalt des QR-Codes aus den Sync-Einstellungen dieses Geräts */
export function paket(cfg, pw, auto = true) {
  const art = cfg && cfg.art;
  if (!kennt(art)) throw new Error("Erst den Geräte-Sync hier einrichten: Ablageort wählen und einmal abgleichen.");
  if (!pw) throw new Error("Bitte erst das Sync-Passwort eingeben.");
  if (PFLICHT[art].some(k => leer(cfg[k]))) throw new Error("Erst einmal „Jetzt abgleichen“ – danach stehen alle Angaben fest, die das andere Gerät braucht.");
  return { format: FORMAT, v: VERSION, ziele: { art, ...Object.fromEntries(FELDER[art].map(k => [k, String(cfg[k] || "").trim()])) }, pw, auto: !!auto };
}
/** Empfangenes Paket prüfen: {ziele, pw, auto} – nur bekannte Felder, begrenzte Länge */
export function lesen(o) {
  const kaputt = () => new Error("Der QR zum Koppeln ist beschädigt."), z = istPaket(o) ? o.ziele : null;
  if (o.v !== VERSION) throw new Error("Dieser QR kommt von einer neueren Tropfen-Version – bitte Tropfen aktualisieren.");
  if (!z || typeof z !== "object" || !kennt(z.art) || typeof o.pw !== "string" || !o.pw || o.pw.length > 1000) throw kaputt();
  const ziele = { art: z.art };
  for (const k of FELDER[z.art]) { const v = z[k] ?? ""; if (typeof v !== "string" || v.length > 2000) throw kaputt(); ziele[k] = v.trim(); }
  if (PFLICHT[z.art].some(k => !ziele[k])) throw kaputt();
  return { ziele, pw: o.pw, auto: o.auto !== false };
}
