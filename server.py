"""Nightshift: local-only image review, no persistence of uploads."""

from pathlib import Path
from threading import Lock
import io, hashlib, subprocess, sys, json
import transfer
import localizer
import viewcheck
import detail
import improved
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from flask import Flask, request, send_from_directory, abort
import onnxruntime as ort
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".local"
EXAMPLES = ROOT / "presentations/real-photo-v5"
REV = "6b7c523703ae26e39be4b03774966f8571c7f523"
FILES = {
    "onnx/model_quantized.onnx": "0898a3facfdb27f0a041e57649b4989cfd094e4a0040d6ae75ed69917dfc7328",
    "tokenizer.json": "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
}


def assets():
    CACHE.mkdir(exist_ok=True)
    for name, expected in FILES.items():
        path = CACHE / Path(name).name
        if not path.exists():
            tmp = path.with_suffix(".part")
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "2",
                    "--max-time",
                    "900",
                    f"https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/{REV}/{name}",
                    "-o",
                    str(tmp),
                ],
                check=True,
            )
            if hashlib.file_digest(tmp.open("rb"), "sha256").hexdigest() != expected:
                raise ValueError("Bad download: " + name)
            tmp.replace(path)
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError("Remove the incomplete file: " + str(path))


prompts = {
    "Flat or torn tire": "a close up photograph of a car with a flat tire, deflated rubber on the ground",
    "Crushed roof or broken windshield": "a wrecked car after a rollover crash with crushed roof and smashed windshield",
    "Heavy impact damage": "a destroyed car with severe collision damage and crumpled metal",
    "Side or bumper damage": "a photo of a dented scratched car bumper with damaged paint",
    "Convertible with roof down": "a convertible sports car with the top down and seats visible",
    "Car exterior": "an ordinary parked passenger car in good condition",
    "Wheel detail": "a normal inflated car tire and alloy wheel",
    "Other or unclear scene": "a picture unrelated to cars, an indoor object, a person, landscape or screenshot",
}
interior = {
    "torn upholstery": "a close up of torn ripped car seat upholstery with a hole in the fabric",
    "interior scuff": "a close up of scratches and scuffs on the inside plastic trim of a car door",
    "broken trim": "a cracked broken interior car dashboard with missing panels",
    "Car cabin": "the interior of an automobile with clean intact seats and dashboard",
    "Other or unclear scene": "a photo of the outside of a car, unrelated objects, people or a landscape",
}
lock = Lock()


def setup():
    global session, tokens, cabin_tokens, detector
    assets()
    detector = localizer.Detector() if localizer.verified(localizer.PATH) else None
    tok = Tokenizer.from_file(str(CACHE / "tokenizer.json"))
    tok.enable_padding(pad_id=49407, pad_token="<|endoftext|>")
    texts = tok.encode_batch(list(prompts.values()))
    tokens = {
        "input_ids": np.array([t.ids for t in texts], dtype=np.int64),
        "attention_mask": np.array([t.attention_mask for t in texts], dtype=np.int64),
    }
    cabin_text = tok.encode_batch(list(interior.values()))
    cabin_tokens = {
        "input_ids": np.array([t.ids for t in cabin_text], dtype=np.int64),
        "attention_mask": np.array(
            [t.attention_mask for t in cabin_text], dtype=np.int64
        ),
    }
    global router, detail_reader, mixed_reader
    opts = ort.SessionOptions()
    opts.use_deterministic_compute = True
    opts.intra_op_num_threads = 3
    session = ort.InferenceSession(
        str(CACHE / "model_quantized.onnx"), opts, providers=["CPUExecutionProvider"]
    )
    router = viewcheck.ViewCheck(session, CACHE / "tokenizer.json")
    mixed_reader = viewcheck.ViewCheck(session, CACHE / "tokenizer.json", detail.MIXED)
    detail_reader = viewcheck.ViewCheck(
        session, CACHE / "tokenizer.json", detail.PROMPTS
    )


probe_path = None


def damage_cues(im):
    global probe_path, vision, params
    if improved.MODEL.exists() and transfer.vision.exists():
        return {"run": "damage-v2", "labels": improved.predict(im)}
    expanded = CACHE / "probes-expanded.npz"
    target = expanded if expanded.exists() else transfer.model
    if not target.exists() or not transfer.vision.exists():
        return None
    if probe_path != target:
        vision = transfer.encoder()
        with np.load(target, allow_pickle=False) as f:
            params = dict(f)
        probe_path = target
    scores = (transfer.embedding(vision, im) - params["mean"]) @ params["W"] + params[
        "prior"
    ]
    names = [
        str(n).replace("_", " ") for n, s in zip(params["names"], scores) if s >= 0.5
    ]
    return {
        "label": "VehiDE pilot: "
        + (
            ", ".join(names)
            if names
            else "no label above threshold; damage still possible"
        ),
        "labels": names,
        "run": target.stem,
    }


