# Private Open Images train expansion

This is a review queue, **not** a set of undamaged labels or a new dissertation train/test assignment. The target is 18,500 new byte-distinct photos (45,645 combined if reached, from 27,145 in `.local/decoded.db`). No changes to the existing counters or screening scripts: those do not automatically include this directory.

## Inputs and selection

- [Open Images v6 train bounding boxes](https://storage.googleapis.com/openimages/v6/oidv6-train-annotations-bbox.csv) joined on `ImageID` to [train image metadata](https://storage.googleapis.com/openimages/2018_04/train/train-images-boxable-with-rotation.csv). The script pins lengths and ETags and checks the MD5 of each complete metadata stream when parsed. While fetching, only contiguous complete blocks are parsed; the queue is provisional until acquisition and audit complete.
- Require train, `https://creativecommons.org/licenses/by/2.0/`, Car `/m/0k4j`, confidence 1, and zero occlusion, truncation, group, depiction and inside flags on the selected box. Prefer area >30% of the frame. Only if the complete strict queue runs out, retry with >10%, keeping the other filters. One qualifying box per ID, largest in the prefix at selection. No new validation/test mining. Order depends on network progress, not random sampling.
- Download `https://open-images-dataset.s3.amazonaws.com/train/<ImageID>.jpg`. Require full JPEG decode, both dimensions ≥240, ≤25 MP, ≤5 MB. Reserve prior Open Images filenames and both earlier credits lists. Exclude SHA-256 repeats against the prior decoded database and this run. Distinct bytes do not imply distinct vehicles. Review real passenger-car content, damage, privacy, attribution, near duplicates and related vehicles before any split or use. Check rights at the original landing page; source license metadata is not independent clearance. Do not publish raw data.

## Private outputs and audit

- `data/raw/open_train/<ImageID>.jpg` — unchanged downloaded bytes, staged as `.part` and renamed after the credit is flushed. `meta/` holds download blocks. `meta.log` and `run.log` are the current background logs.
- `data/raw/expand_credits.csv` — UTF-8 CSV with header, one row per saved ID. Use `csv.DictReader` with `newline=''`, not line counts. Columns: `ImageID,Subset,OriginalURL,OriginalLandingURL,License,AuthorProfileURL,Author,Title,OriginalSize,OriginalMD5,Thumbnail300KURL,Rotation,Source,LabelName,Confidence,XMin,XMax,YMin,YMax,IsOccluded,IsTruncated,IsGroupOf,IsDepiction,IsInside,DownloadURL,SHA256,Bytes,Width,Height`. The first 12 are the original metadata; `OriginalMD5` is **not** the local checksum. `SHA256`, `Bytes`, `Width`, `Height` refer to the downloaded JPEG. Treat external titles/authors as untrusted text. A live reader should join to finalized `.jpg` filenames; a credit may briefly precede the rename.
- From repository root, `.local/env/Scripts/python.exe scripts/expand_pool.py --audit` hashes the current directory snapshot and checks coverage, IDs, credit fields, box filters and distinctness against the original `.local/decoded.db` (read only). Do not fold this directory into that baseline before auditing. Repeat after the final log entry.

## Resume on Windows

Check the process IDs in the logs first. Run at most **one** metadata process and **one** photo process. If stopped, run these from repository root in separate PowerShell terminals; skip metadata if `metadata downloaded` was logged. No new dependencies or GPU required.

```powershell
.local/env/Scripts/python.exe -u scripts/expand_pool.py --metadata >> data/raw/open_train/meta.log 2>&1
.local/env/Scripts/python.exe -u scripts/expand_pool.py >> data/raw/open_train/run.log 2>&1
```

Metadata: eight threads, 1 MiB HTTP ranges within 8 MiB blocks, 347 blocks total. Partial blocks resume by byte offset. Photo worker: 12 threads, batches of up to 96, three attempts for transient errors, connection reuse. It waits for growing prefixes; if metadata stops early, restart that process. Restarting the photo worker verifies prior JPEG hashes and rewrites the ledger from finalized files before appending; leave the CSV closed in spreadsheet software. Uncredited JPEGs cause a stop for review. Look for `target reached`, `exhausted`, `disk stop` or a traceback. JPEG payload is capped at 14.5 GB plus 2,896,855,311 bytes of metadata and room for credits/logs within the 18 GB expansion budget.

## Launch test (2026-12-21, local machine time)

Large uninterrupted transfers failed; smaller resumable ranges progressed. At 22:18:55 the audit verified 671 new files (220,738,725 JPEG bytes), 27,816 combined. The photo worker was then restarted; its next full batch reached 767, confirming resume rather than recounting. These are historical checkpoints, not final counts. Use the live audit above.
