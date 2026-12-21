"""Turn the recorded pilot results into a static, local, aggregate-only comparison."""

from pathlib import Path
import json, html

root = Path(__file__).resolve().parents[1]


def read(suffix):
    return json.loads((root / f"docs/transfer-results{suffix}.json").read_text())


small = read("")
large = read("-expanded")
assert large["holdout"] == small["holdout"]
rows = []
for label, r in large["classes"].items():
    baseline = small["classes"][label]
    total = r["tp"] + r["fn"]
    n = r["tp"] + r["fp"]
    assert total == baseline["tp"] + baseline["fn"]
    precision = f"{100 * r['tp'] / n:.1f}%" if n else "—"
    rows.append(f"""<tr><th>{html.escape(label.replace("_", " ").title())}</th><td>{total}</td>
    <td>{baseline["tp"]}</td><td>{r["tp"]}</td><td>{r["fn"]}</td><td>{r["fp"]}</td><td>{precision}</td>
    <td><progress aria-label="Recall" value="{r["tp"]}" max="{total}"></progress> {100 * r["tp"] / total:.1f}%</td></tr>""")
page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nightshift | Model evidence</title><link rel="stylesheet" href="/site/style.css">
<style>table{{border-collapse:collapse;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums}}th,td{{text-align:right;padding:14px;border-bottom:1px solid #253958}}th:first-child{{text-align:left}}thead{{color:var(--dim);font-size:14px}}progress{{width:100px;margin-right:12px}}article{{overflow:auto}}td:nth-child(4){{color:var(--mint)}}td:nth-child(5){{color:#ffb787}}h2{{font-size:clamp(30px,4vw,52px);letter-spacing:-.04em;margin:12px 0}}main{{padding:42px 0}}.grid{{margin-top:20px}}article p:last-child{{margin-bottom:0}}@media print{{body,td,thead,small,p,td:nth-child(n){{color:black}}header{{display:none}}article{{background:white}}table{{font-size:10px}}td,th{{padding:5px}}}}</style>
<header><a href="/" class="logo"><b>///</b> NIGHTSHIFT</a><a href="/">← Back to workspace</a></header><main>
<small>MODEL LAB &nbsp; / &nbsp; VEHIDE V2 &nbsp; • &nbsp; INTERNAL PILOT</small>
<h2>What did the model <em>miss?</em></h2>
<p>Two training runs. Same {large["holdout"]} held-out photos. Each photo can have several types of damage.</p>
<article><small>01 / DAMAGE LABELS &nbsp; • &nbsp; FIXED SCORE THRESHOLD 0.5</small>
<p>Run A used {small["training"]:,} training photos. Run B used {large["training"]:,}. The last four columns describe Run B.</p>
<table><thead><tr><th>Visible label</th><th>Labelled</th><th>A found</th><th>B found</th><th>Missed</th><th>False alarms</th><th>Precision</th><th>Recall</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
<p>Precision: how often a warning matched the label. Recall: how much of the labelled damage the model found.</p></article>
<div class="grid"><article><small>02 / METHOD</small><p>Frozen CLIP image features with seven linear classifiers. One filename date was held out. Related cars could still appear in both groups.</p></article>
<article><small>03 / LIMITS</small><p>These are damage labels, not inspection outcomes. A missed label does not mean the car is safe. No expert action accuracy has been measured.</p></article></div></main></html>"""
(root / "site/lab.html").write_text(page, encoding="utf8")
