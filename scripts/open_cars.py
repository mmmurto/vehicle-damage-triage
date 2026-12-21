"""Fetch Open Images passenger-car candidates (not negative labels)."""

import csv, subprocess, concurrent.futures
from pathlib import Path

raw = Path(__file__).resolve().parents[1] / "data/raw"
out = raw / "open_cars"
out.mkdir(exist_ok=True, parents=True)


def get(url, path):
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        subprocess.run(
            ["curl", "-qfsSL", "--max-time", "60", "-o", str(tmp), url], check=True
        )
        tmp.replace(path)
    return path


def rows(key):
    path = get("https://storage.googleapis.com/openimages/" + key, raw / Path(key).name)
    with path.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)


ids = {
    r["ImageID"]
    for r in rows("v5/validation-annotations-bbox.csv")
    if r["LabelName"] == "/m/0k4j"
    and all(
        r[k] == "0"
        for k in ["IsOccluded", "IsTruncated", "IsGroupOf", "IsDepiction", "IsInside"]
    )
    and (float(r["XMax"]) - float(r["XMin"])) * (float(r["YMax"]) - float(r["YMin"]))
    > 0.30
}
selected = [
    r
    for r in rows("2018_04/validation/validation-images-with-rotation.csv")
    if r["ImageID"] in ids
    and r["License"] == "https://creativecommons.org/licenses/by/2.0/"
]
with (raw / "candidate_credits.csv").open("w", encoding="utf8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(selected[0]))
    writer.writeheader()
    writer.writerows(selected)


def fetch(r):
    key = r["ImageID"] + ".jpg"
    try:
        get("https://open-images-dataset.s3.amazonaws.com/validation/" + key, out / key)
    except subprocess.CalledProcessError:
        return False
    return True


with concurrent.futures.ThreadPoolExecutor(5) as pool:
    print(sum(pool.map(fetch, selected)), "of", len(selected), "retrieved")
