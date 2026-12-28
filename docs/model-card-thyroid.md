# Model card: thyroid ultrasound (not released)

> **Not released and not in the app.** It does well on pictures like the ones it learnt from and badly on pictures from
> elsewhere, where it calls more than a third of the cancers it answers benign. What it would take is in
> [#131](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/131).

## What was built

Given one B-mode picture of a thyroid nodule: the probability that it is malignant, an answer (`benign`, `malignant` or
`unsure`) and a heat map.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
50 MB ONNX file. Grey pictures at 320 × 320. The nodule's box also guides the training. Measuring crosses and text on
the pictures are painted over before the model sees them. Temperature scaling and split conformal prediction with one
threshold per class, both fitted on the validation pictures.

It learnt from TN5000 (Zhang et al., Scientific Data, 2025), CC BY 4.0: 5,000 pictures from one hospital in China,
every nodule biopsied, seven in ten malignant. The publisher's split is used: 3,570 to learn, 715 to validate, 715 to
test. It gives no patient numbers, so one patient may have pictures on both sides.

## Results

| | Its publisher's test pictures | A second collection |
|---|---:|---:|
| Pictures (malignant) | 715 (511) | 387 (222) |
| Answered at all (the rest look unlike its training pictures) | 100% | 57% |
| AUC, of those answered | 0.958 | 0.755 |
| Answered "not sure" | 23% | 35% |
| Accuracy when it does answer | 95.6% | 57.3% |
| Cancers called benign | 3.9% | **38.4%** |

The second collection is [Mendeley dp7zp2pb2v](https://doi.org/10.17632/dp7zp2pb2v.1), CC BY 4.0: benign nodules and
papillary carcinomas, with needle cytology, as its record describes. The model was not changed after seeing it.

## Why it fails there

The second set is whole screen captures, with the scanner's menus around the scan, so a nodule is smaller when the
picture is resized. Cutting each picture to its scan area first, tried once and not kept in the code, let it answer 86%
of them (with the kind-of-picture rule below also applied), but AUC stayed 0.77 and it still called 21% of the cancers
benign. So the framing explains most of the refusals, not the errors. What does (machine, hospital, size of nodule, one
type of carcinoma) was not separated.

## Breast ultrasound

Its own texture check turns away brain and colon pictures (300 of 300 each) but not breast ultrasound: it answered 22%
to 94% of three breast collections. If the check reads only pictures the
[kind-of-picture model](model-card-kinds.md) is at least 80% sure are thyroid, that falls to 0%, 1% and 15%, at the
cost of 4% of its own; the rule would ship with the check.

## Reproduce

```sh
python -m earlylight_ml.fetch --data data/raw tn5000 thyroid-ptc-us brisc kather-2016
python -m earlylight_ml.prepare thyroid --data data/raw --out data/work
python -m earlylight_ml.train thyroid --work data/work --out runs
python -m earlylight_ml.gate thyroid --work data/work --out runs --data data/raw --wrong brisc kather-2016
python -m earlylight_ml.elsewhere thyroid-ptc-us --model runs/thyroid --data data/raw
```
