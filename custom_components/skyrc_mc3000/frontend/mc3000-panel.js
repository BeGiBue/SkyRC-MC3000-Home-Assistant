/* SkyRC MC3000 admin panel (sidebar). Uses Home Assistant theme variables. */
(() => {
const D = "skyrc_mc3000";
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const date = (ts) => (ts ? new Date(ts * 1000).toLocaleDateString("de-DE", { month: "2-digit", year: "numeric" }) : "–");
const dt = (ts) => (ts ? new Date(ts * 1000).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" }) : "–");

const FIELD_LABEL = {
  charge_ma: "Ladestrom (mA)",
  discharge_ma: "Entladestrom (mA)",
  charge_cut_mv: "Ladeschluss (mV)",
  discharge_cut_mv: "Entladeschluss (mV)",
  keep_mv: "Lagerspannung (mV)",
};
const RESULT_DE = { done: "fertig", error: "Fehler", aborted: "abgebrochen", stopped: "gestoppt" };
const ACTION_DE = { charge: "Schonend laden", fast: "Normal laden", turbo: "Schnell laden", storage: "Lagerspannung", test: "Kapazitätstest" };
const codeOf = (key, n) => `${key}${/\d$/.test(key) ? "-" : ""}${String(n).padStart(2, "0")}`;
// Rules that apply to every chemistry; the per-chemistry ones come from the
// backend (config_get "chemistries").
const RULE_LABELS = [
  ["Allgemein", [
    ["temp_cut_c", "Temperaturabschaltung (°C)"], ["capacity_cut_factor", "Kapazitätsgrenze (× Kapazität)"],
    ["time_limit_factor", "Zeitlimit (× erwartete Dauer, plus 30 min)"],
    ["test_rest_min", "Pause im Kapazitätstest (min)"],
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
  const when = (ts) => (ts <= now ? `<b class="due">jetzt</b>` : date(ts));
  const parts = [];
  if (d.charge_ts) parts.push(`Nachladen ${when(d.charge_ts)}`);
  let t = `Test ${when(d.test_ts)}`;
  if (d.test_charges_left === 0) t = `Test <b class="due">jetzt</b>`;
  else if (d.test_charges_left != null && d.test_ts > now)
    t += short ? ` <span class="muted">/ ${d.test_charges_left} Lad.</span>` : ` <span class="muted">oder nach ${d.test_charges_left} ${d.test_charges_left === 1 ? "Ladung" : "Ladungen"}</span>`;
  parts.push(t);
  return parts.join(short ? " · " : "<br>");
}

// Status filter of the cell list: label and test.
const testDue = (c) => !!c.due && (c.due.test_charges_left === 0 || c.due.test_ts <= Date.now() / 1000);
const CELL_FILTERS = {
  weak: ["nur schwache", (c) => c.weak],
  tested: ["nur getestete", (c) => !!c.last_test],
  untested: ["nur ungetestete", (c) => !c.last_test],
  due: ["Test fällig", testDue],
};

const WEAK_TEXT = {
  capacity: (c) => `Kapazität bei ${c.health_pct} % der Nennkapazität`,
  ir_rise: (c) => `Innenwiderstand von ${c.ir_base_mohm} auf ${c.ir_mohm} mΩ gestiegen`,
  ir_type: (c) => `Innenwiderstand ${c.ir_mohm} mΩ, andere ${c.model_label} liegen bei ${c.ir_type_mohm} mΩ`,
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

.msg{padding:10px 12px;border-radius:12px;margin-bottom:12px;font-size:14px;border:1px solid var(--line);background:var(--raised)}
.msg.err{color:var(--alarm);border-color:var(--alarm)}
.msg.ok{color:var(--petrol-text);border-color:var(--petrol)}
.msg.warn{border-color:var(--amber)}
.muted{color:var(--muted);font-size:13px}
.rule{font-size:12px;color:var(--muted)}
.man{font-size:12px;color:var(--petrol-text);font-weight:500}
.rem{padding:10px 0;border-bottom:1px solid var(--surface)}
.chk{display:flex;gap:8px;align-items:center;padding:4px 0}
code,pre{font-family:"Roboto Mono",ui-monospace,"SFMono-Regular",Consolas,monospace;font-size:14px}
@media(max-width:700px){.hide-s{display:none}}
.fbar input[data-f="q"]{width:200px}
.fbar .sp{flex:1}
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
  table.stack td.act,table.stack td.full{grid-column:1/-1}
  table.stack input,table.stack select{width:100% !important;box-sizing:border-box}
}
`;

class MC3000Panel extends HTMLElement {
  constructor() {
    super();
    this._tab = "control";
    this._filter = { q: "", model: "", state: "" };
    this._picked = new Set();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
    // folds of "Profile & Regeln" stay open or closed over re-renders
    this.shadowRoot.addEventListener(
      "toggle",
      (e) => {
        const k = e.target?.dataset?.fold;
        if (!k) return;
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
  set hass(h) {
    const first = !this._hass;
    this._hass = h;
    if (this._card) this._card.hass = h;
    if (first) this._load();
  }
  set panel(p) {
    this._entry = p?.config?.entry_id;
  }
  set narrow(n) {
    this._narrow = n;
  }
  _ws(type, extra = {}) {
    const m = { type: `${D}/${type}`, ...extra };
    if (this._entry && !type.startsWith("notify")) m.entry_id = this._entry;
    return this._hass.callWS(m);
  }
  async _load() {
    try {
      const [cells, cfg, rem, svc] = await Promise.all([
        this._ws("cells"),
        this._ws("config_get"),
        this._ws("reminders"),
        this._ws("notify_services"),
      ]);
      this._cells = cells.cells;
      const known = new Set(this._cells.map((c) => c.code));
      this._bulkConfirm = false;
      [...this._picked].forEach((k) => known.has(k) || this._picked.delete(k));
      this._active = cells.active;
      this._cfg = cfg;
      this._rem = rem.reminders;
      this._svc = svc.services;
      this._err = null;
    } catch (e) {
      this._err = e.message;
    }
    this._render();
  }
  _flash(kind, text) {
    const box = this.shadowRoot.querySelector("#feedback");
    if (!box) return;
    box.className = "msg " + kind;
    box.textContent = text;
    box.hidden = false;
    clearTimeout(this._mt);
    this._mt = setTimeout(() => { box.hidden = true; }, 5000);
  }
  _render() {
    const tabs = [
      ["control", "Lader"],
      ["cells", "Akkus"],
      ["types", "Akkutypen"],
      ["rules", "Profile & Regeln"],
      ["rem", `Erinnerungen${this._rem?.length ? " (" + this._rem.length + ")" : ""}`],
      ["settings", "Einstellungen"],
      ["manual", "Anleitung"],
    ];
    let body = "";
    if (this._tab === "manual") body = '<div id="manual">Anleitung lädt …</div>';
    else if (this._err) body = `<div class="msg err">${esc(this._err)}</div>`;
    else if (!this._cells) body = `<p class="muted">Lade …</p>`;
    else if (this._tab === "control" && !this._edit) body = `<div id="ctl"></div>`;
    else if (this._edit) body = this._editor();
    else if (this._tab === "cells") body = this._cellsTab();
    else if (this._tab === "types") body = this._typesTab();
    else if (this._tab === "rules") body = this._rulesTab();
    else if (this._tab === "rem") body = this._remTab();
    else body = this._settingsTab();
    if (this._tab !== "manual") this._manual = null;
    this.shadowRoot.innerHTML = `<style>${CSS}</style>
      <div class="top"><div class="tabs">${this._narrow ? `<button class="menu" data-a="menu" aria-label="Menü">☰</button>` : ""}${tabs
        .map(([k, l]) => `<button class="${this._tab === k && !this._edit ? "on" : ""}" data-a="tab" data-k="${k}">${l}</button>`)
        .join("")}</div></div>
      <div class="wrap"><div id="feedback" role="status" hidden></div>${body}</div>`;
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

  async _showManual(slot) {
    try {
      const url = new URL("./mc3000-manual.js", import.meta.url);
      url.search = new URL(import.meta.url).search;
      const { mountManual } = await import(url.href);
      if (slot !== this.shadowRoot.getElementById("manual")) return;
      if (this._manual) {
        slot.replaceChildren(this._manual);
      } else {
        this._manual = document.createElement("section");
        slot.replaceChildren(this._manual);
        mountManual(this._manual, this._hass?.language || "de");
        this._upgradeCards();
      }
    } catch (error) {
      slot.textContent = "Anleitung konnte nicht geladen werden. Lade die Seite neu.";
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
      const field = (key, label, ph) => `<label class="f">${label}
          <div class="pq" data-k="${key}"><input class="pqi" type="search" autocomplete="off" placeholder="${ph}"><div class="pql" hidden></div></div></label>`;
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
      : `<div class="muted" style="padding:8px 10px">Nichts gefunden</div>`;
    list.hidden = false;
  }

  // the one sensor of a kind on the plug's device, or "" if none or unclear
  _plugGuess(eid) {
    const h = this._hass;
    const dev = h.entities?.[eid]?.device_id;
    if (!dev) return { power: "", energy: "", note: "Der Schalter gehört zu keinem Gerät. Leistung und Energie bitte selbst wählen, falls vorhanden." };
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
    const part = (list, none, many) => (list.length === 1 ? "" : list.length ? `${list.length} ${many}, bitte wählen` : none);
    const notes = [part(power, "keine Leistungsmessung", "Leistungssensoren"), part(energy, "kein Energiezähler", "Energiezähler")].filter(Boolean);
    return {
      power: power.length === 1 ? power[0].entity_id : "",
      energy: energy.length === 1 ? energy[0].entity_id : "",
      note: notes.length ? `Am Gerät: ${notes.join(", ")}.` : "Leistung und Energie am Gerät gefunden und eingetragen.",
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
      slot.innerHTML = `<p class="muted">Die Ladersteuerung lädt noch. Falls sie nicht erscheint, Seite neu laden.</p>`;
      customElements.whenDefined("mc3000-card").then(() => this._render());
      return;
    }
    if (!this._card) {
      this._card = document.createElement("mc3000-card");
      this._card.setConfig({ title: "Ladegerät", ...(this._entry ? { entry_id: this._entry } : {}) });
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
    let h = `<div class="card"><h2>Akkutypen</h2>
      <p class="muted">Das Kürzel steht auf dem Aufkleber vor der Nummer, z. B. EneAA07. Endet es auf eine Ziffer, kommt ein Bindestrich dazu: LaddaAA2450-07. Die Kapazität ist der Startwert für neue Akkus dieses Typs. Typen, zu denen es schon Akkus gibt, lassen sich umbenennen, aber nicht löschen und nicht im Kürzel oder Ladertyp ändern.</p>
      <p class="muted">„NiMH (Eneloop-Typ)“ ist für Akkus mit geringer Selbstentladung wie Eneloop und LADDA, „NiMH“ für herkömmliche NiMH-Akkus.</p>
      <p class="muted">Max. Ladestrom aus dem Datenblatt begrenzt alle Ladestufen (der MC3000 schafft höchstens 3000 mA). Testende ist die Spannung, bis zu der der Kapazitätstest entlädt. Leer lassen heißt: Wert aus „Profile &amp; Regeln“.</p>
      <table class="stack"><tr><th>Kürzel</th><th>Bezeichnung</th><th>Ladertyp</th><th>Kapazität (mAh)</th><th>Max. Ladestrom (mA)</th><th>Testende (mV)</th><th>Akkus</th><th></th></tr>`;
    const groups = this._cfg.chem_groups || {};
    this._types.forEach((t, i) => {
      const used = t.used > 0;
      // a switched-off chemistry stays listed while cells of it exist; new
      // or unused types of it are hidden (and kept when saving)
      if (!used && groups[t.chem] && !this._chemOn(groups[t.chem])) return;
      h += `<tr>
        <td data-label="Kürzel"><input data-t="${i}.key" value="${esc(t.key)}" style="width:110px" ${used ? "disabled" : ""}></td>
        <td data-label="Bezeichnung"><input data-t="${i}.label" value="${esc(t.label)}" style="width:150px"></td>
        <td data-label="Ladertyp" class="full"><select data-t="${i}.chem" ${used ? "disabled" : ""}>${Object.entries(chems)
          .filter(([k]) => k === t.chem || this._chemOn(groups[k]))
          .map(([k, l]) => `<option value="${k}" ${t.chem === k ? "selected" : ""}>${esc(l)}</option>`)
          .join("")}</select></td>
        <td data-label="Kapazität (mAh)"><input type="number" step="10" min="0" data-t="${i}.mah" value="${t.mah}" style="width:80px"></td>
        <td data-label="Max. Ladestrom (mA)"><input type="number" data-t="${i}.max_ma" value="${t.max_ma ?? ""}" placeholder="3000" style="width:80px"></td>
        <td data-label="Testende (mV)"><input type="number" data-t="${i}.test_cut_mv" value="${t.test_cut_mv ?? ""}" placeholder="Regel" style="width:80px"></td>
        <td data-label="Akkus">${t.used || 0}${t.numbered === false ? ` <span class="muted">(nur ohne Nr.)</span>` : ""}</td>
        <td class="act">${used ? "" : `<button class="b d" data-a="type-del" data-i="${i}">Entfernen</button>`}</td></tr>`;
    });
    h += `</table><div class="bar" style="margin-top:12px"><button class="b" data-a="type-add">Typ hinzufügen</button>
      <span style="flex:1"></span><button class="b" data-a="types-reset">Verwerfen</button><button class="b p" data-a="types-save">Speichern</button></div></div>`;
    return h;
  }

  /* ------------------------------------------------------------- cells */
  _cellsTab() {
    const f = this._filter;
    let list = this._cells.filter(
      (c) =>
        (!f.q || c.code.toLowerCase().includes(f.q.toLowerCase()) || (c.note || "").toLowerCase().includes(f.q.toLowerCase())) &&
        (!f.model || c.model === f.model) &&
        (!f.state || CELL_FILTERS[f.state][1](c))
    );
    let h = `<div class="card"><div class="bar fbar">
      <input data-f="q" placeholder="Suchen: AAP, 18, Notiz …" value="${esc(f.q)}">
      <select data-f="model"><option value="">Alle Typen</option>${this._models(true).map(
        (t) => `<option value="${esc(t.key)}" ${f.model === t.key ? "selected" : ""}>${esc(t.label)} (${esc(t.key)})</option>`
      ).join("")}</select>
      <select data-f="state"><option value="">Alle Akkus</option>${Object.entries(CELL_FILTERS).map(
        ([k, [l]]) => `<option value="${k}" ${f.state === k ? "selected" : ""}>${l}</option>`
      ).join("")}</select>
      <span class="sp"></span><button class="b" data-a="single">Akku anlegen</button><button class="b p" data-a="series">Serie anlegen</button></div>`;
    if (this._series) h += this._seriesForm();
    h += `<div id="results">`;
    if (!this._cells.length)
      h += `<p class="muted">Noch keine Akkus angelegt. Lege zuerst unter „Akkutypen“ deine Kürzel fest. Mit „Serie anlegen“ legst du dann z. B. 16 Akkus eines Typs in einem Schritt an.</p>`;
    else {
      const allPicked = list.length > 0 && list.every((c) => this._picked.has(c.code));
      const visible = new Set(list.map(c => c.code));
      this._visible = [...visible];
      const codes = [...this._picked];
      const hidden = codes.filter(k => !visible.has(k));
      const n = codes.length;
      if (n) {
        const warning = hidden.length === 1
          ? "Achtung! Der ausgeblendete Akku wird ebenfalls gelöscht."
          : `Achtung! Die ${hidden.length} ausgeblendeten Akkus werden ebenfalls gelöscht.`;
        const numbers = keys => keys.map(esc).join(", ") || "keine";
        h += `<div class="msg warn" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
          <b>${n} ausgewählt · ${hidden.length} ausgeblendet</b><span style="flex:1"></span>
          ${this._bulkConfirm ? `
            <div role="alert" style="width:100%">
              ${hidden.length ? `<strong>${warning}</strong> ` : ""}
              Messwerte, Testergebnisse und Verlauf gehen dauerhaft verloren.
            </div>
            <div tabindex="0" style="width:100%;max-height:24vh;overflow:auto;overflow-wrap:anywhere">
              <b>Sichtbar</b> ${numbers(codes.filter(k => visible.has(k)))}<br>
              <b>Ausgeblendet</b> ${numbers(hidden)}
            </div>
            <button class="b" data-a="bulk-cancel">Abbrechen</button>
            <button class="b d" data-a="bulk-del-yes">${n} ${n === 1 ? "Akku" : "Akkus"} endgültig löschen</button>`
            : `<button class="b d" data-a="bulk-del">Löschen</button>
               <button class="b" data-a="bulk-clear">Auswahl aufheben</button>`}
          </div>`;
      }
      h += `<table class="tbl"><tr><th style="width:32px"><input type="checkbox" data-a="pick-all" aria-label="Alle auswählen" ${allPicked ? "checked" : ""}></th><th>Nr.</th><th>Typ</th><th>Gesundheit</th><th class="hide-s">IR</th><th class="hide-s">Zyklen</th><th class="hide-s">Kapazität</th><th>Fällig</th><th>Status</th></tr>`;
      for (const c of list) {
        const pct = c.health_pct;
        const col = pct == null ? "" : c.weak ? "var(--amber)" : "var(--petrol)";
        const running = c.code in (this._active || {});
        const tag = running
          ? `<span class="tag t-run">Schacht ${this._active[c.code] + 1}</span>`
          : c.weak
          ? `<span class="tag t-weak">schwach</span>`
          : `<span class="tag t-ok">ok</span>`;
        h += `<tr class="click" data-a="edit" data-k="${esc(c.code)}">
          <td><input type="checkbox" data-a="pick" data-k="${esc(c.code)}" aria-label="${esc(c.code)} auswählen" ${this._picked.has(c.code) ? "checked" : ""}></td>
          <td><b style="font-weight:500">${esc(c.code)}</b></td><td>${esc(c.model_label)}</td>
          <td>${pct == null ? `<span class="muted">kein Test</span>` : `<span class="hb"><i style="width:${Math.min(100, pct)}%;background:${col}"></i></span>${pct} %${c.last_test?.estimated ? " (geschätzt)" : ""} <span class="muted">${date(c.last_test?.ts)}</span>`}</td>
          <td class="hide-s">${c.ir_mohm ? c.ir_mohm + " mΩ" : "–"}</td><td class="hide-s">${c.cycles}</td>
          <td class="hide-s">${c.capacity_mah} mAh${c.suggest_capacity ? " ⚠" : ""}</td><td>${dueText(c.due)}</td><td>${tag}</td></tr>`;
      }
      h += `</table>`;
      // phone: one compact row per battery instead of the wide table
      h += `<div class="lst"><label class="chk" style="padding:6px 0"><input type="checkbox" data-a="pick-all" ${allPicked ? "checked" : ""}>alle auswählen</label>`;
      for (const c of list) {
        const pct = c.health_pct;
        const col = pct == null ? "" : c.weak ? "var(--amber)" : "var(--petrol)";
        const running = c.code in (this._active || {});
        const tag = running
          ? `<span class="tag t-run">Schacht ${this._active[c.code] + 1}</span>`
          : c.weak
          ? `<span class="tag t-weak">schwach</span>`
          : `<span class="tag t-ok">ok</span>`;
        h += `<div class="ci click" data-a="edit" data-k="${esc(c.code)}">
          <input type="checkbox" data-a="pick" data-k="${esc(c.code)}" aria-label="${esc(c.code)} auswählen" ${this._picked.has(c.code) ? "checked" : ""}>
          <div class="ci-m"><div><b style="font-weight:500">${esc(c.code)}</b> <span class="muted">${esc(c.model_label)}</span></div>
          <div class="muted">${pct == null ? "kein Test" : `<span class="hb"><i style="width:${Math.min(100, pct)}%;background:${col}"></i></span>${pct} %`}</div>
          <div class="ci-d">${dueText(c.due, true)}</div></div>${tag}</div>`;
      }
      h += `</div><p class="muted" style="margin-top:8px">${list.length} von ${this._cells.length} Akkus.</p>`;

    }
    return h + `</div></div>`;
  }

  _seriesRange() {
    const { model, start, count, single } = this._series;
    const first = codeOf(model, start);
    return single ? first : first + " bis " + codeOf(model, Number(start) + Number(count) - 1);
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
    if (!m) return `<p class="muted">Erst unter „Akkutypen“ einen Typ anlegen.</p>`;
    return `<div class="card" style="background:color-mix(in srgb,var(--ink) 4%,transparent)"><h3 style="margin-top:0">${s.single ? "Neuer Akku" : "Neue Serie"}</h3>
      <div class="grid">
        <label class="f">Typ<select data-s="model">${this._models().map((t) => `<option value="${esc(t.key)}" ${s.model === t.key ? "selected" : ""}>${esc(t.label)} (${esc(t.key)})</option>`).join("")}</select></label>
        ${s.single ? "" : `<label class="f">Anzahl<input type="number" min="1" max="99" data-s="count" value="${s.count}"></label>`}
        <label class="f">${s.single ? "Nummer" : "Erste Nummer"}<input type="number" min="1" max="99" data-s="start" value="${s.start}"></label>
        <label class="f">Nennkapazität (mAh)<input type="number" step="10" min="0" data-s="nominal" value="${s.nominal ?? m.mah}"></label>
        <label class="f">Notiz (optional)<input data-s="note" value="${esc(s.note || "")}" placeholder="z. B. gekauft 2023"></label>
      </div>
      <p class="muted">Legt <span id="range">${esc(this._seriesRange())}</span> an. Ströme werden aus der Kapazität berechnet und lassen sich danach je Akku ändern.</p>
      <div class="bar"><button class="b p" data-a="series-save">Anlegen</button><button class="b" data-a="series-cancel">Abbrechen</button></div></div>`;
  }

  /* ------------------------------------------------------------ editor */
  _editor() {
    const e = this._edit;
    const c = e.cell;
    const pv = e.preview || {};
    let h = `<div class="bar"><button class="b" data-a="back">← Zurück</button></div>
      <div class="card"><h2>${esc(c.code)} · ${esc(c.model_label)}</h2>`;
    const why = (c.weak_reasons || []).map((k) => WEAK_TEXT[k]?.(c)).filter(Boolean);
    if (why.length) h += `<div class="msg warn">Schwach: ${esc(why.join("; "))}.</div>`;
    if (c.suggest_capacity && !e.dismissSuggest)
      h += `<div class="msg warn">Der letzte Test ergab ${c.last_test.mah} mAh. Ströme auf ${c.suggest_capacity} mAh anpassen?
        <button class="b" data-a="apply-suggest" style="margin-left:8px">Anpassen</button> <button class="b" data-a="no-suggest">Nein</button></div>`;
    h += `<div class="grid">
      <label class="f">Nennkapazität laut Hersteller (mAh)<input type="number" step="10" min="0" data-e="nominal_mah" value="${e.nominal_mah}"></label>
      <label class="f">Kapazität für die Berechnung (mAh)<input type="number" data-e="capacity_mah" value="${e.capacity_mah}"></label>
      <label class="f">Notiz<input data-e="note" value="${esc(e.note)}"></label>
    </div>`;
    h += `<h3>Werte je Aktion</h3><p class="muted">Leeres Feld: Wert aus der Regel. Eingetragener Wert: bleibt fest, auch wenn sich die Kapazität ändert.</p>`;
    h += `<div id="preview-error" class="msg err" ${e.previewError ? "" : "hidden"}>${esc(e.previewError)}</div>`;
    for (const [act, info] of Object.entries(pv)) {
      h += `<h3>${esc(info.label)}</h3><div class="msg err" data-error="${esc(act)}" ${info.error ? "" : "hidden"}>${esc(info.error)}</div><div class="grid">`;
      for (const [k, label] of Object.entries(FIELD_LABEL)) {
        if (k === "keep_mv" && act !== "storage") continue;
        if (k === "discharge_ma" && act !== "test") continue;
        if (k === "discharge_cut_mv" && act !== "test") continue;
        if (k === "charge_cut_mv" && act === "storage") continue;
        const manual = e.overrides?.[act]?.[k];
        h += `<label class="f">${label}<input type="number" data-o="${act}.${k}" value="${manual ?? ""}" placeholder="${info.rule[k]}">
          <span class="${manual != null && manual !== "" ? "man" : "rule"}">${manual != null && manual !== "" ? "manuell" : "aus Regel: " + info.rule[k]}</span></label>`;
      }
      h += `</div>`;
    }
    h += `<div class="bar" style="margin-top:16px"><button class="b p" data-a="save">Speichern</button>
      <button class="b" data-a="back">Abbrechen</button><span style="flex:1"></span>
      ${e.confirmDelete ? `<span class="muted">Tests und Verlauf gehen dabei verloren.</span><button class="b d" data-a="del-yes">Wirklich löschen</button>` : `<button class="b d" data-a="del">Löschen</button>`}</div></div>`;

    h += `<div class="card"><h2>Verlauf</h2>`;
    const tests = c.tests || [];
    if (tests.length) {
      const nom = c.nominal_mah || 1;
      h += `<h3>Kapazitätstests</h3><svg viewBox="0 0 300 80" style="width:100%;max-width:600px;height:80px" role="img" aria-label="Kapazitätsverlauf">`;
      tests.forEach((t, i) => {
        const x = tests.length === 1 ? 150 : (i / (tests.length - 1)) * 280 + 10;
        const y = 75 - Math.min(1.2, t.mah / nom) * 60;
        h += `<circle cx="${x}" cy="${y}" r="3" style="fill:var(--petrol)"/>`;
      });
      h += `<line x1="0" x2="300" y1="${75 - 60}" y2="${75 - 60}" style="stroke:var(--line)" stroke-dasharray="3 3"/></svg>
        <p class="muted">${tests.map((t) => `${date(t.ts)}: ${t.mah} mAh${t.estimated ? " (geschätzt)" : ""}`).join(" · ")} (gestrichelt: Nennkapazität)</p>`;
    }
    const hist = [...(c.history || [])].reverse();
    if (!hist.length) h += `<p class="muted">Noch keine Ladevorgänge.</p>`;
    else {
      h += `<table class="stack"><tr><th>Datum</th><th>Aktion</th><th>Ergebnis</th><th>Geladen</th><th class="hide-s">Entladen</th><th class="hide-s">IR</th><th class="hide-s">Energie</th></tr>`;
      for (const x of hist)
        h += `<tr><td data-label="Datum">${dt(x.ts)}</td><td data-label="Aktion">${ACTION_DE[x.action] || x.action}</td><td data-label="Ergebnis">${RESULT_DE[x.result] || x.result}${x.error ? " (" + esc(x.error) + ")" : ""}${x.note ? `<div class="muted">${esc(x.note)}</div>` : ""}</td>
          <td data-label="Geladen">${x.charged_mah ?? "–"} mAh</td><td data-label="Entladen">${x.discharged_mah ? x.discharged_mah + " mAh" : "–"}</td><td data-label="Innenwiderstand">${x.ir ? x.ir + " mΩ" : "–"}</td>
          <td data-label="Energie">${x.energy_wh != null ? `${Math.round(x.energy_wh)} Wh${x.energy_shared ? ` <span class="muted" title="Andere Schächte liefen gleichzeitig">(mit anderen)</span>` : ""}` : "–"}</td></tr>`;
      h += `</table>`;
    }
    return h + `</div>`;
  }

  async _openEditor(code) {
    const c = this._cells.find((x) => x.code === code);
    this._edit = {
      cell: c,
      nominal_mah: c.nominal_mah,
      capacity_mah: c.capacity_mah,
      note: c.note || "",
      overrides: JSON.parse(JSON.stringify(c.overrides || {})),
    };
    await this._refreshPreview();
  }
  _cleanOverrides() {
    const out = {};
    for (const [a, f] of Object.entries(this._edit.overrides || {})) {
      const v = {};
      for (const [k, val] of Object.entries(f)) if (val !== "" && val != null) v[k] = Number(val);
      if (Object.keys(v).length) out[a] = v;
    }
    return out;
  }
  async _refreshPreview(full = true) {
    const e = this._edit;
    const request = e.request = Symbol();
    try {
      const preview = await this._ws("cell_preview", {
        model: e.cell.model,
        capacity_mah: Number(e.capacity_mah) || 1,
        overrides: this._cleanOverrides(),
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
      node.textContent = message || "";
      node.hidden = !message;
    };
    updateError(root.querySelector("#preview-error"), e.previewError);
    root.querySelectorAll("[data-error]").forEach(node =>
      updateError(node, e.preview?.[node.dataset.error]?.error));
    root.querySelectorAll("[data-o]").forEach(input => {
      const [action, field] = input.dataset.o.split(".");
      input.placeholder = e.preview?.[action]?.rule?.[field] ?? "";
      const label = input.nextElementSibling;
      label.className = input.value ? "man" : "rule";
      label.textContent = input.value ? "manuell" : "aus Regel: " + input.placeholder;
    });
  }

  /* ------------------------------------------------------------- rules */
  _rulesTab() {
    const r = this._cfg.rules;
    let h = `<div class="card"><h2>Regeln für neue und bestehende Akkus</h2>
      <p class="muted">Ströme in C beziehen sich auf die Kapazität des einzelnen Akkus. Werte, die du bei einem Akku von Hand eingetragen hast, bleiben davon unberührt.</p>`;
    const field = (k, l) => `<label class="f">${esc(l)}<input type="number" step="any" data-r="${k}" value="${r[k]}"></label>`;
    // one fold per switched-on chemistry; with only one it starts open
    const on = (this._cfg.chemistries || []).filter((c) => this._chemOn(c.key));
    if (!this._openChem) this._openChem = new Set(on.length === 1 ? [on[0].key] : []);
    const v = (mv) => `${(mv / 1000).toFixed(2).replace(".", ",")} V`;
    const c3 = (k) => (r[k] == null ? "–" : String(r[k]).replace(".", ","));
    for (const c of on) {
      const k = c.key;
      const brief = `${c3(`${k}_charge_c`)} / ${c3(`${k}_fast_c`)} / ${c3(`${k}_turbo_c`)} C · Test bis ${v(r[`${k}_discharge_cut_mv`])}`;
      h += `<details class="fold" data-fold="${esc(k)}" ${this._openChem.has(k) ? "open" : ""}><summary><b>${esc(c.label)}</b><span class="muted">${esc(brief)}</span></summary><div class="grid">`;
      for (const f of c.fields) h += field(f.key, f.label);
      h += field(c.weak_key, "Schwach unter (% der Nennkapazität)");
      h += `</div></details>`;
    }
    // hidden chemistries keep their values when saving
    for (const c of (this._cfg.chemistries || []).filter((x) => !this._chemOn(x.key)))
      for (const f of [...c.fields.map((x) => x.key), c.weak_key]) h += `<input type="hidden" data-r="${f}" value="${r[f]}">`;
    for (const [title, fields] of RULE_LABELS) {
      h += `<h3>${title}</h3><div class="grid">`;
      for (const [k, l] of fields)
        h += `<label class="f">${l}<input type="number" step="any" data-r="${k}" value="${r[k]}"></label>`;
      h += `</div>`;
    }
    return h + `<div class="bar" style="margin-top:16px"><button class="b p" data-a="rules-save">Speichern</button></div></div>`;
  }

  /* --------------------------------------------------------- reminders */
  _remTab() {
    if (!this._rem.length) return `<div class="card"><p class="muted">Keine offenen Erinnerungen.</p></div>`;
    return `<div class="card"><h2>Akkupflege</h2>${this._rem
      .map(
        (r) => `<div class="rem">${esc(r.text)} ${r.cell ? `<button class="b" style="margin-left:8px" data-a="edit" data-k="${esc(r.cell)}">Öffnen</button>` : ""}</div>`
      )
      .join("")}</div>`;
  }

  /* ---------------------------------------------------------- settings */
  _settingsTab() {
    const s = this._cfg.settings;
    const svc = (this._svc || []).filter((x) => x !== "send_message" && x !== "notify");
    // saved targets whose service is missing right now (app logged out) stay
    // listed and selected, so saving does not drop them silently
    const boxes = (key) => {
      const missing = s[key].filter((x) => !svc.includes(x));
      const all = [...svc, ...missing];
      if (!all.length) return `<p class="muted">Keine Benachrichtigungsdienste gefunden. Ist die HA-App auf den Handys angemeldet?</p>`;
      return all
        .map((x) => `<label class="chk"><input type="checkbox" data-set="${key}" value="${esc(x)}" ${s[key].includes(x) ? "checked" : ""}>notify.${esc(x)}${missing.includes(x) ? ` <span class="muted">(gerade nicht verfügbar)</span>` : ""}</label>`)
        .join("");
    };
    const beep = this._beepState();
    const pages = Object.values(this._hass.panels || {})
      .filter((x) => x.component_name === "lovelace" || x.url_path === "mc3000")
      .map((x) => [`/${x.url_path}`, x.title || (x.url_path === "lovelace" ? "Übersicht" : x.url_path)]);
    const chemBoxes = (this._cfg.chemistries || [])
      .map((c) => `<label class="chk"><input type="checkbox" data-chem="${esc(c.key)}" ${this._chemOn(c.key) ? "checked" : ""}>${esc(c.label)}</label>`)
      .join("");
    return `<div class="card"><h2>Akkuchemien</h2>
      <p class="muted">Nur eingeschaltete Chemien erscheinen unter „Profile &amp; Regeln“, in der Programmwahl und beim Anlegen von Akkus und Akkutypen. Vorhandene Akkus einer abgeschalteten Chemie bleiben in der Akkuliste, lassen sich aber nicht starten.</p>
      ${chemBoxes}
      <div class="bar" style="margin-top:16px"><button class="b p" data-a="settings-save">Speichern</button></div></div>
      <div class="card"><h2>Benachrichtigungen</h2>
      <h3>„Akku fertig“ und Fehler</h3>${boxes("notify_targets")}
      <h3>Erinnerungen zur Akkupflege</h3>${boxes("reminder_targets")}
      <h3>Antippen öffnet</h3>
      <label class="f">Dashboard oder Seite, z. B. /mc3000 oder /dashboard-akkus/laden
        <input data-u="notify_url" list="mc-pages" value="${esc(s.notify_url || "/mc3000")}"></label>
      <datalist id="mc-pages">${pages.map(([u, t]) => `<option value="${esc(u)}">${esc(t)}</option>`).join("")}</datalist>
      <h3>Erinnerungen</h3><div class="grid">
        <label class="f">Li-Ion nicht geladen seit (Tagen)<input type="number" data-n="li_idle_days" value="${s.li_idle_days}"></label>
        <label class="f">Kapazitätstest fällig nach (Tagen)<input type="number" data-n="test_due_days" value="${s.test_due_days}"></label>
        <label class="f">NiMH: Test nach (Ladungen)<input type="number" data-n="ni_refresh_after" value="${s.ni_refresh_after}"></label>
      </div>
      <div class="bar" style="margin-top:16px"><button class="b p" data-a="settings-save">Speichern</button></div></div>
      <div class="card"><h2>Ladegerät</h2>
      <p>Signaltöne: <b style="font-weight:500">${beep == null ? "unbekannt" : beep ? "an" : "aus"}</b>
      <button class="b" style="margin-left:8px" data-a="beep" data-on="${beep ? "0" : "1"}">${beep ? "Ausschalten" : "Einschalten"}</button></p>
      <p class="muted">Den Schalter gibt es auch als Entität, z. B. für eine Automation, die nachts stumm schaltet.</p></div>
      <div class="card"><h2>Smarte Steckdose</h2>
      <p class="muted">Hängt das Ladegerät an einer schaltbaren Steckdose, kannst du es in der Karte ein- und ausschalten. Leistung und Energie erscheinen in der Karte, der Verbrauch je Ladung im Verlauf des Akkus.</p>
      <div id="plugform"></div>
      <label class="chk" style="margin-top:12px"><input type="checkbox" data-b="plug_auto_off" ${s.plug_auto_off ? "checked" : ""}>Ausschalten, wenn alle Schächte fertig sind (auch nach einem Fehler) und ihre Daten gespeichert sind</label>
      <div class="grid"><label class="f">Wartezeit (Minuten)<input type="number" data-n="plug_off_delay_min" value="${s.plug_off_delay_min ?? 2}"></label></div>
      <p class="muted">Läuft noch ein Schacht oder schlägt das Speichern fehl, bleibt das Ladegerät an. Bei einem Fehler oder Verbindungsabbruch bietet die Nachricht in der HA-App „Ladegerät ausschalten“ an. Fehler bleiben in der Karte stehen, bis du sie bestätigst. Den Button gibt es nur bei Diensten der HA-App (notify.mobile_app_…), nicht bei Gruppen.</p>
      <div class="bar" style="margin-top:16px"><button class="b p" data-a="settings-save">Speichern</button></div></div>
      <div class="card"><h2>Messdaten</h2>
      <p class="muted">Gespeichert werden je Akku die Verläufe der letzten zwei Kapazitätstests und Ladungen, je höchstens 150 Messpunkte. Daraus soll die Prognose für NiMH genauer werden.</p>
      <button class="b" data-a="curves-export">Messdaten herunterladen (JSON)</button></div>
      <div class="card"><h2>Dashboard-Karte</h2>
      <p class="muted">Im Dashboard „Karte hinzufügen“ und „SkyRC MC3000“ wählen. Titel und „Zurück zur Übersicht nach“ stellst du im Karteneditor ein, z. B. 15 Sekunden für das Küchen-Display. In YAML:</p>
      <pre style="background:color-mix(in srgb,var(--ink) 6%,transparent);padding:10px;border-radius:6px;overflow:auto">type: custom:mc3000-card
title: Ladegerät
reset_after: 15   # nur auf dem TouchKio</pre></div>`;
  }
  _beepState() {
    const ent = Object.values(this._hass.states).find((s) => s.entity_id.startsWith("switch.") && s.attributes?.friendly_name && s.entity_id.includes("mc3000"));
    if (!ent || ent.state === "unavailable") return null;
    return ent.state === "on";
  }

  /* ------------------------------------------------------------ events */
  _input(e) {
    const t = e.target;
    if (t.dataset.f) {
      if (e.type === "change" && t.type === "text") return;
      this._bulkConfirm = false;
      this._filter[t.dataset.f] = t.type === "checkbox" ? t.checked : t.value;
      // Keep the search field and any open form attached while filtering.
      const template = document.createElement("template");
      template.innerHTML = this._cellsTab();
      this.shadowRoot.querySelector("#results").replaceWith(template.content.querySelector("#results"));
    } else if (t.dataset.t && e.type === "change") {
      const [i, k] = t.dataset.t.split(".");
      this._types[Number(i)][k] = t.value;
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
    } else if (t.dataset.e && e.type === "change") {
      this._edit[t.dataset.e] = t.type === "checkbox" ? t.checked : t.value;
      if (t.dataset.e === "capacity_mah") this._refreshPreview(false);
    } else if (t.dataset.o && e.type === "change") {
      const [a, k] = t.dataset.o.split(".");
      this._edit.overrides[a] = this._edit.overrides[a] || {};
      this._edit.overrides[a][k] = t.value;
      this._refreshPreview(false);
    }
  }

  async _click(e) {
    const el = e.target.closest("[data-a]");
    if (!el) return;
    const a = el.dataset.a;
    const save = a === "save" || a === "no-suggest" || a.endsWith("-save");
    if (this._saving) return;
    if (save) {
      this._saving = true;
      el.disabled = true;
    }
    try {
      switch (a) {
        case "menu":
          this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
          return;
        case "tab":
          this._bulkConfirm = false;
          this._tab = el.dataset.k;
          this._edit = null;
          this._types = null;
          return this._render();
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
          return this._flash("ok", res.codes.length === 1 ? `Angelegt: ${res.codes[0]}.` : `Angelegt: ${res.codes[0]} bis ${res.codes[res.codes.length - 1]}.`);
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
          return this._flash("ok", `Gelöscht: ${res.deleted.join(", ")}`);
        }
        case "edit":
          return this._openEditor(el.dataset.k);
        case "back":
          this._edit = null;
          return this._render();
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
          await this._ws("cell_save", {
            code: ed.cell.code,
            nominal_mah: Number(ed.nominal_mah),
            capacity_mah: Number(ed.capacity_mah),
            note: ed.note,
            overrides: this._cleanOverrides(),
          });
          const code = ed.cell.code;
          await this._load();
          await this._openEditor(code);
          return this._flash("ok", `${code} gespeichert.`);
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
          return this._flash("ok", `${code} gelöscht.`);
        }
        case "type-add":
          {
            const groups = this._cfg.chem_groups || {};
            const chem = Object.keys(this._cfg.chem_labels || {}).find((k) => this._chemOn(groups[k])) || "eneloop";
            this._types.push({ key: "", label: "", chem, mah: 2000, used: 0 });
          }
          return this._render();
        case "type-del":
          this._types.splice(Number(el.dataset.i), 1);
          return this._render();
        case "types-reset":
          this._types = null;
          return this._render();
        case "types-save": {
          const num = (v) => (v === "" || v == null ? null : Number(v));
          const types = this._types.map(({ used, ...t }) => ({ ...t, mah: Number(t.mah), max_ma: num(t.max_ma), test_cut_mv: num(t.test_cut_mv) }));
          await this._ws("types_save", { types });
          this._types = null;
          await this._load();
          return this._flash("ok", "Akkutypen gespeichert.");
        }
        case "rules-save": {
          const rules = {};
          this.shadowRoot.querySelectorAll("[data-r]").forEach((i) => i.value.trim() !== "" && (rules[i.dataset.r] = Number(i.value)));
          await this._ws("config_save", { rules });
          await this._load();
          return this._flash("ok", "Regeln gespeichert.");
        }
        case "settings-save": {
          const settings = { notify_targets: [], reminder_targets: [] };
          this.shadowRoot.querySelectorAll("[data-set]").forEach((i) => i.checked && settings[i.dataset.set].push(i.value));
          this.shadowRoot.querySelectorAll("[data-n]").forEach((i) => i.value.trim() !== "" && (settings[i.dataset.n] = Number(i.value)));
          this.shadowRoot.querySelectorAll("[data-u]").forEach((i) => (settings[i.dataset.u] = i.value.trim()));
          this.shadowRoot.querySelectorAll("[data-b]").forEach((i) => (settings[i.dataset.b] = i.checked));
          for (const k of ["plug_switch", "plug_power", "plug_energy"]) settings[k] = this._plugDraft?.[k] || "";
          const chemBoxes = [...this.shadowRoot.querySelectorAll("[data-chem]")];
          if (chemBoxes.length) settings.chemistries = chemBoxes.filter((i) => i.checked).map((i) => i.dataset.chem);
          await this._ws("config_save", { settings });
          this._plugDraft = null;
          this._openChem = null; // chemistries may have changed
          this._plugBox = null; // rebuilt from the saved settings
          this._plugNote = "";
          await this._load();
          return this._flash("ok", "Einstellungen gespeichert.");
        }
        case "beep":
          await this._ws("beep", { on: el.dataset.on === "1" });
          return this._flash("ok", "Signaltöne geändert.");
      }
    } catch (err) {
      this._bulkConfirm = false;
      if (this._edit) this._edit.confirmDelete = false;
      if (a === "bulk-del-yes" || a === "del-yes") this._render();
      this._flash("err", err.message || String(err));
    } finally {
      if (save) {
        this._saving = false;
        el.disabled = false;
      }
    }
  }
}

if (!customElements.get("mc3000-panel")) customElements.define("mc3000-panel", MC3000Panel);
})();
