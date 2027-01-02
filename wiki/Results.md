# Results

Every figure comes from running the released model file again, with 95% intervals. The tables are drawn from
[`docs/results`](https://github.com/GeorgeEkramy/cancer-detection-platform/tree/main/docs/results); the model cards
say where each check fails.

"Elsewhere" is a source the model never saw: a Spanish hospital (breast), a Bangladeshi collection (brain), another kind
of camera (skin), a second tile set from the same research group (colon). The breast check has since met a second one,
in [Poland](Results.md#a-second-country-for-the-breast-check).

**Brain MRI is [withdrawn](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/model-card-brain.md#tested-on-other-hospitals)** (1 January 2027): on scans from
other hospitals the first version gave no answer for most tumours, and a second version tested once on new hospitals
on 2 January 2027 missed its limits too (false alarms away from the tumour, and no pituitary tumour named). Its rows
below come from the public collections and are kept for the record; the figures no longer show it.

**On this page:** [How well it ranks (AUC)](Results.md#how-well-it-ranks-auc) · [The error that matters: cancer called harmless](Results.md#the-error-that-matters-cancer-called-harmless) · [How often it says "not sure"](Results.md#how-often-it-says-not-sure) · [Right when it does answer](Results.md#right-when-it-does-answer) · [Are the probabilities honest](Results.md#are-the-probabilities-honest) · [Read with care](Results.md#read-with-care) · [Damaged pictures](Results.md#damaged-pictures) · [Against larger models](Results.md#against-larger-models) · [A second country](Results.md#a-second-country-for-the-breast-check)

## How well it ranks (AUC)

![AUC with 95% intervals](https://raw.githubusercontent.com/GeorgeEkramy/cancer-detection-platform/main/docs/figures/auc.svg)

| Check | Unseen patients | Elsewhere |
|---|---|---|
| Breast ultrasound | 0.926 (0.889–0.957) | 0.909 (0.839–0.957) |
| Brain MRI (withdrawn) | 1.000 (0.999–1.000) | 0.995 (0.991–0.998) |
| Skin photograph | 0.980 (0.963–0.992) | 0.748 (0.718–0.778) |
| Colon tissue | 0.998 (0.995–1.000) | 0.983 (0.974–0.990) |

![ROC curves](https://raw.githubusercontent.com/GeorgeEkramy/cancer-detection-platform/main/docs/figures/roc.svg)

## The error that matters: cancer called harmless

![Cancers called harmless](https://raw.githubusercontent.com/GeorgeEkramy/cancer-detection-platform/main/docs/figures/missed.svg)

| Check | Unseen patients | Elsewhere |
|---|---|---|
| Breast ultrasound | 4.3% (1.8–9.6) | 6.7% (3.1–13.8) |
| Brain MRI (withdrawn) | 0.5% (0.2–1.3) | 1.8% (1.0–3.3) |
| Skin photograph | 2.7% (1.3–5.5) | 26.9% (22.1–32.2) |
| Colon tissue | 0.0% (0.0–2.7) | 1.7% (0.8–3.5) |

## How often it says "not sure"

| Check | Unseen patients | Elsewhere |
|---|---|---|
| Breast ultrasound | 25.6% (21.3–30.3) | 29.9% (24.7–35.7) |
| Brain MRI (withdrawn) | 3.9% (2.9–5.3) | 7.2% (5.8–9.1) |
| Skin photograph | 41.3% (36.1–46.7) | 48.1% (45.8–50.4) |
| Colon tissue | 18.4% (16.0–21.1) | 16.9% (15.3–18.5) |

## Right when it does answer

| Check | Unseen patients | Elsewhere |
|---|---|---|
| Breast ultrasound | 90.3% (86.2–93.3) | 90.3% (85.1–93.8) |
| Brain MRI (withdrawn) | 99.3% (98.5–99.7) | 97.5% (96.2–98.3) |
| Skin photograph | 91.7% (86.9–94.8) | 86.4% (84.0–88.4) |
| Colon tissue | 92.9% (90.7–94.5) | 97.4% (96.6–98.1) |

## Are the probabilities honest

![Calibration](https://raw.githubusercontent.com/GeorgeEkramy/cancer-detection-platform/main/docs/figures/calibration.svg)

On the diagonal, "70% likely" happens 70% of the time. Dot size shows how many cases a point rests on. The middle of the
colon chart rests on a few dozen tiles of two slides, none of them tumour. The skin model is over-confident on the other
camera.

## Read with care

- **Brain (withdrawn):** near-perfect on its own collections because the public data is easy to tell apart, and BRISC
  numbers no patients; on new hospitals it failed its limits twice
  ([why](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/model-card-brain.md#why-the-scores-flatter-it)).
- **Skin:** for close-up phone photographs only. On another camera it is barely ahead of
  [colour alone](Shortcut-learning.md).
- **Colon:** seven training slides from one archive; no other laboratory has tested it.
- **Intervals** say how much the figure depends on which similar cases were picked. They say nothing about a different
  scanner, hospital or population. Where a set numbers no patients they are likely too narrow.

## Damaged pictures

![Share of cancers called harmless under each kind of damage](https://raw.githubusercontent.com/GeorgeEkramy/cancer-detection-platform/main/docs/figures/robustness.svg)

Heavy damage is mostly refused, and since a slight blur tripled the breast check's misses it refuses that too. Other
mild damage is answered, and that is where misses rise:
[the figures and what to do](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/robustness.md).

## Against larger models

| AUC, unseen patients / unseen hospital | EfficientNet-B0, fine-tuned (ours) | BiomedCLIP, frozen | DINOv2, frozen |
|---|---|---|---|
| Breast | 0.926 / 0.909 | 0.837 / 0.769 | 0.776 / 0.776 |
| Brain (version 1) | 1.000 / 0.996 | 0.997 / 0.973 | 0.999 / 0.954 |

The larger models were not fine-tuned (the laptop card has 2 GB), so this does not say which is better once both are.

---

## A second country for the breast check

The released model, unchanged, on 252 lesions from Poland. Every diagnosis there rests on a biopsy or more than two
years of follow-up.

| | Spain | Poland |
|---|---|---|
| AUC | 0.909 (0.839–0.957) | 0.867 (0.818–0.908) |
| Cancers called benign | 6.7% (3.1–13.8) | 2.0% (0.6–7.1) |
| Benign called malignant | 6.9% | 24.0% (18.0–31.4) |
| Answered "not sure" | 29.9% | 27.8% |

```mermaid
xychart-beta
    title "Benign lumps called malignant (%)"
    x-axis ["Unseen patients", "Spain", "Poland"]
    y-axis "per cent" 0 --> 30
    bar [8.6, 6.9, 24.0]
```

Few cancers are missed there, and there are many more false alarms: thresholds fitted in one place do not carry over.
Re-fitting them on 120 local cases removes the false alarms only by answering "not sure" to half of the cases, so it is
not offered. [Details in the model card](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/model-card-breast.md#a-second-unseen-country).

Next: [Reproducing](Reproducing.md)
