"""Additional positive-only transfer check, without changing the photo rule."""

import csv, zipfile, hashlib, json, collections
from pathlib import Path
from playwright.sync_api import sync_playwright
import server

root = Path(__file__).resolve().parent
script = root / "site/findings.js"
rule = hashlib.sha256(script.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
assert (
    rule == json.loads((root / "docs/binary-benchmark.json").read_text())["rule_sha256"]
)
server.setup()
client = server.app.test_client()
responses = []
excluded = 0
with (
    zipfile.ZipFile(root / "data/raw/dent.part") as z,
    (root / "data/raw/screened-candidates.csv").open(encoding="utf8") as f,
):
    for r in csv.DictReader(f):
        p = r["file"]
        if r["source"] != "dent" or p.split("/")[0] not in ("test", "valid"):
            continue
        annotation = str(
            Path(p.replace("/images/", "/labels/")).with_suffix(".txt")
        ).replace("\\", "/")
        if annotation not in z.namelist() or not any(
            l.split()[0] == "0"
            for l in z.read(annotation).decode().splitlines()
            if l.strip()
        ):
            excluded += 1
            continue
        raw = z.read(p)
        assert hashlib.sha256(raw).hexdigest() == r["sha256"]
        a = client.post("/analyse", data=raw, headers={"X-Nightshift": "local"}).json
        assert a["extra"]["run"] == "damage-v2" and a["detector"]
        responses.append(a)
        if len(responses) % 50 == 0:
            print(len(responses), flush=True)
with sync_playwright() as w:
    b = w.chromium.launch(channel="chrome")
    p = b.new_page()
    p.add_script_tag(path=script)
    results = p.evaluate("rows=>rows.map(finding)", responses)
    b.close()
report = {
    "rule_sha256": rule,
    "screened_test_and_valid_with_dent": len(results),
    "excluded_no_annotation": excluded,
    "answers": dict(collections.Counter(x["status"] for x in results)),
    "named_dent": sum("dent" in x["labels"] for x in results),
}
print(report)
(root / "docs/minor-dent-check.json").write_text(json.dumps(report, indent=2) + "\n")
