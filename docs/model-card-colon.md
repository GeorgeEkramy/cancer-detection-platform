# Model card: colon tissue tile

> **A small base.** It learnt from seven slides and was tested on two, all from one hospital's archive. Read the
> scores as how it does on tiles like those, not on slides from your laboratory.

## What it does

Given one H&E-stained tile about 0.07 mm across (150 × 150 pixels at 20×) it returns `tumor`, `no_tumor` or
`unsure`, the probability, and a map of what pushed the answer. "Tumour" means colorectal adenocarcinoma epithelium.

**For:** a second look for someone who reads histology.
**Not for:** diagnosing from a slide, grading, staging, margins, or any other organ. It has no regulatory approval.

## Model

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into
one 50 MB ONNX file. Colour pictures at 224 × 224, with tint and stretch augmentation and any rotation. Temperature
scaling and split conformal prediction with one threshold per class, both fitted on the validation slide.

## Data

| Set | Tiles used | Slides or patients | Role |
|---|---:|---|---|
| Kather 2016 | 2,674 | 7 slides | Training |
| Kather 2016 | 571 | 1 slide | Validation |
| Kather 2016 | 876 | 2 slides | Test |
| CRC-VAL-HE-7K | 2,111 (every third tile) | 50 patients | Second test |

Both CC BY 4.0. The slide is kept on one side of the split. Tumour tiles are one class; stroma, lymphocytes, debris,
mucosa, fat, muscle and mucus are the other. Kather's "complex stroma" and "empty" folders are left out.

## Results

Measured on the exported file.

| | Unseen slides | Second tile set |
|---|---|---|
| Tiles (with tumour) | 876 (137) | 2,111 (411) |
| AUC | 0.998 | 0.983 |
| Sensitivity at 95% specificity | 99.3% | 93.9% |
| Answered "not sure" | 18% | 17% |
| Accuracy when it does answer | 92.9% | 97.4% |
| Tumour tiles called tumour-free | 0.0% | 1.7% |
| Tumour-free tiles called tumour | 6.9% | 2.2% |
| Calibration error (lower is better) | 0.061 | 0.016 |

**95% intervals.** AUC 0.998 (0.995 to 1.000) on the test set and 0.983 (0.974 to 0.990) on the second tile set;
tumour tiles called tumour-free 0.0% (0.0 to 2.7) and 1.7% (0.8 to 3.5). The test set is two slides and the second set
numbers no patients, so the AUC intervals resample single tiles and are likely too narrow; shares use Wilson's score
interval. [Every figure](results/colon.json).

**What colour alone does.** A logistic regression that sees only the mean and spread of each channel, fitted on the
same training pictures (`python -m earlylight_ml.shortcut colon --work data/work`), scores AUC 0.97 on the
test tiles and 0.83 on the second set (the model: 1.00 and 0.98). Stain colour carries most of the answer for this
question, so a laboratory that stains differently is the thing to fear.

## The second set is not another laboratory

CRC-VAL-HE-7K holds tiles from 50 other patients, but it was assembled by the same research group, from the NCT
biobank in Heidelberg and the university archive in Mannheim
([publisher's description](https://zenodo.org/records/1214456)), and its colours were evened out with Macenko's
method. A slide stained and scanned elsewhere is a harder test that has **not been run**.

## Naming the tissue: tried twice, not released

When the check sees no tumour, could it say what the tile shows
([#177](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/177))? The bar was written before anything was
measured: among tiles called `no_tumor` where a type is shown, right at least 90% of the time, each of the five types
at least 80%, and a type shown for at least 60%.

1. A linear layer on the check's own features, learnt from the Kather 2016 training slides.
2. A separate EfficientNet-B0, learnt from NCT-CRC-HE-100K-NONORM
   ([publisher](https://zenodo.org/records/1214456), CC BY 4.0): the first 1,500 files by name of each of eight tissue
   folders, 1,200 of the 12,000 held out to pick the epoch, with stain augmentation (Tellez et al., arXiv:1808.05896).
   Nothing from Kather 2016 or CRC-VAL-HE-7K was learnt from.

| Among tiles called `no_tumor` | CRC-VAL-HE-7K, first try | CRC-VAL-HE-7K, second | Kather 2016, second |
|---|---:|---:|---:|
| **Type right** | **64.5%** | **85.8%** | **82.4%** |
| Stroma or muscle | 49.7% | 87.2% | 69.2% |
| Immune cells | 17.1% | 97.0% | 99.8% |
| Debris or mucus | 17.9% | 80.9% | 67.8% |
| Normal lining | 98.5% | 69.5% | 84.3% |
| Fat | 85.6% | 100% | 99.1% |
| Type shown for | 83.0% | 98.5% | 98.6% |
| Tumour tiles shown a harmless type | 6 of 411 | 3 of 411 | 0 of 625 |

Far better the second time, and still short on both sets. Colour alone names the six kinds of tile with a balanced
accuracy of 0.44 on CRC-VAL-HE-7K and 0.70 on Kather 2016; the second model scores 0.89 and 0.84
([figures](results/tissue.json)).

The held-out tiles of the training set scored 98%, so the rule fixed beforehand set almost no bar for how sure the
model must be before it names a type. A higher one might pass, but choosing it now would be choosing on the test sets.
Both sets have been looked at twice: another try needs labelled tiles from another laboratory.

## Limits

- One tile. A tile without tumour says nothing about the rest of the slide.
- Trained at one scale. A tile cut at another magnification, or much wider than 0.07 mm, was not measured.
- Normal mucosa, polyps, other tumour types of the colon and other organs were not tested as separate questions.
- Age, sex and skin colour are not recorded, so fairness **could not be measured**.

## Damaged pictures

On the second collection, JPEG at quality 30 raises cancers called benign from 2% to 6%. Brighter slides are nearly
all refused.
[All kinds of damage](robustness.md).

## Wrong pictures

A [kind-of-picture model](model-card-kinds.md) runs first and turns away pictures that are not stained slides.

A separate check compares the picture's texture with the training tiles and refuses what does not look like one. It
refused 300 of 300 cervix smears, 300 of 300 breast ultrasound pictures and 300 of 300 brain MRI slices, and none of
the 876 test tiles. It also refused **18% of the second set**, so expect refusals on tissue that was prepared
differently.

The threshold sits between the real validation pictures and the nearest of these wrong kinds, so the 300 of 300 is
partly by construction. Other kinds of wrong picture (chest X-rays, photographs of documents) were not tried.
