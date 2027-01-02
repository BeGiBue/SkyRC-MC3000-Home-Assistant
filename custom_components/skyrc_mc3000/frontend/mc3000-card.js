/* SkyRC MC3000 dashboard card. No external dependencies. */
(() => {
const DOMAIN = "skyrc_mc3000";
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// Only translate known interface strings. Never run substitutions on rendered HTML.
// Texts are German in the code. Other languages come from lang/<code>.json,
// loaded only when needed (mc3000-i18n.js). German needs no file.
const fill = (s, a) => (a ? s.replace(/\{(\w+)\}/g, (m, n) => (Object.hasOwn(a, n) ? String(a[n]) : m)) : s);
const GERMAN = {
  base: true, lang: "de", locale: "de-DE", decimal: ",",
  t: (s, a) => (s == null ? s : fill(s, a)), msg: (s) => s,
  fixed: (v, d) => Number(v).toFixed(d).replace(".", ","),
};
const langOf = (hass) => hass?.locale?.language || hass?.language || "de";
let i18nModule = null;
const i18n = () => (i18nModule ??= import(new URL(`./mc3000-i18n.js${new URL(import.meta.url).search}`, import.meta.url).href));
const loadTranslator = (code) => (/^de(?:[-_]|$)/i.test(code) ? Promise.resolve(GERMAN) : i18n().then((m) => m.translator(code)).catch(() => GERMAN));

const volt = (mv, L) => (mv == null ? "–" : L.fixed(mv / 1000, 2) + " V");
// "18:40" today, "Fr 07:15" on another day
const clock = (ts, L) => {
  const d = new Date(ts * 1000);
  const t = d.toLocaleTimeString(L.locale, { hour: "2-digit", minute: "2-digit", hour12: false });
  return d.toDateString() === new Date().toDateString() ? t : `${d.toLocaleDateString(L.locale, { weekday: "short" }).replace(".", "")} ${t}`;
};
const PHASES = {
  1: ["Laden", "var(--petrol)"],
  2: ["Entladen", "var(--amber)"],
  3: ["Pause", "var(--muted)"],
  4: ["Fertig", "var(--muted)"],
};
const hhmm = (ts) => new Date(ts * 1000).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
const decimal = (L, v, d) => L.fixed(v, d);
// round axis ends to steps of 1, 2, 2.5 or 5 x 10^n
function niceAxis(lo, hi, n) {
  if (hi - lo < 1e-9) hi = lo + 1;
  const raw = (hi - lo) / n;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((f) => f * mag).find((x) => x >= raw);
  const a = Math.floor(lo / step) * step, b = Math.ceil(hi / step) * step;
  const ticks = [];
  for (let v = a; v <= b + step / 2; v += step) ticks.push(v);
  return { lo: a, hi: b, ticks, step };
}
// One run as a line chart in the style of the Home Assistant history graph:
// voltage on the left axis, amount (or current) on the right, clock below,
// phases as a band on top, forecast shaded up to the expected end.
// rows: [unix s, mV, mA, mAh, status]
function slotChart(o) {
  const W = Math.max(260, Math.round(o.width)), H = o.height || 170;
  const L = 44, R = 50, TOP = 24, BOT = 22, PW = W - L - R, PH = H - TOP - BOT;
  const rows = o.rows;
  const t0 = rows[0][0];
  let t1 = Math.max(rows[rows.length - 1][0], t0 + 60);
  if (o.live) t1 = Math.max(t1, o.now);
  // Show the forecast, but don't give half the chart to empty future:
  // at most a third of the elapsed time, the end time is labelled instead.
  let cut = false;
  if (o.finish && o.finish > t1) {
    const room = Math.max(900, (t1 - t0) / 3);
    if (o.finish - t1 > room) cut = true;
    t1 = Math.min(o.finish, t1 + room);
  }
  const X = (t) => L + ((t - t0) / (t1 - t0)) * PW;
  const vs = rows.map((r) => r[1]).filter((v) => v > 0);
  const vax = niceAxis(Math.min(...vs) / 1000, Math.max(...vs) / 1000, 4);
  const col = o.right === "a" ? 2 : 3;
  let rmax = Math.max(1, ...rows.map((r) => r[col] || 0));
  if (col === 3 && o.cap) rmax = Math.max(rmax, o.cap);
  const rax = col === 2 ? niceAxis(0, rmax / 1000, 4) : niceAxis(0, rmax, 4);
  const rdiv = col === 2 ? 1000 : 1;
  const Yv = (mv) => TOP + PH - ((mv / 1000 - vax.lo) / (vax.hi - vax.lo)) * PH;
  const Yr = (x) => TOP + PH - ((x / rdiv - rax.lo) / (rax.hi - rax.lo)) * PH;
  const rcolor = col === 2 ? "var(--c-current)" : "var(--c-amount)";
  let g = "";
  // phase band
  let i = 0;
  while (i < rows.length) {
    let j = i;
    while (j + 1 < rows.length && rows[j + 1][4] === rows[i][4]) j++;
    const ph = PHASES[rows[i][4]];
    const xa = X(rows[i][0]), xb = X(j + 1 < rows.length ? rows[j + 1][0] : rows[j][0]);
    if (ph && xb - xa > 1) {
      g += `<rect x="${xa.toFixed(1)}" y="4" width="${(xb - xa).toFixed(1)}" height="14" rx="3" style="fill:${ph[1]};fill-opacity:.22"/>`;
      if (xb - xa > 52) g += `<text x="${(xa + 6).toFixed(1)}" y="14.5" class="tx">${o.L.t(ph[0])}</text>`;
    }
    i = j + 1;
  }
  if (o.finish && o.live && o.finish > o.now) {
    const xe = X(Math.min(o.finish, t1));
    g += `<rect x="${X(o.now).toFixed(1)}" y="${TOP}" width="${(xe - X(o.now)).toFixed(1)}" height="${PH}" style="fill:var(--ink);fill-opacity:.05"/>`;
    if (!cut) g += `<line x1="${xe.toFixed(1)}" x2="${xe.toFixed(1)}" y1="${TOP}" y2="${TOP + PH}" class="gl" stroke-dasharray="3 3"/>`;
    else g += `<text x="${(xe - 4).toFixed(1)}" y="${TOP + PH - 6}" class="ax" text-anchor="end">${o.L.t("Ende")} ${hhmm(o.finish)} →</text>`;
  }
  // grid and axes
  for (const v of vax.ticks) {
    const y = Yv(v * 1000);
    g += `<line x1="${L}" x2="${L + PW}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}" class="grid"/>`;
    g += `<text x="${L - 6}" y="${(y + 3.5).toFixed(1)}" class="ax" text-anchor="end">${decimal(o.L, v, vax.step < 0.1 ? 2 : 1)}</text>`;
  }
  for (const v of rax.ticks) {
    const y = TOP + PH - ((v - rax.lo) / (rax.hi - rax.lo)) * PH;
    g += `<text x="${L + PW + 6}" y="${(y + 3.5).toFixed(1)}" class="ax">${col === 2 ? decimal(o.L, v, rax.step < 1 ? 1 : 0) : Math.round(v)}</text>`;
  }
  g += `<text x="${L - 6}" y="${TOP - 8}" class="ax" text-anchor="end" style="fill:var(--c-volt);font-weight:700">V</text>`;
  g += `<text x="${L + PW + 6}" y="${TOP - 8}" class="ax" style="fill:${rcolor};font-weight:700">${col === 2 ? "A" : "mAh"}</text>`;
  // clock ticks aligned to local time
  const off = -new Date().getTimezoneOffset() * 60;
  const step = [300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200].find((st) => (t1 - t0) / st <= Math.max(2, Math.floor(PW / 70))) || 86400;
  for (let t = Math.ceil((t0 + off) / step) * step - off; t <= t1; t += step) {
    const x = X(t);
    g += `<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${TOP + PH}" y2="${TOP + PH + 4}" class="gl"/>`;
    if (!o.live || Math.abs(x - X(o.now)) > 26) g += `<text x="${x.toFixed(1)}" y="${H - 4}" class="ax" text-anchor="middle">${hhmm(t)}</text>`;
  }
  g += `<line x1="${L}" x2="${L + PW}" y1="${TOP + PH}" y2="${TOP + PH}" class="gl"/>`;
  if (o.live && o.now <= t1) {
    g += `<line x1="${X(o.now).toFixed(1)}" x2="${X(o.now).toFixed(1)}" y1="${TOP - 4}" y2="${TOP + PH}" style="stroke:var(--ink);stroke-opacity:.5"/>`;
    g += `<text x="${X(o.now).toFixed(1)}" y="${H - 4}" class="ax" text-anchor="middle" style="fill:var(--ink);font-weight:500">${o.L.t("jetzt")}</text>`;
  }
  if (col === 3 && o.cap)
    g += `<line x1="${L}" x2="${L + PW}" y1="${Yr(o.cap).toFixed(1)}" y2="${Yr(o.cap).toFixed(1)}" stroke-dasharray="5 4" style="stroke:${rcolor};stroke-opacity:.6"/>`;
  // lines; break at phase changes and at gaps (HA offline)
  const line = (c, Y, color, w) => {
    let out = "", pts = [];
    const flush = () => {
      if (pts.length > 1) out += `<polyline points="${pts.join(" ")}" fill="none" style="stroke:${color};stroke-width:${w};stroke-linejoin:round"/>`;
      pts = [];
    };
    rows.forEach((r, k) => {
      if (k && (r[4] !== rows[k - 1][4] || r[0] - rows[k - 1][0] > 300)) flush();
      if (r[c] != null) pts.push(`${X(r[0]).toFixed(1)},${Y(r[c]).toFixed(1)}`);
    });
    flush();
    return out;
  };
  // amount as a light area, so it differs from the voltage line by shape too
  if (col === 3) {
    let pts = [];
    const area = () => {
      if (pts.length > 1) {
        const first = pts[0].split(",")[0], last = pts[pts.length - 1].split(",")[0], base = (TOP + PH).toFixed(1);
        g += `<polygon points="${first},${base} ${pts.join(" ")} ${last},${base}" style="fill:${rcolor};fill-opacity:.14"/>`;
      }
      pts = [];
    };
    rows.forEach((r, k) => {
      if (k && (r[4] !== rows[k - 1][4] || r[0] - rows[k - 1][0] > 300)) area();
      if (r[3] != null) pts.push(`${X(r[0]).toFixed(1)},${Yr(r[3]).toFixed(1)}`);
    });
    area();
  }
  g += line(col, Yr, rcolor, col === 3 ? 1.2 : 1.6);
  g += line(1, Yv, "var(--c-volt)", 2);
  const meta = { tr: o.L, rows, t0, t1, L, PW, TOP, PH, W, H, Yv, Yr, col, rcolor };
  const html = `<svg data-chart="${o.id}" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(o.label)}">${g}<g class="hov"></g></svg>`;
  return { html, meta };
}
// crosshair and values at one point in time
function hoverMarkup(m, t, base) {
  let best = m.rows[0];
  for (const r of m.rows) if (Math.abs(r[0] - t) < Math.abs(best[0] - t)) best = r;
  const x = m.L + ((best[0] - m.t0) / (m.t1 - m.t0)) * m.PW;
  const lines = [
    ["var(--c-volt)", `${m.tr.t("Spannung")} ${volt(best[1], m.tr)}`],
    ["var(--c-amount)", `${m.tr.t("Menge")} ${best[3]} mAh`],
    ["var(--c-current)", `${m.tr.t("Strom")} ${amp(best[2], m.tr)}`],
  ];
  const bw = 150, bh = 22 + lines.length * 15;
  const bx = x + 10 + bw > m.L + m.PW ? x - 10 - bw : x + 10;
  let h = `<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${m.TOP}" y2="${m.TOP + m.PH}" style="stroke:var(--ink);stroke-opacity:.6"/>`;
  h += `<circle cx="${x.toFixed(1)}" cy="${m.Yv(best[1]).toFixed(1)}" r="3.5" style="fill:var(--c-volt);stroke:var(--surface);stroke-width:1.5"/>`;
  h += `<circle cx="${x.toFixed(1)}" cy="${m.Yr(best[m.col]).toFixed(1)}" r="3.5" style="fill:${m.rcolor};stroke:var(--surface);stroke-width:1.5"/>`;
  // solid base first, so the curves do not run through the numbers
  h += `<rect x="${bx.toFixed(1)}" y="${m.TOP + 4}" width="${bw}" height="${bh}" rx="6" style="fill:${base}"/>`;
  h += `<rect x="${bx.toFixed(1)}" y="${m.TOP + 4}" width="${bw}" height="${bh}" rx="6" style="fill:var(--raised);stroke:var(--line)"/>`;
  h += `<text x="${(bx + 10).toFixed(1)}" y="${m.TOP + 20}" class="tx" style="fill:var(--muted)">${hhmm(best[0])} · ${m.tr.t(PHASES[best[4]]?.[0] || "–")}</text>`;
  lines.forEach(([c, txt], k) => {
    h += `<text x="${(bx + 10).toFixed(1)}" y="${m.TOP + 36 + k * 15}" class="tx"><tspan style="fill:${c}">●</tspan> ${txt}</text>`;
  });
  return h;
}
// Text on top of other content must be readable on every theme: see-through
// card colours (glass themes) get a solid base that fits the text colour.
function solidColor(el) {
  const ctx = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d");
  const rgba = (color) => {
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = "#808080";
    ctx.fillStyle = color;
    ctx.fillRect(0, 0, 1, 1);
    return ctx.getImageData(0, 0, 1, 1).data;
  };
  const style = getComputedStyle(el);
  if (rgba(style.backgroundColor)[3] === 255) return style.backgroundColor;
  const [r, g, b] = rgba(style.color);
  return r * 0.299 + g * 0.587 + b * 0.114 > 140 ? "#1c1c1e" : "#ffffff";
}
const amp = (ma, L) => (ma == null ? "–" : L.fixed(ma / 1000, 2) + " A");
// family colours from the theme (info, warning); always shown with a label
const FAMILY_COLOR = { ni: "var(--water-text)", li: "var(--amber)" };
const CHEM_FAMILY = { 0: "li", 2: "li", 3: "ni", 4: "ni", 6: "ni" };
const codeOf = (pre, dig) => (pre && dig ? `${pre}${/\d$/.test(pre) ? "-" : ""}${dig.padStart(2, "0")}` : "");
const STATUS_DE = { standby: "Bereit", charging: "Lädt", discharging: "Entlädt", resting: "Pause", done: "Fertig" };

const CSS = `
/* All colours come from the Home Assistant theme. */
:host{display:block;height:100%}
.dev,dialog.cut{--surface:var(--ha-card-background,var(--card-background-color,#ffffff));--ink:var(--primary-text-color,#212121);--muted:var(--secondary-text-color,#727272);
  --raised:color-mix(in srgb,var(--ink) 6%,transparent);--line:color-mix(in srgb,var(--ink) 38%,transparent);
  --petrol:var(--primary-color,#03a9f4);--on-petrol:var(--text-primary-color,#ffffff);--petrol-text:var(--primary-color,#03a9f4);
  --water-text:var(--info-color,#039be5);--amber:var(--warning-color,#ffa600);--alarm:var(--error-color,#db4437);
  --c-volt:var(--graph-color-1,#4269d0);--c-amount:var(--graph-color-4,#6cc5b0);--c-current:var(--graph-color-2,#f4bd4a)}
/* The card surface is a real <ha-card>, so themes, card-mod rules and glass
   effects reach it like any other card. Only where ha-card is missing (card
   outside Home Assistant) a plain div copies its look from the variables. */
.dev{box-sizing:border-box;height:100%;padding:16px;font-size:14px;line-height:1.35;position:relative;overflow:auto;font-family:var(--ha-font-family-body,Roboto,"Segoe UI",system-ui,-apple-system,Arial,sans-serif)}
div.dev{isolation:isolate;background:var(--surface);color:var(--ink);border-radius:var(--ha-card-border-radius,12px);border:var(--ha-card-border-width,1px) solid var(--ha-card-border-color,var(--divider-color,transparent));box-shadow:var(--ha-card-box-shadow,none)}
div.dev::before{content:"";position:absolute;inset:0;z-index:-1;border-radius:inherit;pointer-events:none;background:var(--ha-card-glass-tint,transparent);box-shadow:var(--ha-card-glass-inset-shadow,none);-webkit-backdrop-filter:var(--ha-card-backdrop-filter,none);backdrop-filter:var(--ha-card-backdrop-filter,none)}
.top{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.top{gap:10px}.top .ttl{flex-shrink:0;max-width:45%;overflow-wrap:anywhere}
.mushroom{display:block;box-sizing:border-box;width:76px;margin:14px auto 0;height:76px;background:#ffcd09;border:1px solid #a47700;border-radius:50%;padding:7px;cursor:pointer;touch-action:manipulation;box-shadow:inset 0 2px 3px #fff9}
.mushroom span{display:grid;place-content:center;height:100%;border-radius:50%;background:radial-gradient(circle at 38% 25%,#ff5140,#c60000 58%,#860000);color:white;font:bold 11px/1.2 system-ui;text-shadow:0 1px 2px #520000;transform:translateY(-3px);box-shadow:inset 0 2px 3px #fff7,0 4px #770000,0 6px 5px #45000088}
.mushroom[aria-pressed=true] span,.mushroom:active span{background:#920000;transform:none;box-shadow:inset 0 3px 6px #400}
dialog.cut{position:fixed;inset:auto 0 max(12px,env(safe-area-inset-bottom));margin:0 auto;width:min(380px,86vw);padding:14px;border:none;border-radius:16px;background:var(--surface);color:var(--ink);font:16px/1.4 system-ui}
dialog.cut::backdrop{background:#0009}
.cut section{display:flex;flex-direction:column;gap:10px}
dialog.cut.above{top:max(12px,env(safe-area-inset-top));bottom:auto}
.cut button{font:inherit;min-height:48px;color:inherit;background:transparent;border:1px solid currentColor;border-radius:12px;cursor:pointer}
.cut [data-confirm]{background:#aa1010;color:white;font-weight:bold}
.cut.above [data-confirm]{order:-1}
.ttl{font-weight:500;font-size:15px}.m{color:var(--muted);font-size:12px}
.slots{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.s{border:1.5px solid var(--line);border-radius:12px;padding:8px 5px;text-align:center;cursor:pointer;min-height:118px;display:flex;flex-direction:column;gap:2px;background:transparent}
.s.done{border-color:var(--ink);background:var(--raised)}
.s.err{border-color:var(--alarm)}
.s .v{font-size:19px;font-weight:500}
.dev:not(.wide) .s.idle{min-height:0}
.dev:not(.wide) .s.idle :is(.bar,.c){display:none}
.slots.slim .s{min-height:0;flex-direction:row;justify-content:center;align-items:baseline;gap:6px;padding:6px 4px}
.slots.slim .s :is(.st,.bar,.c,strong){display:none}
.slots.slim .s .v{font-size:15px}
.slots.slim .s.err .m::after{content:" ⚠";color:var(--alarm)}
.top.narrow .ttl{max-width:none}
.top.narrow{margin-bottom:2px}
.top.narrow .pb{margin-left:auto}
.stl{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:10px}
.s .st{font-size:12px}.s .c{font-size:11px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar{height:5px;border-radius:999px;background:var(--raised);margin:4px 2px 2px}.bar i{display:block;height:5px;border-radius:999px;background:var(--petrol)}
.h{font-size:12px;color:var(--muted);margin:14px 0 6px}
.g{display:grid;gap:6px}
.k{background:var(--raised);border:1px solid var(--line);color:var(--ink);border-radius:12px;padding:0 4px;min-height:46px;font-size:15px;cursor:pointer;font-family:inherit}
.k:active{border-color:var(--petrol)}
.k.on{border:2px solid var(--petrol);color:var(--petrol-text)}
.k.off{opacity:.35;cursor:default}
.k.tile{text-align:left;padding:10px 12px}
.k.tile.more{grid-column:1/-1;text-align:center}
.dev:not(.wide) :is(.pl,.h,.disp,.ban,.k,.warn,.bad,.st){min-width:0;overflow-wrap:anywhere}
.dev:not(.wide) .g{min-width:0}
.k.tile.sug{border:2px solid var(--petrol);background:color-mix(in srgb,var(--petrol) 12%,var(--raised))}
.sugl{display:block;font-size:12px;color:var(--petrol);margin-top:2px}
.sugw{margin:4px 0 0;padding-left:16px;font-size:12px;color:var(--muted)}
.k .sub{display:block;font-size:12px;color:var(--muted);margin-top:2px}
.btn{background:var(--petrol);color:var(--on-petrol);border:none;border-radius:12px;min-height:48px;font-size:15px;cursor:pointer;width:100%;font-family:inherit;font-weight:500}
.btn.ghost{background:transparent;color:var(--ink);border:1px solid var(--line);font-weight:400}
.btn[disabled]{opacity:.4;cursor:default}
.disp{border:1px solid var(--line);border-radius:12px;padding:8px;text-align:center;background:var(--raised)}
.disp .code{font-size:28px;font-weight:500;letter-spacing:1px;min-height:36px}
.warn{display:inline-block;background:color-mix(in srgb,var(--amber) 25%,transparent);color:var(--ink);border-radius:6px;padding:1px 6px;font-size:13px;margin-top:2px}.bad{color:var(--alarm);font-size:13px}
.warn.alert{display:block;border-left:4px solid var(--alarm);border-radius:4px;padding:8px 10px;margin:6px 0;font-size:14px;line-height:1.4;background:color-mix(in srgb,var(--alarm) 14%,transparent)}.ok{color:var(--petrol-text)}
.ban{display:flex;gap:8px;align-items:flex-start;border-radius:12px;padding:8px 10px;margin-bottom:8px;font-size:13px;background:var(--raised);border:1px solid var(--line)}
.ban.error{border-color:var(--alarm);color:var(--alarm)}
.ban button{margin-left:auto;background:none;border:none;color:inherit;font-size:18px;cursor:pointer;line-height:1}
.ov{margin-top:12px;border-top:1px solid var(--line);padding-top:10px}
.row{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--raised);font-size:14px}
.pl{border-top:1px solid var(--line);padding:4px 0}
.chw{width:100%;overflow:hidden}
.chw svg{display:block;touch-action:pan-y;width:100%;height:auto}
svg .ax{font-size:10px;fill:var(--muted)}
svg .tx{font-size:11px;fill:var(--ink)}
svg .grid{stroke:var(--line);stroke-opacity:.35}
svg .gl{stroke:var(--line)}
.cb{background:var(--raised);border:1px solid var(--line);border-radius:12px;padding:10px 12px 6px}
.cb.focus{border-color:var(--petrol-text)}
.cbh{display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap;margin-bottom:4px}
.cbh b{font-weight:500}
.chips{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:6px 0}
.chip{font:inherit;font-size:12px;display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;border:1px dashed var(--line);background:transparent;color:var(--muted);cursor:pointer;min-height:28px}
.chip[aria-pressed="true"]{border-style:solid;background:var(--raised);color:var(--ink)}
.chip i{width:12px;height:3px;border-radius:2px;display:inline-block}
.cols{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:20px;align-items:start}
.cols>.lft{min-width:0}
.cols>.rgt{min-width:0;display:flex;flex-direction:column;gap:12px}
.cols .ov{margin-top:16px;border-top:none;padding-top:0}
.empty{border:1px dashed var(--line);border-radius:12px;padding:10px 12px;display:flex;justify-content:space-between}
.wide .s{min-height:150px;padding:10px 8px}
.wide .s .v{font-size:22px}
.wide .s .c{font-size:12px}
.s.focus{outline:2px solid var(--petrol-text);outline-offset:2px}
.pb{background:none;border:1px solid var(--line);border-radius:999px;padding:2px 10px;margin-left:8px;font:inherit;font-size:12px;color:var(--ink);cursor:pointer;white-space:nowrap}
.ban button.pb{font-size:12px;line-height:1.4;border:1px solid currentColor;margin-left:6px;flex:none}
.ban button.pb:first-of-type{margin-left:auto}
.offline{border:1px dashed var(--line);border-radius:12px;padding:10px;margin-bottom:10px;font-size:13px;color:var(--muted)}
`;

class MC3000Card extends HTMLElement {
  setConfig(config) {
    this._config = { reset_after: 0, ...config };
    this._view = { name: "home" };
    this._sel = null;
  }
  static getStubConfig() {
    return {};
  }
  static getConfigElement() {
    return document.createElement("mc3000-card-editor");
  }
  getCardSize() {
    return 9;
  }
  // Sections view: suggested size half a section, resizable up to the full
  // width; the height follows the content unless the user sets rows.
  getGridOptions() {
    return { columns: 6, min_columns: 6, max_columns: 12, rows: "auto", min_rows: 4 };
  }
  getLayoutOptions() {
    return { grid_columns: 2, grid_min_columns: 2, grid_rows: "auto" };
  }
  set hass(hass) {
    if (this._hass && this._hass.connection !== hass?.connection) {
      this._detachSubscription();
      this._transportLost();
      this._subFailed = 0;
    }
    this._hass = hass;
    const lang = langOf(hass);
    if (this._lang !== lang) {
      this._lang = lang;
      this._dismissEmergency?.();
      if (/^de(?:[-_]|$)/i.test(lang)) this._setTranslator(GERMAN);
      else {
        // render nothing for a moment instead of German first
        clearTimeout(this._trWait);
        this._trWait = setTimeout(() => this._setTranslator(this._tr || GERMAN), 3000);
        loadTranslator(lang).then((tr) => this._lang === lang && this._setTranslator(tr));
      }
    } else if (this._tr?.incomplete && Date.now() > (this._trRetry || 0)) {
      // a language file could not be loaded: try again now and then (wall displays stay open for days)
      this._trRetry = Date.now() + 60000;
      loadTranslator(lang).then((tr) => this._lang === lang && !tr.incomplete && this._setTranslator(tr));
    }
    if (this.isConnected && !this._sub && hass && this._mayRetry()) this._subscribe();
  }
  // after a failed subscribe, wait before the next try instead of retrying
  // on every state change of Home Assistant
  _mayRetry() {
    return !this._subFailed || Date.now() - this._subFailed > 30000;
  }
  connectedCallback() {
    if (this._error) this._render();
    if (this._hass && !this._sub && this._mayRetry()) this._subscribe();
    // wide layout (panel tab on big screens): slots and controls left,
    // details of one slot with charts right
    if (!this._ro && window.ResizeObserver) {
      this._ro = new ResizeObserver((es) => {
        const width = es[0].contentRect.width;
        // A layout switch changes the observed height. Defer it to the next frame.
        cancelAnimationFrame(this._resizeFrame);
        this._resizeFrame = requestAnimationFrame(() => {
          const wide = width >= 760;
          if (wide === !!this._wide) {
            // same layout, other width: redraw so the charts fit again
            if (Math.abs(width - (this._hostW || 0)) > 8) {
              this._hostW = width;
              clearTimeout(this._rsz);
              this._rsz = setTimeout(() => this._render(), 150);
            }
            return;
          }
          this._hostW = width;
          this._wide = wide;
          if (!wide) {
            clearTimeout(this._fv?.refresh);
            this._fv = null;
          }
          if (wide && this._view.name === "detail") {
            this._focus(this._view.slot);
            this._go({ name: "home" });
          } else this._render();
        });
      });
      this._ro.observe(this);
    }
  }
  _transportLost() {
    this._dismissEmergency?.();
    this._emergencyError = "";
    // Drop a pending confirmation. A new subscription supplies fresh slot data.
    clearTimeout(this._timer);
    clearTimeout(this._view?.refresh);
    clearTimeout(this._fv?.refresh);
    this._fv = null;
    this._view = {name:"home"};
    this._sel = null;
    this._stopSel = [];
    this._plugAsk = false;
    this._starting = null;
    this._state = {connected:false, slots:[]};
    this._error = this._t("Verbindung unterbrochen. Warte auf aktuelle Daten …");
    if (this.isConnected) this._render();
  }
  _detachSubscription() {
    clearTimeout(this._retry);
    this._transport?.removeEventListener?.("disconnected", this._lost);
    this._transport = null;
    this._subscriptionKey = null;
    if (this._sub) {
      this._sub.then((u) => u && u()).catch(() => {});
      this._sub = null;
    }
  }
  disconnectedCallback() {
    this._detachSubscription();
    this._transportLost();
    this._subFailed = 0;
    this._lastView = this._lastBody = null;
    this._root?.replaceChildren();
    cancelAnimationFrame(this._resizeFrame);
    clearTimeout(this._rsz);
    this._ro?.disconnect();
    this._ro = null;
  }
  _subscribe() {
    clearTimeout(this._retry);
    this._transport = this._hass.connection;
    this._lost = () => this._transportLost();
    this._transport.addEventListener?.("disconnected", this._lost);
    const key = this._subscriptionKey = Symbol();
    const msg = { type: `${DOMAIN}/subscribe`, changes_only: true };
    if (this._config.panel) msg.panel = true;
    if (this._config?.entry_id) msg.entry_id = this._config.entry_id;
    const sub = this._hass.connection
      .subscribeMessage((s) => {
        if (key !== this._subscriptionKey) return;
        if (s.closed) {
          // integration reloaded: drop this subscription and connect anew
          this._detachSubscription();
          this._transportLost();
          // the reloaded entry needs a moment; no immediate retry from hass updates
          this._subFailed = Date.now() - 28000;
          this._retry = setTimeout(() => this._hass && !this._sub && this.isConnected && this._subscribe(), 2000);
          return;
        }
        this._subFailed = 0;
        this._error = null;
        if (this._config.panel) this.dispatchEvent(new CustomEvent("chargers", {detail:s.chargers || []}));
        if (s.reminder_count != null) this.dispatchEvent(new CustomEvent("reminder-count", {detail:s.reminder_count}));
        if (s.plug?.emergency_revision !== this._state?.plug?.emergency_revision ||
            s.plug?.emergency_pending_on !== this._state?.plug?.emergency_pending_on ||
            s.plug?.switch !== this._state?.plug?.switch || s.plug?.on !== this._state?.plug?.on) {
          this._dismissEmergency?.();
          this._emergencyError = "";
        }
        if (s.plug?.emergency && !this._state?.plug?.emergency) {
          this._plugAsk = false;
          this._view = {name:"home"};
          this._sel = null;
        }
        this._state = {...s, cells:s.cells ?? this._state?.cells, models:s.models ?? this._state?.models};
        this._render();
      }, msg)
      .catch((e) => {
        if (key !== this._subscriptionKey) return;
        this._error = e.message || this._t("Integration nicht gefunden");
        this._subFailed = Date.now();
        // deleted or not ready: the panel asks which chargers there are
        if (this._config.panel) this.dispatchEvent(new CustomEvent("chargers"));
        this._detachSubscription();
        this._render();
      });
    this._sub = sub;
  }
  _ws(type, extra = {}) {
    const msg = { type: `${DOMAIN}/${type}`, ...extra };
    // always the charger that is shown, also if the card names none
    const entry = this._state?.entry_id || this._config?.entry_id;
    if (entry) msg.entry_id = entry;
    return this._hass.callWS(msg);
  }

  /* ----------------------------------------------------------- helpers */
  get _L() {
    return this._tr || GERMAN;
  }
  _setTranslator(tr) {
    clearTimeout(this._trWait);
    this._trWait = null;
    this._tr = tr;
    if (this.isConnected && this._config) this._render();
  }
  _t(text, args = null, context = null) {
    return this._L.t(text, args, context);
  }
  // preset battery type names are shown translated while unchanged ("Typ|…" entries)
  _tn(name) {
    return this._L.map?.get?.(`Typ|${name}`) ?? name;
  }

  // finished German text from the integration, e.g. stored messages
  _message(text) {
    return this._L.msg(text);
  }
  _summary(text) {
    return this._L.msg(text);
  }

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
    if (!this.isConnected) return;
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
        this._stopSel = [];
        this._render();
      }, sec * 1000);
    }
  }

  // Load the curve for one slot and keep it fresh while it is shown.
  _loadCurve(dv, shown) {
    // The wide view shows four slots, the detail view only one. The charger's
    // voltage curve goes over Bluetooth, so only fetch it as a fallback.
    dv.active = true;
    // one chain per view: an older chain ends as soon as a newer one starts
    const gen = (dv.gen = (dv.gen || 0) + 1);
    const load = async () => {
      if (dv.gen !== gen || !shown() || !this.isConnected) return;
      try {
        dv.logs = (await this._ws("logs", this._wide ? {} : {slot:dv.slot})).slots || {};
      } catch (err) {
        dv.logs = dv.logs || {};
      }
      if (dv.gen !== gen || !shown() || !this.isConnected) return;
      const own = dv.logs[dv.slot];
      if (own && own.log?.length >= 2) dv.curve = { ...own, points_mv: [] };
      else if (dv.curve === undefined || dv.curve?.log?.length) {
        try {
          dv.curve = { log: [], ...(await this._ws("curve", { slot: dv.slot })) };
        } catch (err) {
          dv.curve = null;
        }
      }
      if (dv.gen !== gen) return;
      if (!shown() || !this.isConnected) {
        dv.active = false;
        return;
      }
      this._render();
      dv.refresh = setTimeout(load, 30000);
    };
    load();
  }
  _focus(slot, render = true) {
    if (this._fv?.slot === slot) return;
    clearTimeout(this._fv?.refresh);
    const fv = { slot, curve: undefined, logs: this._fv?.logs };
    this._fv = fv;
    this._loadCurve(fv, () => this._fv === fv && this._wide);
    if (render) this._render();
  }

  /* ----------------------------------------------------------- render */
  _render() {
    if (this._trWait) return; // translation still loading
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (e) => this._click(e));
      this.shadowRoot.addEventListener("keydown", (e) => {
        if (e.target.dataset.a === "detail" && ["Enter", " "].includes(e.key)) {
          e.preventDefault();
          if (!e.repeat) e.target.click();
        }
      });
      const hover = (e) => {
        const svg = e.target.closest?.("svg[data-chart]");
        if (!svg) return;
        const m = this._meta?.[svg.dataset.chart];
        if (!m) return;
        const box = svg.getBoundingClientRect();
        const x = ((e.clientX - box.left) / box.width) * m.W;
        if (x < m.L || x > m.L + m.PW) return;
        this._hov = { id: svg.dataset.chart, t: m.t0 + ((x - m.L) / m.PW) * (m.t1 - m.t0) };
        this._drawHover();
      };
      this.shadowRoot.addEventListener("pointermove", hover);
      this.shadowRoot.addEventListener("pointerdown", hover);
      this.shadowRoot.addEventListener("pointerout", (e) => {
        if (e.pointerType === "mouse" && e.target.closest?.("svg[data-chart]") && !e.relatedTarget?.closest?.("svg[data-chart]")) {
          this._hov = null;
          this._drawHover();
        }
      });
    }
    const st = this._state;
    this._meta = {};
    let body = "";
    if (this._error) body = `<div class="offline">${esc(this._message(this._error))}</div>`;
    else if (!st) body = `<div class="m">${this._t("Verbinde …")}</div>`;
    else body = this._main(st);
    // The card element stays; only its content is replaced. Creating a new
    // ha-card every few seconds made themes (card-mod) restyle it each time,
    // and the card visibly jumped.
    const tag = customElements.get("ha-card") ? "ha-card" : "div";
    if (!this._root || this._root.localName !== tag || !this._root.isConnected) {
      this.shadowRoot.innerHTML = `<style>${CSS}</style>`;
      this._root = document.createElement(tag);
      this._lastBody = null;
      this.shadowRoot.appendChild(this._root);
    }
    const cls = `dev ${this._wide ? "wide" : ""}`;
    if (this._root.className !== cls) this._root.className = cls;
    if (body !== this._lastBody) {
      // Live voltage updates must not replace a key under the user's finger.
      if (!this._wide && this._lastView === this._view && this._lastBody != null) {
        const template = document.createElement("template");
        template.innerHTML = body;
        this._patchChildren(this._root, template.content);
      } else {
        this._root.innerHTML = body;
      }
      this._lastView = this._view;
      this._lastBody = body;
    }
    // charts are drawn at their real width so text stays sharp
    const w = this.shadowRoot.querySelector(".chw")?.clientWidth;
    if (w && Math.abs(w - (this._cw || 0)) > 8 && !this._measuring) {
      this._cw = w;
      this._measuring = true;
      this._render();
      this._measuring = false;
      return;
    }
    this._drawHover();
  }

  _patchChildren(parent, incoming) {
    const before = [...parent.childNodes], after = [...incoming.childNodes];
    if (before.length !== after.length) {
      parent.replaceChildren(...after);
      return;
    }
    after.forEach((node, i) => {
      const current = before[i];
      if (current.isEqualNode(node)) return;
      if (node.classList?.contains("slots") && current.classList?.contains("slots"))
        this._patchChildren(current, node);
      else current.replaceWith(node);
    });
  }

  // Show the next step. A display error must never keep a command from being sent.
  _showSafe(show) {
    try {
      show();
    } catch (e) {
      console.error("MC3000:", e);
    }
  }

  _drawHover() {
    this.shadowRoot?.querySelectorAll("svg[data-chart] g.hov").forEach((g) => (g.innerHTML = ""));
    const h = this._hov;
    const m = h && this._meta?.[h.id];
    const g = m && this.shadowRoot.querySelector(`svg[data-chart="${h.id}"] g.hov`);
    if (!g) return;
    try {
      g.innerHTML = hoverMarkup(m, h.t, solidColor(this._root));
    } catch (e) {
      // values at the pointer are an extra: never let them block the card
      this._hov = null;
      console.error("MC3000:", e);
    }
  }

  // rows of one slot with absolute times: own samples, else the charger's voltage curve
  _rowsOf(slot, dv) {
    const L = dv?.logs?.[slot];
    if (L?.log?.length >= 2 && L.started) return { rows: L.log.map((r) => [L.started + r[0], r[1], r[2], r[3], r[4]]), cap: L.capacity_mah, own: L };
    const c = dv?.slot === slot ? dv.curve : null;
    const pts = c?.points_mv || [];
    if (pts.length >= 2) {
      const step = c.interval_s || 60, now = Date.now() / 1000;
      return { rows: pts.map((v, i) => [now - (pts.length - 1 - i) * step, v, null, null, 1]), cap: null, deviceOnly: true };
    }
    return null;
  }

  _chartFor(slot, dv, height) {
    const s = this._slots()[slot];
    const d = this._rowsOf(slot, dv);
    if (!d) return null;
    const right = d.deviceOnly ? "a" : this._right || "m";
    const { html, meta } = slotChart({
      L: this._L,
      id: String(slot), rows: d.rows, cap: d.cap, right, width: this._cw || 360, height,
      live: !!(s?.session || s?.status?.is_working), now: Date.now() / 1000,
      finish: s?.session?.finish?.ts, label: `${this._t("Verlauf Schacht")} ${slot + 1}`,
    });
    this._meta[String(slot)] = meta;
    return html;
  }

  _chips() {
    const r = this._right || "m";
    return `<div class="chips"><span class="chip" aria-pressed="true" style="cursor:default"><i style="background:var(--c-volt)"></i>${this._t("Spannung")}</span>
      <button class="chip" data-a="right" data-k="m" aria-pressed="${r === "m"}"><i style="background:var(--c-amount)"></i>${this._t("Menge")}</button>
      <button class="chip" data-a="right" data-k="a" aria-pressed="${r === "a"}"><i style="background:var(--c-current)"></i>${this._t("Strom")}</button></div>`;
  }

  // wide view: one chart per slot, stacked, each on its own time axis
  _allCharts() {
    const dv = this._fv;
    let h = this._chips();
    for (const s of this._slots()) {
      const st = s.status;
      const sess = s.session;
      const run = sess || s.last;  // a finished run keeps its name until the battery is taken out
      const title = run ? `${esc(run.cell || this._t("ohne Nr."))} · ${esc(this._tn(run.model_label))} · ${esc(this._t(run.action_label))}` : st?.occupied ? this._t(STATUS_DE[st.status_text]) || "" : this._t("leer");
      const chart = dv ? this._chartFor(s.slot, dv, 170) : null;
      if (!chart && !sess && !st?.is_working) {
        h += `<div class="empty" role="button" tabindex="0" data-a="detail" data-slot="${s.slot}"><b style="font-weight:500">${this._t("Schacht")} ${s.slot + 1}</b><span class="m">${title}</span></div>`;
        continue;
      }
      const fin = sess?.finish ? `${this._t(sess.finish.kind)} ${clock(sess.finish.ts, this._L)}` : st?.status_text === "done" ? this._t("fertig") : "";
      h += `<section class="cb ${dv?.slot === s.slot ? "focus" : ""}" role="button" tabindex="0" data-a="detail" data-slot="${s.slot}">
        <div class="cbh"><span><b>${this._t("Schacht")} ${s.slot + 1}</b> <span class="m">${title}</span></span><span class="m">${sess?.finish?.approx_ts ? `<strong>${this._t("Ca. ")}${clock(sess.finish.approx_ts, this._L)}</strong><br>` : ""}${esc(fin)}</span></div>
        <div class="chw">${chart || `<p class="m">${this._t("Noch kein Verlauf.")}</p>`}</div></section>`;
    }
    return h;
  }

  // Smart plug: readings and the on/off button in the top line.
  _mushroom(pl) {
    // one setting hides it in card and panel, without exception
    if (!pl?.switch || this._state.emergency_button === false) return "";
    const locked = pl.emergency;
    const active = locked && pl.on === false && !pl.emergency_pending_on;
    // translations hold no HTML: a line break is written as \n
    const label = esc(pl.emergency_busy && !active ? this._t("SCHALTE\nAB")
      : active ? this._t("NOT-AUS\nAKTIV") : locked ? this._t("ERNEUT\nAUS") : this._t("NOT-AUS")).replace(/\n/g, "<br>");
    const action = active ? this._t("Entriegeln") : this._t("Steckdose sofort ausschalten");
    return `<button class="mushroom" data-a="emergency" aria-label="${esc(this._t("NOT-AUS"))}, ${esc(action)}"
      aria-pressed="${!!active}" ${pl.emergency_busy || this._emergencySending ? "disabled" : ""}>
      <span>${label}</span></button>`;
  }

  _askEmergency(el, event) {
    const pl = this._state.plug;
    if (!pl?.switch || pl.emergency_busy || this._emergencySending || this._dialog) return;
    const unlock = pl.emergency && pl.on === false && !pl.emergency_pending_on;
    const origin = el.getBoundingClientRect();
    const dialog = this._dialog = document.createElement("dialog");
    dialog.className = "cut";
    const title = unlock ? this._t("Not-Aus entriegeln?") : this._t("Ladegerät sofort abschalten?");
    dialog.setAttribute("aria-label", title);
    dialog.innerHTML = `<section><strong>${this._state.name ? `${esc(this._state.name)}: ` : ""}${title}</strong>
      <div>${unlock ? this._t("Die Steckdose bleibt aus. Einschalten ist danach wieder möglich.")
        : this._t("Alle Schächte verlieren sofort den Strom. Laufende Vorgänge brechen ab.")}</div>
      <button autofocus>${this._t("Abbrechen")}</button>
      <button data-confirm>${unlock ? this._t("Entriegeln") : this._t("Sofort ausschalten")}</button></section>`;
    // Keep the dialog outside the live-updating card. Put confirmation at
    // the opposite screen edge even if the dashboard has been scrolled.
    if (origin.top + origin.bottom > innerHeight) dialog.classList.add("above");
    const confirm = dialog.querySelector("[data-confirm]");
    const separated = () => {
      const box = confirm.getBoundingClientRect();
      const point = event.detail ? event.clientY : origin.top;
      return box.bottom + 24 < Math.min(origin.top, point) || box.top > Math.max(origin.bottom, point);
    };
    const close = this._dismissEmergency = () => {
      window.removeEventListener("resize", close);
      dialog.close();
      dialog.remove();
      this._dialog = this._dismissEmergency = null;
    };
    dialog.oncancel = (e) => { e.preventDefault(); close(); };
    dialog.querySelector("button").onclick = close;
    dialog.onkeydown = (e) => { if (e.repeat) e.preventDefault(); };
    confirm.onclick = async () => {
      if (!dialog.open || !separated() || this._emergencySending) return;
      const last = confirm.getBoundingClientRect();
      close();
      // A second tap on the confirmation must not hit a newly exposed control.
      this._lastConfirmation = {last, until:performance.now()+500};
      this._emergencySending = true;
      this._emergencyError = "";
      try {
        const sent = this._ws("emergency", {action:unlock ? "unlock" : "cut",
          switch:pl.switch, revision:pl.emergency_revision, confirmed:true});
        this._showSafe(() => this._render());
        await sent;
      } catch (err) {
        this._emergencyError = err.message || this._t("Keine Antwort. Steckdose vor Ort prüfen.");
      } finally {
        this._emergencySending = false;
        this._render();
      }
    };
    window.addEventListener("resize", close);
    this.shadowRoot.appendChild(dialog);
    dialog.style.background = solidColor(dialog);
    dialog.showModal();
    if (!separated()) {
      close();
      this._emergencyError = this._t("Zu wenig Platz für die Bestätigung. Bitte das Gerät drehen.");
      this._render();
    }
  }

  _plugLine(st, split = false) {
    const pl = st.plug;
    if (!pl) return split ? { text: "", btn: "" } : "";
    const num = (r) => (typeof r.value !== "number") ? "–" : `${r.value.toLocaleString(this._L.locale, { maximumFractionDigits: r.value < 10 ? 2 : r.value < 100 ? 1 : 0 })} ${esc(r.unit)}`;
    const parts = [];
    if (pl.on !== false && pl.power) parts.push(num(pl.power));
    if (pl.energy) parts.push(num(pl.energy));
    let btn = "";
    if (!pl.emergency && pl.switch && pl.on != null)
      btn = pl.on
        ? `<button class="pb" data-a="plug" data-on="0">${this._t("Ausschalten")}</button>`
        : `<button class="pb" data-a="plug" data-on="1">${this._t("Einschalten")}</button>`;
    return split ? { text: parts.length ? ` · ${parts.join(" · ")}` : "", btn } : `${parts.length ? ` · ${parts.join(" · ")}` : ""}${btn}`;
  }

  _plugNotes(st) {
    const pl = st.plug;
    let h = "";
    if (this._emergencyError)
      h += `<div role="alert" class="ban error">${esc(this._message(this._emergencyError))}</div>`;
    if (!pl?.switch) return st.emergency_button === false ? h : h + `<div class="m">${this._t("Für Not-Aus eine schaltbare Steckdose einrichten.")}</div>`;
    if (pl.emergency_save_failed)
      h += `<div role="alert" class="ban error">${this._t("Sperre nicht sicher gespeichert. Vor einem Neustart Steckdose prüfen.")}</div>`;
    if (pl.emergency) {
      const note = pl.emergency_pending_on ? this._t("Früherer Einschaltbefehl noch offen. Lader kann wieder anlaufen! Strom vor Ort trennen.")
        : pl.emergency_busy ? this._t("Bitte warten. Steckdose und Sperre werden geprüft.")
        : st.emergency_button === false ? (pl.on === false
          ? this._t("Einschalten gesperrt. Zum Entriegeln den Not-Aus-Knopf in den Einstellungen wieder einblenden.")
          : this._t("Abschaltung nicht bestätigt. Der Lader kann noch laufen! Strom vor Ort trennen."))
        : pl.on === false ? this._t("Einschalten gesperrt. Zum Entriegeln auf NOT-AUS tippen.")
        : this._t("Abschaltung nicht bestätigt. Der Lader kann noch laufen! Strom vor Ort trennen oder erneut auf NOT-AUS tippen.");
      return h + `<div class="ban error" role="alert">${note}</div>`;
    }
    if (pl?.off_at)
      h += `<div class="ban"><span>${esc(this._t("Alles fertig. Das Ladegerät schaltet um {time} ab.", { time: clock(pl.off_at, this._L) }))}</span><button class="pb" data-a="plug" data-on="1">${this._t("Anlassen")}</button></div>`;
    const run = this._slots().filter((s) => s.session || s.status?.is_working).map((s) => s.slot + 1);
    if (!run.length) this._plugAsk = false;
    if (this._plugAsk) {
      h += `<div class="ban error"><span>${esc(this._t("Schacht {slots} läuft noch und bricht beim Ausschalten ab.", { slots: run.join(", ") }))}</span>
        <button class="pb" data-a="plugno">${this._t("Abbrechen")}</button><button class="pb" data-a="plugyes">${this._t("Trotzdem ausschalten")}</button></div>`;
    }
    return h;
  }

  _main(st) {
    const v = this._view;
    const off = st.plug?.on === false;
    // several chargers and an own title: say which one it is
    const conn = `${this._config.title && st.name ? `${esc(st.name)} · ` : ""}${off ? this._t("ausgeschaltet") : st.connected ? this._t("verbunden") : this._t("nicht verbunden")}${
      st.beep === false && !off ? this._t(" · Töne aus") : ""}`;
    let html;
    if (this._wide)
      html = `<div class="top"><span class="ttl">${esc(this._config.title ?? st.name ?? this._t("Ladegerät"))}</span><span class="m">${conn}${this._plugLine(st)}</span></div>`;
    else {
      // narrow (TouchKio, phone): title and power button in one row, status in one line below
      const pl = this._plugLine(st, true);
      html = `<div class="top narrow"><span class="ttl">${esc(this._config.title ?? st.name ?? this._t("Ladegerät"))}</span>${pl.btn}</div><div class="m stl">${conn}${pl.text}</div>`;
    }
    html += this._plugNotes(st);
    if (off)
      html += `<div class="offline">${this._t("Das Ladegerät ist an der Steckdose ausgeschaltet.")}</div>`;
    else if (!st.connected)
      html += `<div class="offline">${this._t("Lader nicht erreichbar. Ist er eingeschaltet und in Reichweite des Bluetooth-Proxys?")}</div>`;
    for (const b of st.banners || [])
      html +=
        b.kind === "error"
          ? // errors stay (also over restarts) until confirmed here
            `<div class="ban error"><span><span class="m">${new Date(b.ts * 1000).toLocaleString(this._L.locale, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}</span> ${esc(this._message(b.text))}</span><button class="pb" data-a="ban" data-id="${b.id}">${this._t("Bestätigen")}</button></div>`
          : `<div class="ban"><span>${esc(this._message(b.text))}</span><button data-a="ban" data-id="${b.id}" aria-label="${this._t("Schließen")}">×</button></div>`;
    if (this._wide) {
      if (!this._fv) {
        const run = this._slots().find((s) => s.status?.is_working || s.session);
        this._focus(run ? run.slot : 0, false);
      } else if (!this._fv.active) {
        // charts shown again (layout switch, reattached): resume loading
        const fv = this._fv;
        this._loadCurve(fv, () => this._fv === fv && this._wide);
      }
      let left = this._slotRow();
      if (v.name === "home" || v.name === "detail") left += this._home();
      else if (v.name === "pad") left += this._pad();
      else if (v.name === "types") left += this._types();
      else if (v.name === "actions") left += this._actions();
      else if (v.name === "confirm") left += this._confirm();
      else if (v.name === "stop-confirm") left += this._stopConfirmation();
      else if (v.name === "msg") left += this._msg();
      return html + `<div class="cols"><div class="lft">${left}${this._mushroom(st.plug)}${this._detail(this._fv, true)}</div><div class="rgt">${this._allCharts()}</div></div>`;
    }
    html += this._slotRow();
    if (v.name === "home") html += this._home();
    else if (v.name === "pad") html += this._pad();
    else if (v.name === "types") html += this._types();
    else if (v.name === "actions") html += this._actions();
    else if (v.name === "confirm") html += this._confirm();
    else if (v.name === "stop-confirm") html += this._stopConfirmation();
    else if (v.name === "msg") html += this._msg();
    if (v.name === "detail") {
      if (!v.active) this._loadCurve(v, () => this._view === v && !this._wide);
      html += this._detail(v);
    }
    return html + this._mushroom(st.plug);
  }

  _slotRow() {
    // while choosing a battery and program on a narrow card the slots shrink to a strip
    const slim = !this._wide && ["pad", "types", "actions", "confirm"].includes(this._view?.name);
    let h = `<div class="slots${slim ? " slim" : ""}">`;
    for (const s of this._slots()) {
      const st = s.status;
      const fam = this._famOf(s);
      const done = st && st.status_text === "done" && st.occupied;
      const err = st && st.is_error;
      let label = this._t("Leer"),
        cls = "",
        sub = "&nbsp;",
        pct = 0;
      if (st && st.occupied) label = this._t(STATUS_DE[st.status_text]) || this._t(st.error_text) || this._t("Fehler");
      if (st && st.stale) label = this._t("Bereit");
      if (done) {
        label = this._t("Fertig – entnehmen");
        cls = "done";
      }
      if (err) cls = "err";
      if (s.session?.stopping) label = this._t("Stopp vorgemerkt");
      const run = s.session || s.last;
      if (run) sub = esc(run.cell || this._t("ohne Nr."));
      if (s.session) {
        const nom = s.session.nominal_mah;
        if (nom && st) pct = Math.min(100, Math.round((100 * st.capacity_mah) / nom));
      } else if (done && st) {
        if (!run) sub = `${st.capacity_mah} mAh`;
        pct = 100;
      }
      const fin = s.session?.finish;
      const rest = fin ? `${fin.kind === "spätestens" ? this._t("bis") : this._t("ca.")} ${clock(fin.ts, this._L)}` : "";
      const border = !done && !err && fam ? `style="border-color:${FAMILY_COLOR[fam]}"` : "";
      const focus = this._wide && this._fv?.slot === s.slot ? "focus" : "";
      let more = "";
      if (this._wide && st && (st.is_working || done)) {
        const t = st.time_s || 0;
        more = `<span class="c">${amp(st.current_ma, this._L)} · ${st.temp_c} °C</span>
          <span class="c">${st.ir_mohm ? st.ir_mohm + " mΩ · " : ""}${Math.floor(t / 3600)}:${String(Math.floor((t % 3600) / 60)).padStart(2, "0")} h</span>`;
        if (run) more = `<span class="c">${esc(this._t(run.action_label))}</span>` + more;
      }
      const idle = !s.session && !done && !err && !st?.is_working;
      h += `<div class="s ${cls} ${focus}${idle ? " idle" : ""}" ${border} role="button" tabindex="0" data-a="detail" data-slot="${s.slot}">
        <span class="m">${s.slot + 1}</span>
        <span class="v">${st && st.occupied && !st.stale ? volt(st.voltage_mv, this._L) : "–"}</span>
        <span class="st ${err ? "bad" : ""}">${esc(label)}</span>
        <div class="bar"><i style="width:${pct}%"></i></div>
        <span class="c">${sub}</span>
        <span class="c">${st && st.occupied && run ? st.capacity_mah + " mAh" : ""}</span>
        ${fin?.approx_ts ? `<strong style="font-size:12px">${this._t("Ca. ")}${clock(fin.approx_ts, this._L)}</strong>` : ""}
        <span class="c" style="white-space:normal">${rest}</span>${more}
      </div>`;
    }
    return h + `</div>`;
  }

  _defaultSel() {
    // a finished battery should be taken out, so this._t("Alle") skips it
    return this._slots()
      .filter((s) => this._startable(s) && s.status.status_text !== "done")
      .map((s) => s.slot);
  }

  _runningSlots() {
    return this._slots().filter(s => s.status?.is_working || s.session);
  }

  _stopTargets() {
    return this._runningSlots().filter(s => this._stopSel?.includes(s.slot))
      .map(s => ({slot: s.slot, started: s.session?.started, cell: s.session?.cell}));
  }

  _home() {
    const startable = this._slots().filter(s => this._startable(s)).map(s => s.slot);
    const running = this._runningSlots().map(s => s.slot);
    if (this._sel == null) this._sel = this._defaultSel();
    this._sel = this._sel.filter(x => startable.includes(x));
    this._stopSel = (this._stopSel || []).filter(x => running.includes(x));
    const stopping = this._stopSel.length > 0;
    const selected = stopping ? this._stopSel : this._sel;
    const stopMode = stopping || (!startable.length && running.length);
    const all = stopMode ? running : this._defaultSel();
    const allOn = all.length && selected.length === all.length && all.every(x => selected.includes(x));
    let h = `<p class="h">${stopMode ? this._t("Zum Stoppen auswählen") : this._t("Für")}</p><div class="g" style="grid-template-columns:repeat(5,1fr)">`;
    h += `<button class="k ${allOn ? "on" : ""} ${all.length ? "" : "off"}" data-a="selall" ${all.length ? "" : "disabled"}>${this._t("Alle")}</button>`;
    for (const s of this._slots()) {
      const ok = startable.includes(s.slot) || running.includes(s.slot);
      const on = selected.includes(s.slot);
      h += `<button class="k ${on ? "on" : ""} ${ok ? "" : "off"}" aria-pressed="${on}" data-a="sel" data-slot="${s.slot}" ${ok ? "" : "disabled"}>${s.slot + 1}</button>`;
    }
    h += "</div>";
    if (!startable.length && !running.length) h += `<p class="m" style="margin-top:6px">${this._t("Kein freier Schacht mit Akku.")}</p>`;
    const dis = !this._state.plug?.emergency && !stopping && this._sel.length && this._state.connected ? "" : "disabled";
    if (startable.length || !running.length) {
      h += `<div class="g" style="margin-top:14px"><button class="btn" data-a="pad" ${dis}>${this._t("Akkunummern eingeben")}</button>
            <button class="btn ghost" data-a="types" ${dis}>${this._t("Ohne Nummer laden")}</button></div>`;
    }
    if (running.length) {
      if (!stopMode) h += `<p class="m">${this._t("Zum Stoppen laufende Schächte auswählen.")}</p>`;
      h += `<button class="btn ghost" style="margin-top:10px;border-color:var(--alarm);color:var(--alarm)" data-a="stop-selected" ${stopping ? "" : "disabled"}>${this._t("Stopp")}</button>`;
    }
    return h;
  }

  _stopConfirmation() {
    const v = this._view;
    if (JSON.stringify(v.targets) !== JSON.stringify(this._stopTargets())) v.invalid = true;
    const names = v.targets.map(t => String(t.slot + 1) + (t.cell ? " (" + esc(t.cell) + ")" : ""));
    return `<p class="h">${esc(this._t(names.length === 1 ? "Schacht {slots} wirklich stoppen?" : "Schächte {slots} wirklich stoppen?", { slots: names.join(", ") }))}</p>
      ${v.invalid ? `<p class="bad">${this._t("Verbindung oder Vorgang geändert. Bitte neu auswählen.")}</p>` : ""}
      <div class="g"><button class="btn ghost" data-a="home">${this._t("Abbrechen")}</button>
      <button class="btn" style="background:var(--alarm);color:var(--on-petrol)" data-a="stop-confirm" ${v.invalid ? "disabled" : ""}>${this._t("Stopp bestätigen")}</button></div>`;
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
      info = esc(this._tn(m?.label || cell.model));
      if (cell.weak) info += ` · <span class="warn">${this._t("schwach")}</span>`;
    }
    const prefixes = (this._state.models || []).filter((m) => m.numbered);
    let h = `<p class="h">${this._t("Schacht")} ${slot + 1}${st && !st.stale ? " (" + volt(st.voltage_mv, this._L) + ")" : ""} · ${this._t("Akku {i} von {n}", { i: v.i + 1, n: v.queue.length })}</p>
      <div class="disp"><div class="code">${esc(code) || "–"}</div><div class="m">${info}</div></div>
      <div class="g" style="grid-template-columns:repeat(auto-fill,minmax(${prefixes.some((m) => m.key.length > 4) ? 96 : 52}px,1fr));margin-top:8px">`;
    for (const m of prefixes)
      h += `<button class="k ${m.key === v.pre ? "on" : ""}" style="font-size:13px;border-color:${
        m.key === v.pre ? "" : FAMILY_COLOR[m.family]
      }" data-a="pre" data-k="${m.key}">${m.key}</button>`;
    h += `</div><div class="g" style="grid-template-columns:repeat(5,1fr);margin-top:6px">`;
    for (const d of [1, 2, 3, 4, 5, 6, 7, 8, 9, 0]) h += `<button class="k" data-a="dig" data-d="${d}">${d}</button>`;
    h += `</div><div class="g" style="grid-template-columns:1fr 2fr;margin-top:6px">
      <button class="k" data-a="del" aria-label="${this._t("Löschen")}">⌫</button>
      <button class="btn" data-a="padok">${v.i < v.queue.length - 1 ? this._t("Weiter") : this._t("Fertig")}</button></div>
      <div class="g" style="grid-template-columns:1fr 1fr;margin-top:6px">
      <button class="btn ghost" data-a="padnone">${this._t("Ohne Nr.")}</button>
      <button class="btn ghost" data-a="home">${this._t("Abbrechen")}</button></div>`;
    return h;
  }

  _types() {
    let h = `<p class="h">${this._t("Akkutyp für Schacht")} ${this._view.slots.map((s) => s + 1).join(", ")}</p><div class="g" style="grid-template-columns:1fr 1fr">`;
    // only switched-on chemistries can be started
    for (const m of (this._state.models || []).filter((x) => !x.off))
      h += `<button class="k tile" style="border-color:${FAMILY_COLOR[m.family]}" data-a="type" data-k="${m.key}">${esc(this._tn(m.label))}</button>`;
    return h + `</div><button class="btn ghost" style="margin-top:10px" data-a="home">${this._t("Abbrechen")}</button>`;
  }

  _actions() {
    const reqs = this._view.requests;
    const keys = reqs.map((r) => (r.cell ? this._state.cells?.[r.cell]?.model : r.model)).filter(Boolean);
    const models = [...new Set(keys)].map((k) => this._model(k)).filter(Boolean);
    // with a battery number the type's programs, without one the chemistry's standards (F13)
    const lists = reqs.map((r) => {
      const m = this._model(r.cell ? this._state.cells?.[r.cell]?.model : r.model);
      return m ? (r.cell ? m.actions : m.std_actions || m.actions) || [] : null;
    }).filter(Boolean);
    let acts = lists.length ? lists[0] : [];
    for (const l of lists.slice(1)) acts = acts.filter((a) => l.some((b) => b.key === a.key));
    // mixed slots: an own name only if every battery gets that program
    const std = this._model(reqs[0]?.cell ? this._state.cells?.[reqs[0].cell]?.model : reqs[0]?.model)?.std_actions || [];
    acts = acts.map((a) => lists.every((l) => l.find((b) => b.key === a.key)?.label === a.label)
      ? a : { ...a, label: std.find((b) => b.key === a.key)?.label || a.label });
    const who = reqs.map((r) => `S${r.slot + 1}: ${r.cell || this._model(r.model)?.label || "?"}`).join(" · ");
    // suggestion: capacity test if every chosen cell is untested or due, else gentle charge
    const sugs = reqs.map((r) => (r.cell ? this._state.cells?.[r.cell]?.suggest : "charge"));
    const want = sugs.length && sugs.every((x) => x === "test") ? "test" : "charge";
    const sug = acts.some((a) => a.key === want) ? want : null;
    // F14: the order of the chemistry applies; rarely used programs sit behind "•••".
    // The suggestion keeps its place; if it is hidden it ends the visible row.
    let more = acts.filter((a) => a.more && a.key !== sug);
    if (more.length === acts.length) more = more.slice(1);
    const front = [...acts.filter((a) => !more.includes(a) && !(a.more && a.key === sug)), ...acts.filter((a) => a.more && a.key === sug)];
    // why the test is suggested, in short, one per cell
    const why = reqs.map((r) => {
      const c = r.cell ? this._state.cells?.[r.cell] : null;
      const text = this._message(c?.suggest_why) || "";
      return reqs.length > 1 ? `${r.cell || `S${r.slot + 1}`}: ${text}` : text;
    });

    let h = `<p class="h">${esc(who)}</p><div class="g" style="grid-template-columns:1fr 1fr">`;
    const shown = this._view.more ? [...front, ...more] : front;
    for (const a of shown)
      h += `<button class="k tile${a.key === sug ? " sug" : ""}" data-a="act" data-k="${a.key}">${esc(this._t(a.label, null, "Programm"))}${
        a.key === sug
          ? `<span class="sugl">${this._t("Vorschlag")}</span>${
              sug === "test" ? `<ul class="sugw">${why.filter(Boolean).map((w) => `<li>${esc(this._message(w))}</li>`).join("")}</ul>` : ""
            }`
          : ""
      }</button>`;
    if (more.length && !this._view.more)
      h += `<button class="k tile more" data-a="more" aria-expanded="false" aria-label="${this._t("Weitere Programme")}">•••</button>`;
    if (!acts.length) {
      const off = [...new Set(models.filter((m) => m.off).map((m) => m.off))];
      h += off.length
        ? off.map((t) => `<p class="bad">${esc(this._message(t))}${this._t(". Einschalten unter Einstellungen → Akkuchemien.")}</p>`).join("")
        : `<p class="bad">${this._t("Kein gemeinsames Programm für diese Akkus.")}</p>`;
    }
    return h + `</div><button class="btn ghost" style="margin-top:10px" data-a="home">${this._t("Abbrechen")}</button>`;
  }

  _confirm() {
    const v = this._view;
    if (!v.plans) return `<p class="m" style="margin-top:14px">${this._t("Prüfe …")}</p>`;
    // different own programs in mixed slots: name the function, not one program
    const labels = new Set((v.plans || []).filter((p) => p.ok).map((p) => p.action_label));
    const label = labels.size > 1
      ? (this._model(v.requests[0]?.model || this._state.cells?.[v.requests[0]?.cell]?.model)?.std_actions || []).find((a) => a.key === v.action)?.label || v.plans[0]?.action_label || ""
      : v.plans[0]?.action_label || "";
    let any = false;
    let h = `<div style="border:1px solid var(--line);background:var(--raised);border-radius:12px;padding:12px;margin-top:14px">
      <p style="margin:0 0 6px;font-size:16px;font-weight:500">${esc(this._t("{program} starten?", { program: this._t(label, null, "Programm") }))}</p>`;
    for (const p of v.plans) {
      if (p.ok) any = true;
      h += `<div class="pl"><b style="font-weight:500">${this._t("Schacht")} ${p.slot + 1} · ${esc(p.cell || this._t("ohne Nr."))}</b>
        <span class="m">${esc(this._tn(p.model_label))}</span>
        ${p.ok ? `<div class="m">${esc(this._summary(p.summary))}${p.last_info ? " · " + esc(this._message(p.last_info)) : ""}</div>` : ""}
        ${p.ok ? "" : `<div class="bad">${esc(this._message(p.reason))}${this._t(". Wird nicht gestartet.")}</div>`}
        ${(p.warnings || []).map((w) => `<div class="warn${w.startsWith("Achtung") ? " alert" : ""}">${esc(this._message(w))}</div>`).join("")}</div>`;
    }
    h += `<div class="g" style="grid-template-columns:1fr 1fr;margin-top:10px">
      <button class="btn" data-a="start" ${any && !v.busy && !this._state.plug?.emergency && this._state.connected && this._state.plug?.on !== false ? "" : "disabled"}>${v.busy ? this._t("Starte …") : this._t("Starten")}</button>
      <button class="btn ghost" data-a="home">${this._t("Abbrechen")}</button></div></div>`;
    return h;
  }

  _msg() {
    const v = this._view;
    if (this._stoppingSelected) return `<p role="status">${this._t("Stopp wird geprüft …")}</p>`;
    return `<div style="margin-top:14px">${v.lines.map((l) => `<p class="${l.ok ? "ok" : "bad"}" style="margin:4px 0">${esc(this._message(l.text))}</p>`).join("")}
      <button class="btn ghost" style="margin-top:10px" data-a="home">${this._t("Zur Übersicht")}</button></div>`;
  }

  _detail(dv, infoOnly = false) {
    const s = this._slots()[dv.slot];
    const st = s?.status;
    let h = `<div class="ov"><div class="top"><span class="ttl">${this._t("Schacht")} ${dv.slot + 1}</span>
      ${this._wide ? "" : `<button class="k" style="min-height:36px;padding:0 12px" data-a="home">${this._t("Schließen")}</button>`}</div>`;
    if (!st) return h + `<p class="m">${this._t("Keine Daten.")}</p></div>`;
    const run = s.session || s.last;
    const rows = [
      ["Akku", run ? `${run.cell || this._t("ohne Nr.")} · ${this._tn(run.model_label)}` : st.occupied ? this._t("unbekannt") : this._t("leer")],
      ["Programm", this._t(run?.action_label) || "–"],
      ["Status", s.session?.stopping ? this._t("Stopp vorgemerkt") : this._t(STATUS_DE[st.status_text]) || this._t(st.error_text) || st.status_text],
      ["Spannung", st.stale ? this._t("erst nach dem Start") : volt(st.voltage_mv, this._L)],
      ["Strom", amp(st.current_ma, this._L)],
      ["Kapazität", `${st.capacity_mah} mAh`],
      ["Temperatur", `${st.temp_c} °C`],
      ["Innenwiderstand", st.ir_mohm ? `${st.ir_mohm} mΩ` : "–"],
      ["Laufzeit", `${Math.floor(st.time_s / 3600)} h ${Math.floor((st.time_s % 3600) / 60)} min`],
      ...(s.session?.finish?.approx_ts ? [[this._t("Voraussichtlich"), this._t("Ca. ") + clock(s.session.finish.approx_ts, this._L)]] : []),
      ...(s.session?.finish ? [["Fertig", `${this._t(s.session.finish.kind)} ${clock(s.session.finish.ts, this._L)}`]] : []),
    ];
    for (const [k, val] of rows) h += `<div class="row"><span class="m">${this._t(k)}</span><span>${esc(val)}</span></div>`;
    if (!infoOnly) h += this._charts(dv);
    return h + `</div>`;
  }

  // phone view: the chart of the opened slot
  _charts(dv) {
    if (dv.curve === undefined && !dv.logs) return `<p class="h">${this._t("Verlauf")}</p><p class="m">${this._t("Lade …")}</p>`;
    const chart = this._chartFor(dv.slot, dv, 160);
    if (!chart) return `<p class="h">${this._t("Verlauf")}</p><p class="m">${this._t("Noch kein Verlauf.")}</p>`;
    return `<p class="h">${this._t("Verlauf")}</p>${this._chips()}<div class="chw">${chart}</div>`;
  }

  /* ----------------------------------------------------------- events */
  async _click(e) {
    const el = e.target.closest("[data-a]");
    const recent = this._lastConfirmation;
    if (e.detail && recent && performance.now() < recent.until && el?.dataset.a !== "emergency") {
      const b = recent.last;
      if (e.clientX >= b.left-12 && e.clientX <= b.right+12 &&
          e.clientY >= b.top-12 && e.clientY <= b.bottom+12) return;
    }
    if (el?.dataset.a === "emergency" && !el.disabled) return this._askEmergency(el, e);
    if (!el || el.disabled || this._stoppingSelected || this._starting || !this.shadowRoot.contains(el)) return;
    const a = el.dataset.a;
    const v = this._view;
    this._kick();
    switch (a) {
      case "ban":
        this._ws("banner_dismiss", { banner_id: Number(el.dataset.id) });
        return;
      case "plug":
      case "plugyes": {
        const on = a === "plug" && el.dataset.on === "1";
        if (a === "plug" && !on && this._slots().some((s) => s.session || s.status?.is_working)) {
          this._plugAsk = true;
          return this._render();
        }
        this._plugAsk = false;
        try {
          await this._ws("plug", { on });
        } catch (err) {
          return this._go({ name: "msg", lines: [{ ok: false, text: err.message }] });
        }
        return this._render();
      }
      case "plugno":
        this._plugAsk = false;
        return this._render();
      case "home":
        this._sel = null;
        this._stopSel = [];
        return this._go({ name: "home" });
      case "selall":
        if (this._stopSel.length || !this._slots().some(s => this._startable(s))) {
          this._stopSel = this._runningSlots().map(s => s.slot);
          this._sel = [];
        } else this._sel = this._defaultSel();
        return this._render();
      case "sel": {
        const n = Number(el.dataset.slot);
        const running = this._runningSlots().some(s => s.slot === n);
        const selected = running ? this._stopSel : this._sel;
        const next = selected.includes(n) ? selected.filter(x => x !== n) : [...selected, n].sort();
        this._stopSel = running ? next : [];
        this._sel = running ? [] : next;
        return this._render();
      }
      case "stop-selected": {
        const targets = this._stopTargets();
        // also without a connection: the integration keeps the order and repeats it
        if (!targets.length) return;
        return this._go({ name: "stop-confirm", targets });
      }
      case "stop-confirm": {
        if (v.name !== "stop-confirm" || v.invalid || v.busy) return;
        if (JSON.stringify(v.targets) !== JSON.stringify(this._stopTargets())) return this._render();
        v.busy = true;
        this._stopSel = [];
        const pending = {name:"msg", lines:[]};
        this._stoppingSelected = true;
        this._showSafe(() => this._go(pending));
        clearTimeout(this._timer);
        const lines = [];
        for (const target of v.targets) {
          const {slot, started, cell} = target;
          const current = this._runningSlots().find(s => s.slot === slot);
          if (!current || current.session?.started !== started || current.session?.cell !== cell) {
            lines.push({ok:false, text:`Schacht ${slot+1}: Zustand geändert. Bitte am Gerät prüfen.`});
            continue;
          }
          try {
            await this._ws("stop", {slot});
            lines.push({ok:true, text:`Schacht ${slot+1} gestoppt.`});
          } catch (err) {
            const text = String(err.message || err);
            lines.push({ok:false, text:text.startsWith(`Schacht ${slot+1} `) ? text : `Schacht ${slot+1}: ${text}`});
          }
        }
        this._stoppingSelected = false;
        if (this._view === pending) this._go({name:"msg", lines});
        return;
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
        if (!v.pre) v.err = this._t("Erst Kürzel wählen");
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
            v.err = code ? this._t("{code} ist nicht angelegt", { code }) : this._t("Kürzel und Nummer eingeben");
            return this._render();
          }
          if (v.requests.some((r) => r.cell === code)) {
            v.err = this._t("{code} ist schon eingegeben", { code });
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
      case "more":
        v.more = true;
        return this._render();
      case "act": {
        const view = { name: "confirm", requests: v.requests, action: el.dataset.k };
        this._go(view);
        try {
          const res = await this._ws("plan", { requests: view.requests, action: view.action });
          if (this._view !== view || !this.isConnected) return;
          view.plans = res.plans;
        } catch (err) {
          if (this._view !== view || !this.isConnected) return;
          view.plans = [];
          return this._go({ name: "msg", lines: [{ ok: false, text: err.message }] });
        }
        return this._render();
      }
      case "start": {
        if (v.name !== "confirm" || v.busy || !v.plans?.some(p => p.ok) ||
            !this._state?.connected || this._state.plug?.on === false) return;
        v.busy = true;
        this._starting = v;
        clearTimeout(this._timer);
        this._showSafe(() => this._render());
        try {
          const res = await this._ws("start", { requests: v.requests, action: v.action });
          if (this._view !== v) return;
          const lines = res.results.map((r) => ({
            ok: r.ok,
            text: r.ok ? `Schacht ${r.slot + 1} läuft.` : `Schacht ${r.slot + 1}: ${r.reason}`,
          }));
          if (this._state.notify && lines.some((l) => l.ok)) lines.push({ ok: true, text: "Du bekommst eine Nachricht, wenn ein Akku fertig ist." });
          this._sel = null;
          return this._go({ name: "msg", lines });
        } catch (err) {
          if (this._view === v) return this._go({ name: "msg", lines: [{ ok: false, text: err.message }] });
        } finally {
          if (this._starting === v) this._starting = null;
        }
        return;
      }
      case "detail": {
        const slot = Number(el.dataset.slot);
        if (this._wide) return this._focus(slot);
        // rendering the detail view starts loading its curve (see _main)
        this._go({ name: "detail", slot, curve: undefined });
        return;
      }
      case "right":
        this._right = el.dataset.k;
        return this._render();
    }
  }
}

