// (3.9.7) Sicherheits-Übersicht für Discord-Plugin, Web-App und Browser-Erweiterung – dieselben Punkte und Texte wie in der App
// (tropfen/app/sicherheit.py): schaut nur nach, ändert nichts und geht nicht ins Internet.
import { DEFAULT_KEYS } from "./core.js";
import { MITTEL, SCHWACH, estimateBits, s3Bits } from "./staerke.js";
import { HAS_KEM } from "./funk/linkkeys.js";

const punkt = (stufe, titel, text, tat = "") => ({ stufe, titel, text, tat });

function schluessel(kr, T) {
  const D = DEFAULT_KEYS, x = kr.s3_zusatzschluessel || "", s3std = kr.s3_master === D.s3_master && (!x || x === D.s3_zusatzschluessel);
  if (kr.s2_master === D.s2_master && s3std) return punkt("err", "Schlüssel", T("Das sind die Standard-Schlüssel. Sie stehen öffentlich im Programm: Jeder mit Tropfen kann mitlesen."), "bund_neu");
  const offen = [kr.s1_master === D.s1_master && "Master S1", kr.s2_master === D.s2_master && "Master S2", s3std && "Master S3"].filter(Boolean);
  if (offen.length) return punkt("err", "Schlüssel", T(`${offen.join(", ")}: noch der öffentliche Standard-Wert.`), "schluessel");
  const [name, bit] = [["Master S1", estimateBits(kr.s1_master)], ["Master S2", estimateBits(kr.s2_master)], ["Master S3", s3Bits(kr.s3_master, x)]].reduce((a, b) => (b[1] < a[1] ? b : a)), n = Math.round(bit);
  if (bit < SCHWACH) return punkt("err", "Schlüssel", T(`${name} ist leicht zu erraten (≈ ${n} Bit). Würfeln ist viel besser als Ausdenken.`), "schluessel");
  if (bit < MITTEL) return punkt("warn", "Schlüssel", T(`${name} könnte stärker sein (≈ ${n} Bit). Am besten würfeln.`), "schluessel");
  return punkt("ok", "Schlüssel", T(`Stark – der schwächste hat ≈ ${n} Bit.`));
}
const stufe = s => (s === 1 ? punkt("err", "Schutz", "Eingestellt ist nur S1. Das tarnt, verschlüsselt aber nicht wirklich.", "stufe3")
  : s === 2 ? punkt("ok", "Schutz", "S1 + S2: sicher verschlüsselt. Noch stärker wäre S3.", "stufe3") : punkt("ok", "Schutz", "S1 + S2 + S3: die höchste Stufe."));
const gespeicherte = (zustand, fehler, anzahl) => {
  const t = "Gespeicherte Schlüsselbunde";
  if (fehler) return punkt("err", t, fehler, "schuetzen");
  if (zustand === "offen") return punkt("ok", t, "Auf diesem Gerät verschlüsselt.");
  if (zustand === "zu") return punkt("ok", t, "Verschlüsselt und im Moment gesperrt.", "schuetzen");
  return anzahl ? punkt("warn", t, "Sie liegen lesbar auf diesem Gerät. Wer an deine Dateien kommt, hat deine Schlüssel.", "schuetzen") : punkt("info", t, "Noch keiner gespeichert.");
};
function geraeteSync(cfg, geschuetzt) {
  const pw = cfg && cfg.pw || "", da = pw || cfg && (cfg.gist_id || cfg.repo || cfg.url);
  if (!da) return punkt("info", "Geräte-Sync", "Nicht eingerichtet. Damit bleiben deine Schlüsselbunde auf allen Geräten gleich.", "sync");
  if (pw && estimateBits(pw) < SCHWACH) return punkt("err", "Geräte-Sync", "Das Sync-Passwort ist leicht zu erraten – damit ließe sich der ganze Tresor öffnen.", "sync");
  if (pw && !geschuetzt) return punkt("warn", "Geräte-Sync", "Eingerichtet, aber das gemerkte Sync-Passwort liegt lesbar auf diesem Gerät.", "schuetzen");
  return punkt("ok", "Geräte-Sync", "Eingerichtet; am Ablageort liegen nur verschlüsselte Daten.");
}

