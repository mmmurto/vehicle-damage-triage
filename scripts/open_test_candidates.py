"""Extra car candidates, not final dissertation test data. Preserve source credits."""

from pathlib import Path
import csv, subprocess, concurrent.futures, sys
from PIL import Image

base = Path(__file__).resolve().parents[1]
raw = base / "data/raw"
dest = raw / "open_cars"
dest.mkdir(exist_ok=True, parents=True)


def metadata(path):
    f = base / ".local" / Path(path).name
    if not f.exists():
        tmp = f.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "-qfsSL",
                "--retry",
                "2",
                "-o",
                str(tmp),
                "https://storage.googleapis.com/openimages/" + path,
            ],
            check=True,
        )
        tmp.replace(f)
    with f.open(encoding="utf8", newline="") as stream:
        yield from csv.DictReader(stream)


ids = {
    r["ImageID"]
    for r in metadata("v5/test-annotations-bbox.csv")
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
    for r in metadata("2018_04/test/test-images-with-rotation.csv")
    if r["ImageID"] in ids
    and r["License"] == "https://creativecommons.org/licenses/by/2.0/"
]
with (raw / "test_credits.csv").open("w", encoding="utf8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(selected[0]))
    writer.writeheader()
    writer.writerows(selected)
print("Eligible metadata rows", len(selected), flush=True)


def get(row):
    key = row["ImageID"] + ".jpg"
    p = dest / key
    temp = p.with_suffix(".tmp")
    if p.exists():
        return True
    try:
        subprocess.run(
            [
                "curl",
                "-qfsSL",
                "--connect-timeout",
                "8",
                "--max-time",
                "45",
                "-o",
                str(temp),
                "https://open-images-dataset.s3.amazonaws.com/test/" + key,
            ],
            check=True,
            stderr=subprocess.DEVNULL,
        )
        with Image.open(temp, formats=["JPEG"]) as im:
            im.verify()
        temp.replace(p)
        return True
    except (subprocess.CalledProcessError, OSError):
        temp.unlink(missing_ok=True)
        return False


with concurrent.futures.ThreadPoolExecutor(7) as pool:
    for i in range(
        0, min(len(selected), int(sys.argv[1]) if len(sys.argv) > 1 else 6000), 100
    ):
        print(i, sum(pool.map(get, selected[i : i + 100])), flush=True)
