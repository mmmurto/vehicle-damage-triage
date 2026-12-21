# Shattered-glass image cue — local academic pilot

From repository root, Python 3.12 with NumPy and Pillow (tested 3.12.16, NumPy 2.5.5, Pillow 13.0.0). CPU only; no download, pickle, GPU or training data needed for inference.

```python
from ml.predict import predict
from PIL import Image, ImageOps
with Image.open('photo.jpg') as photo:
    result = predict(ImageOps.exif_transpose(photo).convert('RGB'))
```

`label` reports an experimental pattern, not verified damage. `margin` is a signed, uncalibrated linear score (positive class at >=0), not confidence. No localization, other damage classification, severity, glass visibility, roadworthiness or action inference. Negative output does not rule out broken glass. Use only on relevant damage photos; no out-of-domain rejection.

## Provenance and scope

Used the local `data/raw/vehide.part` ZIP64 prefix, identified by its embedded README as **VehiDE v2**, not the older audit counts. Huynh et al., KSE 2023, https://doi.org/10.1109/KSE59128.2023.10299490 and JIT 2024, https://doi.org/10.1080/24751839.2024.2367387. Release README specifies CC BY-NC 4.0 (https://creativecommons.org/licenses/by-nc/4.0/) for annotations, metadata and packaging; it describes non-commercial academic training/evaluation but disclaims copyright ownership of third-party photos. This is not blanket image clearance. Keep local for non-commercial research, review rights before sharing weights or deploying; no photos or raw annotations redistributed here.

`python ml/train.py [archive_path]` rebuilds `glass.json` and `evaluation.json` from the same archive layout. Uses first 2,200 distinct annotated train JPEGs in archive order, CRC checked; fingerprint in evaluation is SHA-256 over raw coco_train.json followed by ordered binary JPEG SHA-256 digests. Positive = at least one category 7 (shattered_glass) region, including mixed damage. Negative = other annotated damage without category 7, **not undamaged controls**. No synthetic labels. Global RGB differences and multiscale luminance, gradient, Laplacian and local orientation statistics feed a class-balanced L2 logistic regression. Normalization fitted on training rows only, folded into exported weights.

## Results and limitations

1,639 training photos (248 positive); held out all 561 photos with filename prefix `02012020_` in this subset (37 positive). This is an internal date-token split, not the official validation set. No exact JPEG overlap; vehicle/incident independence is not verified. Archive order, correlated images, background and camera shortcuts, incomplete labels and class prevalence shifts may bias results.

At margin zero: TN 436, FP 88, FN 17, TP 20. Recall 54.1%, precision 18.5%, balanced accuracy 68.6%, ROC AUC 0.834. Most positive predictions were false alarms. The exported PIL API reproduced the confusion counts on the holdout. `python -m unittest ml.test_predict` checks deterministic JSON output. These results do not validate use on general uploads or safety decisions.
