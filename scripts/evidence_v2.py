"""Build a separate evidence booklet, not the dissertation. Requires ReportLab and Pillow."""

from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
from PIL import Image

root = Path(__file__).resolve().parents[1]
folder = root / "docs/evidence-v2"
out = folder / "Nightshift-v2-evidence.pdf"
c = canvas.Canvas(str(out), pagesize=(960, 680))
c.setTitle("Nightshift | Local prototype evidence")
pages = [
    [
        "One photo, one visible-damage question",
        "The previous workflow asked for four angles and reviewer input. This revision provides a photo-level finding with one image. The new tools include interior scene matching, a warning guide and a personal garage.",
    ],
    [
        "Convertible: no clear damage detected",
        "The BMW photo was a development example. The detector produced a weaker dent signal below the strong-box cutoff, not a proven defect. There is no mandatory checklist. A clear finding applies only to this view.",
    ],
    [
        "Possible damage: show the evidence",
        "The external detector draws numbered regions. These are model suggestions, not verified faults. A separate image classifier supplies additional tags. The red warning is a precaution, not a mechanical diagnosis.",
    ],
    [
        "From 45,935 files to 45,152 review candidates",
        "We quarantined 783 entries linked by exact or perceptual matches. The remaining files need manual checks for labels, provenance, privacy and vehicle identity. The supervised model used 9,599 training photos and 1,190 validation photos.",
    ],
    [
        "What the percentages mean",
        "The 673 development photos informed the rule revision. Damaged photos called clear rose from 7 to 14. In a separate positive-only check of 445 annotated dent photos, 358 showed a damage alert but only 117 were tagged dent. No driving safety accuracy was measured.",
    ],
    [
        "Dashboard lights: a manual reference",
        "Select the symbol and whether it is steady or flashing. The guide has 15 states and a local voice option. It does not connect to vehicle electronics or identify faults by itself. Follow the vehicle handbook.",
    ],
    [
        "Private owner log",
        "The browser stores notes only when the user saves them. Reviews, repairs and issue tracking remain separate from AI results and expert labels. This screen uses a clean test profile.",
    ],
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
    "Website-scale photos with model overlays. The photographs retain their original licenses.",
    "Training: VehiDE v2, DOI 10.34740/kaggle/ds/3685629. Additional candidates: Open Images and Minor Dent, DOI 10.5281/zenodo.16934368.",
    "Model: CLIP ViT-B/32, quantized ONNX conversion by Xenova, local ridge head, YOLO11 by shanexf / Cekicin.",
    "Audit: docs/screening-expanded.json. Results: docs/nightshift-v2.md. No inspection outcomes measured.",
    "Project: https://github.com/mmmurto/vehicle-damage-triage/tree/feature/nightshift-v2",
]:
    c.setFont("Helvetica", 11)
    c.drawString(36, y, line)
    y -= 20
c.showPage()
c.save()
