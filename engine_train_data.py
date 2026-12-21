"""Find engine and auto-part positives in the training metadata. Keep the credit ledger private."""

import concurrent.futures
import csv

from engine_data import fetch, raw
from scripts import expand_pool as p

if __name__ == "__main__":
    p.FILES["human"] = (
        "v6/oidv6-train-annotations-human-imagelabels.csv",
        2474671021,
        "a0c8491396bfa736bec85cb172180bd3",
    )
    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        for i, _ in enumerate(
            pool.map(
                p.part, [("human", j) for j in range(0, p.FILES["human"][1], p.BLOCK)]
            )
        ):
            if i % 20 == 0:
                print(i, flush=True)
    labels = {}
    for line in p.lines(list(p.parts("human")), "human"):
        if b",/m/02mk9,1" in line or b",/m/0h8lsgn,1" in line:
            labels[line[:16].decode()] = "1"
    print("labels", len(labels), flush=True)
    data = []
    for line in p.lines(list(p.parts("credits")), "credits"):
        if line[:16].decode(errors="replace") not in labels:
            continue
        row = next(csv.reader([line.decode()]))
        if len(row) == len(p.FIELDS) and row[4] == p.LICENSE and row[1] == "train":
            data.append({**dict(zip(p.FIELDS, row)), "Engine": "1"})
    print("candidates", len(data), flush=True)
    with (
        concurrent.futures.ThreadPoolExecutor(10) as pool,
        (raw / "engine-train-ledger.csv").open(
            "w", encoding="utf8", newline=""
        ) as file,
    ):
        writer = csv.DictWriter(file, fieldnames=[*p.FIELDS, "Engine", "sha256"])
        writer.writeheader()
        for i, row in enumerate(pool.map(fetch, data)):
            if row:
                writer.writerow(row)
                file.flush()
            if i % 100 == 0:
                print(i, flush=True)
