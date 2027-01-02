"""Simulated Home Assistant browser checks. Run from repository root."""
from pathlib import Path
from os import environ
from shutil import which
from playwright.sync_api import sync_playwright
from check_forms import setup, forms
from touch import touch_flow
from chargers import several_chargers
from languages import further_languages

ROOT = Path("custom_components/skyrc_mc3000/frontend")
DEVICES = [
    ("chromium", 390, 844, True), ("chromium", 1920, 1080, True),
    ("chromium", 480, 800, False), ("webkit", 402, 874, True),
    ("webkit", 375, 812, False), ("webkit", 1376, 1032, True),
]


def route(request):
    url = request.request.url.split("?")[0]
    name = url.split("/")[-1]
    if "/lang/" in url and name.endswith(".json"):
        return request.fulfill(path=ROOT / "lang" / name, content_type="application/json")
    if name == "test":
        return request.fulfill(content_type="text/html", body="""<!doctype html>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>body{margin:0; color-scheme:light dark}</style>
        <script type="module" src="mc3000-card.js"></script>
        <script type="module" src="mc3000-panel.js"></script>""")
    if name in ("mc3000-card.js", "mc3000-panel.js", "mc3000-manual.js", "mc3000-manual.en.js", "mc3000-i18n.js"):
        return request.fulfill(path=ROOT / name, content_type="text/javascript")
    request.abort()


