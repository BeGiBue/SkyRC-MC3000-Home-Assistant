// Checks mc3000-i18n.js against the real language files: node tools/i18n/check_msg.mjs
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const lang = path.join(root, "custom_components/skyrc_mc3000/frontend/lang");
globalThis.fetch = async (u) => {
  const f = path.join(lang, new URL(u).pathname.split("/").pop());
  return fs.existsSync(f) ? { ok: true, json: async () => JSON.parse(fs.readFileSync(f, "utf8")) } : { ok: false };
};
const { translator, safeEntry, Translator } = await import(path.join(root, "custom_components/skyrc_mc3000/frontend/mc3000-i18n.js") + "?v=test");
const en = await translator("en-US"), fr = await translator("fr"), de = await translator("de-DE");
const cases = [
  [en.msg("Schacht 1 (AA01): Kontakt zum Akku unterbrochen."), "Slot 1 (AA01): Battery contact lost."],
  [en.msg("Schacht 2 (AA02) ist fertig. Test: 85 % (geschätzt), schwach. Das Ladegerät schaltet sich in 2 min ab."),
    "Slot 2 (AA02) is done. Test: 85 % (estimated), weak. The charger will turn off in 2 min."],
  [en.msg("EneAA07: Nachprüfung empfohlen (72 %)."), "EneAA07: Recheck recommended (72 %)."],
  [en.msg("3,10 V passt nicht zu Eneloop AA"), "3.10 V does not match Eneloop AA"],
  [en.msg("D>C × 2: 1,00 A laden, 0,50 A entladen bis 1,00 V, ohne Zeitlimit"), "D>C × 2: charge at 1.00 A, discharge at 0.50 A to 1.00 V, no time limit"],
  [en.msg("Schacht 3: Zustand geändert. Bitte am Gerät prüfen."), "Slot 3: State changed. Check the charger."],
  [en.msg("Ein unbekannter Text bleibt."), "Ein unbekannter Text bleibt."],
  [en.t("Akku {i} von {n}", { i: 1, n: 4 }), "Battery 1 of 4"],
  [en.t("Entladen", null, "Programm"), "Discharge"],
  [en.t("Entladen"), "Discharging"],
  [fr.t("Bereit"), en.t("Bereit")], // no French file: English
  [de.t("Akku {i} von {n}", { i: 1, n: 4 }), "Akku 1 von 4"],
  [de.msg("Schacht 1 läuft noch"), "Schacht 1 läuft noch"],
  [en.fixed(1.5, 2), "1.50"],
  [de.fixed(1.5, 2), "1,50"],
  // all or nothing: no half-translated messages (review #74)
  [en.msg("Schacht 2 und 3 laufen noch"), "Schacht 2 und 3 laufen noch"],
  [en.msg("Zeitlimit muss zwischen 0 und 1441 Stunden liegen"), "Zeitlimit muss zwischen 0 und 1441 Stunden liegen"],
  [en.msg("0 oder 1,00 V bis 1,20 V eingeben"), "0 oder 1,00 V bis 1,20 V eingeben"],
  [en.msg("Schacht 1 (AA01) ist fertig. Etwas Unbekanntes."), "Schacht 1 (AA01) ist fertig. Etwas Unbekanntes."],
  [en.msg("1,00 A bis 4,20 V"), "1.00 A to 4.20 V"],
  [en.msg("auf 3,80 V"), "to 3.80 V"],
  [en.msg("Achtung, Akkunummer prüfen: 1,42 V passt auch zu NiMH und NiZn. Die Spannung allein unterscheidet diese Chemien nicht sicher. Prüfe auf dem Aufkleber, ob der Akku in Schacht 2 wirklich EneAA07 ist. Mit dem falschen Programm wird er mit falscher Spannung geladen: Er kann überladen werden, heiß werden oder Schaden nehmen."),
    "Warning! Check the battery ID. 1.42 V also fits NiMH and NiZn. Voltage alone cannot reliably distinguish these chemistries. Check the label to verify that slot 2 contains EneAA07. The wrong program applies the wrong voltage and can overcharge, overheat or damage the battery."],
  [en.msg("Entladen ist für Eneloop AA nicht vorgesehen"), "Discharge is not intended for Eneloop AA"],
  // lowercase own names are names, not German text
  [en.msg("Schacht 2 (eneloop pro) ist fertig."), "Slot 2 (eneloop pro) is done."],
  [en.msg("Schacht 1 (mein akku): Akku zu heiß."), "Slot 1 (mein akku): Battery too hot."],
  // several lines: each translated, all or nothing
  [en.msg("AA03 · Ausmustern empfohlen. Bitte die Akkudetails prüfen.\nAA04 · Kapazitätstest fällig."), "AA03 · Retirement recommended. Please check the battery details.\nAA04 · Capacity test due."],
  [en.msg("AA04 · Kapazitätstest fällig.\nEtwas ganz Unbekanntes hier."), "AA04 · Kapazitätstest fällig.\nEtwas ganz Unbekanntes hier."],
  // aborted starts and weak results, completely in one language (1.7.2)
  [en.msg("Schacht 1: Lader hat das Programm nicht übernommen. Gestoppt."), "Slot 1: Charger did not apply the program. Stopped."],
  [en.msg("Schacht 1: Kurzschluss. Gestoppt."), "Slot 1: Short circuit. Stopped."],
  [en.msg("Schacht 1 (AA01) ist fertig. Test: 65 %, schwach."), "Slot 1 (AA01) is done. Test: 65 %, weak."],
  [en.msg("AA01 · Aus in 2 min."), "AA01 · Off in 2 min."],
  // a translation is never an order for the phone app or a link
  [safeEntry("NiMH AA", "clear_notification"), false],
  [safeEntry("NiMH AA", " Command_Screen_On "), false],
  [safeEntry("NiMH AA", "[x](https://example.org)"), false],
  // no slow matching: many placeholders separated by spaces are refused
  [safeEntry("{a} {b} {c}", "{a} {b} {c}"), false],
  // language files cannot inject markup or scripts
  [safeEntry("Bereit", "<img src=x onerror=alert(1)>"), false],
  [safeEntry("Bereit", 'Ready" onclick="x'), false],
  [safeEntry("Bereit", "javascript:alert(1)"), false],
  [safeEntry("Schacht {slot}", "Slot {nr}"), false],
  [safeEntry("{a}{b}", "{a}{b}"), false],
  [safeEntry("Programme & Regeln", "Programs & rules"), true],
  [safeEntry("Akku zu heiß", "Battery’s too hot"), true],
  [new Translator("xx", [{ code: "xx", entries: { Bereit: "<b>x</b>", Leer: "Vide" } }], { base: "de", fallback: "en", languages: {} }).t("Bereit"), "Bereit"],
];
// a hostile file with many placeholders must not freeze the page
{
  const keys = { "{a} x {b} x {c} x {d} x {e} x {f} x {g} x {h}": "{a} x {b} x {c} x {d} x {e} x {f} x {g} x {h}" };
  const tr = new Translator("xx", [{ code: "xx", entries: keys }], { base: "de", fallback: "en", languages: {} });
  const t0 = Date.now();
  tr.msg(Array.from({ length: 60 }, (_, i) => `wort${i}`).join(" "));
  cases.push([Date.now() - t0 < 200, true]);
}
let bad = 0;
// a file full of vague templates: give up quickly, keep the German text
{
  const entries = { "{x0}chacht{y0}": "{x0}lot{y0}" };
  for (let i = 0; i < 80; i++) entries[`{a${i}}e{b${i}}`] = `{a${i}}e{b${i}}`;
  const bad = new Translator("xx", [{ code: "xx", entries }], { base: "de", fallback: "en", languages: {} });
  const text = "Schacht 1 (Eneloop Kueche) ist fertig und erledigt. Test: 95 %.";
  const t0 = Date.now();
  cases.push([bad.msg(text), text]);
  cases.push([Date.now() - t0 < 1500, true]);
}
cases.forEach(([got, want], i) => { if (got !== want) { bad++; console.log(`#${i}: ${JSON.stringify(got)} != ${JSON.stringify(want)}`); } });
console.log(bad ? `${bad} failed` : `${cases.length} ok`);
process.exit(bad ? 1 : 0);
