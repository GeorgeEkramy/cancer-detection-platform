# Model card: brain MRI

> **Withdrawn on 1 January 2027: the app no longer offers this check.** The first version mostly could not answer
> scans from other hospitals. A second version, which learnt from more hospitals and was tested once on new ones on
> 2 January 2027, missed its limits too: it called a tumour on 39% and 12% of slices away from the tumour, and it
> never named a pituitary tumour. See [Tested on other hospitals](#tested-on-other-hospitals).

> **Read the scores with suspicion.** They are far higher than the data can justify. The reasons are under
> [Why the scores flatter it](#why-the-scores-flatter-it).

## What it does

Given one T1-weighted brain MRI slice it returns an answer (`no_tumor`, `glioma`, `meningioma`, `pituitary` or
`unsure`), the probability of each, the tumour's outline, and a map of what pushed the answer.

**For:** a second opinion for a clinician who is already reading the scan.
**Not for:** ruling a tumour out, screening, or any other brain disease. It has no regulatory approval.

## Tested on other hospitals

### Version 2, tested on new hospitals (2 January 2027)

Limits were fixed on [#242](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/242) before training.
On one slice a patient (the slice where the expert's outline of the tumour is largest), for **each** tumour type: at
most 5% called "no tumour"; at most 50% with no answer ("not sure", refused, or turned away as another kind of
picture); and on slices away from any tumour, at most 10% called a tumour. Every picture was read as the app reads an
upload: the kind-of-picture model, then the brain model. Each set was scored once; nothing about the model was
changed after these scores were seen.

| One slice a patient | Glioma, MOTUM (hospitals in China, Germany, US) | Meningioma, OpenNeuro (Russia) | Pituitary, London (patients no version had read) |
|---|---|---|---|
| Patients | 29 | 35 | 34 |
| No answer (limit 50%) | 3, 10% (4 to 26) | 2, 5.7% (1.6 to 19) | 10, 29% (17 to 46) |
| Called "no tumour" (limit 5%) | 0, 0% (0 to 12) | 0, 0% (0 to 10) | 2, **5.9%** (1.6 to 19) |
| Tumour named right | 25, 86% (69 to 95) | 33, 94% (81 to 98) | 0, **0%** (0 to 10) |
| Slices away from any tumour called a tumour (limit 10%) | 34 of 87, **39%** (29 to 50) | 13 of 105, **12%** (7.4 to 20) | 4 of 102, 3.9% (1.5 to 9.7) |
| Met the limits | no | no | no |

Ranges are 95% Wilson intervals. [Every figure](results/brain-second.json).

- **Glioma (MOTUM).** It found the tumours: 25 of 29 named right, one called a different tumour, none called "no
  tumour", and 3 no answer (one turned away as another kind of picture, two "not sure"). But it called a tumour on
  34 of 87 slices away from the tumour, well over the 10% limit. On 133 more slices through the same tumours it
  named the glioma right 107 times (80%), called 5 meningioma, 3 "no tumour" and gave no answer to 18 (14%).
- **Meningioma (OpenNeuro).** It named 33 of 35 right, none called "no tumour", and gave no answer to 2 (5.7%),
  but called a tumour on 13 of 105 slices away from the tumour, just over the limit. On 175 more slices through the
  same tumours it named the meningioma right 76 times (43%), called 47 glioma, 6 "no tumour" and gave no answer
  to 46 (26%).
- **Pituitary (London).** It never said "pituitary". Of the 34 largest-outline slices it called 22 glioma, gave
  no answer to 10 and called 2 "no tumour"; 5.9% called "no tumour" misses the 5% limit, and the wrong tumour
  type means no pituitary tumour was named right. On 102 slices away from the tumour, 4 were called a tumour
  (3.9%, within the limit). On 164 more slices through the tumours: 100 called glioma, 2 meningioma, 13 "no
  tumour" and 49 no answer.
- **Metastases (MOTUM, not judged, published).** The check has no "metastasis" answer. On 38 largest-outline
  slices it called 19 glioma, 10 meningioma, 1 "no tumour" and gave no answer to 8. On 138 more slices through
  the tumours it called 79 glioma, 21 meningioma, 9 "no tumour" and gave no answer to 29. On 107 slices away
  from the tumour it called a tumour 53 times (50%: 35 glioma and 18 meningioma).

All three tumour types missed at least one limit, so the check stays withdrawn. Nothing about this model was
changed after these figures were seen. A third version would need hospitals that are in neither its training nor
these tests; every set above has now been read once.

### Version 1, tested on other hospitals (1 January 2027)

Limits were fixed on [#37](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/37) before any scan was
downloaded. On the slice where each patient's tumour is largest, at most 5% of tumours may be called "no tumour" and at
most 50% may get no answer ("not sure" or refused), **for each tumour type**, or the check comes out of the app. Each
slice was read as the app reads an upload: the kind-of-picture model, then this one. T1 after contrast, axial.

| One slice a patient | Glioma, Boston (ReMIND) | Pituitary, London (Figshare 27894084) |
|---|---|---|
| Patients | 44 | 68 |
| No answer (limit 50%) | 34, **77%** (63 to 87) | 65, **96%** (88 to 98) |
| Called "no tumour" (limit 5%) | 0, 0% (0 to 8) | 3, 4.4% (1.5 to 12) |
| Tumour named | 10, 23% | none |
| More slices through the same tumours with no answer | 177 of 202 | 311 of 325 |
| Slices away from any tumour called a tumour | 7 of 132 | 1 of 204 |

Ranges are 95% Wilson intervals. One tumour type missing a limit is enough, and both of these miss the second.
[Every figure](results/brain-independent.json).

The glioma and pituitary slices are ordinary T1 pictures after contrast, in the same orientation as the training
pictures. Why version 1 could not read them has not been established; the [reasons to doubt the scores
below](#why-the-scores-flatter-it) are the likely ones. Version 2 learnt from the Boston gliomas and the Seoul
meningiomas; London was kept unseen for both versions.

### Meningiomas: measured, but not a fair test

The third set version 1 read (Seoul, Zenodo 5945963) is published with the skull cut away, which neither the training
pictures nor a hospital's export look like. My conversion also set the brightness window over the whole, mostly
empty, volume, which washed the brain out (median grey 176, against 66 and 94 in the other two sets). So these
figures do not say how the check reads an ordinary scan, and the decision does not rest on them. They are published
because the protocol said every figure would be. Version 2 learnt from these volumes after toning the washed-out
pictures back.

| One slice a patient | Meningioma, Seoul |
|---|---|
| Patients | 89 |
| No answer | 43, 48% (38 to 59) |
| Called "no tumour" | 31, **35%** (26 to 45) |
| Tumour named | 15, 17% |

Some of the tumours called "no tumour" are plain to the eye on the slice. Healthy brains from the same set were called
"no tumour" on 50 of 60 slices and a tumour on none, so that answer may be what version 1 fell back on when a picture
looked unlike its training.

## Model

Three EfficientNet-B0 encoders (ImageNet weights to start), each with a classification head and an outline decoder,
trained from different random seeds and averaged into one 50 MB ONNX file. Grey pictures at 256 × 256, fitted
without stretching. Temperature scaling and split conformal prediction with one threshold per class, both fitted on
the validation pictures, set to leave out a true class about 5% of the time.

Version 2 (trained 1 January 2027, model file SHA-256 `acb933fe…`) kept the architecture and learnt from BRISC,
ReMIND and Seoul. While training, pictures were softened, lighter and darker mid greys were made at random, and a
little stretching and grain were added ([#242](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/242)).

## Data

| Set | Pictures used | Country | Role in version 2 |
|---|---:|---|---|
| BRISC 2025 | 5,966 (T1-weighted; axial, coronal, sagittal) | Not stated, several sources | Training 4,240, validation 864, test 862 |
| ReMIND (TCIA) | 378 (gliomas before surgery, T1 after contrast) | United States | Training 311, validation 40, test 27 |
| Seoul (Zenodo 5945963) | 795 (meningiomas and healthy brains, skull cut away, toned back from the washed-out export) | South Korea | Training 551, validation 109, test 135 |
| PMRAM | 938 | Bangladesh | Outside test only |

All CC BY 4.0. Pictures that are near copies of one another are on the same side of the split. The [test sets of
version 2](datasets.md) are mapped from the scanners' own volumes with the experts' tumour outlines.

## Results

Measured on the exported version 2 file on the collections it learnt from.

| | Unseen pictures | Other collection, copies removed |
|---|---|---|
| Cases (with a tumour) | 1024 (787) | 938 (549) |
| AUC, tumour against none | 1.000 | 0.995 |
| Right class of all, never unsure | 98.0% | 94.8% |
| Answered "not sure" | 4% | 7% |
| Accuracy when it does answer | 99.3% | 97.5% |
| Tumours called no tumour | 0.5% | 1.8% |
| No tumour called a tumour | 0.0% | 2.3% |
| Glioma found | 98.3% | 96.4% |
| Meningioma found | 95.3% | 93.5% |
| Pituitary found | 100.0% | not tested |
| Calibration error (lower is better) | 0.011 | 0.025 |
| Outline overlap (Dice) | 0.810 | no outlines |

**95% intervals.** AUC 1.000 (0.999 to 1.000) on the test set and 0.995 (0.991 to 0.998) on the other collection;
tumours called no tumour 0.5% (0.2 to 1.3) and 1.8% (1.0 to 3.3). BRISC numbers no patients, so its groups are
near copies; the AUC intervals resample groups and are likely too narrow, while shares use Wilson's score interval.
[Every figure](results/brain.json).

![ROC, calibration, confusion table and learning curve](brain-results.png)

## Why the scores flatter it

- **BRISC numbers no patients.** It is 862 of the 1024 test pictures, and neighbouring slices of a patient are
  almost alike, so the model is very likely tested on people it trained on. ReMIND and Seoul number patients, but
  their test parts are small (27 and 135 pictures).
- **The outside set is not really outside.** PMRAM says it comes from two medical colleges, yet all of its pituitary
  pictures and half of its gliomas are BRISC pictures. Those copies (564) were removed, which leaves no pituitary
  tumour at all, and the rest may still share a source with the training set.
- **The classes may differ in more than the tumour.** Public brain sets are assembled from older collections, often
  one per class. A model can learn the look of the collection. The outlines overlap the tumours well (0.81), so it
  is at least looking in the right place, but the data cannot show that this is all it uses.
- **Two sets sold as outside tests were not used** because about half of each is the training set again (see the
  README).

Treat it as a demonstration of the method. The tests that decide whether it can be offered are the new hospitals in
[Version 2](#version-2-tested-on-new-hospitals-2-january-2027) and [Version 1](#version-1-tested-on-other-hospitals-1-january-2027),
and it failed there.

**What colour alone does.** A logistic regression that sees only the mean and spread of each channel, fitted on the
same training pictures (`python -m earlylight_ml.shortcut brain --work data/work`), scores AUC 0.69 on the test
slices and 0.63 on the outside collection (the model: 1.000 and 0.995). So part of what tells these sets' classes
apart is brightness, which another scanner may not share.

## Limits

- One slice only. A slice without a tumour says nothing about the rest of the brain.
- It knows three tumour types. Lymphoma, stroke, abscess and demyelination were never shown to it. On the MOTUM
  metastases set (published, not judged) it called 29 of 38 metastatic tumours glioma or meningioma and one "no
  tumour".
- T1-weighted pictures only. T2, FLAIR, diffusion and CT were not measured.
- Ages, sexes and scanners are not recorded, so fairness **could not be measured**.

## Damaged pictures

Measured on version 1: cancers called benign stay at 2% or less under every kind of damage tried. Heavy damage is
mostly refused. [All kinds of damage](robustness.md). Version 2 was not put through these damage tests.

## Wrong pictures

A [kind-of-picture model](model-card-kinds.md) runs first and turns away other kinds of picture. It exists mainly because this check's own refusal let
most mammograms and nearly every liver ultrasound through.

A separate check compares the picture's texture with the training pictures and refuses what does not look like a
brain MRI slice. Measured on version 1, it refused 300 of 300 breast ultrasound pictures, 300 of 300 skin close-ups
and 300 of 300 colon tissue tiles, and 0.5% of the real test slices. It also refused **11%** of the outside
collection, which look different enough from the training pictures that no answer is given.

The threshold sits between the real validation pictures and the nearest of these wrong kinds, so the 300 of 300 is
partly by construction. Other kinds of wrong picture (chest X-rays, photographs of documents) were not tried.
