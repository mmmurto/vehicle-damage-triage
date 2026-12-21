"""Frozen CLIP image encoder + seven regularized multi-label linear probes."""

from pathlib import Path
import sys, io, hashlib, json, collections, os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
from PIL import Image, ImageOps
import onnxruntime as ort

root = Path(__file__).resolve().parent
vision = root / ".local/vision"
model = root / ".local/probes.npz"
sha = "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"


def encoder():
    with vision.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha:
            raise ValueError("Wrong vision weights")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    return ort.InferenceSession(str(vision), opts, providers=["CPUExecutionProvider"])


def embedding(session, im):
    crop = ImageOps.fit(im.convert("RGB"), (224, 224), method=Image.Resampling.BICUBIC)
    x = (np.asarray(crop) / 255.0 - [0.48145466, 0.4578275, 0.40821073]) / [
        0.26862954,
        0.26130258,
        0.27577711,
    ]
    z = session.run(
        ["image_embeds"], {"pixel_values": x.transpose(2, 0, 1)[None].astype("float32")}
    )[0][0]
    return z / np.linalg.norm(z)


def train(count=2200):
    sys.path.insert(0, str(root / "ml"))
    from train import members

    enc = encoder()
    rows = []
    labels = []
    test = []
    seen = set()
    fingerprint = hashlib.sha256()
    with (root / "data/raw/vehide.part").open("rb") as f:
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
            with Image.open(io.BytesIO(raw)) as im:
                rows.append(embedding(enc, ImageOps.exif_transpose(im)))
            labels.append([int(c in targets[key]) for c in classes])
            test.append(key.startswith("02012020_"))
            if len(rows) % 100 == 0:
                print(len(rows), flush=True)
            if len(rows) == count:
                break
    assert len(rows) == count
    X = np.array(rows, dtype=float)
    Y = np.array(labels)
    test = np.array(test)
    tr = ~test
    mean = X[tr].mean(0)
    X -= mean
    prior = Y[tr].mean(0)
    W = np.linalg.solve(X[tr].T @ X[tr] + np.eye(X.shape[1]), X[tr].T @ (Y[tr] - prior))
    scores = X[test] @ W + prior
    report = dict(
        fingerprint=fingerprint.hexdigest(),
        training=int(tr.sum()),
        holdout=int(test.sum()),
        classes={},
    )
    for j, label in enumerate(classes.values()):
        truth = Y[test, j]
        pred = scores[:, j] >= 0.5
        tn, fp, fn, tp = np.bincount(2 * truth + pred, minlength=4).tolist()
        ranks = truth[np.argsort(-scores[:, j])]
        ap = float(
            ((ranks.cumsum() / np.arange(1, len(ranks) + 1)) * ranks).sum()
            / max(1, ranks.sum())
        )
        report["classes"][label] = dict(
            train_positive=int(Y[tr, j].sum()),
            tn=tn,
            fp=fp,
            fn=fn,
            tp=tp,
            average_precision=ap,
        )
    tag = "" if count == 2200 else "-expanded"
    (root / f"docs/transfer-results{tag}.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    target = model.with_name("probes" + tag + ".npz")
    tmp = target.with_suffix(".tmp.npz")
    np.savez(tmp, W=W, mean=mean, prior=prior, names=list(classes.values()))
    tmp.replace(target)
    print(report)


if __name__ == "__main__":
    train(int(sys.argv[1]) if len(sys.argv) > 1 else 2200)
