"""Cross-source damage-tag benchmark. Not an action, clean-car or box-accuracy benchmark."""

from pathlib import Path
import io, json, zipfile, collections
from PIL import Image, ImageOps
from localizer import Detector, SHA, ROOT


def benchmark():
    d = Detector(threads=2)
    classes = ("broken lamp", "dent", "scratch", "shattered glass")
    metrics = {n: {key: 0 for key in ("tp", "fp", "tn", "fn")} for n in classes}
    ident = set()
    counts = collections.Counter()
    with zipfile.ZipFile(ROOT / "data/raw/vehide.part") as z:
        data = json.loads(z.read("annotations/coco_val.json"))
        mapping = {c["id"]: c["name"].replace("_", " ") for c in data["categories"]}
        labels = collections.defaultdict(set)
        for a in data["annotations"]:
            labels[a["image_id"]].add(mapping[a["category_id"]])
        for i, photo in enumerate(data["images"], 1):
            assert photo["id"] not in ident
            ident.add(photo["id"])
            with Image.open(
                io.BytesIO(z.read("val_images/" + photo["file_name"]))
            ) as image:
                im = ImageOps.exif_transpose(image).convert("RGB")
                im.thumbnail((1600, 1600))
            boxes = d.predict(im)
            pred = {b["label"] for b in boxes if b["score"] >= 0.6}
            truth = labels[photo["id"]]
            counts["any_box" if pred else "no_box"] += 1
            for name in classes:
                metrics[name][
                    ("t" if (name in pred) == (name in truth) else "f")
                    + ("p" if name in pred else "n")
                ] += 1
            if i % 100 == 0:
                print(i, flush=True)
    result = {
        "sha256": SHA,
        "sample": "VehiDE v2 publisher validation; image-level presence only",
        "photos": len(ident),
        "cutoff": 0.6,
        "classes": metrics,
        "counts": dict(counts),
    }
    print(result)
    (ROOT / "docs/box-benchmark.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    benchmark()
