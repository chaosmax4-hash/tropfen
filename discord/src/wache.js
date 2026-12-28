// Aufpassen, während Tropfen offen ist (3.9.7) – wie tropfen/gui/ablage.py und tropfen/gui/wache.py in der App, für Discord-Plugin, Web-App und
// Browser-Erweiterung: Kopiertes Geheimes wieder aus der Zwischenablage löschen, nach einer Zeit ohne Eingabe sperren, Zusatz-Schichten einschalten.
// Was ein Browser nicht hergibt: Fenster vor Bildschirmfotos verbergen und Originaldateien löschen – das kann nur die Tropfen-App.
import { ZUSATZ_WAHL, zusatzSatz } from "./core.js";

export const ABLAGE_WAHL = [[20, "nach 20 Sekunden"], [40, "nach 40 Sekunden"], [120, "nach 2 Minuten"], [0, "nie"]];
export const SPERR_WAHL = [[0, "nie"], [2, "nach 2 Minuten"], [5, "nach 5 Minuten"], [10, "nach 10 Minuten"], [30, "nach 30 Minuten"], [60, "nach 1 Stunde"]];
export const TASTE_ERWEITERUNG = "Alt + Umschalt + L sperrt sofort, in jedem Tab. Alt + Umschalt + K öffnet Tropfen für den markierten Text oder das Textfeld. Andere Tasten stellst du unter chrome://extensions/shortcuts ein (Firefox: Add-ons-Seite, Zahnrad, Tastenkürzel verwalten).";
export const SCHUTZ_STANDARD = { zusatz: 0, ablage: 40, sperrenNach: 0, sperrenBildschirm: false };

// ---------------------------------------------------------------- Zwischenablage
/** Geheimes in der Zwischenablage: {sekunden(): wie lange (0 = bleibt), lesen(): was gerade darin steht oder null (nicht erlaubt)} */
export function ablageUhr({ sekunden, lesen }) {
  let da = null, uhr = 0;                                              // da: {text, bis, sicher} – sicher: seitdem kann niemand etwas anderes kopiert haben
  const weg = () => { clearTimeout(uhr); da = null; };
  async function pruefen() {
    if (!da || Date.now() < da.bis || !document.hasFocus()) return;     // im Hintergrund darf ein Browser nicht an die Zwischenablage: beim Zurückkommen
    const war = da; let jetzt = null;
    try { jetzt = await lesen(); } catch { /* nicht erlaubt */ }
    if (da !== war) return;                                             // inzwischen etwas Neues kopiert
    const gleich = jetzt === null ? war.sicher : jetzt === war.text;
    weg();
    if (gleich) { try { await navigator.clipboard.writeText(""); } catch { /* dann eben nicht */ } }
  }
  const andere = () => { if (da) weg(); }, unsicher = () => { if (da) da.sicher = false; }, zurueck = () => { if (da) setTimeout(pruefen, 150); };
  addEventListener("copy", andere, true); addEventListener("cut", andere, true); addEventListener("blur", unsicher); addEventListener("focus", zurueck);
  return {
    /** Gerade wurde text kopiert. geheim: Klartext oder Schlüssel → nach der eingestellten Zeit wieder löschen. Rückgabe: Sekunden oder 0 */
    kopiert(text, geheim) {
      weg(); const n = geheim ? sekunden() : 0;
      if (n) { da = { text, bis: Date.now() + 1000 * n, sicher: true }; uhr = setTimeout(pruefen, 1000 * n + 20); }
      return n;
    },
    /** Sofort löschen (Tropfen wird gesperrt) */
    leeren() { if (da) { da.bis = 0; return pruefen(); } },
    ende() { weg(); removeEventListener("copy", andere, true); removeEventListener("cut", andere, true); removeEventListener("blur", unsicher); removeEventListener("focus", zurueck); },
  };
}
/** Zwischenablage lesen, ohne dass der Browser fragt: Text oder null. Discord am PC darf es immer. */
export const discordPC = () => typeof DiscordNative !== "undefined" && !!DiscordNative.clipboard?.read;
export async function ablageLesen() {
  if (discordPC()) return DiscordNative.clipboard.read();
  const p = await navigator.permissions.query({ name: "clipboard-read" });
  return p.state === "granted" ? await navigator.clipboard.readText() : null;
}

