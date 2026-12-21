"""Compare independent reviewer exports before adjudication. Outputs aggregate counts only."""

import sys, json, re
from pathlib import Path

choices = ["Low visible concern", "Inspection required", "Do not drive", "Exclude"]


def parse(path):
    data = json.loads(Path(path).read_text(encoding="utf8"))
    if not data or len({r["reviewer"] for r in data}) != 1:
        raise ValueError("Expected a single reviewer and at least one case")
    labels = {}
    for r in data:
        key = r["caseId"]
        if (
            r["protocol"] != "nightshift-independent-1"
            or not re.fullmatch("[a-f0-9]{64}", key)
            or key in labels
        ):
            raise ValueError("Invalid or duplicate case")
        labels[key] = choices.index(r["action"])
    return data[0]["reviewer"], labels


def compare(a, b):
    matched = a.keys() & b.keys()
    cm = [[0] * 4 for _ in choices]
    for key in matched:
        cm[a[key]][b[key]] += 1
    # Keep scope disagreements visible; report three-action kappa on mutual inclusions.
    tab = [r[:3] for r in cm[:3]]
    n = sum(map(sum, tab))
    observed = expected = kappa = None
    if n:
        observed = sum(tab[i][i] for i in range(3)) / n
        expected = sum(sum(row) * sum(col) for row, col in zip(tab, zip(*tab))) / (
            n * n
        )
        if expected < 1:
            kappa = (observed - expected) / (1 - expected)
    return {
        "choices": choices,
        "rows_A_columns_B": cm,
        "matched": len(matched),
        "unmatched_A": len(a) - len(matched),
        "unmatched_B": len(b) - len(matched),
        "both_in_scope": n,
        "observed_agreement": observed,
        "expected_agreement": expected,
        "cohens_kappa": kappa,
    }


if __name__ == "__main__":
    ra, a = parse(sys.argv[1])
    rb, b = parse(sys.argv[2])
    if ra == rb:
        raise ValueError("Different reviewers required")
    print(json.dumps(compare(a, b), indent=2))