// Visual editor for the dashboard card, built from Home Assistant's own form.
const EDITOR_SCHEMA = [
  { name: "title", selector: { text: {} } },
  { name: "entry_id", selector: { config_entry: { integration: DOMAIN } } },
  { name: "reset_after", selector: { number: { min: 0, max: 600, step: 5, mode: "box", unit_of_measurement: "s" } } },
];
const EDITOR_LABEL = { title: "Titel", entry_id: "Ladegerät", reset_after: "Zurück zur Übersicht nach" };
const EDITOR_HELP = {
  entry_id: "Nur nötig, wenn mehrere Ladegeräte eingerichtet sind.",
  reset_after: "Sekunden ohne Berührung, 0 = aus. Sinnvoll für Wanddisplays.",
};

class MC3000CardEditor extends HTMLElement {
  setConfig(config) {
    this._config = { ...config };
    this._update();
  }
  set hass(hass) {
    this._hass = hass;
    const lang = langOf(hass);
    if (this._lang !== lang) {
      this._lang = lang;
      loadTranslator(lang).then((tr) => {
        if (this._lang !== lang) return;
        this._tr = tr;
        if (this._form) this._form.schema = [...EDITOR_SCHEMA]; // relabel
      });
    }
    this._update();
  }
  _update() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.schema = EDITOR_SCHEMA;
      this._form.computeLabel = (s) => (this._tr || GERMAN).t(EDITOR_LABEL[s.name] || s.name);
      this._form.computeHelper = (s) => (this._tr || GERMAN).t(EDITOR_HELP[s.name]);
      this._form.addEventListener("value-changed", (e) => {
        const config = { ...this._config, ...e.detail.value };
        for (const k of Object.keys(config)) if (config[k] === "" || config[k] == null) delete config[k];
        if (!config.reset_after) delete config.reset_after;
        this._config = config;
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = { reset_after: 0, ...this._config };
  }
}

if (!customElements.get("mc3000-card-editor")) customElements.define("mc3000-card-editor", MC3000CardEditor);
if (!customElements.get("mc3000-card")) {
  customElements.define("mc3000-card", MC3000Card);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "mc3000-card",
    name: "SkyRC MC3000",
    description: /^de/i.test(document.querySelector("home-assistant")?.hass?.language || navigator.language)
      ? "Ladegerät bedienen: Akkunummern eingeben, Programm wählen, starten."
      : "Run the charger: enter battery IDs, choose a program, start.",
    preview: true,
    documentationURL: "https://github.com/BeGiBue/SkyRC-MC3000-Home-Assistant",
  });
}
})();