def check(page, panel, width, four_slots=False):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.set_default_timeout(4000)
    page.route("**/*", route)
    page.goto("https://mc.invalid/test")
    page.add_script_tag(path="tools/browser/fake-ha.js")
    page.evaluate("""() => {
      const card = document.createElement('mc3000-card');
      card.setConfig({reset_after:0});
      document.body.append(card);
      card.hass=hass;
    }""")

    def hit(action, extra=""):
        el = page.locator(f'[data-a="{action}"]{extra}:visible').first
        if width == 1920:
            el.click()
        else:
            el.tap()

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), width
        assert not errors, errors

    assert page.evaluate("subscription.changes_only")
    page.evaluate("listeners.forEach(fn => fn({connected:true,slots:state.slots,plug:state.plug}))")
    assert page.evaluate("document.querySelector('mc3000-card')._state.cells.AA01.code") == "AA01"
    button = page.locator('[data-a="emergency"]')
    confirm = page.locator('dialog [data-confirm]')
    def check_position():
        stop = page.locator('[data-a="stop-selected"]')
        stop.wait_for()
        assert button.count() == 1
        # The panel may replace both controls during its first width update.
        # Measure the live elements together after the responsive layout settles.
        s, b = page.evaluate("""async () => {
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
          const root = (window.panel?._card || document.querySelector("mc3000-card")).shadowRoot;
          return ["stop-selected", "emergency"].map(action =>
            root.querySelector('[data-a="' + action + '"]').getBoundingClientRect().toJSON());
        }""")
        assert b["top"] >= s["bottom"] + 10
        assert abs(b["left"] + b["right"] - s["left"] - s["right"]) < 2
        assert b["width"] == b["height"] == 76

    for action in ("cut", "unlock"):
        button.wait_for(state="visible")
        box = button.evaluate("el => el.getBoundingClientRect().toJSON()")
        hit("emergency")
        target = confirm.bounding_box()
        # readable on every theme: the question has a solid background
        assert page.evaluate("""() => {
          const c = getComputedStyle(document.querySelector('mc3000-card').shadowRoot.querySelector('dialog.cut')).backgroundColor;
          return !/transparent|rgba\\(|\\//.test(c);
        }""")
        assert (target["y"] > box["bottom"] + 24 or
                target["y"] + target["height"] + 24 < box["top"])
        tap = page.mouse.click if width == 1920 else page.touchscreen.tap
        tap(box["x"] + box["width"]/2, box["y"] + box["height"]/2)
        for dx, dy in ((0, -36), (0, 36), (-36, 0), (36, 0), (5, 6)):
            tap(box["x"] + box["width"]/2 + dx, box["y"] + box["height"]/2 + dy)
        assert confirm.is_visible()
        assert confirm.evaluate("el => el.getRootNode().activeElement !== el")
        page.locator('dialog [autofocus]').click()
        assert page.evaluate("commands.filter(m=>m.confirmed).length") == int(action == "unlock")
        hit("emergency")
        confirm.click()
        tap(target["x"] + target["width"]/2, target["y"] + target["height"]/2)
        assert page.evaluate("commands.filter(m=>m.confirmed).at(-1).action") == action
        assert ("AKTIV" in button.inner_text()) == (action == "cut")
        assert page.locator('[data-a="plug"]').count() == int(action == "unlock")
        fits()
    assert page.evaluate("!state.plug.on && commands.filter(m=>m.confirmed).length===2")
    page.evaluate("state.plug.on=true;emit();commands.length=0")
    hit("emergency")
    page.evaluate("state.plug={...state.plug,emergency_revision:'new'};emit()")
    assert not confirm.is_visible()
    page.evaluate("state.plug.switch=null;emit()")
    assert not button.is_visible()
    page.evaluate("state.plug.switch='switch.lader';emit()")
    def language(code):
        page.evaluate("language=>document.querySelector('mc3000-card').hass=Object.assign(hass,{language})", code)
        # translations load in the background
        page.wait_for_function("c => { const e = document.querySelector('mc3000-card'); return e._lang === c && !e._trWait; }", arg=code)
    language("en-GB")
    assert button.inner_text() == "E-STOP"
    hit("emergency")
    assert confirm.inner_text() == "Turn off now"
    language("cy")
    assert not confirm.is_visible()
    assert not page.evaluate("commands.some(m => m.confirmed)")
    fits()
    assert button.inner_text() == "E-STOP"  # no Welsh file: English fallback
    language("de")
    assert button.inner_text() == "NOT-AUS"
    if width == 480:
        print("TouchKio card (px)", page.locator("mc3000-card").bounding_box(), flush=True)
        assert page.evaluate("!commands.some(m => m.type.endsWith('/logs'))")
    if four_slots:
        touch_flow(page)
        fits()
        return
    hit("sel")
    assert page.locator('[data-a="pad"]').is_disabled()
    hit("selall")
    hit("types")
    hit("type")
    hit("home")
    page.locator('[data-a="pad"]').wait_for()
    hit("pad")
    hit("padok")
    page.get_by_text("Kürzel und Nummer eingeben").first.wait_for()
    hit("pre")
    hit("dig", '[data-d="1"]')
    hit("padok")
    hit("act")
    page.get_by_text("Achtung Testhinweis").wait_for()
    fits()
    language("en-US")
    assert page.locator('[data-a="start"]').inner_text() == "Start"
    page.get_by_text("Achtung Testhinweis").wait_for()
    fits()
    language("de")
    hit("start")
    page.get_by_text("Schacht 1 läuft.").wait_for()
    assert page.evaluate("commands.filter(m=>m.type.endsWith('/start')).length") == 1
    hit("home")
    page.wait_for_function('document.querySelector("mc3000-card")._view.name==="home"')
    page.locator('[data-a="pad"]').wait_for()
    if width != 480:
        page.evaluate("state.connected=false; emit()")
        assert page.locator('[data-a="pad"]').is_disabled()
        page.evaluate("state.connected=true; state.slots[0].status.is_working=true; emit()")
        hit("detail", '[data-slot="0"]')
        page.locator("svg[data-chart]").first.wait_for()
        # only one stop button: the one in the overview (decision 23.12.2026)
        assert page.locator('[data-a="stop"], [data-a="stopyes"]').count() == 0
        # values at the pointer; they once blocked stop and start (#8)
        chart = page.locator("svg[data-chart]").first
        chart.scroll_into_view_if_needed()
        box = chart.bounding_box()
        point = (box["x"] + box["width"] * 0.4, box["y"] + box["height"] / 2)
        if width == 1920:
            page.mouse.move(*point)
        else:
            page.touchscreen.tap(*point)
        page.wait_for_function("""() => [...document.querySelector('mc3000-card').shadowRoot
            .querySelectorAll('g.hov')].some(g => /mAh/.test(g.textContent) && /Spannung/.test(g.textContent))""")
        assert page.evaluate("!!document.querySelector('mc3000-card')._hov")
        fits()
        if page.locator('.ov [data-a="home"]:visible').count():
            hit("home")
        page.evaluate("document.querySelector('mc3000-card')._hov ??= {id:'0', t:Date.now()/1000}")
        # stop stays usable without a connection, start does not
        page.evaluate("state.connected=false; emit()")
        hit("sel", '[data-slot="0"]')
        assert page.locator('[data-a="types"]').count() == 0 or page.locator('[data-a="types"]').is_disabled()
        hit("stop-selected")
        hit("stop-confirm")
        page.evaluate("state.connected=true; emit()")
        page.get_by_text("Schacht 1 gestoppt.").wait_for()
        assert page.evaluate("commands.filter(m=>m.type.endsWith('/stop')).length") == 1
        page.evaluate("state.slots[0].status.is_working=false; emit()")
        hit("home")
        fits()
        # a finished run keeps battery and program until the battery is taken out
        page.evaluate("""() => {
          const s = state.slots[0];
          window.before = [s.status.status_text, s.session];
          s.status.status_text = "done";
          s.session = null;
          s.last = {cell:"AA01", model_label:"NiMH AA", action_label:"Entladen"};
          emit();
        }""")
        assert "AA01" in page.locator('.s[data-slot="0"]').first.inner_text()
        assert "mAh" in page.locator('.s[data-slot="0"]').first.inner_text()
        hit("detail", '[data-slot="0"]')
        detail = page.locator(".ov").first
        detail.get_by_text("AA01 · NiMH AA").wait_for()
        assert "Entladen" in detail.inner_text() and "unbekannt" not in detail.inner_text()
        fits()
        if environ.get("MC3000_SHOTS"):
            page.screenshot(path=f"{environ['MC3000_SHOTS']}/{width}-finished.png")
        if page.locator('.ov [data-a="home"]:visible').count():
            hit("home")
        page.evaluate("""() => {
          const s = state.slots[0];
          [s.status.status_text, s.session] = before;
          delete s.last;
          emit();
        }""")
        hit("plug")
        for cmd in ("stop", "plug"):
            assert page.evaluate("cmd=>commands.some(m=>m.type.endsWith('/'+cmd))", cmd)
    fits()
    # Mixed occupancy, pause, cancellation, stale confirmation and partial failure.
    page.evaluate("""() => {
      commands.length = 0;
      for (const slot of [1,3]) {
        const s=state.slots[slot];
        s.status.is_working=true;
        s.status.occupied=true;
        s.status.status_text=slot===1 ? "resting" : "charging";
        s.session={cell:"AA0"+(slot+1), started:123, model:"AA"};
        s.session.finish={kind:"spätestens", ts:Date.now()/1000+3600};
        if(slot===3) s.session.finish.approx_ts=Date.now()/1000+1800;
      }
      emit();
    }""")
    page.locator('.s[data-slot="3"] strong').filter(has_text="Ca.").first.wait_for()
    assert "bis " in page.locator('.s[data-slot="3"]').first.inner_text()
    assert "Ca." not in page.locator('.s[data-slot="1"]').first.inner_text()
    hit("sel", '[data-slot="1"]')
    assert page.locator('[data-a="pad"]').is_disabled()
    hit("stop-selected")
    page.get_by_text("Schacht 2 (AA02) wirklich stoppen?").wait_for()
    language("en")
    page.get_by_text("Stop slot 2 (AA02)?").wait_for()
    assert page.locator('[data-a="stop-confirm"]').inner_text() == "Confirm stop"
    language("de")
    hit("home")
    hit("sel", '[data-slot="1"]')
    hit("selall")
    hit("stop-selected")
    page.get_by_text("Schächte 2 (AA02), 4 (AA04) wirklich stoppen?").wait_for()
    page.evaluate("state.slots[1].session.started++; emit()")
    assert page.locator('[data-a="stop-confirm"]').is_disabled()
    hit("home")
    assert page.evaluate("commands.filter(m=>m.type.endsWith('/stop')).length") == 0
    page.evaluate("""() => {
      for (const slot of [0,2]) state.slots[slot].status.is_working=true;
      const send = hass.callWS.bind(hass);
      hass.callWS = async msg => {
        const result = await send(msg);
        if (msg.type.endsWith('/stop') && msg.slot===1) throw Error("Keine Bestätigung");
        return result;
      };
      emit();
    }""")
    hit("selall")
    hit("stop-selected")
    hit("stop-confirm")
    page.get_by_text("Schacht 2: Keine Bestätigung").wait_for()
    page.get_by_text("Schacht 4 gestoppt.").wait_for()
    assert page.evaluate("commands.filter(m=>m.type.endsWith('/stop')).map(m=>m.slot)") == [0,1,2,3]
    hit("home")
    check_position()
    fits()
    if not panel:
        return
    page.evaluate("""() => {
      document.body.replaceChildren();
      commands.length = 0;
      window.panel = document.createElement('mc3000-panel');
      document.body.append(panel);
      hass.language="de-DE";  // German checks; English parts switch explicitly
      panel.hass=hass;
    }""")
    def tab(key):
        hit("tab", f'[data-k="{key}"]')
        fits()

    page.wait_for_function("listeners.size===1 && subscription.panel")
    assert page.evaluate(r"commands.every(m=>/\/(logs|curve|chargers)$/.test(m.type))")
    check_position()
    hit("emergency")
    page.keyboard.press("Escape")
    assert not confirm.is_visible()
    # one setting hides the emergency button in card and panel, without exception
    page.evaluate("state.emergency_button=false; emit()")
    button.wait_for(state="detached")
    page.evaluate("state.plug.emergency=true; state.plug.on=false; emit()")
    page.get_by_text("in den Einstellungen wieder einblenden").wait_for()
    assert button.count() == 0
    page.evaluate("state.plug.on=true; emit()")
    page.get_by_text("Strom vor Ort trennen.", exact=False).wait_for()
    assert button.count() == 0
    page.evaluate("state.plug.emergency=false; state.plug.on=null; emit()")
    page.get_by_text("Strom vor Ort trennen.", exact=False).wait_for(state="detached")
    assert button.count() == 0
    page.evaluate("state.plug.on=true; state.emergency_button=true; emit()")
    button.wait_for()
    page.evaluate("state.slots[1].session.stopping=true; emit()")
    page.get_by_text("Stopp vorgemerkt").wait_for()
    fits()
    page.evaluate("state.slots[1].session.stopping=false; emit()")
    tab("types")
    page.locator('[data-t="0.label"]').fill("Verworfen")
    # unsaved input: ask before leaving, both ways
    hit("tab", '[data-k="rules"]')
    page.get_by_text("Deine Änderungen sind noch nicht gespeichert.").wait_for()
    fits()
    hit("leave-no")
    assert page.locator('[data-t="0.label"]').input_value() == "Verworfen"
    hit("tab", '[data-k="rules"]')
    hit("leave-yes")
    page.locator('[data-r="ni_charge_c"]').wait_for()
    page.locator('[data-r="ni_charge_c"]').fill("0.3")
    hit("tab", '[data-k="types"]')
    hit("leave-yes")
    page.locator('[data-t="0.label"]').wait_for()
    assert page.locator('[data-t="0.label"]').input_value() == "Test AA"
    page.locator('[data-t="0.label"]').fill("Testtyp")
    # a prefix that cannot be saved says why, right at the field
    sent = "commands.filter(m=>m.types).length"
    count = page.evaluate(sent)
    hit("type-add")
    new = page.locator('[data-t$=".key"]').last
    note = page.locator(".hint").last
    assert note.text_content() == ""
    hit("types-save")
    page.get_by_text("Bitte ein Kürzel eingeben").wait_for()
    beside = page.locator('[data-t="0.label"]')
    left = beside.bounding_box()["x"]
    new.fill("Ene AA")
    page.get_by_text("Keine Leerzeichen erlaubt").wait_for()
    assert abs(beside.bounding_box()["x"] - left) < 2  # the columns stay in place
    fits()
    hit("types-save")
    box = note.bounding_box()
    assert box and 0 <= box["y"] < page.viewport_size["height"] and page.evaluate(sent) == count
    for value, text in (("Zelle-ä", "ohne Umlaute"), ("12AB", "Muss mit einem Buchstaben"), (" EneAA ", "")):
        new.fill(value)
        assert text in note.text_content() and bool(text) == bool(note.text_content())
    # what only the integration knows stays next to the button
    page.evaluate("""() => {
      window.saved = panel._ws;
      panel._ws = async () => { throw Error("Kürzel „EneAA“ gibt es doppelt"); };
    }""")
    hit("types-save")
    error = page.locator("#types-error")
    error.wait_for()
    box = error.bounding_box()
    assert 0 <= box["y"] < page.viewport_size["height"]
    fits()
    new.fill("EneAB")
    assert error.is_hidden()
    # thrown away with the tab, so is its error
    hit("types-save")
    error.wait_for()
    page.evaluate("() => { panel._ws = saved; }")
    hit("tab", '[data-k="rules"]')
    hit("leave-yes")
    page.locator('[data-r="ni_charge_c"]').wait_for()
    hit("tab", '[data-k="types"]')
    page.locator('[data-t="0.label"]').wait_for()
    assert error.is_hidden()
    page.locator('[data-t="0.label"]').fill("Testtyp")
    hit("type-add")
    if shots := environ.get("MC3000_SHOTS"):
        new.fill("Ene AA")
        note.scroll_into_view_if_needed()
        page.screenshot(path=f"{shots}/kuerzel-{page.viewport_size['width']}.png")
    page.locator('[data-a="type-del"]').last.click()
    hit("types-save")
    assert page.evaluate("commands.find(m=>m.types).types[0].label") == "Testtyp"
    page.wait_for_function("listeners.size===0")
    tab("rules")
    page.locator('[data-r="ni_charge_c"]').fill("0.4")
    page.evaluate("""async () => {
      const ws = panel._ws;
      panel._ws = async () => { throw Error("offline"); };
      await panel._load(true);
      panel._ws = ws;
    }""")
    assert page.locator('[data-r="ni_charge_c"]').input_value() == "0.4"
    hit("retry-load")
    assert page.locator('[data-r="ni_charge_c"]').input_value() == "0.4"
    # a value that is not accepted: names the field, in view although the button is at the end
    page.evaluate("""() => {
      window.saved = panel._ws;
      panel._ws = async () => { throw Error("ni_charge_c: 5.0 liegt nicht zwischen 0.1 und 1"); };
    }""")
    hit("rules-save")
    notice = page.locator("#feedback")
    notice.filter(has_text="5.0 liegt nicht zwischen").wait_for()
    assert "ni_charge_c" not in notice.text_content()
    assert page.evaluate("panel.shadowRoot.activeElement.dataset.r") == "ni_charge_c"
    page.evaluate("scrollTo(0, document.body.scrollHeight)")
    box = notice.bounding_box()
    assert 0 <= box["y"] < page.viewport_size["height"]
    fits()
    if shots := environ.get("MC3000_SHOTS"):
        page.screenshot(path=f"{shots}/regel-{page.viewport_size['width']}.png")
    # glass themes: the notice stays readable
    for card, ink, solid in (("rgba(255,255,255,.2)", "#111", "rgb(255, 255, 255)"), ("rgba(0,0,0,.2)", "#eee", "rgb(28, 28, 30)")):
        page.evaluate("""([card, ink]) => {
          panel.style.setProperty("--card-background-color", card);
          panel.style.setProperty("--primary-text-color", ink);
          panel._flash("err", "Probe");
        }""", [card, ink])
        assert notice.evaluate("e => getComputedStyle(e).backgroundColor") == solid
    page.evaluate("""() => {
      panel.style.removeProperty("--card-background-color");
      panel.style.removeProperty("--primary-text-color");
      panel._ws = saved;
    }""")
    hit("rules-save")
    assert page.evaluate("commands.find(m=>m.rules).rules.ni_charge_c") == 0.4
    tab("settings")
    page.locator("summary").filter(has_text="Benachrichtigungen").wait_for()
    # statistics of runs without ID: visible on every width, reset only after confirming
    page.locator("summary").filter(has_text="Vorgänge ohne Nummer").click()
    stat = page.locator("table.stat")
    assert stat.is_visible() and "Schonend laden" in stat.inner_text() and "5" in stat.inner_text()
    hit("unlabeled-reset")
    page.get_by_text("Zähler wirklich auf null setzen?").wait_for()
    hit("unlabeled-reset-yes")
    page.get_by_text("Noch kein Vorgang ohne Nummer.").wait_for()
    reset_dialog(page)
    page.locator("summary").filter(has_text="Benachrichtigungen").click()
    clock = page.locator('[data-u="care_time"]')
    assert clock.input_value() == "19:00"
    clock.fill("18:35")
    for group in ("notify_targets", "reminder_targets"):
        test = page.locator(f'[data-a="push-test"][data-k="{group}"]')
        test.click()
        assert "zuerst" in test.evaluate("e=>e.nextElementSibling.textContent")
        page.locator(f'[data-set="{group}"]').check()
        test.click()
        assert "Auftrag angenommen" in test.evaluate("e=>e.nextElementSibling.textContent")
        assert page.evaluate("commands.filter(m=>m.type.endsWith('/push_test')).at(-1).group") == group
        assert clock.input_value() == "18:35"
    page.locator("summary").filter(has_text="Eneloop-Typ").click()
    charges = page.locator('[data-care="eneloop"][data-field="charges"]')
    charges.fill("0")
    hit("care-reset")
    assert charges.input_value() == "20"
    charges.fill("25")
    fits()
    page.locator("summary").filter(has_text="Akkuchemien").click()
    hit("settings-save")
    assert page.evaluate("commands.some(m=>m.settings?.care_time==='18:35' && m.settings.care_intervals.eneloop.charges===25)")
    tab("rem")
    page.get_by_text("Test fällig", exact=False).first.wait_for()
    hit("care-change", '[data-days="7"]:not([data-k])')
    page.get_by_text("Für alle pausiert", exact=False).wait_for()
    hit("care-change", '[data-days="0"]')
    hit("care-change", '[data-days="1"][data-k]')
    page.get_by_text("Erneut ab", exact=False).wait_for()
    hit("care-done", '[data-k="test:AA01"]')
    page.get_by_text("Keine offenen Erinnerungen.").wait_for()
    page.evaluate("reminders.reminders = [{key:'test:AA01', text:'Test fällig', cell:cell.code}]")
    tab("cells")
    tab("rem")
    page.get_by_text("Test fällig", exact=False).first.wait_for()
    fits()
    hit("edit")
    page.locator('[data-e="note"]').fill("Bleibt erhalten")
    page.evaluate("""async () => {
      const original = panel._ws.bind(panel);
      panel._ws = async (name,...args) => {
        if(name === "cell_resistance") throw Error("offline");
        return original(name,...args);
      };
      await panel._load(true);
      panel._ws = original;
      cell.capacity_mah = 1700;
    }""")
    assert page.locator('[data-e="note"]').input_value() == "Bleibt erhalten"
    page.evaluate("lifecycle.dispatchEvent(new Event('ready'))")
    page.wait_for_function("panel._edit.capacity_mah === 1700")
    page.evaluate("async () => { cell.note='Desktop'; await panel._load(true); }")
    assert page.locator('[data-a="save"]').is_disabled()
    assert page.get_by_role("alert").count()
    page.wait_for_function("commands.filter(m=>m.type.endsWith('/cell_resistance')).length>=2")
    assert page.locator('[data-e="note"]').input_value() == "Bleibt erhalten"
    hit("back", "[data-ask]")
    hit("back", '[class~="d"]')  # discard after the question
    page.evaluate("commands.length = 0")
    page.evaluate("panel.hass={...hass,language:'en-US'}")  # the guide part checks the English guide
    tab("manual")
    page.locator("#query").wait_for()
    assert page.locator("#book .sfold").count() == 9
    assert page.locator("#book details details").count() >= 50
    page.get_by_role("searchbox", name="Search the guide").fill("Readings and charts")
    page.locator("#book figure button:visible").first.click()
    page.locator("#zoom[open] svg").wait_for()
    page.locator("#zoom button").click()
    page.locator("#query").fill("internal resistance")
    page.locator("#s017:visible").wait_for()
    assert page.evaluate("!performance.getEntriesByType('resource').some(e=>e.name.includes('mc3000-manual.js'))")
    page.evaluate("panel.hass={...hass,language:'de-DE'}")
    page.get_by_role("searchbox", name="Anleitung durchsuchen").fill("Messwerte und Diagramme")
    page.locator("#book figure button:visible").first.click()
    page.locator("#zoom[open] svg").wait_for()
    page.locator("#zoom button").click()
    page.locator("#query").fill("Innenwiderstand")
    page.locator("#book details details:visible").first.wait_for()
    assert page.evaluate("commands.length") == 0
    page.evaluate("panel.hass={...hass,language:'en-GB'}")
    page.get_by_role("searchbox", name="Search the guide").wait_for()
    page.evaluate("panel.hass={...hass,language:'fr'}")
    page.get_by_role("searchbox", name="Search the guide").wait_for()  # no French guide: English
    page.evaluate("panel.hass={...hass,language:'de-DE'}")
    page.get_by_role("searchbox", name="Anleitung durchsuchen").wait_for()
    page.evaluate("panel.hass=hass")
    page.evaluate("config.damaged = {cells:[{code:'ZZ01', chem:'LiFePO4'}], types:[], reused:['AA08'], unfit:[{code:'18-05', chem:'LiFePO4', max_ma:1500}, {code:'18-06'}]}")
    tab("cells")
    page.get_by_text("Nicht lesbare Akkus: ZZ01 (LiFePO4).").wait_for()
    assert "neu vergeben" in page.locator(".msg.warn").last.inner_text()
    assert "18-05 (LiFePO4, höchstens 1500 mA), 18-06 (Akkutyp unbekannt)" in page.locator(".msg.warn", has_text="lädt jetzt anders").inner_text()
    fits()
    page.evaluate("delete config.damaged")
    assert page.evaluate("commands.some(m=>m.compact) && !commands.some(m=>m.details)")
    detail_scroll(page)
    page.evaluate("commands.length = 0")  # Grouping must not request any further details.
    grouping(page)
    sorting(page)
    fits()
    page.locator('[data-f="q"]').fill("AA01")
    assert page.locator('[data-f="q"]').evaluate("el=>el.matches(':focus')")
    tab("control")
    assert page.evaluate("!panel._cells && !panel._edit && !panel._cfg")
    # Compare retained objects after forcing collection, not peak allocation.
    cdp = page.context.new_cdp_session(page) if width == 1920 else None
    samples = []
    for mode in ("light", "dark"):
        page.emulate_media(color_scheme=mode)
        page.evaluate("""() => {
          document.body.style.setProperty('--primary-text-color',
            matchMedia('(prefers-color-scheme: dark)').matches ? '#fff' : '#111');
        }""")
        for _ in range(6):
            tab("cells")
            tab("control")
        page.wait_for_function("listeners.size===1")
        fits()
        if cdp:
            cdp.send("HeapProfiler.collectGarbage")
            samples.append(cdp.send("Runtime.getHeapUsage")["usedSize"])
    if samples:
        print("Chromium JS heap (bytes)", samples, flush=True)
        assert samples[-1] < samples[0] + 4 * 1024 * 1024, samples
    page.emulate_media(color_scheme="light")
    page.evaluate("document.body.style.removeProperty('--primary-text-color')")
    shots = environ.get("MC3000_SHOTS")
    further_languages(page, hit, fits, f"{shots}/{width}" if shots else None)
    several_chargers(page, hit, fits, f"{shots}/{width}" if shots else None)


