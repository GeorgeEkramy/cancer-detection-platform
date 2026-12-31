# Model card: mammogram (not released)

> **Not released and not in the app.** Trained again on seven times more pictures, it reads collections it never saw far
> better than before, but it misses the limits fixed before training: it calls 43% of the cancers of one outside set
> benign, and says "not sure" to 71% of the CMMD test pictures. See
> [#133](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/133).

## What was built

Given one mammogram: the probability of cancer, an answer (`benign`, meaning no cancer, `malignant` or `unsure`) and a
heat map.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
ONNX file. Grey pictures, cut to the breast and set to 384 × 384. Temperature scaling and split conformal prediction
with one threshold per class, both fitted on the validation pictures. Six pictures a step (more did not fit the 2 GB
card), up to 30 epochs, stopped after six without a better validation AUC.

## Data

| Set | Where | Learnt | Validated | Tested | Licence |
|---|---|---:|---:|---:|---|
| [CMMD](https://doi.org/10.7937/tcia.eqde-4b16), biopsy-proven | China | 2,664 (1,262 patients) | 528 | 536 (255 patients) | CC BY 4.0 |
| [CDD-CESM](https://doi.org/10.7937/29kw-ae92), low-energy pictures | Cairo | 713 (233 patients) | 149 | 141 (47 patients) | CC BY 4.0 |
| [Mammogram Mastery](https://doi.org/10.17632/fvjhtskg93.1), cancer or not | Iraq | | | 745, outside | CC BY 4.0 |
| [Breast masses, recent views](https://zenodo.org/records/11446259): 50 women with a biopsy-proven cancer, 50 without | Cyprus | | | 200, outside | CC BY 4.0 |

Split by patient; 12 CMMD pictures that repeated others across sides were left out, and no picture of either outside
set has a near copy in training or validation. The Cyprus set was chosen and looked at before any result
([#133](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/133)). Mammogram Mastery had been used once, to
score the first model.

## Results

| Test set | Pictures (with cancer) | AUC | Brightness alone | Cancers called benign | "Not sure" | Right when it answers |
|---|---:|---:|---:|---:|---:|---:|
| Own test | 677 (423) | 0.843 | 0.544 | 4.5% | **62.5%** | 90.9% |
| of which CMMD | 536 (375) | 0.802 | 0.445 | 2.1% | **70.7%** | 93.0% |
| of which CDD-CESM | 141 (48) | 0.877 | 0.496 | **22.9%** | 31.2% | 87.6% |
| Outside | 945 (225) | 0.891 | 0.630 | **21.8%** | 23.1% | 93.3% |
| of which Mammogram Mastery | 745 (125) | 0.973 | 0.590 | 4.8% | 19.2% | 99.0% |
| of which Cyprus | 200 (100) | 0.727 | 0.406 | **43.0%** | 37.5% | 65.6% |

Bold misses a limit. AUC is above brightness alone by 0.10 or more on every set.

### What the app would answer

The same steps a user's picture goes through, on the original files of the outside sets, including the check that
turns away pictures that do not look like mammograms:

| | Called cancer | Not sure | Called benign | Turned away |
|---|---:|---:|---:|---:|
| Mammogram Mastery, 125 cancers | 34 | 64 | 6 | 21 |
| Mammogram Mastery, 620 without | 0 | 64 | 555 | 1 |
| Cyprus, 100 cancers | 9 | 48 | 43 | 0 |
| Cyprus, 100 without | 0 | 27 | 73 | 0 |

## Limits for release, fixed before training

| On every test set | Result |
|---|---|
| Cancers called benign: 5% or less | Missed: CDD-CESM 22.9%, Cyprus 43% |
| "Not sure": 50% or less | Missed: CMMD 70.7% |
| AUC at least 0.10 above brightness alone | Met |
| No patient or near copy shared between training and a test | Met |

## Why, and what was not tested

Two likely reasons, neither tested on its own: a mass or a cluster of calcifications is small, and shrinking a full
mammogram to 384 pixels loses much of it; and the Cyprus pictures come from women followed up by screening, whose
masses may be smaller than those of CMMD's referred patients. A third attempt at 512 pixels is described on
[#133](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/133).

## Reproduce

```sh
python -m earlylight_ml.fetch --data data/raw cmmd cdd-cesm cdd-cesm-notes mammogram-mastery cyprus-masses
python -m earlylight_ml.prepare mammogram --data data/raw --out data/work
python -m earlylight_ml.train mammogram --work data/work --out runs
python -m earlylight_ml.confidence mammogram --work data/work --model runs/mammogram --out docs/results
python -m earlylight_ml.shortcut mammogram --work data/work
```

The figures are in [`docs/results/mammogram.json`](results/mammogram.json).
