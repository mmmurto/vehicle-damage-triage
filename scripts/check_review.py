"""Simulated UI smoke test. No reference labels saved or attributed to real reviewers."""

from playwright.sync_api import sync_playwright
from agreement import parse, compare
from pathlib import Path

root = Path(__file__).resolve().parents[1]
photo = root / "presentations/real-photo-v5/images/suv_roof_crush.jpg"
assert compare({"a": 0, "b": 1}, {"a": 0, "b": 1})["cohens_kappa"] == 1
assert compare({"a": 0, "b": 1}, {"a": 1, "b": 0})["cohens_kappa"] == -1
assert compare({"a": 0}, {"a": 0})["cohens_kappa"] is None
assert compare({"a": 3}, {"a": 0})["both_in_scope"] == 0
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    p = browser.new_page(viewport={"width": 1440, "height": 1080})
    errors = []
    requests = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: requests.append(r.method))
    p.goto("http://127.0.0.1:8765/site/review.html")
    p.set_input_files("#images", photo)
    p.wait_for_selector("#add:enabled")
    p.screenshot(path=root / "docs/evidence/07-review.png", full_page=True)
    p.fill("#reviewer", "TEST")
    p.select_option("#views", "Incomplete")
    p.select_option("#action", "Low visible concern")
    p.fill("#reason", "TEST ONLY")
    p.fill("#evidence", "TEST ONLY")
    p.click("#add")
    assert "requires" in p.inner_text("#error")
    p.select_option("#action", "Inspection required")
    p.click("#add")
    p.set_input_files("#images", photo)
    p.locator('#note').filter(has_text='already').wait_for(timeout=5000)
    with p.expect_download() as event:
        p.click("#export")
    reviewer, labels = parse(event.value.path())
    assert reviewer == "TEST" and list(labels.values()) == [1]
    assert not errors and "POST" not in requests
    browser.close()
print("Review and agreement fixtures passed")