def reset_dialog(page):
    import json
    texts = {f.stem: json.loads(f.read_text()) for f in (ROOT.parent / "device_languages").glob("*.json")}
    page.evaluate("texts=>{config.device_texts=texts;panel._render()}", texts)
    page.evaluate("panel.hass={...hass,language:'en-US'}")
    def open_reset(title, kind):
        page.locator("summary").filter(has_text=title).first.click()
        page.locator(f'[data-a="reset-open"][data-k="{kind}"]').click()

    page.locator("summary").filter(has_text="Device settings").click()
    page.locator('[data-device="fan"]').select_option("5")
    page.locator('[data-device="beep"]').select_option("0")
    page.evaluate("window.blockDevice=true")
    page.locator('[data-a="device-apply"]').click()
    page.locator("#device-result").filter(has_text="active slots").wait_for()
    assert page.locator('[data-device="fan"]').input_value() == "5"
    page.evaluate("window.blockDevice=false")
    page.locator('[data-a="device-apply"]').click()
    page.locator("#device-result").filter(has_text="verified").wait_for()
    assert page.evaluate("commands.some(m=>m.values?.fan===5 && m.values.beep===false && m.original.fan===2)")
    assert page.evaluate("panel.scrollWidth <= panel.clientWidth + 1")
    open_reset("Reset", "factory")
    page.locator("dialog .cancel").click()
    page.locator('[data-a="reset-open"][data-k="factory"]').click()
    page.locator("dialog .p").click()
    page.locator("dialog input").fill("reset")
    assert page.locator("dialog .d").is_enabled()
    page.evaluate("panel.hass={...hass,language:'de-DE'}")
    page.locator("dialog").wait_for(state="detached")
    open_reset("Zurücksetzen", "calibration")
    next_button = page.locator("dialog .p")
    before = next_button.bounding_box()
    next_button.click()
    field = page.locator("dialog input")
    field.fill("zurücksetzen")
    confirm = page.locator("dialog .d")
    assert confirm.is_disabled()
    after = confirm.bounding_box()
    assert after["x"]+after["width"] <= before["x"]
    page.keyboard.press("Escape")
    assert not page.evaluate("commands.some(m=>m.step==='confirm')")
    page.locator('[data-a="reset-open"][data-k="calibration"]').click()
    assert not field.is_visible()
    page.locator("dialog .p").click()
    field.fill("kalibrierung")
    confirm.click()
    assert page.evaluate("commands.filter(m=>m.step==='confirm').length===1")
    page.evaluate("panel.hass={...hass,language:'en-US'}")
    page.locator("summary").filter(has_text="Reset").first.wait_for()
    page.evaluate("panel.hass=hass")