/** Alle Prüfpunkte. kr: der Schlüsselbund, mit dem gerade verschlüsselt wird; tresor: {zustand, fehler}; sync: Einstellungen;
 *  updates: „auto“ | „hinweis“ | „aus“ | „seite“ (Web-App: lädt immer die neueste Fassung); unterschrieben: schon einmal eine gültige
 *  Unterschrift gesehen (erst danach besteht das Update darauf); bausteine: rechnet der Rechenkern (WebAssembly)? */
export function punkte({ kr, stage, anzahl, tresor, sync, updates, unterschrieben = false, bausteine = true, T = s => s }) {
  const upd = updates === "aus" ? punkt("warn", "Updates", "Ausgeschaltet. Sicherheits-Verbesserungen kommen so nicht bei dir an.", "updates")
    : updates === "seite" ? punkt("ok", "Updates", "Der Browser lädt immer die neueste Fassung.")
    : updates === "hinweis" ? punkt("ok", "Updates", "Tropfen sagt Bescheid; eingespielt wird erst, wenn du es willst.")
    : unterschrieben ? punkt("ok", "Updates", "Kommen von selbst, aber nur mit der echten Tropfen-Unterschrift.")
    : punkt("warn", "Updates", "Kommen von selbst, geprüft mit der Prüfsumme von GitHub. Sobald Tropfen die erste unterschriebene Fassung gesehen hat, zählt nur noch die Unterschrift.");
  const V = "Verschlüsselungs-Bausteine", kern = !bausteine ? punkt("err", V, "Der Rechenkern startet hier nicht (WebAssembly fehlt oder ist gesperrt) – so lässt sich nichts verschlüsseln.")
    : !HAS_KEM ? punkt("warn", V, "Alles da – nur der quantensichere Teil des Schlüsseltauschs (ML-KEM) fehlt auf diesem Gerät.")
    : punkt("ok", V, "Alles da, auch der quantensichere Schlüsseltausch für die Direktverbindung.");
  return [schluessel(kr, T), stufe(stage), gespeicherte(tresor.zustand, tresor.fehler, anzahl), geraeteSync(sync, tresor.zustand !== "aus"), upd, kern].map(p => ({ ...p, titel: T(p.titel), text: T(p.text) }));
}
/** [Stufe, Satz] über alle Punkte */
export function fazit(liste, T = s => s) {
  const n = s => liste.filter(p => p.stufe === s).length, schlimm = n("err"), offen = n("warn");
  if (schlimm) return ["err", schlimm === 1 ? T("Wichtig: ein Punkt ist noch unsicher.") : T(`Wichtig: ${schlimm} Punkte sind noch unsicher.`)];
  if (offen) return ["warn", offen === 1 ? T("Fast alles sicher – ein Punkt lässt sich noch verbessern.") : T(`Fast alles sicher – ${offen} Punkte lassen sich noch verbessern.`)];
  return ["ok", T("Alles in Ordnung.")];
}
const URTEIL = { ok: "gut", warn: "verbessern", err: "unsicher", info: "–" };       // Wörter statt Zeichen – auch ohne Farbe verständlich
/** Fertige Ansicht: h vom Aufrufer, taten: {Name der Tat: [Aufschrift, Funktion]} */
export function sicherheitView({ h, T, taten, ...angaben }) {
  const liste = punkte({ ...angaben, T }), [st, satz] = fazit(liste, T), roh = s => document.createTextNode(s);
  return h("div", { class: "trpf-sicher" }, h("div", { class: "trpf-fazit s-" + st }, roh(satz)),
    liste.map(p => h("div", { class: "trpf-pruef" }, h("b", { class: "s-" + p.stufe }, URTEIL[p.stufe]), h("b", {}, roh(p.titel)), h("span", {}, roh(p.text)),
      p.tat && taten[p.tat] ? h("button", { onclick: taten[p.tat][1] }, taten[p.tat][0]) : null)));
}
export const SICHER_CSS = `
.trpf-sicher{display:flex;flex-direction:column;gap:6px}.trpf-fazit{font-weight:700;margin-bottom:4px}
.trpf-pruef{display:grid;grid-template-columns:82px minmax(120px,190px) 1fr auto;gap:4px 8px;align-items:center}
.trpf-pruef button{justify-self:end}
@media (max-width:640px){.trpf-pruef{grid-template-columns:82px 1fr;margin-bottom:6px}.trpf-pruef span,.trpf-pruef button{grid-column:2;justify-self:start}}
.s-ok{color:var(--ok,#3fb950)}.s-warn{color:var(--warn,#d9a400)}.s-err{color:var(--bad,#e5484d)}.s-info{opacity:.7}
`;
