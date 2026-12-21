"""Fit regional damage heads to partial views. GT boxes generate targets only, never the crop positions."""

import collections
import hashlib
import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

import transfer

root = Path(__file__).resolve().parent
cache = root / ".local"
CLASSES = ["missing part", "scratch", "dent", "tear"]
# Outer rear corners on either side of the frame and a middle detail, all overlapping.
WINDOWS = [(0, 0.24, 0.50, 0.91), (0.50, 0.24, 1, 0.91), (0.25, 0.24, 0.75, 0.91)]


def patch(im, window):
    w, h = im.size
    return im.crop(tuple(round(a * b) for a, b in zip(window, (w, h, w, h)))).resize(
        (224, 224), Image.Resampling.BICUBIC
    )


def make_samples():
    meta = np.load(cache / "targets-v2.npz")
    keys = meta["keys"]
    views = np.load(cache / "views-v2.npy", mmap_mode="r")
    with zipfile.ZipFile(root / "data/raw/vehide.part") as z:
        coco = json.loads(z.read("annotations/coco_train.json"))
    anns = collections.defaultdict(list)
    infos = {r["file_name"]: r for r in coco["images"]}
    for a in coco["annotations"]:
        if a["category_id"] in [2, 6, 3, 4]:
            anns[a["image_id"]].append(a)
    session = transfer.encoder()
    xs = []
    ys = []
    sets = []
    fingerprint = hashlib.sha256()
    valid = json.loads((root / "docs/v2-results.json").read_text())["validation_dates"]
    for i, key in enumerate(keys):
        date = key.split("_")[0]
        split = 2 if date == "02012020" else 1 if date in valid else 0
        win = WINDOWS[int(hashlib.sha256(str(key).encode()).hexdigest()[:8], 16) % 3]
        info = infos[key]
        w, h = info["width"], info["height"]
        left, top, right, bottom = np.multiply(win, [w, h, w, h])
        hits = set()
        for a in anns[info["id"]]:
            x, y, bw, bh = a["bbox"]
            inter = max(0, min(x + bw, right) - max(x, left)) * max(
                0, min(y + bh, bottom) - max(y, top)
            )
            if (
                inter >= 0.45 * min(bw * bh, (right - left) * (bottom - top))
                and inter > 0
            ):
                hits.add(a["category_id"])
        xs.append(transfer.embedding(session, patch(Image.fromarray(views[i]), win)))
        ys.append([int(k in hits) for k in (2, 6, 3, 4)])
        sets.append(split)
        fingerprint.update(key.encode())
        if (i + 1) % 500 == 0:
            print(i + 1, flush=True)
    np.savez(
        cache / "regional-samples.npz",
        X=xs,
        Y=ys,
        split=sets,
        sha=fingerprint.hexdigest(),
    )


def evaluate(t, y):
    tn, fp, fn, tp = np.bincount(2 * y + t, minlength=4).tolist()
    return {
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
    }


def train():
    data = np.load(cache / "regional-samples.npz")
    X = data["X"].astype(float)
    Y = data["Y"]
    tr, va, te = [data["split"] == i for i in range(3)]
    mean = X[tr].mean(0)
    X -= mean
    bias = Y[tr].mean(0)
    best = None
    for alpha in [0.1, 0.5, 1.0, 3.0]:
        w = np.linalg.solve(
            X[tr].T @ X[tr] + alpha * np.eye(X.shape[1]), X[tr].T @ (Y[tr] - bias)
        )
        v = X[va] @ w + bias
        ts = []
        metrics = []
        for j in range(Y.shape[1]):
            m, t = max(
                (
                    (evaluate(v[:, j] >= t, Y[va, j]), t)
                    for t in np.arange(0.1, 0.91, 0.01)
                ),
                key=lambda x: x[0]["f1"],
            )
            ts.append(t)
            metrics.append(m)
        score = np.mean([m["f1"] for m in metrics])
        if best is None or score > best[0]:
            best = (score, alpha, w, ts, metrics)
    score, alpha, w, ts, metrics = best
    scores = X[te] @ w + bias
    report = {
        "unit": "one deterministic region per annotated image",
        "train": int(tr.sum()),
        "validation": int(va.sum()),
        "development": int(te.sum()),
        "ordered_ids_sha256": str(data["sha"]),
        "alpha": alpha,
        "classes": {},
    }
    for j, label in enumerate(CLASSES):
        report["classes"][label] = {
            "threshold": ts[j],
            "validation": metrics[j],
            **evaluate(scores[:, j] >= ts[j], Y[te, j]),
        }
    np.savez(
        cache / "regions.npz", mean=mean, bias=bias, w=w, thresholds=ts, names=CLASSES
    )
    print(report)
    (root / "docs/regional-check.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    if not (cache / "regional-samples.npz").exists():
        make_samples()
    train()
