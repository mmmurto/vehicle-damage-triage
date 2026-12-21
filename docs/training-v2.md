# VehiDE v2: supervised seven-label damage cues

This run uses frozen CLIP image features and a supervised NumPy head on CPU. The CUDA wheel download restarted and the ConvNeXt checkpoint download was incomplete. **No backbone was fine-tuned.** The isolated `.local/gpu` attempt is not required for inference. The existing `.local/env` dependencies were used without modification.

## Data and separation

`prepare_v2.py` reads the VehiDE v2 ZIP64 prefix `data/raw/vehide.part` using the repository's CRC-checking reader. It takes the first 11,350 unique-by-JPEG-SHA256 annotated `train_images/` JPEGs with at least one positive COCO category, in archive order. A label means at least one corresponding annotation anywhere in that image. The SHA256 over annotation bytes followed by the image digests must match `docs/transfer-results-expanded.json` before training. No external negatives or extra images are mixed in.

- **Fit: 9,599** images. Only these determine feature means, label priors and ridge weights.
- **Internal validation: 1,190** images with filename prefixes `03012020_`, `14012020_`, `21102020_`, `10122020_`. These determine the head and thresholds. No subsequent refit.
- **Development: 561** images beginning `02012020_`, as in `transfer.py`. Not used for threshold or model selection. This is a previously examined development date, not a blind external test.

All other prefixes, including names with no recognized date, remain in fit. Grouping by filename date does not guarantee vehicle, accident or near-duplicate separation. The dataset is damage-positive only. A negative for one class is not an undamaged vehicle. Missing annotations can affect both training and evaluation.

## Method

`embed_v2.py` uses `transfer.encoder()` (SHA-checked `.local/vision`, ONNX Runtime CPU) and the baseline's normalized 512-dimensional CLIP embedding. The crop is the original EXIF-corrected center crop. Full views resize the complete oriented RGB image to 320×320 bicubic and then use the same 224×224 encoder preprocessing. This preserves edges at the cost of aspect distortion. Flip pooling averages original and horizontally mirrored full-view embeddings, without adding examples to any split.

`train_v2.py --mirror` compares linear ridge heads on full, crop, pooled full, and concatenated pooled-full plus crop features (α = 0.25, 1, 4). On the concatenation it also fits kernel ridge (α = 0.25, 1). The kernel is `0.5s + 0.35s² + 0.15s³`, with `s` the cosine similarity after subtracting the fit mean. All heads regress seven centered binary targets, then add the fit priors. Scores are **not probabilities**. The winning configuration maximizes mean validation average precision across classes. AP is mean precision at positive ranks, as in the baseline. Each class independently maximizes validation F1 over distinct score cutoffs; ties prefer the stricter decision set. The cutoff lies midway to the next lower distinct score where possible. Decisions use `>=`.

## Results

The selected model is **polynomial kernel ridge, α = 1**, using the concatenated flip-averaged full view and center crop. Validation mAP was 69.70% (best linear: 67.49%). Below are **development** metrics in percent and image counts. Each row totals 561; an image can be positive for multiple labels.

| Label | Precision | Recall | F1 | AP | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| broken lamp | 59.3 | 74.4 | 66.0 | 77.0 | 32 | 22 | 11 | 496 |
| missing part | 72.4 | 52.5 | 60.9 | 72.8 | 21 | 8 | 19 | 513 |
| dent | 52.8 | 70.3 | 60.3 | 68.8 | 123 | 110 | 52 | 276 |
| tear | 29.5 | 59.0 | 39.3 | 33.8 | 36 | 86 | 25 | 414 |
| puncture | 30.8 | 46.2 | 36.9 | 26.8 | 12 | 27 | 14 | 508 |
| scratch | 71.0 | 92.1 | 80.2 | 85.1 | 340 | 139 | 29 | 53 |
| shattered glass | 87.0 | 54.1 | 66.7 | 78.1 | 20 | 3 | 17 | 521 |
| **Macro** | **57.5** | **64.1** | **58.6** | **63.2** | — | — | — | — |

Compared with the expanded frozen linear baseline on the same date (70.5% macro precision, 42.0% recall, 50.8% F1, 61.5% mAP), this trades precision for recall. Macro F1 increased by 7.8 percentage points and mAP by 1.7 points. This is a whole-pipeline comparison: the baseline used a fixed 0.5 cutoff and fit on 10,789 images, so the gains cannot be attributed to the head alone. **No label reached 80% for both precision and recall.** Tear and puncture are especially unreliable. Only 26 development images are positive for puncture. Do not use these cues as automatic repair, insurance or roadworthiness decisions.

See `docs/v2-results.json` for unrounded metrics, thresholds, fit support, validation results, candidate scores and model SHA256. In the existing server environment, `verify_v2.py` reproduced all seven confusion matrices from the original 561 JPEGs. Median warm `predict()` time was 78 ms per image on this machine, excluding JPEG decode and startup.

## Reproduction (PowerShell, repository root)

```powershell
$py = '.\.local\env\Scripts\python.exe'
& $py -B prepare_v2.py
& $py -B embed_v2.py
& $py -B embed_v2.py --full
& $py -B embed_v2.py --full --mirror
& $py -B train_v2.py --mirror
& $py -B verify_v2.py
```

Regenerate all caches together if inputs change. The 3.3 GiB `.local/views-v2.npy` is for extraction only. `verify_v2.py` checks the saved head hash and replays actual JPEGs via `predict`, asserting that the seven confusion matrices match the report.

## Server integration

Keep `improved.py`, `prepare_v2.py`, `transfer.py`, `.local/vision` and `.local/damage-v2.npz` together in the existing repository layout. The trained head is local, not included in the JSON. No training caches, PyTorch, GPU or new packages are needed at runtime. Treat the head as private data because a kernel head contains training embeddings.

```python
import improved

# Inside damage_cues(im), with the server's oriented RGB PIL image:
names = improved.predict(im)
# Use names as the existing labels list and 'damage-v2' as run.
```

The return value is a list of English labels with spaces, e.g. `['broken lamp', 'dent']`. Keep the existing warning logic and any separate triage model. An empty list means no threshold was crossed, not that the vehicle is safe. Restart the process after replacing weights because the session and head are cached. Server and UI code were not modified by this training task.
