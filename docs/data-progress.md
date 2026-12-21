# Local dataset audit — 2026-12-21

**Updated after the interrupted acquisition below.** The two archives subsequently completed. Only the Open Images pool is still growing. Do not combine prior release totals or sum snapshots.

- **VehiDE v2**: 2,228,787,429 bytes; ZIP CRC test passed. 11,350 train + 2,272 validation = 13,622 images, 29,555 + 5,932 = 35,487 COCO regions. The embedded cleaning report records 323 removed v1 images. Release DOI 10.34740/kaggle/ds/3685629. Use the release README: annotations, metadata, packaging CC BY-NC 4.0; third-party photos are not blanket-cleared. No raw publication. See ../ml/README.md.
- **Minor Dent**: 51,772,947 bytes; ZIP CRC and published MD5 passed. 1,568 train + 449 valid + 224 test = 2,241 rather than 2,242 in one README. 1,952 new distinct file hashes. Embedded readme describes stretched 640×640 photos, no augmentations; this does not exclude upstream duplication. Not trained on here.
- **Open Images**: 2,930 validation and 8,848 test metadata candidates, not counts of downloaded controls. See scripts/open_cars.py (validation), scripts/open_test_candidates.py (first 6,000 test), scripts/additional_candidates.py (remainder). Release split names refer to Open Images, not dissertation assignments. Check source URLs, attributions and all usage conditions first. No automatic undamaged label.
- At a reproducible stage of development, scripts/group_audit.py scanned the two complete archives and 1,170 Open Images files. 16,744 distinct byte strings, 289 repeated-byte entries. Four 16-bit buckets on 64-bit luminance dHash screen pairs at Hamming distance ≤3. In v2, 5 validation files had at least one possible visually similar training match. 1,707 of 2,139 validation files with parseable time shared a minute with training. Neither proves identity. Review pairs privately and group related photos before future testing. Do not use the publisher split as proof of independence.
- scripts/progress.py records successfully decoded image counts and SHA-256 distinct files in an incremental local cache. Rebuild that cache after removing or replacing sources. Near duplicates and non-passenger cars have **not** been removed from the displayed candidate count. No independent vehicle count. Use scripts/raw_inventory.py for a fresh file-level CSV, scripts/group_audit.py for local review pairs.

## Fixed candidate queue

[Screening snapshot](screening-2026-12-21.json): 21,070 files were hashed in a fixed manifest, including 5,207 Open Images downloads. Of those 21,070, 20,781 were byte-distinct. Rather than keep an arbitrary version of any suspected duplicate, quarantine **all** 765 entries in flagged pairs from the original 21,070, including repeats. This leaves **20,305 candidates**. Require full decoding, dimensions ≥240 on each side, distinct hashes and a matching credit record for each Open Images ID. The result is a queue for review, not a labelled dataset. Do not subtract the repeated entries twice.

Run scripts/group_audit.py, then scripts/progress.py, then scripts/screen.py, in order, to make a fresh snapshot. The private data/raw/screened-candidates.csv contains paths and needs_manual_review flags. Ongoing downloads change the next snapshot; the frozen aggregate includes a digest over the ordered candidate hashes. Do not count the growing live inventory as a separate source. Hash similarity misses some alterations and can flag unrelated photographs.

## Historical snapshot — partial, not a training set

No cached ZIP found under CherryStudio Data/Agents. Public, unauthenticated transfers timed out or stalled. Snapshot of ignored `data/raw/`:

|Source|Bytes scanned|Complete image entries|New SHA-256 values|
|---|---:|---:|---:|
|VehiDE, train_images only|859701248|5475|5475|
|Minor dent (224 test, 276 train)|11756312|500|497|
|Open Images validation|48 JPEGs|48|48|

6023 entries, **6020 distinct byte strings**, not verified usable photos or unique vehicles. No confirmed normal labels. `python scripts/raw_inventory.py` rebuilds ignored `inventory.csv` (snapshot may grow); checks local member CRC/length up to first incomplete entry and JPEG boundary markers for Open Images, not decoding or full ZIP integrity. Ignore chunk/probe/temp files. Do not unzip partial files. Resume from project root using Git Bash after transfers stop:

```sh
curl -qfSL -C - -o data/raw/vehide.part https://www.kaggle.com/api/v1/datasets/download/hendrichscullen/vehide-dataset-automatic-vehicle-damage-detection
curl -qfSL -C - -o data/raw/dent.part 'https://zenodo.org/records/16934368/files/minor_dent_detection.v1i.yolov8.zip?download=1'
md5sum data/raw/dent.part
python -m zipfile -t data/raw/dent.part
python -m zipfile -t data/raw/vehide.part
python scripts/open_cars.py
python scripts/raw_inventory.py
```

- Hendrichs Cullen, Kaggle VehiDE: Apache 2.0 uploader declaration (`_meta_vehide.json`), not independent clearance of insurance imagery. Keep private pending provenance/privacy review. Expected transfer 2228787429 bytes; prior audit 13945 images, not reverified.
- M. Danish Zia Baig and Mohsin Kamal, https://doi.org/10.5281/zenodo.16934368, CC BY 4.0 per API and embedded Roboflow README. Retain credit, link https://creativecommons.org/licenses/by/4.0/ and indicate modifications. Expected 51772947 bytes, MD5 6d9711b98933185b6cfdc7091e3ab0af, 2241 advertised. Do not double count Roboflow copies.
- Open Images v5 boxes (CC BY 4.0), car `/m/0k4j`, large unobstructed non-depiction boxes. Script selects 2930 candidate rows with explicit https://creativecommons.org/licenses/by/2.0/ metadata; interrupted sample only. Preserve `candidate_credits.csv` by ImageID, verify Flickr originals and credit author/title/link/license/changes before use. Manually check passenger car, realistic photo, damage and visibility; never infer normal from car label. Even advertised totals plus candidates fall short of 20k. Avoid scraped dealer sets and restricted CarDD mirrors.

Before splitting, decode and review, collapse exact and perceptual duplicates across sources, group by vehicle/claim, capture session, original pre-augmentation filename and photographer/series. Prior `07_vehide_audit.md`: 1707/2139 validation images shared a train minute, 1160 untimed; time is not identity. Quarantine unresolved groups from evaluation. Keep pilot overlap out of tests; balance sources within labels to avoid source shortcuts. No roadworthiness inference.
