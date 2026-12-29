# Model card: breast ultrasound

## What it does

Given one B-mode breast ultrasound picture it returns the probability that the lesion is malignant, an answer
(`benign`, `malignant` or `unsure`), the lesion's outline, and a map of what pushed the answer.

**For:** a second opinion for a clinician who is already looking at the picture.
**Not for:** screening people without symptoms, deciding against a biopsy, or use by patients on their own. It has
no regulatory approval.

## Model

Three EfficientNet-B0 encoders (ImageNet weights to start), each with a classification head and an outline decoder,
trained from different random seeds and averaged into one 50 MB ONNX file. Grey pictures at 256 × 256, fitted
without stretching. The two tasks' weights are learned (Kendall et al., 2018).

Probabilities are softened by one temperature, and `unsure` comes from split conformal prediction with one threshold
per class, set to leave out a true class about 5% of the time. Both are fitted on the validation patients.

## Data

| Set | Pictures | Country | Role |
|---|---:|---|---|
| BUS-BRA | 1,875 (1,064 patients) | Brazil | Training, validation, test |
| BUSI | 780 (no patient numbers) | Egypt | Training, validation, test |
| BUS-UCLM | 683, of which 264 have a lesion | Spain | Outside test only |

All CC BY 4.0. A patient's pictures, and near copies of a picture, are all on one side of the split. Eight pictures
whose near copies carry a different label were set aside. Training: 1,891 pictures; validation: 359; test: 360 with
a lesion.

## Results

Measured on the exported file.

| | Unseen patients | Unseen hospital |
|---|---|---|
| Cases (malignant) | 360 (117) | 264 (90) |
| AUC | 0.926 | 0.909 |
| Average precision | 0.863 | 0.847 |
| Cancers found at 95% specificity | 62% | 62% |
| Answered "not sure" | 26% | 30% |
| Cancers called benign | 4.3% | 6.7% |
| Benign called malignant | 8.6% | 6.9% |
| Accuracy when it does answer | 90.3% | 90.3% |
| Brier score (lower is better) | 0.108 | 0.117 |
| Calibration error (lower is better) | 0.056 | 0.060 |
| Outline overlap (Dice) | 0.861 | 0.719 |

**95% intervals.** AUC 0.926 (0.889 to 0.957) on the test set and 0.909 (0.839 to 0.957) on the unseen hospital;
cancers called benign 4.3% (1.8 to 9.6) and 6.7% (3.1 to 13.8). AUC intervals resample patients (near-copy groups for
BUSI, which numbers none) 2,000 times; shares use Wilson's score interval. [Every figure](results/breast.json).

![ROC, calibration, decision curve and learning curve](breast-results.png)

The decision curve shows more net benefit than biopsying everyone at every threshold from about 5% upwards. At
thresholds below that, biopsy everyone.

### By group (unseen patients)

| Group | Cases (malignant) | AUC | Cancers called benign | Not sure |
|---|---|---:|---:|---:|
| Brazil (BUS-BRA) | 288 (88) | 0.913 | 4.5% | 26% |
| Egypt (BUSI) | 72 (29) | 0.967 | 3.4% | 25% |
| BI-RADS 3 "probably benign" | 81 (7) | 0.743 | **28.6%** | 30% |
| BI-RADS 4 "suspicious" | 105 (55) | 0.857 | 3.6% | 30% |

The sets do not record age or ethnicity, so fairness across them **could not be measured**.

**What colour alone does.** A logistic regression that sees only the mean and spread of each channel, fitted on the
same training pictures (`python -m earlylight_ml.shortcut breast --work data/work`), scores AUC 0.46 on the
test pictures and 0.65 on the other hospital's (the model: 0.93 and 0.91). Brightness is no shortcut here.

## Tried and not adopted

Retrained with what differs between ultrasound machines varied on purpose (stretch, speckle grain, gain with depth,
acoustic shadow). Both models were compared on the validation pictures only (359, 116 cancers):

