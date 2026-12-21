"""Build a local candidate queue, never an automatic training or test split."""

import csv, json, sqlite3, collections, hashlib, time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
raw = root / "data/raw"
local = root / ".local"
audit = json.loads((local / "group-audit.json").read_text())
# Restrict to precisely the snapshot seen by the hash screen, even during new downloads.
rows = list(
    csv.DictReader((raw / "hash-snapshot.csv").open(encoding="utf8", newline=""))
)
files = {(row["source"], row["file"]): row["sha256"] for row in rows}
assert len(files) == len(rows) == sum(audit["sources"].values())
flagged = set()
with (raw / "review_pairs.csv").open(encoding="utf8", newline="") as f:
    for pair in csv.DictReader(f):
        for side in "ab":
            flagged.add((pair["source_" + side], pair["name_" + side]))
credits = set()
for name in ["candidate_credits.csv", "test_credits.csv"]:
    with (raw / name).open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f):
            if row["License"] == "https://creativecommons.org/licenses/by/2.0/":
                credits.add(row["ImageID"] + ".jpg")
with sqlite3.connect(local / "decoded.db") as db:
    decoded = {
        (s, n): (sha, w, h)
        for s, n, sha, w, h in db.execute(
            "select source,name,sha,width,height from files"
        )
    }
if (raw / "expand_credits.csv").exists():
    with (raw / "expand_credits.csv").open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f):
            if (
                row["License"] == "https://creativecommons.org/licenses/by/2.0/"
                and row["Height"]
            ):
                name = row["ImageID"] + ".jpg"
                credits.add(name)
                decoded["extension", name] = (
                    row["SHA256"],
                    int(row["Width"]),
                    int(row["Height"]),
                )
counts = collections.Counter()
reasons = collections.Counter()
seen = set()
fingerprint = hashlib.sha256()
with (raw / "screened-candidates.csv").open("w", encoding="utf8", newline="") as f:
    out = csv.writer(f)
    out.writerow(["source", "file", "sha256", "width", "height", "status"])
    for key, digest in sorted(files.items()):
        source, name = key
        if key in flagged:
            reasons["hash_pair"] += 1
            continue
        if source in ("open", "extension") and name not in credits:
            reasons["missing_credit"] += 1
            continue
        detail = decoded.get((source, name))
        if not detail or detail[0] != digest:
            reasons["decode_not_confirmed"] += 1
            continue
        if min(detail[1:]) < 240:
            reasons["small"] += 1
            continue
        if digest in seen:
            reasons["exact"] += 1
            continue
        seen.add(digest)
        counts[source] += 1
        fingerprint.update(bytes.fromhex(digest))
        out.writerow([source, name, digest, *detail[1:], "needs_manual_review"])
report = dict(
    local_time=time.strftime("%Y-%m-%d %H:%M:%S"),
    inventory_entries=len(files),
    inventory_byte_distinct=len(set(files.values())),
    excluded=dict(reasons),
    remaining=dict(counts),
    total_candidates=len(seen),
    ordered_digest_sha256=fingerprint.hexdigest(),
    screen=audit,
)
print(report)
if "extension" in audit["sources"]:
    summary = dict(
        distinct=audit["byte_distinct"],
        open=audit["sources"]["open"] + audit["sources"]["extension"],
        screened=len(seen),
        updated=report["local_time"],
        setAside=sum(reasons.values()),
    )
    (local / "extension-summary.json").write_text(json.dumps(summary))
(local / "screening.json").write_text(json.dumps(report, indent=2) + "\n")
