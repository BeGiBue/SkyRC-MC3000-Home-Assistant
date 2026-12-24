"""Switch between several chargers in the panel (#9)."""


def several_chargers(page, hit, fits, shot=None):
    page.evaluate("""() => {
      document.body.replaceChildren();
      listeners.clear();
      commands.length = 0;
      try { localStorage.clear(); } catch {}
      hass.language = "de-DE";
      state.slots.forEach(s => { s.session = null; s.status.is_working = false; s.status.status_text = "standby"; });
      state.connected = true;
      state.plug = {...state.plug, on:true, emergency:false};
      const row = (entry_id, name, more) => ({entry_id, name, loaded:true, connected:true, running:0, errors:0, ...more});
      window.chargers = [row("one", "Werkstatt", {running:2}), row("two", "Keller", {}),
                         row("three", "Ein sehr langer Name für ein Ladegerät im Gästezimmer", {loaded:false, connected:false})];
      const subscribe = hass.connection.subscribeMessage;
      hass.connection.subscribeMessage = async (fn, msg) => subscribe((s) => {
        const c = chargers.find(c => c.entry_id === msg.entry_id) || chargers[0];
        fn({...s, entry_id:c.entry_id, name:c.name, chargers});
      }, msg);
      window.panel = document.createElement('mc3000-panel');
      document.body.append(panel);
      panel.hass = hass;
    }""")
    box = page.locator("#chargers button")
    page.wait_for_function("panel.shadowRoot.querySelectorAll('#chargers button').length === 3")
    title = page.locator("mc3000-card .ttl")
    title.filter(has_text="Werkstatt").wait_for()
    assert box.nth(0).get_attribute("aria-pressed") == "true"
    assert "2 Schächte laufen" in box.nth(0).inner_text() and "nicht bereit" in box.nth(2).inner_text()
    assert box.nth(0).bounding_box()["height"] >= 44
    fits()
    if shot:
        page.screenshot(path=f"{shot}-lader.png")
    hit("charger", '[data-k="two"]')
    title.filter(has_text="Keller").wait_for()
    assert page.evaluate("subscription.entry_id") == "two" and page.evaluate("listeners.size") == 1
    # every order goes to the charger that is shown
    page.evaluate("commands.length = 0")
    hit("plug")
    assert page.evaluate("commands.find(m => m.type.endsWith('/plug')).entry_id") == "two"
    # live: a fault at the other one shows on its button, the focus stays
    box.nth(1).focus()
    page.evaluate("chargers[0].errors = 1; emit()")
    box.nth(0).get_by_text("1 Fehlermeldung").wait_for()
    assert page.evaluate("panel.shadowRoot.activeElement.dataset.k") == "two"
    page.evaluate("chargers[0].connected = false; emit()")
    assert box.nth(0).inner_text().split("\n")[-1] == "2 Schächte laufen · nicht verbunden · 1 Fehlermeldung"
    page.evaluate("chargers[0].connected = true; emit()")
    # settings: plug and device belong to one charger, changes are not lost silently
    hit("tab", '[data-k="settings"]')
    page.get_by_text("gelten für „Keller“").wait_for()
    fits()
    if shot:
        page.screenshot(path=f"{shot}-einstellungen.png")
    page.locator("summary").filter(has_text="Benachrichtigungen").click()
    page.locator('[data-u="care_time"]').fill("20:15")
    hit("charger", '[data-k="one"]')
    page.get_by_text("Deine Änderungen sind noch nicht gespeichert.").wait_for()
    assert page.evaluate("panel._entry") == "two"
    hit("charger-yes")
    page.get_by_text("gelten für „Werkstatt“").wait_for()
    hit("tab", '[data-k="cells"]')
    page.locator('[data-a="tab"][data-k="cells"].on').wait_for()
    assert box.count() == 0  # the battery list is common
    # chosen again next time
    page.evaluate("""() => { const p = document.createElement('mc3000-panel'); panel.replaceWith(p); window.panel = p; p.hass = hass; }""")
    title.filter(has_text="Werkstatt").wait_for()
    # also the second one, although the card reports first, and although it is not ready
    page.evaluate("""() => {
      localStorage.setItem("skyrc_mc3000.charger", "two");
      chargers[1].loaded = false;
      const send = hass.callWS.bind(hass);
      window.fast = send;
      hass.callWS = async (m) => {
        if (m.type.endsWith("/chargers")) await new Promise(r => setTimeout(r, 300));
        return send(m);
      };
      const p = document.createElement('mc3000-panel'); panel.replaceWith(p); window.panel = p; p.hass = hass;
    }""")
    title.filter(has_text="Keller").wait_for()
    assert page.evaluate("panel._entry") == "two"
    # no answer: nothing changes
    page.evaluate("""async () => {
      hass.callWS = async (m) => { if (m.type.endsWith("/chargers")) throw Error("weg"); return fast(m); };
      await panel._findChargers();
    }""")
    assert page.evaluate("panel._entry") == "two" and box.count() == 3
    page.evaluate("chargers[1].loaded = true; hass.callWS = fast; emit()")
    hit("charger", '[data-k="one"]')
    title.filter(has_text="Werkstatt").wait_for()
    # the one in view restarts: it stays in view, nobody operates another one by accident
    page.evaluate("""() => { chargers[0].loaded = false;
      panel._card.dispatchEvent(new CustomEvent("chargers")); }""")
    box.nth(0).get_by_text("nicht bereit").wait_for()
    assert page.evaluate("panel._entry") == "one"
    # it was deleted: the remaining one
    page.evaluate("""() => { chargers.shift(); chargers[1].loaded = true;
      panel._card.dispatchEvent(new CustomEvent("chargers")); }""")
    title.filter(has_text="Keller").wait_for()
    assert box.count() == 2 and page.evaluate("panel._entry") == "two"
    # deleted while another tab was open: that tab loads for a remaining one
    page.evaluate("""() => {
      const send = hass.callWS.bind(hass);
      hass.callWS = async (m) => {
        if (m.entry_id && !chargers.some(c => c.entry_id === m.entry_id)) throw Error("Dieses Ladegerät ist nicht bereit");
        return send(m);
      };
      chargers.push({...chargers[0], entry_id:"four", name:"Neu"});
      chargers.shift();
    }""")
    hit("tab", '[data-k="types"]')
    page.locator('[data-t="0.label"]').wait_for()
    assert page.evaluate("panel._entry") != "two"
    # another tab is opened while a failed one still asks: its error does not cover the new tab
    page.evaluate("""() => {
      window.before = hass.callWS;
      hass.callWS = async (m) => {
        if (m.type.endsWith("/chargers")) await new Promise(r => setTimeout(r, 400));
        if (m.view === "types") throw Error("alter Fehler");
        return before(m);
      };
    }""")
    hit("tab", '[data-k="rem"]')
    hit("tab", '[data-k="types"]')
    page.wait_for_function("panel._finding === 1")
    hit("tab", '[data-k="settings"]')
    page.wait_for_function("panel._finding === 0")
    page.locator("summary").filter(has_text="Benachrichtigungen").wait_for()
    assert page.get_by_text("alter Fehler").count() == 0
    page.evaluate("() => { hass.callWS = before; }")
    hit("tab", '[data-k="control"]')
    # without a remembered choice the first one is in view and marked, also if a second one arrives later
    page.evaluate("""() => { localStorage.clear(); const all = [...chargers]; chargers.length = 0;
      chargers.push(...all.reverse());
      const p = document.createElement('mc3000-panel'); panel.replaceWith(p); window.panel = p; p.hass = hass; }""")
    page.wait_for_function("panel.shadowRoot.querySelectorAll('#chargers .on').length === 1")
    # only one left: nothing of it is visible
    page.evaluate("chargers.length = 1; emit()")
    page.wait_for_function("panel.shadowRoot.querySelectorAll('#chargers button').length === 0")
    fits()
