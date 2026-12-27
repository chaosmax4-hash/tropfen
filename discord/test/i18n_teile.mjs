// Runde 42 (wie tests/test_i18n42.py in der App): Meldungen aus Teilen in Plugin, Web-App und Erweiterung –
// jede Anzeige-Stelle (log, toast, say, h(…)-Kinder, title/placeholder) wird in alle Varianten aufgefächert
// (`A` + (x ? " B" : ""), `${…}`-Vorlagen, fill("Vorlage", Werte)); jede Variante läuft durch createT() mit en.json und
// muss danach englisch sein. Dazu Zahlen (Dezimalpunkt) und Anführungszeichen je Sprache.
import { createRequire } from "module"; import fs from "fs"; import path from "path";
const require = createRequire(import.meta.url);
const D = path.dirname(new URL(import.meta.url).pathname), ROOT = path.join(D, "..", "..");
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const { createT, zahl, zitat } = await import("../src/i18n.js");
const EN = JSON.parse(fs.readFileSync(`${D}/../src/lang/en.json`, "utf8"));
const T = createT(EN), DEU = createT(null);

// ---- Laufzeit: Zahlen und Anführungszeichen
ok(zahl(T, 7.25, 2) === "7.25" && zahl(DEU, 7.25, 2) === "7,25" && zahl(null, 1.5) === "1,5", "Dezimalzeichen je Sprache (Englisch Punkt, Deutsch Komma)");
ok(zitat(T, "x.pdf") === "“x.pdf”" && zitat(DEU, "x.pdf") === "„x.pdf“", "Anführungszeichen je Sprache");
ok(createT({ ...EN, dezimal: "," }).dez === "," && T.dez === ".", "Sprachdatei kann das Dezimalzeichen festlegen");
// jeder Schlüssel mit Platzhaltern wird wirklich übersetzt (keiner fällt still weg, auch „{0} … {0}“)
{
  const weg = [];
  for (const [k, v] of Object.entries(EN.texte)) {
    if (!/\{\d+\}/.test(k) || typeof v !== "string" || !v) continue;
    const probe = k.replace(/\{(\d+)\}/g, (_, n) => `⟦${n}⟧`), soll = v.replace(/\{(\d+)\}/g, (_, n) => `⟦${n}⟧`);
    if (T(probe) !== soll) weg.push(k);
  }
  ok(!weg.length, "alle Muster-Schlüssel werden übersetzt" + (weg.length ? ": " + JSON.stringify(weg.slice(0, 5)) : ""));
  const m = createT({ ...EN, texte: { "{0}: geht, auf {0}: auch": "{0}: works, on {0}: too" } });
  ok(m("D: geht, auf D: auch") === "D: works, on D: too" && m("D: geht, auf E: auch") === "D: geht, auf E: auch",
     "ein Platzhalter zweimal: übersetzt, wenn beide Stellen gleich sind");
}
ok(T("aus") === "off" && T("getrennt") === "disconnected" && T("Signal gut") === "Signal good", "Zustände übersetzt");

