/* SkyRC MC3000: translations for card and panel.
 *
 * German is the base language and lives in the code. Every other language is
 * a plain file in lang/<code>.json that maps the German text to its translation
 * ("Bereit": "Ready"). Placeholders in braces stay as they are:
 * "Schacht {slot} läuft noch": "Slot {slot} is still running".
 * A key "Kontext|Text" separates two meanings of the same German word.
 * {slot}, {slots}, {n}, {i}, {count}, {hours} and {min} stand for numbers only.
 * A missing entry falls back to the next language in lang/languages.json
 * (normally English) and finally to German. Files load only when needed.
 */
const BASE = new URL("./lang/", import.meta.url);
const VERSION = new URL(import.meta.url).searchParams.get("v") || "";
const fileUrl = (name) => new URL(`${name}?v=${encodeURIComponent(VERSION)}`, BASE).href;

let config = null;
const files = new Map(); // code -> Promise<object>
const translators = new Map(); // code -> Promise<Translator>

// null when the file could not be read, so a later call tries again
async function readJson(name) {
  try {
    const r = await fetch(fileUrl(name), { credentials: "same-origin" });
    return r.ok ? await r.json() : null;
  } catch (e) {
    return null;
  }
}

function languages() {
  config ??= readJson("languages.json").then((c) => {
    if (!c) config = null; // try again next time
    // codes are compared in lower case ("pt-BR" -> "pt-br")
    const langs = Object.fromEntries(Object.entries(c?.languages || {}).map(([k, v]) => [k.toLowerCase(), v]));
    return { base: c?.base || "de", fallback: (c?.fallback || "en").toLowerCase(), languages: langs, failed: !c };
  });
  return config;
}

/** Language codes to look in, most specific first, without the base language. */
export function chainFor(code, cfg) {
  const want = String(code || cfg.base).toLowerCase().replace("_", "-");
  const known = Object.keys(cfg.languages);
  const chain = [];
  for (const c of [want, want.split("-")[0], cfg.fallback]) {
    if (c && c !== cfg.base && known.includes(c) && !chain.includes(c)) chain.push(c);
  }
  // German-speaking users never get a fallback language
  return want.split("-")[0] === cfg.base ? [] : chain;
}

