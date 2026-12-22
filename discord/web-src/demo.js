import { Engine } from "../src/engine.js";
import { pick, watchDom } from "../src/i18n.js";
import "../src/lang/index.js";
const GEN = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
const g = n => Array.from({ length: n }, () => Array.from(crypto.getRandomValues(new Uint32Array(5)), x => GEN[x % GEN.length]).join("")).join("-");
export async function startDemo() {
  const e = new Engine(); await e.start();
  const T = pick("auto", navigator.language); watchDom(document.body, T);     // (38) Sprache wie der Browser
  const kr = { name: "Anna & Bert", s1_master: g(6), s2_master: g(6), s3_master: g(9), s3_zusatzschluessel: g(9), kalender: null };
  document.getElementById("fp").textContent = "Gemeinsamer Schlüsselbund · Fingerabdruck " + await e.call("fingerprint", kr);
  const add = (id, cls, plain, code) => { const b = document.createElement("div"); b.className = "bubble " + cls; b.dataset.notr = "1"; b.append(plain); if (code) { const c = document.createElement("div"); c.className = "c"; c.textContent = code.slice(0, 160) + (code.length > 160 ? " …" : ""); b.append(c); } document.getElementById(id).append(b); };
  async function send(from, to, inp) {
    const t = document.getElementById(inp); const text = t.value.trim(); if (!text) return; t.value = "";
    const st = +document.getElementById("st").value;
    add(from, "me", "verschlüssele (S" + st + ") …");
    const code = await e.call("encode", text, kr, st);
    document.getElementById(from).lastChild.replaceChildren("Ich: " + text);
    document.getElementById("w").textContent = code;
    const r = await e.call("decode", code, kr, true);
    add(to, "", (from === "a" ? "Anna: " : "Bert: ") + r.plain + "  (S" + r.stage + ")", code);
  }
  document.getElementById("as").onclick = () => send("a", "b", "ai"); document.getElementById("bs").onclick = () => send("b", "a", "bi");
  for (const [i, f] of [["ai", "as"], ["bi", "bs"]]) document.getElementById(i).onkeydown = ev => { if (ev.key === "Enter") document.getElementById(f).click(); };
}