// ---- statisch: zusammengesetzte Texte
const load = n => { for (const p of [n, `/opt/npm-tools/node_modules/${n}`, `${D}/../node_modules/${n}`]) { try { return require(p); } catch {} } return null; };
const acorn = load("acorn"), walk = load("acorn-walk");
if (!acorn || !walk) {
  console.log("(statischer Teil übersprungen: acorn fehlt – npm install)");
} else {
  const FILES = ["discord/src/plugin.js", "discord/src/liveui.js", "discord/src/hilfeui.js", "discord/src/voice.js", "discord/src/qrui.js",
    "discord/src/looptest.js", "discord/src/funk/link.js", "discord/src/funk/live.js", "discord/src/funk/runner.js", "discord/src/erweiterungen.js",
    "discord/src/stego.js", "discord/src/qrbund.js", "discord/src/sync.js", "discord/src/syncnet.js", "discord/src/core.js",
    "discord/src/funk/presets.js", "discord/web-src/app.js", "discord/web-src/demo.js", "discord/ext-src/content.js",
    "discord/ext-src/panel-init.js", "discord/ext-src/background.js", "discord/ext-src/chat-frame.js", "discord/src/papierkorb.js", "discord/src/teile.js",
    "discord/src/signaturen.js", "discord/src/aufteilen.js", "discord/src/wache.js"];
  const DE = /[äöüÄÖÜß„]|\b(der|die|das|und|nicht|ist|ein|eine|einen|mit|für|von|zu|zum|zur|auf|bitte|noch|kein|keine|oder|wird|werden|im|den|dem|des|aus|nur|alle|wie|als|bei|nach|jetzt|erst|dann|sind|gespeichert|geladen|gesendet|empfangen|Fehler|Stufe|Ordner|Nachricht|Datei|Dateien|Schlüssel|Eingänge|Ausgänge|Gegenstelle|Verbinde|Pegel|Bericht|Selbsttest|Binär|verbunden|getrennt|startet|läuft|bereit|Empfang|Hinweis|Sekunden|Minuten|Paket|Pakete|Paketen|Sitzung|Aufnahme|Rahmen|Ruf|Quittung|Annahme|Segmente|Runde|Teil|Strecke|Versuch|Verbindung|abgelehnt|Abgelehnt|angekommen|Abgebrochen|Qualitätstest|Vollduplex|abwechselnd|speichern|nochmal|wiederhole|robuster|messe|Rückrichtung)\b/;
  const TR = new Set(["T", "tt", "t", "tr"]), FILL = new Set(["fill"]);
  const SINKS = new Set(["log", "toast", "say", "setStatus", "status", "note", "info", "warn", "fail", "showErr", "msg"]);
  const MAXV = 64, SAMPLE = "7";
  const prod = (a, b) => { const out = []; for (const x of a) for (const y of b) { out.push([...x, ...y]); if (out.length >= MAXV) return out; } return out; };
  const callName = n => n.callee.type === "Identifier" ? n.callee.name : n.callee.type === "MemberExpression" && !n.callee.computed ? n.callee.property.name : "";
  function variants(n, scopes, depth = 0) {
    if (!n || depth > 6) return [[["unk"]]];
    switch (n.type) {
      case "Literal": return typeof n.value === "string" ? [[["lit", n.value]]] : [[["unk"]]];
      case "TemplateLiteral": {
        let acc = [[]];
        n.quasis.forEach((q, i) => {
          acc = prod(acc, [[["lit", q.value.cooked ?? q.value.raw]]]);
          if (i < n.expressions.length) acc = prod(acc, variants(n.expressions[i], scopes, depth + 1));
        });
        return acc;
      }
      case "BinaryExpression": return n.operator === "+" ? prod(variants(n.left, scopes, depth + 1), variants(n.right, scopes, depth + 1)) : [[["unk"]]];
      case "ConditionalExpression": return [...variants(n.consequent, scopes, depth + 1), ...variants(n.alternate, scopes, depth + 1)].slice(0, MAXV);
      case "LogicalExpression": return n.operator === "&&" ? [[["unk"]]] : [...variants(n.left, scopes, depth + 1), ...variants(n.right, scopes, depth + 1)].slice(0, MAXV);
      case "CallExpression": {
        const nm = callName(n);
        if (TR.has(nm) && n.arguments.length) return variants(n.arguments[0], scopes, depth + 1).map(v => [["tr", v]]);
        if (FILL.has(nm) && n.arguments.length) return variants(n.arguments[0], scopes, depth + 1).map(v => [["fill", v]]);
        if (nm === "String" && n.arguments.length) return variants(n.arguments[0], scopes, depth + 1);
        return [[["unk"]]];
      }
      case "Identifier": {
        for (const sc of scopes) {
          const found = [];
          walk.recursive(sc.type === "Program" ? sc : sc.body, null, {
            Function() {},                                   // nur Deklarationen dieser Funktion, nicht innerer
            VariableDeclarator(d, _s, c) { if (d.id.type === "Identifier" && d.id.name === n.name && d.init) found.push(d.init); if (d.init) c(d.init); },
          });
          if (found.length) return found.flatMap(f => variants(f, scopes, depth + 1)).slice(0, MAXV);
        }
        return [[["unk"]]];
      }
      default: return [[["unk"]]];
    }
  }
  const render = (v, tr = true) => v.map(p => p[0] === "lit" ? p[1] : p[0] === "tr" ? (tr ? T(render(p[1], true)) : render(p[1], false))
    : p[0] === "fill" ? (tr ? T(render(p[1], true)) : render(p[1], false)).replace(/\{\d+\}/g, SAMPLE) : SAMPLE).join("");
  const strip = s => s.replace(/https?:\/\/\S+/g, "");
  function check(src, file) {
    let ast;
    try { ast = acorn.parse(src, { ecmaVersion: "latest", sourceType: "module", locations: true, allowHashBang: true }); }
    catch { ast = acorn.parse(src, { ecmaVersion: "latest", sourceType: "script", locations: true }); }
    const hits = [];
    walk.ancestor(ast, {
      CallExpression(n, _st, anc) {
        const nm = callName(n), targets = [];
        const isConsole = n.callee.type === "MemberExpression" && n.callee.object.type === "Identifier" && n.callee.object.name === "console";
        if (SINKS.has(nm) && n.arguments.length && !isConsole) targets.push(n.arguments[0]);
        const ARG1 = { _say: 1, _setState: 1, _setDuplex: 1 };                // Zustände der Funk-Engine (Text an 2. Stelle)
        if (nm in ARG1 && n.arguments.length > ARG1[nm]) targets.push(n.arguments[ARG1[nm]]);
        if (nm === "push") for (const a of n.arguments) if (a.type === "ArrayExpression")    // events.push(["fehler", {error: …}])
          for (const el of a.elements) if (el && el.type === "ObjectExpression")
            for (const p of el.properties) if (p.key && ["error", "text"].includes(p.key.name ?? p.key.value) && p.value.type !== "Identifier") targets.push(p.value);
        if (nm === "h" && n.arguments[0] && n.arguments[0].value !== "style") {      // (Aussehen ist kein Text)
          targets.push(...n.arguments.slice(2));
          const pr = n.arguments[1];
          if (pr && pr.type === "ObjectExpression")
            for (const p of pr.properties) if (p.key && ["title", "placeholder", "aria-label"].includes(p.key.name ?? p.key.value)) targets.push(p.value);
        }
        const scopes = [...anc.filter(a => /Function/.test(a.type))].reverse().concat([ast]);
        for (const t of targets) {
          for (const v of variants(t, scopes)) {
            if (!v.some(p => p[0] !== "unk")) continue;
            if (DE.test(strip(T(render(v)))) && DE.test(strip(render(v, false)))) { hits.push(`${file}:${n.loc.start.line} ${nm}: ${JSON.stringify(T(render(v)).slice(0, 150))}`); break; }
          }
        }
      },
    });
    return hits;
  }
  const hits = FILES.filter(f => fs.existsSync(path.join(ROOT, f))).flatMap(f => check(fs.readFileSync(path.join(ROOT, f), "utf8"), f));
  ok(!hits.length, `zusammengesetzte Meldungen werden vollständig englisch (${hits.length} Stellen offen)` + hits.slice(0, 15).map(x => "\n  " + x).join(""));
  ok(check('function f(x) { log("Verbinde …" + (x ? " (Schlüsseltausch erlaubt)" : "")); }', "probe").length === 1,
     "Gegenprobe: zusammengesetzte Meldung ohne Übersetzung der Teile wird erkannt");
}
console.log(fails ? `${fails} FEHLER` : "ALLE OK");
process.exit(fails ? 1 : 0);
