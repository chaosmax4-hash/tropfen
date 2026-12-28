// (3.9.7) Notfallkarten zum Ausdrucken und Wiedereinlesen in Discord-Plugin, Web-App und Erweiterung – dieselbe Seite wie in der App
// (tropfen/app/notfallkarte.py): Wiederherstellungsschlüssel und Schlüsselbund-Teile als QR-Codes auf Papier. Zum Zurückholen genügt ein Foto.
import { encode } from "./qr.js";
import { HILFE_VERSION as VERSION } from "./hilfe_text.js";

const JE_CODE = 750, MARKE = /^Tropfen (\d{1,2})\/(\d{1,2}) ([0-9a-f]{8})\n/, lang = s => new TextEncoder().encode(s).length;      // Byte je Code: Version 21 – auch aus der Hand gut zu fotografieren
function crc32(s) { let c = -1; for (const b of new TextEncoder().encode(s)) { c ^= b; for (let i = 0; i < 8; i++) c = (c >>> 1) ^ (c & 1 ? 0xEDB88320 : 0); } return ((c ^ -1) >>> 0).toString(16).padStart(8, "0"); }
/** Zeilen auf möglichst wenige Codes verteilen (nie mitten in einer Zeile) -> Inhalte der Codes */
export function codes(zeilen) {
  const teile = [[]];
  for (const z of zeilen) { if (teile[teile.length - 1].length && lang([...teile[teile.length - 1], z].join("\n")) > JE_CODE) teile.push([]); teile[teile.length - 1].push(z); }
  const kennung = crc32(zeilen.join("\n"));                 // welche Codes zu derselben Karte gehören
  return teile.map((t, i) => `Tropfen ${i + 1}/${teile.length} ${kennung}\n` + t.join("\n"));
}
/** Gelesene Codes (auch von mehreren Karten) wieder zu Text machen: [Text, was fehlt] */
export function zusammen(texte) {
  const karten = new Map(), aus = [], fehlt = new Set();
  for (const t of texte) { const m = MARKE.exec(t); if (!m) { aus.push(t); continue; } const k = m[3] + "/" + m[2]; if (!karten.has(k)) karten.set(k, new Map()); karten.get(k).set(+m[1], t.slice(m[0].length)); }
  for (const [k, da] of karten) { for (let i = 1; i <= +k.split("/")[1]; i++) if (!da.has(i)) fehlt.add(i); aus.push([...da.keys()].sort((a, b) => a - b).map(i => da.get(i)).join("\n")); }
  return [aus.join("\n\n"), [...fehlt].sort((a, b) => a - b)];
}
function svg(inhalt) {
  const m = encode(new TextEncoder().encode(inhalt)), n = m.length; let weg = "";
  m.forEach((z, y) => { for (let x = 0; x < n;) { if (!z[x]) { x++; continue; } const a = x; while (x < n && z[x]) x++; weg += `M${a} ${y}h${x - a}v1h-${x - a}z`; } });
  return `<svg viewBox="-4 -4 ${n + 8} ${n + 8}" shape-rendering="crispEdges"><path d="${weg}"/></svg>`;
}
const CSS = `@page{size:A4;margin:14mm}*{box-sizing:border-box}body{font:11pt/1.45 "Segoe UI",system-ui,sans-serif;color:#000;background:#fff;margin:0}
.karte{max-width:182mm;margin:0 auto;padding:8mm;border:1.2pt solid #000;break-inside:avoid;break-after:page}.karte:last-of-type{break-after:auto}
h1{font-size:17pt;margin:0 0 1mm}.was{font-size:13pt;font-weight:600;margin:0 0 4mm}.codes{display:flex;gap:6mm;justify-content:center;margin:3mm 0}
.code{width:82mm;text-align:center;font-size:10pt}.code svg{width:100%;display:block}.zeichen{font:8.2pt/1.5 Consolas,"Noto Sans Mono",monospace;white-space:pre-wrap;word-break:break-all;margin:3mm 0;padding:2.5mm;border:.5pt solid #666}
p{margin:0 0 2.5mm}.klein{font-size:9.5pt;color:#333}.feld{border-bottom:.6pt solid #000;display:inline-block;min-width:60mm}`;
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
/** HTML-Seite aus mehreren Karten [{was, zeilen, erklaerung}] */
export function seite(karten, T, fill) {
  const d = new Date(), z = n => String(n).padStart(2, "0"), tag = `${z(d.getDate())}.${z(d.getMonth() + 1)}.${d.getFullYear()}`, titel = T("Tropfen – Notfallkarte");
  return `<!DOCTYPE html>\n<html lang="${esc(T.lang || "de")}"><head><meta charset="utf-8"><title>${esc(titel)}</title><style>${CSS}</style></head><body>` + karten.map(k => {
    const c = codes(k.zeilen);
    return `<section class="karte"><h1>${esc(titel)}</h1><p class="was">${esc(k.was)}</p>${k.erklaerung.map(s => `<p>${esc(s)}</p>`).join("")}<div class="codes">`
      + c.map((x, i) => `<div class="code">${svg(x)}${c.length > 1 ? esc(fill("QR-Code {0} von {1}", i + 1, c.length)) : ""}</div>`).join("")
      + `</div><p class="klein">${esc(T("Derselbe Inhalt in Zeichen (Leerzeichen und Zeilen zählen nicht):"))}</p><div class="zeichen">${esc(k.zeilen.join("\n"))}</div>`
      + `<p class="klein">${esc(fill("Gedruckt mit Tropfen {0} am {1}.", VERSION, tag))} ${esc(T("Liegt bei:"))} <span class="feld">&nbsp;</span></p></section>`;
  }).join("") + "</body></html>\n";
}
const zeilen = s => { const a = Array.from(s), aus = []; for (let i = 0; i < a.length; i += 64) aus.push(a.slice(i, i + 64).join("")); return aus; };
/** Wiederherstellungsschlüssel (512 Zeichen) der gespeicherten Schlüsselbunde */
export const wiederKarte = (wh, T) => ({ was: T("Wiederherstellungsschlüssel für die gespeicherten Schlüsselbunde"), zeilen: zeilen(wh.replace(/\s+/g, "")), erklaerung: [
  T("Damit öffnest du deine Schlüsselbunde, wenn du das Passwort vergessen hast oder das System neu ist."),
  T("So geht es: die Karte gerade von oben fotografieren oder scannen. In Tropfen beim Entsperren „Aus Foto oder Scan…“ wählen."),
  T("Wer diese Karte hat, braucht kein Passwort mehr. Bewahre sie auf wie Bargeld, am besten an einem anderen Ort als den Rechner.")] });