// Placeholders with these names only stand for numbers or measured values, so
// "Schacht {slot}: {text}" cannot swallow a whole sentence.
const SLOT = {
  slot: "(\\d+)", n: "(\\d+)", i: "(\\d+)", count: "(\\d+)", hours: "(\\d+)", min: "(\\d+)", slots: "(\\d+(?:, \\d+)*)",
  voltage: "([\\d.,]+ V)", cut: "([\\d.,]+ V)", current: "([\\d.,]+ A)", charge: "([\\d.,]+ A)", discharge: "([\\d.,]+ A)",
  pattern: "([CD>]+)", num: "(-?[\\d.,]+)", lo: "(-?[\\d.,]+)", hi: "(-?[\\d.,]+)",
};
// at most this many free placeholders per template, each separated by text
const MAX_FREE = 3;
// a template with free placeholders needs this much fixed text to translate a
// whole message; shorter ones ("{a} und {b}") only translate parts of another one
const MIN_FIXED = 6;
// Language files are data, never code. A translation with characters that
// could start HTML or leave an attribute (< " ' `), or whose placeholders
// differ from the German text, is ignored. Card and panel put translations
// into the page, so a bad file cannot run anything there. "&" and typographic
// quotes („“ ’) and ">" as in C>D>C are fine: they cannot create markup.
const UNSAFE = /[<"'`]|javascript:/i;
const MAX_NAMES = 8;
// texts the companion app treats as an order instead of a message
const COMMAND = /^\s*(?:clear_notification|clear_badge|delete_alert|remove_channel|request_location_update|command_\w+|update_\w+|tts)\s*$/i;
// Work limit for one message. Real ones need a small part of it; a file full of
// vague templates runs into it and the message simply stays German.
const MAX_TRIES = 20000;
const MAX_MS = 500;
class TooMuch extends Error {}
export function safeEntry(key, value) {
  if (typeof key !== "string" || typeof value !== "string" || !value || key.length > 2000 || value.length > 2000) return false;
  if (UNSAFE.test(value) || value.includes("](") || COMMAND.test(value)) return false;
  const names = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(",");
  if (names(key) !== names(value)) return false;
  // "{a}{b}" or "{a} {b}" cannot be matched reliably and could make matching slow
  return !/\}\s*\{/.test(key) && (key.match(/\{\w+\}/g) || []).length <= MAX_NAMES;
}
// ["Satz eins.", " "], ["Satz zwei.", ""]
function splitSentences(text) {
  const out = [];
  const re = /[.!?]+(\s+)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    out.push([text.slice(last, m.index + m[0].length - m[1].length), m[1]]);
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push([text.slice(last), ""]);
  return out;
}
// short German words that can stand in a message without being a name
const GERMAN_WORDS = "und oder noch nicht ist sind wird werden laufen läuft lief liefen laden lädt bitte mit für bei von zu auf aus nach bis der die das den dem des ein eine einen kein keine schon wurde wurden hat haben kann muss soll gibt seit über unter jetzt nur auch".split(" ");
const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const NAME = /\{(\w+)\}/g;

export class Translator {
  constructor(code, maps, cfg) {
    const lang = String(code || cfg.base).toLowerCase().split(/[-_]/)[0];
    this.base = maps.length === 0; // German: nothing to translate
    this.lang = this.base ? cfg.base : lang;
    const meta = cfg.languages[this.base ? cfg.base : (maps[0]?.code || lang)] || {};
    this.locale = meta.locale || (this.base ? "de-DE" : code) || "de-DE";
    this.decimal = (1.5).toLocaleString(this.locale).charAt(1) || ",";
    // merge: the most specific language wins
    this.map = new Map();
    for (const m of [...maps].reverse()) {
      for (const [k, v] of Object.entries(m.entries || {})) {
        if (safeEntry(k, v)) this.map.set(k, v);
        else console.warn(`MC3000: Übersetzung in ${m.code}.json verworfen:`, k);
      }
    }
    // keys with placeholders also translate finished German text from the server
    this.templates = [];
    for (const [k, v] of this.map) {
      const names = [...k.matchAll(NAME)].map((m) => m[1]);
      if (!names.length) continue;
      const src = k.includes("|") ? k.slice(k.indexOf("|") + 1) : k;
      if (names.filter((n) => !SLOT[n]).length > MAX_FREE) continue; // usable in t(), not for messages
      const re = new RegExp("^" + src.split(NAME).map((p, i) => (i % 2 ? (SLOT[p] || "(.*?)") : escRe(p))).join("") + "$", "s");
      const len = src.replace(NAME, "").replace(/\s/g, "").length;
      this.templates.push({ re, names, to: v, len, free: names.some((n) => !SLOT[n]) });
    }
    // German words of this file: a value with one of them is German text, any
    // other lowercase word belongs to a name ("eneloop pro") and stays as it is
    this.words = new Set(GERMAN_WORDS);
    for (const k of this.map.keys())
      for (const w of k.replace(NAME, " ").split(/[^A-Za-zÄÖÜäöüß]+/)) if (/^[a-zäöüß]{3,}$/.test(w)) this.words.add(w); // no lookbehind: older Safari
    // the most literal text first, so "A {x} B" wins over "{x} B"
    this.templates.sort((a, b) => b.len - a.len);
  }

  /** Text written in the code. args fill {placeholders}; context picks "Kontext|Text". */
  t(text, args = null, context = null) {
    if (text == null) return text;
    let out = text;
    if (!this.base) out = (context && this.map.get(`${context}|${text}`)) ?? this.map.get(text) ?? text;
    return args ? out.replace(NAME, (m, n) => (Object.hasOwn(args, n) ? String(args[n]) : m)) : out;
  }

  /** Finished German text, e.g. a message stored by the integration.
   * All or nothing: a message that cannot be translated completely stays German,
   * so nobody reads half a sentence in each language. */
  msg(text) {
    if (this.base || typeof text !== "string" || !text) return text;
    this._tries = MAX_TRIES;
    this._until = Date.now() + MAX_MS;
    this._seen = new Map();
    try {
      return this._translate(text);
    } catch (e) {
      if (!(e instanceof TooMuch)) throw e;
      console.warn("MC3000: Übersetzung abgebrochen, zu viele ungenaue Vorlagen in der Sprachdatei");
      return text;
    } finally {
      this._seen = null;
    }
  }

  _translate(text) {
    // several lines: each one on its own, all must succeed
    if (text.includes("\n")) {
      const lines = text.split("\n").map((l) => (l.trim() ? this._msgLine(l) : l));
      return lines.every((l) => l !== null) ? lines.join("\n") : text;
    }
    return this._msgLine(text) ?? text;
  }

  _msgLine(text) {
    if (text.length > 500) return null; // real messages are shorter
    return this._msg(text, 0, true);
  }

  // translated text, or null if some part has no translation
  _msg(text, depth, whole) {
    const key = `${depth}|${whole}|${text}`;
    if (!this._seen.has(key)) this._seen.set(key, this._find(text, depth, whole));
    return this._seen.get(key);
  }

  _find(text, depth, whole) {
    const hit = this.map.get(text);
    if (hit !== undefined) return hit;
    if (depth > 4) return null;
    for (const tpl of this.templates) {
      if (whole && tpl.free && tpl.len < MIN_FIXED) continue;
      if (--this._tries < 0 || Date.now() > this._until) throw new TooMuch();
      const m = tpl.re.exec(text);
      if (!m) continue;
      const args = {};
      let ok = true;
      tpl.names.forEach((n, i) => {
        if (!ok) return;
        // {action} and {program} are program names: "Entladen" -> "Discharge", not the phase
        const prog = (n === "action" || n === "program") && this.map.get(`Programm|${m[i + 1]}`);
        const a = prog || this._arg(m[i + 1], depth + 1, SLOT[n]);
        if (a === null) ok = false;
        args[n] = a;
      });
      if (ok) return tpl.to.replace(NAME, (x, n) => (Object.hasOwn(args, n) ? args[n] : x));
    }
    // several sentences: every one must be translated
    const parts = splitSentences(text);
    if (parts.length > 1) {
      const out = [];
      for (const [sentence, gap] of parts) {
        const tr = this._msg(sentence, depth + 1, true);
        if (tr === null) return null;
        out.push(tr + gap);
      }
      return out.join("");
    }
    return null;
  }

  // a placeholder value: translated if it is German text, else kept (names, codes, numbers)
  _arg(value, depth, typed) {
    const num = (v) => v.replace(/(\d),(\d)/g, `$1${this.decimal}$2`); // "1,29 V" -> "1.29 V"
    if (typed) return num(value);
    const one = this._msg(value, depth, false);
    if (one !== null) return one;
    if (value.includes(", ")) {
      const parts = value.split(", ").map((p) => this._msg(p, depth, false) ?? (this._looksGerman(p) ? null : num(p)));
      if (parts.every((p) => p !== null)) return parts.join(", ");
    }
    // German text without a translation: give up; names, codes and numbers stay
    if (this._looksGerman(value)) return null;
    return num(value);
  }

  // "3 laufen noch" is German, "eneloop pro" or "AA01" is a name
  _looksGerman(value) {
    // "AA01. Gestoppt" is a name plus another sentence
    if (splitSentences(value).slice(1).some(([s]) => this.map.has(s))) return true;
    return value.split(/[\s,.;:()]+/).some((w) => /^[a-zäöüß]{3,}$/.test(w) && this.words.has(w));
  }

  /** Number with fixed decimals in the language's format. */
  fixed(value, digits) {
    return Number(value).toFixed(digits).replace(".", this.decimal);
  }
}

const GERMAN = new Translator("de", [], { base: "de", fallback: "en", languages: { de: { locale: "de-DE" } } });

/** Translator for a Home Assistant language code; German needs no download. */
export function translator(code) {
  const key = String(code || "de").toLowerCase();
  if (/^de(?:[-_]|$)/.test(key)) return Promise.resolve(GERMAN);
  if (!translators.has(key)) {
    translators.set(key, (async () => {
      const cfg = await languages();
      const chain = chainFor(key, cfg);
      const maps = await Promise.all(chain.map(async (c) => {
        if (!files.has(c)) files.set(c, readJson(`${c}.json`));
        const entries = await files.get(c);
        if (!entries) files.delete(c); // try again next time
        return { code: c, entries: entries || {} };
      }));
      const tr = maps.length ? new Translator(key, maps, cfg) : new Translator(cfg.base, [], cfg);
      // a file was missing: use what there is, but load again on the next request
      tr.incomplete = cfg.failed || maps.some((m) => !files.has(m.code));
      if (tr.incomplete) translators.delete(key);
      return tr;
    })());
  }
  return translators.get(key);
}

export const german = () => GERMAN;
