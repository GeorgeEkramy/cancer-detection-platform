# Model card: mammogram (not released)

> **Not released and not in the app.** Trained a third time, at 512 pixels, it validates better than before and still
> misses the limits fixed before training: it calls 51% of the cancers of one outside set benign, and says "not sure"
> to 58% of the CMMD test pictures. See
> [#133](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/133).

## What was built

Given one mammogram: the probability of cancer, an answer (`benign`, meaning no cancer, `malignant` or `unsure`) and a
heat map.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
ONNX file. Grey pictures, cut to the breast and set to 512 × 512. Temperature scaling and split conformal prediction
with one threshold per class, both fitted on the validation pictures. Three pictures a step with gradients added up
over two, and the encoder's pretrained batch statistics kept (a 2 GB card holds no more), up to 30 epochs, stopped
after six without a better validation AUC.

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
| Own test | 677 (423) | 0.871 | 0.545 | **5.7%** | **51.6%** | 90.9% |
| of which CMMD | 536 (375) | 0.842 | 0.446 | 2.7% | **58.2%** | 92.9% |
| of which CDD-CESM | 141 (48) | 0.858 | 0.495 | **29.2%** | 26.2% | 86.5% |
| Outside | 945 (225) | 0.835 | 0.628 | **28.4%** | 15.2% | 91.9% |
| of which Mammogram Mastery | 745 (125) | 0.963 | 0.586 | **10.4%** | 13.7% | 97.8% |
| of which Cyprus | 200 (100) | 0.720 | 0.406 | **51.0%** | 21.0% | 67.7% |

Bold misses a limit. AUC is above brightness alone by 0.10 or more on every set.

### What the app would answer

The same steps a user's picture goes through, on the original files of the outside sets, including the check that
turns away pictures that do not look like mammograms:

| | Called cancer | Not sure | Called benign | Turned away |
|---|---:|---:|---:|---:|
| Mammogram Mastery, 125 cancers | 50 | 41 | 13 | 21 |
| Mammogram Mastery, 620 without | 1 | 49 | 569 | 1 |
| Cyprus, 100 cancers | 23 | 26 | 51 | 0 |
| Cyprus, 100 without | 0 | 16 | 84 | 0 |

### A larger picture did not fix it

The 512 px recipe was chosen on validation, before any test, and then judged:

| | Mean validation AUC | Own test AUC | Outside AUC | Cancers called benign, own / outside | "Not sure", own / outside |
|---|---:|---:|---:|---:|---:|
| 384 px (second attempt) | 0.797 | 0.843 | 0.891 | 4.5% / 21.8% | 62.5% / 23.1% |
| 512 px (third attempt) | 0.863 | 0.871 | 0.835 | 5.7% / 28.4% | 51.6% / 15.2% |

It ranks better at home and worse elsewhere, so keeping more of the small details is not what it lacks on other
collections. The two training changes made to fit the card came with the larger size, so this compares the two recipes
rather than size alone.

## Limits for release, fixed before training

| On every test set | Result |
|---|---|
| Cancers called benign: 5% or less | Missed: own test 5.7%, CDD-CESM 29.2%, Mammogram Mastery 10.4%, Cyprus 51% |
| "Not sure": 50% or less | Missed: own test 51.6%, CMMD 58.2% |
| AUC at least 0.10 above brightness alone | Met |
| No patient or near copy shared between training and a test | Met |

## Why, and what was not tested

The collections differ in who is examined and how: CMMD are referred patients in China, CDD-CESM low-energy pictures
from contrast studies in Cairo, and the Cyprus pictures come from women followed up by screening, whose masses may be
smaller. A model that finds the lesion before judging it, or training pictures from screening, might close the gap;
neither has been tested. The third attempt needed a set no attempt had seen before it could be released; as it misses
the limits on the sets already seen, none was spent on it.

## Reproduce

```sh
python -m earlylight_ml.fetch --data data/raw cmmd cdd-cesm cdd-cesm-notes mammogram-mastery cyprus-masses
python -m earlylight_ml.prepare mammogram --data data/raw --out data/work
python -m earlylight_ml.train mammogram --work data/work --out runs
python -m earlylight_ml.confidence mammogram --work data/work --model runs/mammogram --out docs/results
python -m earlylight_ml.shortcut mammogram --work data/work
```

The figures are in [`docs/results/mammogram.json`](results/mammogram.json).