// ---------------------------------------------------------------- von selbst sperren
const REGUNG = ["pointerdown", "pointermove", "keydown", "wheel", "touchstart"];
/** Nach nach() Minuten ohne Eingabe in diesem Fenster sperren() rufen, solange offen() etwas zu sperren hat und beschaeftigt() nein sagt.
 *  Rückgabe: Funktion zum Beenden. */
export function sperrUhr({ nach, offen, sperren, beschaeftigt = () => false, takt = 5000 }) {
  let zuletzt = Date.now();
  const da = () => { zuletzt = Date.now(); };
  for (const e of REGUNG) addEventListener(e, da, { capture: true, passive: true });
  const t = setInterval(() => {
    const n = nach();
    if (!n || !offen() || beschaeftigt()) { da(); return; }
    if (Date.now() - zuletzt >= 60000 * n) { da(); sperren(); }
  }, takt);
  return () => { clearInterval(t); for (const e of REGUNG) removeEventListener(e, da, { capture: true }); };
}

// ---------------------------------------------------------------- Einstellungen
/** Bedienelemente „Schutz beim Benutzen“ (gleiche Sätze wie in der App). settings wird geändert, save() speichert; geschuetzt: Sind die
 *  Schlüsselbunde auf dem Gerät verschlüsselt? erweiterung: Der Browser kann auch sagen, dass der Bildschirm gesperrt ist. */
export function schutzView({ h, note, settings, save, geschuetzt, erweiterung = false, nur = x => x, taste = "" }) {
  const wahl = (key, liste) => { const s = h("select", { onchange: () => { settings[key] = +s.value; save(); } }, liste.map(([v, t]) => h("option", { value: v, selected: (settings[key] ?? SCHUTZ_STANDARD[key]) === v }, t))); return s; };
  settings.zusatz = zusatzSatz(settings.zusatz);                          // früher an/aus
  const haken = (key, text) => h("label", {}, h("input", { type: "checkbox", checked: !!settings[key], onchange: e => { settings[key] = e.target.checked; save(); } }), " ", text);
  return h("div", {},
    ...nur([h("label", {}, "Zusatz-Schichten über S3:", " ", wahl("zusatz", ZUSATZ_WAHL)),
    note("Weitere Verfahren aus der Ukraine, Russland, China, Südkorea, Japan, Europa und den USA, jedes mit eigenem Schlüssel. Hätte eines der Verfahren eine Hintertür, schützen die anderen weiter. Gilt für neue Nachrichten (S3) und Dateien; große Dateien dauern länger. Zum Öffnen braucht auch die andere Seite ein aktuelles Tropfen.")], settings.zusatz),
    h("label", {}, "Kopierten Klartext und Schlüssel aus der Zwischenablage löschen:", " ", wahl("ablage", ABLAGE_WAHL)),
    discordPC() ? null : note("Im Browser klappt das, solange dieses Fenster vorn bleibt oder die Seite die Zwischenablage lesen darf."),
    h("label", {}, "Tropfen von selbst sperren, wenn nichts eingegeben wird:", " ", wahl("sperrenNach", SPERR_WAHL)),
    erweiterung ? haken("sperrenBildschirm", "Auch sperren, wenn der Bildschirm gesperrt wird oder der Rechner schläft") : null,
    taste ? note(taste) : null,
    note(geschuetzt ? "Gesperrt heißt: Die Schlüsselbunde sind zu, Entschlüsseltes verschwindet, und weiter geht es mit deinem Passwort." :
      "Sperren geht erst, wenn die Schlüsselbunde hier verschlüsselt sind: „Schützen…“."));
}
