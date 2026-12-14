export function mountManual(root, language = "de") {
  const locale = language.toLowerCase().split("-")[0];
  const {ui, chapters, sections, art} = manuals[locale] ?? manuals.de;
  const esc = text => String(text).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");
  root.innerHTML = `
<style>
#manual{line-height:1.5;overflow-wrap:anywhere}
#manual .card[hidden],#manual details[hidden]{display:none}
#manual .bar{justify-content:space-between}
#manual input{width:min(100%,420px);box-sizing:border-box}
#manual .fold summary span{flex:1 1 190px}
#manual p{max-width:76ch;margin:0 0 12px}
#manual figure{margin:0 0 12px}
#manual svg{display:block;width:100%;max-width:340px;margin:auto}
#manual figure button{background:transparent;width:100%;border:0;padding:0;cursor:zoom-in}
#manual dialog{background:var(--raised);border:none;border-radius:16px;width:min(90vw,800px);box-sizing:border-box}
#manual dialog svg{max-width:100%}
#manual dialog::backdrop{background:#071420ab}
@media(min-width:760px){#manual article:has(figure){display:grid;grid-template-columns:1.55fr 1fr;gap:20px;align-items:center}}
</style>
<div class="bar"><h2>${esc(ui.title)} · ${version}</h2>
<input type="search" id="query" aria-label="${esc(ui.search)}" placeholder="${esc(ui.hint)}"></div>
<div class="bar"><span class="muted" id="info" role="status"></span><button class="b" id="toggle">${esc(ui.expand)}</button></div>
<div id="book"></div>
<dialog id="zoom" aria-label="${esc(ui.picture)}"><form method="dialog"><button class="b">${esc(ui.close)}</button></form><div></div></dialog>`;
  const $ = (s) => root.querySelector(s),
    all = (s) => [...root.querySelectorAll(s)];
  const book = $("#book"),
    q = $("#query"),
    zoom = $("#zoom"),
    toggle = $("#toggle");
  for (const [chapter, [title, subtitle]] of Object.entries(chapters)) {
    const card = document.createElement("div");
    card.className = "card";
    const group = document.createElement("details");
    group.id = chapter;
    group.className = "fold sfold";
    group.innerHTML = `<summary><b>${esc(title)}</b><span class="muted">${esc(subtitle)}</span></summary>`;
    card.append(group);
    book.append(card);
    for (const [id, [parent, name, paragraphs, key]] of Object.entries(sections)) {
      if (parent !== chapter) continue;
      const d = document.createElement("details");
      d.id = id;
      d.className = "fold";
      d.innerHTML = `<summary><b>${esc(name)}</b></summary><article><div>${
        paragraphs.map(text => `<p>${esc(text)}</p>`).join("")
      }</div></article>`;
      if (key) {
        const f = document.createElement("figure");
        f.innerHTML = `<button aria-label="${esc(ui.zoom)} · ${esc(art[key].alt)}"></button>`;
        d.querySelector("article").append(f);
        d.ontoggle = () => {
          f.firstChild.innerHTML = d.open ? art[key].svg : "";
        };
        f.firstChild.onclick = () => {
          zoom.lastElementChild.innerHTML = art[key].svg;
          zoom.showModal();
        };
      }
      group.append(d);
    }
  }
  const groups = all("#book .sfold"),
    topics = all("details details");
  const clean = (s) =>
    s.toLowerCase().replaceAll("ä", "ae").replaceAll("ö", "oe").replaceAll("ü", "ue").replaceAll("ß", "ss");
  const indexed = topics.map((t) => [
    t,
    clean(
      [...t.parentNode.firstChild.children, t.firstChild, ...t.querySelectorAll("p")]
        .map((n) => n.textContent)
        .join(" "),
    ),
  ]);
  let saved = null;
  function syncToggle() {
    toggle.textContent = all("details:not([hidden])").every((d) => d.open)
      ? ui.collapse
      : ui.expand;
  }
  function filter() {
    const words = clean(q.value.trim()).split(/\s+/).filter(Boolean);
    if (words.length && !saved) saved = new Set(all("details[open]"));
    for (const [t, value] of indexed) {
      t.hidden = !words.every((w) => value.includes(w));
      t.open = words.length ? !t.hidden : !!saved?.has(t);
    }
    for (const g of groups) {
      g.parentElement.hidden = g.hidden = !g.querySelector("details:not([hidden])");
      g.open = words.length ? !g.hidden : !!saved?.has(g);
    }
    if (!words.length) saved = null;
    const count = topics.filter((t) => !t.hidden).length;
    $("#info").textContent = words.length
      ? count
        ? `${count} ${ui.of} ${topics.length} ${ui.items}`
        : ui.none
      : `${groups.length} ${ui.chapters} · ${topics.length} ${ui.sections}`;
    toggle.hidden = !count;
    syncToggle();
  }
  q.oninput = filter;
  filter();
  root.addEventListener("toggle", syncToggle, true);
  toggle.onclick = () => {
    const visible = all("details:not([hidden])");
    const open = visible.some((d) => !d.open);
    visible.forEach((t) => (t.open = open));
    syncToggle();
  };
}
