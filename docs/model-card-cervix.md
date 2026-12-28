# Model card: cervical smear (not released)

> **Not released and not in the app.** On its own test pictures it is perfect. On pictures from another laboratory it
> calls **95% of abnormal fields normal**. What it would take is in
> [#141](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/141).

## What was built

Given one field of a liquid-based Pap smear: `normal`, `abnormal` or `unsure`, with a probability and a heat map.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
ONNX file. Colour pictures at 320 × 320. Temperature scaling and split conformal prediction with one threshold per
class, both fitted on the validation pictures. A texture check refuses pictures unlike the training ones.

It learnt from the [Mendeley liquid-based cytology set](https://doi.org/10.17632/zddtpgzv63.4) (CC BY 4.0): 962
fields from 61 slides, each slide on one side only.

## Results

| | Its own test pictures | Another laboratory |
|---|---:|---:|
| Fields (abnormal) | 141 (52) | 425 (402) |
| Answered at all | all | 92% |
| AUC | 1.000 | 0.625 |
| Answered "not sure" | 0% | 5% |
| Accuracy when it does answer | 100% | 5% |
| Abnormal fields called normal | 0% | **95%** |

The other laboratory's fields are [APCData](https://doi.org/10.17632/ytd568rh3p.1) (Uruguay, CC BY 4.0), graded cell by
cell: a field counts as abnormal when any of its cells is. Only 23 of them have no abnormal cell, so false alarms are
poorly measured there. The model was not changed after seeing it.

## Why

**The training set can be solved without looking at a cell.** A logistic regression that sees only the mean and spread
of each colour, fitted on the training pictures, also scores **AUC 1.000** on the test pictures
(`earlylight_ml.shortcut`). In this set the classes differ in how the pictures look as a whole, so a network has no
need to learn anything else, and nothing learnt that way holds in another laboratory.

Splitting by slide could not catch this: the difference lies between the classes, not between slides. More training,
augmentation or a larger network would not be expected to fix it.

## Reproduce

```sh
python -m earlylight_ml.fetch --data data/raw lbc-cervix apcdata-cervix
python -m earlylight_ml.prepare cervix --data data/raw --out data/work
python -m earlylight_ml.shortcut cervix --work data/work
python -m earlylight_ml.train cervix --work data/work --out runs
python -m earlylight_ml.gate cervix --work data/work --out runs --data data/raw --wrong kather-2016 bus-bra brisc
python -m earlylight_ml.elsewhere apcdata-cervix --model runs/cervix --data data/raw
```