def detail_scroll(page):
    page.evaluate("""() => { window.longPreview = Object.fromEntries(["slow","charge","fast","test"].map(label=>[label,{label,rule:{}}])); }""")
    for selector in ("b", ".capacity-hint"):
        page.evaluate("""() => {
          Object.assign(cell,{suggest_capacity:1600,last_test:{mah:1590,ts:1700000000}});
          panel._cells = [...Array.from({length:79},(_,i)=>({...cell,code:"A"+i,suggest_capacity:null})),cell];
          panel._render();
          panel.scrollTop = panel.scrollHeight;
        }""")
        target = page.locator(f'[data-a="edit"][data-k="AA01"]:visible {selector}')
        target.scroll_into_view_if_needed()
        list_top = page.evaluate("panel.scrollTop")
        assert list_top > 100
        target.click()
        page.locator('[data-a="apply-suggest"]').wait_for()
        assert page.evaluate("panel.scrollTop == 0"), page.evaluate("panel.scrollTop")
        # "Back" asks only when something would be lost
        note, back = page.locator('[data-e="note"]'), page.locator('[data-a="back"][data-ask]')
        saved = note.input_value()
        note.fill("Verworfen")
        back.click()
        page.locator('[data-a="leave-no"]').click()
        assert note.input_value() == "Verworfen" and page.locator("#leave").count() == 0
        back.click()
        page.locator('#leave [data-a="back"]').click()
        target.wait_for()
        assert page.evaluate("panel.scrollTop") == list_top
        target.click()
        assert note.input_value() == saved
        back.click()
        target.wait_for()
        target.click()
        page.locator('[data-a="apply-suggest"]').wait_for()
        order = ['[data-a="apply-suggest"]', '#health-plot', '[data-e="nominal_mah"]', '[data-e="capacity_mah"]']
        positions = [page.locator(selector).bounding_box()["y"] for selector in order]
        assert positions == sorted(positions)
        assert page.locator('[data-a="apply-suggest"]').bounding_box()["y"] < page.viewport_size["height"]
        page.evaluate("""() => {
          window.origWS = panel._ws;
          panel._ws = async (name,...args) => {
            if (name === "cell_save") return {};
            if (name === "cells") {
              await new Promise(resolve=>window.finishReload=resolve);
              return {cells:panel._cells,active:{}};
            }
            return origWS.call(panel,name,...args);
          };
        }""")
        save = page.locator('[data-a="save"]')
        save.scroll_into_view_if_needed()
        top = page.evaluate("panel.scrollTop")
        save.click()
        page.wait_for_function("typeof window.finishReload === 'function'")
        assert abs(page.evaluate("panel.scrollTop") - top) <= 1
        assert page.locator('[data-e="note"]').evaluate("e => !!e.closest('[inert]')")
        page.evaluate("()=>{finishReload();delete window.finishReload}")
        notice = page.locator("#feedback").filter(has_text="AA01 gespeichert")
        notice.wait_for()
        assert abs(page.evaluate("panel.scrollTop") - top) <= 1
        assert page.locator('[data-e="note"]').evaluate("e => !e.closest('[inert]')")
        box = notice.bounding_box()
        assert 0 <= box["y"] < page.viewport_size["height"] - box["height"]
        page.evaluate("()=>{panel._ws=origWS;delete window.origWS}")
        page.locator('[data-a="back"]').first.click()
        assert abs(page.evaluate("panel.scrollTop") - list_top) <= 1
    page.evaluate("()=>{delete cell.suggest_capacity;delete cell.last_test;delete window.longPreview}")


