// Kleine Helfer für Browser und Discord
/** Datei ganz lesen. Browser und Discord brauchen sie dafür im Arbeitsspeicher (die Tropfen-App liest in Stücken) */
export async function dateiLesen(f) {
  try { return new Uint8Array(await f.arrayBuffer()); }
  catch { throw new Error(f.size > 1 << 28 ? ZU_GROSS : "Die Datei lässt sich nicht lesen."); }
}
export const ZU_GROSS = "Dafür reicht der Arbeitsspeicher hier nicht. Nimm für so große Dateien die Tropfen-App am PC oder auf dem Handy.";

/** Kopieren – true nur, wenn es wirklich geklappt hat; sonst wird der Text im Feld markiert (Strg+C) */
export async function kopieren(text, feld) {
  try { await navigator.clipboard.writeText(text); return true; } catch { feld.select(); return false; }
}

/** Dateityp nach der Endung – nur Harmloses: HTML zum Beispiel gibt es hier absichtlich nicht (es bekäme, in einem Tab geöffnet, die Rechte dieser Seite) */
const MIME = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", gif: "image/gif", webp: "image/webp", avif: "image/avif", bmp: "image/bmp", svg: "image/svg+xml",
  mp4: "video/mp4", webm: "video/webm", mov: "video/quicktime", mkv: "video/x-matroska", mp3: "audio/mpeg", ogg: "audio/ogg", opus: "audio/ogg", wav: "audio/wav", m4a: "audio/mp4", flac: "audio/flac",
  txt: "text/plain", md: "text/plain", csv: "text/plain", log: "text/plain", json: "text/plain", pdf: "application/pdf" };
export const mimeOf = name => MIME[(name.split(".").pop() || "").toLowerCase()] || "application/octet-stream";
/** Adresse für die Vorschau. SVG kann Skripte enthalten: als data:-Adresse laufen sie nie mit den Rechten dieser Seite, auch nicht in einem neuen Tab */
export function vorschau(data, typ) {
  if (typ !== "image/svg+xml") return URL.createObjectURL(new Blob([data], { type: typ }));
  let s = ""; for (let i = 0; i < data.length; i += 8192) s += String.fromCharCode(...data.subarray(i, i + 8192));
  return "data:image/svg+xml;base64," + btoa(s);
}
