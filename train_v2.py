"""Select the supervised head and thresholds internally, then evaluate once."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "6"
import argparse
import hashlib
import json
import time

import numpy as np

from improved import MODEL, centered_unit, decision, kernel
from prepare_v2 import CACHE, ROOT

VALIDATION = ("03012020", "14012020", "21102020", "10122020")
DEVELOPMENT = "02012020"


def split(keys):
    dates = np.array([key.partition("_")[0] for key in keys])
    dev = dates == DEVELOPMENT
    val = np.isin(dates, VALIDATION)
    fit = ~(dev | val)
    assert dev.sum() == 561 and val.sum() == 1190 and fit.sum() == 9599
    return fit, val, dev


def ap(y, score):
    ranked = y[np.argsort(-score, kind="stable")]
    return float(
        (ranked * ranked.cumsum() / np.arange(1, len(y) + 1)).sum() / max(y.sum(), 1)
    )


def threshold(y, score):
    # Evaluate distinct predicted sets; pick highest cut in case of a tie.
    order = np.argsort(-score, kind="stable")
    s = score[order].astype(float)
    ends = np.flatnonzero(np.r_[s[:-1] != s[1:], True])
    f1 = 2 * y[order].cumsum()[ends] / (ends + 1 + y.sum())
    idx = ends[f1.argmax()]
    return (s[idx] + s[idx + 1]) / 2 if idx + 1 < len(s) else s[idx]


def performance(y, score, cut):
    tn, fp, fn, tp = np.bincount(2 * y + (score >= cut), minlength=4).tolist()
    return {
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "average_precision": ap(y, score),
    }


def candidates(x, y, nonlinear):
    bias = y.mean(0).astype(np.float32)
    mean = x.mean(0)
    target = y.astype(np.float32) - bias
    z = x - mean
    for alpha in (0.25, 1.0, 4.0):
        gram = z.T @ z
        gram.flat[:: len(gram) + 1] += alpha
        weights = np.linalg.solve(gram, z.T @ target)
        yield "linear", alpha, {"mean": mean, "bias": bias, "weights": weights}
    if nonlinear:
        support = centered_unit(x, mean)
        gram = kernel(support, support)
        for alpha in (0.25, 1.0):
            reg = gram.copy()
            reg.flat[:: len(reg) + 1] += alpha
            weights = np.linalg.solve(reg, target)
            del reg
            yield (
                "polynomial",
                alpha,
                {"mean": mean, "bias": bias, "weights": weights, "support": support},
            )


def train(mode, mirror):
    start = time.monotonic()
    with np.load(CACHE / "targets-v2.npz") as targets:
        y, keys, names = (targets[k] for k in ("labels", "keys", "names"))
        fingerprint = str(targets["fingerprint"])
    fit, val, dev = split(keys)
    report = {
        "fingerprint": fingerprint,
        "training": int(fit.sum()),
        "validation": int(val.sum()),
        "holdout": int(dev.sum()),
        "validation_dates": VALIDATION,
        "development_date": DEVELOPMENT,
        "candidates": [],
        "classes": {},
    }
    best_ap = -1
    arrays = {
        v: np.load(CACHE / filename)
        for v, filename in [("full", "full-v2.npy"), ("crop", "clip-v2.npy")]
        if mode in ("both", v)
    }
    sets = [[v] for v in arrays]
    full = "full"
    if mirror:
        if mode == "crop":
            raise ValueError("Mirror pooling requires full views")
        full = "full_flip_mean"
        arrays[full] = (arrays["full"] + np.load(CACHE / "mirror-v2.npy")) / 2
        sets.append([full])
    if mode == "both":
        sets.append([full, "crop"])
    for views in sets:
        x = np.concatenate([arrays[v] for v in views], axis=1)
        assert len(x) == len(keys) and np.isfinite(x).all()
        for head, alpha, model in candidates(x[fit], y[fit], views == sets[-1]):
            scores = decision(x[val], model)
            metric = float(np.mean([ap(t, s) for t, s in zip(y[val].T, scores.T)]))
            case = {
                "views": views,
                "head": head,
                "alpha": alpha,
                "validation_map": metric,
            }
            print(round(time.monotonic() - start, 1), case, flush=True)
            report["candidates"].append(case)
            if metric > best_ap:
                best_ap, best, selected = metric, model, case
    report["selected"] = selected
    views = selected["views"]
    x = np.concatenate([arrays[v] for v in views], axis=1)
    valid = decision(x[val], best)
    cuts = np.array([threshold(t, s) for t, s in zip(y[val].T, valid.T)])
    tmp = MODEL.with_suffix(".tmp.npz")
    np.savez(
        tmp, **best, views=views, names=names, thresholds=cuts, fingerprint=fingerprint
    )
    tmp.replace(MODEL)
    report["model_sha256"] = hashlib.sha256(MODEL.read_bytes()).hexdigest()
    scores = decision(x[dev], best)
    for j, name in enumerate(names):
        validation = performance(y[val, j], valid[:, j], cuts[j])
        report["classes"][str(name)] = dict(
            train_positive=int(y[fit, j].sum()),
            threshold=float(cuts[j]),
            validation=validation,
            **performance(y[dev, j], scores[:, j], cuts[j]),
        )
    report["macro"] = {
        key: float(np.mean([c[key] for c in report["classes"].values()]))
        for key in ("precision", "recall", "f1", "average_precision")
    }
    (ROOT / "docs/v2-results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["macro"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--views", choices=("both", "full", "crop"), default="both")
    parser.add_argument("--mirror", action="store_true")
    args = parser.parse_args()
    train(args.views, args.mirror)
