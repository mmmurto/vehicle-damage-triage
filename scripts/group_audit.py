"""Screen for exact/visually similar pairs and possible incident leakage. Does not establish identity."""

import hashlib, io, zipfile, re, collections, json, csv, itertools
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

root = Path(__file__).resolve().parents[1]
raw = root / "data/raw"


def images():
    for source in ["vehide", "dent"]:
        path = raw / (source + ".part")
        if not zipfile.is_zipfile(path):
            continue
        with zipfile.ZipFile(path) as z:
            for name in sorted(z.namelist()):
                if name.lower().endswith((".jpeg", ".jpg", ".png", ".webp")):
                    yield source, name, z.read(name)
    for path in sorted((raw / "open_cars").glob("*.jpg")):
        yield "open", path.name, path.read_bytes()
    for path in sorted((raw / "open_train").glob("*.jpg")):
        yield "extension", path.name, path.read_bytes()


def dhash(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.format == "JPEG":
            im.draft("L", (48, 48))
        pix = np.asarray(
            ImageOps.exif_transpose(im)
            .convert("L")
            .resize((9, 8), Image.Resampling.LANCZOS)
        )
    return int.from_bytes(np.packbits(pix[:, 1:] > pix[:, :-1]).tobytes(), "big")


bins = collections.defaultdict(list)
hashes = []
names = []
digest_map = {}
stamps = collections.defaultdict(set)
counts = collections.Counter()
pairs = collections.Counter()
flagged = set()
overlap = set()
with (
    (raw / "review_pairs.csv").open("w", newline="", encoding="utf8") as f,
    (raw / "hash-snapshot.csv").open("w", newline="", encoding="utf8") as manifest,
):
    inventory = csv.writer(manifest)
    inventory.writerow(["source", "file", "sha256"])
    w = csv.writer(f)
    w.writerow(["source_a", "name_a", "source_b", "name_b", "reason", "distance"])
    for source, name, data in images():
        key = hashlib.sha256(data).digest()
        i = len(names)
        try:
            h = dhash(data)
        except OSError:
            continue
        inventory.writerow([source, name, key.hex()])
        counts[source] += 1
        if i % 1000 == 0:
            print(i, flush=True)
        names.append((source, name))
        hashes.append(h)
        if source == "vehide":
            stamp = re.match(r"(\d{8}_\d{4})\d{2}", Path(name).name)
            if stamp:
                stamps[stamp.group(1)].add(i)
        candidates = set()
        # 4 disjoint 16-bit buckets: at least one must match if <=3 bits differ.
        for shift in range(0, 64, 16):
            bucket = bins[shift, (h >> shift) & 65535]
            candidates.update(bucket)
            bucket.append(i)
        for j in sorted(candidates):
            d = (hashes[j] ^ h).bit_count()
            if d > 3:
                continue
            reason = "exact" if j == digest_map.get(key) else "similarity"
            w.writerow([*names[j], source, name, reason, d])
            pairs[reason] += 1
            flagged.update([i, j])
            if (
                source == "vehide"
                and names[j][0] == "vehide"
                and names[j][1].split("/")[0] != name.split("/")[0]
            ):
                overlap.add(i if name.startswith("val") else j)
        digest_map[key] = i
    by_minute = set()
    for ids in stamps.values():
        if any(names[i][1].startswith("train") for i in ids):
            by_minute.update(i for i in ids if names[i][1].startswith("val"))
    parsed = sum(names[i][1].startswith("val") for ids in stamps.values() for i in ids)
report = dict(
    sources=counts,
    byte_distinct=len(digest_map),
    pairs=pairs,
    files_in_pairs=len(flagged),
    vehide_validation_with_train_dhash_le3=len(overlap),
    vehide_validation_parsed=parsed,
    vehide_validation_same_train_minute=len(by_minute),
)
print(report)
(root / ".local/group-audit.json").write_text(json.dumps(report, indent=2))
