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
