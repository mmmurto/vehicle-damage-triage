"""Train from the local VehiDE v2 ZIP64 prefix; no extraction or network."""

import collections
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import zlib

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
from PIL import Image
from predict import MODEL, features

COUNT = 2200
HOLDOUT = "02012020"


def members(f):
    # This specific archive stores compressed sizes in the ZIP64 extra field.
    while h := f.read(30):
        if len(h) != 30 or h[:4] != b"PK\x03\x04" or h[8:10] != b"\x08\x00":
            raise ValueError("Expected VehiDE v2 ZIP64 deflated entries")
        n, e = struct.unpack("<HH", h[-4:])
        name = f.read(n).decode()
        extra = f.read(e)
        if extra[:4] != b"\x01\x00\x10\x00":
            raise ValueError("Unexpected ZIP64 layout")
        size, compressed = struct.unpack("<QQ", extra[4:20])
        if max(size, compressed) > 32_000_000:
            raise ValueError("Unexpected member size")
        data = zlib.decompressobj(-15)
        raw = data.decompress(f.read(compressed), size + 1)
        if (
            not data.eof
            or len(raw) != size
            or zlib.crc32(raw) != int.from_bytes(h[14:18], "little")
        ):
            raise ValueError("Incomplete or corrupt member: " + name)
        yield name, raw


def main(path):
    rows, labels, test = [], [], []
    seen = set()
    fingerprint = hashlib.sha256()
    with path.open("rb") as f:
        for name, raw in members(f):
            if name == "annotations/coco_train.json":
                fingerprint.update(raw)
                coco = json.loads(raw)
                cats = collections.defaultdict(set)
                for a in coco["annotations"]:
                    cats[a["image_id"]].add(a["category_id"])
                targets = {i["file_name"]: cats[i["id"]] for i in coco["images"]}
            if not name.startswith("train_images/") or not name.endswith(".jpg"):
                continue
            key = name.split("/")[-1]
            digest = hashlib.sha256(raw).digest()
            if digest in seen or not targets[key]:
                continue
            seen.add(digest)
            fingerprint.update(digest)
            with Image.open(io.BytesIO(raw)) as im:
                rows.append(features(im))
            labels.append(int(7 in targets[key]))
            test.append(key.startswith(HOLDOUT + "_"))
            if len(rows) == COUNT:
                break
    if len(rows) != COUNT:
        raise ValueError("Not enough complete JPEGs")
    X, y, test = map(np.asarray, (rows, labels, test))
    tr = ~test
    mean, scale = X[tr].mean(0), X[tr].std(0).clip(1e-7)
    A = np.column_stack(((X[tr] - mean) / scale, np.ones(tr.sum())))
    # Class-balanced logistic regression with L2 penalty (unpenalized bias).
    w = np.zeros(A.shape[1])
    cost = tr.sum() / (2 * np.bincount(y[tr])[y[tr]])
    reg = 10 * np.eye(len(w))
    reg[-1, -1] = 0
    for _ in range(20):
        p = 1 / (1 + np.exp(np.clip(-A @ w, -50, 50)))
        grad = A.T @ (cost * (p - y[tr])) + reg @ w
        hess = (A.T * (cost * p * (1 - p))) @ A + reg
        w -= np.linalg.solve(hess, grad)
        if np.linalg.norm(grad) < 1e-6:
            break
    weights = w[:-1] / scale
    bias = w[-1] - mean @ weights
    MODEL.write_text(
        json.dumps(dict(weights=weights.tolist(), bias=bias)), encoding="utf8"
    )
    score = X[test] @ weights + bias
    truth = y[test].astype(bool)
    cm = np.bincount(2 * y[test] + (score >= 0), minlength=4).reshape(2, 2)
    diff = score[truth, None] - score[~truth]
    report = dict(
        sha256_coco_then_image_digests=fingerprint.hexdigest(),
        train_negative_positive=np.bincount(y[tr]).tolist(),
        holdout_prefix=HOLDOUT,
        test_confusion_actual_rows_negative_first=cm.tolist(),
        balanced_accuracy=float((cm.diagonal() / cm.sum(1)).mean()),
        roc_auc=float((diff > 0).mean() + 0.5 * (diff == 0).mean()),
    )
    MODEL.with_name("evaluation.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
    print(report)


if __name__ == "__main__":
    main(
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else MODEL.parents[1] / "data/raw/vehide.part"
    )
