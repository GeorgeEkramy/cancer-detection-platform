# Protocol draft: breast ultrasound check at one hospital

Version 0.1, 1 January 2027. This is stage 1 of the [validation plan](validation-plan.md)
([#65](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/65)). **No hospital has agreed to it and no
ethics committee has seen it.** The partner's clinical lead confirms or changes the pass limits before any data is
collected; after approval nothing here changes without a new version.

## Question

In consecutive patients with a breast lesion seen on ultrasound, how often does the released check answer "benign"
for a cancer, and how often does it answer at all?

## The model, locked

Release `models-6`, `breast/model.onnx`, SHA-256
`448e66a436b42c8be17b2dd272f97cec1d63e549ee536183411d9ccdbdf9b59d`, answering as the app does (guard model and
second look at screen captures included). No retraining and no threshold change.

## Cases

- **In:** consecutive patients aged 18 or over with a lesion on B-mode ultrasound between two dates fixed in advance,
  who have the reference standard below.
- **One lesion a patient:** the one biopsied; if several, the highest BI-RADS grade, then the largest.
- **One picture a lesion,** chosen before the model runs: the saved grey B-mode still with the longest measured
  diameter. Callipers and marks may stay; whether they are there is recorded.
- **Out:** Doppler, elastography and 3D pictures; lesions already operated on or treated.

## Reference standard

Pathology from biopsy or surgery within six months of the picture or, for lesions not biopsied, no change on imaging
for at least 24 months. Decided without sight of the model's answer. The BI-RADS grade is the one in the original
report.

## Measures

| Measure | Proposed pass limit | Released model on public data |
|---|---|---|
| **Cancers answered "benign"** (main) | 5% or fewer, upper end of the 95% interval 8% or less | 4.3% held out, 6.7% Spain, 2.0% Poland |
| Lesions given an answer (not "not sure", not refused) | 65% or more | about 74%, 70%, 72% |
| Benign lumps answered "malignant" | 15% or fewer | 8.6%, 6.9%, 24.0% |

Also reported: AUC, calibration, accuracy when it answers, and outline overlap with a radiologist's tracing on 100
lesions picked at random. Subgroups: BI-RADS grade, age (under 40, 40 to 59, 60 and over), size (to 10 mm, 11 to 20,
over 20) and ultrasound machine.

On today's public figures the model would miss the first limit in Spain and the third in Poland. That is a possible
result of this study, not a reason to move the limits.

## Size

At least 200 cancers proven by pathology, which puts a miss rate near 5% within about 3 points either way. Patients
are taken in order until that number is reached (likely 600 to 800).

## Analysis

- The model is run once, on a computer at the hospital. The script that reads a folder and writes one row a picture
  is written and reviewed before the data arrives.
- Proportions carry Wilson 95% intervals. Refused pictures are counted and reported; a second analysis counts a
  cancer answered "not sure" or refused as missed.
- The figures are computed once. A changed model means a new study.

## Ethics and data

Approval, and consent or its waiver, as local law asks, before collection. Pictures are de-identified at the
hospital, names burnt into the picture included, and do not leave it; only summary figures are published. Nothing the
model says reaches the care of these patients.

## Reporting

The items of CLAIM 2024 ([table](validation-plan.md#claim-2024)). Every result, failures and subgroups included, goes
into the [model card](model-card-breast.md), whatever it shows.
