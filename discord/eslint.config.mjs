// Statische Prüfung des JavaScript-Codes (GitHub: tests.yml, von Hand: npm run pruefen). Gesucht werden Fehler, nicht der Stil: Tropfen schreibt
// absichtlich lange, dichte Zeilen, leere catch-Blöcke (dahinter steht dann nichts, was fehlen könnte) und Zuweisungen in Bedingungen.
import js from "@eslint/js";
import globals from "globals";

// append() und seine Verwandten schreiben aus null, false oder undefined ein sichtbares Wort („null“) auf die Seite; nur h() lässt solche Kinder weg
const DOM = "CallExpression[callee.property.name=/^(append|prepend|replaceChildren|replaceWith|after|before)$/]", WORT = "append() schreibt hier „null“ oder „false“ auf die Seite: ...(x ? [y] : []) nehmen";
const KEIN_NULL = [":matches(Literal[raw='null'], Literal[value=false], Identifier[name='undefined'], LogicalExpression[operator='&&'])",
  "ConditionalExpression > :matches(Literal[raw='null'], Literal[value=false], Identifier[name='undefined'], LogicalExpression[operator='&&']):not(.test)",
  "ConditionalExpression > ConditionalExpression > :matches(Literal[raw='null'], Literal[value=false], Identifier[name='undefined'])"].map(s => ({ selector: `${DOM} > ${s}`, message: WORT }));

export default [
  { ignores: ["dist/**", "out/**", "node_modules/**", "wasm/**", "vencord/**", "Tropfen.plugin.js", "test/www/**", "test/_*/**"] },
  js.configs.recommended,
  { languageOptions: { ecmaVersion: "latest", sourceType: "module", globals: { ...globals.browser, ...globals.worker, chrome: "readonly", BdApi: "readonly", DiscordNative: "readonly", require: "readonly",
      __TROPFEN_WASM__: "readonly" } },
    rules: { "no-empty": "off", "no-cond-assign": "off", "no-control-regex": "off", "no-irregular-whitespace": "off", "no-constant-condition": "off",
      "preserve-caught-error": "off", "no-useless-assignment": "off", "no-unused-vars": ["error", { args: "none", caughtErrors: "none", varsIgnorePattern: "^_" }], "no-restricted-syntax": ["error", ...KEIN_NULL] } },
  // Prüfungen: Node und – in page.evaluate – die Seite, mit Namen, die erst dort entstehen
  { files: ["test/**", "*.mjs", "web-src/demo.js"], languageOptions: { globals: { ...globals.node } }, rules: { "no-unused-vars": "off", "no-undef": "off", "no-restricted-syntax": "off" } },
];