| Validation | Released | With augmentation |
|---|---|---|
| AUC | 0.961 | 0.950 |
| Cancers found at 95% specificity | 83% | 80% |
| Answered "not sure" | 21% | 26% |
| Cancers called benign | 3.4% | 3.4% |
| Outline overlap (Dice) | 0.843 | 0.839 |

No gain, so the released model stays and the augmentation is off; the options remain in `train.py` for experiments.
On the test sets the retrained model missed one BI-RADS 3 cancer of seven instead of two and answered "not sure" to
31% instead of 26%. That was not a reason to switch: it would be choosing by the test set, and one case in seven is
noise.

## Limits

- **It is weakest where it would matter most.** Among lesions radiologists rated "probably benign", 2 of 7 cancers
  were called benign. A benign answer must not be used to cancel follow-up.
- **Outlines are clearly worse on a new hospital** (0.72 against 0.86). Check the outline before using a diameter.
- **Slightly optimistic thresholds.** The validation patients chose the best epoch and then set the thresholds, so
  the 5% promise is a little generous: test cancers were called benign 4.3% of the time here, but 6.7% at the other
  hospital.
- **Only the kinds of picture seen.** Three countries, a handful of scanners. Colour Doppler, elastography and
  handheld probes were not measured.
- **BUSI gives no patient numbers**, so two different views of one Egyptian patient could be on both sides.

## Shape of the outline

The app says when the outline is taller than it is wide, a sign radiologists count as suspicious. It is read from the
model's outline, which agreed closely with the radiologist's on this:

| Taller than wide (model's outline) | Cancers | Benign lumps |
|---|---:|---:|
| Unseen patients | 11% (13 of 116) | 5% (11 of 241) |
| Unseen hospital | 20% (17 of 86) | 3% (5 of 171) |

Most cancers are wider than tall, so the app says nothing when the sign is absent: it would reassure nobody rightly.

## Damaged pictures

**Blur is refused.** A 1 pixel blur took cancers called benign at the unseen hospital from 7% to 20% while only 8% of
those pictures were turned away. A picture is now refused when its edges turn less sharply, against how steep they are,
than in 99% of the validation pictures. That refuses every blurred copy and 0.3% and 0.4% of untouched test and outside
pictures. The guard was added after seeing what blur did to the test pictures; its limit comes from validation only.

**JPEG is not.** Saving at quality 30 raises cancers called benign from 7% to 12% at the unseen hospital and from 4% to
10% on unseen patients.
[All kinds of damage](robustness.md).

## Wrong pictures

A [kind-of-picture model](model-card-kinds.md) runs first and turns away other kinds of picture. It exists mainly because this check's own refusal let
every thyroid ultrasound through; about one in three still gets through.

A separate check compares the picture's texture with the training pictures and refuses what does not look like
breast ultrasound. It refused 300 of 300 brain MRI slices, 300 of 300 skin close-ups and 300 of 300 colon tissue
tiles, and also 0.3% of real test scans and 0.4% of the other hospital's.

The threshold sits between the real validation pictures and the nearest of these wrong kinds, so the 300 of 300 is
partly by construction. Other kinds of wrong picture (chest X-rays, photographs of documents) were not tried.

## Whole screen captures

An upload is often a capture of the scanner's whole screen, with the scan in only part of it. The app reads the
picture whole first; if that is refused, it cuts out the largest bright area and reads that. Measured on the 360 test
pictures put on a made-up screen (settings text, a grey bar, a ruler; the scan about half of it):

| | Whole screen only | With the second look |
|---|---:|---:|
| Refused | 41% | 1% |
| Answered "not sure" | 18% | 31% |
| Right when it answers | 94% | 92% |
| Cancers called benign | 2.6% | 2.6% |

Of the same 360 pictures as published, one is now refused as blurred and the rest get the same answers as before, and none of 100 each of brain MRI, colon tissue
and mammogram pictures is accepted, with or without the second look. The screen is a drawing: captures from real
scanners have not been measured. Reproduce with
`python -m earlylight_ml.screens --data data/raw --work data/work --models artifacts`.
