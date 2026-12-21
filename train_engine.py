"""Review broad Open Images engine candidates locally, then learn the under-hood view."""

import csv
import hashlib
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageOps

import detail
from train_regions import cache, evaluate, root

raw = root / "data/raw"


def samples(split):
    ledger = raw / (
        "engine-train-ledger.csv" if split == "train" else "engine-ledger.csv"
    )
    with ledger.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def load(key):
    with Image.open(raw / "engine" / (key + ".jpg")) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1600, 1600))
        return im


def prepare(split):
    import server
    import viewcheck

    server.setup()
    router = viewcheck.ViewCheck(
        server.session, cache / "tokenizer.json", detail.PROMPTS
    )
    file = cache / ("engine-" + split + ".npz")
    rows = samples(split)
    features = []
    keys = []
    scores = []
    dh = []
    authors = []
    sha = set()
    for i, r in enumerate(rows):
        if r["sha256"] in sha:
            continue
        sha.add(r["sha256"])
        key = r["ImageID"]
        im = load(key)
        gray = np.asarray(im.convert("L").resize((9, 8)))
        dh.append(
            int.from_bytes(np.packbits(gray[:, 1:] > gray[:, :-1]).tobytes(), "big")
        )
        authors.append(r["AuthorProfileURL"] or key)
        s = router.scores(im)
        scores.append(max(s["bay"], s["ordinary"]) - s["nonbay"])
        features.append(detail.engine_embedding(im))
        keys.append(key)
        if i % 100 == 0:
            print(i, flush=True)
    np.savez(
        file,
        X=features,
        keys=keys,
        score=scores,
        dh=np.asarray(dh, dtype=np.uint64),
        authors=authors,
    )
    sheet(split)


def sheet(split):
    d = np.load(cache / ("engine-" + split + ".npz"))
    order = np.argsort(-d["score"])
    print(split, len(order), "above -1", sum(d["score"] > -1), flush=True)
    for i, j in enumerate(order):
        if i % 100 == 0:
            img = Image.new("RGB", (1100, 880))
            draw = ImageDraw.Draw(img)
        x = i % 10 * 110
        y = (i % 100) // 10 * 88
        img.paste(ImageOps.pad(load(d["keys"][j]), (108, 72)), (x, y))
        draw.text((x + 28, y + 72), f"{i} {d['score'][j]:.1f}")
        if i % 100 == 99 or i == len(order) - 1:
            img.save(cache / f"{split}-bay-{i // 100}.jpg", quality=90)


def fit():
    # Pool reviewed source splits for development only. Keep each author in one fold.
    labels = json.loads((cache / "bay-review.json").read_text())
    rows = []
    for split in ("eval", "train"):
        d = np.load(cache / ("engine-" + split + ".npz"))
        review = labels[split]
        if len(d["keys"]) != review["reviewed"]:
            raise ValueError("Candidate set changed; review contact sheets again.")
        for i, j in enumerate(np.argsort(-d["score"])):
            if i in review["exclude"]:
                continue
            rows.append(
                (
                    d["keys"][j],
                    d["authors"][j],
                    int(d["dh"][j]),
                    d["X"][j],
                    int(i in review["positive"]),
                    d["score"][j],
                )
            )
    neg = cache / "carneg.npz"
    if not neg.exists():
        import server
        import viewcheck

        server.setup()
        router = viewcheck.ViewCheck(
            server.session, cache / "tokenizer.json", detail.PROMPTS
        )
        keys = json.loads((cache / "carneg.json").read_text())
        features = []
        dh = []
        scores = []
        authors = []
        ids = []
        with (raw / "expand_credits.csv").open(encoding="utf8") as f:
            credits = {r["ImageID"]: r["AuthorProfileURL"] for r in csv.DictReader(f)}
        for i, key in enumerate(keys):
            if i in labels["car_exclude"]:
                continue
            with Image.open(raw / "open_train" / (key + ".jpg")) as src:
                im = ImageOps.exif_transpose(src).convert("RGB")
            im.thumbnail((1600, 1600))
            gray = np.asarray(im.convert("L").resize((9, 8)))
            dh.append(
                int.from_bytes(np.packbits(gray[:, 1:] > gray[:, :-1]).tobytes(), "big")
            )
            authors.append(credits[key] or key)
            ids.append(key)
            s = router.scores(im)
            scores.append(max(s["bay"], s["ordinary"]) - s["nonbay"])
            features.append(detail.engine_embedding(im))
        np.savez(
            neg,
            keys=ids,
            authors=authors,
            dh=np.array(dh, dtype=np.uint64),
            X=features,
            score=scores,
        )
    d = np.load(neg)
    rows.extend(
        (k, a, int(h), x, 0, s)
        for k, a, h, x, s in zip(d["keys"], d["authors"], d["dh"], d["X"], d["score"])
    )
    keep = [
        r
        for i, r in enumerate(rows)
        if not any(
            i != j and (r[0] == q[0] or (r[2] ^ q[2]).bit_count() <= 3)
            for j, q in enumerate(rows)
        )
    ]
    ids, authors, _, x, y, s = map(np.asarray, zip(*keep))
    x = x.astype(float)
    fold = np.array(
        [int(hashlib.sha256(a.encode()).hexdigest(), 16) % 5 for a in authors]
    )
    scores = np.zeros(len(y))

    def train(mask):
        xx = x[mask]
        yy = y[mask]
        weights = np.where(yy, 0.5 / yy.mean(), 0.5 / (1 - yy.mean()))
        mean = weights @ xx / len(yy)
        xx = xx - mean
        w = np.linalg.solve(
            (xx.T * weights) @ xx + 1.5 * np.eye(x.shape[1]),
            (xx.T * weights) @ (yy - 0.5),
        )
        return mean, w

    for i in range(5):
        mean, w = train(fold != i)
        scores[fold == i] = (x[fold == i] - mean) @ w + 0.5
    summary = {
        "unit": "five-fold author-grouped development predictions, not mechanical condition",
        "photos": len(y),
        "authors": len(set(authors)),
        "positive": int(y.sum()),
        "quarantined": len(rows) - len(y),
        "ordered_digest": hashlib.sha256("".join(ids).encode()).hexdigest(),
    }
    for name, t in [
        ("prompt", s >= 0.5),
        ("learned", scores >= 0.5),
        ("joint", detail.bay_gate(s, scores)),
    ]:
        summary[name] = evaluate(t, y)
    mean, w = train(np.ones(len(y), dtype=bool))
    np.savez(cache / "bay.npz", mean=mean, w=w)
    print(summary)
    (root / "docs/bay-check.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "fit":
        fit()
    else:
        prepare(sys.argv[1])
