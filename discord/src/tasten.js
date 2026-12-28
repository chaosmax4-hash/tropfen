// (3.9.7) Tastenkürzel in Web-App, Erweiterung und Discord-Fenster – dieselben Handgriffe wie in der App (tropfen/gui/tasten.py). Seiten und Sperren
// liegen hier auf Alt statt Strg: Strg + 1, L, N … gehören dem Browser.
export const TASTEN = [["Strg + Eingabe", "Nachricht verschlüsseln"], ["Strg + Umschalt + Eingabe", "Nachricht entschlüsseln"], ["Alt + 1 bis 9", "Seite wechseln"], ["Alt + L", "Tropfen sperren"], ["Alt + Umschalt + L", "Tropfen sperren, in jedem Tab (nur Browser-Erweiterung)"], ["Alt + Umschalt + K", "Markierten Text mit Tropfen öffnen, in jedem Tab (nur Browser-Erweiterung)"]];
const mac = () => /Mac|iPhone|iPad/.test(globalThis.navigator && navigator.platform || "");

/** Alt + L im ganzen Fenster (Discord). sperren() gibt false zurück, wenn es nichts zu sperren gab – dann gehört die Taste weiter der Seite. Rückgabe: abmelden */
export function sperrTaste(sperren) {
  const f = e => {
    if (e.code !== "KeyL" || !e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || e.repeat || mac() && e.target && (/^(INPUT|TEXTAREA)$/.test(e.target.tagName) || e.target.isContentEditable)) return;
    if (sperren() !== false) { e.preventDefault(); e.stopPropagation(); }
  };
  document.addEventListener("keydown", f, true); return () => document.removeEventListener("keydown", f, true);
}

/** wo: das Element (oder window), das die Tasten hört; seite(i) öffnet die Seite Nummer i (ab 0), sperren(). Die Knöpfe der Seite „Nachricht“ tragen
 *  data-taste="zu" und "auf". Rückgabe: abmelden */
export function tastenHoeren(wo, { seite, sperren }) {
  const f = e => {
    if (e.defaultPrevented || e.isComposing || e.repeat) return;
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && !e.altKey) {
      const k = (wo.querySelector ? wo : document).querySelector(`[data-taste="${e.shiftKey ? "auf" : "zu"}"]`);
      if (k && !k.disabled) { e.preventDefault(); k.click(); }
      return;
    }
    if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;                       // AltGr meldet sich als Strg + Alt: gehört zum Schreiben
    if (mac() && e.target && (/^(INPUT|TEXTAREA)$/.test(e.target.tagName) || e.target.isContentEditable)) return;      // dort schreibt Alt Sonderzeichen
    const i = /^Digit([0-9])$/.exec(e.code || "");                                         // 0: die zehnte Seite (Discord)
    if (i) { if (seite((+i[1] + 9) % 10)) e.preventDefault(); } else if (e.code === "KeyL") { e.preventDefault(); sperren(); }
  };
  wo.addEventListener("keydown", f); return () => wo.removeEventListener("keydown", f);
}
