"""Render the actual experimental results without rounding up target passes."""

import json
from pathlib import Path

base = Path(__file__).resolve().parents[1]
load = lambda f: json.loads((base / "docs" / f).read_text())
first = load("transfer-results-expanded.json")
current = load("v2-results.json")
boxes = load("box-benchmark.json")
binary = load("binary-benchmark.json")["table"]


def pct(n, d):
    return f"{100 * n / d:.1f}%" if d else "—"


def table(report, compare=False):
    rows = []
    met = 0
    for label, r in report["classes"].items():
        tp, fp, fn = [r[k] for k in ("tp", "fp", "fn")]
        p = tp + fp
        den = tp + fn
        assert tp + fp + fn + r["tn"] == report.get("holdout", report.get("photos"))
        ok = bool(p and den and tp / p >= 0.8 and tp / den >= 0.8)
        met += ok
        prev = ""
        if compare:
            b = first["classes"][label]
            assert den == b["tp"] + b["fn"]
            prev = f"<td>{pct(b['tp'], den)}</td>"
        rows.append(
            f"<tr><th>{label.replace('_', ' ').title()}</th><td>{tp}/{den}</td><td>{fp}</td><td>{fn}</td>{prev}<td>{pct(tp, p)}</td><td>{pct(tp, den)}</td><td>{pct(2 * tp, p + den)}</td><td>{'Met' if ok else 'Below'}</td></tr>"
        )
    return f"""<div class="scroll"><table><thead><tr><th>Damage</th><th>Found</th><th>False alarms</th><th>Misses</th>{"<th>Old recall</th>" if compare else ""}<th>Precision</th><th>Recall</th><th>F1</th><th>80% goal</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div><p>{met} of {len(rows)} labels reached 80% for both precision and recall.</p>"""


d, c = binary["damage"], binary["clean"]
n = sum(d.values())
m = sum(c.values())
total = n + m
retries = d["retry"] + c["retry"]
dent = load("minor-dent-check.json")
tested = dent["screened_test_and_valid_with_dent"]
view = load("view-development.json")
bay = load('bay-check.json')
view_stats = bay['joint']


def routing(label, key):
    r = view[key]
    results = r["visible_results"]
    counts = [
        sum(n for name, n in results.items() if name.startswith(prefix))
        for prefix in ["Yes", "No clear", "Unclear", "Possible", "blocked"]
    ]
    assert sum(counts) == r["photos"]
    return (
        "<tr><th>"
        + label
        + "</th>"
        + "".join("<td>" + str(v) + "</td>" for v in counts)
        + "</tr>"
    )


body = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Nightshift | Model lab</title><link rel="stylesheet" href="/site/style.css">
<style>article{{margin-bottom:22px}}.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums}}th,td{{padding:12px;text-align:right;border-bottom:1px solid var(--line)}}th:first-child{{text-align:left}}thead{{color:var(--dim);font-size:14px}}td:last-child{{color:#ffc26f}}.metrics{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.metrics div{{background:#0a162a;border:1px solid var(--line);border-radius:14px;padding:16px}}strong{{color:#8efde9;display:block;font-size:32px}}main{{padding:34px 0}}h1{{font-size:clamp(38px,5vw,60px)}}h2{{font-size:25px}}@media(max-width:650px){{.metrics{{grid-template-columns:1fr}}}}</style>
<header><a href="/" class="logo"><b>///</b> NIGHTSHIFT</a><a href="/">← Photo workspace</a></header><main><small>MODEL LAB / RESEARCH PROTOTYPE</small><h1>What did the AI <em>get right?</em></h1><p>Development checks only. None establishes whether a vehicle can move or is safe to drive.</p>
<article><small>V4 / BUMPER AND ENGINE VIEWS</small><h2>Recognising the engine bay</h2><p>Five development folds grouped by author: {view_stats['tp']} of {bay['positive']} engine views found in {bay['photos']} pictures. {view_stats['fp']} other pictures were mistaken for engine views. Precision {view_stats['precision']:.1%}, recall {view_stats['recall']:.1%}. These provisional labels describe the view, not engine faults.</p><p>A second check looks at overlapping rear corners for a loose cover and paint marks. A dashed outline shows an area checked, not an exact detection. No independent accuracy figure is available for bumper separation. The earlier results below refer to previous versions.</p></article>
<article><small>V3 / PHOTO TYPE CHECK · SAME {total} IMAGES</small><h2>What changed with the view check?</h2><p>Exterior mode now checks the scene before analysis. Blocked means uncertain or a different view, not an undamaged vehicle.</p><div class="scroll"><table><thead><tr><th>Reference</th><th>Damage flagged</th><th>No clear damage</th><th>Unclear</th><th>Clearance cue only</th><th>Blocked</th></tr></thead><tbody>{routing("Damage", "damage")}{routing("Intact", "clean")}</tbody></table></div><p>This panel does not contain verified suspension or movement labels. Two user examples and two cabin photos helped develop the new checks; they are not independent accuracy evidence.</p></article>
<article><small>V2 / HISTORICAL SINGLE PHOTO · {total} IMAGES</small><h2>Did the website detect visible damage?</h2>
<div class="metrics"><div><strong>{pct(d["yes"], n)}</strong>Damaged photos flagged</div><div><strong>{pct(c["no"], m)}</strong>Intact photos called clear</div><div><strong>{pct(retries, total)}</strong>Unclear · needs another look</div></div>
<div class="scroll"><table><thead><tr><th>Reference</th><th>Yes</th><th>No clear damage</th><th>Unclear</th></tr></thead><tbody><tr><th>Damage ({n})</th><td>{d["yes"]}</td><td>{d["no"]}</td><td>{d["retry"]}</td></tr><tr><th>Intact ({m})</th><td>{c["yes"]}</td><td>{c["no"]}</td><td>{c["retry"]}</td></tr></tbody></table></div><p>All photos counted, including retries. The VehiDE damage photos often show close-ups. The Stanford Cars controls, selected by the Çekicin benchmark authors, mostly show whole vehicles. This difference can inflate results. The rules were revised on this set. Unclear answers fell from 87 to 30, but damaged views called clear rose from 7 to 14. This is not a blind test.</p></article>
<article><small>02 / TRAINED IMAGE CLASSIFIER · {current["holdout"]} PHOTOS</small><h2>Which damage labels were found?</h2><p>Fit on {current["training"]:,} photos and tuned on {current["validation"]:,} separate photos. Compared with the earlier model on the same development set. Each image may have several labels.</p>{table(current, True)}<p>Precision: how often a suggested tag was correct. Recall: how often a labelled condition was found. F1 balances both. Better recall can mean more false alarms.</p></article>
<article><small>03 / EXTERNAL YOLO11 DETECTOR · {boxes["photos"]:,} PHOTOS</small><h2>How often did a strong box match a damage type?</h2><p>VehiDE publisher validation images. Four shared categories, cutoff 0.60. This checks whether a label was present, not whether the box was positioned correctly.</p>{table(boxes)}<p>Boxes can miss damage outside the training categories. Counts are images, not unique cars. No mechanic’s assessments were used.</p></article><article><small>04 / NEW SOURCE · MINOR DENT</small><h2>Spotting damage vs naming the dent</h2><p>With the rules frozen, another {tested} annotated dent images gave {dent["answers"]["yes"]} positive answers ({pct(dent["answers"]["yes"], tested)}), {dent["answers"]["no"]} negative answers and {dent["answers"]["retry"]} retries. The system specifically named a dent in only {dent["named_dent"]} cases ({pct(dent["named_dent"], tested)}). This set has no intact examples, so it cannot measure false alarms.</p></article></main></html>"""
(base / "site/lab.html").write_text(body, encoding="utf8")
