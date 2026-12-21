"""Run against the live local website. Captures only the test browser content."""

from playwright.sync_api import sync_playwright
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parents[1]
out = root / "docs/evidence"
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True)
    p = b.new_page(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto("http://127.0.0.1:8765/", wait_until="networkidle")

    def capture(name):
        p.screenshot(path=out / (name + ".png"))
        im = Image.open(out / (name + ".png"))
        im.thumbnail((760, 580))
        im.save(root / ".local" / (name + ".png"))

    capture("01-start")
    for n in [0, 1, 2, 3]:
        p.locator("#cards button").nth(n).click()
        p.wait_for_selector("#review:visible", timeout=10000)
        assert "Inspection required" in p.inner_text("#result")
        print(p.inner_text("#matches"))
        if n == 0:
            capture("02-convertible")
        if n in [1, 2]:
            p.locator("#checks input").nth(2 if n == 1 else 0).check()
            assert "Do not drive" in p.inner_text("#result")
            if n == 1:
                capture("03-roof")
        with p.expect_download() as dl:
            p.click("#save")
        assert dl.value.suggested_filename.endswith(".json")
    p.click("#reset")
    assert p.is_disabled("#run")
    example = root / "presentations/real-photo-v5/images/m4_roof_down.jpg"
    p.set_input_files("#file", [example] * 4)
    for i, angle in enumerate(["Front", "Rear", "Left", "Right"]):
        p.locator("#thumbs select").nth(i).select_option(angle)
    p.click("#run")
    p.wait_for_selector("#review:visible")
    for i in (7, 8):
        p.locator("#checks input").nth(i).check()
    assert "Repeated photo" in p.inner_text("#result")
    p.click("#reset")
    # A scripted fixture exercises decision logic only; not an ML test or screenshot.
    seq = iter(range(4))

    def fixture(route):
        route.fulfill(
            json={"match": "Car exterior", "id": str(next(seq)), "warnings": []}
        )

    p.route("**/analyse", fixture)
    p.set_input_files("#file", [example] * 4)
    for i, angle in enumerate(["Front", "Rear", "Left", "Right"]):
        p.locator("#thumbs select").nth(i).select_option(angle)
    p.click("#run")
    p.wait_for_selector("#review:visible")
    for i in (7, 8):
        p.locator("#checks input").nth(i).check()
    assert "Low visible concern" in p.inner_text("#result")
    p.locator("#checks input").nth(5).check()
    assert "Inspection required" in p.inner_text("#result")
    p.locator("#checks input").nth(0).check()
    assert "Do not drive" in p.inner_text("#result")
    p.click("#reset")
    p.unroute("**/analyse", fixture)
    p.locator("#research").scroll_into_view_if_needed()
    capture("05-research")
    p.set_viewport_size({"width": 390, "height": 840})
    p.evaluate("scrollTo(0,0)")
    capture("04-mobile")
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.set_viewport_size({"width": 1440, "height": 1000})
    p.goto("http://127.0.0.1:8765/site/lab.html")
    assert p.locator("tbody tr").count() == 7
    capture("06-results")
    assert not errors, errors
    b.close()
