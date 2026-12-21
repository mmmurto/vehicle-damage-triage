"""Refresh local-only count of fully decoded candidate images and repeated bytes."""

import io, hashlib, json, sqlite3, time, zipfile, sys, os
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parents[1]
raw = root / "data/raw"
local = root / ".local"
db = sqlite3.connect(local / "decoded.db")
db.execute(
    "create table if not exists files(source text,name text,stamp text,sha text,width integer,height integer,primary key(source,name))"
)


def record(src, name, stamp, load):
    if db.execute(
        "select 1 from files where source=? and name=? and stamp=?", (src, name, stamp)
    ).fetchone():
        return
    try:
        data = load()
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            w, h = im.size
        sha = hashlib.sha256(data).hexdigest()
        db.execute(
            "insert or replace into files values(?,?,?,?,?,?)",
            (src, name, stamp, sha, w, h),
        )
    except (OSError, ValueError, zipfile.BadZipFile):
        print("Invalid image skipped", src, flush=True)


def refresh():
    for src in ("vehide", "dent"):
        path = raw / (src + ".part")
        if not path.exists() or not zipfile.is_zipfile(path):
            continue
        with zipfile.ZipFile(path) as z:
            for i, item in enumerate(z.infolist()):
                if not item.filename.lower().endswith(
                    (".jpg", ".png", ".jpeg", ".webp")
                ):
                    continue
                record(src, item.filename, str(item.CRC), lambda: z.read(item))
                if i % 500 == 0:
                    db.commit()
                    print(src, i, flush=True)
    for p in (raw / "open_cars").glob("*.jpg"):
        record("open", p.name, str(p.stat().st_mtime_ns), p.read_bytes)
    db.commit()
    info = dict(db.execute("select source,count(*) from files group by source"))
    info["distinct"] = db.execute("select count(distinct sha) from files").fetchone()[0]
    info["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    print(info, flush=True)
    tmp = local / "progress.tmp"
    tmp.write_text(json.dumps(info))
    os.replace(tmp, local / "progress.json")


for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 1):
    if _:
        time.sleep(90)
    refresh()
