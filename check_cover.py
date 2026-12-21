"""Paired development replay: compare generic rear-cover evidence with the corner-only build."""

import collections
import io
import json

from PIL import Image, ImageOps
from playwright.sync_api import sync_playwright

import detail
import server
from benchmark_answers import BASE, source
from check_corners import candidates


def group_cases():
    for group, raw in source():
        with Image.open(io.BytesIO(raw)) as src:
            im = ImageOps.exif_transpose(src).convert("RGB")
        im.thumbnail((1600, 1600))
        yield group, im
    for _, im in candidates():
        yield "bumper", im


if __name__ == "__main__":
    server.setup()
    rows = []
    groups = collections.Counter()
    for i, (group, im) in enumerate(group_cases()):
        groups[group] += 1
        s = server.detail_reader.scores(im)
        if detail.cover_candidate(im, s):
            # Only this subset can change; compare identical image, mode, and classifier weights.
            current = server.analyse(im)
            if current.get("cues", {}).get("cover_only"):
                prior = {
                    **current,
                    "cues": {**current["cues"], "rear": False, "cover_only": False},
                }
                rows.append((group, prior, current))
        if i % 100 == 0:
            print(i, flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        p = browser.new_page()
        for file in ["findings.js", "assessment.js"]:
            p.add_script_tag(path=BASE / "site" / file)
        updates = p.evaluate(
            "rows=>rows.map(([group,a,b])=>[group,assessment([a],[],[]).category,assessment([b],[],[]).category])",
            rows,
        )
        browser.close()
    result = {"scanned": dict(groups), "changes": updates}
    print(result)
    (BASE / "docs/cover-updates.json").write_text(json.dumps(result, indent=2) + "\n")
