"""Cache the exact expanded transfer.py cohort, preserving full views."""

import collections
import hashlib
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".local"
SIZE = 320


def resize(im):
    return np.asarray(
        ImageOps.exif_transpose(im)
        .convert("RGB")
        .resize((SIZE, SIZE), Image.Resampling.BICUBIC)
    )


def prepare():
    sys.path.insert(0, str(ROOT / "ml"))
    from train import members

    ref = json.loads((ROOT / "docs/transfer-results-expanded.json").read_text())
    count = ref["training"] + ref["holdout"]
    pixels = np.lib.format.open_memmap(
        CACHE / "views-v2.npy", "w+", np.uint8, (count, SIZE, SIZE, 3)
    )

    def decode(index, raw):
        with Image.open(io.BytesIO(raw)) as im:
            pixels[index] = resize(im)

    keys, labels, seen = [], [], set()
    fingerprint = hashlib.sha256()
    with (ROOT / "data/raw/vehide.part").open("rb") as f, ThreadPoolExecutor(5) as pool:
        pending = collections.deque()
        for name, raw in members(f):
            if name == "annotations/coco_train.json":
                fingerprint.update(raw)
                coco = json.loads(raw)
                cats = collections.defaultdict(set)
                for a in coco["annotations"]:
                    cats[a["image_id"]].add(a["category_id"])
                targets = {i["file_name"]: cats[i["id"]] for i in coco["images"]}
                classes = {i["id"]: i["name"] for i in coco["categories"]}
            if not name.startswith("train_images/") or not name.endswith(".jpg"):
                continue
            key = name.split("/")[-1]
            digest = hashlib.sha256(raw).digest()
            if digest in seen or not targets[key]:
                continue
            seen.add(digest)
            fingerprint.update(digest)
            pending.append(pool.submit(decode, len(keys), raw))
            if len(pending) >= 32:
                pending.popleft().result()
            keys.append(key)
            labels.append([int(c in targets[key]) for c in classes])
            if len(keys) % 1000 == 0:
                print(len(keys), flush=True)
            if len(keys) == count:
                break
        for task in pending:
            task.result()
    assert fingerprint.hexdigest() == ref["fingerprint"] and len(keys) == count
    pixels.flush()
    np.savez(
        CACHE / "targets-v2.npz",
        keys=keys,
        labels=labels,
        names=list(classes.values()),
        fingerprint=fingerprint.hexdigest(),
    )
    print("Verified", len(keys), fingerprint.hexdigest())


if __name__ == "__main__":
    prepare()
