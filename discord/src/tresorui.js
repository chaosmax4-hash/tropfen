// Oberfläche zum Tresor (tresor.js) für Discord-Plugin, Web-App und Erweiterung – gleiche Schritte und Texte wie in der App
// (tropfen/gui/tresordlg.py): einschalten, entsperren, Passwort ändern, Wiederherstellungsschlüssel, sperren, ausschalten.
import { ERSATZ, MIN_BITS, pruefePasswort, wh2AusText, wh2Neu } from "./tresor.js";
import { schaetzen } from "./staerke.js";
import { wiederKarte } from "./notfallkarte.js";

const DATEI = "Tropfen-Schluesselbunde-Wiederherstellung.txt", FIDO = "Fingerabdruck, Windows Hello oder Sicherheitsschlüssel";

/** h/T vom Aufrufer; download(bytes, name, typ), pick(accept) -> [File]; nachher(): nach jeder Änderung (neu laden, neu
 *  zeichnen); vorSperren(): vor „Jetzt sperren“ noch Ungespeichertes sichern; karten: notfallkarte.js; klassen: {hinweis, warnung, reihe} der jeweiligen Oberfläche. */
export function tresorUI({ h, T, tresor, download, pick, nachher, vorSperren, klassen, karten }) {
  const hinweis = (...k) => h("div", { class: klassen.hinweis }, ...k), warnung = (...k) => h("div", { class: klassen.warnung }, ...k);
  const zustandText = () => tresor.fehler || { aus: "auf diesem Gerät lesbar – „Schützen…“ verschlüsselt sie", zu: "gesperrt – „Schützen…“ zum Entsperren", offen: "auf diesem Gerät verschlüsselt" }[tresor.zustand];
  const pwFeld = (enter) => h("input", { type: "password", autocomplete: "off", onkeydown: e => { if (e.key === "Enter" && enter) enter(); } });

  /** Meldungszeile + fn mit gesperrten Knöpfen ausführen; Fehler landen in der Zeile. */
  function arbeit(wurzel) {
    const zeile = h("div", {});
    const melde = (text, art = "warnung") => { zeile.className = text ? klassen[art] : ""; zeile.textContent = text ? T(text) : ""; };
    const lauf = async (text, fn) => {
      const knoepfe = [...wurzel.querySelectorAll("button")].filter(b => !b.disabled);
      knoepfe.forEach(b => { b.disabled = true; }); melde(text, "hinweis");
      try { return await fn(); } catch (e) { melde(e.message || String(e)); return undefined; } finally { knoepfe.forEach(b => { b.disabled = false; }); }
    };
    return { zeile, melde, lauf };
  }

  /** Neuen Wiederherstellungsschlüssel als Datei speichern. */
  function wiederSpeichern() {
    const wh = wh2Neu();
    download(new TextEncoder().encode(T("Tropfen – Wiederherstellungsschlüssel für die gespeicherten Schlüsselbunde (512 Zeichen):") + "\n" + wh + "\n\n"
      + T("Sicher aufheben (z. B. USB-Stick). Wer diese Datei UND den Tropfen-Speicher dieses Geräts hat, kann die Schlüsselbunde öffnen.") + "\n"), DATEI, "text/plain;charset=utf-8");
    return wh;
  }

  /** Entsperren (Passwort oder Wiederherstellungsdatei). danach(): offen; spaeter(): Knopf „Später“ (fehlt = kein Knopf). */
  function entsperren(danach, spaeter) {
    const w = h("div", { class: "trpf-tresor" }), a = arbeit(w), arten = tresor.arten;
    const versuch = (geheim, falsch) => a.lauf("Prüfe …", async () => {
      if (await tresor.oeffnen(geheim)) { a.melde(""); await nachher(); if (danach) danach(); } else a.melde(falsch);
    });
    const pw = pwFeld(() => auf()), auf = () => pw.value && versuch(pw.value, "Das Passwort stimmt nicht.");
    if (tresor.fehler) { w.append(warnung(tresor.fehler)); return w; }
    const fido = tresor.schluessel.length > 0, kann = fido && !!tresor.passkey;
    w.append(hinweis(arten.includes("passwort") ? "Deine gespeicherten Schlüsselbunde sind verschlüsselt. Passwort eingeben – es gilt, bis Tropfen beendet wird."
      : kann ? "Deine gespeicherten Schlüsselbunde sind verschlüsselt. Einmal entsperrt bleiben sie offen, bis du Tropfen beendest."
      : fido ? "Deine gespeicherten Schlüsselbunde sind mit Fingerabdruck oder Sicherheitsschlüssel geschützt. Den kann nur das eigene Fenster von Tropfen fragen (Tropfen-Symbol im Browser): Bitte dort entsperren."
      : "Deine gespeicherten Schlüsselbunde sind mit dem Benutzerkonto verschlüsselt, unter dem sie angelegt wurden. Hier passt es nicht (anderes Konto, neu installiertes System?). Mit der Wiederherstellungsdatei gehen sie auf."));
    if (arten.includes("passwort")) w.append(h("label", {}, "Passwort:", pw), h("button", { class: "pri", onclick: auf }, "Entsperren"));
    if (kann) w.append(h("button", { class: arten.includes("passwort") ? "" : "pri", onclick: () => a.lauf("Wartet auf deinen Fingerabdruck oder den Sicherheitsschlüssel …", async () => {
      if (await tresor.oeffnenFido()) { a.melde(""); await nachher(); if (danach) danach(); } else a.melde("Dieser Sicherheitsschlüssel gehört nicht zu diesen Schlüsselbunden.");
    }) }, FIDO));
    if (arten.includes("wiederherstellung")) w.append(h("button", { onclick: async () => {
      const [f] = await pick(".txt,text/plain"); if (!f) return;
      const k = wh2AusText(f.size > 65536 ? "" : await f.text());
      if (!k) return a.melde("In der Datei steht kein Wiederherstellungsschlüssel mit 512 Zeichen.");
      await versuch(k, "Dieser Wiederherstellungsschlüssel gehört nicht zu diesen Schlüsselbunden.");
    } }, "Wiederherstellungsdatei…"), h("button", { onclick: () => a.lauf("Tropfen sucht den QR-Code auf dem Bild …", async () => {      // (3.9.7) Foto oder Scan der Notfallkarte
      const t = await karten.lesen(); if (!t) return a.melde("");
      const k = wh2AusText(t); if (!k) return a.melde("Auf dieser Karte steht kein Wiederherstellungsschlüssel mit 512 Zeichen.");
      await versuch(k, "Dieser Wiederherstellungsschlüssel gehört nicht zu diesen Schlüsselbunden.");
    }) }, "Aus Foto oder Scan…"));
    if (spaeter) w.append(h("button", { onclick: spaeter }, "Später"));
    w.append(a.zeile);
    return w;
  }

  /** Ganze Ansicht „Schützen…“ */
  function schutz(meldung) {
    if (tresor.zustand === "zu") { const z = entsperren(() => { if (z.isConnected) z.replaceWith(schutz()); }); return z; }      // danach gleich die Ansicht „eingeschaltet“
    const w = h("div", { class: "trpf-tresor" }), a = arbeit(w);
    const neu = m => { const x = schutz(m); w.replaceWith(x); };
    if (tresor.zustand === "aus") ausAnsicht(w, a, neu); else anAnsicht(w, a, neu);
    w.append(a.zeile); if (meldung) a.melde(meldung, "hinweis");
    return w;
  }

  function neuesPasswort(p1, p2) {
    pruefePasswort(p1.value);
    if (p1.value !== p2.value) throw new Error("Die beiden Passwörter sind verschieden.");
    return p1.value;
  }
  function pwPaar() {
    const p1 = pwFeld(), p2 = pwFeld(), st = h("span", { class: klassen.hinweis });
    p1.addEventListener("input", () => { st.textContent = p1.value ? T(`etwa ${Math.floor(schaetzen(p1.value))} Bit (nötig: ${MIN_BITS})`) : ""; });
    return { p1, p2, felder: [h("label", {}, "Passwort:", p1, st), h("label", {}, "Wiederholen:", p2)] };
  }

  function ausAnsicht(w, a, neu) {
    let art = tresor.konto ? "konto" : "passwort", wh = "";
    const p = pwPaar(), feld = h("div", {}, ...p.felder), wieder = h("input", { type: "checkbox", checked: true });
    const wahl = (wert, text) => h("label", {}, h("input", { type: "radio", name: "trpf-tresor-art", checked: art === wert, onchange: () => { art = wert; zeig(); } }), " ", text);
    const karte = h("button", { style: "display:none", onclick: () => a.melde(karten.drucken([wiederKarte(wh, T)]), "hinweis") }, "Notfallkarte drucken…");
    const datei = h("button", { onclick: () => { wh = wiederSpeichern(); karte.style.display = ""; zeig(); a.melde("Liegt die Datei sicher (z. B. USB-Stick)? Dann „Jetzt verschlüsseln“.", "hinweis"); } }, "1. Wiederherstellungsdatei speichern");
    const name = h("input", { type: "text", maxlength: 40, value: T("Mein Schlüssel") }), nameFeld = h("label", {}, "Name (nur für dich, falls du mehrere hast):", name);
    const los = h("button", { class: "pri", onclick: () => a.lauf(art === "fido" ? "Wartet auf deinen Fingerabdruck oder den Sicherheitsschlüssel …" : "Arbeitet …", async () => {
      const pw = art === "passwort" ? neuesPasswort(p.p1, p.p2) : "";
      if (art === "fido" && !wieder.checked) throw new Error(ERSATZ);
      if (wieder.checked && !wh) throw new Error("Nicht verschlüsselt: erst den Wiederherstellungsschlüssel speichern (oder das Häkchen wegnehmen).");
      await tresor.einrichten({ konto: art === "konto", pw, wh: wieder.checked ? wh : "", fido: art === "fido" ? name.value.trim() || T("Mein Schlüssel") : "" });
      await nachher(); neu("Fertig – deine gespeicherten Schlüsselbunde sind auf diesem Gerät verschlüsselt.");
    }) });
    const warn = warnung("Ohne Wiederherstellungsschlüssel sind die Schlüsselbunde verloren, wenn das System neu installiert wird oder du das Passwort vergisst.");
    const zeig = () => { feld.style.display = art === "passwort" ? "" : "none"; nameFeld.style.display = art === "fido" ? "" : "none"; datei.style.display = wieder.checked ? "" : "none"; warn.style.display = wieder.checked ? "none" : "";
      los.textContent = T(wieder.checked ? "2. Jetzt verschlüsseln" : "Jetzt verschlüsseln"); };
    wieder.addEventListener("change", zeig);
    w.append(hinweis("Deine gespeicherten Schlüsselbunde liegen im Moment lesbar auf diesem Gerät. Wer an den Speicher kommt, kann damit alles entschlüsseln. Tropfen kann sie verschlüsseln (wie immer erst S1, dann S2) und beim Start wieder öffnen:"));
    if (tresor.konto) w.append(wahl("konto", "Mit dem Benutzerkonto dieses Computers – nichts eintippen"),
      hinweis("Derselbe Schutz, mit dem Discord deine Anmeldung ablegt: vor anderen Benutzern und wenn jemand die Platte ausbaut oder Dateien kopiert – nicht vor einem Schadprogramm unter deinem eigenen Konto."),
      wahl("passwort", "Mit einem Passwort – einmal bei jedem Start eingeben"));
    else if (tresor.passkey) w.append(wahl("passwort", "Mit einem Passwort – einmal bei jedem Start eingeben"));
    else w.append(hinweis("Mit einem Passwort – einmal bei jedem Start eingeben"));
    w.append(hinweis("Der stärkere Schutz: Solange Tropfen nicht entsperrt ist, kommt niemand an die Schlüsselbunde."), feld);
    if (tresor.passkey) w.append(wahl("fido", "Mit Fingerabdruck, Windows Hello oder Sicherheitsschlüssel – bei jedem Start"),
      hinweis("Dein Gerät oder ein kleiner Schlüssel wie YubiKey hebt das Geheimnis dafür in einem Chip auf und gibt nur nach Finger, Gesicht oder PIN etwas her."), tresor.passkey.hinweis ? hinweis(tresor.passkey.hinweis) : "", nameFeld);
    w.append(
      h("label", {}, wieder, " ", "Wiederherstellungsschlüssel als Datei sichern (512 Zeichen) – dringend empfohlen"), warn, datei, karte, los);
    zeig();
  }

  function anAnsicht(w, a, neu) {
    const arten = tresor.arten, namen = [["konto", "Benutzerkonto"], ["passwort", "Passwort"], ["wiederherstellung", "Wiederherstellungsschlüssel (512 Zeichen)"]].filter(([x]) => arten.includes(x)).map(([, n]) => T(n));
    for (const s of tresor.schluessel) namen.push(T(`Sicherheitsschlüssel „${s.name}“`));
    const tu = (fn, fertig) => a.lauf("Arbeitet …", async () => { await fn(); await nachher(); neu(fertig); });
    w.append(hinweis("Deine gespeicherten Schlüsselbunde sind auf diesem Gerät verschlüsselt. Es öffnet sie eines davon:"), h("div", { class: klassen.hinweis }, h("b", {}, namen.join(" · "))));
    if (!arten.includes("wiederherstellung")) w.append(warnung("Achtung: Es gibt keinen Wiederherstellungsschlüssel. Wird das System neu installiert oder das Passwort vergessen, sind die Schlüsselbunde verloren."));
    const p = pwPaar(), pwBox = h("div", { style: "display:none" }, ...p.felder, h("button", { class: "pri", onclick: () => tu(async () => tresor.schlossSetzen("passwort", neuesPasswort(p.p1, p.p2)), "Das neue Passwort gilt ab sofort.") }, "Speichern"));
    let aus = false, wh = "";
    const karte = h("button", { style: arten.includes("wiederherstellung") ? "" : "display:none", onclick: () => a.lauf("", async () => {      // (3.9.7) aus der gerade oder früher gespeicherten Datei
      let k = wh; if (!k) { const [f] = await pick(".txt,text/plain"); if (!f) return; k = wh2AusText(f.size > 65536 ? "" : await f.text()); }
      if (!k) return a.melde("In der Datei steht kein Wiederherstellungsschlüssel mit 512 Zeichen.");
      a.melde(karten.drucken([wiederKarte(k, T)]), "hinweis");
    }) }, "Notfallkarte drucken…");
    const whBtn = h("button", { onclick: () => {
      if (!wh) { wh = wiederSpeichern(); karte.style.display = ""; whBtn.textContent = T("Datei liegt sicher – neuen Schlüssel jetzt benutzen"); a.melde("Liegt die Datei sicher (z. B. USB-Stick)? Erst danach gilt der neue Schlüssel, der alte nicht mehr.", "hinweis"); return; }
      tu(() => tresor.schlossSetzen("wiederherstellung", wh), "Neuer Wiederherstellungsschlüssel gilt – der alte nicht mehr.");
    } }, "Neuer Wiederherstellungsschlüssel…");
    const ausBtn = h("button", { class: "bad", onclick: () => {
      if (!aus) { aus = true; ausBtn.textContent = T("Wirklich ausschalten?"); a.melde("Danach liegen die Schlüsselbunde wieder lesbar auf diesem Gerät."); setTimeout(() => { aus = false; ausBtn.textContent = T("Schutz ausschalten…"); }, 6000); return; }
      tu(() => tresor.ausschalten(), "Ausgeschaltet: Die Schlüsselbunde sind wieder lesbar.");
    } }, "Schutz ausschalten…");
    w.append(h("button", { onclick: () => { pwBox.style.display = pwBox.style.display ? "" : "none"; } }, arten.includes("passwort") ? "Passwort ändern…" : "Passwort dazunehmen…"), whBtn, karte);
    if (tresor.konto) w.append(h("button", { onclick: () => tu(() => tresor.schlossSetzen("konto", arten.includes("konto") ? "" : "an"), "Gespeichert.") }, arten.includes("konto") ? "Benutzerkonto nicht mehr benutzen" : "Benutzerkonto dazunehmen"));
    if (tresor.passkey) {
      const name = h("input", { type: "text", maxlength: 40, value: T("Mein Schlüssel") });
      const box = h("div", { style: "display:none" }, tresor.passkey.hinweis ? hinweis(tresor.passkey.hinweis) : "", h("label", {}, "Name (nur für dich, falls du mehrere hast):", name), h("button", { class: "pri", onclick: () => a.lauf("Wartet auf deinen Fingerabdruck oder den Sicherheitsschlüssel …", async () => {
        await tresor.fidoDazu(name.value.trim() || T("Mein Schlüssel")); await nachher(); neu("Eingerichtet. Soll NUR er öffnen, nimm das Passwort oder Benutzerkonto weg.");
      }) }, "Einrichten"));
      w.append(h("button", { onclick: () => { box.style.display = box.style.display ? "" : "none"; } }, "Fingerabdruck oder Sicherheitsschlüssel dazunehmen…"), box);
    }
    for (const s of tresor.schluessel) {
      let sicher = false;
      const b = h("button", { onclick: () => {
        if (!sicher) { sicher = true; b.textContent = T(`„${s.name}“ wirklich entfernen?`); setTimeout(() => { sicher = false; b.textContent = T(`„${s.name}“ entfernen`); }, 6000); return; }
        tu(() => tresor.schlossSetzen(s.art, ""), "Gespeichert.");
      } }, `„${s.name}“ entfernen`);
      w.append(b);
    }
    if (arten.includes("passwort") && tresor.schluessel.length) w.append(h("button", { onclick: () => tu(() => tresor.schlossSetzen("passwort", ""), "Gespeichert.") }, "Passwort nicht mehr benutzen"));
    if (!arten.includes("konto")) w.append(h("button", { onclick: async () => { if (vorSperren) await vorSperren(); await tresor.sperren("von Hand"); await nachher(); neu(); } }, "Jetzt sperren"));
    w.append(ausBtn, pwBox);
  }

  return { zustandText, entsperren, schutz };
}