def grouping(page):
    page.evaluate("""() => {
      const row = (model,n,level,cycles)=>({...cell,code:model+n,model,model_label:model+" Test",level,cycles});
      window.groupRows=[row("AA",1,"normal",5),row("AA",2,"limited",1),row("AA",3,"check",7),
        row("AA",4,"retire",8),row("AA",5,"unknown",9),row("AAA",1,"normal",2)];
      groupRows.forEach((c,i)=>c.suggest_capacity=i===0?2700:null);
      panel._cells=groupRows;
      panel._render();
    }""")
    def button(a):
        return page.locator(f'[data-a="{a}"]:visible')

    def visible():
        return page.evaluate("panel._visible")

    assert page.locator(".capacity-hint:visible").all_text_contents() == ["Kapazitätsvorschlag · 2700 mAh"]
    page.evaluate("()=>{groupRows[0].suggest_capacity=null;panel._render()}")
    assert page.locator(".capacity-hint").count() == 0
    head = button("group-toggle")
    assert head.count() == 2
    assert head.first.locator(".count").all_text_contents() == ["1"] * 5
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
    page.locator("#sort-key").select_option("cycles")
    assert visible() == ["AA2", "AA1", "AA3", "AA4", "AA5", "AAA1"]
    button("pick").first.click()
    head.first.press("Enter")
    assert head.first.get_attribute("aria-expanded") == "false"
    assert head.first.locator(".count").all_text_contents() == ["1"] * 5
    assert visible() == ["AAA1"]
    button("pick-all").click()
    button("bulk-del").click()
    assert "ausgeblendete Akku" in page.get_by_role("alert").inner_text()
    assert page.evaluate("panel._bulkConfirm") == ["AA2","AAA1"]
    button("groups-close").click()
    assert not button("bulk-del-yes").count() and not visible()
    button("bulk-clear").click()
    search = page.locator('[data-f="q"]')
    search.fill("AA2")
    assert visible() == ["AA2"]
    search.fill("")
    assert not visible()
    page.locator('[data-f="state"]').select_option("untested")
    assert len(visible()) == 6
    page.locator('[data-f="state"]').select_option("")
    assert not visible()
    button("group-view").click()
    assert not head.count() and visible()[:2] == ["AA2","AAA1"]
    page.evaluate("async()=>{await panel._groupWrite; await panel._load()}")
    assert not head.count()
    page.evaluate("async()=>{window.account=2; await panel._load()}")
    assert head.count() == 1 and visible() == ["AA01"]
    page.evaluate("async()=>{window.account=1; await panel._load()}")
    button("group-view").click()
    assert not visible()
    button("groups-open").click()
    assert visible() == ["AA01"]
    page.evaluate("window.sortFail=true")
    head.first.click()
    page.get_by_text("Ansicht nicht gespeichert", exact=False).wait_for()
    page.evaluate("window.sortFail=false")
    button("groups-open").click()
    page.locator("#sort-key").select_option("code")
    assert page.evaluate("!commands.some(m=>m.details)")


