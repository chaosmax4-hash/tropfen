// Einmal-QR (34) – gemeinsame Oberfläche für Plugin und Web-App: QR zeigen (mit Ablauf-Uhr) und QR-Link übernehmen.
import { encode, toCanvas } from "./qr.js";
import { newCode, looksLike } from "./qrbund.js";

const MIN = [[5, "5 Minuten"], [15, "15 Minuten"], [60, "1 Stunde"]];

/** Bereich „QR zeigen“ für Schlüsselbund kr. ctx: {h, T, engine, onError} */
export function qrShow(ctx, kr) {
  const { h, T, engine } = ctx;
  const min = h("select", {}, MIN.map(([v, l]) => h("option", { value: v, selected: v === 15 }, l)));
  const pic = h("div", { class: "trpf-qr", style: "text-align:center;margin:8px 0" }), info = h("div", { class: "trpf-qrinfo", style: "text-align:center;font:14px monospace;margin:4px 0" });
  let timer = 0, exp = 0, code = "";
  const tick = () => {
    const left = Math.floor(exp - Date.now() / 1000);
    if (left <= 0) { pic.replaceChildren(); info.textContent = T("Abgelaufen – bei Bedarf einen neuen QR zeigen."); clearInterval(timer); return; }
    info.textContent = (code ? T("Code: ") + code + "   " : "") + T("noch {0}:{1}").replace("{0}", Math.floor(left / 60)).replace("{1}", String(left % 60).padStart(2, "0"));
  };
  const make = async () => {
    try {
      code = newCode();                       // (3.9.7, Grok A8) immer mit Code – ohne stand der Schlüsselbund lesbar im QR
      const r = await engine.call("qrMake", kr, +min.value, code);
      const c = toCanvas(encode(r.text), 5, 4); c.style.cssText = "max-width:100%;image-rendering:pixelated;background:#fff";
      c.dataset.qr = r.text; pic.replaceChildren(c); exp = r.exp;
      clearInterval(timer); timer = setInterval(() => { if (!pic.isConnected) return clearInterval(timer); tick(); }, 1000); tick();
    } catch (e) { ctx.onError ? ctx.onError(e) : info.textContent = e.message; }
  };
  return h("div", {},
    h("div", { class: "trpf-note note" }, "Zeigt den Schlüsselbund als QR-Code. Das andere Gerät scannt ihn mit der Kamera (öffnet Tropfen Web) oder fügt den Link in Tropfen ein. Jedes Gerät nimmt ihn nur einmal an; nach Ablauf ist er ungültig."),
    h("label", {}, "Gültig:", min), h("div", { class: "trpf-note note" }, "Geschützt mit einem Code: den Code mündlich sagen, nie mitfotografieren."),
    h("button", { class: "pri", onclick: make }, "QR zeigen"), pic, info);
}

/** QR-Link übernehmen. ctx: {engine, used: string[], saveUsed(list), addKeyring(k), offen()} ; codeEl: Eingabefeld (wird bei Bedarf gezeigt)
    Rückgabe: {ok, k} oder {needCode: true} – Fehler werfen */
export async function qrTake(ctx, text, codeEl, name = "") {
  if (ctx.offen) await ctx.offen();                  // (3.9.7) gesperrte Schlüsselbunde: erst entsperren – sonst wäre der QR verbraucht und weg
  const head = await ctx.engine.call("qrPeek", text);
  if (head.needsCode && !(codeEl && codeEl.value.trim())) { if (codeEl) { codeEl.style.display = ""; codeEl.focus(); } return { needCode: true }; }
  const r = await ctx.engine.call("qrOpen", text, codeEl ? codeEl.value : "", ctx.used, name);
  if (!r.k.name) r.k.name = name || "Einmal-QR";
  ctx.used.push(r.id); while (ctx.used.length > 500) ctx.used.shift();
  await ctx.saveUsed(ctx.used);                    // (Grok C-22) wie Python: erst vermerken, dann übernehmen
  if (r.k.warn) return { warn: r.k.warn, k: r.k };  // (Grok C-30) verändert/beschädigt: erst nach Bestätigung (ctx.addKeyring)
  const k = await ctx.addKeyring(r.k);
  return { ok: true, k };
}
export { looksLike };
