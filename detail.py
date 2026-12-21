"""Full-frame engine and bumper context plus supervised region checks."""

from functools import lru_cache

import numpy as np
from PIL import Image, ImageOps

import transfer
from train_regions import WINDOWS, cache, patch

MIXED = {
    "front": [
        "front of a car with the bumper missing and the radiator exposed",
        "front bumper torn off and lying on the ground in front of a wrecked car",
        "a damaged car with the hood open and headlights visible",
    ],
    "bay": [
        "looking straight down at an engine compartment under the hood of a car",
        "a close up of an automobile engine bay and plastic engine cover",
    ],
}

PROMPTS = {
    "bay": [
        "a photo looking down into a car engine bay under the open hood",
        "the engine compartment of a car showing intake pipes, coolant reservoir and engine cover",
        "an automobile engine under the bonnet, engine block and hoses",
    ],
    "nonbay": [
        "motorbike engine or jet engine on a stand",
        "a photo of a car viewed from the outside, body panels and wheels",
        "the interior of a car with dashboard and steering wheel",
        "a closeup of bodywork damage or wheel on a vehicle",
        "a photo of machinery, building, animal or person",
    ],
    "fire": [
        "photograph of a car engine bay on fire with flames and thick smoke",
        "severely burnt melted wires in a charred car engine bay",
    ],
    "crushed": [
        "a demolished vehicle with a badly crushed engine compartment after a major collision",
        "badly smashed car engine bay with bent frame and broken parts",
    ],
    "ordinary": [
        "a clean intact car engine compartment under an open hood",
        "a car motor with normal hoses and wires",
    ],
    "gap": [
        "car rear bumper hanging loose, separated from the fender below the taillight with a large gap and exposed plastic mounting clips",
        "rear three quarter view of a vehicle with a damaged rear bumper falling off",
        "a car with the rear bumper cover pulled away from the body next to the back wheel",
    ],
    "flush": [
        "a rear three quarter view of an undamaged car with intact rear bumper",
        "a car with a perfectly aligned rear bumper and tail lights",
    ],
    "front": [
        "front of a car with grille and headlights",
        "front bumper damage on a wrecked car",
        "side doors of a car viewed from the side",
        "a close up of a wheel or tire",
    ],
    "scuffed": [
        "close up of car bumper with visible scraped and scratched paint",
        "a photo of a scraped rear bumper corner with scuff marks",
    ],
    "smooth": [
        "clean smooth painted bumper on a car without scratches",
        "shiny pristine paint on a car body panel",
    ],
}


@lru_cache(maxsize=2)
def model(name):
    with np.load(cache / (name + ".npz"), allow_pickle=False) as f:
        return dict(f)


@lru_cache(maxsize=1)
def encoder():
    return transfer.encoder()


def regions(im):
    m = model("regions")
    x = np.stack([transfer.embedding(encoder(), patch(im, w)) for w in WINDOWS])
    return (x - m["mean"]) @ m["w"] + m["bias"]


def bay_gate(margin, score):
    # The scene and the learned view must agree. Not a test of engine health.
    return (score >= 0.5) & (margin >= -0.5)


def bay_view(im, s):
    margin = max(s["bay"], s["ordinary"]) - s["nonbay"]
    if margin < -0.5 or min(im.size) < 128:
        return False
    if not (cache / "bay.npz").exists() or not transfer.vision.exists():
        return margin >= 2
    m = model("bay")
    score = (engine_embedding(im) - m["mean"]) @ m["w"] + 0.5
    return bool(bay_gate(margin, score))


def bay_result(im, s, metadata):
    luma = np.asarray(im.convert("L"))
    warnings = []
    if min(im.size) < 240:
        warnings.append("Low resolution")
    if luma.std() < 14 or not 32 < luma.mean() < 227:
        warnings.append("Exposure needs review")
    danger = max(s["fire"], s["crushed"]) > max(s["ordinary"], s["bay"]) + 1.5
    hazard = (
        (
            "possible fire damage"
            if s["fire"] > s["crushed"]
            else "possible severe deformation"
        )
        if danger
        else None
    )
    return {
        **metadata,
        "blocked": False,
        "match": "Engine bay",
        "warnings": warnings,
        "boxes": [],
        "detector": False,
        "extra": None,
        "cues": {"underhood": hazard},
    }


def cover_candidate(im, s):
    # A whole cover may be absent rather than torn at either corner.
    if min(im.size) < 240 or s["gap"] <= s["front"] + 2 or s["gap"] <= s["flush"]:
        return False
    if not (cache / "regions.npz").exists() or not transfer.vision.exists():
        return False
    return bool((regions(im)[:, 0] >= model("regions")["thresholds"][0]).sum() >= 2)


def bumper(im, s, reader):
    if max(s["gap"], s["flush"]) <= s["front"] or s["gap"] < s["flush"] - 1.5:
        return None
    result = scan(im, s, reader)
    if result:
        return result
    flipped = ImageOps.mirror(im)
    hits = scan(flipped, reader.scores(flipped), reader)
    for hit in hits or []:
        hit["side"] = "left" if hit["side"] == "right" else "right"
        x, y, r, b = hit["window"]
        hit["window"] = [round(1 - r, 3), y, round(1 - x, 3), b]
    return hits


def scan(im, s, reader):
    # Require rear context before consulting damage-only heads trained on VehiDE.
    if (
        min(im.size) < 240
        or not (cache / "regions.npz").exists()
        or not transfer.vision.exists()
    ):
        return None
    if max(s["gap"], s["flush"]) <= s["front"] + 0.25 or s["gap"] < s["flush"] - 1.5:
        return None
    m = model("regions")
    ts = m["thresholds"]
    votes = regions(im) >= ts
    if sum(votes[:, 0]) < 2 or not (votes[:, 0] & votes[:, 3]).any():
        return None
    # Confirm at a closer scale on the same corner, checking both orientations.
    accepted = []
    for i, w in enumerate([(0, 0.32, 0.45, 0.82), (0.55, 0.32, 1, 0.82)]):
        if not votes[i, 0]:
            continue
        crop = im.crop(tuple(round(a * b) for a, b in zip(w, im.size * 2)))
        d = reader.scores(crop)
        z = (engine_embedding(crop) - m["mean"]) @ m["w"] + m["bias"]
        if (
            d["gap"] <= d["flush"]
            or d["gap"] <= d["front"]
            or z[0] < ts[0]
            or z[3] < ts[3]
        ):
            continue
        accepted.append(
            {
                "side": ["left", "right"][i],
                "window": list(w),
                "scuff": bool(z[1] >= ts[1] and d["scuffed"] > d["smooth"] + 1),
            }
        )
    return accepted or None


def engine_embedding(im):
    return transfer.embedding(
        encoder(), im.resize((224, 224), Image.Resampling.BICUBIC)
    )
