# Model card: mouth tissue slide (not released)

> **Not released and not in the app.** Trained again on 150 more patients, it misses few carcinomas on unseen patients
> of the Indian collection it mostly learnt from (1.3%), but calls **65%** of unseen Brazilian carcinomas and **61%** of
> another laboratory's "no carcinoma". The limits, fixed before training, are in
> [#193](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/193).

## What was built

Given one stained (H&E) field of mouth tissue: `no_carcinoma`, `carcinoma` or `unsure`, with a probability and a heat
map. `no_carcinoma` is not "healthy": submucous fibrosis and leukoplakia, both warning signs, count as no carcinoma.

Three EfficientNet-B0 encoders (ImageNet weights to start), trained from different random seeds and averaged into one
ONNX file, in colour at 320 pixels, with pictures turned, tinted and softened at random while learning. Temperature
scaling and split conformal prediction with one threshold per class, both fitted on the validation patients.

## Data

| Set | Where | Learnt | Validated | Tested | Licence |
|---|---|---:|---:|---:|---|
| [ORCHID](https://zenodo.org/records/12636426), numbered patients | India | 1,986 (107 patients) | 394 (21) | 399 (22 patients) | CC BY 4.0 |
| [NDB-UFES](https://doi.org/10.17632/bbmmm4wgr8.4), numbered patients | Brazil | 168 (49 patients) | 37 (10) | 32 (10 patients) | CC BY 4.0 |
| [Rahman et al.](https://data.mendeley.com/datasets/ftmp4cvtmb/2), no patient numbers | Not stated | | | 1,192, outside | CC BY 4.0 |
| [SinaiU-OMP](https://doi.org/10.17632/y9cjhmf8rz.1), carcinomas only, for misses | Egypt | | | 100, outside | CC BY 4.0 |

Split by patient (ORCHID's own folders share patients, so they are not used as the split), and no picture of an outside
set has a near copy in training or validation. At most 45 normal and 16 other fields of an ORCHID patient are used.

## Results

| Test set | Pictures (with carcinoma) | AUC | Colour alone | Carcinomas called "no carcinoma" | "Not sure" | Right when it answers |
|---|---:|---:|---:|---:|---:|---:|
| Own test | 431 (249) | 0.877 | 0.642 | **6.4%** | 30.9% | 87.6% |
| of which ORCHID | 399 (229) | 0.899 | 0.643 | 1.3% | 31.3% | 91.2% |
| of which NDB-UFES | 32 (20) | 0.542 | 0.646 | **65.0%** | 25.0% | 45.8% |
| Rahman, outside | 1,192 (918) | 0.611 | 0.369 | **60.8%** | 29.2% | 32.5% |
| SinaiU-OMP, outside | 100 (100) | | | **48.0%** | 20.0% | 40.0% |

Bold misses a limit. On the Rahman set it calls only 4.4% of normal fields carcinoma: faced with another
laboratory's slides, it leans to "no carcinoma".

### What the app would answer

The same steps a user's picture goes through, on the original files of the outside sets. The kind-of-picture model has
not learnt mouth slides, so nothing is turned away.

| | "carcinoma" | "not sure" | "no carcinoma" |
|---|---:|---:|---:|
| Rahman, carcinoma (934) | 63 | 310 | 561 |
| Rahman, normal (290) | 17 | 55 | 218 |
| SinaiU-OMP, carcinoma (100) | 32 | 20 | 48 |
| SinaiU-OMP, filed as normal (71) | 8 | 13 | 50 |
| SinaiU-OMP, benign tumour (129) | 2 | 53 | 74 |

The Rahman rows include the 16 pictures filed under both names (see below).

## Limits for release, fixed before training

| On every test | Result |
|---|---|
| Carcinomas called "no carcinoma": 5% or less | Missed on four of five: own test 6.4%, NDB-UFES 65%, Rahman 61%, SinaiU-OMP 48% |
| "Not sure": 50% or less | Met |
| On the Rahman set, AUC at least 0.10 above what colour alone reaches | Unclear. The colour rule learnt in training scores 0.37 there, below chance (the network: 0.61); turned the other way round it would score 0.63 |
| No patient or picture shared between training and a test | Met |

## Why, and what was not tested

Each encoder's best validation AUC was 0.97 to 0.99, on patients of the same collections. It said nothing about other laboratories: ORCHID
outnumbers NDB-UFES twelve to one in training, and laboratories differ in stain, camera and magnification. Which of
these matters was not tested.

## The first attempt

The first mouth check ([#191](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/191)) learnt from
NDB-UFES and the Rahman set, and was held back because it said "not sure" to 66% of unseen Brazilian slides. It scored
AUC 0.99 on its 35 Brazilian test pictures, far better than this one does there, and 0.43 on the Egyptian slides.

## The Egyptian "normal" folder is mostly not mouth lining

SinaiU-OMP describes its 71 `Class_0 Normal` pictures as normal oral mucosa. Looking at all of them after the first
result: most appear to show gland, bone, tooth-supporting or liver-like tissue, many with letters and arrows drawn on
them as in a teaching atlas, and only a handful show the surface lining of a mouth. This was read by the maintainer,
**not by a pathologist**. This attempt therefore uses that set only for missed carcinomas, and the
[validation plan](validation-plan.md) asks for pictures to be looked at before a limit is written on them.

## A fault in the older set

In the Rahman set, **16 pictures are filed both as normal and as carcinoma**: 14 of the pairs are the same file byte
for byte, the other 2 all but identical. Both copies are left out of the results.

## What it would take

- Patient-numbered slides of normal lining and carcinoma from several laboratories in training, so that no single one
  decides what a carcinoma looks like.
- A pathologist to label a few hundred fields from the hospital it is meant for.

## Reproduce

```sh
pip install -e ".[data,train]"
python -m earlylight_ml.fetch --data data/raw orchid ndb-ufes oral-histology sinaiu-omp
python -m earlylight_ml.prepare mouth --data data/raw --out data/work
python -m earlylight_ml.train mouth --work data/work --out runs
python -m earlylight_ml.confidence mouth --work data/work --model runs/mouth --out docs/results
python -m earlylight_ml.shortcut mouth --work data/work
```

The figures are in [`docs/results/mouth.json`](results/mouth.json).
