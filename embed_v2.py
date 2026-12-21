"""Cache baseline embeddings for supervised validation and training."""

import hashlib
import io
import sys

import numpy as np
from PIL import Image, ImageOps

from prepare_v2 import CACHE, ROOT
from transfer import embedding, encoder


def full_views(mirror=False):
    session = encoder()
    views = np.load(CACHE / "views-v2.npy", mmap_mode="r")
    rows = []
    for view in views:
        im = Image.fromarray(view)
        rows.append(embedding(session, ImageOps.mirror(im) if mirror else im))
        if len(rows) % 500 == 0:
            print(len(rows), flush=True)
    np.save(CACHE / ("mirror-v2.npy" if mirror else "full-v2.npy"), rows)
    print("Finished", len(rows))


def main():
    sys.path.insert(0, str(ROOT / "ml"))
    from train import members

    keys = np.load(CACHE / "targets-v2.npz")["keys"]
    session = encoder()
    rows = []
    seen = set()
    with (ROOT / "data/raw/vehide.part").open("rb") as f:
        for name, raw in members(f):
            if name != "train_images/" + keys[len(rows)]:
                continue
            digest = hashlib.sha256(raw).digest()
            if digest in seen:
                continue
            seen.add(digest)
            with Image.open(io.BytesIO(raw)) as im:
                rows.append(embedding(session, ImageOps.exif_transpose(im)))
            if len(rows) % 500 == 0:
                print(len(rows), flush=True)
            if len(rows) == len(keys):
                break
    assert len(rows) == len(keys)
    np.save(CACHE / "clip-v2.npy", rows)
    print("Finished", len(rows))


if __name__ == "__main__":
    if "--full" in sys.argv:
        full_views("--mirror" in sys.argv)
    else:
        main()
