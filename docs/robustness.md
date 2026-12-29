# What damaged pictures do

Every published figure is measured on pictures as their publishers released them. Uploads are not always that good.
Here each released check reads damaged copies of its test and outside pictures, through the same code as the app,
refusals included.

![Share of cancers called harmless by each check under each kind of damage](figures/robustness.svg)

## What it shows

**Heavy damage is mostly refused.** At JPEG quality 10, 2 pixels of blur or added grain, most or all pictures get no
answer. That is the safe way to fail. The breast check also refuses a 1 pixel blur, since [the fix below](#blur-fixed-for-the-breast-check).

**Mild damage is the danger, because it is answered.**

| Check, where | Damage | Cancers called benign | Undamaged | Refused |
|---|---|---:|---:|---:|
| Breast, unseen hospital | JPEG, quality 30 | 12% | 7% | 2% |
| Breast, unseen patients | JPEG, quality 30 | 10% | 4% | 13% |
| Skin, unseen patients | JPEG, quality 30 | 5% | 2% | 9% |
| Colon, second collection | JPEG, quality 30 | 6% | 2% | 32% |

## Blur: fixed for the breast check

The first run of this measurement found that a 1 pixel blur took the breast check's cancers called benign at the unseen
hospital **from 7% to 20%**, with only 8% of those pictures refused. The check now measures how crisp a picture is and
refuses one softer than 99% of its validation pictures
([#160](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/160)):

| Breast check | Unseen patients | Unseen hospital |
|---|---:|---:|
| Blurred pictures (1 px) refused | 100% | 100% |
| Untouched pictures refused | 0.3% | 0.4% |
| Cancers called benign, untouched | 4% | 7% |

The limit comes from validation pictures only, but the guard was added after seeing what blur did to the test pictures.
JPEG damage is not caught.

## The rest of the picture

**Refusing has a price.** Grain that a person would read through stops every check, and a brightly scanned tissue slide
is usually turned away.

**Some undamaged pictures are refused too:** 18% of the skin photographs from the other camera and of the colon tiles
from the second collection. So their "undamaged" figures here differ from the model cards', which read every picture.

## What to do about it

- Upload the file the machine or camera made. A copy that went through a messaging app is compressed.
- A "benign" on a soft or blocky picture is worth less than one on a sharp original.

## How it was measured

Damage is applied to the picture at the size the model reads: the harsh case, since shrinking a larger original to that
size softens the same blur or compression. One kind of damage at a time, all synthetic. At most 600 pictures from each
side, the same ones for every kind. Figures with 95% intervals, AUC and the share answered "not sure" are in
[`results/robustness`](results/robustness). Nothing was tuned from them.

```sh
python -m earlylight_ml.robustness breast --work data/work --model artifacts/breast --out docs/results/robustness
python -m earlylight_ml.figures --results docs/results --out docs/figures
```
