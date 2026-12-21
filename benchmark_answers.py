"""Replay exactly the per-photo UI rule using a browser. No hand-labelled actions."""

import csv, json, hashlib, zipfile, io
import pyarrow.parquet as pq
from playwright.sync_api import sync_playwright
import server
from pathlib import Path

BASE = Path(__file__).resolve().parent
C = BASE / ".local"
CONTROL_SHA = "22c54046e4beaeb01d4a6daa72a39c5af50feda6850dbf2b0f784cabf865ccaa"


def source():
    with zipfile.ZipFile(BASE / "data/raw/vehide.part") as z:
        data = json.loads(z.read("annotations/coco_train.json"))
        damaged = {a["image_id"] for a in data["annotations"]}
        for row in data["images"]:
            if row["file_name"].startswith("02012020_") and row["id"] in damaged:
                yield "damage", z.read("train_images/" + row["file_name"])
    path = C / "controls.parquet"
    with path.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == CONTROL_SHA
    with (C / "b-test1000-test1000.csv").open(encoding="utf8") as f:
        ids = {
            int(r["image_url_or_ref"].split("row=")[1]): r["md5_clean"]
            for r in csv.DictReader(f)
            if r["split"] == "clean"
        }
    assert len(ids) == 112
    start = 0
    for batch in pq.ParquetFile(path).iter_batches(batch_size=64, columns=["image"]):
        for i, record in enumerate(batch.column(0)):
            if start + i in ids:
                raw = record.as_py()["bytes"]
                assert hashlib.md5(raw).hexdigest() == ids[start + i]
                yield "clean", raw
        start += batch.num_rows


def evaluate():
    server.setup()
    client = server.app.test_client()
    cache = C / "binary-cache"
    cache.mkdir(exist_ok=True)
    inputs = []
    seen = set()
    targets = []
    for i, (label, raw) in enumerate(source()):
        key = hashlib.sha256(raw).hexdigest()
        assert key not in seen
        seen.add(key)
        dest = cache / (key + ".json")
        if not dest.exists():
            reply = client.post("/analyse", data=raw, headers={"X-Nightshift": "local"})
            assert reply.status_code == 200, reply.status_code
            assert reply.json["detector"] and reply.json["extra"]["run"] == "damage-v2"
            dest.write_text(json.dumps(reply.json))
        targets.append(label)
        inputs.append(json.loads(dest.read_text()))
        if i % 50 == 0:
            print(i, flush=True)
    assert targets.count("damage") == 561 and targets.count("clean") == 112
    script = BASE / "site/findings.js"
    with sync_playwright() as w:
        browser = w.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.add_script_tag(path=script)
        decisions = page.evaluate("rows=>rows.map(x=>finding(x).status)", inputs)
        browser.close()
    table = {
        k: {
            v: sum(t == k and a == v for t, a in zip(targets, decisions))
            for v in ["yes", "no", "retry"]
        }
        for k in ["damage", "clean"]
    }
    report = dict(
        table=table,
        rule_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
        controls_sha256=CONTROL_SHA,
        manifest_sha256=hashlib.sha256(
            (C / "b-test1000-test1000.csv").read_bytes()
        ).hexdigest(),
    )
    print(report)
    (BASE / "docs/binary-benchmark.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    evaluate()
