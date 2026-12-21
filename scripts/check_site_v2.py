"""Regression check of v2 features in the current Nightshift server in a clean Chrome profile, saving product screenshots only."""

from pathlib import Path
import json, hashlib
from playwright.sync_api import sync_playwright
from PIL import Image

root = Path(__file__).resolve().parents[1]
out = root / ".local/v4-regression"
out.mkdir(exist_ok=True, parents=True)
url = "http://127.0.0.1:8765/"
assert (
    hashlib.sha256(
        b"".join(
            (root / "site" / f).read_bytes().replace(b"\r\n", b"\n")
            for f in ("findings.js", "assessment.js")
        )
    ).hexdigest()
    == "91e93dc5e3d9b25c7199fcccfba17d9f02689345412ea149baccf61a8c2d8598"
)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    p = browser.new_page(
        viewport={"width": 1440, "height": 1050}, reduced_motion="reduce"
    )
    p.set_default_timeout(8500)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))

    def shot(name):
        p.screenshot(path=out / (name + ".png"))
        im = Image.open(out / (name + ".png"))
        im.thumbnail((560, 440))
        im.save(root / ".local" / (name + ".png"))

    p.goto(url, wait_until="networkidle")
    shot("01-workspace")
    for i, expected in enumerate(
        ["No clear damage detected", "Yes", "flat tire", "scratch"]
    ):
        p.click("#reset")
        p.locator("#cards button").nth(i).click()
        p.wait_for_selector("#result h3:visible")
        result = p.inner_text("#result")
        print(i, result[:100])
        assert expected in result and "Inspection required" not in result
        p.locator("#scan").evaluate("(e)=>e.scrollIntoView()")
        if i == 0:
            shot("02-convertible")
        if i == 1:
            shot("03-crash")
        if i == 2:
            assert "Do not drive" in result
            p.locator(".zones button").first.click()
            assert p.locator(".zone").first.is_hidden()
        with p.expect_download() as event:
            p.click("#save")
        report = json.loads(event.value.path().read_text())
        assert (
            report["views"][0]["extra"]["run"] == "damage-v2"
            and len(report["views"]) == 1
        )
    p.click("#reset")
    photos = root / "presentations/real-photo-v5/images"
    p.set_input_files("#file", [photos / "front_damage.jpg"] * 2)
    p.click("#run")
    p.wait_for_selector("#result h3:visible")
    assert "Repeated" in p.inner_text("#result")
    p.click("#inside")
    p.click("#run")
    p.wait_for_selector("#reroute:visible")
    assert "exterior view" in p.inner_text("#msg") and p.is_hidden("#review")
    p.set_input_files("#file", photos / "m4_roof_down.jpg")
    p.click("#run")
    p.wait_for_selector("#reroute:visible")
    p.locator("#scan").evaluate("e=>e.scrollIntoView()")
    shot("08-wrong-mode")
    p.click("#reroute")
    p.wait_for_selector("#review:visible")
    assert "No clear damage" in p.inner_text("#result")
    p.click("#reset")
    p.click("#outside")
    p.click("#about")
    p.click("#close")
    p.locator("#research").evaluate("e=>e.scrollIntoView()")
    shot("04-collection")
    p.goto(url + "site/lab.html")
    assert p.locator("tbody tr").count() >= 13
    shot("05-results")
    p.goto(url + "site/warning.html")
    print(p.inner_text("#count"))
    assert p.locator("#lights button").count() >= 8
    shot("06-symbols")
    p.fill("#query", "oil")
    p.locator("#lights button").first.click()
    assert "oil" in p.inner_text("#advice").lower()
    assert p.is_visible("#voice")
    p.goto(url + "site/garage.html")
    shot("07-garage")
    p.fill("#car", "Fixture")
    p.fill("#note", "Test entry")
    p.click("form button")
    p.reload()
    assert "Test entry" in p.inner_text("#entries")
    p.locator("#entries button").first.click()
    assert p.inner_text("#issues") == "0"
    p.once("dialog", lambda d: d.accept())
    p.click(".danger")
    assert p.inner_text("#cars") == "0"
    p.set_viewport_size({"width": 390, "height": 844})
    for path in ["", "site/garage.html", "site/lab.html", "site/warning.html"]:
        p.goto(url + path)
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), path
    assert not errors, errors
    browser.close()
    print("Website checks passed")
