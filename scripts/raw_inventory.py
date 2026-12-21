"""Count CRC-checked complete local ZIP entries even in interrupted downloads."""

from pathlib import Path
import csv, hashlib, struct, zlib, collections

raw = Path(__file__).resolve().parents[1] / "data/raw"


def members(path, limit):
    with path.open("rb") as f:
        while f.tell() + 30 <= limit:
            h = struct.unpack("<4s5H3I2H", f.read(30))
            if h[0] in (b"PK\x01\x02", b"PK\x05\x06"):
                return
            if h[0] != b"PK\x03\x04" or h[2] & 9 or h[3] not in (0, 8):
                raise ValueError(h)
            crc, size, length, n, m = h[6:]
            if f.tell() + n + m > limit:
                return
            name = f.read(n).decode()
            extra = f.read(m)
            if size == 0xFFFFFFFF:
                length, size = struct.unpack_from("<QQ", extra, 4)
            if f.tell() + size > limit:
                return
            data = f.read(size)
            if h[3] == 8:
                data = zlib.decompress(data, -15)
            if len(data) != length or zlib.crc32(data) != crc:
                raise ValueError(name)
            if name.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                yield name, data


seen = set()
with (raw / "inventory.csv").open("w", encoding="utf8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["source", "file", "sha256"])
    for key in ("vehide", "dent", "open_cars"):
        path = raw / (key + ".part")
        if key == "open_cars":
            entries = (
                (p.name, p.read_bytes()) for p in sorted((raw / key).glob("*.jpg"))
            )
        else:
            limit = path.stat().st_size
            print(key, limit, "bytes")
            entries = members(path, limit)
        counts = collections.Counter()
        for name, data in entries:
            if key == "open_cars" and not (
                data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9")
            ):
                continue
            digest = hashlib.sha256(data).hexdigest()
            seen.add(digest)
            counts[name.split("/")[0] if "/" in name else "root"] += 1
            writer.writerow([key, name, digest])
        print(
            key,
            counts.most_common(5),
            sum(counts.values()),
            "cumulative distinct",
            len(seen),
        )
