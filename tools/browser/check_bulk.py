"""Run from the repository root with Python Playwright and Chromium."""
from shutil import which

from playwright.sync_api import sync_playwright


def check(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 740}, has_touch=True)
    page.set_default_timeout(2500)
    page.set_content('<meta name="viewport" content="width=device-width">')
    page.add_script_tag(path="custom_components/skyrc_mc3000/frontend/mc3000-panel.js", type="module")
    page.evaluate("""async () => {
      await customElements.whenDefined("mc3000-panel");
      const p = window.panel = document.createElement("mc3000-panel");
      document.body.append(p);
      p._tab = "cells";
      p._cfg = {types: []};
      p._cells = Array.from({length:80}, (_,i) => ({code:"AA"+String(i+1).padStart(2,"0")}));
      window.calls = [];
      p._ws = async (action, data) => {
        calls.push([action, data.codes]);
        return {deleted:data.codes};
      };
      p._load = async () => {};
      p._render();
    }""")
    def button(action):
        return page.locator(f'[data-a="{action}"]:visible')

    def search(value):
        page.locator('[data-f="q"]').fill(value)
        page.locator('[data-f="q"]').dispatch_event("change")

    assert not button("bulk-del").count()
    button("pick").first.tap()
    button("bulk-del").tap()
    assert "Achtung" not in page.get_by_role("alert").inner_text()
    button("bulk-cancel").tap()
    search("AA02")
    button("bulk-del").tap()
    assert "ausgeblendete Akku" in page.get_by_role("alert").inner_text()
    button("bulk-cancel").tap()
    button("pick-all").tap()
    button("bulk-del").tap()
    assert "2 Akkus" in button("bulk-del-yes").inner_text()
    assert "Sichtbar AA02" in page.locator('[tabindex="0"]').filter(has_text="AA02").first.inner_text()
    button("pick-all").tap()
    assert not button("bulk-del-yes").count()
    button("pick-all").tap()
    button("bulk-del").tap()
    search("")
    assert not button("bulk-del-yes").count()
    button("pick-all").tap()
    search("AA02")
    button("bulk-del").tap()
    warning = page.get_by_role("alert")
    assert "79 ausgeblendeten" in warning.inner_text()
    box = warning.bounding_box()
    assert box["y"] >= 0 and box["y"] + box["height"] <= 740
    assert page.evaluate("calls") == []
    button("bulk-del-yes").tap()
    assert page.evaluate("calls") == [["cell_delete", [f"AA{i:02}" for i in range(1,81)]]]
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        for width in (360, 390, 1280, 1920):
            check(browser, width)
            print(width, "OK")
        browser.close()
