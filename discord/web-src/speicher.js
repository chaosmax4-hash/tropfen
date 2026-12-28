// (3.9.7) „Fremdes Gerät: nichts speichern“ in der Web-App – das Gegenstück zum Reisemodus der PC-App (tropfen/data/reise.py). Dann liegt alles, was Tropfen sich
// sonst in diesem Browser merkt, nur im Arbeitsspeicher dieses Tabs: Neu laden oder schließen, und es ist weg. Was der Browser schon von früher hat, bleibt
// unberührt und unsichtbar. Nur der Schalter selbst steht in sessionStorage; er überlebt das Neuladen, aber nicht das Schließen des Tabs.
const SCHALTER = "tropfen.nichts_speichern";
export const FLUECHTIG = (() => { try { return sessionStorage.getItem(SCHALTER) === "1"; } catch { return false; } })();
const kopf = new Map();
/** Wie localStorage, soweit Tropfen es braucht */
export const fach = FLUECHTIG ? { getItem: k => (kopf.has(k) ? kopf.get(k) : null), setItem: (k, v) => { kopf.set(k, String(v)); } } : { getItem: k => localStorage.getItem(k), setItem: (k, v) => localStorage.setItem(k, v) };
export function umschalten(an) { if (an) sessionStorage.setItem(SCHALTER, "1"); else sessionStorage.removeItem(SCHALTER); location.reload(); }
