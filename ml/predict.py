"""Offline VehiDE glass-pattern pilot. Expects an oriented PIL RGB photo."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

MODEL = Path(__file__).with_name("glass.json")


def features(image):
    small = image.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR)
    rgb = np.asarray(small, dtype=np.float32) / 255
    out = []

    def summary(x):
        out.extend([x.mean(), x.std(), *np.percentile(x, [10, 50, 90, 99])])

    summary(rgb.max(2) - rgb.min(2))
    for channel in (rgb[:, :, 1] - rgb[:, :, 0], rgb[:, :, 2] - rgb[:, :, 0]):
        summary(channel)
    for side in (128, 64, 32):
        g = np.asarray(small.convert("L").resize((side, side)), dtype=np.float32)
        c = g[1:-1, 1:-1]
        left, right = g[1:-1, :-2], g[1:-1, 2:]
        up, down = g[:-2, 1:-1], g[2:, 1:-1]
        dx, dy = left - right, up - down
        mag = np.hypot(dx, dy)
        lap = np.abs(4 * c - left - right - up - down)
        summary(g)
        summary(mag)
        summary(lap)
        for threshold in (8, 24, 64, 128):
            out.extend([(mag > threshold).mean(), (lap > threshold).mean()])

        # Local edge density and directional coherence across 8x8 cells.
        def pool(x):
            return (
                np.pad(x, 1, mode="edge")
                .reshape(side // 8, 8, side // 8, 8)
                .mean((1, 3))
            )

        summary(pool(mag))
        summary(pool(lap))
        summary(
            np.hypot(pool(dx * dx - dy * dy), pool(2 * dx * dy)) / (pool(mag * mag) + 1)
        )
    return np.asarray(out, dtype=float)


def predict(image):
    model = json.loads(MODEL.read_text(encoding="utf8"))
    margin = float(features(image) @ model["weights"] + model["bias"])
    return {
        "task": "visible_shattered_glass_pattern",
        "label": (
            "Possible shattered glass pattern"
            if margin >= 0
            else "No clear shattered glass pattern detected"
        ),
        "margin": round(margin, 5),
        "note": "Experimental image cue only. Not a probability or a vehicle safety assessment.",
    }
