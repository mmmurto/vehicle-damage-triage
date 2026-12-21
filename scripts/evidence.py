"""Build a separate evidence booklet, not the dissertation. Requires ReportLab and Pillow."""

from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
from PIL import Image

root = Path(__file__).resolve().parents[1]
folder = root / "docs/evidence"
out = folder / "Nightshift-evidence.pdf"
c = canvas.Canvas(str(out), pagesize=(960, 680))
c.setTitle("Nightshift | Local prototype evidence")
pages = [
    (
        "The local workspace",
        "The website runs at http://127.0.0.1:8765 on the dissertation laptop. The researcher can upload up to eight views of a single vehicle. The desktop screenshot shows the initial state. No hosted image service is needed.",
    ),
    (
        "An open roof is not a crash",
        "CLIP suggests a convertible with its roof down. The expanded VehiDE model returns no label above the threshold. Neither tells us the car is safe. The review requests additional views. This photograph is a demonstration, not a test of all convertibles.",
    ),
    (
        "A confirmed roof hazard",
        "The image model suggests a heavy impact. The user confirms a crushed roof or frame. A separate rule recommends not driving and seeking help. This illustrates the rule, not a verified inspection result.",
    ),
    (
        "Small-screen layout",
        "Chrome rendered the same website in a 390 by 840 pixel viewport. This is a responsive layout check on the laptop, not a test on a physical phone. The server listens only on this laptop.",
    ),
    (
        "Collection and duplicate checks",
        "A fixed scan of 21,070 files excluded all 765 files belonging to potential duplicate pairs, leaving 20,305 candidates. The live total uses exact file hashes and may be higher. Candidate photos are not verified vehicles or expert labels.",
    ),
    (
        "Comparing two training runs",
        "Both runs used 561 held-out images. The larger model trained on 10,789 photos. It missed 18 of 37 shattered-glass labels and 23 of 26 punctures. These are damage categories, not driving decisions. Vehicle independence remains unverified.",
    ),
    (
        "Collecting independent judgments",
        "The reviewer sees the photographs without AI suggestions. Observations and actions are recorded separately. The form shown is empty; no expert review is claimed. The agreement script compares private exports before adjudication.",
    ),
]


def header(i, title):
    c.setFillColorRGB(0.02, 0.13, 0.22)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(
        36,
        648,
        "NIGHTSHIFT    /    RESEARCH EVIDENCE                                      21 DEC 2026",
    )
    c.drawRightString(922, 648, f"{i:02d}   /   08")
    c.setFont("Helvetica-Bold", 24)
    c.drawString(36, 609, title)


for i, (title, caption) in enumerate(pages, 1):
    header(i, title)
    path = next(folder.glob(f"{i:02d}-*.png"))
    with Image.open(path) as im:
        w, h = im.size
    s = min(890 / w, 475 / h)
    c.drawImage(str(path), (960 - w * s) / 2, 110, w * s, h * s)
    c.setFont("Helvetica", 13)
    for j, line in enumerate(simpleSplit(caption, "Helvetica", 13, 882)):
        c.drawString(36, 82 - j * 17, line)
    c.setFont("Helvetica", 9)
    c.drawString(
        36,
        18,
        "Local browser capture   /   " + path.name + "   /   Photo credits on page 8",
    )
    c.showPage()
header(8, "Photographs and research records")
y = 570
text = (root / "presentations/real-photo-v5/PHOTO_SOURCES.md").read_text(
    encoding="utf8"
)
for section in text.split("## ")[1:5]:
    for i, line in enumerate(section.strip().splitlines()[:5]):
        c.setFont("Helvetica" if i else "Helvetica-Bold", 11 if i else 13)
        c.drawString(36, y, line.replace("—", "-"))
        y -= 17
    y -= 13
for line in [
    "Reproductions displayed at website scale. The photographs retain their original licenses.",
    "Training: VehiDE v2, DOI 10.34740/kaggle/ds/3685629. Additional candidates: Open Images and Minor Dent, DOI 10.5281/zenodo.16934368.",
    "Model: CLIP ViT-B/32, quantized ONNX conversion by Xenova, plus locally fitted ridge heads.",
    "Audit: docs/screening-2026-12-21.json. Results: docs/transfer-results-expanded.json. No inspection outcomes measured.",
    "Project: https://github.com/mmmurto/vehicle-damage-triage/tree/feature/local-triage",
]:
    c.setFont("Helvetica", 11)
    c.drawString(36, y, line)
    y -= 20
c.showPage()
c.save()
