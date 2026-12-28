# "Not sure" and refusals

A wrong answer that is believed is the main risk. Three mechanisms make the app hold back instead.

**On this page:** [1. Not sure (split conformal prediction)](Not-sure-and-refusals.md#1-not-sure-split-conformal-prediction) · [2. The kind of picture](Not-sure-and-refusals.md#2-the-kind-of-picture) · [3. The check's own gate](Not-sure-and-refusals.md#3-the-checks-own-gate) · [What still gets through](Not-sure-and-refusals.md#what-still-gets-through)

## 1. Not sure (split conformal prediction)

After [temperature scaling](https://proceedings.mlr.press/v70/guo17a.html) on validation patients, each class gets its
own threshold, the value that 95% of that class's validation cases pass
([split conformal prediction, class by class](https://doi.org/10.1080/01621459.2017.1395341)).

```mermaid
flowchart LR
  p["calibrated chances"] --> set["set of classes that<br/>pass their own threshold"]
  set --> one{"exactly one,<br/>and the likeliest?"}
  one -->|yes| say["name it"]
  one -->|no, none or several| unsure["not sure"]
```

On cases **like the validation cases**, the true class is left out of the set about 5% of the time. On a new hospital
that promise does not hold, which is why every released model is also measured somewhere else.

## 2. The kind of picture

A [small model](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/model-card-kinds.md) names
the kind of picture (breast ultrasound, brain MRI, mammogram, stained slide, skin photograph, …) before any check reads
it, so a brain scan sent to the breast check is turned away and the right check offered.

## 3. The check's own gate

Each check compares the picture's texture with its training pictures' (principal components plus what they leave
over). The limit refuses at most about 1% of real validation pictures, moved halfway to the nearest other kind when
the others sit far away.

## What still gets through

Refusal is not perfect. A thyroid ultrasound, for example, still reaches the breast check about one time in three.
Each model card lists what its check refused and what it did not; choose the check that matches the picture.

---

Next: [Data and splits](Data-and-splits.md)
