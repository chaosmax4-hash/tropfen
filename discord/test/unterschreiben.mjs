// Für die Prüfungen der Updates: ein frisch gewürfelter Schlüssel, Listen damit unterschreiben (wie android/selbst-bauen/Unterschreiben.java)
// und ein Plugin, das statt des echten diesen Schlüssel kennt.
import crypto from "crypto"; import fs from "fs";
import { N } from "../src/unterschrift.js";
const { privateKey, publicKey } = crypto.generateKeyPairSync("rsa", { modulusLength: 3072 });
export const n = Buffer.from(publicKey.export({ format: "jwk" }).n, "base64url").toString("hex").padStart(768, "0");
export function unterschreiben(version, dateien, stand = 2026122214) {
  const zeilen = Object.entries(dateien).map(([name, b]) => `# Stand ${stand}  ${name}\n${crypto.createHash("sha256").update(b).digest("hex")}  ${name}\n`).join("");
  const text = `# Tropfen-Unterschrift v1\n# Version ${version}\n# Commit ${"0".repeat(40)}\n${zeilen}`;
  return new TextEncoder().encode(`${text}# Unterschrift RSA-3072 SHA-256\n${crypto.sign("sha256", Buffer.from(text), privateKey).toString("base64")}\n`);
}
export function mitTestSchluessel(datei) {
  let t = fs.readFileSync(datei, "utf8");
  for (let i = 0; i < 768; i += 128) { const alt = N.slice(i, i + 128); if (t.split(alt).length !== 2) throw new Error("Schlüssel nicht gefunden: " + datei); t = t.replace(alt, n.slice(i, i + 128)); }
  return Buffer.from(t);
}