/** Ein Teil eines aufgeteilten Schlüsselbunds (aufteilen.js) */
export const teilKarte = (code, nr, n, k, kennung, T, fill) => ({ was: fill("Teil {0} von {1} eines Schlüsselbunds", nr, n) + ` (${kennung})`, zeilen: zeilen(code), erklaerung: [
  fill("Das ist ein Teil eines Schlüsselbunds. {0} von {1} Teilen ergeben ihn wieder, einer allein verrät nichts.", k, n),
  T("So geht es: die Karten gerade von oben fotografieren oder scannen. In Tropfen: Seite „Schlüssel“, „Aus Teilen zusammensetzen…“, dann „Aus Foto oder Scan…“.")] });

/** Drucken und Lesen für die jeweilige Oberfläche. tr(): gewählte Übersetzung; direkt: Der Browser druckt selbst; Discord kann das nicht –
 *  dort wird die Seite gespeichert. */
export function kartenWerk({ tr, fill, engine, pick, download, direkt }) {
  return {
    /** -> Satz, der danach dastehen soll */
    drucken(karten) {
      const html = seite(karten, tr(), fill);
      if (!direkt) { download(new TextEncoder().encode(html), "Tropfen-Notfallkarte.html", "text/html;charset=utf-8"); return "Gespeichert. Öffne die Datei im Browser, drucke sie und lösche sie danach wieder: Wer sie hat, hat den Schlüssel."; }
      const f = document.createElement("iframe"); f.style.cssText = "position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;opacity:0"; f.title = "Druck";
      f.onload = () => { const w = f.contentWindow; w.onafterprint = () => setTimeout(() => f.remove(), 500); w.focus(); w.print(); };
      f.srcdoc = html; document.body.append(f); setTimeout(() => f.remove(), 600000);            // höchstens zehn Minuten im Speicher
      return "Hebe die Karte gut auf – am besten nicht beim PC.";
    },
    /** Bilder wählen lassen -> Text aus den QR-Codes, "" = nichts gewählt; Fehler mit einem Satz */
    async lesen() {
      const texte = [];
      for (const f of await pick("image/*", true)) {
        let bild; try { bild = await createImageBitmap(f, { imageOrientation: "from-image" }); } catch { throw new Error("Dieses Bild lässt sich nicht lesen."); }
        const k = Math.min(1, Math.sqrt(3e6 / (bild.width * bild.height))), w = Math.max(1, Math.round(bild.width * k)), h = Math.max(1, Math.round(bild.height * k));
        const c = document.createElement("canvas"); c.width = w; c.height = h; const x = c.getContext("2d", { willReadFrequently: true }); x.imageSmoothingQuality = "high"; x.drawImage(bild, 0, 0, w, h); bild.close();
        texte.push(...await engine.call("qrLesen", new Uint8Array(x.getImageData(0, 0, w, h).data.buffer), w, h)); texte.gewaehlt = true;
      }
      if (!texte.gewaehlt) return "";
      if (!texte.length) throw new Error("Auf dem Bild ist kein QR-Code zu erkennen. Fotografiere die Karte gerade von oben, bei gutem Licht und so nah, dass die Codes fast das ganze Bild füllen – oder scanne sie.");
      const [text, fehlt] = zusammen(texte);
      if (fehlt.length) throw new Error(fill("Es fehlt noch QR-Code {0}. Wähle alle Bilder der Karte auf einmal aus.", fehlt.join(", ")));
      return text;
    },
  };
}
