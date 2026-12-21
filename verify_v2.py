"""Check saved decisions against the actual CPU serving path on 561 JPEGs."""

import hashlib
import io
import json
import sys
import time

import numpy as np
from PIL import Image, ImageOps

from improved import MODEL, predict
from prepare_v2 import CACHE, ROOT


def verify():
    sys.path.insert(0, str(ROOT / "ml"))
    from train import members

    report = json.loads((ROOT / "docs/v2-results.json").read_text())
    assert hashlib.sha256(MODEL.read_bytes()).hexdigest() == report["model_sha256"]
    with np.load(CACHE / "targets-v2.npz") as data:
        assert str(data["fingerprint"]) == report["fingerprint"]
        names = data["names"].tolist()
        expected = {
            "train_images/" + key: row
            for key, row in zip(data["keys"], data["labels"])
            if key.startswith("02012020_")
        }
    assert len(expected) == report["holdout"] == 561
    counts = np.zeros((len(names), 4), dtype=int)
    elapsed = []
    labels = [name.replace("_", " ") for name in names]
    with (ROOT / "data/raw/vehide.part").open("rb") as f:
        for key, raw in members(f):
            if key not in expected:
                continue
            truth = expected.pop(key)
            with Image.open(io.BytesIO(raw)) as photo:
                image = ImageOps.exif_transpose(photo).convert("RGB")
                start = time.monotonic()
                predicted = predict(image)
                elapsed.append(time.monotonic() - start)
            assert isinstance(predicted, list) and set(predicted) <= set(labels)
            for j, label in enumerate(labels):
                counts[j, 2 * truth[j] + int(label in predicted)] += 1
            if not expected:
                break
    assert not expected
    for name, row in zip(names, counts):
        ref = report["classes"][name]
        assert row.tolist() == [ref[k] for k in ("tn", "fp", "fn", "tp")], name
    print(
        "Verified",
        len(elapsed),
        "JPEGs, median warm ms:",
        round(1000 * np.median(elapsed[1:]), 2),
    )


if __name__ == "__main__":
    verify()
