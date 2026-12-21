"""Resume Open Images test candidates 6000+ with bounded connection reuse."""

from pathlib import Path
import csv, subprocess, re, shutil
from PIL import Image

root = Path(__file__).resolve().parents[1]
raw = root / "data/raw"
dest = raw / "open_cars"
with (raw / "test_credits.csv").open(encoding="utf8", newline="") as f:
    keys = [r["ImageID"] for r in csv.DictReader(f)][6000:]
assert all(re.fullmatch("[a-f0-9]{16}", key) for key in keys)
for offset in range(0, len(keys), 100):
    if shutil.disk_usage(dest).free < 15 * 1024**3:
        break
    batch = [
        k for k in keys[offset : offset + 100] if not (dest / (k + ".jpg")).exists()
    ]
    if not batch:
        continue
    config = "".join(
        f'url = "https://open-images-dataset.s3.amazonaws.com/test/{k}.jpg"\noutput = "{k}.part"\n'
        for k in batch
    )
    subprocess.run(
        [
            "curl",
            "-qfsS",
            "--connect-timeout",
            "15",
            "--max-time",
            "80",
            "--parallel",
            "--parallel-max",
            "5",
            "--config",
            "-",
        ],
        input=config.encode(),
        cwd=dest,
    )
    ok = 0
    for k in batch:
        p = dest / (k + ".part")
        try:
            with Image.open(p, formats=["JPEG"]) as im:
                im.load()
            p.replace(p.with_suffix(".jpg"))
            ok += 1
        except OSError:
            p.unlink(missing_ok=True)
    print(offset, ok, flush=True)