def analyse(im, cabin=False, engine=False):
    crop = ImageOps.fit(im, (224, 224), method=Image.Resampling.BICUBIC)
    pixels = (np.asarray(crop) / 255.0 - [0.48145466, 0.4578275, 0.40821073]) / [
        0.26862954,
        0.26130258,
        0.27577711,
    ]
    expected = "engine" if engine else "cabin" if cabin else "exterior"
    metadata = {
        "id": hashlib.sha256(str(im.size).encode() + im.tobytes()).hexdigest(),
        "size": list(im.size),
        "version": "4.0",
        "cabin": cabin,
    }
    with lock:
        view, context = router.classify(im)
        scene = detail_reader.scores(im)
        if detail.bay_view(im, scene):
            view = "engine"
        metadata["view"] = view
        if view == "engine" and not cabin:
            result = detail.bay_result(im, scene, metadata)
            # An open hood can show both the engine and a damaged front end.
            # Never apply body tags to an ordinary engine close-up.
            if not result["warnings"] and context["exterior"] > scene["bay"] + 1:
                mixed = mixed_reader.scores(im)
                if mixed["front"] > mixed["bay"] + 1.5 and "missing part" in (
                    damage_cues(im) or {}
                ).get("labels", []):
                    result["cues"]["exposed_front"] = True
            return result
        if view != expected:
            return {
                **metadata,
                "blocked": True,
                "match": "Other or unclear scene",
                "warnings": [
                    "Vehicle not established"
                    if view == "unknown"
                    else "Wrong photo mode"
                ],
                "extra": None,
                "boxes": [],
                "detector": False,
            }
        scores = session.run(
            ["logits_per_image"],
            {
                **(cabin_tokens if cabin else tokens),
                "pixel_values": pixels.transpose(2, 0, 1)[None].astype("float32"),
            },
        )[0][0]
        extra = None if cabin else damage_cues(im)
        boxes = detector.predict(im) if detector and not cabin else []
        gap = None if cabin else detail.bumper(im, scene, detail_reader)
    index = int(scores.argmax())
    match = list(interior if cabin else prompts)[index]
    # A near tie against an ordinary cabin is not positive evidence of damage.
    if cabin and index < 3 and scores[index] - scores[3] < 1.0:
        match = "Car cabin"
    warnings = []
    if extra and set(extra["labels"]) - {"scratch"}:
        warnings.append("Check non-surface damage in person")
    if not cabin and index == 3:
        warnings.append("Check impact area")
    if min(im.size) < 240:
        warnings.append("Low resolution")
    luma = np.array(crop.convert("L"), dtype=float)
    if not 32 < luma.mean() < 227:
        warnings.append("Exposure needs review")
    if luma.std() < 14:
        warnings.append("Low contrast")
    if match == "Other or unclear scene":
        warnings.append("Vehicle not established")
    if not cabin and index < 3:
        warnings.append("Possible serious damage: verify in person")
    cues = (
        {}
        if cabin
        else viewcheck.exterior_cues(
            im, context, match, (extra or {}).get("labels", [])
        )
    )
    if (
        not cabin
        and not gap
        and not cues["rear"]
        and extra
        and "missing part" in extra["labels"]
        and not {
            "Low contrast",
            "Exposure needs review",
            "Vehicle not established",
        }.intersection(warnings)
        and detail.cover_candidate(im, scene)
    ):
        cues.update(rear=True, cover_only=True)
    if (
        gap
        and "Low contrast" not in warnings
        and "Exposure needs review" not in warnings
    ):
        cues.update(rear=True, displaced=gap)
    return {
        **metadata,
        "blocked": False,
        "cues": cues,
        "extra": extra,
        "match": match,
        "boxes": boxes,
        "detector": bool(detector) and not cabin,
        "warnings": warnings,
    }


app = Flask(__name__, static_folder="site")
app.config.update(
    MAX_CONTENT_LENGTH=11 * 1024**2, TRUSTED_HOSTS=["127.0.0.1", "localhost"]
)


@app.before_request
def local():
    if request.method == "POST" and request.headers.get("X-Nightshift") != "local":
        abort(403)


@app.after_request
def secure(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    )
    return response


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/health")
def health():
    return {
        "model": "CLIP ViT-B/32",
        "revision": REV,
        "detector": bool(detector),
        "version": 4,
        "bay_model": (CACHE / "bay.npz").exists() and transfer.vision.exists(),
        "regional_model": (CACHE / "regions.npz").exists() and transfer.vision.exists(),
    }


@app.get("/progress")
def progress():
    path = CACHE / "progress.json"
    if not path.exists():
        return {}
    baseline = json.loads(path.read_text())
    summary = CACHE / "extension-summary.json"
    if summary.exists():
        baseline.update(json.loads(summary.read_text()))
    return baseline


@app.get("/credits")
def credits():
    return send_from_directory(EXAMPLES, "PHOTO_SOURCES.md", mimetype="text/plain")


@app.get("/example/<name>")
def example(name):
    return send_from_directory(EXAMPLES / "images", name)


@app.post("/analyse")
def upload():
    data = request.get_data()
    if len(data) > 10 * 1024**2:
        abort(413)
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as src:
            if src.width * src.height > 24000000 or getattr(src, "is_animated", False):
                abort(422)
            im = ImageOps.exif_transpose(src).convert("RGB")
            im.thumbnail((1600, 1600))
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        abort(422)
    mode = request.args.get("mode", "exterior")
    if mode not in ("exterior", "cabin", "engine"):
        abort(400)
    return analyse(im, mode == "cabin", mode == "engine")


if __name__ == "__main__":
    setup()
    if "--test" in sys.argv:
        for p in (EXAMPLES / "images").glob("*.jpg"):
            print(p.name, analyse(Image.open(p).convert("RGB"))["match"])
    else:
        from waitress import serve

        serve(
            app,
            host="127.0.0.1",
            port=8765,
            threads=2,
            max_request_body_size=11 * 1024**2,
            inbuf_overflow=12 * 1024**2,
        )