def sorting(page):
    page.evaluate("""() => {
      const row = (code,model_label,level,ir_mohm,mah,nominal_mah,cycles,last_used) =>
        ({...cell,code,model_label,level,ir_mohm,last_test:{mah,ts:123},nominal_mah,cycles,last_used});
      window.sortRows=[
        row("AA10","B","normal",10,1700,2000,3,200),
        row("AA2","A","retire",30,1800,3000,0,500),
        {...cell,code:"AA20",model_label:"C",level:"unknown",last_test:{mah:100,estimated:true}}
      ];
      panel._cells=sortRows;
      panel._render();
    }""")
    select = page.locator("#sort-key")
    arrow = page.locator('[data-a="direction"]')
    assert select.input_value() == "code"
    for key, first in dict(code="AA2",model="AA2",level="AA2",ir="AA10",
                           mah="AA10",pct="AA20",cycles="AA2",used="AA10").items():
        select.select_option(key)
        assert page.evaluate("panel._visible[0]") == first, key
        arrow.click()
        order = page.evaluate("panel._visible")
        assert order[0] != first, key
        if key in ("level", "ir", "mah", "cycles", "used"):
            assert order[-1] == "AA20", key
        arrow.click()
    arrow.click()
    page.evaluate("async()=>{await panel._sortWrite; await panel._load()}")
    assert select.input_value() == "used" and "Absteigend" in arrow.inner_text()
    page.evaluate("async()=>{window.account=2; await panel._load()}")
    assert select.input_value() == "code" and "Aufsteigend" in arrow.inner_text()
    page.evaluate("async()=>{window.account=1; await panel._load()}")
    assert select.input_value() == "used" and "Absteigend" in arrow.inner_text()
    page.evaluate("window.sortFail=true")
    select.select_option("cycles")
    page.get_by_text("Sortierung nicht gespeichert", exact=False).wait_for()
    page.evaluate("window.sortFail=false")
    select.select_option("code")
    arrow.click()
    assert page.evaluate("!commands.some(m=>m.details)")


