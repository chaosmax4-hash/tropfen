/*
 * Tropfen für Vencord – Text und Dateien mit Tropfen S1/S2/S3 ver- und entschlüsseln (kompatibel zur Tropfen-App 3.9).
 * Bedienung: Schloss in der Chat-Leiste (Klick an/aus, Rechtsklick: Schlüsselbunde & Einstellungen).
 */
import * as DataStore from "@api/DataStore";
import definePlugin from "@utils/types";
import { findByProps, findByPropsLazy } from "@webpack";
import { NavigationRouter, React } from "@webpack/common";

// @ts-ignore – fertig gebautes Tropfen-Modul (build.mjs)
import { createTropfen, genericPatch, nativOrdner, uploadVia } from "./tropfen.js";

const MessageStore = findByPropsLazy("getMessage", "getMessages");
const ChannelStore = findByPropsLazy("getChannel", "getDMFromUserId");
const SelectedChannelStore = findByPropsLazy("getChannelId", "getVoiceChannelId");
const UserStore = findByPropsLazy("getCurrentUser", "getUser");
const GuildStore = findByPropsLazy("getGuild", "getGuildCount");
const UploadHandler = findByPropsLazy("promptToUpload");
const AudioActions = findByPropsLazy("setInputDevice", "setEchoCancellation");
const MediaEngineStore = findByPropsLazy("getInputDevices", "getOutputDevices");

let t: any = null;

function native(): any {
    try { return (VencordNative as any).pluginHelpers?.Tropfen ?? null; } catch { return null; }
}

export default definePlugin({
    name: "Tropfen",
    description: "Tropfen-Verschlüsselung (S1/S2/S3, Dateien .trpf, Personen-Schlüsselbunde) – Schloss in der Chat-Leiste, Rechtsklick für Einstellungen.",
    authors: [{ name: "Tropfen", id: 0n }],
    // Einstellungen > Vencord > Plugins > Tropfen (Zahnrad): dieselbe Oberfläche wie beim Rechtsklick auf das Schloss
    settingsAboutComponent() {
        const ref = React.useRef<HTMLDivElement>(null);
        React.useEffect(() => {
            if (!t || !ref.current) return;
            const el = t.settingsPanel();
            ref.current.append(el);
            return () => el.remove();
        }, []);
        return React.createElement("div", { ref }, t ? null : "Plugin erst aktivieren (Schalter), dann hier wieder öffnen.");
    },
    start() {
        t = createTropfen({
            client: "Vencord",
            load: (k: string) => DataStore.get("Tropfen_" + k),
            save: (k: string, v: any) => DataStore.set("Tropfen_" + k, v),
            messageActions: () => findByProps("sendMessage", "editMessage"),
            uploadActions: () => null,
            messageStore: () => MessageStore,
            channelStore: () => ChannelStore,
            selectedChannelId: () => SelectedChannelStore.getChannelId(),
            currentUserId: () => UserStore.getCurrentUser()?.id,
            userStore: () => UserStore,
            audioActions: () => AudioActions,
            mediaEngineStore: () => MediaEngineStore,
            patch: genericPatch,
            async fetchBytes(url: string) {
                try { const r = await fetch(url); if (r.ok) return new Uint8Array(await r.arrayBuffer()); } catch { }
                const n = native();
                if (!n) throw new Error("Download blockiert (CORS) und kein native-Teil");
                return new Uint8Array(await n.fetchBytes(url));
            },
            async http(method: string, url: string, headers: Record<string, string> = {}, body?: Uint8Array) {
                const n = native();
                if (!n?.syncHttp) throw new Error("Geräte-Sync braucht den native-Teil – VENCORD_INSTALLIEREN.bat nochmal ausführen.");
                const r = await n.syncHttp(method, url, headers, body ?? null);
                return { status: r.status, headers: r.headers, body: new Uint8Array(r.body) };
            },
            ordner: native()?.ordnerWaehlen ? nativOrdner(native()) : null,
            navigate: (path: string) => { NavigationRouter.transitionTo(path); },
            upload: (files: File[], cid: string) => uploadVia(UploadHandler, ChannelStore, files, cid),
            boost: (cid: string) => GuildStore.getGuild(ChannelStore.getChannel(cid)?.guild_id)?.premiumTier || 0,
        });
        t.start().catch((e: any) => console.error("[Tropfen]", e));
    },
    stop() {
        t?.stop();
        t = null;
    },
});
