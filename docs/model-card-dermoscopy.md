# Model card: dermoscope picture of a skin spot (not released)

> **Not released and not in the app.** Two attempts have been tested on places they had never seen, and each missed a
> limit set beforehand. The first called **9.1% of cancers and precancers harmless** (limit 5%). The second said "not
> sure" about **73% of harmless keratoses** at one place (limit 50%). What is next is in
> [#168](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/168).

## What was built

Given one dermoscope picture of one skin spot: `benign`, `precancer` (actinic keratosis), `melanoma`, `basal_cell`,
`squamous_cell` or `unsure`, with a probability and a heat map.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
ONNX file. Pictures are 256 pixels on the longer side; turning, flipping and colour jitter in training. Temperature
scaling and split conformal prediction, both fitted on validation patients.

## Second attempt: more pictures, two new places

The same recipe, trained on 11,074 pictures instead of 4,777: the first attempt's training patients, the four hospitals
it was judged on, and 5,105 more biopsy-proven ISIC pictures whose patient is not recorded, so they were used to learn
from only. 36 near copies of a validation or test picture were left out, and 10 copies with disagreeing diagnoses.
Validation and test patients are the first attempt's.

It was judged once, on two places no model here had seen, against limits written on
[#168](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/168) before a picture was downloaded.

| Judged once | Limit | Result |
|---|---|---|
| Imperial College London, 1,126 cancers: called benign | at most 5% | 1.0% |
| Imperial: "not sure" | at most 50% | 46% |
| Dr. Navarrete's set, 150 seborrhoeic keratoses: called cancer or precancer | at most 20% | 13% |
| Navarrete: "not sure" | at most 50% | **73%** |

One limit missed, so it is held back, and both places are now spent.
[Every figure](results/dermoscopy-second-attempt.json).

- **On the same test patients** the extra pictures changed little: AUC 0.822 (first attempt 0.819), cancers and
  precancers called benign 3.8% (4.3%), "not sure" 53% (54%), accuracy when it answers 80% (81%). They are no longer
  certainly unseen: an added picture with no patient recorded could be one of theirs.
- **Do not read the pooled AUC over the two places (0.80).** One holds only cancers and the other only harmless spots,
  so telling the places apart is enough: colour alone scores 0.85 there (0.66 on unseen patients).
- **Which kind it guesses**, made to guess: on the test patients benign 68%, precancer 30%, melanoma 62%, basal cell
  81%, squamous cell 48%; at the new places benign 45%, melanoma 62%, basal cell 68%, squamous cell 41%.

## First attempt: data

[ISIC Archive](https://www.isic-archive.com) pictures under CC0 or CC-BY whose diagnosis was proven under a microscope
and whose patient is recorded. The exact pictures are named in a list with a checksum
([release `data-2`](https://github.com/GeorgeEkramy/cancer-detection-platform/releases/tag/data-2)).

| Part | From | Pictures (needing action) |
|---|---|---:|
| Training | New York and contributors who name no hospital | 4,777 (1,990) |
| Validation: epochs and thresholds | other patients of the same | 953 (397) |
| Test | other patients of the same | 957 (399) |
| Outside hospitals: read once per rule | Buenos Aires, Sydney, Brisbane, Athens | 1,192 (722) |

No patient is in two parts. Eight pictures that are copies of one another with different diagnoses are set aside.
Two pictures count as copies only when their fingerprints are close **and** their small grey versions match: by
fingerprint alone, close-ups of skin chained unrelated patients together.

Every harmless spot here was cut out and examined, so each one worried a doctor. That is a harder test than telling
cancer from everyday moles.

## First attempt: results

| | Unseen patients, same sources | Unseen hospitals |
|---|---:|---:|
| AUC (needing action against harmless) | 0.819 (0.774–0.862) | 0.833 (0.806–0.858) |
| Cancer or precancer called benign | 4.3% (2.7–6.7) | **9.1% (7.2–11.5)** |
| Benign called cancer or precancer | 6.6% (4.8–9.0) | 1.7% (0.9–3.3) |
| Answered "not sure" | 54% (51–57) | 63% (61–66) |
| Accuracy when it does answer | 81% | 71% |
| Calibration error (lower is better) | 0.131 | 0.072 |

In brackets: 95% intervals. [Every figure](results/dermoscopy.json).

Which kind it guesses, when made to guess:

| Truly | Found, unseen patients (cases) | Found, unseen hospitals (cases) |
|---|---:|---:|
| Benign | 71% (558) | 84% (470) |
| Precancer | 27% (37) | 7% (27) |
| Melanoma | 58% (205) | 38% (353) |
| Basal cell carcinoma | 73% (113) | 40% (230) |
| Squamous cell carcinoma | 64% (44) | 37% (112) |

**What colour alone does.** A logistic regression on the mean and spread of each colour scores AUC 0.68 on unseen
patients and 0.59 at the unseen hospitals, so the network learnt far more than colour.

## First attempt: why it was held back

| Unseen hospital | Pictures | Cancer or precancer called benign |
|---|---:|---:|
| Buenos Aires | 753 | 23 of 560 (4%) |
| Athens | 70 | 4 of 64 (6%) |
| Brisbane | 182 | 3 of 23 (13%) |
| Sydney | 187 | **36 of 75 (48%)** |

The ranking holds away from home; the line drawn at home does not. Every cancer in the Sydney pictures is a melanoma,
the kind it finds least often at unseen hospitals.

Nothing was tuned on these hospitals to repair this. Doing so would have made them one more validation set, with no
untouched hospital left to show whether the repair worked.

## How "not sure" was decided

The first rule had one threshold for each of the five answers. It named a class only when the other four were ruled
out, and said "not sure" to 93% of validation pictures (94% of both test parts, missing 0.8% and 1.7% of cancers). The
rule used here first decides harmless against everything else, then names the likeliest of the rest. It was chosen on
validation patients, after the first rule's test figures had been seen.

## Limits

- Not in the app, so no check for wrong or blurred pictures was fitted for it.
- Skin colour is not recorded for most pictures.
- Biopsied spots only: how it behaves on everyday moles is unknown.

## Reproduce

These rebuild the second attempt; the first attempt's split is the one at release `v1.3.0`.

```sh
pip install -e ".[data,train]"
python -m earlylight_ml.fetch --data data/raw isic-dermoscopy isic-dermoscopy-outside isic-dermoscopy-more isic-dermoscopy-fresh
python -m earlylight_ml.prepare dermoscopy --data data/raw --out data/work
python -m earlylight_ml.shortcut dermoscopy --work data/work
python -m earlylight_ml.train dermoscopy --work data/work --out runs
python -m earlylight_ml.confidence dermoscopy --work data/work --model runs/dermoscopy --out docs/results
```
