/* SkyRC MC3000 dashboard card. No external dependencies. */
(() => {
const DOMAIN = "skyrc_mc3000";
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const volt = (mv) => (mv == null ? "–" : (mv / 1000).toFixed(2).replace(".", ",") + " V");
// "18:40" today, "Fr 07:15" on another day
const clock = (ts) => {
  const d = new Date(ts * 1000);
  const t = d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  return d.toDateString() === new Date().toDateString() ? t : `${d.toLocaleDateString("de-DE", { weekday: "short" }).replace(".", "")} ${t}`;
};
const dur = (s) => (s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min` : `${Math.floor(s / 60)} min`);
const PHASE_COLOR = { 1: "#6ccfdc", 2: "#f5a623", 3: "#a9bfcc", 4: "#6ccfdc" };
// One small chart. rows: [t_s, mV, mA, mAh, status]; col picks the value.
// Lines break at phase changes so charge and discharge don't get joined.
function chart(rows, col, label, fmt, color, ref) {
  const W = 300, H = 64, pad = 4;
  const t0 = rows[0][0], t1 = Math.max(t0 + 1, rows[rows.length - 1][0]);
  const vals = rows.map((r) => r[col]).filter((v) => v != null);
  if (!vals.length) return "";
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (col !== 1) lo = 0;
  if (ref) hi = Math.max(hi, ref);
  if (hi - lo < 1) hi = lo + 1;
  const x = (t) => ((t - t0) / (t1 - t0)) * W;
  const y = (v) => H - pad - ((v - lo) / (hi - lo)) * (H - 2 * pad);
  let segs = [], cur = null;
  for (const r of rows) {
    if (r[col] == null) continue;
    if (!cur || cur.st !== r[4]) {
      cur = { st: r[4], pts: [] };
      segs.push(cur);
    }
    cur.pts.push(`${x(r[0]).toFixed(1)},${y(r[col]).toFixed(1)}`);
  }
  let svg = "";
  if (ref) svg += `<line x1="0" x2="${W}" y1="${y(ref)}" y2="${y(ref)}" stroke="var(--muted)" stroke-dasharray="4 4" stroke-width="1"/>`;
  for (const sg of segs)
    svg += `<polyline points="${sg.pts.join(" ")}" fill="none" stroke="${color || PHASE_COLOR[sg.st] || "#6ccfdc"}" stroke-width="2" vector-effect="non-scaling-stroke"/>`;
  const last = vals[vals.length - 1];
  return `<div class="chh"><span class="m">${label} <span style="font-size:11px">(${fmt(lo)} bis ${fmt(hi)})</span></span><b>${fmt(last)}</b></div>
    <svg class="ch" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${label}">${svg}</svg>`;
}
const SLOT_COLOR = ["#29a8e8", "#f5a623", "#7fd18b", "#d98ce0"];
// All active slots in one chart, on a shared clock. Discharge is dashed,
// the selected slot is drawn thicker and gives the value in the header.
function multiChart(series, col, label, fmt, focus, withCap) {
  const W = 300, H = 64, pad = 4;
  let t0 = Infinity, t1 = -Infinity, lo = Infinity, hi = -Infinity;
  for (const x of series)
    for (const r of x.rows) {
      t0 = Math.min(t0, r[0]); t1 = Math.max(t1, r[0]);
      if (r[col] != null) { lo = Math.min(lo, r[col]); hi = Math.max(hi, r[col]); }
    }
  if (lo === Infinity) return "";
  if (col !== 1) lo = 0;
  const fs = series.find((x) => x.slot === focus);
  if (withCap) for (const x of series) if (x.cap) hi = Math.max(hi, x.cap);
  if (hi - lo < 1) hi = lo + 1;
  if (t1 - t0 < 1) t1 = t0 + 1;
  const X = (t) => ((t - t0) / (t1 - t0)) * W;
  const Y = (v) => H - pad - ((v - lo) / (hi - lo)) * (H - 2 * pad);
  let svg = "";
  const ordered = [...series].sort((a, b) => (a.slot === focus) - (b.slot === focus));
  for (const x of ordered) {
    const color = SLOT_COLOR[x.slot];
    const w = x.slot === focus ? 2.5 : 1.5;
    if (withCap && x.cap)
      svg += `<line x1="0" x2="${W}" y1="${Y(x.cap)}" y2="${Y(x.cap)}" stroke="${color}" stroke-opacity=".5" stroke-dasharray="2 4" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
    let seg = null;
    const segs = [];
    for (const r of x.rows) {
      if (r[col] == null) continue;
      if (!seg || seg.st !== r[4]) segs.push((seg = { st: r[4], pts: [] }));
      seg.pts.push(`${X(r[0]).toFixed(1)},${Y(r[col]).toFixed(1)}`);
    }
    for (const sg of segs)
      svg += `<polyline points="${sg.pts.join(" ")}" fill="none" stroke="${color}" stroke-width="${w}" ${sg.st === 2 ? 'stroke-dasharray="6 3"' : ""} vector-effect="non-scaling-stroke"/>`;
  }
  const last = fs ? fs.rows.filter((r) => r[col] != null).pop()?.[col] : null;
  return `<div class="chh"><span class="m">${label} <span style="font-size:11px">(${fmt(lo)} bis ${fmt(hi)})</span></span><b>${last != null ? `Schacht ${focus + 1}: ${fmt(last)}` : ""}</b></div>
    <svg class="ch" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${label}, alle aktiven Schächte">${svg}</svg>`;
}
const amp = (ma) => (ma == null ? "–" : (ma / 1000).toFixed(2).replace(".", ",") + " A");
// family colours from the BeGiBue brand (dark theme); always shown with a label
const FAMILY_COLOR = { ni: "#6cc4f5", li: "#f5a623" };
const CHEM_FAMILY = { 0: "li", 2: "li", 3: "ni", 4: "ni", 6: "ni" };
const codeOf = (pre, dig) => (pre && dig ? `${pre}${/\d$/.test(pre) ? "-" : ""}${dig.padStart(2, "0")}` : "");
const STATUS_DE = { standby: "Bereit", charging: "Lädt", discharging: "Entlädt", resting: "Pause", done: "Fertig" };

const CSS = `
:host{display:block;--surface:#0e1c27;--raised:#162b3a;--ink:#eaf3ee;--muted:#a9bfcc;--line:#5b7a8c;--petrol:#2a9fb0;--on-petrol:#0e1c27;--petrol-text:#6ccfdc;--water:#29a8e8;--amber:#f5a623;--alarm:#ff9e94}
.dev{background:var(--surface);color:var(--ink);border-radius:12px;padding:16px;font-size:14px;line-height:1.35;position:relative;overflow:hidden;font-family:Roboto,"Segoe UI",system-ui,-apple-system,Arial,sans-serif}
.top{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.ttl{font-weight:500;font-size:15px}.m{color:var(--muted);font-size:12px}
.slots{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.s{border:1.5px solid var(--line);border-radius:12px;padding:8px 5px;text-align:center;cursor:pointer;min-height:118px;display:flex;flex-direction:column;gap:2px;background:var(--surface)}
.s.done{border-color:var(--ink);background:var(--raised)}
.s.err{border-color:var(--alarm)}
.s .v{font-size:19px;font-weight:500}
.s .st{font-size:12px}.s .c{font-size:11px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar{height:5px;border-radius:999px;background:var(--raised);margin:4px 2px 2px}.bar i{display:block;height:5px;border-radius:999px;background:var(--petrol)}
.h{font-size:12px;color:var(--muted);margin:14px 0 6px}
.g{display:grid;gap:6px}
.k{background:var(--raised);border:1px solid var(--line);color:var(--ink);border-radius:12px;padding:0 4px;min-height:46px;font-size:15px;cursor:pointer;font-family:inherit}
.k:active{border-color:var(--petrol)}
.k.on{border:2px solid var(--petrol);color:var(--petrol-text)}
.k.off{opacity:.35;cursor:default}
.k.tile{text-align:left;padding:10px 12px}
.k .sub{display:block;font-size:12px;color:var(--muted);margin-top:2px}
.btn{background:var(--petrol);color:var(--on-petrol);border:none;border-radius:12px;min-height:48px;font-size:15px;cursor:pointer;width:100%;font-family:inherit;font-weight:500}
.btn.ghost{background:transparent;color:var(--ink);border:1px solid var(--line);font-weight:400}
.btn[disabled]{opacity:.4;cursor:default}
.disp{border:1px solid var(--line);border-radius:12px;padding:8px;text-align:center;background:var(--raised)}
.disp .code{font-size:28px;font-weight:500;letter-spacing:1px;min-height:36px}
.warn{color:var(--amber);font-size:13px}.bad{color:var(--alarm);font-size:13px}.ok{color:var(--petrol-text)}
.ban{display:flex;gap:8px;align-items:flex-start;border-radius:12px;padding:8px 10px;margin-bottom:8px;font-size:13px;background:var(--raised);border:1px solid var(--line)}
.ban.error{border-color:var(--alarm);color:var(--alarm)}
.ban button{margin-left:auto;background:none;border:none;color:inherit;font-size:18px;cursor:pointer;line-height:1}
.ov{margin-top:12px;border-top:1px solid var(--line);padding-top:10px}
.row{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--raised);font-size:14px}
.pl{border-top:1px solid var(--line);padding:8px 0}
svg{display:block;width:100%;height:120px}
svg.ch{height:64px}
.chh{display:flex;justify-content:space-between;align-items:baseline;font-size:12px;margin-top:8px}
.chh b{font-weight:500;font-size:13px}
.leg{display:flex;gap:12px;font-size:12px;margin-top:6px}
.leg i{display:inline-block;width:10px;height:3px;border-radius:2px;vertical-align:middle;margin-right:4px}
.cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px;align-items:start}
.cols .ov{margin-top:0;border-top:none;padding-top:0;border-left:1px solid var(--line);padding-left:20px}
.wide .s{min-height:150px;padding:10px 8px}
.wide .s .v{font-size:22px}
.wide .s .c{font-size:12px}
.s.focus{outline:2px solid var(--petrol-text);outline-offset:2px}
.wide svg.ch{height:90px}
.offline{border:1px dashed var(--line);border-radius:12px;padding:10px;margin-bottom:10px;font-size:13px;color:var(--muted)}
`;

class MC3000Card extends HTMLElement {
  setConfig(config) {
    this._config = { reset_after: 0, title: "Ladegerät", ...config };
    this._view = { name: "home" };
    this._sel = null;
  }
  static getStubConfig() {
    return { title: "Ladegerät" };
  }
  getCardSize() {
    return 9;
  }
  set hass(hass) {
    this._hass = hass;
    if (!this._sub && hass) this._subscribe();
  }
  connectedCallback() {
    if (this._hass && !this._sub) this._subscribe();
    // wide layout (panel tab on big screens): slots and controls left,
    // details of one slot with charts right
    if (!this._ro && window.ResizeObserver) {
      this._ro = new ResizeObserver((es) => {
        const wide = es[0].contentRect.width >= 760;
        if (wide === !!this._wide) return;
        this._wide = wide;
        if (wide && this._view.name === "detail") {
          this._focus(this._view.slot);
          this._go({ name: "home" });
        } else this._render();
      });
      this._ro.observe(this);
    }
  }
  disconnectedCallback() {
    if (this._sub) {
      this._sub.then((u) => u && u()).catch(() => {});
      this._sub = null;
    }
    clearTimeout(this._timer);
    clearTimeout(this._view?.refresh);
    clearTimeout(this._fv?.refresh);
    this._fv = null;
    this._ro?.disconnect();
    this._ro = null;
  }
  _subscribe() {
    const msg = { type: `${DOMAIN}/subscribe` };
    if (this._config?.entry_id) msg.entry_id = this._config.entry_id;
    this._sub = this._hass.connection
      .subscribeMessage((s) => {
        this._state = s;
        this._render();
      }, msg)
      .catch((e) => {
        this._error = e.message || "Integration nicht gefunden";
        this._sub = null;
        this._render();
      });
  }
  _ws(type, extra = {}) {
    const msg = { type: `${DOMAIN}/${type}`, ...extra };
    if (this._config?.entry_id) msg.entry_id = this._config.entry_id;
    return this._hass.callWS(msg);
  }

  /* ----------------------------------------------------------- helpers */
  _slots() {
    return this._state?.slots || [];
  }
  _startable(s) {
    const st = s.status;
    return !!(st && st.occupied && !st.is_working && !s.session);
  }
  _model(key) {
    return (this._state?.models || []).find((m) => m.key === key);
  }
  _famOf(s) {
    if (s.session?.model) return this._model(s.session.model)?.family;
    return s.status && s.status.is_working ? CHEM_FAMILY[s.status.chem] : null;
  }
  _go(view) {
    clearTimeout(this._view?.refresh);
    this._view = view;
    this._kick();
    this._render();
  }
  _kick() {
    clearTimeout(this._timer);
    const sec = Number(this._config.reset_after) || 0;
    if (sec > 0 && this._view.name !== "home") {
      this._timer = setTimeout(() => {
        clearTimeout(this._view?.refresh);
        this._view = { name: "home" };
        this._sel = null;
        this._render();
      }, sec * 1000);
    }
  }

  // Load the curve for one slot and keep it fresh while it is shown.
  _loadCurve(dv, shown) {
    // Own samples of all slots come from HA memory (cheap); the charger's
    // voltage curve goes over Bluetooth, so only fetch it as a fallback.
    const load = async () => {
      try {
        dv.logs = (await this._ws("logs")).slots || {};
      } catch (err) {
        dv.logs = dv.logs || {};
      }
      const own = dv.logs[dv.slot];
      if (own && own.log?.length >= 2) dv.curve = { ...own, points_mv: [] };
      else if (dv.curve === undefined || dv.curve?.log?.length) {
        try {
          dv.curve = { log: [], ...(await this._ws("curve", { slot: dv.slot })) };
        } catch (err) {
          dv.curve = null;
        }
      }
      if (!shown() || !this.isConnected) return;
      this._render();
      dv.refresh = setTimeout(load, 30000);
    };
    load();
  }
  _focus(slot, render = true) {
    if (this._fv?.slot === slot) return;
    clearTimeout(this._fv?.refresh);
    const fv = { slot, curve: undefined };
    this._fv = fv;
    this._loadCurve(fv, () => this._fv === fv && this._wide);
    if (render) this._render();
  }

  /* ----------------------------------------------------------- render */
  _render() {
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (e) => this._click(e));
    }
    const st = this._state;
    let body = "";
    if (this._error) body = `<div class="offline">${esc(this._error)}</div>`;
    else if (!st) body = `<div class="m">Verbinde …</div>`;
    else body = this._main(st);
    this.shadowRoot.innerHTML = `<style>${CSS}</style><div class="dev ${this._wide ? "wide" : ""}">${body}</div>`;
  }

  _main(st) {
    const v = this._view;
    let html = `<div class="top"><span class="ttl">${esc(this._config.title)}</span><span class="m">${
      st.connected ? "verbunden" : "nicht verbunden"
    }${st.beep === false ? " · Töne aus" : ""}</span></div>`;
    if (!st.connected)
      html += `<div class="offline">Lader nicht erreichbar. Ist er eingeschaltet und in Reichweite des Bluetooth-Proxys?</div>`;
    for (const b of st.banners || [])
      html += `<div class="ban ${b.kind === "error" ? "error" : ""}"><span>${esc(b.text)}</span><button data-a="ban" data-id="${b.id}" aria-label="Schließen">×</button></div>`;
    if (this._wide) {
      if (!this._fv) {
        const run = this._slots().find((s) => s.status?.is_working || s.session);
        this._focus(run ? run.slot : 0, false);
      }
      let left = this._slotRow();
      if (v.name === "home" || v.name === "detail") left += this._home();
      else if (v.name === "pad") left += this._pad();
      else if (v.name === "types") left += this._types();
      else if (v.name === "actions") left += this._actions();
      else if (v.name === "confirm") left += this._confirm();
      else if (v.name === "msg") left += this._msg();
      return html + `<div class="cols"><div>${left}</div>${this._detail(this._fv)}</div>`;
    }
    html += this._slotRow();
    if (v.name === "home") html += this._home();
    else if (v.name === "pad") html += this._pad();
    else if (v.name === "types") html += this._types();
    else if (v.name === "actions") html += this._actions();
    else if (v.name === "confirm") html += this._confirm();
    else if (v.name === "msg") html += this._msg();
    if (v.name === "detail") html += this._detail(v);
    return html;
  }

  _slotRow() {
    let h = `<div class="slots">`;
    for (const s of this._slots()) {
      const st = s.status;
      const fam = this._famOf(s);
      const done = st && st.status_text === "done" && st.occupied;
      const err = st && st.is_error;
      let label = "Leer",
        cls = "",
        sub = "&nbsp;",
        pct = 0;
      if (st && st.occupied) label = STATUS_DE[st.status_text] || st.error_text || "Fehler";
      if (st && st.stale) label = "Bereit";
      if (done) {
        label = "Fertig – entnehmen";
        cls = "done";
      }
      if (err) cls = "err";
      if (s.session) {
        sub = esc(s.session.cell || "ohne Nr.");
        const nom = s.session.nominal_mah;
        if (nom && st) pct = Math.min(100, Math.round((100 * st.capacity_mah) / nom));
      } else if (done && st) {
        sub = `${st.capacity_mah} mAh`;
        pct = 100;
      }
      const fin = s.session?.finish;
      const rest = fin ? `${fin.kind === "spätestens" ? "bis" : "ca."} ${clock(fin.ts)}` : "";
      const border = !done && !err && fam ? `style="border-color:${FAMILY_COLOR[fam]}"` : "";
      const focus = this._wide && this._fv?.slot === s.slot ? "focus" : "";
      let more = "";
      if (this._wide && st && (st.is_working || done)) {
        const t = st.time_s || 0;
        more = `<span class="c">${amp(st.current_ma)} · ${st.temp_c} °C</span>
          <span class="c">${st.ir_mohm ? st.ir_mohm + " mΩ · " : ""}${Math.floor(t / 3600)}:${String(Math.floor((t % 3600) / 60)).padStart(2, "0")} h</span>`;
        if (s.session) more = `<span class="c">${esc(s.session.action_label)}</span>` + more;
      }
      h += `<div class="s ${cls} ${focus}" ${border} data-a="detail" data-slot="${s.slot}">
        <span class="m" ${this._wide && this._fv && this._overlaySlots(this._fv).includes(s.slot) ? `style="color:${SLOT_COLOR[s.slot]};font-weight:500"` : ""}>${s.slot + 1}</span>
        <span class="v">${st && st.occupied && !st.stale ? volt(st.voltage_mv) : "–"}</span>
        <span class="st ${err ? "bad" : ""}">${esc(label)}</span>
        <div class="bar"><i style="width:${pct}%"></i></div>
        <span class="c">${sub}</span>
        <span class="c">${st && st.occupied && s.session ? st.capacity_mah + " mAh" : ""}</span>
        <span class="c">${rest}</span>${more}
      </div>`;
    }
    return h + `</div>`;
  }

  _defaultSel() {
    // a finished battery should be taken out, so "Alle" skips it
    return this._slots()
      .filter((s) => this._startable(s) && s.status.status_text !== "done")
      .map((s) => s.slot);
  }

  _home() {
    const startable = this._slots().filter((s) => this._startable(s)).map((s) => s.slot);
    if (this._sel == null) this._sel = this._defaultSel();
    this._sel = this._sel.filter((x) => startable.includes(x));
    const def = this._defaultSel();
    const allOn = def.length > 0 && this._sel.length === def.length && def.every((x) => this._sel.includes(x));
    let h = `<p class="h">Für</p><div class="g" style="grid-template-columns:repeat(5,1fr)">`;
    h += `<button class="k ${allOn ? "on" : ""} ${startable.length ? "" : "off"}" data-a="selall">Alle</button>`;
    for (const s of this._slots()) {
      const ok = startable.includes(s.slot);
      h += `<button class="k ${this._sel.includes(s.slot) ? "on" : ""} ${ok ? "" : "off"}" data-a="sel" data-slot="${s.slot}">${s.slot + 1}</button>`;
    }
    h += `</div>`;
    if (!startable.length) h += `<p class="m" style="margin-top:6px">Kein freier Schacht mit Akku.</p>`;
    const dis = this._sel.length && this._state.connected ? "" : "disabled";
    h += `<div class="g" style="margin-top:14px"><button class="btn" data-a="pad" ${dis}>Akkunummern eingeben</button>
          <button class="btn ghost" data-a="types" ${dis}>Ohne Nummer laden</button></div>`;
    return h;
  }

  _pad() {
    const v = this._view;
    const slot = v.queue[v.i];
    const st = this._slots()[slot]?.status;
    const code = (v.pre || "") + (/\d$/.test(v.pre || "") && v.dig ? "-" : "") + (v.dig || "");
    const cell = this._state.cells?.[codeOf(v.pre, v.dig)];
    let info = v.err ? `<span class="bad">${esc(v.err)}</span>` : "&nbsp;";
    if (!v.err && cell) {
      const m = this._model(cell.model);
      info = esc(m?.label || cell.model);
      if (cell.weak) info += ` · <span class="warn">schwach</span>`;
    }
    const prefixes = (this._state.models || []).filter((m) => m.numbered);
    let h = `<p class="h">Schacht ${slot + 1}${st && !st.stale ? " (" + volt(st.voltage_mv) + ")" : ""} · Akku ${v.i + 1} von ${v.queue.length}</p>
      <div class="disp"><div class="code">${esc(code) || "–"}</div><div class="m">${info}</div></div>
      <div class="g" style="grid-template-columns:repeat(auto-fill,minmax(${prefixes.some((m) => m.key.length > 4) ? 96 : 52}px,1fr));margin-top:8px">`;
    for (const m of prefixes)
      h += `<button class="k ${m.key === v.pre ? "on" : ""}" style="font-size:13px;border-color:${
        m.key === v.pre ? "" : FAMILY_COLOR[m.family]
      }" data-a="pre" data-k="${m.key}">${m.key}</button>`;
    h += `</div><div class="g" style="grid-template-columns:repeat(5,1fr);margin-top:6px">`;
    for (const d of [1, 2, 3, 4, 5, 6, 7, 8, 9, 0]) h += `<button class="k" data-a="dig" data-d="${d}">${d}</button>`;
    h += `</div><div class="g" style="grid-template-columns:1fr 2fr;margin-top:6px">
      <button class="k" data-a="del" aria-label="Löschen">⌫</button>
      <button class="btn" data-a="padok">${v.i < v.queue.length - 1 ? "Weiter" : "Fertig"}</button></div>
      <div class="g" style="grid-template-columns:1fr 1fr;margin-top:6px">
      <button class="btn ghost" data-a="padnone">Ohne Nr.</button>
      <button class="btn ghost" data-a="home">Abbrechen</button></div>`;
    return h;
  }

  _types() {
    let h = `<p class="h">Akkutyp für Schacht ${this._view.slots.map((s) => s + 1).join(", ")}</p><div class="g" style="grid-template-columns:1fr 1fr">`;
    for (const m of this._state.models || [])
      h += `<button class="k tile" style="border-color:${FAMILY_COLOR[m.family]}" data-a="type" data-k="${m.key}">${esc(m.label)}</button>`;
    return h + `</div><button class="btn ghost" style="margin-top:10px" data-a="home">Abbrechen</button>`;
  }

  _actions() {
    const reqs = this._view.requests;
    const keys = reqs.map((r) => (r.cell ? this._state.cells?.[r.cell]?.model : r.model)).filter(Boolean);
    const models = [...new Set(keys)].map((k) => this._model(k)).filter(Boolean);
    let acts = models.length ? models[0].actions : [];
    for (const m of models.slice(1)) acts = acts.filter((a) => m.actions.some((b) => b.key === a.key));
    const who = reqs.map((r) => `S${r.slot + 1}: ${r.cell || this._model(r.model)?.label || "?"}`).join(" · ");
    let h = `<p class="h">${esc(who)}</p><div class="g" style="grid-template-columns:1fr 1fr">`;
    for (const a of acts) h += `<button class="k tile" data-a="act" data-k="${a.key}">${esc(a.label)}</button>`;
    if (!acts.length) h += `<p class="bad">Keine gemeinsame Aktion für diese Akkus.</p>`;
    return h + `</div><button class="btn ghost" style="margin-top:10px" data-a="home">Abbrechen</button>`;
  }

  _confirm() {
    const v = this._view;
    if (!v.plans) return `<p class="m" style="margin-top:14px">Prüfe …</p>`;
    const label = v.plans[0]?.action_label || "";
    let any = false;
    let h = `<div style="border:1px solid var(--line);background:var(--raised);border-radius:12px;padding:12px;margin-top:14px">
      <p style="margin:0 0 6px;font-size:16px;font-weight:500">${esc(label)} starten?</p>`;
    for (const p of v.plans) {
      if (p.ok) any = true;
      h += `<div class="pl"><b style="font-weight:500">Schacht ${p.slot + 1} · ${esc(p.cell || "ohne Nr.")}</b>
        <span class="m">${esc(p.model_label)}</span>
        ${p.ok ? `<div class="m">${esc(p.summary)}${p.last_info ? " · " + esc(p.last_info) : ""}</div>` : ""}
        ${p.ok ? "" : `<div class="bad">${esc(p.reason)}. Wird nicht gestartet.</div>`}
        ${(p.warnings || []).map((w) => `<div class="warn">${esc(w)}</div>`).join("")}</div>`;
    }
    h += `<div class="g" style="grid-template-columns:1fr 1fr;margin-top:10px">
      <button class="btn" data-a="start" ${any && !v.busy ? "" : "disabled"}>${v.busy ? "Starte …" : "Starten"}</button>
      <button class="btn ghost" data-a="home">Abbrechen</button></div></div>`;
    return h;
  }

  _msg() {
    const v = this._view;
    return `<div style="margin-top:14px">${v.lines.map((l) => `<p class="${l.ok ? "ok" : "bad"}" style="margin:4px 0">${esc(l.text)}</p>`).join("")}
      <button class="btn ghost" style="margin-top:10px" data-a="home">Zur Übersicht</button></div>`;
  }

  _detail(dv) {
    const s = this._slots()[dv.slot];
    const st = s?.status;
    let h = `<div class="ov"><div class="top"><span class="ttl">Schacht ${dv.slot + 1}</span>
      ${this._wide ? "" : `<button class="k" style="min-height:36px;padding:0 12px" data-a="home">Schließen</button>`}</div>`;
    if (!st) return h + `<p class="m">Keine Daten.</p></div>`;
    const rows = [
      ["Akku", s.session ? `${s.session.cell || "ohne Nr."} · ${s.session.model_label}` : st.occupied ? "unbekannt" : "leer"],
      ["Aktion", s.session?.action_label || "–"],
      ["Status", STATUS_DE[st.status_text] || st.error_text || st.status_text],
      ["Spannung", st.stale ? "erst nach dem Start" : volt(st.voltage_mv)],
      ["Strom", amp(st.current_ma)],
      ["Kapazität", `${st.capacity_mah} mAh`],
      ["Temperatur", `${st.temp_c} °C`],
      ["Innenwiderstand", st.ir_mohm ? `${st.ir_mohm} mΩ` : "–"],
      ["Laufzeit", `${Math.floor(st.time_s / 3600)} h ${Math.floor((st.time_s % 3600) / 60)} min`],
      ...(s.session?.finish ? [["Fertig", `${s.session.finish.kind} ${clock(s.session.finish.ts)}`]] : []),
    ];
    for (const [k, val] of rows) h += `<div class="row"><span class="m">${k}</span><span>${esc(val)}</span></div>`;
    h += this._charts(dv);
    if (st.is_working || s.session) {
      h += dv.confirmStop
        ? `<div class="g" style="grid-template-columns:1fr 1fr;margin-top:14px"><button class="btn" style="background:var(--alarm);color:var(--on-petrol)" data-a="stopyes">Wirklich stoppen</button><button class="btn ghost" data-a="stopno">Nein</button></div>`
        : `<button class="btn ghost" style="margin-top:14px;border-color:var(--alarm);color:var(--alarm)" data-a="stop">Stoppen</button>`;
    }
    return h + `</div>`;
  }

  // slots whose charts are shown together: running, or finished and still in
  _overlaySlots(dv) {
    return this._slots()
      .filter((s) => {
        const st = s.status;
        const live = s.session || (st && (st.is_working || (st.status_text === "done" && st.occupied)));
        return live && dv.logs?.[s.slot]?.log?.length >= 2 && dv.logs[s.slot].started;
      })
      .map((s) => s.slot);
  }

  _overlay(dv, slots) {
    const series = slots.map((slot) => {
      const L = dv.logs[slot];
      return { slot, cap: L.capacity_mah, rows: L.log.map((r) => [L.started + r[0], r[1], r[2], r[3], r[4]]) };
    });
    const f = series.find((x) => x.slot === dv.slot);
    let h = `<p class="h">Verlauf aller aktiven Schächte</p>`;
    h += multiChart(series, 1, "Spannung", volt, dv.slot);
    h += multiChart(series, 2, "Strom", amp, dv.slot);
    h += multiChart(series, 3, "Menge (Phase)", (v) => `${v} mAh`, dv.slot, true);
    h += `<div class="leg m" style="flex-wrap:wrap">`;
    for (const x of series) {
      const L = dv.logs[x.slot];
      h += `<span data-a="detail" data-slot="${x.slot}" style="cursor:pointer;${x.slot === dv.slot ? "color:var(--ink)" : ""}"><i style="background:${SLOT_COLOR[x.slot]}"></i>${x.slot + 1}${L.cell ? " · " + esc(L.cell) : ""}</span>`;
    }
    h += `<span><i style="height:0;border-top:2px dashed var(--muted);border-radius:0"></i>Entladen</span>`;
    if (f) h += `<span style="margin-left:auto">${dur(f.rows[f.rows.length - 1][0] - f.rows[0][0])}</span>`;
    return h + `</div>`;
  }

  _charts(dv) {
    const multi = this._overlaySlots(dv);
    if (multi.length >= 2) return this._overlay(dv, multi);
    const c = dv.curve;
    if (c === undefined) return `<p class="h">Verlauf</p><p class="m">Lade …</p>`;
    const log = c?.log || [];
    if (log.length < 2) {
      // no own samples yet: device voltage curve only
      const pts = c?.points_mv || [];
      if (!pts.length) return `<p class="h">Verlauf</p><p class="m">Noch kein Verlauf.</p>`;
      const step = c.interval_s || 1;
      const rows = pts.map((v, i) => [i * step, v, null, null, 1]);
      return `<p class="h">Verlauf</p>` + chart(rows, 1, "Spannung", volt, "#29a8e8");
    }
    const end = log[log.length - 1][0];
    const phases = new Set(log.map((r) => r[4]));
    let h = `<p class="h">Verlauf · ${esc(c.action_label || "")}</p>`;
    h += chart(log, 1, "Spannung", volt, "#29a8e8");
    h += chart(log, 2, "Strom", amp, null);
    h += chart(log, 3, phases.has(2) ? "Menge (Phase)" : "Geladen", (v) => `${v} mAh`, null, c.capacity_mah);
    h += `<div class="leg m">`;
    if (phases.has(1)) h += `<span><i style="background:${PHASE_COLOR[1]}"></i>Laden</span>`;
    if (phases.has(2)) h += `<span><i style="background:${PHASE_COLOR[2]}"></i>Entladen</span>`;
    if (phases.has(3)) h += `<span><i style="background:${PHASE_COLOR[3]}"></i>Pause</span>`;
    if (c.capacity_mah) h += `<span><i style="height:0;border-top:2px dashed var(--muted);border-radius:0"></i>Kapazität ${c.capacity_mah} mAh</span>`;
    h += `<span style="margin-left:auto">${dur(end)}</span></div>`;
    return h;
  }

  /* ----------------------------------------------------------- events */
  async _click(e) {
    const el = e.target.closest("[data-a]");
    if (!el || el.disabled) return;
    const a = el.dataset.a;
    const v = this._view;
    this._kick();
    switch (a) {
      case "ban":
        this._ws("banner_dismiss", { banner_id: Number(el.dataset.id) });
        return;
      case "home":
        this._sel = null;
        return this._go({ name: "home" });
      case "selall":
        this._sel = this._defaultSel();
        return this._render();
      case "sel": {
        if (el.classList.contains("off")) return;
        const n = Number(el.dataset.slot);
        this._sel = this._sel.includes(n) ? this._sel.filter((x) => x !== n) : [...this._sel, n].sort();
        return this._render();
      }
      case "pad":
        return this._go({ name: "pad", queue: [...this._sel], i: 0, pre: "", dig: "", requests: [] });
      case "types":
        return this._go({ name: "types", slots: [...this._sel] });
      case "pre":
        v.pre = el.dataset.k;
        v.dig = "";
        v.err = "";
        return this._render();
      case "dig":
        if (!v.pre) v.err = "Erst Kürzel wählen";
        else if ((v.dig || "").length < 2) {
          v.dig = (v.dig || "") + el.dataset.d;
          v.err = "";
        }
        return this._render();
      case "del":
        if (v.dig) v.dig = v.dig.slice(0, -1);
        else v.pre = "";
        v.err = "";
        return this._render();
      case "padnone":
      case "padok": {
        const slot = v.queue[v.i];
        if (a === "padok") {
          const code = codeOf(v.pre, v.dig);
          const cell = this._state.cells?.[code];
          if (!cell) {
            v.err = code ? `${code} ist nicht angelegt` : "Kürzel und Nummer eingeben";
            return this._render();
          }
          if (v.requests.some((r) => r.cell === code)) {
            v.err = `${code} ist schon eingegeben`;
            return this._render();
          }
          v.requests.push({ slot, cell: code });
        } else {
          v.noNr = [...(v.noNr || []), slot];
        }
        v.pre = "";
        v.dig = "";
        v.err = "";
        if (v.i < v.queue.length - 1) {
          v.i++;
          return this._render();
        }
        if (v.noNr?.length) return this._go({ name: "types", slots: v.noNr, requests: v.requests });
        return this._go({ name: "actions", requests: v.requests });
      }
      case "type": {
        const reqs = [...(v.requests || []), ...v.slots.map((s) => ({ slot: s, model: el.dataset.k }))];
        return this._go({ name: "actions", requests: reqs });
      }
      case "act": {
        const view = { name: "confirm", requests: v.requests, action: el.dataset.k };
        this._go(view);
        try {
          const res = await this._ws("plan", { requests: view.requests, action: view.action });
          view.plans = res.plans;
        } catch (err) {
          view.plans = [];
          return this._go({ name: "msg", lines: [{ ok: false, text: err.message }] });
        }
        return this._render();
      }
      case "start": {
        v.busy = true;
        this._render();
        try {
          const res = await this._ws("start", { requests: v.requests, action: v.action });
          const lines = res.results.map((r) => ({
            ok: r.ok,
            text: r.ok ? `Schacht ${r.slot + 1} läuft.` : `Schacht ${r.slot + 1}: ${r.reason}`,
          }));
          if (lines.some((l) => l.ok)) lines.push({ ok: true, text: "Du bekommst eine Nachricht, wenn ein Akku fertig ist." });
          this._sel = null;
          return this._go({ name: "msg", lines });
        } catch (err) {
          return this._go({ name: "msg", lines: [{ ok: false, text: err.message }] });
        }
      }
      case "detail": {
        const slot = Number(el.dataset.slot);
        if (this._wide) return this._focus(slot);
        const view = { name: "detail", slot, curve: undefined };
        this._go(view);
        this._loadCurve(view, () => this._view === view && !this._wide);
        return;
      }
      case "stop":
        (this._wide ? this._fv : v).confirmStop = true;
        return this._render();
      case "stopno":
        (this._wide ? this._fv : v).confirmStop = false;
        return this._render();
      case "stopyes": {
        const dv = this._wide ? this._fv : v;
        dv.confirmStop = false;
        try {
          await this._ws("stop", { slot: dv.slot });
        } catch (err) {
          return this._go({ name: "msg", lines: [{ ok: false, text: err.message }] });
        }
        return this._go({ name: "home" });
      }
    }
  }
}

if (!customElements.get("mc3000-card")) {
  customElements.define("mc3000-card", MC3000Card);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "mc3000-card",
    name: "SkyRC MC3000",
    description: "Ladegerät bedienen: Akkunummern eingeben, Profil wählen, starten.",
  });
}
})();
