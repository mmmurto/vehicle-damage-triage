"""Local-only tests: pass wheel, exposed rear, then at least one interior path. No images saved."""

import json
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

files = [Path(s).resolve() for s in sys.argv[1:]]
assert len(files) >= 3
with sync_playwright() as w:
    b = w.chromium.launch(channel="chrome")
    p = b.new_page(reduced_motion="reduce")
    p.set_default_timeout(12000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.add_init_script(
        """const realFetch=window.fetch;window.fetch=async(...args)=>{const r=await realFetch(...args);if(String(args[0]).startsWith('/analyse?'))window.lastResult=await r.clone().json();return r}"""
    )
    p.goto("http://127.0.0.1:8765/")

    def scan(button="#run"):
        with p.expect_response(lambda r: "/analyse?" in r.url) as event:
            p.click(button)
        assert event.value.ok
        p.wait_for_selector("#run:enabled")
        if p.is_visible("#reroute"):
            return p.evaluate("()=>window.lastResult")
        return p.evaluate("()=>answers[0]")

    for i, path in enumerate(files):
        expected = "exterior" if i < 2 else "cabin"
        p.select_option("#mode", "cabin" if i < 2 else "exterior")
        p.set_input_files("#file", path)
        rejected = scan()
        assert (
            rejected["blocked"]
            and rejected["view"] == expected
            and not rejected["boxes"]
            and rejected["extra"] is None
        )
        assert p.is_hidden("#review") and p.is_visible("#reroute")
        first = scan("#reroute")
        assert not first["blocked"]
        text = p.inner_text("#review")
        if i == 0:
            assert "Possible low ride height" in text and p.is_visible(".arch")
        if i == 1:
            assert "rear bumper cover" in text and "Movement may be possible" in text
        if i >= 2:
            assert "INTERIOR" in text and "broken trim" not in text
        for trial in range(4):
            if trial % 2:
                p.set_input_files("#file", path)
            assert scan() == first and p.inner_text("#review") == text
            assert p.inner_text("#count") == "1 / 8"
        with p.expect_download() as saved:
            p.click("#save")
        report = json.loads(saved.value.path().read_text())
        assert report["uniquePhotos"] == 1 and report["views"][0]["id"] == first["id"]
        if i < 2:
            if not p.locator("#optional").evaluate("e=>e.open"):
                p.click("#optional summary")
            p.locator("#checks input").nth(i + 8).check()
            assert "Do not drive" in p.inner_text("#result")
            assert scan() == first and "Do not drive" in p.inner_text("#result")
        if i < 2:
            original = Image.open(path).convert("RGB")
            for scale in (1, 0.8, 0.65, 0.5):
                buf = BytesIO()
                original.resize(tuple(round(scale * v) for v in original.size)).save(
                    buf, "JPEG", quality=87
                )
                p.set_input_files(
                    "#file",
                    {
                        "name": "test.jpg",
                        "mimeType": "image/jpeg",
                        "buffer": buf.getvalue(),
                    },
                )
                checked = scan()
                assert checked["cues"]["arch" if i == 0 else "rear"]
                assert checked["view"] == "exterior"
        print(i, expected, "matched 5/5; wrong mode blocked")
    p.click("#reset")
    p.click("#outside")
    p.set_input_files("#file", files[:2])
    p.click("#run")
    p.wait_for_selector("#review:visible")
    assert p.locator("#matches section").count() == 2
    p.check("#append")
    p.set_input_files("#file", files[2])
    p.click("#run")
    p.wait_for_selector("#run:enabled")
    assert "Photo 3" in p.inner_text("#msg") and p.is_hidden("#review")
    assert not errors, errors
    b.close()
print("Mixed batch, case separation and user safety overrides passed")
