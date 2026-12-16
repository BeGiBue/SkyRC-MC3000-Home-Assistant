"""Regression tests for the first click and form state, with no live HA."""
from shutil import which
from playwright.sync_api import sync_playwright


def forms(page):
    def action(name):
        return page.locator(f'[data-a="{name}"]:visible').first

    def field(name):
        return page.locator(f'[data-s="{name}"]')

    action("series").click()
    field("model").select_option("AAA")
    field("start").fill("12")
    field("count").fill("3")
    assert page.locator("#range").inner_text() == "AAA12 bis AAA14"
    field("note").fill("Serie eins")
    assert field("note").evaluate("el => el.matches(':focus')")
    button = action("series-save")
    if page.evaluate("navigator.maxTouchPoints"):
        button.tap()
    else:
        button.click()
    assert page.evaluate("calls") == [["cell_series", dict(
        model="AAA", start=12, count=3, nominal_mah=750, note="Serie eins")]]
    assert button.is_disabled()
    page.evaluate("rejectSave(new Error('Testfehler'))")
    page.get_by_text("Testfehler", exact=True).wait_for()
    assert field("note").input_value() == "Serie eins"
    button.press("Enter")
    assert page.evaluate("calls.length") == 2
    page.evaluate("resolveSave({codes:['AAA12','AAA13','AAA14']})")
    action("single").click()
    field("note").fill("Einzel")
    button.dblclick()
    assert page.evaluate("calls.length") == 3
    assert page.evaluate("calls[2][1].count") == 1
    page.evaluate("resolveSave({codes:['AA02']})")
    action("edit").click()
    action("no-suggest").click()
    assert page.evaluate("calls.at(-1)") == [
        "cell_decline_capacity", {"code": "AA01", "ts": 1700000000.25, "mah": 1600}
    ]
    page.evaluate("rejectSave(new Error('Bitte erneut versuchen'))")
    page.get_by_text("Bitte erneut versuchen").wait_for()
    action("no-suggest").click()
    page.evaluate("resolveSave()")
    page.locator('[data-a="no-suggest"]').wait_for(state="detached")
    action("back").click()
    action("edit").click()
    assert not action("no-suggest").count()
    capacity = page.locator('[data-e="capacity_mah"]')
    capacity.fill("1500")
    note = page.locator('[data-e="note"]')
    note.click()
    assert note.evaluate("el => el.matches(':focus')")
    page.wait_for_function("panel.shadowRoot.querySelector('[data-sum=\"charge\"]')?.textContent === '750 mA'")
    note.fill("Erhalten")
    action("save").click()
    assert page.evaluate("calls.at(-1)[1].note") == "Erhalten"


def setup(page):
    page.set_default_timeout(3500)
    page.set_content('<meta name="viewport" content="width=device-width">')
    page.add_script_tag(path="custom_components/skyrc_mc3000/frontend/mc3000-panel.js", type="module")
    page.evaluate("""async () => {
      await customElements.whenDefined("mc3000-panel");
      const p = window.panel = document.createElement("mc3000-panel");
      document.body.append(p);
      p._tab = "cells";
      p._cfg = {types: [{key:"AA", label:"AA", mah:1900, chemistry:"ni"},
                        {key:"AAA", label:"AAA", mah:750, chemistry:"ni"}]};
      p._cells = [{model:"AA", code:"AA01", nominal_mah:1900, capacity_mah:1900,
                   suggest_capacity:1600,last_test:{ts:1700000000.25,mah:1600}}];
      window.calls = [];
      p._ws = async (action, data) => {
        if (action === "cell_resistance") return {cell:p._cells.find(c=>c.code===data.code),values:[], dates:[]};
        if (action === "cell_preview") return {charge:{label:"Laden",summary:`${data.capacity_mah/2} mA`}};
        calls.push([action, data]);
        return new Promise((ok,fail) => { window.resolveSave=ok; window.rejectSave=fail; });
      };
      p._load = async () => p._render();
      p._render();
    }""")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        for width in (360, 390, 1280, 1920):
            page = browser.new_page(viewport={"width": width, "height": 844}, has_touch=width < 800)
            setup(page)
            forms(page)
            page.close()
            print(width, "OK")
        browser.close()
