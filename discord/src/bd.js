// BetterDiscord-Einstieg
import { createTropfen, uploadVia } from "./plugin.js";
import { pfadOrdner } from "./syncordner.js";

const W = () => BdApi.Webpack;
function byKeys(...keys) {
  const w = W();
  try { if (w.getByKeys) return w.getByKeys(...keys); } catch {}
  try { return w.getModule((w.Filters.byKeys || w.Filters.byProps)(...keys)); } catch { return null; }
}
function store(name) { try { return W().getStore(name); } catch { return null; } }

export default class Tropfen {
  start() {
    const host = {
      client: "BetterDiscord",
      load: async k => BdApi.Data.load("Tropfen", k),
      save: async (k, v) => BdApi.Data.save("Tropfen", k, v),
      messageActions: () => byKeys("sendMessage", "editMessage"),
      uploadActions: () => byKeys("uploadFiles", "cancel") || null,
      messageStore: () => store("MessageStore"),
      channelStore: () => store("ChannelStore"),
      selectedChannelId: () => store("SelectedChannelStore")?.getChannelId(),
      currentUserId: () => store("UserStore")?.getCurrentUser()?.id,
      userStore: () => store("UserStore"),
      audioActions: () => byKeys("setInputDevice", "setEchoCancellation"),
      mediaEngineStore: () => store("MediaEngineStore"),
      patch: (obj, name, wrapper) => BdApi.Patcher.instead("Tropfen", obj, name, (self, args, orig) => wrapper((...a) => orig.apply(self, a), args)),
      async fetchBytes(url) {
        try { const r = await fetch(url); if (r.ok) return new Uint8Array(await r.arrayBuffer()); } catch {}
        const r = await BdApi.Net.fetch(url);
        if (!r.ok) throw new Error(`Download fehlgeschlagen (${r.status})`);
        return new Uint8Array(await r.arrayBuffer());
      },
      async http(method, url, headers = {}, body) {
        const r = await BdApi.Net.fetch(url, { method, headers, body });
        const hd = {}; try { r.headers.forEach((v, k) => { hd[k.toLowerCase()] = v; }); } catch {}
        return { status: r.status, headers: hd, body: new Uint8Array(await r.arrayBuffer()) };
      },
      ordner: (() => { try { return pfadOrdner(require("fs"), require("path"), async () => { const r = await BdApi.UI.openDialog({ mode: "open", openDirectory: true, openFile: false, promptToCreate: true }); return r && !r.canceled && (r.filePath || (r.filePaths || [])[0]) || ""; }); } catch { return null; } })(),
      navigate: path => { const r = byKeys("transitionTo", "replaceWith"); if (!r) return false; r.transitionTo(path); },
      locale: () => store("LocaleStore")?.locale,
      upload: (files, cid) => uploadVia(byKeys("promptToUpload"), store("ChannelStore"), files, cid),
      boost: cid => store("GuildStore")?.getGuild(store("ChannelStore")?.getChannel(cid)?.guild_id)?.premiumTier || 0,
      // (3.9.4) Selbst-Update: neue, geprüfte Plugin-Datei an ihren Platz schreiben – BetterDiscord lädt sie neu
      async writeSelf(bytes) {
        const fs = require("fs"), path = require("path");
        const p = BdApi.Plugins.get ? BdApi.Plugins.get("Tropfen") : null;
        const file = path.join(BdApi.Plugins.folder, (p && p.filename) || "Tropfen.plugin.js");
        fs.writeFileSync(file + ".neu", bytes);
        fs.renameSync(file + ".neu", file);
      },
    };
    this.t = createTropfen(host);
    this.t.start().catch(e => { console.error("[Tropfen]", e); BdApi.UI?.showToast?.("Tropfen: " + e.message, { type: "error" }); });
  }
  stop() { try { this.t && this.t.stop(); } finally { BdApi.Patcher.unpatchAll("Tropfen"); this.t = null; } }
  getSettingsPanel() { return this.t ? this.t.settingsPanel() : document.createTextNode("Plugin erst aktivieren."); }
}