def plot_check(page):
    legend = page.get_by_text("Symbole und Status erklären", exact=True)
    legend.focus()
    page.keyboard.press("Enter")
    assert legend.evaluate("el=>el.parentElement.open")
    legend.click()
    page.evaluate("""async () => {
      const t = 1700000000;
      panel._cells[0].tests = [{ts:t, mah:1830, estimated:true}];
      const ws = panel._ws;
      panel._ws = (key, data) => key === 'cell_resistance'
        ? Promise.resolve({cell:panel._cells[0],values:[42],dates:[t]}) : ws(key,data);
      await panel._openEditor("AA01");
    }""")
    plot = page.locator("#health-plot")
    assert plot.locator("circle").count() == 2
    assert "1830 mAh (geschätzt) · 42 mΩ" in plot.inner_text()
    assert plot.locator("rect").count() == 0
    page.evaluate("""() => {
      const t = 1700000000;
      panel._edit.resistance = {values:[42,101,44,47],dates:[t,t+86400,t+259200,t+345600]};
      panel._render();
    }""")
    assert "Median 47 mΩ" in plot.inner_text()
    assert "82,5" in plot.inner_text() and "82.5" not in plot.inner_text()  # axis
    plot.locator('[data-a="plot-prev"]').click()
    assert "Median 44 mΩ" in plot.inner_text()
    plot.locator('circle').first.click(force=True)
    assert "1830 mAh" in plot.inner_text()
    plot.locator('[data-series="hideCap"]').click()
    assert "1830 mAh" not in plot.inner_text()
    plot.locator('[data-series="hideIR"]').click()
    assert not plot.locator("svg").count()
    plot.locator('[data-series="hideCap"]').click()
    assert "1830 mAh" in plot.inner_text()
    page.evaluate("""() => {
      panel._edit.resistance = {values:[42,100,44,47],dates:[]};
      const cell=panel._edit.cell=structuredClone(panel._edit.cell);
      cell.suggest_capacity=null;
      cell.advice={level:"unknown",chemistry:"ni",nominal:1900,limit:75,percent:96.3,ir_count:4,
        required:2,rise_pct:50,type_pct:50,peer_limit:60,peer_median:40,hits:1};
      cell.last_test=cell.tests[0];
      cell.tests[0].conditions={charge_ma:950};
      cell.tests[0].source="breakin";
      panel._render();
    }""")
    positions = [page.locator(css).bounding_box()["y"] for css in
                 ("#health-plot", "#advice", '[data-e="nominal_mah"]', '[data-e="capacity_mah"]')]
    assert positions == sorted(positions)
    assert not page.locator('[data-a="apply-suggest"]').count()
    assert "4 ohne Datum" in plot.inner_text()
    assert "Laden 950 mA" in plot.inner_text()
    assert "(Break-in) · " in page.locator("#advice").inner_text()
    assert "Typgrenze 60 mΩ" in plot.inner_text()
    assert "Bewertung noch nicht möglich" in page.locator("#advice").inner_text()
    assert page.locator("#advice").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    assert plot.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    page.locator('[data-a="back"]').first.click()


def run():
    with sync_playwright() as pw:
        for engine, width, height, panel in reversed(DEVICES):
            browser = getattr(pw, engine).launch(executable_path=which("chromium") if engine == "chromium" else None)
            print(engine, width, height, flush=True)
            opts = dict(viewport=dict(width=width, height=height), has_touch=width != 1920, is_mobile=engine == "webkit")
            page = browser.new_page(**opts)
            try:
                check(page, panel, width)
                if width == 480:
                    assert page.evaluate("document.documentElement.scrollHeight <= innerHeight")
                    page.close()
                    page = browser.new_page(**opts)
                    check(page, False, width, four_slots=True)
                if panel:
                    page.close()
                    page = browser.new_page(**opts)
                    form_errors = []
                    page.on("pageerror", lambda error: form_errors.append(str(error)))
                    setup(page)
                    plot_check(page)
                    forms(page)
                    assert not form_errors, form_errors
            except Exception:
                page.screenshot(path="browser-failure.png")
                raise
            finally:
                browser.close()


if __name__ == "__main__":
    run()
