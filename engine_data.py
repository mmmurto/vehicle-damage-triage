"""Collect private, attributed Open Images engine examples for view recognition, not engine health."""

import concurrent.futures
import csv
import hashlib
import io
import subprocess
import threading
from pathlib import Path

import requests
from PIL import Image

root = Path(__file__).resolve().parent
raw = root / "data/raw"
cache = root / ".local"
out = raw / "engine"
out.mkdir(exist_ok=True, parents=True)
local = threading.local()


def fetch(row):
    split, key = row["Subset"], row["ImageID"]
    path = out / (key + ".jpg")
    if not hasattr(local, "s"):
        local.s = requests.Session()
    for attempt in range(3):
        try:
            if path.exists():
                data = path.read_bytes()
            else:
                r = local.s.get(
                    f"https://open-images-dataset.s3.amazonaws.com/{split}/{key}.jpg",
                    timeout=(10, 25),
                )
                r.raise_for_status()
                data = r.content
            with Image.open(io.BytesIO(data), formats=["JPEG"]) as im:
                if min(im.size) < 200 or im.width * im.height > 25000000:
                    return None
                im.load()
            if not path.exists():
                path.write_bytes(data)
            return {**row, "sha256": hashlib.sha256(data).hexdigest()}
        except (requests.RequestException, OSError):
            pass
    return None


def rows(url, filename):
    if not filename.exists():
        subprocess.run(
            [
                "curl",
                "-qfsSL",
                "--retry",
                "3",
                "--max-time",
                "240",
                "https://storage.googleapis.com/openimages/" + url,
                "-o",
                str(filename),
            ],
            check=True,
        )
    with filename.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)


if __name__ == "__main__":
    data = []
    for split in ("test", "validation"):
        human = split + "-annotations-human-imagelabels.csv"
        meta = split + "-images-with-rotation.csv"
        labels = {
            r["ImageID"]: r["Confidence"]
            for r in rows("v5/" + human, cache / human)
            if r["LabelName"] == "/m/02mk9"
        }
        for r in rows(
            "2018_04/" + split + "/" + meta, (cache if split == "test" else raw) / meta
        ):
            if (
                r["ImageID"] in labels
                and r["License"] == "https://creativecommons.org/licenses/by/2.0/"
            ):
                data.append({**r, "Engine": labels[r["ImageID"]]})
    print(len(data), "eligible", flush=True)
    with (
        concurrent.futures.ThreadPoolExecutor(8) as pool,
        (raw / "engine-ledger.csv").open("w", encoding="utf8", newline="") as file,
    ):
        writer = csv.DictWriter(file, fieldnames=[*data[0], "sha256"])
        writer.writeheader()
        for i, row in enumerate(pool.map(fetch, data)):
            if row:
                writer.writerow(row)
                file.flush()
            if i % 25 == 0:
                print(i, flush=True)
