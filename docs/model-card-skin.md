# Model card: skin spot photo

## What it does

Given one close-up phone photograph of a skin spot, and optionally where on the body it is and whether it itches,
grew, hurts, changed, bleeds or is raised, it returns the probability of each of `benign`, `precancer` and
`malignant`, an answer (one of those or `unsure`), and a map of what pushed the answer.

**For:** a second opinion for a clinician who is already looking at the spot.
**Not for:** reassuring anyone that a spot is harmless, screening people without symptoms, or use by patients on their
own. It has no regulatory approval. It outlines nothing and measures nothing: the data has no outlines.

## Model

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
50 MB ONNX file. Colour pictures at 256 × 256, fitted without stretching, turned and flipped freely in training. The
patient's answers join the picture's features before the last layer; a field left blank is given as unknown.

Probabilities are softened by one temperature (1.5), and `unsure` comes from split conformal prediction with one
threshold per class, set to leave out a true class about 5% of the time. Both are fitted on the validation patients.

## Data

| Set | Pictures | Country | Role |
|---|---:|---|---|
| [PAD-UFES-20](https://data.mendeley.com/datasets/zr7vgbcyr2/1) | 2,298 phone photographs, 1,373 patients | Brazil | Training, validation, test |
| [ISIC 2024 permissive](https://doi.org/10.34970/2024-slice-3d-permissive) | 1,794 crops (294 malignant, an even sample of the benign) | several | Outside test only |

Both CC BY 4.0. `precancer` is actinic keratosis. A patient's pictures, and near copies of a picture, are all on one
side of the split; 14 pictures whose near copies carry a different label were set aside. Training: 1,630 pictures;
validation: 327; test: 327.

## Results

Measured on the exported file. "Needing action" means precancer or malignant.

| | Unseen patients | Unseen patients, photo only | Another camera (3D body scanner crops) |
|---|---|---|---|
| Cases (needing action) | 327 (259) | 327 (259) | 1794 (294) |
| AUC | 0.980 | 0.979 | 0.748 |
| Average precision | 0.995 | 0.995 | 0.434 |
| Spots needing action found at 95% specificity | 93% | 94% | 27% |
| Answered "not sure" | 41% | 44% | 48% |
| Cancer or precancer called benign | 2.7% | 3.1% | **26.9%** |
| Benign called cancer or precancer | 0.0% | 0.0% | 2.3% |
| Accuracy when it does answer | 91.7% | 90.8% | 86.4% |
| Brier score (lower is better) | 0.050 | 0.052 | 0.144 |
| Calibration error (lower is better) | 0.061 | 0.065 | 0.110 |
| Precancer found (best guess) | 74% | 76% | n/a |
| Malignant found (best guess) | 77% | 75% | 19% |

**95% intervals.** AUC 0.980 (0.963 to 0.992) on the test set and 0.748 (0.718 to 0.778) on the other camera; cancer
or precancer called benign 2.7% (1.3 to 5.5) and 26.9% (22.1 to 32.2). AUC intervals resample patients on the test set
and single pictures on the other camera, 2,000 times; shares use Wilson's score interval. [Every
figure](results/skin.json).

![ROC, calibration, confusion and learning curve](skin-results.png)

Cancer or precancer called benign, by diagnosis, on unseen patients: melanoma 1 of 12, basal cell carcinoma 2 of
119, squamous cell carcinoma 1 of 24, actinic keratosis 3 of 104.

## Read the headline number with care

The AUC of 0.98 is **much kinder than the clinic would be**. In PAD-UFES every cancer was proven by biopsy, but most
harmless spots were not: a dermatologist judged them harmless by eye. Of the 68 harmless spots in the test, only 4
were ever cut out. So the model has mostly learned to separate what a dermatologist would biopsy from what they would
not, and has barely been tested on harmless spots that looked suspicious.

| Test spots | Cases (needing action) | Cancer or precancer called benign | Answered "not sure" |
|---|---|---:|---:|
| Biopsied | 189 (185) | 3.8% | **57%** |
| Not biopsied | 138 (74) | 0.0% | 20% |

On the spots a doctor was worried about enough to biopsy, it answers "not sure" more often than not.

**What colour alone does.** A logistic regression that sees only the mean and spread of each channel, fitted on the
same training pictures (`python -m earlylight_ml.shortcut skin --work data/work`), scores AUC 0.81 on
unseen patients and 0.72 on the other camera (the model: 0.98 and 0.75). Colour is a real sign on skin, but on the
other camera the model knows hardly more than colour does.

## By group (unseen patients)

| Group | Cases (needing action) | AUC | Cancer or precancer called benign | Not sure |
|---|---|---:|---:|---:|
| Female | 112 (102) | 0.975 | 2.9% | 56% |
| Male | 103 (100) | too few harmless | 4.0% | 50% |
| Sex not recorded | 112 (57) | 0.991 | 0.0% | 18% |
| Skin type I–II | 131 (125) | 0.983 | 2.4% | 53% |
| Skin type III | 75 (69) | 0.966 | 4.3% | 55% |
| Skin type IV–VI | 9 (8) | too few harmless | 12.5% (1 of 8) | 44% |
| Age under 50 | 63 (38) | 0.971 | 2.6% | 40% |
| Age 50–69 | 172 (146) | 0.978 | 2.7% | 44% |
| Age 70 and over | 92 (75) | 0.988 | 2.7% | 38% |

**Darker skin is essentially untested**: nine test pictures, and 73 of the whole set. Do not rely on it there.

## Limits

- **Another kind of camera breaks it.** On small crops from a 3D body scanner it called 27% of cancers benign. It is
  for close-up phone photographs only; dermoscopy and scanner images were not learned.
- **Dermoscope pictures are turned away, not all of them.** The
  [kind-of-picture model](model-card-kinds.md) refuses 93% of 1,192 dermoscope pictures from four hospitals before
  this check reads them. Of the 722 that needed a doctor, 10 are still called benign (36 before the model learnt the
  kind, [#169](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/169)).
- **Pen marks sway it.** Doctors often mark a spot before a biopsy. A pen stroke drawn beside each harmless test spot
  raised the average chance of "needing action" from 10% to 16%, and turned 14 of 54 "benign" answers into "not sure"
  (none became "cancer"). Photograph the skin before marking it.
- **One country, one clinical programme.** Mostly older people with fair skin in Brazil.
- **Slightly optimistic thresholds.** The validation patients chose the best epoch and then set the thresholds.

## Damaged pictures

Saving as JPEG at quality 30 raises cancers called benign from 2% to 5% on unseen patients. With the other camera
the gate turns away 18% of pictures even undamaged, and more when they are darker, brighter or compressed.
[All kinds of damage](robustness.md).

## Wrong pictures

A [kind-of-picture model](model-card-kinds.md) runs first and turns away pictures that are not skin photographs.

Scans, X-rays and other grey pictures are refused before the model runs, because it reads colour. A second check
compares the picture's texture with the training pictures: it refused 97% of stained tissue slides, and also 0.9% of
real test photographs and 16% of the body-scanner crops. Photographs of other things (a room, a pet, a document with
colour) were not tried and may get an answer.
