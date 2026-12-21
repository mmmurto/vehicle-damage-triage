"""Pass local paths to a detached/scuffed rear view and an ordinary engine bay. No uploads saved."""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

rear, engine = [Path(x).resolve() for x in sys.argv[1:]]
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    p = browser.new_page(reduced_motion="reduce")
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto("http://127.0.0.1:8765/")
    p.set_default_timeout(20000)

    def check(files, angles):
        p.set_input_files("#file", files)
        for i, angle in enumerate(angles):
            p.locator("#thumbs select").nth(i).select_option(angle)
        p.click("#run")
        p.wait_for_selector("#run:enabled")
        assert p.is_visible("#review"), p.inner_text("#msg")
        return p.evaluate("()=>report")

    for angle in ["Left", "Rear", "Unknown"]:
        r = check([rear], [angle])
        assert r["category"].startswith("Yes") and r["findings"][0]["status"] == "yes"
        assert (
            "possible displaced rear bumper cover" in r["findings"][0]["labels"]
            and "possible bumper scuff" in r["findings"][0]["labels"]
        )
        assert p.locator(
            "#matches .zone"
        ).count() > 0 and "No clear damage detected" not in p.inner_text("#matches")
    print("Bumper:", r["reason"])
    for angle in ["Engine", "Unknown"]:
        e = check([engine], [angle])
        a = e["views"][0]
        assert (
            a["view"] == "engine"
            and not a["detector"]
            and not a["boxes"]
            and not a["extra"]
            and e["findings"][0]["status"] == "no"
        )
    print("Engine:", e["category"])
    p.locator("#thumbs select").first.select_option("Engine")
    assert p.is_hidden("#review")
    for files, angles in [
        ([rear, engine], ["Left", "Engine"]),
        ([engine, rear], ["Engine", "Rear"]),
    ]:
        r = check(files, angles)
        assert (
            r["category"].startswith("Yes")
            and "displaced rear bumper" in r["reason"]
            and r["uniquePhotos"] == 2
        )
        with p.expect_download() as dl:
            p.click("#save")
        data = json.loads(dl.value.path().read_text())
        assert (
            data["findings"] == r["findings"]
            and [a["angle"] for a in data["views"]] == angles
        )
    p.set_input_files("#file", rear)
    p.locator("#thumbs select").first.select_option("Engine")
    p.click("#run")
    p.wait_for_selector("#reroute:visible")
    p.click("#reroute")
    p.wait_for_selector("#review:visible")
    assert "displaced rear bumper" in p.inner_text("#matches")
    p.set_input_files("#file", engine)
    p.select_option("#mode", "cabin")
    p.click("#run")
    p.wait_for_selector("#reroute:visible")
    p.click("#reroute")
    p.wait_for_selector("#review:visible")
    assert "Engine bay" in p.inner_text("#result")
    p.set_viewport_size({"width": 390, "height": 844})
    assert (
        p.evaluate("document.documentElement.scrollWidth<=innerWidth") and not errors
    ), errors
    browser.close()
    print("Passed mixed order, export, mismatches and mobile layout")
