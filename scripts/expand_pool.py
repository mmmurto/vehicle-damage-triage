"""Private Open Images train candidate acquisition (CPU only)."""

import csv
import hashlib
import io
import os
import re
import shutil
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
OUT = RAW / "open_train"
META = OUT / "meta"
FILES = {
    "credits": (
        "2018_04/train/train-images-boxable-with-rotation.csv",
        638407721,
        "a4ac0bcedb5c2df4d1b1230dc6b41b8f",
    ),
    "boxes": (
        "v6/oidv6-train-annotations-bbox.csv",
        2258447590,
        "3c3e70cfaba5757ea5c2604b19cac3b2",
    ),
}
BLOCK = 8 * 1024**2
LOCAL = threading.local()


def log(*args):
    print(time.strftime("%F %T"), *args, flush=True)


def session():
    if not hasattr(LOCAL, "http"):
        LOCAL.http = requests.Session()
    return LOCAL.http


def part(job):
    key, start = job
    url, size, etag = FILES[key]
    end = min(start + BLOCK, size) - 1
    path = META / f"{key}-{start:010d}"
    if path.exists() and path.stat().st_size == end - start + 1:
        return
    tmp = path.with_suffix(".tmp")
    for attempt in range(60):
        offset = start + (tmp.stat().st_size if tmp.exists() else 0)
        if offset == end + 1:
            tmp.replace(path)
            return
        last = min(end, offset + 1024**2 - 1)
        try:
            with session().get(
                "https://storage.googleapis.com/openimages/" + url,
                headers={"Range": f"bytes={offset}-{last}"},
                stream=True,
                timeout=(10, 40),
            ) as r:
                if (
                    r.status_code != 206
                    or r.headers.get("Content-Range") != f"bytes {offset}-{last}/{size}"
                    or r.headers.get("ETag", "").strip('"') != etag
                ):
                    raise ValueError((r.status_code, r.headers.get("Content-Range")))
                with tmp.open("ab") as f:
                    for block in r.iter_content(32768):
                        f.write(block)
        except (requests.RequestException, ValueError) as e:
            log(job, attempt, str(e)[-95:])
            time.sleep(2)
    raise RuntimeError(job)


def metadata():
    META.mkdir(parents=True, exist_ok=True)
    jobs = [
        (key, i) for key, (_, size, _) in FILES.items() for i in range(0, size, BLOCK)
    ]
    jobs.sort(key=lambda job: job[1] / FILES[job[0]][1])
    log("metadata", len(jobs), "parts", os.getpid())
    with ThreadPoolExecutor(8) as pool:
        for i, _ in enumerate(pool.map(part, jobs), 1):
            if i % 5 == 0:
                log("parts", i)
    log("metadata downloaded")


CREDITS = RAW / "expand_credits.csv"
LICENSE = "https://creativecommons.org/licenses/by/2.0/"
BUCKET = "https://open-images-dataset.s3.amazonaws.com/train/"
TARGET = 18500
WORKERS = 12
LIMIT = 14_500_000_000  # reserve ~3.5 GB for metadata, logs, allocation overhead
FIELDS = "ImageID Subset OriginalURL OriginalLandingURL License AuthorProfileURL Author Title OriginalSize OriginalMD5 Thumbnail300KURL Rotation".split()
BOX = "Source LabelName Confidence XMin XMax YMin YMax IsOccluded IsTruncated IsGroupOf IsDepiction IsInside".split()
HEADER = FIELDS + BOX + ["DownloadURL", "SHA256", "Bytes", "Width", "Height"]


def parts(key):
    size = FILES[key][1]
    for start in range(0, size, BLOCK):
        path = META / f"{key}-{start:010d}"
        if not path.exists() or path.stat().st_size != min(BLOCK, size - start):
            break
        yield path


def lines(paths, key):
    carry = b""
    digest = hashlib.md5()
    for path in paths:
        data = path.read_bytes()
        digest.update(data)
        buf = io.BytesIO(carry + data)
        carry = b""
        for line in buf:
            if line.endswith(b"\n"):
                yield line
            else:
                carry = line
    if len(paths) * BLOCK >= FILES[key][1]:
        if digest.hexdigest() != FILES[key][2]:
            raise ValueError("Metadata checksum failed: " + key)
        if carry:
            yield carry


def candidates(boxes, credits, skip, minimum=0.30):
    # Read complete records from contiguous prefixes while transfers continue.
    best = {}
    for line in lines(boxes, "boxes"):
        if b",/m/0k4j," not in line:
            continue
        row = line.decode().strip().split(",")
        ident = row[0]
        if ident in skip or row[2:4] != ["/m/0k4j", "1"] or row[8:13] != ["0"] * 5:
            continue
        left, right, top, bottom = map(float, row[4:8])
        area = (right - left) * (bottom - top)
        if area > best.get(ident, (minimum,))[0]:
            best[ident] = (area, row[1:13])
    result = {}
    reader = csv.reader(line.decode("utf8") for line in lines(credits, "credits"))
    if next(reader) != FIELDS:
        raise ValueError("Unexpected header")
    for row in reader:
        if (
            len(row) == len(FIELDS)
            and row[0] in best
            and row[1] == "train"
            and row[4] == LICENSE
            and re.fullmatch("[0-9a-f]{16}", row[0])
        ):
            result[row[0]] = row + best[row[0]][1] + [BUCKET + row[0] + ".jpg"]
    return list(result.values())


