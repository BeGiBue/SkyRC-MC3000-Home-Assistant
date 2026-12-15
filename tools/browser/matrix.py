"""Simulated Home Assistant browser checks. Run from repository root."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright
from check_forms import setup, forms
from touch import touch_flow

ROOT = Path("custom_components/skyrc_mc3000/frontend")
DEVICES = [
    ("chromium", 390, 844, True), ("chromium", 1920, 1080, True),
    ("chromium", 480, 800, False), ("webkit", 402, 874, True),
    ("webkit", 375, 812, False), ("webkit", 1376, 1032, True),
]


def route(request):
    name = request.request.url.split("/")[-1]
    if name == "test":
        return request.fulfill(content_type="text/html", body="""<!doctype html>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>body{margin:0; color-scheme:light dark}</style>
        <script type="module" src="mc3000-card.js"></script>
        <script type="module" src="mc3000-panel.js"></script>""")
    if name in ("mc3000-card.js", "mc3000-panel.js", "mc3000-manual.js"):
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
    for action in ("cut", "unlock"):
        button.wait_for(state="visible")
        box = button.evaluate("el => el.getBoundingClientRect().toJSON()")
        hit("emergency")
        target = confirm.bounding_box()
        assert target["y"] > box["y"] + box["height"] + 24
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
        hit("stop")
        hit("stopyes")
        page.evaluate("state.slots[0].status.is_working=false; emit()")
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
      }
      emit();
    }""")
    hit("sel", '[data-slot="1"]')
    assert page.locator('[data-a="pad"]').is_disabled()
    hit("stop-selected")
    page.get_by_text("Schacht 2 (AA02) wirklich stoppen?").wait_for()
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
    page.locator('[data-a="stop-selected"]').wait_for()
    fits()
    if not panel:
        return
    page.evaluate("""() => {
      document.body.replaceChildren();
      commands.length = 0;
      window.panel = document.createElement('mc3000-panel');
      document.body.append(panel);
      hass.language="en-US";
      panel.hass=hass;
    }""")
    def tab(key):
        hit("tab", f'[data-k="{key}"]')
        fits()

    page.wait_for_function("listeners.size===1 && subscription.panel")
    assert page.evaluate(r"commands.every(m=>/\/(logs|curve)$/.test(m.type))")
    hit("emergency")
    page.keyboard.press("Escape")
    assert not confirm.is_visible()
    tab("types")
    page.locator('[data-t="0.label"]').fill("Testtyp")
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
    hit("rules-save")
    assert page.evaluate("commands.find(m=>m.rules).rules.ni_charge_c") == 0.4
    tab("settings")
    page.locator("summary").filter(has_text="Akkuchemien").click()
    hit("settings-save")
    assert page.evaluate("commands.some(m=>m.settings)")
    tab("rem")
    page.get_by_text("Test fällig", exact=False).first.wait_for()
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
      cell.overrides = {charge:{charge_ma:730}};
    }""")
    assert page.locator('[data-e="note"]').input_value() == "Bleibt erhalten"
    page.evaluate("lifecycle.dispatchEvent(new Event('ready'))")
    page.wait_for_function("panel._edit.capacity_mah === 1700")
    assert page.evaluate("panel._edit.overrides.charge.charge_ma") == 730
    page.evaluate("async () => { cell.note='Desktop'; await panel._load(true); }")
    assert page.locator('[data-a="save"]').is_disabled()
    assert page.get_by_role("alert").count()
    page.wait_for_function("commands.filter(m=>m.type.endsWith('/cell_resistance')).length>=2")
    assert page.locator('[data-e="note"]').input_value() == "Bleibt erhalten"
    hit("back")
    page.evaluate("commands.length = 0")
    tab("manual")
    page.locator("#query").wait_for()
    assert page.locator("#book .sfold").count() == 9
    assert page.locator("#book details details").count() >= 50
    page.locator("#query").fill("Messwerte und Diagramme")
    page.locator("#book figure button:visible").first.click()
    page.locator("#zoom[open] svg").wait_for()
    page.locator("#zoom button").click()
    page.locator("#query").fill("Innenwiderstand")
    page.locator("#book details details:visible").first.wait_for()
    assert page.evaluate("commands.length") == 0
    tab("cells")
    assert page.evaluate("commands.some(m=>m.compact) && !commands.some(m=>m.details)")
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


def plot_check(page):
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
      panel._edit.resistance = {values:[42,100,44,47],dates:[t,t+86400,t+259200,t+345600]};
      panel._render();
    }""")
    assert "Median 47 mΩ" in plot.inner_text()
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
