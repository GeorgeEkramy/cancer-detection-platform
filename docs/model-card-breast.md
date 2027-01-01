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
| BrEaST-Lesions-USG | 256 (one a patient), of which 252 have a lesion | Poland | Outside test only, added after release |

All CC BY 4.0. A patient's pictures, and near copies of a picture, are all on one side of the split. Eight pictures
whose near copies carry a different label were set aside. Training: 1,891 pictures; validation: 359; test: 360 with
a lesion.

## Results

Measured on the exported file.

| | Unseen patients | Unseen hospital, Spain | Unseen centres, Poland |
|---|---|---|---|
| Cases (malignant) | 360 (117) | 264 (90) | 252 (98) |
| AUC | 0.926 | 0.909 | 0.867 |
| Average precision | 0.863 | 0.847 | 0.807 |
| Cancers found at 95% specificity | 62% | 62% | 45% |
| Answered "not sure" | 26% | 30% | 28% |
| Cancers called benign | 4.3% | 6.7% | 2.0% |
| Benign called malignant | 8.6% | 6.9% | **24.0%** |
| Accuracy when it does answer | 90.3% | 90.3% | 78.6% |
| Brier score (lower is better) | 0.108 | 0.117 | 0.190 |
| Calibration error (lower is better) | 0.056 | 0.060 | 0.175 |
| Outline overlap (Dice) | 0.861 | 0.719 | 0.767 |

**95% intervals.** AUC 0.926 (0.889 to 0.957) on the test set, 0.909 (0.839 to 0.957) in Spain and 0.867 (0.818 to
0.908) in Poland; cancers called benign 4.3% (1.8 to 9.6), 6.7% (3.1 to 13.8) and 2.0% (0.6 to 7.1). AUC intervals
resample patients (near-copy groups for BUSI, which numbers none) 2,000 times; shares use Wilson's score interval.
Every figure: [test and Spain](results/breast.json), [Poland](results/breast-poland.json).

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

