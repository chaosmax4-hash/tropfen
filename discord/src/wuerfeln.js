// Schlüssel würfeln – überall gleich (Plugin, Web-App, Erweiterung), wie tropfen/core/keys.py generate_secret: Gruppen zu 5 Zeichen
// ohne verwechselbare Zeichen, aus dem Zufall des Betriebssystems und ohne Schlagseite (Werte über dem letzten vollen Vielfachen fallen weg).
export const GEN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
export function wuerfel(max) {
  const r = new Uint32Array(1), grenze = Math.floor(2 ** 32 / max) * max;
  do crypto.getRandomValues(r); while (r[0] >= grenze);
  return r[0] % max;
}
export const genSecret = gruppen => Array.from({ length: gruppen }, () => Array.from({ length: 5 }, () => GEN_ALPHABET[wuerfel(GEN_ALPHABET.length)]).join("")).join("-");
/** Felder eines Schlüsselbunds: [Feld, Name, Gruppen beim Würfeln] */
export const FELDER = [["s1_master", "Master S1", 6], ["s2_master", "Master S2", 6], ["s3_master", "Master S3", 9], ["s3_zusatzschluessel", "Zusatzschlüssel", 9]];
/** Merkschlüssel (core.js Merkzeichen): 16 Zufallsbytes, an denen beide Seiten ihre Nachrichten sofort erkennen */
export const merkNeu = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), x => x.toString(16).padStart(2, "0")).join("");
/** Vier neue Schlüssel und der Merkschlüssel dazu */
export const neueSchluessel = () => ({ ...Object.fromEntries(FELDER.map(([f, , g]) => [f, genSecret(g)])), merk: merkNeu() });
