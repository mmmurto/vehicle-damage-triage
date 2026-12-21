"""Replay the v2 development panel through the current view gate, without using old responses."""

import collections
import json
import sys

from playwright.sync_api import sync_playwright

import server
from benchmark_answers import BASE, source

server.setup()
client = server.app.test_client()
responses = []
groups = []
for i, (group, raw) in enumerate(source()):
    response = client.post(
        "/analyse?mode=exterior", data=raw, headers={"X-Nightshift": "local"}
    )
    assert response.status_code == 200
    responses.append(response.json)
    groups.append(group)
    if i % 100 == 0:
        print(i, flush=True)
assert len(responses) == 673
with sync_playwright() as w:
    b = w.chromium.launch(channel="chrome")
    p = b.new_page()
    for file in ["findings.js", "assessment.js"]:
        p.add_script_tag(path=BASE / "site" / file)
    statuses = p.evaluate(
        'rows=>rows.map(x=>x.blocked?"blocked":assessment([x],[],[]).category)',
        responses,
    )
    b.close()
report = {}
for group in ["clean", "damage"]:
    rows = [
        (r, status) for g, r, status in zip(groups, responses, statuses) if g == group
    ]
    report[group] = {
        "photos": len(rows),
        "routed": dict(collections.Counter(r["view"] for r, s in rows)),
        "visible_results": dict(collections.Counter(s for r, s in rows)),
        "arch_cues": sum(bool(r.get("cues", {}).get("arch")) for r, s in rows),
        "displaced_cues": sum(
            bool(r.get("cues", {}).get("displaced")) for r, s in rows
        ),
        "rear_cues": sum(bool(r.get("cues", {}).get("rear")) for r, s in rows),
    }
print(report)
if "--v4" in sys.argv:
    (BASE / "docs/view-v4-final.json").write_text(json.dumps(report, indent=2) + "\n")
