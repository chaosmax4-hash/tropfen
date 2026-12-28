// Einmal-QR (34) – gemeinsame Oberfläche für Plugin und Web-App: QR zeigen (mit Ablauf-Uhr) und QR-Link übernehmen.
import { encode, toCanvas } from "./qr.js";
import { newCode, looksLike } from "./qrbund.js";
import { TOKEN_HINWEIS, TOKEN_SEITE } from "./koppeln.js";

const MIN = [[5, "5 Minuten"], [15, "15 Minuten"], [60, "1 Stunde"]];

/** Bereich „QR zeigen“ für Schlüsselbund kr – oder (3.9.7) zum Koppeln: kr = {koppeln: () => Paket}. ctx: {h, T, engine, onError} */
export function qrShow(ctx, kr) {
  const { h, T, engine } = ctx;
  const min = h("select", {}, MIN.map(([v, l]) => h("option", { value: v, selected: v === 15 }, l)));
  const pic = h("div", { class: "trpf-qr", style: "text-align:center;margin:8px 0" }), info = h("div", { class: "trpf-qrinfo", style: "text-align:center;font:14px monospace;margin:4px 0" });
  let timer = 0, exp = 0, code = "", link = "";
  const kopier = h("button", { hidden: true, onclick: async () => { try { await navigator.clipboard.writeText(link); info.textContent = T("QR-Link kopiert. Den Code schickst du besser auf einem anderen Weg."); } catch (e) { info.textContent = e.message; } } }, "Link kopieren");
  const tick = () => {
    const left = Math.floor(exp - Date.now() / 1000);
    if (left <= 0) { pic.replaceChildren(); kopier.hidden = true; info.textContent = T("Abgelaufen – bei Bedarf einen neuen QR zeigen."); clearInterval(timer); return; }
    info.textContent = (code ? T("Code: ") + code + "   " : "") + T("noch {0}:{1}").replace("{0}", Math.floor(left / 60)).replace("{1}", String(left % 60).padStart(2, "0"));
  };
  const make = async () => {
    try {
      code = newCode();                       // (3.9.7, Grok A8) immer mit Code – ohne stand der Schlüsselbund lesbar im QR
      const r = kr.koppeln ? await engine.call("qrKoppeln", kr.koppeln(), +min.value, code) : await engine.call("qrMake", kr, +min.value, code);
      const c = toCanvas(encode(r.text), 5, 4); c.style.cssText = "max-width:100%;image-rendering:pixelated;background:#fff";
      c.dataset.qr = r.text; pic.replaceChildren(c); exp = r.exp; link = r.text; kopier.hidden = false;
      clearInterval(timer); timer = setInterval(() => { if (!pic.isConnected) return clearInterval(timer); tick(); }, 1000); tick();
    } catch (e) { ctx.onError ? ctx.onError(e) : info.textContent = e.message; }
  };
  const github = kr.koppeln && ["gist", "repo"].includes(kr.koppeln().ziele.art);
  return h("div", {},
    h("div", { class: "trpf-note note" }, kr.koppeln ? "Das andere Gerät scannt den QR-Code mit der Kamera (es öffnet sich Tropfen im Browser) oder du fügst den Link dort in Tropfen ein. Es übernimmt Ablageort, Token und Sync-Passwort und gleicht sofort ab."
      : "Das andere Gerät scannt den Code mit der Kamera – es öffnet sich Tropfen im Browser – oder du fügst den Link dort in Tropfen ein. Jedes Gerät nimmt ihn nur einmal an."),
    h("label", {}, "Gültig:", min), h("div", { class: "trpf-note note" }, "Zum QR gehört ein Code mit 12 Zeichen. Sag ihn der anderen Person am besten am Telefon oder persönlich."),
    h("div", { class: "row trpf-row" }, h("button", { class: "pri", onclick: make }, "QR zeigen"), kopier), pic, info,
    github ? h("div", { class: "trpf-note note" }, TOKEN_HINWEIS, " ", h("a", { href: TOKEN_SEITE, target: "_blank", rel: "noopener noreferrer" }, "GitHub-Token erneuern…")) : null);
}

/** QR-Link übernehmen. ctx: {engine, used: string[], saveUsed(list), addKeyring(k), offen(), koppeln(paket)} ; codeEl: Eingabefeld (wird bei
    Bedarf gezeigt). Rückgabe: {ok, k}, {gekoppelt: Ergebnis}, {needCode: true} oder {warn, k, nehmen()} – Fehler werfen. Bei warn ist der QR noch
    nicht verbraucht: erst nehmen() (nach dem „Ja“) vermerkt ihn und übernimmt den Schlüsselbund. */
export async function qrTake(ctx, text, codeEl, name = "") {
  if (ctx.offen) await ctx.offen();                  // (3.9.7) gesperrte Schlüsselbunde: erst entsperren – sonst wäre der QR verbraucht und weg
  const head = await ctx.engine.call("qrPeek", text);
  if (head.needsCode && !(codeEl && codeEl.value.trim())) { if (codeEl) { codeEl.style.display = ""; codeEl.focus(); } return { needCode: true }; }
  const r = await ctx.engine.call("qrOpen", text, codeEl ? codeEl.value : "", ctx.used, name);
  if (r.koppeln && !ctx.koppeln) throw new Error("Dieser QR verbindet ein Gerät mit dem Geräte-Sync – das geht hier nicht.");
  const vermerken = async () => { ctx.used.push(r.id); while (ctx.used.length > 500) ctx.used.shift(); await ctx.saveUsed(ctx.used); };   // (Grok C-22) wie Python: erst vermerken, dann übernehmen
  if (r.koppeln) { await vermerken(); return { gekoppelt: await ctx.koppeln(r.koppeln) }; }
  if (!r.k.name) r.k.name = name || "Einmal-QR";
  const nehmen = async () => { await vermerken(); return ctx.addKeyring(r.k); };
  if (r.k.warn) return { warn: r.k.warn, k: r.k, nehmen };  // (Grok C-30) verändert/beschädigt: erst nach Bestätigung
  return { ok: true, k: await nehmen() };
}
export { looksLike };
