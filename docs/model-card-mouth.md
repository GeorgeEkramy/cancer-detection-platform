# Model card: mouth tissue slide (not released)

> **Not released and not in the app.** On Brazilian patients it had never seen it answered "not sure" to **66%** of
> slides, over the 50% limit set before training. On slides from Egypt it never answered "no carcinoma" at all. The
> bar and the result are in [#191](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/191).

## What was built

Given one stained (H&E) field of mouth tissue: `no_carcinoma`, `carcinoma` or `unsure`, with a probability and a heat
map. `no_carcinoma` is not "healthy": leukoplakia with dysplasia, a warning sign, counts as no carcinoma here.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
ONNX file, at 320 pixels. Temperature scaling and split conformal prediction with one threshold per class, both fitted
on the validation patients.

## Data

| Part | Set | Pictures (with carcinoma) |
|---|---|---:|
| Training | [NDB-UFES](https://doi.org/10.17632/bbmmm4wgr8.4), Brazil, numbered patients | 168 (63) |
| Training only | [Rahman et al.](https://data.mendeley.com/datasets/ftmp4cvtmb/2), no patient numbers | 1,192 (918) |
| Validation: epochs and thresholds | NDB-UFES, other patients | 34 (14) |
| Test | NDB-UFES, 10 patients not used above | 35 (14) |
| Outside test | [SinaiU-OMP](https://doi.org/10.17632/y9cjhmf8rz.1), Egypt, normal and carcinoma | 171 (100) |

All three are CC BY 4.0. No patient is in two parts, and no picture is shared between training and a test.

## Results

| | Unseen patients, Brazil | Egypt | Limit set before training |
|---|---:|---:|---|
| AUC | 0.986 (0.941–1.000) | **0.427 (0.332–0.517)** | Egypt: 0.10 above colour alone (0.73) |
| Carcinomas called harmless | 0.0% (0.0–21.5) | 0.0% (0.0–3.7) | 5% or less |
| Harmless called carcinoma | 4.8% (0.8–22.7) | 83.1% (72.7–90.1) | |
| Answered "not sure" | **65.7% (49.2–79.2)** | 17.0% (12.1–23.3) | 50% or less |
| Accuracy when it does answer | 91.7% (64.6–98.5) | 58.5% (50.2–66.2) | |
| Calibration error (lower is better) | 0.204 | 0.223 | |

In brackets: 95% intervals. The Brazilian test is 35 pictures from 10 patients, so its figures say very little.

**What colour alone does.** A logistic regression on the mean and spread of each colour scores AUC 0.63 on both tests,
so on the Egyptian slides the network does worse than colour.

**What a user would have been told** on the Egyptian slides, through the kind-of-picture model and then this check:

| Filed by the publisher as | "carcinoma" | "not sure" | "no carcinoma" |
|---|---:|---:|---:|
| Carcinoma (100) | 83 | 17 | 0 |
| Normal (71) | 59 | 12 | 0 |
| Benign tumour (129) | 88 | 41 | 0 |

The 0% of carcinomas missed there means nothing: the model did not say "no carcinoma" about any slide.

## The Egyptian "normal" folder is mostly not mouth lining

SinaiU-OMP describes its 71 `Class_0 Normal` pictures as normal oral mucosa. Looking at all of them after the result:
most appear to show gland, bone, tooth-supporting or liver-like tissue, many with letters and arrows drawn on them as
in a teaching atlas, and only a handful show the surface lining of a mouth. This was read by the maintainer, **not by
a pathologist**.

So "normal against carcinoma" in that set does not ask what this check was built to answer, and a model trained only
on lining and its disorders has no reason to get the rest right. The bar was set from the folder names without opening
the pictures first. That was a mistake, and the [validation plan](validation-plan.md) now asks for it to be done first.

The result is not re-scored on a hand-picked part of the folder, and the bar is not moved. The check misses it on the
Brazilian patients whatever is made of the Egyptian slides.

## A fault in the older set

In the Rahman set, **16 pictures are filed both as normal and as carcinoma**: 14 of the pairs are the same file byte
for byte, the other 2 all but identical. Both copies are left out.

## What it would take

- More patient-numbered slides of normal mouth lining and of carcinoma, from more than one laboratory. NDB-UFES has
  no normal tissue, and its 237 pictures come from 69 patients.
- An outside set whose "normal" is mouth lining, checked by eye before the bar is written.

## Reproduce

```sh
pip install -e ".[data,train]"
python -m earlylight_ml.fetch --data data/raw ndb-ufes oral-histology sinaiu-omp
python -m earlylight_ml.prepare mouth --data data/raw --out data/work
python -m earlylight_ml.shortcut mouth --work data/work
python -m earlylight_ml.train mouth --work data/work --out runs
python -m earlylight_ml.confidence mouth --work data/work --model runs/mouth --out results
```

The figures are in [`results/mouth.json`](results/mouth.json). The table of what a user would be told adds
`--data data/raw --dataset sinaiu-omp --kinds <folder of the released kind-of-picture model>` to the last command.
