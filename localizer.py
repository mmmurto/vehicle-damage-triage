"""Optional research-only external damage localizer. See docs/nightshift-v2.md."""

import hashlib
from pathlib import Path
import subprocess
import numpy as np
import onnxruntime as ort
from PIL import Image

ROOT = Path(__file__).resolve().parent
PATH = ROOT / ".local/det-model_fp16w.onnx"
SHA = "36decd7c9e01a5d8e91ceff896076bbc3fc224b0ba6796699b231f0f4a0cecef"
URL = "https://huggingface.co/sosa123454321/cekicin-damage-yolo11m-neg-onnx/resolve/ee27c2556a5c873ce2ff959eb7e491bad60c23a8/model_fp16w.onnx"
LABELS = ("dent", "scratch", "crack", "shattered glass", "broken lamp", "flat tire")
THRESHOLDS = np.array([0.1, 0.1, 0.1, 0.1, 0.6, 0.6])


def verified(path):
    if not path.is_file():
        return False
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest() == SHA


def download():
    if verified(PATH):
        return
    tmp = PATH.with_suffix(".partial")
    tmp.parent.mkdir(exist_ok=True)
    subprocess.run(
        [
            "curl",
            "-qfsSL",
            "--retry",
            "3",
            "--retry-all-errors",
            "--max-time",
            "300",
            URL,
            "-o",
            str(tmp),
        ],
        check=True,
    )
    if not verified(tmp):
        raise ValueError("Model checksum mismatch")
    tmp.replace(PATH)


def iou(a, b):
    inter = np.prod(np.maximum(0, np.minimum(a[2:], b[2:]) - np.maximum(a[:2], b[:2])))
    return inter / max(1e-9, np.prod(a[2:] - a[:2]) + np.prod(b[2:] - b[:2]) - inter)


class Detector:
    def __init__(self, threads=3):
        if not verified(PATH):
            raise ValueError("Missing or incorrect external weights")
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = threads
        self.session = ort.InferenceSession(
            str(PATH), opt, providers=["CPUExecutionProvider"]
        )

    def predict(self, im):
        w, h = im.size
        scale = 640 / max(w, h)
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        x, y = (640 - nw) // 2, (640 - nh) // 2
        canvas = Image.new("RGB", (640, 640), (114, 114, 114))
        canvas.paste(im.resize((nw, nh), Image.Resampling.BILINEAR), (x, y))
        pixels = np.array(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255
        rows = self.session.run(None, {"images": pixels})[0][0].T
        ids = rows[:, 4:].argmax(1)
        scores = rows[:, 4:].max(1)
        indices = np.where(scores >= THRESHOLDS[ids])[0]
        selected = []
        results = []
        for i in indices[np.argsort(-scores[indices])][:250]:
            cx, cy, bw, bh = map(float, rows[i, :4])
            box = np.clip(
                (
                    np.array([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2])
                    - [x, y, x, y]
                )
                / [nw, nh, nw, nh],
                0,
                1,
            )
            if np.any(box[2:] <= box[:2]) or any(
                c == ids[i] and iou(box, b) > 0.45 for c, b in selected
            ):
                continue
            selected.append((ids[i], box))
            results.append(
                dict(
                    label=LABELS[ids[i]],
                    score=round(float(scores[i]), 4),
                    box=box.round(5).tolist(),
                )
            )
            if len(selected) == 30:
                break
        return results


if __name__ == "__main__":
    download()
    det = Detector()
    for path in (ROOT / "presentations/real-photo-v5/images").glob("*.jpg"):
        print(path.name, det.predict(Image.open(path).convert("RGB"))[:4])
