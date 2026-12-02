/* Tropfen: Anhänge vom Discord-CDN laden, wenn der Browser-Teil (CORS) es nicht darf. Nur Discord-Adressen. */
import { IpcMainInvokeEvent } from "electron";

export async function fetchBytes(_: IpcMainInvokeEvent, url: string): Promise<Uint8Array> {
    const u = new URL(url);
    if (u.protocol !== "https:" || !/^(cdn\.discordapp\.com|media\.discordapp\.net)$/.test(u.hostname))
        throw new Error("Nur Anhänge von Discord");
    const r = await fetch(u.toString());
    if (!r.ok) throw new Error("HTTP " + r.status);
    const buf = new Uint8Array(await r.arrayBuffer());
    if (buf.length > 600 * 1024 * 1024) throw new Error("zu groß");
    return buf;
}
