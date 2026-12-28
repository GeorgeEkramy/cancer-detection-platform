# Model card: mammogram (not released)

> **Not released and not in the app.** It is too unsure to be useful: it gives no answer for half of its own test
> pictures and for almost all pictures from elsewhere. What it would take is in
> [#133](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/133).

## What was built

Given one mammogram: the probability of cancer, an answer (`benign`, meaning no cancer, `malignant` or `unsure`) and a
heat map.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
ONNX file. Grey pictures at 320 × 320. Temperature scaling and split conformal prediction with one threshold per class,
both fitted on the validation pictures.

It learnt from [CDD-CESM](https://doi.org/10.7937/29kw-ae92) (Cairo, CC BY 4.0), the low-energy pictures, which are
what ordinary mammograms are: 1,003 pictures from 326 patients, 715 to learn, 143 to validate, 145 to test, each
patient on one side only.

## Results

| | Its own test pictures | A second collection |
|---|---:|---:|
| Pictures (with cancer) | 145 (48) | 744 (125) |
| AUC | 0.914 | 0.780 |
| Answered "not sure" | 52% | **98.5%** |
| Accuracy when it does answer | 94.3% | 11 pictures, all right |
| Cancers called benign | 4.2% | 0%, because it hardly answers |

The second collection is [Mammogram Mastery](https://doi.org/10.17632/fvjhtskg93.1) (Iraq, CC BY 4.0), cancer or not.
The model was not changed after seeing it. The texture check that would refuse unfamiliar pictures was not fitted, so
nothing was refused here.

## Why

Likely too few pictures: the model learnt from 715, and a mammogram's signs are small against the whole picture once it
is resized. Neither was tested on its own.

## Reproduce

```sh
python -m earlylight_ml.fetch --data data/raw cdd-cesm cdd-cesm-notes mammogram-mastery
python -m earlylight_ml.prepare mammogram --data data/raw --out data/work
python -m earlylight_ml.train mammogram --work data/work --out runs
python -m earlylight_ml.elsewhere mammogram-mastery --model runs/mammogram --data data/raw
```
