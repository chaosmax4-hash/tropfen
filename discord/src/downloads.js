// (3.9.7) „Tropfen für deine Geräte“: die Downloads nach System sortiert, das eigene zuerst. Gefragt wird GitHub erst beim Klick; geladen wird immer
// die Datei aus dem neuesten Release. Klappt das nicht, öffnet sich die Seite mit allen Downloads.
export const REPO = "https://github.com/chaosmax4-hash/tropfen", SEITE = REPO + "/releases/latest", WEB = "https://chaosmax4-hash.github.io/tropfen/";
const API = "https://api.github.com/repos/chaosmax4-hash/tropfen/releases/latest", ERLAUBT = REPO + "/releases/download/";

/** Das System dieses Geräts: windows | mac | linux | android | ios | "" */
export function system(nav = navigator) {
  const u = String(nav.userAgent || ""), p = String(nav.userAgentData && nav.userAgentData.platform || nav.platform || "");
  if (/android/i.test(u)) return "android";
  if (/iphone|ipad|ipod/i.test(u) || /mac/i.test(p) && nav.maxTouchPoints > 1) return "ios";
  return /win/i.test(p) || /windows/i.test(u) ? "windows" : /mac/i.test(p) || /macintosh/i.test(u) ? "mac" : /linux|x11/i.test(p + u) ? "linux" : "";
}
/** [Kennung, Name, [[Knopf, Datei]], Satz dazu] */
export const LISTE = [
  ["windows", "Windows 10 und 11", [["Zum Installieren (.msi)", /-windows-x64\.msi$/], ["Zum Mitnehmen (.zip)", /-windows-x64-portable\.zip$/], ["32 Bit, zum Installieren", /-windows-x86\.msi$/], ["32 Bit, zum Mitnehmen", /-windows-x86-portable\.zip$/]],
    "Doppelklick auf die Datei. Fragt Windows nach (SmartScreen): „Weitere Informationen“, dann „Trotzdem ausführen“."],
  ["mac", "macOS 11 oder neuer", [["Apple-Chip (M1 und neuer)", /-macos-arm64\.zip$/], ["Intel", /-macos-x64\.zip$/]],
    "Zip öffnen, Tropfen nach „Programme“ ziehen und starten. Beim ersten Mal lehnt macOS ab: Systemeinstellungen → „Datenschutz & Sicherheit“ → „Trotzdem öffnen“."],
  ["linux", "Linux (64 Bit)", [["AppImage", /-linux-x64\.AppImage$/], ["Debian, Ubuntu, Mint (.deb)", /-linux-x64\.deb$/], ["Archiv (.tar.gz)", /-linux-x64\.tar\.gz$/]],
    "Das AppImage ausführbar machen und starten. Ab Ubuntu 22.04, Debian 12 und Fedora 36."],
  ["android", "Android 7 oder neuer", [["App (.apk)", /-android\.apk$/], ["Sehr alte Handys (32 Bit)", /-android-32bit\.apk$/]],
    "Antippen und die Installation erlauben. Neue Versionen lädt Tropfen selbst. Wer die App „Obtainium“ benutzt: dort einfach die Adresse github.com/chaosmax4-hash/tropfen eintragen."],
  ["ios", "iPhone und iPad", [], "Eine eigene App gibt es nicht. Öffne diese Web-App in Safari, dann „Teilen“ und „Zum Home-Bildschirm“ – sie läuft danach auch ohne Internet."],
  ["discord", "Discord am PC (BetterDiscord, Vencord)", [["Plugin (.zip)", /^TropfenDiscord_[\d_]+\.zip$/]], "Zip auspacken und BD_INSTALLIEREN oder VENCORD_INSTALLIEREN doppelklicken. Im Browser braucht Discord nur die Browser-Erweiterung."],
  ["browser", "Browser-Erweiterung", [["Chrome, Edge, Brave (.zip)", /^Tropfen-Browser-Erweiterung-[\d.]+-chrome-edge\.zip$/], ["Firefox (.zip)", /^Tropfen-Browser-Erweiterung-[\d.]+-firefox\.zip$/]],
    "Zip auspacken. Chrome und Edge: Erweiterungen → „Entwicklermodus“ → „Entpackte Erweiterung laden“. Firefox: about:debugging → „Dieser Firefox“ → „Temporäres Add-on laden“."],
  ["python", "Quelltext für Python", [["Zip", /^Tropfen_[\d_]+\.zip$/]], "Für alle anderen Rechner mit Python 3.9 oder neuer: Tropfen.pyw starten."],
];
/** Adresse der passenden Datei im neuesten Release; wirft, wenn es keine gibt */
export async function adresse(rx, holen = fetch) {
  const r = await holen(API, { headers: { Accept: "application/vnd.github+json" }, credentials: "omit", referrerPolicy: "no-referrer" }); if (!r.ok) throw new Error("HTTP " + r.status);
  const a = ((await r.json()).assets || []).find(x => rx.test(x.name) && String(x.browser_download_url).startsWith(ERLAUBT)); if (!a) throw new Error("fehlt");
  return a.browser_download_url;
}
/** Ansicht. hinweis: Klasse für Erklärungen, laden(url): Datei holen, seite(url): neue Seite öffnen, say(Satz, Fehler?) */
export function downloadsView({ h, hinweis = "note", laden, seite, say, holen }) {
  const hier = system(), liste = LISTE.slice().sort((a, b) => (b[0] === hier) - (a[0] === hier));
  const knopf = ([name, rx], i, erste) => h("button", { class: erste && !i ? "pri" : "", onclick: async () => {
    say("Suche die neueste Version …"); try { const u = await adresse(rx, holen); say("Der Download beginnt."); laden(u); } catch { say("Der direkte Download klappt gerade nicht. Auf der geöffneten Seite stehen alle Dateien.", true); seite(SEITE); }
  } }, name);
  return h("div", { class: "trpf-downloads" }, liste.map(([k, name, dateien, satz]) => h("details", { open: k === hier }, h("summary", {}, name, k === hier ? h("span", { class: hinweis }, " ", "– dieses Gerät") : null),
    h("div", { class: "row trpf-row" }, dateien.map((d, i) => knopf(d, i, k === hier))), h("div", { class: hinweis }, satz))),
    h("p", {}, h("a", { href: SEITE, target: "_blank", rel: "noopener noreferrer" }, "Alle Dateien und Prüfsummen auf GitHub")));
}
export const DOWNLOAD_CSS = ".trpf-downloads details{margin:4px 0}.trpf-downloads summary{cursor:pointer;font-weight:600;padding:4px 0}.trpf-downloads .row{flex-wrap:wrap;gap:6px}";