def fetch(row):
    for attempt in range(3):
        try:
            with session().get(row[-1], timeout=(7, 18), stream=True) as response:
                if response.status_code in (403, 404):
                    return None
                response.raise_for_status()
                if not 0 < int(response.headers.get("Content-Length", 0)) <= 5_000_000:
                    return None
                data = response.content
            with Image.open(io.BytesIO(data), formats=["JPEG"]) as image:
                w, h = image.size
                if min(w, h) < 240 or w * h > 25000000:
                    return None
                image.load()
            return data, hashlib.sha256(data).hexdigest(), w, h
        except (
            requests.RequestException,
            OSError,
            ValueError,
            Image.DecompressionBombError,
        ):
            if attempt < 2:
                time.sleep(1 + attempt)
    return None


def acquire():
    log("photo worker", os.getpid())
    skip = {p.stem for p in (RAW / "open_cars").glob("*.jpg")}
    for name in ("candidate_credits.csv", "test_credits.csv"):
        with (RAW / name).open(encoding="utf8", newline="") as stream:
            skip.update(r["ImageID"] for r in csv.DictReader(stream))
    db = sqlite3.connect((ROOT / ".local/decoded.db").as_uri() + "?mode=ro", uri=True)
    seen = {r[0] for r in db.execute("select distinct sha from files")}
    db.close()
    log("baseline distinct", len(seen), "reserved IDs", len(skip))
    kept = {}
    used = 0
    if CREDITS.exists():
        with CREDITS.open(encoding="utf8", newline="") as stream:
            for r in csv.reader(stream):
                if len(r) != len(HEADER) or r[0] == "ImageID":
                    continue
                path = OUT / (r[0] + ".jpg")
                if not path.exists():
                    continue
                if hashlib.sha256(path.read_bytes()).hexdigest() != r[-4]:
                    raise ValueError("Changed file: " + path.name)
                kept[r[0]] = r
                used += path.stat().st_size
                seen.add(r[-4])
                skip.add(r[0])
    if {p.stem for p in OUT.glob("*.jpg")} != kept.keys():
        raise ValueError("Uncredited JPEG; audit before restarting")
    temp = OUT / "credits.tmp"
    with temp.open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(HEADER)
        writer.writerows(kept.values())
    temp.replace(CREDITS)
    count = len(kept)
    last = None
    minimum = 0.30
    with (
        CREDITS.open("a", encoding="utf8", newline="") as stream,
        ThreadPoolExecutor(WORKERS) as pool,
    ):
        writer = csv.writer(stream)
        while count < TARGET:
            boxes, credits = list(parts("boxes")), list(parts("credits"))
            state = len(boxes), len(credits)
            if not boxes or not credits or state == last:
                time.sleep(15)
                continue
            queue = candidates(boxes, credits, skip, minimum)
            last = state
            log("prefix blocks", state, "min area", minimum, "new eligible", len(queue))
            for start in range(0, len(queue), 96):
                batch = queue[start : start + 96]
                before = count
                for row, result in zip(batch, pool.map(fetch, batch)):
                    skip.add(row[0])
                    if not result or result[1] in seen:
                        continue
                    data, sha, w, h = result
                    if (
                        used + len(data) > LIMIT
                        or shutil.disk_usage(OUT).free < 2_000_000_000
                    ):
                        log("disk stop", used, count)
                        return
                    path = OUT / (row[0] + ".jpg")
                    tmp = path.with_suffix(".part")
                    tmp.write_bytes(data)
                    writer.writerow(row + [sha, len(data), w, h])
                    stream.flush()
                    tmp.replace(path)
                    seen.add(sha)
                    used += len(data)
                    count += 1
                    if count == TARGET:
                        log("target reached", count, used)
                        return
                log(
                    "saved",
                    count,
                    "bytes",
                    used,
                    "batch",
                    count - before,
                    "/",
                    len(batch),
                )
            if all(
                n * BLOCK >= FILES[k][1] for n, k in zip(state, ("boxes", "credits"))
            ):
                if minimum == 0.30:
                    minimum = 0.10
                    last = None
                    continue
                log("exhausted", count)
                return


def audit():
    db = sqlite3.connect((ROOT / ".local/decoded.db").as_uri() + "?mode=ro", uri=True)
    seen = {r[0] for r in db.execute("select distinct sha from files")}
    db.close()
    baseline = len(seen)
    ids = {p.stem for p in (RAW / "open_cars").glob("*.jpg")}
    paths = {p.stem for p in OUT.glob("*.jpg")}
    size = 0
    with CREDITS.open(encoding="utf8", newline="") as stream:
        reader = csv.DictReader(stream)
        for r in reader:
            key = r["ImageID"]
            if key not in paths:
                continue  # live additions after the directory snapshot
            data = (OUT / (key + ".jpg")).read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            area = (float(r["XMax"]) - float(r["XMin"])) * (
                float(r["YMax"]) - float(r["YMin"])
            )
            if (
                key in ids
                or sha in seen
                or sha != r["SHA256"]
                or len(data) != int(r["Bytes"])
                or r["License"] != LICENSE
                or r["Subset"] != "train"
                or area <= 0.10
                or r["LabelName"] != "/m/0k4j"
                or r["Confidence"] != "1"
                or r["DownloadURL"] != BUCKET + key + ".jpg"
                or any(r[k] != "0" for k in BOX[-5:])
            ):
                raise ValueError(key)
            ids.add(key)
            seen.add(sha)
            size += len(data)
    if len(seen) - baseline != len(paths):
        raise ValueError("Uncredited file(s)")
    log("verified", len(paths), "JPEG bytes", size, "combined distinct", len(seen))


if __name__ == "__main__":
    if sys.argv[1:] == ["--metadata"]:
        metadata()
    elif sys.argv[1:] == ["--audit"]:
        audit()
    elif not sys.argv[1:]:
        acquire()
    else:
        sys.exit("Use --metadata, --audit or no arguments (photos)")
