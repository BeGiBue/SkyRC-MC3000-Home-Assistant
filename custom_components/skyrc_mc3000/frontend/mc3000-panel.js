/* SkyRC MC3000 admin panel (sidebar). Uses Home Assistant theme variables. */
(() => {
const D = "skyrc_mc3000";
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// current language of the panel (set in set hass); German until a file is loaded
let LANG = null;
const T = (s, a = null, c = null) => (LANG ? LANG.t(s, a, c) : s && a ? s.replace(/\{(\w+)\}/g, (m, n) => (Object.hasOwn(a, n) ? String(a[n]) : m)) : s);
const LOC = () => LANG?.locale || "de-DE";
// finished German text from the integration (labels, notes)
const M = (s) => (LANG ? LANG.msg(s) : s);
// a program name from the integration ("Entladen" is "Discharge" here, not the phase)
// names of the preset battery types are shown translated while unchanged ("Typ|…" entries)
const TN = (s) => (LANG?.map?.get?.(`Typ|${s}`) ?? s);
const PM = (s) => (LANG && s ? LANG.t(s, null, "Programm") : s);
const date = (ts) => (ts ? new Date(ts * 1000).toLocaleDateString(LOC(), { month: "2-digit", year: "numeric" }) : "–");
const dt = (ts) => (ts ? new Date(ts * 1000).toLocaleString(LOC(), { dateStyle: "short", timeStyle: "short" }) : "–");
// Texts are German in the code. Other languages come from lang/<code>.json,
// loaded only when needed (mc3000-i18n.js). German needs no file.
const fill = (s, a) => (a ? s.replace(/\{(\w+)\}/g, (m, n) => (Object.hasOwn(a, n) ? String(a[n]) : m)) : s);
const GERMAN = {
  base: true, lang: "de", locale: "de-DE", decimal: ",",
  t: (s, a) => (s == null ? s : fill(s, a)), msg: (s) => s,
  fixed: (v, d) => Number(v).toFixed(d).replace(".", ","),
};
const isGerman = (code) => /^de(?:[-_]|$)/i.test(code || "de");
let i18nModule = null;
const i18n = () => (i18nModule ??= import(new URL(`./mc3000-i18n.js${new URL(import.meta.url).search}`, import.meta.url).href));
const loadTranslator = (code) => (isGerman(code) ? Promise.resolve(GERMAN) : i18n().then((m) => m.translator(code)).catch(() => GERMAN));
const num_de = (n) => Number(n).toLocaleString(LOC(), { maximumFractionDigits: 2 });

const FIELD_LABEL = {
  charge_ma: "Ladestrom (mA)",
  discharge_ma: "Entladestrom (mA)",
  charge_cut_mv: "Ladeschluss (mV)",
  discharge_cut_mv: "Entladeschluss (mV)",
  keep_mv: "Lagerspannung (mV)",
};
const RESULT_DE = { done: "fertig", error: "Fehler", aborted: "abgebrochen", stopped: "gestoppt" };
const ACTION_DE = {
  charge: "Schonend laden", fast: "Normal laden", turbo: "Schnell laden", storage: "Lagerspannung", test: "Kapazitätstest",
  discharge: "Entladen", cycle: "Zyklus", breakin: "Break-in",
};
// rules that are a choice, not a number
const RULE_CHOICES = {
  cycle_mode: { 0: "C>D (laden, entladen)", 1: "C>D>C (laden, entladen, laden)", 2: "D>C (entladen, laden)", 3: "D>C>D (entladen, laden, entladen)" },
  breakin_mode: { 1: "D>C>D (nach Norm IEC 61951, endet leer)", 0: "C>D>C (Formierladung, endet voll)" },
};
const CSS_ESC = (s) => (window.CSS?.escape ? window.CSS.escape(s) : s);
const codeOf = (key, n) => `${key}${/\d$/.test(key) ? "-" : ""}${String(n).padStart(2, "0")}`;
// Rules that apply to every chemistry; the per-chemistry ones come from the
// backend (config_get "chemistries").
const RULE_LABELS = [
  ["Allgemein", [
    ["temp_cut_c", "Temperaturabschaltung (°C)"], ["capacity_cut_factor", "Kapazitätsgrenze (× Kapazität)"],
    ["time_limit_factor", "Zeitlimit (× erwartete Dauer, plus 30 min)"],
    ["test_rest_min", "Pause im Kapazitätstest (min)"],
  ]],
  ["Zyklus und Break-in", [
    ["cycle_count", "Zyklus: Anzahl Zyklen (1–99)"], ["cycle_mode", "Zyklus: Ablauf"],
    ["breakin_mode", "Break-in (NiMH, NiCd): Ablauf"],
  ]],
  ["Innenwiderstand", [
    ["weak_ir_rise_pct", "Schwach bei Anstieg über (%)"],
    ["weak_ir_type_pct", "Schwach über Typ-Median (%)"], ["weak_ir_type_hits", "… bei wie vielen der letzten 3 Messungen"],
  ]],
];

// "Fällig" column: Li-Ion recharge after idle time, capacity test by date
// or (NiMH) after a number of charges, whichever comes first.
function dueText(d, short = false) {
  if (!d) return "–";
  const now = Date.now() / 1000;
  const now_ = `<b class="due">${esc(T("jetzt"))}</b>`;
  const when = (ts) => (ts <= now ? now_ : date(ts));
  const parts = [];
  if (d.charge_ts) parts.push(`${esc(T("Lagerung prüfen"))} ${when(d.charge_ts)}`);
  if (!d.test_ts) {
    if (d.test_charges_left != null) parts.push(d.test_charges_left ? esc(T("Test nach {n} Lad.", { n: d.test_charges_left })) : `${esc(T("Test"))} ${now_}`);
    return parts.join(short ? " · " : "<br>") || "–";
  }
  let t = `${esc(T("Test"))} ${when(d.test_ts)}`;
  if (d.test_charges_left === 0) t = `${esc(T("Test"))} ${now_}`;
  else if (d.test_charges_left != null && d.test_ts > now)
    t += short ? ` <span class="muted">/ ${esc(T("{n} Lad.", { n: d.test_charges_left }))}</span>` : ` <span class="muted">${esc(T(d.test_charges_left === 1 ? "oder nach {n} Ladung" : "oder nach {n} Ladungen", { n: d.test_charges_left }))}</span>`;
  parts.push(t);
  return parts.join(short ? " · " : "<br>");
}

// Status filter of the cell list: label and test.
const testDue = (c) => !!c.due && (c.due.test_charges_left === 0 || (c.due.test_ts && c.due.test_ts <= Date.now() / 1000));
const CELL_FILTERS = {
  weak: ["nur schwache", (c) => c.weak],
  tested: ["nur getestete", (c) => !!c.last_test],
  untested: ["nur ungetestete", (c) => !c.last_test],
  due: ["Test fällig", testDue],
};

const GROUP_KEY = D + ".cell_groups";
const CHARGER_KEY = D + ".charger"; // last charger chosen in this browser
const SORT_KEY = D + ".cell_sort";
const LEVELS = {retire:"Ausmustern empfohlen",check:"Nachprüfung empfohlen",limited:"Eingeschränkt verwendbar",normal:"Unauffällig"};
const collator = new Intl.Collator("de",{numeric:true,sensitivity:"base"});
const percent = c => c.last_test && c.nominal_mah ? 100*c.last_test.mah/c.nominal_mah : c.health_pct;
const SORTS = {
  code:["Akkunummer", c=>c.code],
  model:["Akkutyp", c=>TN(c.model_label || c.model)],
  level:["Gesundheitszustand", c=>Object.keys(LEVELS).includes(c.level) ? Object.keys(LEVELS).indexOf(c.level) : null],
  ir:["Innenwiderstand", c=>c.ir_mohm],
  mah:["Gemessene Kapazität", c=>c.last_test?.estimated ? null : c.last_test?.mah],
  pct:["Kapazität in %", percent],
  cycles:["Ladezyklen", c=>c.cycles],
  used:["Letzte Verwendung", c=>c.last_used],
};
function sortCells(list, {key,desc}) {
  const value = SORTS[key][1];
  return list.sort((a,b)=>{
    const x = value(a), y = value(b);
    if ((x == null) !== (y == null)) return x == null ? 1 : -1;
    const cmp = x == null ? 0 : typeof x === "string" ? collator.compare(x,y) : x-y;
    return (desc ? -cmp : cmp) || collator.compare(a.code,b.code);
  });
}

const WEAK_TEXT = {
  capacity: (c) => T("Kapazität bei {pct} % der Nennkapazität", { pct: c.health_pct }),
  ir_rise: (c) => T("Innenwiderstand von {from} auf {to} mΩ gestiegen", { from: c.ir_base_mohm, to: c.ir_mohm }),
  ir_type: (c) => T("Innenwiderstand {own} mΩ, andere {type} liegen bei {median} mΩ", { own: c.ir_mohm, type: TN(c.model_label), median: c.ir_type_mohm }),
};

const CSS = `
/* Reach up under the phone's status bar like a native dashboard: Home
   Assistant keeps that strip free above custom panels, the theme background
   (and glass effect) should fill it anyway. Browsers report 0 here. */
:host{display:block;box-sizing:border-box;margin-top:calc(-1 * env(safe-area-inset-top,0px));
  height:calc(100vh + env(safe-area-inset-top,0px));height:calc(100dvh + env(safe-area-inset-top,0px));overflow-y:auto;scrollbar-gutter:stable;font-family:var(--ha-font-family-body,Roboto,"Segoe UI",system-ui,-apple-system,Arial,sans-serif);
  /* everything from the Home Assistant theme */
  --surface:var(--primary-background-color,#fafafa);--raised:var(--card-background-color,var(--ha-card-background,#fff));
  --ink:var(--primary-text-color,#212121);--muted:var(--secondary-text-color,#727272);--line:var(--outline-color,var(--divider-color,rgba(0,0,0,.12)));
  --petrol:var(--primary-color,#03a9f4);--on-petrol:var(--text-primary-color,#fff);--petrol-text:var(--primary-color,#03a9f4);
  --amber:var(--warning-color,#ffa600);--alarm:var(--error-color,#db4437);--water-text:var(--info-color,#039be5);
  background:var(--lovelace-background,var(--surface));color:var(--ink)}
/* no header bar; on phones the sidebar menu button sits in the tab row */
/* tab bar stays on top like the toolbar of a dashboard, in the theme's
   header colours, and covers the status bar strip on phones */
.top{position:sticky;top:0;z-index:3;padding-top:env(safe-area-inset-top,0px);
  background:var(--app-header-background-color,var(--primary-color));color:var(--app-header-text-color,var(--text-primary-color,#fff));
  -webkit-backdrop-filter:var(--app-header-backdrop-filter,none);backdrop-filter:var(--app-header-backdrop-filter,none);
  border-bottom:var(--app-header-border-bottom,1px solid var(--divider-color,transparent))}
.top .tabs{max-width:1400px;margin:0 auto;padding:0 16px;border-bottom:none;margin-bottom:0}
.tabs .menu{background:none;border:none;color:inherit;font-size:22px;cursor:pointer;padding:6px 10px 6px 0}
/* one width for all tabs, so the tab bar and content never move */
.wrap{max-width:1400px;margin:0 auto;padding:16px}
#ctl{max-width:520px}
/* switch between several chargers, on top of "Lader" and "Einstellungen" */
.chargers{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
.chargers:empty{display:none}
.chargers button{display:flex;flex-direction:column;align-items:flex-start;gap:2px;min-height:48px;min-width:120px;max-width:100%;padding:8px 14px;font:inherit;text-align:left;cursor:pointer;color:var(--ink);background:var(--raised);border:1px solid var(--line);border-radius:12px;overflow-wrap:anywhere}
.chargers button b{font-weight:500}
.chargers button small{font-size:12px;color:var(--muted)}
.chargers button span.run{color:var(--petrol-text)}.chargers button span.bad{color:var(--alarm)}
.chargers button.on{border-color:var(--petrol);box-shadow:inset 0 0 0 1px var(--petrol)}
@media(min-width:900px){#ctl{max-width:none}}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--line);margin-bottom:16px;overflow-x:auto}
.tabs button{background:none;border:none;border-bottom:3px solid transparent;padding:14px 14px 11px;color:inherit;opacity:.75;font-size:15px;cursor:pointer;white-space:nowrap;font-family:inherit}
.tabs button.on{opacity:1;border-bottom-color:currentColor;font-weight:500}
.tabs button.menu{opacity:1}
/* Panel cards become real <ha-card> elements after rendering (see
   _upgradeCards), so themes and card-mod reach them; the div rules are the
   fallback when ha-card is not available. */
.card{padding:16px;margin-bottom:16px;display:block}
div.card{position:relative;isolation:isolate}
div.card::before{content:"";position:absolute;inset:0;z-index:-1;border-radius:inherit;pointer-events:none;background:var(--ha-card-glass-tint,transparent);box-shadow:var(--ha-card-glass-inset-shadow,none);-webkit-backdrop-filter:var(--ha-card-backdrop-filter,none);backdrop-filter:var(--ha-card-backdrop-filter,none)}
div.card{background:var(--ha-card-background,var(--raised));border-radius:var(--ha-card-border-radius,12px);border:var(--ha-card-border-width,1px) solid var(--ha-card-border-color,var(--divider-color,var(--line)));box-shadow:var(--ha-card-box-shadow,none)}
h2{font-size:18px;font-weight:700;margin:0 0 12px}h3{font-size:15px;font-weight:500;margin:16px 0 8px}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
input,select,textarea{font:inherit;color:var(--ink);background:var(--ha-color-form-background,var(--surface));border:1px solid var(--line);border-radius:6px;padding:8px 10px;min-height:20px}
input:focus,select:focus{outline:2px solid var(--petrol);outline-offset:1px}
input[type=number]{width:110px}
input[type=checkbox]{accent-color:var(--petrol);width:18px;height:18px;min-height:0;padding:0}
button.b{font:inherit;cursor:pointer;border-radius:12px;padding:8px 14px;border:1px solid var(--line);background:var(--raised);color:var(--ink)}
button.p{background:var(--petrol);color:var(--on-petrol);border-color:var(--petrol);font-weight:500}
button.d{color:var(--alarm);border-color:var(--alarm)}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;font-weight:500;color:var(--muted);font-size:13px;padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:8px;border-bottom:1px solid var(--surface);vertical-align:middle}
tr.click{cursor:pointer}tr.click:hover{background:color-mix(in srgb,var(--ink) 6%,transparent)}
.hb{height:6px;border-radius:999px;background:var(--surface);width:90px;display:inline-block;vertical-align:middle;margin-right:6px;border:1px solid var(--line)}
.hb i{display:block;height:6px;border-radius:999px}
.tag{font-size:12px;padding:2px 10px;border-radius:999px;white-space:nowrap;border:1px solid currentColor}
.t-ok{color:var(--petrol-text)}
.due{font-weight:500;background:color-mix(in srgb,var(--amber) 25%,transparent);color:var(--ink);border-radius:999px;padding:0 6px}
.t-weak{color:var(--ink);background:color-mix(in srgb,var(--amber) 25%,transparent);border-color:var(--amber)}
.t-run{color:var(--on-petrol);background:var(--petrol);border-color:var(--petrol)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
label.f{display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--muted)}
details.fold{border:1px solid var(--line);border-radius:10px;margin:10px 0;padding:0 12px}
details.fold>summary{cursor:pointer;padding:12px 0;display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;list-style:none}
details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary::before{content:"›";display:inline-block;width:12px;color:var(--muted);transition:transform .15s}
details.fold[open]>summary::before{transform:rotate(90deg)}
details.fold>summary b{font-weight:500;font-size:15px;color:var(--ink)}
details.fold>summary .muted{font-size:13px}
details.fold[open]>.grid{padding-bottom:12px}
.card>details.sfold{border:none;margin:0;padding:0}
details.sfold>summary{padding:2px 0}
details.sfold>summary b{font-size:18px}
details.sfold[open]>summary{margin-bottom:8px}
.plugbox{max-width:560px;display:flex;flex-direction:column;gap:12px}
.pq{position:relative}
.pq input{width:100%;box-sizing:border-box}
.pql{position:absolute;left:0;right:0;top:calc(100% + 4px);z-index:5;background:var(--card-background-color,var(--surface));border:1px solid var(--line);border-radius:8px;box-shadow:0 4px 16px rgba(0,0,0,.15);max-height:320px;overflow:auto}
.pql button{display:flex;flex-direction:column;align-items:flex-start;width:100%;background:none;border:none;border-bottom:1px solid var(--line);padding:8px 10px;font:inherit;color:var(--ink);text-align:left;cursor:pointer}
.pql button:hover{background:var(--raised)}
.pql button span{font-size:12px;color:var(--muted)}

.device-reset{background:var(--raised);color:var(--ink);border:1px solid var(--line);border-radius:16px;width:min(420px,90vw);max-height:90dvh;overflow:auto;overflow-wrap:anywhere}
.device-reset::backdrop{background:#0008}
.device-reset .confirm-row{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.device-reset .b{white-space:normal;min-height:48px;min-width:0;width:100%;margin-top:10px;overflow-wrap:anywhere}
.device-reset .confirm-space{min-height:115px}
.device-reset label[hidden]{display:none}
.msg{padding:10px 12px;border-radius:12px;margin-bottom:12px;font-size:14px;border:1px solid var(--line);background:var(--raised)}
.top #feedback{position:absolute;top:calc(100% + 6px);left:50%;transform:translateX(-50%);width:max-content;max-width:90%;overflow-wrap:anywhere;box-shadow:0 2px 8px #0002;pointer-events:none}
.top #feedback button{pointer-events:auto}
.hint{color:var(--alarm);font-size:13px;margin-top:4px;max-width:132px}
.hint:empty{display:none}
.msg.err{color:var(--alarm);border-color:var(--alarm)}
.msg.ok{color:var(--petrol-text);border-color:var(--petrol)}
.msg.warn{border-color:var(--amber)}
.muted{color:var(--muted);font-size:13px}
.rule{font-size:12px;color:var(--muted)}
.man{font-size:12px;color:var(--petrol-text);font-weight:500}
.rem{padding:10px 0;border-bottom:1px solid var(--surface)}
.chk{display:flex;gap:8px;align-items:center;padding:4px 0}
ol.order{padding-left:22px;margin:6px 0}ol.order li{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:2px 0}ol.order li>span{min-width:140px}ol.order .chk{margin-right:auto}
ul.progs{padding-left:18px}.prog{border-top:1px solid var(--line, rgba(127,127,127,.25));padding-top:6px;margin-top:8px}
code,pre{font-family:"Roboto Mono",ui-monospace,"SFMono-Regular",Consolas,monospace;font-size:14px}
@media(max-width:700px){.hide-s{display:none}}
.fbar input[data-f="q"]{width:200px}
.fbar .sp{flex:1}
.group-head{box-sizing:border-box;width:100%;display:flex;align-items:center;flex-wrap:wrap;gap:8px 14px;padding:12px;margin-top:10px;background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:12px;text-align:left;cursor:pointer;font:inherit}
.group-title{flex:1;min-width:120px;overflow-wrap:anywhere;font-weight:600}
.counts{display:flex;gap:12px;flex-wrap:wrap}
.count{display:inline-flex;align-items:center;gap:5px;font-variant-numeric:tabular-nums}
.count::before{content:"";height:10px;width:10px;border-radius:50%;background:var(--dot)}
.count.normal{--dot:#24864c}.count.limited{--dot:#d2ad12}.count.check{--dot:#dd7617}.count.retire{--dot:#ca3636}.count.unknown{--dot:#858990}
.group-tools button.b{min-height:44px;flex:1 1 auto;padding:8px}
@media(min-width:701px){.group-tools button.b{flex:none}}
@media(max-width:600px){.counts{width:100%;justify-content:space-between}.group-tools button.b:first-child{flex-basis:100%}}
.sortbar select{max-width:100%;min-width:0}
.sortbar select,.sortbar button.b{min-height:44px}
@media(max-width:600px){.sortbar label{width:100%}.sortbar select{flex:1;width:0}.sortbar button.b{padding:8px}}
.lst{display:none}
.ci{display:flex;gap:12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}
.ci-m{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px;font-size:14px}
.ci-d{font-size:13px}
@media(max-width:700px){
  .tbl{display:none}.lst{display:block}
  .fbar input[data-f="q"]{flex:1 1 100%;width:auto}
  .fbar select{flex:1 1 100%;min-width:0}
  .fbar .sp{display:none}
  .fbar button{flex:1 1 40%}
  .wrap{padding:12px}
  /* editable and history tables become one box per row */
  table.stack,table.stack tbody{display:block}
  table.stack tr:first-child{display:none}
  table.stack tr{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px 12px;border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:10px}
  table.stack td{display:block;border:none;padding:0;min-width:0}
  table.stack td[data-label]::before{content:attr(data-label);display:block;font-size:12px;color:var(--muted);margin-bottom:2px}
  .hint{max-width:none}
  table.stack td.act,table.stack td.full{grid-column:1/-1}
  table.stack input,table.stack select{width:100% !important;box-sizing:border-box}
}
`;

const DRAFT_FIELDS = "input[data-r],select[data-r],input[data-set],input[data-chem],input[data-n],input[data-u],input[data-b],input[data-care]";
const changedField = (node) => {
  if (node.type === "checkbox") return node.checked !== node.defaultChecked;
  if (node.type === "number" && Number.isNaN(parseFloat(node.defaultValue))) return node.value !== "";
  const initial = node.tagName === "SELECT" ? [...node.options].find((o) => o.defaultSelected)?.value : node.defaultValue;
  return node.value !== (initial ?? node.value);
};
// a cycle or break-in counts as a capacity test: say where the value is from
const testSource = (t) => !t ? "" : ({ cycle: ` (${T("Zyklus")})`, breakin: ` (${T("Break-in")})` })[t.source] || "";

class MC3000Panel extends HTMLElement {
  constructor() {
    super();
    this._tab = "control";
    this._sort = {key:"code",desc:false};
    this._filter = { q: "", model: "", state: "" };
    this._grouped = true;
    this._closedGroups = new Set();
    this._picked = new Set();
    this._chargers = [];
    this.attachShadow({ mode: "open" });
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
    // folds of "Programme & Regeln" stay open or closed over re-renders
    this.shadowRoot.addEventListener(
      "toggle",
      (e) => {
        const k = e.target?.dataset?.fold;
        if (!k) return;
        const fields = e.target.querySelector("#device-fields");
        if (fields && e.target.open && !fields.original) this._deviceSettings();
        const set = k.startsWith("s:") ? (this._folds ||= new Set()) : this._openChem;
        if (!set) return;
        if (e.target.open) set.add(k);
        else set.delete(k);
      },
      true
    );
    this.shadowRoot.addEventListener("input", (e) => this._input(e));
    this.shadowRoot.addEventListener("change", (e) => this._input(e));
  }
  connectedCallback() {
    if (this._hass) this._connect();
  }
  disconnectedCallback() {
    this._closeReset();
    this._connection?.removeEventListener?.("ready", this._onReady);
    this._connection = null;
    this._loadingKey = this._detailKey = null;
  }
  _connect() {
    this._connection?.removeEventListener?.("ready", this._onReady);
    this._connection = this._hass.connection;
    this._onReady = () => {
      // HA restores live subscriptions itself. Reload one-shot views only.
      if (!["control","manual"].includes(this._tab)) this._load(true);
    };
    this._connection?.addEventListener?.("ready", this._onReady);
    this._load(true);
    this._findChargers();
  }

  /* ------------------------------------------------- several chargers */
  async _findChargers(load = true) {
    // The card may report its list first. The remembered choice counts then too.
    this._finding = (this._finding || 0) + 1;
    const found = await this._hass.callWS({type: `${D}/chargers`}).catch(() => null);
    this._finding--;
    const chargers = found?.chargers || this._chargers; // no answer: nothing changes
    if (chargers.length < 2) return this._setChargers(chargers, load);
    let last = null;
    try { last = localStorage.getItem(CHARGER_KEY); } catch { /* not remembered */ }
    const ready = chargers.filter((c) => c.loaded);
    // The one in view stays, also while it restarts: nobody shall operate
    // another charger without having chosen it.
    const pick = (chargers.find((c) => c.entry_id === this._entry) || chargers.find((c) => c.entry_id === last) || ready[0] || chargers[0]).entry_id;
    // the first one is shown already
    const shown = this._entry || chargers[0].entry_id;
    this._entry = pick;
    this._setChargers(chargers);
    if (pick !== shown) {
      this._card = null;
      if (load) this._load(true);
    }
  }
  async _isGone() {
    const gone = this._entry;
    await this._findChargers(false);
    return this._entry !== gone;
  }
  _setChargers(list, load = true) {
    // a second one was added: without a choice the first one is in view
    if (list.length > 1 && !this._entry && !this._finding) this._entry = list[0].entry_id;
    if (list.length < 2 && this._entry) {
      this._entry = undefined;
      if (this._chargers.length > 1) this._card = null; // the one in view may be the deleted one
      if (load && !this._card && this._tab === "control") {
        this._chargers = list;
        return this._load(true);
      }
    }
    this._chargers = list;
    this._fillChargers();
  }
  _fillChargers() {
    const box = this.shadowRoot.getElementById("chargers");
    if (!box) return;
    const html = this._chargers.length < 2 ? "" : this._chargers.map((c) => {
      const parts = [];
      if (c.running) parts.push(["run", T(c.running === 1 ? "1 Schacht läuft" : "{n} Schächte laufen", {n: c.running})]);
      if (!c.loaded) parts.push(["bad", T("nicht bereit")]);
      else if (!c.connected) parts.push([c.running ? "bad" : "", T("nicht verbunden")]);
      if (c.errors) parts.push(["bad", T(c.errors === 1 ? "1 Fehlermeldung" : "{n} Fehlermeldungen", {n: c.errors})]);
      if (!parts.length) parts.push(["", T("bereit")]);
      const on = c.entry_id === this._entry;
      return `<button class="${on ? "on" : ""}" aria-pressed="${on}" data-a="charger" data-k="${esc(c.entry_id)}"><b>${esc(c.name)}</b><small>${parts.map(([kind, text]) => `<span class="${kind}">${esc(text)}</span>`).join(" · ")}</small></button>`;
    }).join("");
    if (box.dataset.html === html) return; // keeps the focus while values arrive
    const focus = box.contains(this.shadowRoot.activeElement) && this.shadowRoot.activeElement.dataset.k;
    box.dataset.html = html;
    box.innerHTML = html;
    if (focus) box.querySelector(`[data-k="${CSS_ESC(focus)}"]`)?.focus({preventScroll: true});
  }
  _chargerBox() {
    if (this._edit || !["control", "settings"].includes(this._tab)) return "";
    const name = this._chargers.find((c) => c.entry_id === this._entry)?.name;
    return `<div class="chargers" id="chargers" role="group" aria-label="${esc(T("Ladegerät"))}"></div>${this._tab === "settings" && name && this._chargers.length > 1
      ? `<p class="muted">${esc(T("Steckdose, Geräteeinstellungen und Zurücksetzen gelten für „{name}“, alles andere für alle Ladegeräte.", {name}))}</p>` : ""}`;
  }
  set hass(h) {
    const changed = !this._hass || this._connection !== h.connection;
    const language = this._lastLanguage;
    this._hass = h;
    this._lastLanguage = this._language();
    if (language !== this._language()) {
      const code = this._language();
      if (isGerman(code)) {
        LANG = this._tr = GERMAN;
        clearTimeout(this._trWait);
        this._trWait = null;
      }
      else {
        // show nothing for a moment instead of German first
        clearTimeout(this._trWait);
        this._trWait = setTimeout(() => { this._trWait = null; if (this.isConnected) this._render(); }, 3000);
        loadTranslator(code).then((tr) => {
          if (this._language() !== code) return;
          LANG = this._tr = tr;
          clearTimeout(this._trWait);
          this._trWait = null;
          if (this.isConnected) this._render();
        });
      }
    }
    if (language !== this._language() || changed) this._closeReset();
    if (language !== this._language() && this._tab === "manual") {
      this._manual = null;
      if (!changed && this.isConnected) this._render();
    }
    const label = this.shadowRoot.querySelector('[data-a="tab"][data-k="manual"]');
    if (label && language !== this._language()) label.textContent = this._t("Anleitung");
    if (!changed && language !== this._language() && this._tab === "settings") this._load(true);
    if (this._card) this._card.hass = h;
    if (changed && this.isConnected) this._connect();
  }
  set panel(p) {} // set by Home Assistant, nothing in it is needed
  set narrow(n) {
    this._narrow = n;
  }
  _ws(type, extra = {}) {
    const m = { type: `${D}/${type}`, ...extra };
    if (this._entry && !type.startsWith("notify")) m.entry_id = this._entry;
    return this._hass.callWS(m);
  }
  async _load(reconnect = false) {
    const tab = this._tab;
    const key = this._loadingKey = Symbol();
    this._detailKey = null;
    this._err = null;
    if (tab === "control" || tab === "manual") return this._render();
    const edit = this._edit;
    const keep = (reconnect && !!(edit || this._cfg || this._rem)) || (this._saving && !!edit);
    this._loading = !keep;
    this._syncBlocked = keep;
    if (!keep) this._render();
    try {
      const [cells, cfg, rem, svc, sort, groups] = await Promise.all([
        tab === "cells" && this._ws("cells", {compact:true}),
        tab !== "rem" && this._ws("config_get", {view:tab}),
        tab === "rem" && this._ws("reminders"),
        tab === "settings" && this._ws("notify_services"),
        tab === "cells" && this._readSort(),
        tab === "cells" && this._readGroups(),
      ]);
      if (key !== this._loadingKey) return;
      if (cells) {
        this._sortError = sort ? "" : T("Sortierung konnte nicht geladen werden.");
        if (sort) this._sort = sort;
        this._groupError = groups ? "" : T("Ansicht konnte nicht geladen werden.");
        if (groups) {
          this._grouped = groups.grouped;
          this._closedGroups = groups.closed;
        }
        this._cells = cells.cells;
        const known = new Set(this._cells.map(c => c.code));
        this._bulkConfirm = false;
        for (const code of this._picked) if (!known.has(code)) this._picked.delete(code);
        this._active = cells.active;
        this._activeAt = cells.active_at || {};
      }
      if (cfg) this._cfg = cfg;
      if (rem) {
        this._care = rem;
        this._rem = rem.reminders;
        this._remCount = this._rem.length;
      }
      if (svc) this._svc = svc.services;
    } catch (e) {
      if (key !== this._loadingKey) return;
      // the charger in view was deleted meanwhile: go on with another one
      if (this._entry && !keep) {
        const gone = await this._isGone();
        if (key !== this._loadingKey) return; // another tab was opened meanwhile
        if (gone) return this._load();
      }
      if (keep) return this._syncError(e.message);
      this._err = e.message;
    }
    this._loading = false;
    if (reconnect && edit && this._edit === edit && !this._err) return this._openEditor(edit.cell.code, edit);
    this._syncBlocked = false;
    // Keep unsaved settings on reconnect, including selections keyed by service.
    const inputs = () => this.shadowRoot.querySelectorAll(DRAFT_FIELDS);
    const id = node => JSON.stringify([node.dataset, node.dataset.set && node.value]);
    const drafts = new Map();
    if (reconnect) {
      for (const node of inputs()) {
        if (changedField(node)) drafts.set(id(node), node.type === "checkbox" ? node.checked : node.value);
      }
      if (!this._typesDirty) { this._types = null; this._typesError = ""; }
      if (!this._plugDirty) this._plugBox = this._plugDraft = null;
    }
    this._render();
    if (drafts.size) for (const node of inputs()) {
      if (drafts.has(id(node))) node[node.type === "checkbox" ? "checked" : "value"] = drafts.get(id(node));
    }
  }
  // The notice floats over the page: in glass themes give it a solid colour.
  _solid(box) {
    const ctx = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d");
    const rgba = (color) => {
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = "#808080";
      ctx.fillStyle = color;
      ctx.fillRect(0, 0, 1, 1);
      return ctx.getImageData(0, 0, 1, 1).data;
    };
    box.style.background = "";
    if (rgba(getComputedStyle(box).backgroundColor)[3] === 255) return;
    const [r, g, b] = rgba(getComputedStyle(this).color);
    box.style.background = r * 0.299 + g * 0.587 + b * 0.114 > 140 ? "#1c1c1e" : "#ffffff";
  }
  _syncError(message) {
    this._syncBlocked = true;
    clearTimeout(this._mt);
    const box = this.shadowRoot.querySelector("#feedback");
    if (!box) return;
    box.hidden = false;
    box.className = "msg err";
    this._solid(box);
    box.innerHTML = `${esc(message)} ${esc(T("Änderungen bleiben im Formular."))} <button class="b" data-a="retry-load">${esc(T("Erneut laden"))}</button>`;
  }
  _flash(kind, text) {
    const box = this.shadowRoot.querySelector("#feedback");
    if (!box) return;
    box.className = "msg " + kind;
    this._solid(box);
    box.textContent = M(text); // also German messages from the integration
    box.hidden = false;
    clearTimeout(this._mt);
    this._mt = setTimeout(() => { box.hidden = true; }, kind === "err" ? 10000 : 5000);
  }
  _render() {
    if (this._trWait) return; // translation still loading
    this._closeReset();
    const tabs = [
      ["control", T("Lader")],
      ["cells", T("Akkus")],
      ["types", T("Akkutypen")],
      ["rules", T("Programme & Regeln")],
      ["rem", `${T("Erinnerungen")}${this._remCount ? " (" + this._remCount + ")" : ""}`],
      ["settings", T("Einstellungen")],
      ["manual", this._t("Anleitung")],
    ];
    let body = "";
    if (this._tab === "manual") body = `<div id="manual">${esc(this._t("Anleitung lädt …"))}</div>`;
    else if (this._err) body = `<div class="msg err">${esc(this._err)}</div>`;
    else if (this._loading) body = `<p class="muted">${esc(T("Lade …"))}</p>`;
    else if (this._tab === "control" && !this._edit) body = `<div id="ctl"></div>`;
    else if (this._edit) body = this._editor();
    else if (this._tab === "cells") body = this._cellsTab();
    else if (this._tab === "types") body = this._typesTab();
    else if (this._tab === "rules") body = this._rulesTab();
    else if (this._tab === "rem") body = this._remTab();
    else body = this._settingsTab();
    if (this._tab !== "manual") this._manual = null;
    const feedback = '<div id="feedback" role="status" hidden></div>';
    this.shadowRoot.innerHTML = `<style>${CSS}</style>
      <div class="top"><div class="tabs">${this._narrow ? `<button class="menu" data-a="menu" aria-label="${esc(T("Menü"))}">☰</button>` : ""}${tabs
        .map(([k, l]) => `<button class="${this._tab === k && !this._edit ? "on" : ""}" data-a="tab" data-k="${k}">${esc(l)}</button>`)
        .join("")}</div>${feedback}</div>
      <div class="wrap"${this._saving && this._edit ? " inert" : ""}>${this._chargerBox()}${body}</div>`;
    this._fillChargers();
    const manual = this.shadowRoot.getElementById("manual");
    if (manual) {
      this.shadowRoot.querySelector(".tabs .on").scrollIntoView({block: "nearest", inline: "nearest"});
      this._showManual(manual);
      return;
    }
    this._foldSettings();
    this._upgradeCards();
    this._mountCard();
    this._mountPlugForm();
  }

  // the guide exists in German and English; other languages read the English one
  _englishGuide() {
    return !isGerman(this._language());
  }
  get _L() {
    return isGerman(this._language()) ? GERMAN : this._tr || GERMAN;
  }
  _t(text, args = null, context = null) {
    return this._L.t(text, args, context);
  }
  _message(text) {
    return this._L.msg(text);
  }
  async _showManual(slot) {
    try {
      const url = new URL(this._englishGuide() ? "./mc3000-manual.en.js" : "./mc3000-manual.js", import.meta.url);
      url.search = new URL(import.meta.url).search;
      const { mountManual } = await import(url.href);
      if (slot !== this.shadowRoot.getElementById("manual")) return;
      if (this._manual) {
        slot.replaceChildren(this._manual);
      } else {
        this._manual = document.createElement("section");
        slot.replaceChildren(this._manual);
        mountManual(this._manual);
        this._upgradeCards();
      }
    } catch (error) {
      slot.textContent = this._t("Anleitung konnte nicht geladen werden. Lade die Seite neu.");
      console.error("MC3000", error);
    }
  }

  // Settings: every card folds, closed by default; open ones stay open.
  _foldSettings() {
    if (this._tab !== "settings" || this._edit) return;
    if (!this._folds) this._folds = new Set();
    for (const card of this.shadowRoot.querySelectorAll(".wrap > .card")) {
      const h2 = card.querySelector(":scope > h2");
      if (!h2) continue;
      const key = `s:${h2.textContent}`;
      const d = document.createElement("details");
      d.className = "fold sfold";
      d.dataset.fold = key;
      d.open = this._folds.has(key);
      const sum = document.createElement("summary");
      sum.innerHTML = `<b>${esc(h2.textContent)}</b>`;
      d.appendChild(sum);
      h2.remove();
      while (card.firstChild) d.appendChild(card.firstChild);
      card.appendChild(d);
    }
  }

  // Smart plug: three search fields (switch, power, energy) that search the
  // entities of Home Assistant by name, entity id, device and area. Picking
  // the switch fills power and energy only when the device has exactly one
  // fitting sensor. The box is kept over re-renders.
  _mountPlugForm() {
    const slot = this.shadowRoot.getElementById("plugform");
    if (!slot) return;
    const s = this._cfg?.settings || {};
    if (!this._plugDraft) this._plugDraft = { plug_switch: s.plug_switch || "", plug_power: s.plug_power || "", plug_energy: s.plug_energy || "" };
    if (!this._plugBox) {
      const box = document.createElement("div");
      box.className = "plugbox";
      const field = (key, label, ph) => `<label class="f">${esc(T(label))}
          <div class="pq" data-k="${key}"><input class="pqi" type="search" autocomplete="off" placeholder="${esc(T(ph))}"><div class="pql" hidden></div></div></label>`;
      box.innerHTML = `${field("plug_switch", "Steckdose oder Schalter", "Name, Raum oder Entität suchen")}
        ${field("plug_power", "Leistung (optional)", "Sensor suchen")}
        ${field("plug_energy", "Energie (optional)", "Sensor suchen")}
        <p class="muted pnote"></p>`;
      box.querySelectorAll(".pq").forEach((pq) => {
        const key = pq.dataset.k;
        const inp = pq.querySelector("input");
        const list = pq.querySelector(".pql");
        const stop = (e) => e.stopPropagation(); // the panel's own input handler must not see these
        inp.addEventListener("input", (e) => {
          stop(e);
          if (!inp.value.trim()) this._plugSet(key, ""); // emptied: nothing chosen
          this._plugShowMatches(key, inp.value);
        });
        inp.addEventListener("change", stop);
        inp.addEventListener("focus", () => this._plugShowMatches(key, inp.value === this._plugName(this._plugDraft[key]) ? "" : inp.value));
        inp.addEventListener("keydown", (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            const first = list.querySelector("button");
            // only from a visible list for a typed search, never "the first of all"
            if (first && !list.hidden && inp.value.trim()) this._plugPick(key, first.dataset.e);
          } else if (e.key === "Escape") list.hidden = true;
        });
        inp.addEventListener("blur", () =>
          setTimeout(() => {
            list.hidden = true;
            inp.value = this._plugName(this._plugDraft[key]); // back to the chosen one
          }, 150)
        );
        list.addEventListener("mousedown", (e) => e.preventDefault());
        list.addEventListener("click", (e) => {
          stop(e);
          const b = e.target.closest("button[data-e]");
          if (b) this._plugPick(key, b.dataset.e);
        });
      });
      this._plugBox = box;
      this._plugFill();
    }
    slot.appendChild(this._plugBox);
  }

  _plugName(eid) {
    if (!eid) return "";
    return this._hass.states[eid]?.attributes.friendly_name || eid;
  }

  _plugFill() {
    this._plugBox.querySelectorAll(".pq").forEach((pq) => (pq.querySelector("input").value = this._plugName(this._plugDraft[pq.dataset.k])));
    this._plugBox.querySelector(".pnote").textContent = this._plugNote || "";
  }

  _plugSet(key, eid) {
    this._plugDirty = true;
    this._plugDraft = { ...this._plugDraft, [key]: eid };
  }

  _isSensor(st, cls, units) {
    return st.entity_id.startsWith("sensor.") && (st.attributes.device_class === cls || units.includes(st.attributes.unit_of_measurement));
  }

  _plugCandidates(key) {
    const h = this._hass;
    const test = {
      plug_switch: (st) => st.entity_id.startsWith("switch.") && h.entities?.[st.entity_id]?.platform !== D,
      plug_power: (st) => this._isSensor(st, "power", ["W", "kW"]),
      plug_energy: (st) => this._isSensor(st, "energy", ["Wh", "kWh"]),
    }[key];
    const plugDev = h.entities?.[this._plugDraft.plug_switch]?.device_id;
    return Object.values(h.states)
      .filter(test)
      .map((st) => {
        const ent = h.entities?.[st.entity_id] || {};
        const dev = ent.device_id ? h.devices?.[ent.device_id] : null;
        const area = h.areas?.[ent.area_id || dev?.area_id]?.name || "";
        return {
          e: st.entity_id,
          name: st.attributes.friendly_name || st.entity_id,
          sub: [area, dev && (dev.name_by_user || dev.name)].filter(Boolean).join(" · "),
          // plugs first; sensors of the chosen plug first
          top: key === "plug_switch" ? st.attributes.device_class === "outlet" : !!plugDev && ent.device_id === plugDev,
        };
      });
  }

  _plugShowMatches(key, q) {
    const list = this._plugBox.querySelector(`.pq[data-k="${key}"] .pql`);
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const hits = this._plugCandidates(key)
      .filter((c) => words.every((w) => `${c.name} ${c.e} ${c.sub}`.toLowerCase().includes(w)))
      .sort((a, b) => b.top - a.top || a.name.localeCompare(b.name))
      .slice(0, 8);
    list.innerHTML = hits.length
      ? hits.map((c) => `<button type="button" data-e="${esc(c.e)}"><b>${esc(c.name)}</b><span>${esc(c.e)}${c.sub ? ` · ${esc(c.sub)}` : ""}</span></button>`).join("")
      : `<div class="muted" style="padding:8px 10px">${esc(T("Nichts gefunden"))}</div>`;
    list.hidden = false;
  }

  // the one sensor of a kind on the plug's device, or "" if none or unclear
  _plugGuess(eid) {
    const h = this._hass;
    const dev = h.entities?.[eid]?.device_id;
    if (!dev) return { power: "", energy: "", note: T("Der Schalter gehört zu keinem Gerät. Leistung und Energie bitte selbst wählen, falls vorhanden.") };
    const sib = Object.values(h.entities || {})
      .filter((x) => x.device_id === dev && h.states[x.entity_id])
      .map((x) => h.states[x.entity_id]);
    const power = sib.filter((st) => this._isSensor(st, "power", ["W", "kW"]));
    let energy = sib.filter((st) => this._isSensor(st, "energy", ["Wh", "kWh"]));
    // several counters: clear only if exactly one is a lifetime counter
    if (energy.length > 1) {
      const total = energy.filter((st) => st.attributes.state_class === "total_increasing");
      if (total.length === 1) energy = total;
    }
    const part = (list, none, many) => (list.length === 1 ? "" : list.length ? T(many, { n: list.length }) : T(none));
    const notes = [part(power, "keine Leistungsmessung", "{n} Leistungssensoren, bitte wählen"), part(energy, "kein Energiezähler", "{n} Energiezähler, bitte wählen")].filter(Boolean);
    return {
      power: power.length === 1 ? power[0].entity_id : "",
      energy: energy.length === 1 ? energy[0].entity_id : "",
      note: notes.length ? T("Am Gerät: {notes}.", { notes: notes.join(", ") }) : T("Leistung und Energie am Gerät gefunden und eingetragen."),
    };
  }

  _plugPick(key, eid) {
    const changed = this._plugDraft[key] !== eid;
    this._plugSet(key, eid);
    if (key === "plug_switch" && changed) {
      // another plug: its sensors replace the old ones, filled only when clear
      const g = this._plugGuess(eid);
      this._plugDraft = { ...this._plugDraft, plug_power: g.power, plug_energy: g.energy };
      this._plugNote = g.note;
    }
    this._plugBox.querySelectorAll(".pql").forEach((l) => (l.hidden = true));
    this._plugFill();
  }

  // Turn the rendered card boxes into <ha-card> so the theme (and card-mod
  // rules of glass themes) style them like every other card.
  _upgradeCards() {
    if (!customElements.get("ha-card")) return;
    this.shadowRoot.querySelectorAll("div.card").forEach((div) => {
      const card = document.createElement("ha-card");
      for (const at of div.attributes) card.setAttribute(at.name, at.value);
      card.append(...div.childNodes);
      div.replaceWith(card);
    });
  }

  _mountCard() {
    const slot = this.shadowRoot.getElementById("ctl");
    if (!slot) return;
    if (!customElements.get("mc3000-card")) {
      slot.innerHTML = `<p class="muted">${esc(T("Die Ladersteuerung lädt noch. Falls sie nicht erscheint, Seite neu laden."))}</p>`;
      customElements.whenDefined("mc3000-card").then(() => this._render());
      return;
    }
    if (!this._card) {
      this._card = document.createElement("mc3000-card");
      this._card.addEventListener("reminder-count", ({detail}) => {
        this._remCount = detail;
        const button = this.shadowRoot.querySelector('[data-a="tab"][data-k="rem"]');
        if (button) button.textContent = detail ? `${T("Erinnerungen")} (${detail})` : T("Erinnerungen");
      });
      this._card.addEventListener("chargers", ({detail}) => detail ? this._setChargers(detail) : this._findChargers());
      this._card.setConfig({ panel:true, ...(this._entry ? { entry_id: this._entry } : {}) });
    }
    slot.appendChild(this._card);
    this._card.hass = this._hass;
  }

  _chemOn(key) {
    return (this._cfg?.settings?.chemistries || ["ni", "li"]).includes(key);
  }

  // numbered types; for new cells only switched-on chemistries, for lists
  // also switched-off ones as long as cells of them exist
  _models(forList = false) {
    return (this._cfg?.types || []).filter((t) => t.numbered !== false && (this._chemOn(t.chemistry) || (forList && t.used > 0)));
  }

  /* ------------------------------------------------------------- types */
  _typesTab() {
    if (!this._types) this._types = JSON.parse(JSON.stringify(this._cfg.types));
    const chems = this._cfg.chem_labels || {};
    let h = `<div class="card"><h2>${esc(T("Akkutypen"))}</h2>
      <p class="muted">${esc(T("Das Kürzel steht auf dem Aufkleber vor der Nummer, z. B. EneAA07. Endet es auf eine Ziffer, kommt ein Bindestrich dazu: LaddaAA2450-07. Die Kapazität ist der Startwert für neue Akkus dieses Typs. Typen, zu denen es schon Akkus gibt, lassen sich umbenennen, aber nicht löschen und nicht im Kürzel oder Akkuchemie ändern."))}</p>
      <p class="muted">${esc(T("„NiMH (Eneloop-Typ)“ ist für Akkus mit geringer Selbstentladung wie Eneloop und LADDA, „NiMH“ für herkömmliche NiMH-Akkus."))}</p>
      <p class="muted">${esc(T("Max. Ladestrom aus dem Datenblatt begrenzt alle Ladestufen (der MC3000 schafft höchstens 3000 mA). Testende ist die Spannung, bis zu der der Kapazitätstest entlädt. Leer lassen heißt: Wert aus „Programme & Regeln“."))}</p>
      <table class="stack"><tr><th>${esc(T("Kürzel"))}</th><th>${esc(T("Bezeichnung"))}</th><th>${esc(T("Akkuchemie"))}</th><th>${esc(T("Kapazität (mAh)"))}</th><th>${esc(T("Max. Ladestrom (mA)"))}</th><th>${esc(T("Testende (mV)"))}</th><th>${esc(T("Akkus"))}</th><th></th></tr>`;
    const groups = this._cfg.chem_groups || {};
    this._types.forEach((t, i) => {
      const used = t.used > 0;
      // a switched-off chemistry stays listed while cells of it exist; new
      // or unused types of it are hidden (and kept when saving)
      if (!used && groups[t.chem] && !this._chemOn(groups[t.chem])) return;
      h += `<tr>
        <td data-label="${esc(T("Kürzel"))}"><input data-t="${i}.key" value="${esc(t.key)}" style="width:110px" aria-describedby="kh${i}" ${used ? "disabled" : ""}><div class="hint" id="kh${i}" role="status">${esc(used ? "" : this._keyProblem(t.key))}</div></td>
        <td data-label="${esc(T("Bezeichnung"))}"><input data-t="${i}.label" value="${esc(TN(t.label))}" style="width:150px"></td>
        <td data-label="${esc(T("Akkuchemie"))}" class="full"><select data-t="${i}.chem" ${used ? "disabled" : ""}>${Object.entries(chems)
          .filter(([k]) => k === t.chem || this._chemOn(groups[k]))
          .map(([k, l]) => `<option value="${k}" ${t.chem === k ? "selected" : ""}>${esc(M(l))}</option>`)
          .join("")}</select></td>
        <td data-label="${esc(T("Kapazität (mAh)"))}"><input type="number" step="10" min="0" data-t="${i}.mah" value="${t.mah}" style="width:80px"></td>
        <td data-label="${esc(T("Max. Ladestrom (mA)"))}"><input type="number" data-t="${i}.max_ma" value="${t.max_ma ?? ""}" placeholder="3000" style="width:80px"></td>
        <td data-label="${esc(T("Testende (mV)"))}"><input type="number" data-t="${i}.test_cut_mv" value="${t.test_cut_mv ?? ""}" placeholder="${esc(T("Regel"))}" style="width:80px"></td>
        <td data-label="${esc(T("Akkus"))}">${t.used || 0}${t.numbered === false ? ` <span class="muted">${esc(T("(nur ohne Nr.)"))}</span>` : ""}</td>
        <td class="act"><button class="b" data-a="prog-open" data-i="${i}" aria-expanded="${this._progType === i}">${esc(T("Programme"))}${this._ownCount(t) ? ` ${esc(T("({n} eigene)", { n: this._ownCount(t) }))}` : ""}</button>
          ${used ? "" : `<button class="b d" data-a="type-del" data-i="${i}">${esc(T("Entfernen"))}</button>`}</td></tr>`;
    });
    h += `</table><div class="bar" style="margin-top:12px"><button class="b" data-a="type-add">${esc(T("Typ hinzufügen"))}</button>
      <span style="flex:1"></span><button class="b" data-a="types-reset">${esc(T("Verwerfen"))}</button><button class="b p" data-a="types-save">${esc(T("Speichern"))}</button></div>${
      this._progType == null || !this._types[this._progType] ? this._typesNote() : ""}</div>`;
    if (this._progType != null && this._types[this._progType]) h += this._programsCard(this._progType);
    const backup = this._cfg.override_backup || [];
    if (backup.length) {
      h += `<div class="card"><h2>${esc(T("Frühere Werte je Akku"))}</h2>
        <p class="muted">${esc(T("Bis Version 1.5 gab es feste Werte je Akku. Sie werden nicht mehr verwendet. Übertrage sie bei Bedarf in die Programme des Akkutyps. Die Liste bleibt, bis du sie löschst."))}</p>
        <table class="stack"><tr><th>${esc(T("Akku"))}</th><th>${esc(T("Akkutyp"))}</th><th>${esc(T("Kapazität (mAh)"))}</th><th>${esc(T("Programm"))}</th><th>${esc(T("Werte"))}</th></tr>`;
      for (const b of backup)
        h += `<tr><td data-label="${esc(T("Akku"))}">${esc(b.code)}</td><td data-label="${esc(T("Akkutyp"))}">${esc(b.model)}</td><td data-label="${esc(T("Kapazität (mAh)"))}">${esc(b.capacity_mah ?? "–")}</td>
          <td data-label="${esc(T("Programm"))}">${esc(PM(b.action_label))}</td><td data-label="${esc(T("Werte"))}">${Object.entries(b.values)
            .map(([k, v]) => `${esc(FIELD_LABEL[k] ? T(FIELD_LABEL[k]) : k)}: ${esc(v)}`).join(", ")}</td></tr>`;
      h += `</table><div class="bar" style="margin-top:12px">${this._backupConfirm
        ? `<span class="muted">${esc(T("Die Werte sind danach endgültig weg."))}</span><button class="b d" data-a="backup-clear-yes">${esc(T("Wirklich löschen"))}</button><button class="b" data-a="backup-clear-no">${esc(T("Abbrechen"))}</button>`
        : `<button class="b d" data-a="backup-clear">${esc(T("Liste löschen"))}</button>`}</div></div>`;
    }
    return h;
  }

  // Why a prefix cannot be used (as checked when saving), "" if it can.
  // Spaces around it do not matter, they are cut off.
  _keyProblem(value, saving = false) {
    const key = String(value ?? "").trim();
    if (!key) return saving ? T("Bitte ein Kürzel eingeben") : "";
    if (/\s/.test(key)) return T("Keine Leerzeichen erlaubt, nur Buchstaben und Ziffern");
    if (!/^[A-Za-z0-9]{1,12}$/.test(key)) return T("Nur Buchstaben (ohne Umlaute) und Ziffern, höchstens 12 Zeichen");
    if (/^\d/.test(key) && /\D/.test(key)) return T("Muss mit einem Buchstaben beginnen oder nur aus Ziffern bestehen");
    return "";
  }

  // Next to "Speichern": the top of the page may be out of view.
  _typesNote() {
    return `<div id="types-error" class="msg err" role="alert" ${this._typesError ? "" : "hidden"}>${esc(M(this._typesError || ""))}</div>${this._askBox()}`;
  }

  // mA a C value means for the type's capacity, capped like the sent value
  _progMa(t, key, v) {
    const ma = Math.max(50, Math.round((Number(v) * Number(t.mah)) / 50) * 50);  // sent in 50 mA steps
    const cap = key === "rate_c" ? Math.min(3000, Number(t.max_ma) || 3000) : 2000;
    return ma > cap ? T("{ma} mA, gesendet höchstens {cap} mA", { ma, cap }) : `${ma} mA`;
  }

  _ownCount(t) {
    return Object.values(t.programs || {}).filter((p) => p && p.values).length;
  }

  // F13: programs of one battery type (standard, own or not offered)
  _programsCard(i) {
    const t = this._types[i];
    const fns = t.functions || [];
    const progs = t.programs || {};
    const own = this._ownCount(t) > 0;
    const state = (k) => (progs[k]?.values ? "own" : progs[k]?.std || !own ? "std" : "off");
    const choices = { cycle_mode: RULE_CHOICES.cycle_mode, breakin_mode: RULE_CHOICES.breakin_mode };
    let h = `<div class="card" id="prog-card"><h2>${esc(T("Programme"))} · ${esc(TN(t.label) || t.key)}</h2>
      <p class="muted">${esc(T("Ohne eigenes Programm gelten alle Standardprogramme der Akkuchemie. Sobald es ein eigenes Programm gibt, bietet dieser Typ nur noch seine eigenen und die ausdrücklich übernommenen Standardprogramme an. Ein eigenes Programm übernimmt beim Anlegen die Werte des Standardprogramms und ändert sich danach nur, wenn du es bearbeitest. Ströme in C beziehen sich auf die Kapazität des einzelnen Akkus. Max. Ladestrom des Typs bleibt die Obergrenze."))}</p>`;
    if (fns.length === 0) h += `<p class="muted">${esc(T("Erst speichern, dann lassen sich Programme festlegen."))}</p>`;
    if (t.breakin_note) h += `<p class="muted">${esc(T("Break-in wird für diesen Akkutyp nicht angeboten."))} ${esc(M(t.breakin_note))}.</p>`;
    if (own) {
      const off = fns.filter((f) => state(f.key) === "off");
      if (off.length)
        h += `<div role="alert" class="msg warn">${esc(T(!t.used ? "Nicht angeboten: {list}." : t.used === 1 ? "Nicht angeboten für 1 Akku: {list}." : "Nicht angeboten für {n} Akkus: {list}.", { n: t.used, list: off.map((f) => PM(f.label)).join(", ") }))}${
          off.some((f) => f.key === "test") ? esc(T(" Ohne Kapazitätstest entfallen auch Testvorschlag und Test-Erinnerung.")) : ""}
          <button class="b" data-a="prog-adopt" data-i="${i}">${esc(T("Übrige Standardprogramme übernehmen"))}</button></div>`;
    }
    const sameChem = this._types.map((x, j) => [x, j]).filter(([x, j]) => j !== i && x.chem === t.chem && x.key);
    for (const f of fns) {
      const st = state(f.key);
      h += `<div class="prog"><h3>${esc(PM(f.label))}</h3><label class="f">${esc(T("Angebot"))}<select data-pm="${i}.${f.key}">
        <option value="std" ${st === "std" ? "selected" : ""}>${esc(T("Standardprogramm"))}</option>
        <option value="own" ${st === "own" ? "selected" : ""}>${esc(T("Eigenes Programm"))}</option>
        ${own ? `<option value="off" ${st === "off" ? "selected" : ""}>${esc(T("Nicht anbieten"))}</option>` : ""}</select></label>`;
      if (st === "own") {
        const p = progs[f.key];
        h += `<div class="grid"><label class="f">${esc(T("Name"))}<input maxlength="40" data-pn="${i}.${f.key}" value="${esc(p.name)}"></label>`;
        for (const fd of f.fields) {
          const v = p.values[fd.key] ?? "";
          h += choices[fd.key]
            ? `<label class="f">${esc(M(fd.label))}<select data-pf="${i}.${f.key}.${fd.key}">${Object.entries(choices[fd.key])
                .map(([cv, ct]) => `<option value="${cv}" ${Number(v) === Number(cv) ? "selected" : ""}>${esc(T(ct))}</option>`).join("")}</select></label>`
            : `<label class="f">${esc(M(fd.label))} <span class="muted">${num_de(fd.min)}–${num_de(fd.max)}${
                fd.key.endsWith("_c") && Number(t.mah) > 0 && v !== "" ? ` · ${esc(T("bei {mah} mAh {ma}", { mah: t.mah, ma: this._progMa(t, fd.key, v) }))}` : ""}</span><input type="number" step="any" data-pf="${i}.${f.key}.${fd.key}" value="${esc(v)}"></label>`;
        }
        if (f.key === "breakin") h += `<p class="muted">${esc(T("Ströme nach Norm IEC 61951 fest. Entladeschluss 1000 mV entspricht der Norm, einstellbar von 900 bis 1100 mV."))}</p>`;
        h += `</div><div class="bar">`;
        const targets = fns.filter((g) => g.key !== f.key);
        if (targets.length)
          h += `<label class="f">${esc(T("Als Vorlage für"))}<select data-pcopy="${i}.${f.key}"><option value="">–</option>${targets
            .map((g) => `<option value="${g.key}">${esc(PM(g.label))}</option>`).join("")}</select></label>`;
        if (sameChem.length)
          h += `<label class="f">${esc(T("Kopieren nach Akkutyp"))}<select data-ptype="${i}.${f.key}"><option value="">–</option>${sameChem
            .map(([x, j]) => `<option value="${j}">${esc(x.label || x.key)}</option>`).join("")}</select></label>`;
        h += `</div>`;
      }
      h += `</div>`;
    }
    return h + this._typesNote() + `<div class="bar" style="margin-top:12px"><span style="flex:1"></span><button class="b" data-a="prog-open" data-i="${i}">${esc(T("Schließen"))}</button><button class="b p" data-a="types-save">${esc(T("Speichern"))}</button></div></div>`;
  }

  /* ------------------------------------------------------------- cells */
  async _readSort() {
    const hass = this._hass;
    await this._sortWrite;
    try {
      const {value} = await hass.callWS({type:"frontend/get_user_data",key:SORT_KEY});
      return value && Object.hasOwn(SORTS,value.key) && typeof value.desc==="boolean"
        ? value : {key:"code",desc:false};
    } catch {
      return null;
    }
  }

  _changeSort(key,desc) {
    this._sort = {key,desc};
    this._bulkConfirm = false;
    this._sortError = "";
    this._render();
    const hass = this._hass, value = this._sort;
    // Keep rapid changes in order, even while leaving the tab.
    this._sortWrite = Promise.resolve(this._sortWrite).then(() =>
      hass.callWS({type:"frontend/set_user_data",key:SORT_KEY,value})
    ).catch(()=>{
      if (this._sort !== value) return;
      this._sortError = T("Sortierung nicht gespeichert. Prüfe die Verbindung und wähle erneut.");
      const note = this.shadowRoot.querySelector("#sort-error");
      if (note) note.textContent = this._sortError;
    });
  }

  _sortNote(c) {
    let text;
    if (this._sort.key === "used") text = c.last_used ? dt(c.last_used) : T("Noch kein Abschluss");
    if (this._sort.key === "mah") text = c.last_test && !c.last_test.estimated ? T("{mah} mAh gemessen", { mah: c.last_test.mah }) : T("Keine direkte Messung");
    if (this._sort.key === "level") text = T(LEVELS[c.level] || "Bewertung noch nicht möglich");
    return text ? `<div class="muted">${esc(text)}</div>` : "";
  }

  _capacityText(c) {
    const pct = percent(c);
    return pct.toLocaleString(LOC(),{maximumFractionDigits:1})+" %";
  }

  _status(c) {
    const running = c.code in (this._active || {});
    const state = c.weak ? "schwach" : !c.last_test ? "kein Test" : c.last_test.estimated ? "Schätzung" : "ok";
    return `<span style="display:inline-flex;flex-direction:column;gap:6px;align-items:start">
      ${running ? `<span class="tag t-run">${this._activeAt?.[c.code] ? esc(this._activeAt[c.code]) + " · " : ""}${esc(T("Schacht"))} ${this._active[c.code]+1}</span>` : ""}
      <span class="tag ${c.weak ? "t-weak" : state === "ok" ? "t-ok" : "muted"}">${esc(T(state))}</span></span>`;
  }

  _advice(c) {
    const a = c.advice;
    if (!a) return "";
    const ram = a.chemistry === "ram";
    const last = ram ? null : c.last_test;
    const fmt = n => n == null ? "–" : n.toLocaleString(LOC(),{maximumFractionDigits:2});
    const diff = (value,ref) => value && ref ? ` (${value>ref?"+":""}${fmt((value/ref-1)*100)} %)` : "";
    const [color,title,next] = {
      retire:["#ca3636",T("Ausmustern empfohlen"),T("Zwei niedrige Tests und wiederholt hoher Innenwiderstand sprechen für deutlichen Leistungsverlust. Nimm den Akku aus dem regulären Einsatz und gib ihn bei einer Batteriesammelstelle ab.")],
      check:["#dd7617",T("Nachprüfung empfohlen"),a.warning
        ? T("Prüfe die Kontakte. Vergleiche den Innenwiderstand bei ähnlicher Temperatur und ähnlichem Ladezustand.")
        : T("Bestätige den niedrigen Wert bei gleicher Temperatur und mit demselben Testprogramm, sofern der Akku intakt ist.")],
      limited:["#d2ad12",T("Eingeschränkt verwendbar"),T("Zwei vergleichbare Tests liegen unter der Grenze.") + (a.comparable_ir ? T(" Für Geräte mit geringer Last kommt eine intakte Zelle noch infrage.") : T(" Ohne Widerstandsvergleich lässt sich die Belastbarkeit nicht einschätzen."))],
      unknown:["#858990",T("Bewertung noch nicht möglich"),ram ? T("Für RAM gibt es keinen Kapazitätstest. Die Lademenge sagt nichts über die entnehmbare Kapazität aus.") :
        !last ? T("Ein direkt gemessener Kapazitätstest fehlt.") : last.estimated ? T("Eine Schätzung reicht für die Bewertung nicht aus.") : T("Für den Widerstandsvergleich fehlen Messwerte.")],
      normal:["#24864c",T("Unauffällig"),T("Die Messwerte geben derzeit keinen Hinweis auf Leistungsverlust. Das ist keine Freigabe für Hochstrombetrieb.")]
    }[a.level];
    const hint = {
      ni:T("Nach längerer Lagerung kann ein einzelner Test niedrig ausfallen."),
      nicd:T("Nach längerer Lagerung kann ein einzelner Test niedrig ausfallen."),
      life:T("Die Ruhespannung allein zeigt die Restkapazität nicht zuverlässig."),
      lto:T("Die Ruhespannung allein zeigt die Restkapazität nicht zuverlässig."),
      nizn:T("Vergleiche nur typgerechte NiZn-Tests."), naion:T("Vergleiche nur typgerechte Na-Ion-Tests.")
    }[a.chemistry];
    const info = {
      current:T("Mindestens ein Strom weicht um mehr als 10 % ab. Die beiden Tests sind nur eingeschränkt vergleichbar."),
      settings:T("Die Programmeinstellungen unterscheiden sich. Die beiden Tests sind nur eingeschränkt vergleichbar."),
      legacy:T("Ältere Testbedingungen sind unvollständig. Der Vergleich setzt dasselbe Messprogramm voraus."),
      matched:T("Die gespeicherten Programmeinstellungen sind vergleichbar.")
    }[a.comparison];
    const n = Math.min(3,a.ir_count);
    const count = a.ir_count === 1 ? T("1 Messung") : T("{n} Messungen", { n: a.ir_count });
    const required = a.required === 1 ? T("Ein Treffer genügt.") : T("Erforderlich sind {n} Treffer unter den letzten 3 Messungen.", { n: a.required });
    return `<div class="card" id="advice" style="border-left:5px solid ${color}">
      <h2>${title}</h2>
      <p>${a.low ? T("Weniger Kapazität verkürzt die Laufzeit.") + " " : ""}${a.warning ? T("Hoher Innenwiderstand kann unter Last zu Spannungseinbruch und Wärme führen.") + " " : ""}${next}</p>
      <p><b>${esc(T("Bei Schäden sofort aufhören."))}</b> ${esc(T("Bei Beschädigung, Aufblähen, Auslaufen oder ungewöhnlicher Hitze weder verwenden noch laden oder testen. Vor dem Transport die Rücknahmestelle kontaktieren. Kein Hausmüll."))}</p>
      <h3>${esc(T("Kapazität und Zyklen"))}</h3>
      <p>${T("Nennkapazität {mah} mAh", { mah: fmt(a.nominal) })} · ${T(c.cycles === 1 ? "{n} Zyklus" : "{n} Zyklen", { n: fmt(c.cycles) })}<br>
      ${ram ? T("RAM · kein Kapazitätstest verfügbar") : last ? `${T("Letzter Test {when}", { when: dt(last.ts) })} · ${fmt(last.mah)} mAh${last.estimated ? " " + T("(geschätzt)") : ""}${testSource(last)} · ${fmt(a.percent)} %<br>
      ${T("Änderung seit dem ersten Test")} ${a.change == null ? T("noch offen") : (a.change>0?"+":"")+fmt(a.change)+" mAh"+(c.tests[0].estimated ? " " + T("(erster Wert geschätzt)") : "")}` : T("Noch kein Kapazitätstest")}
      ${ram ? "" : `<br>${T("Grenze {pct} % · für den Vergleich auf ganze Prozent gerundet", { pct: a.limit })}`}</p>
      ${info ? `<p>${info}</p>` : ""}
      ${last && !last.conditions ? `<p>${T("Testbedingungen nicht gespeichert.")}</p>` : ""}
      <h3>${esc(T("Innenwiderstand (IR)"))}</h3>
      <p>${count} · ${n === 1 ? T("Einzelwert") : n ? T("Median der letzten {n} Werte", { n }) : T("Messwert fehlt")} ${fmt(c.ir_mohm)} mΩ<br>
      ${T("Eigene Referenz")} ${fmt(c.ir_base_mohm)} mΩ${diff(c.ir_mohm,c.ir_base_mohm)} · ${T("Grenze")} +${a.rise_pct} %
      ${a.own_limit == null ? " " + T("(ab 6 Messungen)") : ` · ${fmt(a.own_limit)} mΩ · ${T("{hits} von {n} darüber", { hits: a.own_hits, n: 3 })}`}<br>
      ${T("Typ-Median")} ${fmt(a.peer_median)} mΩ${diff(c.ir_mohm,a.peer_median)} · ${T("Grenze")} +${a.type_pct} %
      ${a.peer_limit == null ? " " + T("(mindestens 3 andere Akkus nötig)") : ` · ${fmt(a.peer_limit)} mΩ · ${T("{hits} von {n} darüber", { hits: a.hits, n })}`}.
      ${required}</p>
      ${!a.comparable_ir ? `<p>${T("Kein auswertbarer IR-Vergleich.")}</p>` : ""}
      <p class="muted">${hint || ""} ${T("Maßgeblich sind Datenblatt und Einsatz. Keine Sicherheitsfreigabe.")}</p>
    </div>`;
  }

  async _readGroups() {
    const hass = this._hass;
    await this._groupWrite;
    try {
      const {value} = await hass.callWS({type:"frontend/get_user_data",key:GROUP_KEY});
      return {
        grouped:value?.grouped !== false,
        closed:new Set(Array.isArray(value?.closed) ? value.closed.filter(k=>typeof k==="string") : [])
      };
    } catch {
      return null;
    }
  }

  _changeGroups(action, key) {
    this._bulkConfirm = false;
    const closed = this._filterClosed ?? this._closedGroups;
    if (action === "group-view") this._grouped = !this._grouped;
    else if (action === "group-toggle") {
      if (closed.has(key)) closed.delete(key);
      else closed.add(key);
    } else {
      closed.clear();
      if (action === "groups-close") {
        for (const cell of this._cells) closed.add(cell.model);
      }
    }
    // Search results can be folded independently without changing the saved layout.
    const save = action === "group-view" || !this._filterClosed;
    if (save) this._groupError = "";
    this._render();
    const target = [...this.shadowRoot.querySelectorAll(`[data-a="${action}"]`)].find(el=>el.dataset.k===key);
    target?.focus({preventScroll:true});
    if (!save) return;
    const hass = this._hass;
    const value = {grouped:this._grouped,closed:[...this._closedGroups]};
    const write = this._groupWrite = Promise.resolve(this._groupWrite).then(() =>
      hass.callWS({type:"frontend/set_user_data",key:GROUP_KEY,value})
    ).catch(()=>{
      if (this._groupWrite !== write) return;
      this._groupError = T("Ansicht nicht gespeichert. Prüfe die Verbindung und wähle erneut.");
      const note = this.shadowRoot.querySelector("#group-error");
      if (note) note.textContent = this._groupError;
    });
  }

  _cellGroups(list) {
    const groups = new Map();
    const closed = this._filterClosed ?? this._closedGroups;
    for (const c of list) {
      const key = c.model;
      if (!groups.has(key)) groups.set(key, {
        key,label:TN(c.model_label) || key, rows:[], open:!closed.has(key),
        counts:{normal:0,limited:0,check:0,retire:0,unknown:0}
      });
      const group = groups.get(key);
      group.rows.push(c);
      group.counts[Object.hasOwn(LEVELS,c.level) ? c.level : "unknown"]++;
    }
    const sign = this._sort.key==="model" && this._sort.desc ? -1 : 1;
    return [...groups.values()].sort((a,b)=>sign*(collator.compare(a.label,b.label) || collator.compare(a.key,b.key)));
  }

  _groupHeader({key,label,rows,open,counts}) {
    const badges = Object.entries(counts).map(([level,n])=>{
      const title = T(LEVELS[level] || "Bewertung noch nicht möglich");
      return `<span class="count ${level}" title="${title}" aria-label="${title} ${n}">${n}</span>`;
    }).join("");
    return `<button class="group-head" data-a="group-toggle" data-k="${esc(key)}" aria-expanded="${open}">
      <span class="group-title"><span aria-hidden="true">${open?"▾":"▸"}</span> ${esc(label)}${key!==label ? " ("+esc(key)+")" : ""}</span>
      <span>${esc(T(rows.length===1 ? "{n} Akku" : "{n} Akkus", { n: rows.length }))}</span>
      <span class="counts">${badges}</span></button>`;
  }

  _cellsTab() {
    const f = this._filter;
    let list = this._cells.filter(
      (c) =>
        (!f.q || c.code.toLowerCase().includes(f.q.toLowerCase()) || (c.note || "").toLowerCase().includes(f.q.toLowerCase())) &&
        (!f.model || c.model === f.model) &&
        (!f.state || CELL_FILTERS[f.state][1](c))
    );
    sortCells(list,this._sort);
    let h = `${this._damagedNote()}<div class="card"><div class="bar fbar">
      <input data-f="q" placeholder="${esc(T("Suchen: AAP, 18, Notiz …"))}" value="${esc(f.q)}">
      <select data-f="model"><option value="">${esc(T("Alle Typen"))}</option>${this._models(true).map(
        (t) => `<option value="${esc(t.key)}" ${f.model === t.key ? "selected" : ""}>${esc(TN(t.label))} (${esc(t.key)})</option>`
      ).join("")}</select>
      <select data-f="state"><option value="">${esc(T("Alle Akkus"))}</option>${Object.entries(CELL_FILTERS).map(
        ([k, [l]]) => `<option value="${k}" ${f.state === k ? "selected" : ""}>${esc(T(l))}</option>`
      ).join("")}</select>
      <span class="sp"></span><button class="b" data-a="single">${esc(T("Akku anlegen"))}</button><button class="b p" data-a="series">${esc(T("Serie anlegen"))}</button></div>`;
    h += `<div class="bar sortbar">
      <label for="sort-key">${esc(T("Sortieren nach"))}</label>
      <select id="sort-key">${Object.entries(SORTS).map(([k,[label]]) =>
        `<option value="${k}" ${k===this._sort.key?"selected":""}>${esc(T(label))}</option>`).join("")}</select>
      <button class="b" data-a="direction" aria-label="${esc(T(this._sort.desc ? "Sortierrichtung ändern, aktuell absteigend" : "Sortierrichtung ändern, aktuell aufsteigend"))}">${esc(T(this._sort.desc ? "↓ Absteigend" : "↑ Aufsteigend"))}</button>
      </div><div role="status" id="sort-error">${this._sortError || ""}</div>
      <details class="fold"><summary>${esc(T("Symbole und Status erklären"))}</summary>
      <p>${esc(T("Die fünf Zähler im Gruppenkopf zeigen von links nach rechts Grün (unauffällig), Gelb (eingeschränkt), Orange (Nachprüfung), Rot (ausmustern empfohlen) und Grau (Bewertung offen). Bei einem Filter zählen nur die Treffer."))}</p>
      <p>${esc(T("Der Balken zeigt die Kapazität im Verhältnis zum Nennwert. Türkis bedeutet keine ausgelöste Schwelle, Orange bedeutet „schwach“. IR steht für Innenwiderstand in Milliohm (mΩ)."))}</p>
      <p>${esc(T("„ok“ bedeutet, dass keine vorhandene Messung eine Warnregel auslöst. „Schwach“ kann auch allein am IR liegen. Öffne den Akku für die Nutzungsempfehlung. „Schacht“ kennzeichnet einen laufenden Vorgang."))}</p>
      <p>${esc(T("„Kapazitätsvorschlag“ erscheint unter der Akkunummer, wenn der letzte Test weniger als 90 % der Berechnungskapazität ergab. „Geschätzt“ kennzeichnet einen indirekt ermittelten Wert. „Jetzt“ bedeutet fällige Pflege. „Lad.“ steht für Ladungen, „–“ für fehlende Werte."))}</p></details>`;
    if (this._series) h += this._seriesForm();
    h += `<div id="results">`;
    if (!this._cells.length)
      h += `<p class="muted">${esc(T("Noch keine Akkus angelegt. Lege zuerst unter „Akkutypen“ deine Kürzel fest. Mit „Serie anlegen“ legst du dann z. B. 16 Akkus eines Typs in einem Schritt an."))}</p>`;
    else {
      const groups = this._grouped ? this._cellGroups(list) : null;
      const shown = groups ? groups.flatMap(g=>g.open ? g.rows : []) : list;
      const visible = new Set(shown.map(c => c.code));
      const allPicked = shown.length > 0 && shown.every(c=>this._picked.has(c.code));
      h += `<div class="bar group-tools">
        <button class="b" data-a="group-view">${esc(T(groups ? "Gesamtliste" : "Nach Akkutyp gruppieren"))}</button>
        ${groups ? `<button class="b" data-a="groups-open">${esc(T("Alle öffnen"))}</button><button class="b" data-a="groups-close">${esc(T("Alle schließen"))}</button>` : ""}
      </div><div id="group-error" role="status">${this._groupError || ""}</div>`;
      if (groups && this._filterClosed) h += `<p class="muted">${esc(T("Nur Treffer · Auf- und Zuklappen gilt bis zur nächsten Filteränderung."))}</p>`;
      this._visible = [...visible];
      const codes = [...this._picked];
      const hidden = codes.filter(k => !visible.has(k));
      const n = codes.length;
      if (n) {
        const warning = hidden.length === 1
          ? T("Achtung! Der ausgeblendete Akku wird ebenfalls gelöscht.")
          : T("Achtung! Die {n} ausgeblendeten Akkus werden ebenfalls gelöscht.", { n: hidden.length });
        const numbers = keys => keys.map(esc).join(", ") || esc(T("keine"));
        h += `<div class="msg warn" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
          <b>${esc(T("{n} ausgewählt · {hidden} ausgeblendet", { n, hidden: hidden.length }))}</b><span style="flex:1"></span>
          ${this._bulkConfirm ? `
            <div role="alert" style="width:100%">
              ${hidden.length ? `<strong>${warning}</strong> ` : ""}
              ${esc(T("Messwerte, Testergebnisse und Verlauf gehen dauerhaft verloren."))}
            </div>
            <div tabindex="0" style="width:100%;max-height:24vh;overflow:auto;overflow-wrap:anywhere">
              <b>${esc(T("Sichtbar"))}</b> ${numbers(codes.filter(k => visible.has(k)))}<br>
              <b>${esc(T("Ausgeblendet"))}</b> ${numbers(hidden)}
            </div>
            <button class="b" data-a="bulk-cancel">${esc(T("Abbrechen"))}</button>
            <button class="b d" data-a="bulk-del-yes">${esc(T(n === 1 ? "{n} Akku endgültig löschen" : "{n} Akkus endgültig löschen", { n }))}</button>`
            : `<button class="b d" data-a="bulk-del">${esc(T("Löschen"))}</button>
               <button class="b" data-a="bulk-clear">${esc(T("Auswahl aufheben"))}</button>`}
          </div>`;
      }
      if (shown.length) h += `<label class="chk"><input type="checkbox" data-a="pick-all" ${allPicked ? "checked" : ""}>${esc(T("Alle sichtbaren Akkus auswählen ({n})", { n: shown.length }))}</label>`;
      if (groups) {
        for (const group of groups) {
          h += this._groupHeader(group);
          if (group.open) h += this._cellRows(group.rows);
        }
      } else if (list.length) h += this._cellRows(list);
      h += `<p class="muted" style="margin-top:8px">${esc(T("{n} von {total} Akkus.", { n: list.length, total: this._cells.length }))}</p>`;
    }
    return h + `</div></div>`;
  }

  _capacityHint(c) {
    return c.suggest_capacity
      ? `<div class="capacity-hint" style="font-size:.9em;font-weight:600;white-space:normal;overflow-wrap:anywhere;color:var(--petrol)">${esc(T("Kapazitätsvorschlag"))} · ${esc(c.suggest_capacity)} mAh</div>`
      : "";
  }

  _cellRows(list) {
    let h = "";
    h += `<table class="tbl"><tr><th style="width:32px"></th><th>${esc(T("Nr."))}</th><th>${esc(T("Typ"))}</th><th>${esc(T("Gesundheit"))}</th><th class="hide-s">IR</th><th class="hide-s">${esc(T("Zyklen"))}</th><th class="hide-s">${esc(T("Kapazität"))}</th><th>${esc(T("Fällig"))}</th><th>${esc(T("Status"))}</th></tr>`;
    for (const c of list) {
      const pct = c.health_pct;
      const col = pct == null ? "" : c.weak ? "var(--amber)" : "var(--petrol)";
      const tag = this._status(c);
      h += `<tr class="click" data-a="edit" data-k="${esc(c.code)}">
        <td><input type="checkbox" data-a="pick" data-k="${esc(c.code)}" aria-label="${esc(T("{code} auswählen", { code: c.code }))}" ${this._picked.has(c.code) ? "checked" : ""}></td>
        <td><b style="font-weight:500">${esc(c.code)}</b>${this._capacityHint(c)}${this._sortNote(c)}</td><td>${esc(TN(c.model_label))}</td>
        <td>${pct == null ? `<span class="muted">${esc(T("kein Test"))}</span>` : `<span class="hb"><i style="width:${Math.min(100, pct)}%;background:${col}"></i></span>${this._capacityText(c)}${c.last_test?.estimated ? " " + esc(T("(geschätzt)")) : ""}${esc(testSource(c.last_test))} <span class="muted">${date(c.last_test?.ts)}</span>`}</td>
        <td class="hide-s">${c.ir_mohm ? c.ir_mohm + " mΩ" : "–"}</td><td class="hide-s">${c.cycles}</td>
        <td class="hide-s">${c.capacity_mah} mAh</td><td>${dueText(c.due)}</td><td>${tag}</td></tr>`;
    }
    h += `</table>`;
    // phone: one compact row per battery instead of the wide table
    h += `<div class="lst">`;
    for (const c of list) {
      const pct = c.health_pct;
      const col = pct == null ? "" : c.weak ? "var(--amber)" : "var(--petrol)";
      const tag = this._status(c);
      h += `<div class="ci click" data-a="edit" data-k="${esc(c.code)}">
        <input type="checkbox" data-a="pick" data-k="${esc(c.code)}" aria-label="${esc(T("{code} auswählen", { code: c.code }))}" ${this._picked.has(c.code) ? "checked" : ""}>
        <div class="ci-m"><div><b style="font-weight:500">${esc(c.code)}</b> <span class="muted">${esc(TN(c.model_label))}</span></div>
        ${this._capacityHint(c)}<div class="muted">${pct == null ? esc(T("kein Test")) : `<span class="hb"><i style="width:${Math.min(100, pct)}%;background:${col}"></i></span>${this._capacityText(c)}${c.last_test?.estimated ? " " + esc(T("(geschätzt)")) : ""}${esc(testSource(c.last_test))} · ${date(c.last_test?.ts)}`}</div>
        <div class="muted">${c.capacity_mah} mAh · IR ${c.ir_mohm ?? "–"} mΩ · ${esc(T("{n} Zyklen", { n: c.cycles ?? "–" }))}</div>
        ${this._sortNote(c)}<div class="ci-d">${dueText(c.due, true)}</div></div>${tag}</div>`;
    }
    return h + "</div>";
  }

  _seriesRange() {
    const { model, start, count, single } = this._series;
    const first = codeOf(model, start);
    return single ? first : T("{first} bis {last}", { first, last: codeOf(model, Number(start) + Number(count) - 1) });
  }

  _seriesDefaults() {
    const s = this._series;
    const m = this._models().find((x) => x.key === s.model) || this._models()[0];
    if (!m) return null;
    s.model = m.key;
    const used = this._cells.filter((c) => c.model === m.key).map((c) => Number(c.code.slice(m.key.length).replace("-", "")));
    // series: after the highest number; single: first free number
    let next = used.length ? Math.max(...used) + 1 : 1;
    if (s.single) for (next = 1; used.includes(next); next++);
    if (!s.startTouched) s.start = next;
    if (s.single) s.count = 1;
    return m;
  }

  _seriesForm() {
    const s = this._series;
    const m = this._seriesDefaults();
    if (!m) return `<p class="muted">${esc(T("Erst unter „Akkutypen“ einen Typ anlegen."))}</p>`;
    return `<div class="card" style="background:color-mix(in srgb,var(--ink) 4%,transparent)"><h3 style="margin-top:0">${esc(T(s.single ? "Neuer Akku" : "Neue Serie"))}</h3>
      <div class="grid">
        <label class="f">${esc(T("Typ"))}<select data-s="model">${this._models().map((t) => `<option value="${esc(t.key)}" ${s.model === t.key ? "selected" : ""}>${esc(TN(t.label))} (${esc(t.key)})</option>`).join("")}</select></label>
        ${s.single ? "" : `<label class="f">${esc(T("Anzahl"))}<input type="number" min="1" max="99" data-s="count" value="${s.count}"></label>`}
        <label class="f">${esc(T(s.single ? "Nummer" : "Erste Nummer"))}<input type="number" min="1" max="99" data-s="start" value="${s.start}"></label>
        <label class="f">${esc(T("Nennkapazität (mAh)"))}<input type="number" step="10" min="0" data-s="nominal" value="${s.nominal ?? m.mah}"></label>
        <label class="f">${esc(T("Notiz (optional)"))}<input data-s="note" value="${esc(s.note || "")}" placeholder="${esc(T("z. B. gekauft 2023"))}"></label>
      </div>
      <p class="muted">${T("Legt {range} an. Ströme werden aus der Kapazität berechnet und lassen sich danach im Akkutyp ändern.").split("{range}").map(esc).join(`<span id="range">${esc(this._seriesRange())}</span>`)}</p>
      <div class="bar"><button class="b p" data-a="series-save">${esc(T("Anlegen"))}</button><button class="b" data-a="series-cancel">${esc(T("Abbrechen"))}</button></div></div>`;
  }

  /* ------------------------------------------------------------ editor */
  _healthPlot(e) {
    const { values = [], dates = [] } = e.resistance || {};
    const tests = e.cell.advice?.chemistry === "ram" ? [] : (e.cell.tests || []).filter(t => t.ts > 0);
    const ir = [], recent = [];
    const a = e.cell.advice || {};
    const allIR = [];
    let missing = 0;
    values.forEach((value, i) => {
      if (!(value > 0)) return;
      recent.push(value);
      if (recent.length > 3) recent.shift();
      allIR.push({value, median:recent.length===3 ? [...recent].sort((a,b)=>a-b)[1] : null});
      if (!(dates[i] > 0)) { missing++; return; }
      ir.push({ts:dates[i], ...allIR.at(-1)});
    });
    let h = e.plotError ? `<p class="msg warn">${esc(T("Innenwiderstände konnten nicht geladen werden. Öffne den Akku erneut."))}</p>` : "";

    const times = [...new Set([...tests, ...ir].map(t => t.ts))].sort((a,b) => a-b);
    const start = times[0], end = times.at(-1);
    const x = t => start === end ? 180 : 47 + 266 * (t - start) / (end - start);
    const nom = a.nominal || Number(e.cell.nominal_mah) || 0;
    const maxCap = Math.ceil(Math.max(1, nom, ...tests.map(t => t.mah)) / 200) * 200;
    const refs = [[T("Eigene Referenz"),e.cell.ir_base_mohm,"6 4"],[T("Eigene Grenze"),a.own_limit,"2 3"],
      [T("Typ-Median"),a.peer_median,"9 3 2 3"],[T("Typgrenze"),a.peer_limit,"1 2"]].filter(r=>r[1]>0);
    const maxIR = Math.ceil(Math.max(1, ...refs.map(r=>r[1]), ...allIR.map(t=>t.value)) / 10) * 10;
    const y = (v, max) => 158 - 130 * v / max;
    const cap = "#008b88", ohm = "#e28224";
    const irLines = refs.map(([,v,d])=>`<path d="M47 ${y(v,maxIR)}H313" stroke="${ohm}" stroke-dasharray="${d}"/>`).join("");
    const irKey = refs.map(([l,v,d])=>`<span style="display:inline-block"><svg width="26" height="10"><path d="M0 5H26" stroke="${ohm}" stroke-dasharray="${d}"/></svg> ${esc(l)} ${Number(v.toFixed(2)).toLocaleString(LOC())} mΩ</span>`).join(" · ");
    if (missing) {
      // Preserve the time axis for dated tests. Never pair legacy samples by index with tests.
      const pos = i => allIR.length===1 ? 180 : 47 + 266*i/(allIR.length-1);
      const points = allIR.map((t,i)=>`<circle cx="${pos(i)}" cy="${y(t.value,maxIR)}" r="3" fill="none" stroke="${ohm}"/>`).join("");
      const trend = allIR.slice(2).map((t,i)=>pos(i+2)+","+y(t.median,maxIR)).join(" ");
      h += `<details class="fold" open><summary>${esc(T("IR nach Messfolge · {n} ohne Datum", { n: missing }))}</summary>
        <svg viewBox="0 0 360 188" role="img" aria-label="${esc(T("Alle Innenwiderstände in Messreihenfolge"))}" style="width:100%;max-width:680px" fill="currentColor" font-size="12">
        <text x="8" y="16">mΩ</text><text x="8" y="32">${maxIR}</text><text x="8" y="158">0</text>
        <text x="47" y="180">${esc(T("Messung 1"))}</text><text x="313" y="180" text-anchor="end">${allIR.length}</text>
        ${irLines}${points}<polyline fill="none" stroke="${ohm}" stroke-width="2" points="${trend}"/></svg>
        <p class="muted">${esc(T("Alle Messungen in Reihenfolge. Die Linie zeigt den Median der letzten drei Werte."))} ${irKey}</p></details>`;
    }
    if (!ir.length && !tests.length) return h;
    const toggle = (key, label, color) => `<button class="b" data-a="plot-toggle" data-series="${key}" aria-pressed="${!e[key]}"
      style="${e[key] ? 'text-decoration:line-through' : 'border-bottom:3px solid '+color}">${esc(T(label))}</button>`;
    h += `<div class="bar">${tests.length ? toggle("hideCap","Kapazität",cap) : ""}
      ${ir.length ? toggle("hideIR","Innenwiderstand",ohm) : ""}</div>`;
    const visibleCap = tests.length && !e.hideCap, visibleIR = ir.length && !e.hideIR;
    const visible = [...new Set([...(visibleCap ? tests : []), ...(visibleIR ? ir : [])].map(t => t.ts))].sort((a,b) => a-b);
    e.plotStart = start;
    e.plotEnd = end;
    if (!visible.length) return h;
    e.plotTimes = visible;
    const focus = visible.includes(e.plotTime) ? e.plotTime : visible.at(-1);
    const idx = visible.indexOf(focus);
    const label = ts => new Date(ts*1000).toLocaleDateString(LOC());
    h += `<svg data-a="plot-pick" viewBox="0 0 360 188" style="width:100%;max-width:680px;display:block;cursor:pointer"
      role="img" aria-label="${esc(T("Kapazität in mAh und Innenwiderstand in Milliohm nach Datum"))}" font-size="12" fill="currentColor">`;
    for (let i=0; i<=4; i++) {
      const row = y(i,4);
      h += `<path d="M47 ${row}H313" stroke="currentColor" opacity=".16"/>`;
      if (visibleCap) h += `<text x="41" y="${row+4}" text-anchor="end">${maxCap*i/4}</text>`;
      if (visibleIR) h += `<text x="319" y="${row+4}">${num_de(maxIR*i/4)}</text>`;
    }
    if (visibleCap) h += '<text x="41" y="13" text-anchor="end">mAh</text>';
    if (visibleIR) h += '<text x="319" y="13">mΩ</text>';
    h += start === end ? `<text x="180" y="180" text-anchor="middle">${label(start)}</text>`
      : `<text x="47" y="180">${label(start)}</text><text x="313" y="180" text-anchor="end">${label(end)}</text>`;
    h += `<path d="M${x(focus)} 22V158" stroke="currentColor" opacity=".4" stroke-dasharray="2 3"/>`;
    const line = (rows, key, max, color) => `<polyline fill="none" stroke="${color}" stroke-width="2"
      points="${rows.map(t => x(t.ts)+","+y(t[key],max)).join(" ")}"/>`;
    const details = [];
    if (visibleCap) {
      if (nom) h += `<path d="M47 ${y(nom,maxCap)}H313" stroke="${cap}" stroke-dasharray="6 4"/>`;
      if (nom && a.limit && a.chemistry !== "ram") h += `<path d="M47 ${y(nom*a.limit/100,maxCap)}H313" stroke="${cap}" stroke-dasharray="2 3"/>`;
      h += line(tests,"mah",maxCap,cap);
      for (const t of tests) {
        h += `<circle cx="${x(t.ts)}" cy="${y(t.mah,maxCap)}" r="${t.ts===focus?5:3}" fill="${cap}"/>`;
        if (t.ts === focus) details.push(t.mah+" mAh"+(t.estimated ? " " + T("(geschätzt)") : "")+testSource(t));
      }
    }
    if (visibleIR) {
      h += irLines;
      const med = ir.filter(t => t.median != null);
      if (med.length) h += line(med,"median",maxIR,ohm);
      for (const t of ir) {
        h += `<circle cx="${x(t.ts)}" cy="${y(t.value,maxIR)}" r="${t.ts===focus?5:3}" fill="none" stroke="${ohm}" stroke-width="2"/>`;
        if (t.median != null) h += `<rect x="${x(t.ts)-2}" y="${y(t.median,maxIR)-2}" width="4" height="4" fill="${ohm}"/>`;
        if (t.ts === focus) details.push(t.value+" mΩ", ...(t.median == null ? [] : ["Median "+t.median+" mΩ"]));
      }
    }
    const params = visibleCap && tests.find(t=>t.ts===focus)?.conditions;
    const settings = params ? [["charge_ma","Wert|Laden","mA"],["discharge_ma","Wert|Entladen","mA"],
      ["charge_cut_mv","Ladeschluss","mV"],["discharge_cut_mv","Entladeschluss","mV"],
      ["charge_rest_min","Pause nach Laden","min"],["discharge_rest_min","Pause nach Entladen","min"],
      ["charge_term_ma","Ladeschlussstrom","mA"],["temp_cut_c","Temperaturgrenze","°C"],
      ["time_limit_min","Zeitlimit","min"],["temp_c","Erste Temperatur beim Entladen","°C"]].filter(([k])=>params[k]!=null)
      .map(([k,l,u])=>k==="time_limit_min" && !params[k] ? esc(T("Zeitlimit aus")) : esc(l.includes("|") ? T(l.split("|")[1], null, l.split("|")[0]) : T(l))+" "+esc(params[k])+" "+u).join(" · ") : "";
    return h + `</svg><div class="bar">
      <button class="b" data-a="plot-prev" aria-label="${esc(T("Früherer Messpunkt"))}" ${idx===0?"disabled":""}>‹</button>
      <span aria-live="polite" style="flex:1">${dt(focus)}<br>${details.join(" · ")}</span>
      <button class="b" data-a="plot-next" aria-label="${esc(T("Späterer Messpunkt"))}" ${idx===visible.length-1?"disabled":""}>›</button></div>
      ${settings ? `<p class="muted">${settings}</p>` : ""}
      ${visibleIR ? `<p class="muted">${irKey}</p>` : ""}
      ${visibleCap && nom && a.limit && a.chemistry !== "ram" ? `<p class="muted">${esc(T("Türkis gepunktet · {pct} % der Nennkapazität", { pct: a.limit }))}</p>` : ""}
      <p class="muted">${visibleCap && nom ? esc(T("Gestrichelt: Nennkapazität {mah} mAh.", { mah: nom })) + " " : ""}
      ${visibleIR ? esc(T("Orange Kreise zeigen Einzelwerte. Die orange Linie zeigt ab der dritten Messung den Median der jeweils letzten drei Werte.")) : ""}</p>`;
  }

  _editor() {
    const e = this._edit;
    const c = e.cell;
    const pv = e.preview || {};
    let h = `<div class="bar"><button class="b" data-a="back" data-ask>${esc(T("← Zurück"))}</button></div>
      <div class="card"><h2>${esc(c.code)} · ${esc(TN(c.model_label))}</h2>`;
    if (c.suggest_capacity && !e.dismissSuggest)
      h += `<div class="msg warn">${esc(T("Der letzte Test ergab {mah} mAh{source}. Ströme auf {suggest} mAh anpassen?", { mah: c.last_test.mah, suggest: c.suggest_capacity, source: testSource(c.last_test) }))}
        <button class="b" data-a="apply-suggest" style="margin-left:8px">${esc(T("Anpassen"))}</button> <button class="b" data-a="no-suggest">${esc(T("Nein"))}</button></div>`;
    h += `</div>`;
    h += `<div class="card"><h2>${esc(T("Verlauf"))}</h2>`;
    h += `<div id="health-plot">${this._healthPlot(e)}</div>`;
    h += `<h3>${esc(T("Letzter beendeter Vorgang"))}</h3>`;
    const hist = (c.history || []).slice(-1);
    if (!hist.length) h += `<p class="muted">${esc(T("Noch kein Vorgang beendet."))}</p>`;
    else {
      h += `<table class="stack"><tr><th>${esc(T("Datum"))}</th><th>${esc(T("Programm"))}</th><th>${esc(T("Ergebnis"))}</th><th>${esc(T("Geladen"))}</th><th class="hide-s">${esc(T("Entladen"))}</th><th class="hide-s">IR</th><th class="hide-s">${esc(T("Energie"))}</th></tr>`;
      for (const x of hist)
        h += `<tr><td data-label="${esc(T("Datum"))}">${dt(x.ts)}</td><td data-label="${esc(T("Programm"))}">${esc(PM(x.label || ACTION_DE[x.action] || x.action))}</td><td data-label="${esc(T("Ergebnis"))}">${esc(T(RESULT_DE[x.result] || x.result))}${x.error ? " (" + esc(M(x.error)) + ")" : ""}${x.note ? `<div class="muted">${esc(M(x.note))}</div>` : ""}</td>
          <td data-label="${esc(T("Geladen"))}">${x.charged_mah ?? "–"} mAh</td><td data-label="${esc(T("Entladen"))}">${x.discharged_mah ? x.discharged_mah + " mAh" : "–"}</td><td data-label="${esc(T("Innenwiderstand"))}">${x.ir ? x.ir + " mΩ" : "–"}</td>
          <td data-label="${esc(T("Energie"))}">${x.energy_wh != null ? `${Math.round(x.energy_wh)} Wh${x.energy_shared ? ` <span class="muted" title="${esc(T("Andere Schächte liefen gleichzeitig"))}">${esc(T("(mit anderen)"))}</span>` : ""}` : "–"}</td></tr>`;
      h += `</table>`;
    }
    h += `</div>`;
    const why = (c.weak_reasons || []).map((k) => WEAK_TEXT[k]?.(c)).filter(Boolean);
    if (why.length) h += `<div class="msg warn">${esc(T("Schwach: {why}.", { why: why.join("; ") }))}</div>`;
    h += this._advice(c);
    h += `<div class="card"><h2>${esc(T("Einstellwerte"))}</h2>`;
    if (e.conflict) h += `<div role="alert" class="msg warn">${esc(T("Dasselbe Feld wurde auf einem anderen Gerät geändert. Kopiere deine Eingaben und öffne den Akku erneut, bevor du speicherst."))}</div>`;
    h += `<div class="grid">
      <label class="f">${esc(T("Nennkapazität laut Hersteller (mAh)"))}<input type="number" step="10" min="0" data-e="nominal_mah" value="${e.nominal_mah}"></label>
      <label class="f">${esc(T("Kapazität für die Berechnung (mAh)"))}<input type="number" data-e="capacity_mah" value="${e.capacity_mah}"></label>
      <label class="f">${esc(T("Notiz"))}<input data-e="note" value="${esc(e.note)}"></label>
    </div>`;
    h += `<h3>${esc(T("Programme für diesen Akku"))}</h3><p class="muted">${esc(T("Die Programme kommen vom Akkutyp (Tab „Akkutypen“ → Programme). Die Ströme rechnet die Integration mit der Kapazität dieses Akkus um, Break-in mit der Nennkapazität."))}</p>`;
    h += `<div id="preview-error" class="msg err" ${e.previewError ? "" : "hidden"}>${esc(e.previewError)}</div><ul class="progs">`;
    for (const [act, info] of Object.entries(pv))
      h += `<li><b>${esc(PM(info.label))}</b>${info.own ? ` <span class="muted">${esc(T("(eigenes Programm)"))}</span>` : ""}: <span data-sum="${esc(act)}">${esc(M(info.error || info.summary))}</span></li>`;
    h += `</ul>`;
    h += `<div class="bar" style="margin-top:16px"><button class="b p" data-a="save" ${e.conflict ? "disabled" : ""}>${esc(T("Speichern"))}</button>
      <button class="b" data-a="back">${esc(T("Abbrechen"))}</button><span style="flex:1"></span>
      ${e.confirmDelete ? `<span class="muted">${esc(T("Tests und Verlauf gehen dabei verloren."))}</span><button class="b d" data-a="del-yes">${esc(T("Wirklich löschen"))}</button>` : `<button class="b d" data-a="del">${esc(T("Löschen"))}</button>`}</div></div>`;

    return h;
  }

  async _openEditor(code, draft = null) {
    const opening = !this._edit;
    const listTop = this.scrollTop;
    const key = this._detailKey = Symbol();
    try {
      const {cell, values, dates} = await this._ws("cell_resistance", {code, details:true});
      if (key !== this._detailKey) return;
      if (!cell || cell.code !== code) throw Error(T("Akkudaten fehlen. Bitte erneut öffnen."));
      const next = {
        nominal_mah: cell.nominal_mah, capacity_mah: cell.capacity_mah,
        note: cell.note || "",
        cell, resistance: {values, dates}, conflict: !!draft?.conflict
      };
      if (draft) {
        // Three-way comparison: untouched fields follow the server.
        const merge = (old, local, remote, field) => {
          const value = v => String(v ?? "");
          if (value(old[field]) === value(local[field])) return;
          if (value(old[field]) !== value(remote[field]) && value(local[field]) !== value(remote[field]))
            next.conflict = true;
          remote[field] = local[field];
        };
        for (const field of ["nominal_mah","capacity_mah","note"])
          merge(draft.cell, draft, next, field);
      }
      this._syncBlocked = false;
      this._edit = next;
      await this._refreshPreview();
      if (this._edit !== next || this._detailKey !== key) return false;
      if (opening) {
        this._listTop = listTop;
        this.scrollTop = 0;
      }
      return true;
    } catch (err) {
      if (key !== this._detailKey) return;
      if (draft) this._syncError(err.message);
      else this._flash("err", err.message);
    }
  }
  async _refreshPreview(full = true) {
    const e = this._edit;
    const request = e.request = Symbol();
    try {
      const preview = await this._ws("cell_preview", {
        model: e.cell.model,
        capacity_mah: Number(e.capacity_mah) || 1,
        ...(Number(e.nominal_mah) > 0 ? { nominal_mah: Number(e.nominal_mah) } : {}),
      });
      if (e !== this._edit || e.request !== request) return;
      e.preview = preview;
      e.previewError = null;
    } catch (err) {
      if (e !== this._edit || e.request !== request) return;
      e.previewError = err.message;
    }
    const root = this.shadowRoot;
    if (full || !root.querySelector("#preview-error")) return this._render();
    const updateError = (node, message) => {
      node.textContent = message ? M(message) : "";
      node.hidden = !message;
    };
    updateError(root.querySelector("#preview-error"), e.previewError);
    root.querySelectorAll("[data-sum]").forEach(node => {
      const info = e.preview?.[node.dataset.sum];
      node.textContent = info ? M(info.error || info.summary) : "";
    });
  }

  /* ------------------------------------------------------------- rules */
  _rulesTab() {
    const r = this._cfg.rules;
    let h = `<div class="card"><h2>${esc(T("Regeln für neue und bestehende Akkus"))}</h2>
      <p class="muted">${esc(T("Hier stehen die Standardprogramme je Akkuchemie. Ströme in C beziehen sich auf die Kapazität des einzelnen Akkus. Eigene Programme der Akkutypen bleiben von Änderungen unberührt."))}</p>`;
    if (!this._order) this._order = JSON.parse(this._orderSaved = JSON.stringify(this._cfg.program_order || {}));
    const field = (k, l) => `<label class="f">${esc(l)}<input type="number" step="any" data-r="${k}" value="${r[k]}"></label>`;
    // one fold per switched-on chemistry; with only one it starts open
    const on = (this._cfg.chemistries || []).filter((c) => this._chemOn(c.key));
    if (!this._openChem) this._openChem = new Set(on.length === 1 ? [on[0].key] : []);
    const v = (mv) => `${Number(mv / 1000).toLocaleString(LOC(), { minimumFractionDigits: 2, maximumFractionDigits: 2 })} V`;
    const c3 = (k) => (r[k] == null ? "–" : Number(r[k]).toLocaleString(LOC(), { maximumFractionDigits: 3 }));
    for (const c of on) {
      const k = c.key;
      const brief = `${c3(`${k}_charge_c`)} / ${c3(`${k}_fast_c`)} / ${c3(`${k}_turbo_c`)} C · ${T("Test bis {v}", { v: v(r[`${k}_discharge_cut_mv`]) })}`;
      h += `<details class="fold" data-fold="${esc(k)}" ${this._openChem.has(k) ? "open" : ""}><summary><b>${esc(M(c.label))}</b><span class="muted">${esc(brief)}</span></summary><div class="grid">`;
      for (const f of c.fields) h += field(f.key, M(f.label));
      h += field(c.weak_key, T("Schwach unter (% der Nennkapazität)"));
      h += `</div>${this._orderList(c)}</details>`;
    }
    // hidden chemistries keep their values when saving
    for (const c of (this._cfg.chemistries || []).filter((x) => !this._chemOn(x.key)))
      for (const f of [...c.fields.map((x) => x.key), c.weak_key]) h += `<input type="hidden" data-r="${f}" value="${r[f]}">`;
    for (const [title, fields] of RULE_LABELS) {
      h += `<h3>${esc(T(title))}</h3><div class="grid">`;
      for (const [k, l] of fields)
        h += RULE_CHOICES[k]
          ? `<label class="f">${esc(T(l))}<select data-r="${k}">${Object.entries(RULE_CHOICES[k])
              .map(([v, t]) => `<option value="${v}" ${Number(r[k]) === Number(v) ? "selected" : ""}>${esc(T(t))}</option>`)
              .join("")}</select></label>`
          : `<label class="f">${esc(T(l))}<input type="number" step="any" data-r="${k}" value="${r[k]}"></label>`;
      h += `</div>`;
    }
    return h + `<div class="bar" style="margin-top:16px"><button class="b p" data-a="rules-save">${esc(T("Speichern"))}</button></div></div>`;
  }

  // F14: order of the program choice and which programs sit behind "•••"
  _orderList(c) {
    const o = this._order[c.key];
    if (!o) return "";
    const label = (k) => PM((c.actions.find((a) => a.key === k) || {}).label || ACTION_DE[k] || k);
    let h = `<h3>${esc(T("Programmwahl"))}</h3><p class="muted">${esc(T("Reihenfolge in Karte und Panel. Nicht direkt angezeigte Programme liegen hinter „•••“ und bleiben wählbar. Mindestens eins bleibt direkt sichtbar."))}</p><ol class="order">`;
    o.order.forEach((k, n) => {
      h += `<li><span>${esc(label(k))}</span>
        <label class="chk"><input type="checkbox" data-ord="${c.key}.${k}" ${o.hidden.includes(k) ? "" : "checked"}>${esc(T("direkt anzeigen"))}</label>
        <button class="b" data-a="ord-move" data-k="${c.key}.${k}.-1" aria-label="${esc(T("{program} nach oben", { program: label(k) }))}" ${n === 0 ? "disabled" : ""}>↑</button>
        <button class="b" data-a="ord-move" data-k="${c.key}.${k}.1" aria-label="${esc(T("{program} nach unten", { program: label(k) }))}" ${n === o.order.length - 1 ? "disabled" : ""}>↓</button></li>`;
    });
    return h + `</ol>`;
  }

  /* --------------------------------------------------------- reminders */
  _remTab() {
    const {pause,clock="19:00"} = this._care || {};
    const until = day => T("{day} um {time} Uhr", { day: new Date(`${day}T12:00:00`).toLocaleDateString(LOC()), time: clock });
    const action = (days,title,key) => `<button class="b" data-a="care-change" data-days="${days}"
      ${key ? `data-k="${esc(key)}"` : ""}>${esc(T(title))}</button>`;
    return `<div class="card"><h2>${esc(T("Akkupflege"))}</h2>
      <p>${pause ? `<b>${esc(T("Für alle pausiert bis {until}", { until: until(pause) }))}</b>` : esc(T("Versand um {time} Uhr · Ortszeit von Home Assistant", { time: clock }))}</p>
      <div class="bar">${pause ? action(0,"Pause beenden")+action(7,"Weitere 7 Tage pausieren") : action(7,"7 Tage pausieren")}</div>
      <p class="muted">${esc(T("Die Pause gilt für alle Empfänger und neue Pflegehinweise. Fertig- und Fehlermeldungen kommen weiterhin sofort."))}</p>
      <h3>${esc(this._rem.length ? T("Offene Hinweise ({n})", { n: this._rem.length }) : T("Keine offenen Erinnerungen."))}</h3>
      ${this._rem.map(r=>`<div class="rem">${esc(M(r.text))}
        ${r.until ? `<p class="muted">${esc(T("Erneut ab {until}", { until: until(pause && pause>r.until ? pause : r.until) }))}</p>` : ""}
        <div class="bar" style="margin-top:8px">
          ${r.cell ? `<button class="b" data-a="edit" data-k="${esc(r.cell)}">${esc(T("Öffnen"))}</button>` : ""}
          ${r.key ? action(1,"Morgen erinnern",r.key)+action(7,"In 7 Tagen erinnern",r.key)
            + `<button class="b" data-a="care-done" data-k="${esc(r.key)}">${esc(T("Löschen"))}</button>` : ""}
        </div></div>`).join("")}</div>`;
  }

  _careSettings(s) {
    const labels = {test:"Test nach Tagen",charges:"Test nach Ladungen",idle:"Lagerung prüfen nach Tagen"};
    return `<h3>${esc(T("Pflege planen"))}</h3>
      <label class="f">${esc(T("Versandzeit in Home Assistant"))}
        <input type="time" required data-u="care_time" value="${esc(s.care_time || "19:00")}">
      </label>
      <p class="muted">${esc(T("Alle fälligen Hinweise kommen gemeinsam. Nach sieben Tagen erinnern wir erneut. 0 schaltet das jeweilige Intervall aus. Bei zwei Testfristen zählt die zuerst erreichte."))}</p>
      ${Object.entries(s.care_intervals || {}).map(([key,row])=>`
        <details class="fold" data-fold="s:care-${key}" ${this._folds?.has("s:care-"+key) ? "open" : ""}><summary>${esc(M(s.care_labels[key]))}</summary>
          <div class="grid">${Object.entries(row).map(([field,value])=>`
            <label class="f">${esc(T(labels[field]))}<input type="number" min="0" step="1" required
              data-care="${key}" data-field="${field}" value="${value}"></label>`).join("")}</div>
          <div class="bar"><button class="b" data-a="care-reset" data-k="${key}">${esc(T("Standardwerte einsetzen"))}</button></div>
        </details>`).join("")}`;
  }


  /* ---------------------------------------------------------- settings */
  _language() {
    return this._hass?.locale?.language || this._hass?.language || "de"; // same order as the card
  }
  _deviceTexts() {
    const texts = this._cfg?.device_texts;
    const code = this._language().split("-")[0].toLowerCase();
    return texts?.[code] || (!isGerman(code) && texts?.en) || texts?.de;
  }
  _deviceCard() {
    const t = this._deviceTexts();
    if (!t) return "";
    return `<div class="card"><h2>${esc(t.settings)}</h2>
      <p class="muted">${esc(t.hint)}</p>
      <div id="device-fields"></div>
      <div class="bar"><button class="b" data-a="device-read">${esc(t.refresh)}</button>
      <button class="b p" data-a="device-apply" disabled>${esc(t.save)}</button></div>
      <p id="device-result" role="status"></p></div>`;
  }
  async _deviceSettings(save = false) {
    const root = this.shadowRoot;
    const fields = root.querySelector("#device-fields");
    if (!fields || fields.busy) return;
    const t = this._deviceTexts();
    const readButton = root.querySelector('[data-a="device-read"]');
    const saveButton = root.querySelector('[data-a="device-apply"]');
    const result = root.querySelector("#device-result");
    const request = {};
    if (save) {
      if (!fields.original || saveButton.disabled) return;
      request.original = fields.original;
      request.values = {};
      for (const input of fields.querySelectorAll("[data-device]")) {
        if (!input.reportValidity()) return;
        const key = input.dataset.device;
        request.values[key] = typeof fields.original[key] === "boolean" ? input.value === "1" : Number(input.value);
      }
    }
    fields.busy = fields.inert = readButton.disabled = saveButton.disabled = true;
    result.textContent = t.waiting;
    const response = await this._ws("device_settings", request).catch(() => ({status:save?"uncertain":"unavailable"}));
    if (!fields.isConnected) return;
    fields.busy = fields.inert = readButton.disabled = false;
    const {values, status, version} = response;
    result.textContent = status === "blocked" ? t.busy : t[status] || t.unavailable;
    if (save && status === "blocked") {
      saveButton.disabled = false;
      return;
    }
    fields.original = null;
    if (!values) {
      fields.replaceChildren();
      return;
    }
    const choices = {temp_unit:["°C","°F"], beep:[t.off,t.on], display:[0,1,2,3,4,5],
      screensaver:[t.off,t.on], fan:[0,1,2,3,4,5,6,7,8,9], input_mv:null};
    const controls = Object.entries(choices).map(([key, options]) => {
      const current = Number(values[key]);
      const input = options ? `<select data-device="${key}">${options.map((item,i) =>
        `<option value="${i}" ${current===i?"selected":""}>${esc(item)}</option>`).join("")}</select>`
        : `<input data-device="input_mv" type="number" min="10000" max="13000" step="1" required value="${esc(current)}">`;
      return `<label class="f">${esc(t[key])}${status==="unsupported" ? `<b>${esc(values[key])}</b>` : input}</label>`;
    }).join("");
    fields.innerHTML = `<p>${esc(t.firmware)} ${esc(version?.firmware || "–")} · ${esc(t.hardware)} ${esc(version?.hardware || "–")}</p>
      <div class="grid">${controls}</div>`;
    if (status !== "unsupported") {
      fields.original = values;
      saveButton.disabled = false;
    }
  }

  _resetCard() {
    const t = this._deviceTexts();
    if (!t) return "";
    return `<div class="card"><h2>${esc(t.reset)}</h2>
      <p>${esc(t.scope)}</p><div class="bar">${["factory","calibration"].map(kind =>
        `<button class="b d" data-a="reset-open" data-k="${kind}">${esc(t[kind])}</button>`).join("")}</div>
      <p id="reset-result" role="status"></p></div>`;
  }
  _closeReset() {
    const state = this._reset;
    if (!state) return;
    this._reset = null;
    state.dialog.close();
    state.dialog.remove();
    if (state.token) this._ws("device_reset", {...state.request, step:"cancel", token:state.token}).catch(()=>{});
  }
  _openReset(kind) {
    this._closeReset();
    const t = this._deviceTexts();
    const dialog = document.createElement("dialog");
    dialog.className = "device-reset";
    dialog.setAttribute("aria-labelledby","reset-title");
    const request = {kind,language:this._language()};
    const state = this._reset = {dialog, request};
    const result = this.shadowRoot.querySelector("#reset-result");
    result.textContent = "";
    const word = t[kind+"_word"];
    const normalize = value => value.trim().normalize("NFC").toLowerCase();
    dialog.innerHTML = `<h2 id="reset-title">${esc(t[kind])}</h2>
      <p>${esc(t[kind+"_warning"])}</p><p>${esc(t.scope)}</p>
      <div class="confirm-space"><label class="f" hidden>${esc(t.type)} <b>${esc(word)}</b>
      <input autocomplete="off" autocorrect="off" spellcheck="false"></label></div>
      <div class="confirm-row"><button class="b d" disabled>${esc(t[kind])}</button>
      <button class="b p">${esc(t.next)}</button></div>
      <button class="b cancel">${esc(t.cancel)}</button>`;
    this.shadowRoot.append(dialog);
    const [confirm, next, cancel] = dialog.querySelectorAll("button");
    const input = dialog.querySelector("input");
    confirm.style.visibility = "hidden";
    cancel.onclick = () => this._closeReset();
    dialog.oncancel = e => {e.preventDefault();this._closeReset();};
    dialog.onclose = () => {if(this._reset === state) this._closeReset();};
    input.oninput = () => {confirm.disabled = !state.token || !word || normalize(input.value)!==normalize(word);};
    next.onclick = async () => {
      next.disabled = true;
      const token = await this._ws("device_reset", {...request,step:"begin"}).catch(()=>"blocked");
      if (this._reset !== state) {
        if (/^[0-9a-f]{32}$/.test(token)) this._ws("device_reset",{...request,step:"cancel",token}).catch(()=>{});
        return;
      }
      if (!/^[0-9a-f]{32}$/.test(token)) {
        this._closeReset();
        result.textContent = t.blocked;
        return;
      }
      state.token = token;
      next.style.visibility = "hidden";
      confirm.style.visibility = "visible";
      dialog.querySelector("label").hidden = false;
      input.value = "";
      input.focus();
    };
    confirm.onclick = async () => {
      if (this._reset !== state || !state.token || request.language !== this._language()
          || !word || normalize(input.value)!==normalize(word)) return;
      const token = state.token;
      state.token = null;
      this._closeReset();
      result.textContent = t.waiting;
      const status = await this._ws("device_reset",{...request,step:"confirm",token,word:input.value}).catch(()=>"unknown");
      result.textContent = t[status] || t.unknown;
      if (result.isConnected && status !== "blocked") this._deviceSettings();
    };
    dialog.showModal();
    cancel.focus();
  }

  // statistics: finished runs without battery ID per program (decision 18.12.2026)
  _unlabeledCard() {
    const st = this._cfg.unlabeled_stats;
    if (!st) return "";
    const since = st.since ? new Date(st.since * 1000).toLocaleDateString(LOC()) : "–";
    const rows = st.rows.length
      ? `<table class="stat"><tr><th>${esc(T("Programm"))}</th><th>${esc(T("Anzahl"))}</th></tr>${st.rows
          .map((x) => `<tr><td>${esc(PM(x.label))}</td><td>${x.count}</td></tr>`).join("")}
          <tr><td><b>${esc(T("Gesamt"))}</b></td><td><b>${st.total}</b></td></tr></table>`
      : `<p class="muted">${esc(T("Noch kein Vorgang ohne Nummer."))}</p>`;
    const reset = this._unlabeledConfirm
      ? `<div class="msg warn" role="alert">${esc(T("Zähler wirklich auf null setzen?"))}
          <div class="bar" style="margin-top:8px"><button class="b p" data-a="unlabeled-reset-yes">${esc(T("Zurücksetzen"))}</button>
          <button class="b" data-a="unlabeled-reset-no">${esc(T("Abbrechen"))}</button></div></div>`
      : `<button class="b" data-a="unlabeled-reset" ${st.total ? "" : "disabled"}>${esc(T("Zähler zurücksetzen"))}</button>`;
    return `<div class="card"><h2>${esc(T("Vorgänge ohne Nummer"))}</h2>
      <p class="muted">${esc(T("Abgeschlossene Vorgänge ohne Akkunummer je Programm, gezählt seit {since}. Abbrüche und Fehler zählen nicht.", { since }))}</p>
      ${rows}<div class="bar" style="margin-top:8px">${reset}</div></div>`;
  }

  _settingsTab() {
    const s = this._cfg.settings;
    const svc = (this._svc || []).filter((x) => x !== "send_message" && x !== "notify");
    // saved targets whose service is missing right now (app logged out) stay
    // listed and selected, so saving does not drop them silently
    const boxes = (key) => {
      const missing = s[key].filter((x) => !svc.includes(x));
      const all = [...svc, ...missing];
      if (!all.length) return `<p class="muted">${esc(T("Keine Benachrichtigungsdienste gefunden. Ist die HA-App auf den Handys angemeldet?"))}</p>`;
      return all
        .map((x) => `<label class="chk"><input type="checkbox" data-set="${key}" value="${esc(x)}" ${s[key].includes(x) ? "checked" : ""}>notify.${esc(x)}${missing.includes(x) ? ` <span class="muted">${esc(T("(gerade nicht verfügbar)"))}</span>` : ""}</label>`)
        .join("") + `<button class="b" data-a="push-test" data-k="${key}">${esc(T("Testnachricht senden"))}</button>
          <div class="muted" role="status" style="overflow-wrap:anywhere"></div>`;
    };
    const pages = Object.values(this._hass.panels || {})
      .filter((x) => x.component_name === "lovelace" || x.url_path === "mc3000")
      .map((x) => [`/${x.url_path}`, x.title || (x.url_path === "lovelace" ? T("Übersicht") : x.url_path)]);
    const chemBoxes = (this._cfg.chemistries || [])
      .map((c) => `<label class="chk"><input type="checkbox" data-chem="${esc(c.key)}" ${this._chemOn(c.key) ? "checked" : ""}>${esc(M(c.label))}</label>`)
      .join("");
    return `<div class="card"><h2>${esc(T("Akkuchemien"))}</h2>
      <p class="muted">${esc(T("Nur eingeschaltete Chemien erscheinen unter „Programme & Regeln“, in der Programmwahl und beim Anlegen von Akkus und Akkutypen. Vorhandene Akkus einer abgeschalteten Chemie bleiben in der Akkuliste, lassen sich aber nicht starten."))}</p>
      ${chemBoxes}
      <label class="chk" style="margin-top:12px"><input type="checkbox" data-b="overlap_warning" ${s.overlap_warning !== false ? "checked" : ""}>${esc(T("Bei Akkus mit Nummer warnen, wenn die Spannung auch zu einer anderen Chemie passt"))}</label>
      <p class="muted">${esc(T("Schalte das nur ab, wenn du Aufkleber und Nummer immer vergleichst. Mit der falschen Chemie kann ein Akku überladen werden. Beim Laden ohne Nummer warnt die Karte immer."))}</p>
      <div class="bar" style="margin-top:16px"><button class="b p" data-a="settings-save">${esc(T("Speichern"))}</button></div></div>
      <div class="card"><h2>${esc(T("Benachrichtigungen"))}</h2>
      <p class="muted">${esc(T("Der Test geht an die hier angehakten Empfänger, auch vor dem Speichern. Prüfe den Empfang am Handy."))}</p>
      <h3>${esc(T("„Akku fertig“ und Fehler"))}</h3>${boxes("notify_targets")}
      <h3>${esc(T("Erinnerungen zur Akkupflege"))}</h3>${boxes("reminder_targets")}
      <h3>${esc(T("Antippen öffnet"))}</h3>
      <label class="f">${esc(T("Dashboard oder Seite, z. B. /mc3000 oder /dashboard-akkus/laden"))}
        <input data-u="notify_url" list="mc-pages" value="${esc(s.notify_url || "/mc3000")}"></label>
      <datalist id="mc-pages">${pages.map(([u, t]) => `<option value="${esc(u)}">${esc(t)}</option>`).join("")}</datalist>
      ${this._careSettings(s)}
      <div class="bar" style="margin-top:16px"><button class="b p" data-a="settings-save">${esc(T("Speichern"))}</button></div></div>
      ${this._deviceCard()}
      ${this._resetCard()}
      <div class="card"><h2>${esc(T("Smarte Steckdose"))}</h2>
      <p class="muted">${esc(T("Hängt das Ladegerät an einer schaltbaren Steckdose, kannst du es in der Karte ein- und ausschalten. Leistung und Energie erscheinen in der Karte, der Verbrauch des letzten beendeten Vorgangs in den Akkudetails."))}</p>
      <div id="plugform"></div>
      <label class="chk" style="margin-top:12px"><input type="checkbox" data-b="plug_auto_off" ${s.plug_auto_off ? "checked" : ""}>${esc(T("Ausschalten, wenn alle Schächte fertig sind (auch nach einem Fehler) und ihre Daten gespeichert sind"))}</label>
      <div class="grid"><label class="f">${esc(T("Wartezeit (Minuten)"))}<input type="number" data-n="plug_off_delay_min" value="${s.plug_off_delay_min ?? 2}"></label></div>
      <p class="muted">${esc(T("Läuft noch ein Schacht oder schlägt das Speichern fehl, bleibt das Ladegerät an. Bei einem Fehler oder Verbindungsabbruch bietet die Nachricht in der HA-App „Ladegerät ausschalten“ an. Fehler bleiben in der Karte stehen, bis du sie bestätigst. Den Button gibt es nur bei Diensten der HA-App (notify.mobile_app_…), nicht bei Gruppen."))}</p>
      <label class="chk"><input type="checkbox" data-b="emergency_button" ${s.emergency_button !== false ? "checked" : ""}>${esc(T("Not-Aus-Knopf anzeigen (Karte und Tab „Lader“)"))}</label>
      <p class="muted">${esc(T("Ausgeblendet schaltest du das Ladegerät über „Ausschalten“ oben in der Karte ab. Meldet die Steckdose keinen Zustand, fehlt auch „Ausschalten“. Einen ausgelösten Not-Aus entriegelst du erst, wenn der Knopf wieder eingeblendet ist."))}${this._chargers.length > 1 ? ` <b>${esc(T("Gilt für alle Ladegeräte."))}</b>` : ""}</p>
      <div class="bar" style="margin-top:16px"><button class="b p" data-a="settings-save">${esc(T("Speichern"))}</button></div></div>
      ${this._unlabeledCard()}
      <div class="card"><h2>${esc(T("Messdaten"))}</h2>
      <p class="muted">${esc(T("Gespeichert werden je Akku die Verläufe der letzten fünf Kapazitätstests und zehn Ladungen, je höchstens 150 Messpunkte. Daraus soll die Prognose für NiMH genauer werden."))}</p>
      <button class="b" data-a="curves-export">${esc(T("Messdaten herunterladen (JSON)"))}</button></div>
      <div class="card"><h2>${esc(T("Dashboard-Karte"))}</h2>
      <p class="muted">${esc(T("Im Dashboard „Karte hinzufügen“ und „SkyRC MC3000“ wählen. Titel und „Zurück zur Übersicht nach“ stellst du im Karteneditor ein, z. B. 15 Sekunden für ein Wanddisplay. In YAML:"))}</p>
      <pre style="background:color-mix(in srgb,var(--ink) 6%,transparent);padding:10px;border-radius:6px;overflow:auto">${esc(T("type: custom:mc3000-card\ntitle: Ladegerät\nreset_after: 15   # z. B. auf einem Wanddisplay"))}</pre></div>`;
  }
  /* ------------------------------------------------------------ events */
  _input(e) {
    const t = e.target;
    if (t.id === "sort-key" && e.type === "change") {
      this._changeSort(t.value,this._sort.desc);
      this.shadowRoot.querySelector("#sort-key")?.focus({preventScroll:true});
      return;
    }
    if (t.dataset.f) {
      if (e.type === "change" && t.type === "text") return;
      this._bulkConfirm = false;
      this._filter[t.dataset.f] = t.type === "checkbox" ? t.checked : t.value;
      this._filterClosed = Object.values(this._filter).some(Boolean) ? new Set() : null;
      // Keep the search field and any open form attached while filtering.
      const template = document.createElement("template");
      template.innerHTML = this._cellsTab();
      this.shadowRoot.querySelector("#results").replaceWith(template.content.querySelector("#results"));
    } else if (t.dataset.t) {
      this._typesDirty = true;
      const [i, k] = t.dataset.t.split(".");
      this._types[Number(i)][k] = t.value;
      this._clearTypesError();
      if (k === "key") this.shadowRoot.getElementById(`kh${i}`).textContent = this._keyProblem(t.value);
    } else if (t.dataset.s && e.type === "input") {
      const s = this._series;
      if (t.dataset.s === "model") {
        s.model = t.value;
        s.nominal = null;
        s.startTouched = false;
        const model = this._seriesDefaults();
        this.shadowRoot.querySelector('[data-s="start"]').value = s.start;
        this.shadowRoot.querySelector('[data-s="nominal"]').value = model.mah;
      } else {
        s[t.dataset.s] = t.value;
        if (t.dataset.s === "start") s.startTouched = true;
      }
      this.shadowRoot.querySelector("#range").textContent = this._seriesRange();
    } else if (t.dataset.ord) {
      if (e.type !== "change") return;
      const [chem, key] = t.dataset.ord.split(".");
      const o = this._order[chem];
      o.hidden = t.checked ? o.hidden.filter((x) => x !== key) : [...new Set([...o.hidden, key])];
      if (o.order.every((x) => o.hidden.includes(x))) {
        o.hidden = o.hidden.filter((x) => x !== key);
        t.checked = true;
        this._flash("err", T("Mindestens ein Programm muss direkt sichtbar bleiben."));
      }
    } else if (t.dataset.pm || t.dataset.pn || t.dataset.pf || t.dataset.pcopy || t.dataset.ptype) {
      if (e.type !== "change" && !t.dataset.pn && !(t.dataset.pf && t.tagName === "INPUT")) return;
      this._programInput(t);
    } else if (t.dataset.e) {
      this._edit[t.dataset.e] = t.type === "checkbox" ? t.checked : t.value;
      if (e.type === "change" && ["capacity_mah", "nominal_mah"].includes(t.dataset.e)) this._refreshPreview(false);
    }
  }

  _clearTypesError() {
    this._typesError = "";
    const box = this.shadowRoot.querySelector("#types-error");
    if (box) box.hidden = true;
  }

  _programInput(t) {
    this._typesDirty = true;
    this._clearTypesError();
    if (this._ask) { this._ask = null; this._render(); }  // a change voids an open question
    const [i, fn, field] = (t.dataset.pm || t.dataset.pn || t.dataset.pf || t.dataset.pcopy || t.dataset.ptype).split(".");
    const type = this._types[Number(i)];
    const progs = (type.programs = type.programs || {});
    const fnInfo = (k) => (type.functions || []).find((f) => f.key === k);
    const ownOf = (k) => ({ name: fnInfo(k).label, values: { ...fnInfo(k).template } });
    if (t.dataset.pm) {
      if (t.value === "own") progs[fn] = progs[fn]?.values ? progs[fn] : ownOf(fn);
      else if (t.value === "std") progs[fn] = { std: true };
      else delete progs[fn];
      // the first own program: keep all other standards offered unless removed later
      return this._render();
    }
    if (t.dataset.pn) { progs[fn].name = t.value; return; }
    if (t.dataset.pf) { progs[fn].values[field] = t.value; return; }
    if (t.dataset.pcopy && t.value) {
      const target = t.value;
      const tpl = { ...fnInfo(target).template };
      for (const k of Object.keys(tpl)) if (k in progs[fn].values) tpl[k] = progs[fn].values[k];
      const apply = () => { progs[target] = { name: `${progs[fn].name} (${fnInfo(target).label})`.slice(0, 40), values: tpl }; };
      if (progs[target])
        return this._askFirst(T(progs[target].values ? "{program} hat schon ein eigenes Programm. Ersetzen?" : "{program} hat schon das Standardprogramm übernommen. Ersetzen?", { program: PM(fnInfo(target).label) }), T("Ersetzen"), apply);
      apply();
      return this._render();
    }
    if (t.dataset.ptype && t.value !== "") {
      const other = this._types[Number(t.value)];
      const op = (other.programs = other.programs || {});
      const apply = () => {
        op[fn] = { name: progs[fn].name, values: { ...progs[fn].values } };
        setTimeout(() => this._flash("ok", T("Nach {type} kopiert. Mit „Speichern“ übernehmen.", { type: TN(other.label) || other.key })));
      };
      if (op[fn])
        return this._askFirst(T(op[fn].values ? "{type} hat für {program} schon ein eigenes Programm. Ersetzen?" : "{type} hat für {program} schon das Standardprogramm übernommen. Ersetzen?", { type: TN(other.label) || other.key, program: PM(fnInfo(fn).label) }), T("Ersetzen"), apply);
      apply();
      return this._render();
    }
  }

  // two-step confirmation inside the panel instead of browser dialogs
  // Anything typed or ticked that has not been saved yet?
  _unsaved() {
    const e = this._edit;
    if (e) return ["nominal_mah", "capacity_mah", "note"].some((k) => String(e[k] ?? "") !== String(e.cell[k] ?? ""));
    // compared as text: an input gives "2000", the stored value is 2000
    const text = (v) => JSON.stringify(v, (_k, x) => (typeof x === "number" ? String(x) : x ?? ""));
    if (this._typesDirty && text(this._types) !== text(this._cfg?.types)) return true;
    if (this._plugDirty) return true;
    if (this._order && JSON.stringify(this._order) !== this._orderSaved) return true;
    return [...this.shadowRoot.querySelectorAll(`${DRAFT_FIELDS},[data-device]`)].some(changedField);
  }

  // The question is added to the page as it is: drawing the tab again would
  // already lose the inputs.
  _askLeave(action, label, key = "") {
    this.shadowRoot.querySelector("#leave")?.remove();
    const box = document.createElement("div");
    box.id = "leave";
    box.className = "msg warn";
    box.setAttribute("role", "alert");
    box.innerHTML = `${esc(T("Deine Änderungen sind noch nicht gespeichert."))}
      <div class="bar" style="margin-top:8px"><button class="b" data-a="leave-no">${esc(T("Hier bleiben"))}</button><button class="b d" data-a="${action}" data-k="${esc(key)}">${esc(label)}</button></div>`;
    this.shadowRoot.querySelector(".wrap").prepend(box);
    box.scrollIntoView({ block: "center" });
    box.querySelector("button").focus({ preventScroll: true });
  }

  _damagedNote() {
    const { cells = [], types = [], reused = [], unfit = [] } = this._cfg?.damaged || {};
    const old = (u) => `${u.code} (${[u.chem ? T(u.chem) : T("Akkutyp unbekannt"), u.max_ma ? T("höchstens {ma} mA", { ma: u.max_ma }) : ""].filter(Boolean).join(", ")})`;
    const other = unfit.length ? `<div class="msg warn" role="status">${esc(T("Nicht übernommene Akkus: {list}. Der Akkutyp mit demselben Kürzel lädt jetzt anders oder der frühere Akkutyp ist nicht bekannt. Die Akkus bleiben gespeichert, werden aber nicht verwendet. Passen Akkuchemie, Ströme und Programme des Akkutyps wieder zu den alten Werten, kommen sie nach einem Neustart von Home Assistant zurück. Akkus mit unbekanntem Akkutyp musst du neu anlegen.", { list: unfit.map(old).join(", ") }))}</div>` : "";
    const again = other + (reused.length ? `<div class="msg warn" role="status">${esc(T("Zu {list} gibt es noch ältere Daten, die Nummer ist aber neu vergeben. Die alten Daten bleiben gespeichert, werden aber nicht verwendet. Löschst du den neuen Akku und startest Home Assistant neu, kommt der alte zurück.", { list: reused.join(", ") }))}</div>` : "");
    if (!cells.length && !types.length) return again;
    const parts = [];
    if (cells.length) parts.push(T("Nicht lesbare Akkus: {list}.", { list: cells.map((c) => c.code + (c.chem ? ` (${T(c.chem)})` : "")).join(", ") }));
    if (types.length) parts.push(T("Nicht lesbare Akkutypen: {list}.", { list: types.join(", ") }));
    return `<div class="msg warn" role="status">${esc(parts.join(" "))} ${esc(T("Die Daten sind beschädigt oder der Akkutyp fehlt. Sie bleiben gespeichert, werden aber nicht verwendet. Fehlt nur der Akkutyp, lege ihn mit demselben Kürzel und derselben Akkuchemie wieder an und starte Home Assistant neu."))}</div>${again}`;
  }

  _askFirst(text, yes, action) {
    this._ask = { text, yes, action };
    this._render();
    this.shadowRoot.querySelector('[data-a="ask-yes"]')?.scrollIntoView({ block: "center" });
  }

  _askBox() {
    if (!this._ask) return "";
    return `<div role="alert" class="msg warn">${esc(this._ask.text)}
      <div class="bar" style="margin-top:8px"><button class="b d" data-a="ask-yes">${esc(this._ask.yes)}</button><button class="b" data-a="ask-no">${esc(T("Abbrechen"))}</button></div></div>`;
  }

  async _click(e) {
    const el = e.target.closest("[data-a]");
    if (!el) return;
    const a = el.dataset.a;
    const save = a === "care-change" || a === "care-done" || a === "save" || a === "no-suggest" || a.endsWith("-save");
    if (this._saving) return;
    if (a === "retry-load") return this._load(true);
    if (this._syncBlocked && (save || a.endsWith("del-yes")))
      return this._syncError(T("Die Daten sind noch nicht aktuell."));
    if (a === "save" && this._edit?.conflict) return;
    if (save) {
      this._saving = true;
      if (this._edit) this.shadowRoot.querySelector(".wrap").inert = true;
      el.disabled = true;
    }
    try {
      switch (a) {
        case "group-view":
        case "group-toggle":
        case "groups-open":
        case "groups-close":
          return this._changeGroups(a,el.dataset.k);
        case "direction":
          this._changeSort(this._sort.key,!this._sort.desc);
          this.shadowRoot.querySelector('[data-a="direction"]')?.focus({preventScroll:true});
          return;
        case "plot-pick":
        case "plot-prev":
        case "plot-next":
        case "plot-toggle": {
          const editor = this._edit, times = editor.plotTimes;
          if (a === "plot-toggle") editor[el.dataset.series] = !editor[el.dataset.series];
          else if (a === "plot-pick") {
            const px = new DOMPoint(e.clientX, e.clientY).matrixTransform(el.getScreenCTM().inverse()).x;
            const target = editor.plotStart + (px-47)/266 * (editor.plotEnd-editor.plotStart);
            editor.plotTime = times.reduce((a,b) => Math.abs(b-target)<Math.abs(a-target) ? b : a);
          } else {
            const i = times.includes(editor.plotTime) ? times.indexOf(editor.plotTime) : times.length-1;
            editor.plotTime = times[i + (a==="plot-prev" ? -1 : 1)];
          }
          this.shadowRoot.querySelector("#health-plot").innerHTML = this._healthPlot(editor);
          return;
        }
        case "menu":
          this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
          return;
        case "leave-no":
          this.shadowRoot.querySelector("#leave")?.remove();
          return;
        case "charger":
        case "charger-yes": {
          if (el.dataset.k === this._entry) return;
          if (a === "charger" && this._unsaved()) return this._askLeave("charger-yes", T("Verwerfen und wechseln"), el.dataset.k);
          this._entry = el.dataset.k;
          try { localStorage.setItem(CHARGER_KEY, this._entry); } catch { /* not remembered */ }
          this._ask = this._card = this._cfg = this._plugBox = this._plugDraft = null;
          this._plugDirty = false;
          await this._load();
          this.shadowRoot.querySelector("#chargers .on")?.focus({preventScroll: true});
          return;
        }
        case "leave-yes":
        case "tab":
          if (a === "tab" && this._unsaved()) return this._askLeave("leave-yes", T("Verwerfen und wechseln"), el.dataset.k);
          this._order = null;
          this._ask = null;
          this._typesError = "";
          this._bulkConfirm = false;
          this._unlabeledConfirm = false;
          this._typesDirty = this._plugDirty = false;
          this._tab = el.dataset.k;
          this._card = this._edit = this._types = this._cfg = null;
          this._rem = this._cells = this._active = this._svc = this._visible = null;
          this._plugBox = this._plugDraft = null;
          this._loading = this._syncBlocked = false;
          return this._load();
        case "series":
          this._series = { model: this._models()[0]?.key, count: 4, start: 1, nominal: null, note: "" };
          return this._render();
        case "single":
          this._series = { single: true, model: this._models()[0]?.key, count: 1, start: 1, nominal: null, note: "" };
          return this._render();
        case "curves-export": {
          const data = await this._ws("curves_export");
          const url = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: "application/json" }));
          const link = document.createElement("a");
          link.href = url;
          link.download = `mc3000-messdaten-${new Date().toISOString().slice(0, 10)}.json`;
          link.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          return;
        }
        case "series-cancel":
          this._series = null;
          return this._render();
        case "series-save": {
          const s = this._series;
          const m = this._models().find((x) => x.key === s.model);
          const res = await this._ws("cell_series", {
            model: s.model,
            count: Number(s.count),
            start: Number(s.start),
            nominal_mah: Number(s.nominal ?? m.mah),
            note: s.note || "",
          });
          this._series = null;
          await this._load();
          return this._flash("ok", res.codes.length === 1 ? T("Angelegt: {code}.", { code: res.codes[0] }) : T("Angelegt: {first} bis {last}.", { first: res.codes[0], last: res.codes[res.codes.length - 1] }));
        }
        case "pick": {
          const k = el.dataset.k;
          if (this._picked.has(k)) this._picked.delete(k);
          else this._picked.add(k);
          this._bulkConfirm = false;
          return this._render();
        }
        case "pick-all": {
          const vis = this._visible || [];
          const all = vis.length && vis.every((k) => this._picked.has(k));
          vis.forEach((k) => (all ? this._picked.delete(k) : this._picked.add(k)));
          this._bulkConfirm = false;
          return this._render();
        }
        case "bulk-clear":
          this._picked.clear();
          this._bulkConfirm = false;
          return this._render();
        case "bulk-del":
          this._bulkConfirm = [...this._picked];
          this._render();
          this.shadowRoot.querySelector('[role="alert"]')?.scrollIntoView({block: "center"});
          return;
        case "bulk-cancel":
          this._bulkConfirm = false;
          return this._render();
        case "bulk-del-yes": {
          const codes = this._bulkConfirm;
          this._bulkConfirm = false;
          if (!codes || !codes.length || codes.length !== this._picked.size ||
              codes.some(k => !this._picked.has(k))) return this._render();
          el.disabled = true;
          const res = await this._ws("cell_delete", { codes });
          codes.forEach(k => this._picked.delete(k));
          await this._load();
          return this._flash("ok", T("Gelöscht: {codes}", { codes: res.deleted.join(", ") }));
        }
        case "edit":
          return this._openEditor(el.dataset.k);
        case "back":
          // "Cancel" below the form says it itself and does not ask
          if ("ask" in el.dataset && this._unsaved()) return this._askLeave("back", T("Verwerfen und zurück"));
          this._detailKey = this._edit = null;
          if (this._syncBlocked) await this._load();
          else this._render();
          if (!this._edit && !this._err && ["cells", "rem"].includes(this._tab))
            this.scrollTop = this._listTop ?? 0;
          return;
        case "apply-suggest":
          this._edit.capacity_mah = this._edit.cell.suggest_capacity;
          this._edit.dismissSuggest = true;
          this._render();
          return this._refreshPreview(false);
        case "no-suggest": {
          const { cell } = this._edit;
          const { ts, mah } = cell.last_test;
          await this._ws("cell_decline_capacity", { code: cell.code, ts, mah });
          cell.suggest_capacity = null;
          return this._render();
        }
        case "save": {
          const ed = this._edit;
          const detailTop = this.scrollTop;
          await this._ws("cell_save", {
            code: ed.cell.code,
            nominal_mah: Number(ed.nominal_mah),
            capacity_mah: Number(ed.capacity_mah),
            note: ed.note,
          });
          const code = ed.cell.code;
          await this._load();
          if (ed !== this._edit || this._err || this._syncBlocked) return;
          if (!await this._openEditor(code)) return;
          this.scrollTop = detailTop;
          return this._flash("ok", T("{code} gespeichert.", { code }));
        }
        case "del":
          this._edit.confirmDelete = true;
          return this._render();
        case "del-yes": {
          const code = this._edit.cell.code;
          await this._ws("cell_delete", { codes: [code] });
          this._edit = null;
          this._picked.delete(code);
          await this._load();
          return this._flash("ok", T("{code} gelöscht.", { code }));
        }
        case "type-add":
          {
            const groups = this._cfg.chem_groups || {};
            const chem = Object.keys(this._cfg.chem_labels || {}).find((k) => this._chemOn(groups[k])) || "eneloop";
            this._typesDirty = true;
            this._typesError = "";
          this._types.push({ key: "", label: "", chem, mah: 2000, used: 0 });
          }
          return this._render();
        case "ord-move": {
          const [chem, key, dir] = el.dataset.k.split(".");
          const list = this._order[chem].order;
          const i = list.indexOf(key), j = i + Number(dir);
          if (j < 0 || j >= list.length) return;
          [list[i], list[j]] = [list[j], list[i]];
          return this._render();
        }
        case "ask-yes": {
          const a = this._ask;
          this._ask = null;
          await a.action();
          return this._render();
        }
        case "ask-no":
          this._ask = null;
          return this._render();
        case "prog-open": {
          const i = Number(el.dataset.i);
          this._progType = this._progType === i ? null : i;
          this._render();
          if (this._progType != null) this.shadowRoot.querySelector("#prog-card")?.scrollIntoView({ block: "start" });
          return;
        }
        case "prog-adopt": {
          const t = this._types[Number(el.dataset.i)];
          for (const f of t.functions || []) if (!t.programs?.[f.key]) t.programs[f.key] = { std: true };
          this._typesDirty = true;
          this._typesError = "";
          return this._render();
        }
        case "unlabeled-reset":
          this._unlabeledConfirm = true;
          return this._render();
        case "unlabeled-reset-no":
          this._unlabeledConfirm = false;
          return this._render();
        case "unlabeled-reset-yes":
          await this._ws("unlabeled_reset", { confirmed: true });
          this._unlabeledConfirm = false;
          await this._load();
          return this._flash("ok", T("Zähler zurückgesetzt."));
        case "backup-clear":
          this._backupConfirm = true;
          return this._render();
        case "backup-clear-no":
          this._backupConfirm = false;
          return this._render();
        case "backup-clear-yes":
          await this._ws("override_backup_clear", { confirmed: true });
          this._backupConfirm = false;
          await this._load();
          return this._flash("ok", T("Frühere Werte gelöscht."));
        case "type-del":
          this._typesDirty = true;
          this._types.splice(Number(el.dataset.i), 1);
          this._typesError = "";
          return this._render();
        case "types-reset":
          this._typesDirty = false;
          this._types = null;
          this._typesError = "";
          return this._render();
        case "types-save": {
          this._clearTypesError();
          const bad = this._types.findIndex((t) => !t.used && this._keyProblem(t.key, true));
          if (bad >= 0 && this._ask) { this._ask = null; this._render(); }
          const field = this.shadowRoot.querySelector(`[data-t="${bad}.key"]`);
          if (field) {
            this.shadowRoot.getElementById(`kh${bad}`).textContent = this._keyProblem(this._types[bad].key, true);
            field.scrollIntoView({ block: "center" });
            return field.focus({ preventScroll: true });
          }
          const num = (v) => (v === "" || v == null ? null : Number(v));
          const progNum = (p) => (p?.values ? { ...p, values: Object.fromEntries(Object.entries(p.values).map(([k, v]) => [k, num(v)])) } : p);
          // built when actually saving, so edits made while a question is open count
          const collect = () => this._types.map(({ used, functions, chemistry, breakin_note, ...t }) => ({
            ...t, mah: Number(t.mah), max_ma: num(t.max_ma), test_cut_mv: num(t.test_cut_mv),
            programs: Object.fromEntries(Object.entries(t.programs || {}).map(([k, p]) => [k, progNum(p)])),
          }));
          // F13: warn before a used type gets its first own program
          const before = Object.fromEntries((this._cfg.types || []).map((t) => [t.key, this._ownCount(t)]));
          const newly = this._types.filter((t) => t.used > 0 && this._ownCount(t) > 0 && !before[t.key]);
          const warn = newly.map((t) => {
            const fns = (t.functions || []).filter((f) => !t.programs?.[f.key]);
            const off = fns.map((f) => PM(f.label));
            return off.length ? T(t.used === 1 ? "{type}: 1 Akku bekommt dann nur noch die gewählten Programme. Nicht mehr angeboten: {list}." : "{type}: {n} Akkus bekommen dann nur noch die gewählten Programme. Nicht mehr angeboten: {list}.", { type: TN(t.label) || t.key, n: t.used, list: off.join(", ") }) + (fns.some((f) => f.key === "test") ? T(" Ohne Kapazitätstest entfallen Testvorschlag und Test-Erinnerung.") : "") : "";
          }).filter(Boolean);
          const save = async () => {
            try {
              await this._ws("types_save", { types: collect() });
            } catch (err) {
              if (this._tab !== "types") throw err;
              this._typesError = err.message || String(err);
              this._render();
              return this.shadowRoot.querySelector("#types-error")?.scrollIntoView({ block: "center" });
            }
            this._typesDirty = false;
            this._types = null;
            await this._load();
            this._flash("ok", T("Akkutypen gespeichert."));
          };
          if (warn.length) return this._askFirst(`${warn.join(" ")} ${T("Trotzdem speichern?")}`, T("Trotzdem speichern"), save);
          return save();
        }
        case "rules-save": {
          const rules = {};
          this.shadowRoot.querySelectorAll("[data-r]").forEach((i) => i.value.trim() !== "" && (rules[i.dataset.r] = Number(i.value)));
          try {
            await this._ws("config_save", { rules, settings: { program_order: this._order || {} } });
          } catch (err) {
            // name the field as it is shown and go there
            const key = /^(\w+): /.exec(err.message)?.[1];
            const input = key && this.shadowRoot.querySelector(`label [data-r="${key}"]`);
            if (!input) throw err;
            const fold = input.closest("details");
            if (fold) fold.open = true;
            input.scrollIntoView({ block: "center" });
            input.focus({ preventScroll: true });
            const name = [fold?.querySelector("summary b").textContent, input.parentElement.firstChild.textContent].filter(Boolean).join(", ");
            return this._flash("err", M(err.message).replace(key, () => name));
          }
          this._order = null;
          await this._load();
          return this._flash("ok", T("Regeln gespeichert."));
        }
        case "care-done": {
          const rem = await this._ws("care_done", { key: el.dataset.k, revision: this._care.revision });
          if (this._tab !== "rem" || this._edit) return;
          this._care = rem;
          this._rem = rem.reminders;
          this._remCount = this._rem.length;
          this._render();
          return this._flash("ok", T(el.dataset.k.startsWith("weak:") ? "Hinweis gelöscht. Er kommt wieder, wenn sich die Bewertung ändert." : "Hinweis gelöscht. Die Frist beginnt ab heute neu."));
        }
        case "care-change": {
          const rem = await this._ws("care_change", {days:Number(el.dataset.days),
            revision:this._care.revision, ...(el.dataset.k ? {key:el.dataset.k} : {})});
          if (this._tab !== "rem" || this._edit) return;
          this._care = rem;
          this._rem = rem.reminders;
          this._remCount = this._rem.length;
          this._render();
          if (!el.dataset.k && !Number(el.dataset.days))
            this._flash("ok", T("Pause beendet. Versand zum nächsten Termin."));
          return;
        }
        case "care-reset":
          for (const input of this.shadowRoot.querySelectorAll("[data-care]")) {
            if (input.dataset.care === el.dataset.k)
              input.value = this._cfg.settings.care_defaults[el.dataset.k][input.dataset.field];
          }
          return this._flash("ok", T("Standardwerte eingesetzt. Bitte noch speichern."));
        case "push-test": {
          const group = el.dataset.k;
          const targets = Array.from(this.shadowRoot.querySelectorAll(`[data-set="${group}"]:checked`), i => i.value);
          const note = el.nextElementSibling;
          if (!targets.length) {
            note.textContent = T("Wähle zuerst einen Empfänger aus.");
            return;
          }
          el.disabled = true;
          note.textContent = T("Test läuft …");
          try {
            const results = await this._ws("push_test", {group, targets});
            const labels = {accepted: "Auftrag angenommen", missing: "Dienst nicht verfügbar",
              timeout: "Keine Rückmeldung, Versand unklar", failed: "Versand fehlgeschlagen"};
            note.textContent = Object.entries(results).map(([name, status]) =>
              `notify.${name} – ${T(labels[status])}`).join(" · ");
          } catch {
            note.textContent = T("Keine Rückmeldung von Home Assistant. Prüfe den Empfang am Handy.");
          } finally {
            el.disabled = false;
          }
          return;
        }
        case "settings-save": {
          const settings = { notify_targets: [], reminder_targets: [] };
          for (const input of this.shadowRoot.querySelectorAll("[data-care]")) {
            if (!input.validity.valid) {
              input.closest("details").open = true;
              input.reportValidity();
              return;
            }
            const values = settings.care_intervals ||= {};
            (values[input.dataset.care] ||= {})[input.dataset.field] = Number(input.value);
          }
          this.shadowRoot.querySelectorAll("[data-set]").forEach((i) => i.checked && settings[i.dataset.set].push(i.value));
          this.shadowRoot.querySelectorAll("[data-n]").forEach((i) => i.value.trim() !== "" && (settings[i.dataset.n] = Number(i.value)));
          this.shadowRoot.querySelectorAll("[data-u]").forEach((i) => (settings[i.dataset.u] = i.value.trim()));
          this.shadowRoot.querySelectorAll("[data-b]").forEach((i) => (settings[i.dataset.b] = i.checked));
          for (const k of ["plug_switch", "plug_power", "plug_energy"]) settings[k] = this._plugDraft?.[k] || "";
          const chemBoxes = [...this.shadowRoot.querySelectorAll("[data-chem]")];
          if (chemBoxes.length) settings.chemistries = chemBoxes.filter((i) => i.checked).map((i) => i.dataset.chem);
          await this._ws("config_save", { settings });
          this._plugDirty = false;
          this._plugDraft = null;
          this._openChem = null; // chemistries may have changed
          this._plugBox = null; // rebuilt from the saved settings
          this._plugNote = "";
          await this._load();
          return this._flash("ok", T("Einstellungen gespeichert."));
        }
        case "reset-open": return this._openReset(el.dataset.k);
        case "device-read": return this._deviceSettings();
        case "device-apply": return this._deviceSettings(true);
      }
    } catch (err) {
      this._bulkConfirm = false;
      if (this._edit) this._edit.confirmDelete = false;
      if (a === "bulk-del-yes" || a === "del-yes") this._render();
      this._flash("err", err.message || String(err));
    } finally {
      if (save) {
        this._saving = false;
        this.shadowRoot.querySelector(".wrap")?.removeAttribute("inert");
        el.disabled = false;
      }
    }
  }
}

if (!customElements.get("mc3000-panel")) customElements.define("mc3000-panel", MC3000Panel);
})();
