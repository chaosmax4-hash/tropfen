// (3.9.6) Einstieg für discord.com (Seiten-Welt): Tropfen startet automatisch, sobald Discord geladen ist.
import { boot } from "../src/webdiscord.js";
boot().catch(e => console.error("[Tropfen]", e));
