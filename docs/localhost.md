# Nightshift • local vehicle damage lab

## Try it on the dissertation laptop

Open **Open Nightshift.cmd** on the Desktop or `Start Nightshift.cmd` here. Go to http://127.0.0.1:8765/ on the same computer. No domain, account or hosted API. A running server can be reused. If the launcher starts a new server, keep its window open. A local server started in the background can be stopped by ending only its Python process, or by shutting down the computer.

1. Click **Test cases** and choose the BMW. See the prompt match and any separate VehiDE suggestions. The open roof is part of the design. Do not mark it as crushed. One picture is not enough, so the answer is **Inspection required**.
2. Choose the damaged Honda. Click the photo to enlarge it. If you see the crushed roof, select **Crushed roof or frame**. The rule now says **Do not drive**. The user, not the classifier, confirmed that observation.
3. Click **Clear case**. Drop up to eight photos of one car. Use JPEG, PNG or WebP, up to 10 MiB and 24 megapixels each. Assign front, rear, left and right, plus detail views if useful. Click **Analyse photos**. Answer the checklist honestly. If uncertain, select the 50–50 option; this is not a calculated probability. Save the JSON for your own records. This contains hashes and observations but no uploaded pictures or original filenames. Keep it private.
4. For low visible concern, four different images marked as the four sides, no outstanding warnings, and a completed review reporting no damage or surface-only marks are required. The app cannot verify the angles or that all photos are of one vehicle. Human input can be wrong. It does not check brakes, steering, hidden structure or engine function. Do not drive based on this tool.

## Rebuild from this branch (Windows Git Bash)

```bash
uv venv --python 3.12 .local/env
uv pip install --python .local/env/Scripts/python.exe -r requirements.txt
.local/env/Scripts/python server.py --test
.local/env/Scripts/python server.py
```

On first use `server.py` obtains the quantized CLIP ViT-B/32 model and tokenizer from [Xenova's ONNX conversion](https://huggingface.co/Xenova/clip-vit-base-patch32), pinned by revision and digest. No uploaded photo is sent to the model host. The local CPU model compares the centre crop to eight English prompts. It always has a best match, even for irrelevant pictures. A match is not a validated classification. Small, dark or bright, low contrast and unclear images can trigger review. Warnings are heuristic. Multi-view logic checks assigned angles and duplicate decoded image hashes, not geometry or identity.

## Reproduce the supervised pilot

Only for approved local academic use, after reviewing [rights and data notes](data-progress.md). The repo does **not** contain raw research data or weights. The two pilot models use the same internal holdout; sample sizes must not be added. The website uses the second one when available.

```bash
# Save the VehiDE v2 archive as data/raw/vehide.part and validate it before training.
.local/env/Scripts/python -m zipfile -t data/raw/vehide.part
.local/env/Scripts/python ml/train.py
.local/env/Scripts/python -m unittest ml.test_predict
curl -fSL --retry 3 https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/onnx/vision_model_quantized.onnx -o .local/vision
.local/env/Scripts/python transfer.py
.local/env/Scripts/python transfer.py 11350
.local/env/Scripts/python scripts/progress.py
.local/env/Scripts/python scripts/group_audit.py
```

- [Glass-only baseline](../ml/README.md): handcrafted image statistics + logistic regression; not used to issue any recommendation.
- [Transfer pilot](transfer-results.json): quantized frozen CLIP vision encoder, orientation correction, central 224 × 224 crop and normalized 512-dimensional embedding. Seven binary region-presence targets per image. Fit centred ridge regression heads (regularization 1) using training rows only. Display scores ≥0.5 as possible observations. Scores are not probabilities. The expanded run takes precedence when present. This is image-level multi-label learning, not object detection. A missing prediction cannot rule out damage.
- Hold out filenames beginning `02012020_` from the source train set. The remaining 2,272 publisher validation images are not used for fitting or evaluation here. Within the pilot, the original 2,200-photo run used the first 2,200 distinct labelled training-archive photos. The expanded run uses every source train photo, excluding that same held-out date from fitting. No confirmed undamaged controls or action labels. Different dates do not prove independent incidents. Neither run is a final test.
- ResNet-18 action baseline, detector comparison, qualified action labels, adjudication, separate final test, validated uncertainty and convertible challenge benchmark remain future work. Do not present the current pilots as those experiments.

## Independent human review

Use http://127.0.0.1:8765/site/review.html directly. The independent form never displays model suggestions. Give two trained reviewers the same approved, de-identified photo batches with neutral filenames, in independently shuffled case order. Do not use the demo page first. Each should enter a different pseudonymous code, record observations separately from actions and download the private JSON before leaving. Do not upload exports to Git. No reviewer credentials or identity checks are implemented. The case ID hashes the sorted original file hashes: re-encoding or changing a photo creates a different ID. This ID does not group incidents.

Run `.local/env/Scripts/python scripts/agreement.py path/to/A.json path/to/B.json` locally before adjudication. Check unmatched counts. The four-way table includes exclusions; raw agreement and unweighted Cohen's kappa are computed over paired cases both reviewers include. Undefined statistics are null. Keep independent responses; record any later automotive adjudication separately. No real expert responses have been collected. Run scripts/check_review.py for a simulated interface and arithmetic check.

## Evidence

With server running, install `playwright==1.66.1` in the environment and run `.local/env/Scripts/python scripts/demo_check.py` with Chrome installed. It captures a clean browser, not the personal desktop. The duplicate test uses the same image four times. A mocked-response test checks rule priority only; it is not included as model evidence. Screenshots are overwritten when re-running; keep a versioned copy first. Photos and screenshot reproductions follow the [source credits, licenses and resizing notes](../presentations/real-photo-v5/PHOTO_SOURCES.md). The images are formatted for display on the page, not new data samples.
