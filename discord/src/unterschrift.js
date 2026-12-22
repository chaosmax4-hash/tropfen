// (3.9.7) Unterschrift der Auto-Updates (Groks Prüfung: „Updates sind nicht unterschrieben“) – gleiche Regeln und gleiche
// Datei wie tropfen/data/unterschrift.py: UNTERSCHRIFT.txt im Release = Liste der Pakete mit Stand und SHA-256, darunter eine
// RSA-Unterschrift (3072 Bit, PKCS#1 v1.5, SHA-256) mit dem Tropfen-Schlüssel, der nur auf dem PC des Autors liegt.
export const NAME = "UNTERSCHRIFT.txt";
const HOECHSTENS = 64 << 10, TRENNER = "\n# Unterschrift ";
// öffentlicher Schlüssel aus dem Zertifikat der Android-App (SHA-256 881d50ad…5d0d9c), e = 65537
export const N = "927bc69843f890251c32fc1640297b1498ba6eb860e956a3ac73b97baf11b83c33ac8e26014fb3a73e95063be0d88261bb68f1e25655236bbe8c3c6acc8b6f46" +
  "aa5c65aa68dc9a2c96fcbed498ee4b432d0f2bc534989aee748af5f14b643332a46a5c6565d1d6eca3705cdfb1fbc106da27ddc8d2519b64a9b5449b66f0d292" +
  "9b720b3dfe3d28a9ed9a8f181b15e83b1c550c9e11212ea03c8fcd3c7bdb5a2294521ab458b45167d1f73a5aebcdf1e55cc2f8146efbde029bbe9cc06ff24436" +
  "edf89bcf38b252a7f954f5345605433806b73a04c79b9b6a0880eef0038e64008aa00f68eee1114f6b498fe97b8eed41211a244ce8a38dfdc1d9ebaca8894b1f" +
  "8fb5c033f345475ff6b1a55d03e622fdf4f496863f480395eaf57dd09e1761ce4d6449183360f460267c05a13cd56559942aaef739bdc6731391bb25712a454e" +
  "ffd8ce63dc111a724cb9de652f37f681618baca4ed6a651dbbbaa940bb12dc964f725d45f21605fd987b377d0f40ce0eacb0b21e90ea4e57b39010b66b792773";

const b64 = bytes => { let s = ""; for (const b of bytes) s += String.fromCharCode(b); return btoa(s); };
const nein = text => Object.assign(new Error(text), { unterschriftFalsch: true });
const hexBytes = h => Uint8Array.from(h.match(/../g), x => parseInt(x, 16));

/** Unterschrift prüfen und die Liste lesen → Map Name → [sha256, Stand]; wirft, wenn irgendetwas nicht stimmt – auch wenn
    die Liste zu einer anderen Versionsnummer gehört (sonst ließe sich eine alte neu ausgeben). */
export async function unterschriftLesen(daten, version, n = N) {
  if (daten.length > HOECHSTENS) throw nein("Unterschrift ist zu groß");
  // ein Zeichen je Byte (Latin-1), damit die Stellen im Text genau die Stellen der Bytes sind
  let roh = ""; for (let i = 0; i < daten.length; i += 8192) roh += String.fromCharCode(...daten.subarray(i, i + 8192));
  const p = roh.indexOf(TRENNER), zeilen = p < 0 ? [] : roh.slice(p + TRENNER.length).split("\n");
  let sig = null;
  const kurz = z => z.replace(/^[ \t\r\v\f]+|[ \t\r\v\f]+$/g, "");
  if (zeilen.length >= 2 && !zeilen.slice(2).some(kurz) && /^[A-Za-z0-9+/]+={0,2}$/.test(kurz(zeilen[1]))) { try { sig = Uint8Array.from(atob(kurz(zeilen[1])), c => c.charCodeAt(0)); } catch { /* unlesbar */ } }
  if (!sig) throw nein("Unterschrift ist unlesbar");
  const jwk = { kty: "RSA", alg: "RS256", ext: true, e: "AQAB", n: b64(hexBytes(n)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "") };
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  if (!(await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, sig, daten.slice(0, p + 1)))) throw nein("Unterschrift stimmt nicht – nicht übernommen");
  const text = new TextDecoder().decode(daten.subarray(0, p)).split("\n");
  if (text[0] !== "# Tropfen-Unterschrift v1" || text[1] !== `# Version ${version}`) throw nein("Unterschrift gehört zu einer anderen Version");
  const stand = new Map(), liste = new Map();
  for (const z of text.slice(2)) {
    let m = /^# Stand (\d{10}) {2}([\w.()-]{1,120})$/.exec(z); if (m) { stand.set(m[2], +m[1]); continue; }
    m = /^([0-9a-f]{64}) {2}([\w.()-]{1,120})$/.exec(z); if (m) liste.set(m[2], m[1]);
  }
  for (const [name, h] of liste) liste.set(name, [h, stand.get(name) || 0]);
  return liste;
}
