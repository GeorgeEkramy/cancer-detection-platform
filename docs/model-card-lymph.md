# Model card: lymph node tissue (not released)

> **Not released and not in the app.** At a second hospital it had never seen, it called **15% of tumour tiles
> tumour-free**. The limit set before training was 5%. A [second attempt](#a-second-attempt-stain-colours-varied) with
> the stain colours varied in training did worse. What is left is in
> [#153](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/153).

## What was built

Given one stained (H&E) tile of a lymph node, 96 × 96 pixels: `no_tumor`, `tumor` or `unsure`, with a probability and
a heat map. The label says whether the **central 32 × 32 pixels** hold any tumour
([WILDS](https://arxiv.org/abs/2012.07421)); tumour only at the edge does not count.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
ONNX file. Turning, flipping and colour jitter in training. Temperature scaling and split conformal prediction with one
threshold per class, both fitted on the validation patients.

## Data

[Camelyon17](https://camelyon17.grand-challenge.org/Data/) (CC0; five Dutch hospitals), in the WILDS tile form: every
10th tile of the training and test files and every 8th of one validation file.

| Part | Hospitals | Tiles (with tumour) |
|---|---|---:|
| Training | three | 24,006 (11,821) |
| Validation: epochs and thresholds | patients of the same three | 3,063 (1,273) |
| Test | other patients of the same three | 3,731 (2,371) |
| First outside hospital: for choices | hospital 1 | 2,900 (2,200) |
| Second outside hospital: read once | hospital 2 | 8,800 (4,400) |

No patient is in two parts. With few patients of very unequal size, the validation and test patients are named in
`tasks.json`, picked by their label counts before training.

**The order of work was fixed in advance:** make choices on hospital 1, then read hospital 2 once.

## Results

| | Unseen patients, same hospitals | Hospital 1 | Hospital 2 |
|---|---:|---:|---:|
| AUC | 0.987 (0.984–0.990) | 0.987 | 0.963 (0.959–0.967) |
| Tumour tiles called tumour-free | 3.7% (3.0–4.5) | 1.6% | **15.3% (14.3–16.4)** |
| Answered "not sure" | 6.0% (5.3–6.8) | 6.8% | 11.4% (10.7–12.0) |
| Accuracy when it does answer | 97.0% | 97.5% | 91.0% |
| Calibration error (lower is better) | 0.060 | | 0.153 |

In brackets: 95% intervals. They resample single tiles, because each part has very few patients, so they are too narrow.

**What colour alone does.** A logistic regression on the mean and spread of each colour scores AUC 0.73 on the test
tiles and 0.69 at hospital 2, so the network learnt far more than colour.

## Why it is held back

**The ranking travels, the threshold does not.** At hospital 2 the model still puts tumour tiles above tumour-free ones
about as well (AUC 0.96), but its probabilities sit lower, so many tumour tiles fall under the line drawn at home.
Calibration error more than doubles.

**The first outside hospital gave no warning.** It looked as good as home: 1.6% missed. One outside hospital is not
evidence that a model works at the next.

Nothing was tuned after hospital 2 was read. Doing so would have made it one more validation set, and there would be no
untouched hospital left to show whether the fix worked.

## Calibrating at each site: tried, not enough

Could a hospital repair it with labelled tiles of its own? The
[protocol](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/153#issuecomment-8269311726) was written
first. Each of 500 draws splits a hospital's ten slides in half: N tiles from one half refit the model's output, and
every tile of the other half is measured. A setting passes if, at both hospitals, tumour is missed 5% or less in 90% of
draws and the median "not sure" is 30% or less.

| Refitted on the site's own tiles | Setting that came closest | Hospital 1: draws within 5% missed / "not sure" | Hospital 2 |
|---|---|---|---|
| Temperature and thresholds | 1,600 tiles, target 1% | 88% / 22% | 100% / **48%** |
| The same and a shift of the score (a second procedure, written after the first failed) | 1,600 tiles, target 2% | **72%** / 14% | 92% / **34%** |

No setting from 100 to 1,600 tiles passes ([every setting](results/lymph-site-calibration.json)). A temperature and
thresholds cannot change which answer is likelier, so at hospital 2 they only turn misses into "not sure". With a shift
as well, hospital 2 nearly passes, but at hospital 1 what five slides teach does not hold often enough on the other
five. Each hospital has only six or eight slides with tumour, with between 10 and 2,800 tumour tiles, so these figures
say as much about how different slides are as about how many tiles are needed. PatchCamelyon, kept back for a
passing setting, was read later, once, by the second attempt below.

## A second attempt: stain colours varied

The [protocol](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/153#issuecomment-8270579691) was written
first: the same recipe, plus each tissue stain's amount varied by up to 30% in training (Tellez et al. 2019); one
setting, no tuning; judged once on PatchCamelyon's test tiles and on hospital 2.

| Tumour tiles called tumour-free (limit 5%), and "not sure" (limit 30% at outside sets) | First model | Stains varied |
|---|---:|---:|
| Unseen patients, same hospitals (3,731 tiles) | 3.7%, 6.0% | **5.4%**, 7.4% |
| Hospital 2 (8,800 tiles) | 15.3%, 11.4% | **20.2%**, 10.2% |
| PatchCamelyon test (32,768 tiles) | not read | **62.7%**, 12.2% |
| AUC: unseen patients / hospital 2 / PatchCamelyon | 0.987 / 0.963 / not read | 0.979 / 0.944 / 0.811 |

Varying the stains made it worse on both sets the first model had also read, so the check's settings are back to the
first recipe. PatchCamelyon is Camelyon16: lymph node slides from two of these five hospitals, another year, labelled
by the same rule. Its nuclei and texture are at the same scale as the training tiles, so magnification does not explain
the failure; what does has not been established. The figures are in
[`results/lymph-second-attempt.json`](results/lymph-second-attempt.json).

## What it would take

- Training tiles from more laboratories and years, and a test set nothing has read: hospital 2 and PatchCamelyon's
  test tiles have now both been read. PatchCamelyon's training slides are one source not yet used.

Either way a tile answer says nothing about the rest of the node: a small deposit elsewhere is easily missed.

## Wrong pictures

Its texture gate refused 99% or more of 300 each of cervical smear, breast ultrasound and brain MRI pictures, and 4.8%
of real test tiles and 6.4% at hospital 2.

## Reproduce

```sh
pip install -e ".[data,train]"
python -m earlylight_ml.fetch --data data/raw camelyon17 camelyon17-hospital1 camelyon17-hospital2
python -m earlylight_ml.prepare lymph --data data/raw --out data/work
python -m earlylight_ml.shortcut lymph --work data/work
python -m earlylight_ml.train lymph --work data/work --out runs
python -m earlylight_ml.gate lymph --work data/work --out runs --data data/raw --wrong lbc-cervix bus-bra brisc
python -m earlylight_ml.elsewhere camelyon17-hospital1 --model runs/lymph --data data/raw
python -m earlylight_ml.calibrate --model runs/lymph --data data/raw --out docs/results/lymph-site-calibration.json
python -m earlylight_ml.confidence lymph --work data/work --model runs/lymph --out results
```

For the second attempt, set `"augment": {"stain": 0.3, "tint": 0.4}` for `lymph` in `tasks.json`, train again, and read
PatchCamelyon's test tiles with the new model:

```sh
python -m earlylight_ml.fetch --data data/raw pcam
python -c "from pathlib import Path; from earlylight_ml.calibrate import measure, read; \
  from earlylight_ml.predict import Model; m = Model.load(Path('runs/lymph')); \
  scores, labels, _ = read(m, Path('data/raw'), 'pcam'); \
  print(measure(scores, labels, m.meta['temperature'], m.meta['thresholds'], m.meta['classes']))"
```
