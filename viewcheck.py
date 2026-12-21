"""Mode-independent CLIP view routing and tentative visual cues, not diagnoses."""

import numpy as np
from PIL import Image
from tokenizers import Tokenizer

GROUPS = {
    "exterior": [
        "an exterior photo of a car viewed from outside",
        "a close up of a vehicle body panel, scratched paint or bumper",
        "a traffic accident damaged car with broken glass",
        "a close up of a wheel and tire on the outside of a car",
        "a car with rear bumper removed in a repair garage",
    ],
    "cabin": [
        "a photograph inside a passenger car showing the steering wheel and dashboard",
        "the inside of a car, seats, upholstery and center console",
        "a close up inside a car of the seat fabric and damaged leather",
        "interior door trim, dashboard or glovebox in a car",
    ],
    "other": [
        "a picture of a person, landscape, animal or object unrelated to vehicles",
        "a room inside a building with furniture",
        "a screenshot of a website or a document",
    ],
    "rear_open": [
        "rear view of a car in a garage with the rear bumper cover removed, exposed mounting brackets and bare crash bar",
        "damaged car missing its rear bumper with inner parts exposed",
    ],
    "rear_complete": [
        "rear view of a car with an intact painted bumper and tail lights",
        "an undamaged rear bumper on a car",
    ],
    "side_wheel": [
        "close side view of a large car wheel and wheel arch above the tire",
        "a close up of the front fender and wheel of a parked car from the side",
    ],
    "other_angle": [
        "a normal whole car from a distance",
        "a front view of a wrecked car",
        "close-up of a tire without fender",
        "a close up of a damaged panel or lamp",
    ],
    "outside_detail": [
        "a photo of a parked car taken outdoors",
        "a photograph of the exterior of a passenger vehicle showing wheels and bodywork",
        "car accident close up of a damaged front bumper headlight and grille",
        "a close up of car bodywork on the outside of a vehicle",
        "a photo of a passenger car from the side, sedan, sports car or SUV",
        "a picture of an automobile on a street",
    ],
}


class ViewCheck:
    def __init__(self, session, path, groups=GROUPS):
        self.groups = groups
        tok = Tokenizer.from_file(str(path))
        tok.enable_padding(pad_id=49407, pad_token="<|endoftext|>")
        batch = tok.encode_batch([t for group in groups.values() for t in group])
        self.session = session
        self.feed = {
            "input_ids": np.array([t.ids for t in batch], dtype=np.int64),
            "attention_mask": np.array(
                [t.attention_mask for t in batch], dtype=np.int64
            ),
        }

    def scores(self, im):
        # Full frame keeps context around tight details, unlike the damage classifier crop.
        resized = im.resize((224, 224), Image.Resampling.BICUBIC)
        pix = (np.asarray(resized) / 255.0 - [0.48145466, 0.4578275, 0.40821073]) / [
            0.26862954,
            0.26130258,
            0.27577711,
        ]
        values = self.session.run(
            ["logits_per_image"],
            {
                **self.feed,
                "pixel_values": pix.transpose(2, 0, 1)[None].astype("float32"),
            },
        )[0][0]
        start = 0
        groups = {}
        for name, group in self.groups.items():
            groups[name] = float(max(values[start : start + len(group)]))
            start += len(group)
        return groups

    def classify(self, im):
        s = self.scores(im)
        # A rear, wheel or body-detail prompt also constitutes exterior evidence.
        evidence = {
            "exterior": max(
                s[k]
                for k in (
                    "exterior",
                    "rear_open",
                    "rear_complete",
                    "side_wheel",
                    "other_angle",
                    "outside_detail",
                )
            ),
            "cabin": s["cabin"],
            "other": s["other"],
        }
        ranking = sorted(evidence, key=evidence.get, reverse=True)
        if (
            min(im.size) < 128
            or evidence[ranking[0]] - evidence[ranking[1]] < 0.50
            or ranking[0] == "other"
        ):
            return "unknown", s
        return ranking[0], s


def exterior_cues(im, s, match, labels):
    import clearance

    wheel = None
    if (
        match in ("Wheel detail", "Car exterior", "Side or bumper damage")
        and s["side_wheel"] >= max(s["rear_open"], s["other_angle"]) - 1.0
        and s["side_wheel"] >= s["exterior"] - 2
    ):
        wheel = clearance.check(im)
    rear = (
        match in ("Side or bumper damage", "Heavy impact damage")
        and "missing part" in labels
        and s["rear_open"] > s["rear_complete"] + 0.5
        and s["rear_open"] > max(s["side_wheel"], s["other_angle"]) + 1.0
    )
    return {"arch": wheel, "rear": rear}
