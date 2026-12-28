/* Tropfen: Anhänge vom Discord-CDN laden, wenn der Browser-Teil (CORS) es nicht darf. Nur Discord-Adressen. */
import { BrowserWindow, dialog, IpcMainInvokeEvent } from "electron";
import { readdir, readFile, rename, unlink, writeFile } from "fs/promises";
import { join } from "path";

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

/* Tropfen Geräte-Sync: verschlüsselten Tresor bei GitHub (Gist/Repository) oder einem eigenen Server lesen/schreiben.
   Nur GET/PUT/PATCH/POST, nur http(s), höchstens 8 MiB – der Inhalt ist immer verschlüsselt. */
export async function syncHttp(_: IpcMainInvokeEvent, method: string, url: string, headers: Record<string, string>, body: Uint8Array | null) {
    const u = new URL(url);
    if (!/^https?:$/.test(u.protocol)) throw new Error("Nur http(s)");
    if (!["GET", "PUT", "PATCH", "POST"].includes(method)) throw new Error("Methode nicht erlaubt");
    if (body && body.length > 8 * 1024 * 1024) throw new Error("zu groß");
    const r = await fetch(u.toString(), { method, headers: { "User-Agent": "Tropfen-Sync", ...headers }, body: body ?? undefined });
    const buf = new Uint8Array(await r.arrayBuffer());
    if (buf.length > 8 * 1024 * 1024) throw new Error("Antwort zu groß");
    const h: Record<string, string> = {};
    r.headers.forEach((v, k) => { h[k.toLowerCase()] = v; });
    return { status: r.status, headers: h, body: buf };
}

/* Tropfen Geräte-Sync über einen Ordner, den ein Cloud-Programm abgleicht: nur Dateien „tropfen-sync….trps“ (immer verschlüsselt), höchstens 8 MiB,
   in dem Ordner, den der Benutzer selbst ausgesucht hat. */
const SYNC_NAME = /^tropfen-sync[^/\\:]*\.trps$/i;
function syncPfad(ordner: string, name: string) {
    if (!SYNC_NAME.test(name)) throw new Error("Name nicht erlaubt");
    return join(ordner, name);
}
export async function ordnerWaehlen(e: IpcMainInvokeEvent): Promise<string> {
    const w = BrowserWindow.fromWebContents(e.sender), o = { properties: ["openDirectory", "createDirectory"] as ("openDirectory" | "createDirectory")[] };
    const r = w ? await dialog.showOpenDialog(w, o) : await dialog.showOpenDialog(o);
    return r.canceled ? "" : r.filePaths[0] ?? "";
}
export async function ordnerNamen(_: IpcMainInvokeEvent, ordner: string): Promise<string[]> {
    return (await readdir(ordner)).filter(n => SYNC_NAME.test(n));
}
export async function ordnerLesen(_: IpcMainInvokeEvent, ordner: string, name: string): Promise<Uint8Array> {
    return new Uint8Array(await readFile(syncPfad(ordner, name)));
}
export async function ordnerSchreiben(_: IpcMainInvokeEvent, ordner: string, name: string, daten: Uint8Array): Promise<void> {
    if (daten.length > 8 * 1024 * 1024) throw new Error("zu groß");
    const p = syncPfad(ordner, name);
    await writeFile(p + ".neu", daten); await rename(p + ".neu", p);
}
export async function ordnerWeg(_: IpcMainInvokeEvent, ordner: string, name: string): Promise<void> {
    await unlink(syncPfad(ordner, name));
}
