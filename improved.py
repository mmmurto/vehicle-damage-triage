"""CPU-only VehiDE cues. Input: an orientation-corrected RGB Pillow image."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from prepare_v2 import resize
from transfer import embedding, encoder

MODEL = Path(__file__).resolve().parent / ".local/damage-v2.npz"


def centered_unit(x, mean):
    z = x - mean
    return z / np.maximum(np.linalg.norm(z, axis=-1, keepdims=True), 1e-8)


def kernel(x, support):
    sim = x @ support.T
    return sim * (0.5 + sim * (0.35 + 0.15 * sim))


def decision(x, model):
    if "support" in model:
        z = kernel(centered_unit(x, model["mean"]), model["support"])
    else:
        z = x - model["mean"]
    return z @ model["weights"] + model["bias"]


@lru_cache(maxsize=1)
def _load():
    with np.load(MODEL, allow_pickle=False) as f:
        model = dict(f)
    return encoder(), model


def predict(im: Image.Image) -> list[str]:
    """Return thresholded English labels, not severity or a safety verdict."""
    session, model = _load()
    features = []
    for view in model["views"]:
        frame = im if view == "crop" else Image.fromarray(resize(im))
        feature = embedding(session, frame)
        if view == "full_flip_mean":
            feature = (feature + embedding(session, ImageOps.mirror(frame))) / 2
        features.append(feature)
    scores = decision(np.concatenate(features)[None], model)[0]
    return [
        str(n).replace("_", " ")
        for n, hit in zip(model["names"], scores >= model["thresholds"])
        if hit
    ]
