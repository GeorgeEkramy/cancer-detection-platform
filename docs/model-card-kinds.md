# Model card: kind of picture

> **It learnt most kinds from one collection each.** Such a model can learn a collection's machine as much as the
> organ in front of it. The rules below are built around that.

## What it does

Before a check reads a picture, this model says what kind of picture it is: breast, thyroid or liver ultrasound, brain
MRI, mammogram, colon slide, cervix smear, mouth slide, skin photograph, dermoscope picture or chest CT. It gives no
medical answer.

It exists because each check's own refusal was not enough. In release `models-3` the brain MRI check answered most
mammograms (82% to 98%, by sample) and nearly every liver ultrasound, and the breast ultrasound check answered every
thyroid ultrasound
([#117](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/117)). Those lie close to what the checks saw
in training.

Dermoscope pictures were added for the same reason
([#169](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/169)): in release `models-4` the phone-photo
skin check read more than half of them and called 36 of 722 cancers in them benign.

**The rule:**

1. A check reads a picture only if the chances of the check's **group** add up to at least 20%. The groups are
   ultrasound, brain MRI, mammogram, stained slide, skin photograph, dermoscope picture and chest CT.
2. The breast check also refuses a picture it finds more than 99% likely to be thyroid, or liver.
3. A refused picture is offered to the check it most looks like, when that check is installed.

This model only ever adds refusals: each check's own refusal still applies after it.

## Model

The features of MobileNetV3-Small (ImageNet weights, not fine-tuned), averaged over the picture, and one linear layer
fitted by logistic regression. One 3.7 MB ONNX file, about 15 ms on a CPU. Pictures are letterboxed to 224 × 224.
Each training picture is used with two mirrored, cropped and relit copies.

## Data

| Kind | Learnt from | Also scored on, never learnt from |
|---|---|---|
| Breast ultrasound | BUS-BRA, BUSI | BUS-UCLM, Rodrigues |
| Thyroid ultrasound | TN5000 | Mendeley dp7zp2pb2v (added later) |
| Liver ultrasound | Zenodo 7272660 | Byra fatty liver, Warsaw (added later) |
| Brain MRI | BRISC 2025 | PMRAM |
| Mammogram | CDD-CESM | Mammogram Mastery, Iraq (added later) |
| Colon slide | Kather 2016 | CRC-VAL-HE-7K |
| Cervix smear | Mendeley zddtpgzv63 | none |
| Mouth slide | Mendeley ftmp4cvtmb | none |
| Skin photograph | PAD-UFES-20 | ISIC 2024 permissive |
| Dermoscope picture | ISIC Archive, New York and unnamed contributors | ISIC Archive: Buenos Aires, Sydney, Brisbane, Athens |
| Chest CT | IQ-OTH/NCCD | none |

All CC BY 4.0 or CC0. Up to 400 pictures a collection.
"Held out" below means pictures of a learnt-from collection that were not used to learn: its publisher's test set where
there is one, else the last fifth by file name. Patients are not guaranteed to be on one side.

## How well the groups are told apart

Share of pictures whose most likely kind is in the right group.

| Pictures | Collection | Pictures scored | Right group |
|---|---|---:|---:|
| Breast ultrasound | held out | 531 | 100% |
| Breast ultrasound | BUS-UCLM (never seen) | 400 | 99.5% |
| Breast ultrasound | Rodrigues (never seen) | 250 | 93.6% |
| Brain MRI | PMRAM (never seen) | 400 | 100% |
| Colon slide | CRC-VAL-HE-7K (never seen) | 400 | 98.8% |
| Skin photograph | ISIC crops (never seen) | 400 | 74.5% |
| Dermoscope picture | ISIC, unseen hospitals | 400 | 91.5% |
| Every other kind | held out | 147 to 400 | 98.5% to 100% |

Single kinds are told apart much less well on new collections: only 59% of BUS-UCLM is named breast rather than
thyroid or liver, and 73% of CRC-VAL-HE-7K colon rather than another slide. That is why the rule works on groups.

## Together with the checks

What matters in use: the share of each collection that a check **answers**, without this model and with it, as the app
reads a picture (a refused breast screen capture gets its stricter second look).

Sixty pictures a collection, given to each released check as they are. Where the model changes a figure, it reads
`alone → with`. Bold marks a check reading its own kind, or a change.

| Pictures | Breast check | Brain check | Skin check | Colon check |
|---|---:|---:|---:|---:|
| Breast ultrasound, held out | **98–100%** | 0% | 0% | 0% |
| Breast ultrasound, BUS-UCLM | **100%** | **2% → 0%** | 0% | 0% |
| Breast ultrasound, Rodrigues | **0%** | 0% | 0% | 0% |
| Thyroid ultrasound | **100% → 33%** | **7% → 0%** | 0% | 0% |
| Liver ultrasound | **3% → 0%** | **100% → 0%** | 0% | 0% |
| Brain MRI, held out | 0% | **100%** | 0% | 0% |
| Brain MRI, PMRAM | 0% | **90%** | 0% | 0% |
| Mammogram | 0% | **82% → 0%** | 0% | 0% |
| Colon slide, Kather 2016 | 0% | 0% | 0% | **82%** |
| Colon slide, CRC-VAL-HE-7K | 0% | 0% | 0% | **28%** |
| Cervix smear | 0% | 0% | **7% → 0%** | 0% |
| Mouth slide | 0% | 0% | **3% → 0%** | 0% |
| Skin photograph, held out | 0% | 0% | **100%** | 0% |
| Skin photograph, ISIC crops | 0% | 0% | **80% → 75%** | 0% |
| Dermoscope picture, held out | 0% | 0% | **80% → 0%** | 0% |
| Dermoscope picture, unseen hospitals | **2% → 0%** | **3% → 0%** | **50% → 3%** | 0% |
| Chest CT | 0% | 0% | 0% | 0% |

The one loss on a check's own kind is 5 points of the ISIC crops. They come from a 3D body scanner, on which the skin
check is unreliable anyway: it calls 27% of cancers benign there. The low shares for Rodrigues and the colon tiles are
those checks' own refusals. Strays it stopped: every mammogram and liver ultrasound the brain check used to answer, two
in three of the thyroid ultrasounds that reached the breast check, and nearly every dermoscope picture that reached the
skin check.

## Collections from elsewhere

The strays above come from the collections the model learnt them from. These come from other places and were never
learnt from, 200 pictures each.

| Pictures | Right group | Breast check | Brain check |
|---|---:|---:|---:|
| Thyroid ultrasound, Mendeley dp7zp2pb2v | 99.5% | **20% → 28%** | **63% → 0%** |
| Liver ultrasound, Warsaw | 96.5% | 0% | **100% → 0%** |
| Mammogram, Iraq (Mammogram Mastery) | 88.5% | 0% | **72% → 0%** |

The Mendeley thyroid pictures are captures of whole screens, so the breast check's second look applies: with this
model and no second look it answers 12% of them. Until #221 the second look was no stricter than the first, and let
42% of all 387 in ([#221](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/221)).

## Limits

- **Some dermoscope pictures still get through:** of all 1,192 from unseen hospitals, the phone-photo skin check still
  reads 7%.
- **Thyroid ultrasound still reaches the breast check**: about one time in three from TN5000, the collection the model
  learnt from, and more than one in four of the other collection's whole screens (28% of 387). Another machine may
  give more.
- The groups, the 20% and the 99% were chosen after looking at the scores above, so those are a little optimistic.
- Only the kinds listed are known. A photograph of a page, a chest X-ray or a holiday picture still depends on the
  check's own refusal.
- The breast check's own refusal turns away every picture of the Rodrigues collection, whose pictures are about
  95 × 75 pixels, with or without this model.

## Reproduce

```sh
python -m earlylight_ml.kind --data data/raw --work data/work --out runs/kind --models artifacts
```

The collections and rules are listed in [`ml/earlylight_ml/kinds.json`](../ml/earlylight_ml/kinds.json).

The table of collections from elsewhere, with the released model left as it is (`python -m earlylight_ml.fetch
--data data/raw thyroid-ptc-us liver-byra mammogram-mastery` first):

```sh
python -m earlylight_ml.kind --data data/raw --work data/work --out artifacts/kind --models artifacts \
  --only thyroid-ptc-us liver-byra mammogram-mastery --count 200
```
