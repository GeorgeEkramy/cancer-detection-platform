# Model card: brain MRI

> **Read the scores with suspicion.** They are far higher than the data can justify. The reasons are under
> [Why the scores flatter it](#why-the-scores-flatter-it).

## What it does

Given one T1-weighted brain MRI slice it returns an answer (`no_tumor`, `glioma`, `meningioma`, `pituitary` or
`unsure`), the probability of each, the tumour's outline, and a map of what pushed the answer.

**For:** a second opinion for a clinician who is already reading the scan.
**Not for:** ruling a tumour out, screening, or any other brain disease. It has no regulatory approval.

## Model

Three EfficientNet-B0 encoders (ImageNet weights to start), each with a classification head and an outline decoder,
trained from different random seeds and averaged into one 50 MB ONNX file. Grey pictures at 256 × 256, fitted
without stretching. Temperature scaling and split conformal prediction with one threshold per class, both fitted on
the validation pictures, set to leave out a true class about 5% of the time.

## Data

| Set | Pictures used | Country | Role |
|---|---:|---|---|
| BRISC 2025 | 5,966 (T1-weighted; axial, coronal, sagittal) | Not stated, several sources | Training 4,266, validation 847, test 853 |
| PMRAM | 938 | Bangladesh | Outside test only |

Both CC BY 4.0. Pictures that are near copies of one another are on the same side of the split.

## Results

Measured on the exported file.

| | Unseen pictures | Other collection, copies removed |
|---|---|---|
| Cases (with a tumour) | 853 (682) | 938 (549) |
| AUC, tumour against none | 1.000 | 0.996 |
| Right class of all, never unsure | 98.7% | 97.1% |
| Answered "not sure" | 5% | 18% |
| Accuracy when it does answer | 99.9% | 99.5% |
| Tumours called no tumour | 0.0% | 0.0% |
| No tumour called a tumour | 0.0% | 0.8% |
| Glioma found | 99.0% | 96.9% |
| Meningioma found | 97.8% | 98.9% |
| Pituitary found | 98.8% | not tested |
| Calibration error (lower is better) | 0.005 | 0.023 |
| Outline overlap (Dice) | 0.840 | no outlines |

**95% intervals.** AUC 1.000 (1.000 to 1.000) on the test set and 0.996 (0.991 to 1.000) on the other collection;
tumours called no tumour 0.0% (0.0 to 0.6) and 0.0% (0.0 to 0.7). This data numbers no patients, so the AUC intervals
resample groups of near copies and are likely too narrow; shares use Wilson's score interval. [Every
figure](results/brain.json).

![ROC, calibration, confusion table and learning curve](brain-results.png)

## Why the scores flatter it

- **No patient numbers.** Neither set says which slices belong to one person. Neighbouring slices of a patient are
  almost alike, so the model is very likely tested on people it trained on.
- **The outside set is not really outside.** PMRAM says it comes from two medical colleges, yet all of its pituitary
  pictures and half of its gliomas are BRISC pictures. Those copies (564) were removed, which leaves no pituitary
  tumour at all, and the rest may still share a source with the training set.
- **The classes may differ in more than the tumour.** Public brain sets are assembled from older collections, often
  one per class. A model can learn the look of the collection. The outlines overlap the tumours well (0.84), so it is
  at least looking in the right place, but the data cannot show that this is all it uses.
- **Two sets sold as outside tests were not used** because about half of each is the training set again (see the
  README).

Treat it as a demonstration of the method until it has been tested on scans with patient numbers from a hospital
that contributed nothing to these sets.

**What colour alone does.** A logistic regression that sees only the mean and spread of each channel, fitted on the
same training pictures (`python -m earlylight_ml.shortcut brain --work data/work`), scores AUC 0.75 on the
test slices and 0.65 on the outside collection (the model: 1.00 and 1.00). So part of what tells these sets' classes
apart is brightness, which another scanner may not share.

## Limits

- One slice only. A slice without a tumour says nothing about the rest of the brain.
- It knows three tumour types. Metastases, lymphoma, stroke, abscess or demyelination were never shown to it, and it
  may call any of them `no_tumor`.
- T1-weighted pictures only. T2, FLAIR, diffusion and CT were not measured.
- Ages, sexes and scanners are not recorded, so fairness **could not be measured**.

## Damaged pictures

Cancers called benign stay at 2% or less under every kind of damage tried. Heavy damage is mostly refused.
[All kinds of damage](robustness.md).

## Wrong pictures

A [kind-of-picture model](model-card-kinds.md) runs first and turns away other kinds of picture. It exists mainly because this check's own refusal let
most mammograms and nearly every liver ultrasound through.

A separate check compares the picture's texture with the training pictures and refuses what does not look like a
brain MRI slice. It refused 300 of 300 breast ultrasound pictures, 300 of 300 skin close-ups and 300 of 300 colon
tissue tiles, and 0.5% of the real test slices. It also refused **11%** of the outside collection, which look
different enough from the training pictures that no answer is given.

The threshold sits between the real validation pictures and the nearest of these wrong kinds, so the 300 of 300 is
partly by construction. Other kinds of wrong picture (chest X-rays, photographs of documents) were not tried.
