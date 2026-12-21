"""Exploratory Open Images bumper check. Keep images, keys, review indices and model outputs local."""

import csv
import hashlib
import json
import sys

from PIL import Image, ImageDraw, ImageOps

import detail
import server
import viewcheck
from train_regions import cache, root

raw = root / "data/raw"


def candidates():
    exclude = {p.stem for p in (raw / "engine").glob("*.jpg")}
    with (cache / "validation-annotations-human-imagelabels.csv").open() as f:
        ids = {r[0] for r in csv.reader(f) if r[2:] == ["/m/02mnkq", "1"]} - exclude
    with (raw / "candidate_credits.csv").open(encoding="utf8") as f:
        authors = {r["ImageID"]: r["AuthorProfileURL"] for r in csv.DictReader(f)}
    seen = set()
    hashes = []
    for key in sorted(ids, key=lambda k: hashlib.sha256(k.encode()).digest()):
        file = raw / "open_cars" / (key + ".jpg")
        if not file.exists() or key not in authors or authors[key] in seen:
            continue
        with Image.open(file) as src:
            im = ImageOps.exif_transpose(src).convert("RGB")
        im.thumbnail((1600, 1600))
        gray = list(im.convert("L").resize((9, 8)).tobytes())
        h = sum(1 << i for i in range(71) if i % 9 != 8 and gray[i] > gray[i + 1])
        if any((h ^ g).bit_count() <= 3 for g in hashes):
            continue
        hashes.append(h)
        seen.add(authors[key])
        yield key, im
        if len(seen) == 100:
            break


if __name__ == "__main__":
    if "review" in sys.argv:
        out = Image.new("RGB", (1240, 1060))
        draw = ImageDraw.Draw(out)
        for i, (key, im) in enumerate(candidates()):
            x = i % 10 * 124
            y = i // 10 * 106
            out.paste(ImageOps.pad(im, (122, 90)), (x, y))
            draw.text((x + 34, y + 90), str(i))
        out.save(cache / "review-corners.jpg", quality=90)
    else:
        server.setup()
        g = viewcheck.ViewCheck(
            server.session, cache / "tokenizer.json", detail.PROMPTS
        )
        keys = []
        alerts = []
        engine = []
        for i, (key, im) in enumerate(candidates()):
            keys.append(key)
            s = g.scores(im)
            if detail.bumper(im, s, g):
                alerts.append(i)
            if detail.bay_view(im, s):
                engine.append(i)
        review = json.loads((cache / "corner-review.json").read_text())
        positive = review["rear_views"]
        report = {
            "scope": "Open Images validation bumper candidates; exploratory, not condition labels",
            "photos": len(keys),
            "ordered_digest": hashlib.sha256("".join(keys).encode()).hexdigest(),
            "rear_views": len(positive),
            "displaced_alerts": len(alerts),
            "rear_view_alerts": len(set(positive) & set(alerts)),
            "engine_alerts": len(engine),
        }
        print(report, alerts, engine)
        (root / "docs/corner-screen.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )
