"""Every further language: all tabs fit, no button text is cut off."""
import json
from pathlib import Path

CONFIG = Path("custom_components/skyrc_mc3000/frontend/lang/languages.json")

CUT = """() => {
  const out = [];
  const walk = (root) => root.querySelectorAll("*").forEach((e) => {
    if (e.shadowRoot) walk(e.shadowRoot);
    if (e.matches(".s .st") && e.offsetWidth) {  // a status may wrap, but not inside a word
      e.style.overflowWrap = "normal";
      const text = document.createRange();  // less than a pixel is enough to break
      text.selectNodeContents(e);
      if (text.getBoundingClientRect().width > e.getBoundingClientRect().width + .1) out.push(`word break: ${e.innerText}`);
      e.style.overflowWrap = "";
    }
    if (!e.matches("button, .s, .s .c, .ttl, summary") || !e.offsetWidth) return;
    if (e.scrollWidth > e.clientWidth + 1 || (e.matches(".mushroom") && e.scrollHeight > e.clientHeight + 1))
      out.push(`${e.className || e.dataset.a || e.tagName}: ${e.innerText.slice(0, 60)}`);
  });
  walk(document);
  return out;
}"""


def further_languages(page, hit, fits, shot=None):
    config = json.loads(CONFIG.read_text())
    for code in config["languages"]:
        if code in (config["base"], config["fallback"]):
            continue
        page.evaluate("""(language) => {
          document.body.replaceChildren();
          listeners.clear();
          hass.language = language;
          state.slots.forEach((s, i) => {
            s.status.is_working = i < 2;
            s.status.status_text = ["charging", "discharging", "done", "standby"][i];
            // ends tomorrow: the longest text, with the weekday
            if (s.session?.finish) s.session.finish.ts = Date.now() / 1000 + 86400;
          });
          state.connected = true;
          state.plug = {...state.plug, on:true, emergency:false};
          window.panel = document.createElement('mc3000-panel');
          document.body.append(panel);
          panel.hass = hass;
        }""", code)
        page.wait_for_function("c => panel._card?._lang === c && !panel._card._trWait", arg=code)
        for tab in ("control", "cells", "types", "rules", "rem", "settings"):
            hit("tab", f'[data-k="{tab}"]')
            page.wait_for_timeout(250)
            page.evaluate("panel.shadowRoot.querySelectorAll('details').forEach(d => d.open = true)")
            fits()
            if shot:
                page.screenshot(path=f"{shot}-{code}-{tab}.png", full_page=True)
            cut = page.evaluate(CUT)
            assert not cut, (code, tab, cut)
        hit("tab", '[data-k="control"]')
        for plug in ({"on": False, "emergency": True}, {"on": True, "emergency": True}, {"on": True, "emergency": False}):
            page.evaluate("p => { state.plug = {...state.plug, ...p}; emit(); }", plug)
            page.wait_for_timeout(100)
            cut = page.evaluate(CUT)
            assert not cut, (code, plug, cut)
            if shot:
                page.screenshot(path=f"{shot}-{code}-plug-{plug['on']}-{plug['emergency']}.png")