These sets do not record age or ethnicity. The Polish set records age and breast tissue
([below](#by-age-and-breast-tissue-poland)); fairness across ethnicity **could not be measured**.

**What colour alone does.** A logistic regression that sees only the mean and spread of each channel, fitted on the
same training pictures (`python -m earlylight_ml.shortcut breast --work data/work`), scores AUC 0.46 on the
test pictures and 0.65 on the other hospital's (the model: 0.93 and 0.91). Brightness is no shortcut here.

### A second unseen country

The released model read BrEaST-Lesions-USG once, unchanged: same size, temperature and thresholds. The rules were
written down [before the files were downloaded](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/183).
Five radiologists or oncologists collected the pictures in Poland in 2019 to 2022 on Hitachi, Esaote, Samsung and
Philips scanners; every diagnosis rests on a core needle biopsy or more than two years of follow-up
([paper](https://doi.org/10.1038/s41597-024-02984-z)). No picture is a near copy of one in a training set.

**It missed few cancers and raised many false alarms.** 2 of 98 cancers were called benign, but 37 of 154 benign
lumps were called malignant, and the probabilities were much further from the truth (calibration error 0.175 against
0.060 in Spain). The thresholds were fitted on Brazilian and Egyptian patients and did not carry over.

Where the false alarms are, by the BI-RADS grade the Polish radiologists gave:

| BI-RADS | Benign lumps | Called malignant | Cancers | Called benign |
|---|---:|---:|---:|---:|
| 2 "benign" | 30 | 5 | 0 | |
| 3 "probably benign" | 37 | 2 | 0 | |
| 4a "low suspicion" | 43 | 8 | 1 | 0 |
| 4b "moderate suspicion" | 30 | 12 | 16 | 1 |
| 4c "high suspicion" | 8 | 6 | 41 | 1 |
| 5 "highly suggestive of malignancy" | 6 | 4 | 40 | 0 |

30 of the 87 benign lumps graded 4a or higher were called malignant, against 7 of 67 graded 2 or 3: the model is
mostly wrong where the radiologists were suspicious too. This set cannot say anything about cancers missed among
BI-RADS 3 lesions, because it has none.

### By age and breast tissue (Poland)

What the app answered, by what the set records about each patient. The age bands were fixed
[before counting](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/186).

| Group | Benign lumps | Called malignant (95% interval) | Cancers | Called benign (95% interval) | Not sure |
|---|---:|---|---:|---|---:|
| Under 45 | 50 | 16% (8 to 29) | 14 | 1, 7% (1 to 31) | 28% |
| 45 to 59 | 47 | 34% (22 to 48) | 21 | 0, 0% (0 to 15) | 22% |
| 60 and over | 28 | 21% (10 to 40) | 51 | 1, 2% (0 to 10) | 29% |
| Mostly fat | 56 | 30% (20 to 43) | 45 | 0, 0% (0 to 8) | 23% |
| Mostly fibroglandular | 72 | 19% (12 to 30) | 25 | 1, 4% (1 to 20) | 29% |

Every pair of intervals overlaps, so no group is shown to fare worse. With 14 to 51 cancers a group, a real difference
could easily hide here. Age was not recorded for 42 patients and tissue for 49; 7 were lactating (5 benign lumps, no
cancers).

### Can a site fix this with its own cases?

Only partly. The temperature and thresholds were re-fitted on random samples of the Polish cases and judged on the
rest, 500 times each (the median is shown, then the 5th to 95th percentile):

| Local cases used | Benign called malignant | Cancers called benign | Answered "not sure" |
|---|---|---|---|
| None (as released) | 24% | 2% | 28% |
| 40 | 3% (0 to 12) | 0% (0 to 0) | 85% (70 to 97) |
| 80 | 3% (0 to 11) | 2% (0 to 10) | 58% (41 to 79) |
| 120 | 4% (0 to 10) | 4% (0 to 14) | 51% (39 to 69) |

The false alarms go away because the check stops answering: with 120 local cases it says "not sure" to half of them,
and with few cases the share of cancers it calls benign can be anywhere up to 14%. New thresholds cannot make a model
separate better than it does at that place (AUC 0.867), so the app offers no such option. More local cases than this,
or training on some of them, might do better; neither was measured. `--local 40 80 120` in
`earlylight_ml.confidence` reproduces the table ([figures](results/breast-poland.json),
[#185](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/185)).

### What the app would answer

Read through the app's own steps, which also refuse some pictures, 2 of the 256 were turned away as not a breast
ultrasound (one of them a cancer). The 4 pictures of normal breasts were answered "not sure" (2) or benign (2).

## Tried and not adopted

**Varying what differs between machines** (stretch, speckle grain, gain with depth, acoustic shadow), so that the
check would travel better to a new hospital
([#66](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/66), protocol written before training,
[figures](results/breast-unseen-hospital.json)).

First, without Spain: train on one training hospital, measure on the whole of another.

| Trained on, measured on | Outline Dice, plain and augmented | AUC, plain and augmented |
|---|---|---|
| Brazil, then Egypt | 0.663 and 0.685 | 0.884 and 0.879 |
| Egypt, then Brazil | 0.658 and 0.697 | 0.771 and 0.761 |

Outlines gained 0.031 on average (the bar was 0.02), so the three-model version was trained on all the training
hospitals and compared with the released one:

| | Released | With augmentation |
|---|---|---|
| Validation (359, 116 cancers): AUC | 0.961 | 0.950 |
| Validation: outline Dice | 0.843 | 0.839 |
| Unseen patients (360): outline Dice | 0.861 | 0.866 |
| Unseen patients: cancers called benign | 4.3% | 2.6% |
| Unseen patients: answered "not sure" | 26% | 31% |
| Spain, never seen (264): outline Dice | 0.719 | 0.726 |
| Spain: AUC | 0.909 | 0.905 |
| Spain: cancers called benign | 6.7% | 6.7% |
| Spain: answered "not sure" | 30% | 34% |

**Not released.** Its validation AUC is 0.011 under the released model's and the rule allowed 0.01. Once three sources
are trained together the gain on a new hospital is small. The options stay in `train.py`, switched off.

**Reading two pictures of one lesion together.** BUS-BRA often has two. Averaging the released model's two chances (a
rule chosen on validation) raised AUC on unseen patients from 0.902 to 0.912 (95% interval of the gain -0.002 to
0.021), answered "not sure" more often (30% against 25%) and called as many cancers benign (5.3%). Not adopted
([#59](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/59)).

**Why no threshold fixes BI-RADS 3.** Among the 67 validation pictures graded BI-RADS 3 there are 7 cancers, and the
released model gives them a chance of cancer of 7%, 9%, 17%, 32%, 70%, 89% and 95%. No threshold separates the lowest
three without turning many harmless lesions into "not sure". More BI-RADS 3 lesions with biopsy results, or Doppler
or elastography of the same lesion, might; the open sets here have neither.

**Calling a lesion's shape irregular** from the model's outline agreed too little with the Polish radiologists (AUC
0.68, against 0.84 when the same measure is taken from their own outlines): the model draws lesions too smooth. The app
does not say it ([#189](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/189)).

## Limits

- **It is weakest where it would matter most.** Among lesions radiologists rated "probably benign", 2 of 7 cancers
  were called benign (95% interval 8% to 64%: seven cancers are too few to judge a change by). A benign answer must
  not be used to cancel follow-up.
- **False alarms can be far more frequent elsewhere.** 24% of benign lumps were called malignant in Poland, against
  7% in Spain. A malignant answer means the lesion needs a closer look, not that it is cancer.
- **Outlines are clearly worse on a new hospital** (0.72 in Spain, 0.77 in Poland, against 0.86). Check the outline
  before using a diameter.
- **Slightly optimistic thresholds.** The validation patients chose the best epoch and then set the thresholds, so
  the 5% promise is a little generous, and it moved between places: cancers were called benign 4.3% of the time on
  the test patients, 6.7% in Spain and 2.0% in Poland.
- **Only the kinds of picture seen.** Four countries, a handful of scanners. Colour Doppler, elastography and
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
every thyroid ultrasound through; about one in three of TN5000's still gets through, and 28% of a second thyroid
collection's whole screens.

A separate check compares the picture's texture with the training pictures and refuses what does not look like
breast ultrasound. It refused 300 of 300 brain MRI slices, 300 of 300 skin close-ups and 300 of 300 colon tissue
tiles, and also 0.3% of real test scans and 0.4% of the other hospital's.

The threshold sits between the real validation pictures and the nearest of these wrong kinds, so the 300 of 300 is
partly by construction. Other kinds of wrong picture (chest X-rays, photographs of documents) were not tried.

## Whole screen captures

An upload is often a capture of the scanner's whole screen, with the scan in only part of it. The app reads the
picture whole first; if that is refused, it cuts out the largest bright area and reads that. The second look is held
to more: the cut-out must be as near the training pictures as 99% of the validation pictures are (0.75 of the refusal
limit), and a screen the kind-of-picture model calls another organ gets none. Measured on the 360 test pictures put
on a made-up screen (settings text, a grey bar, a ruler; the scan about half of it):

| | Whole screen only | With the second look |
|---|---:|---:|
| Refused | 41% | 1% |
| Answered "not sure" | 18% | 31% |
| Right when it answers | 94% | 92% |
| Cancers called benign | 2.6% | 2.6% |

Of the same 360 pictures as published, one is now refused as blurred and the rest get the same answers as before, and none of 100 each of brain MRI, colon tissue
and mammogram pictures is accepted, with or without the second look. The screen is a drawing: captures from real
scanners have not been measured.

Both sides of the second look, measured on pictures from elsewhere: of 300 Spanish breast scans put on the same
screen, 95% are read (7% without it). Of 387 whole screens of a thyroid collection never learnt from, 28% are still
read as breast (14% without it). Until [#221](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/221)
the second look was no stricter than the first and let 42% of those in. Reproduce with
`python -m earlylight_ml.screens --data data/raw --work data/work --models artifacts`.
