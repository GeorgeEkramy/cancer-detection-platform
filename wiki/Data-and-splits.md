# Data and splits

**On this page:** [Licences](Data-and-splits.md#licences) · [No patient on two sides](Data-and-splits.md#no-patient-on-two-sides) · [What we found in public data](Data-and-splits.md#what-we-found-in-public-data) · [When the duplicate check is wrong](Data-and-splits.md#when-the-duplicate-check-is-wrong) · [Where each released check's pictures went](Data-and-splits.md#where-each-released-checks-pictures-went) · [How the labels were made](Data-and-splits.md#how-the-labels-were-made)

## Licences

Only data its original publisher releases as CC0, CC BY or NIH open access. A copy's label proves nothing, so the
downloader asks the host and stops if it differs from the publisher's statement. Every set is listed with its source,
role and citation in
[`datasets.json`](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/ml/earlylight_ml/datasets.json),
and in the [README](https://github.com/GeorgeEkramy/cancer-detection-platform#data).

## No patient on two sides

```mermaid
flowchart LR
  all["all pictures"] --> near["group near-copies<br/>(difference hash)"]
  near --> disputed{"copies with<br/>different labels?"}
  disputed -->|yes| drop["set aside"]
  disputed -->|no| groups["group by patient"]
  groups --> train["train ~70%"]
  groups --> val["validation ~15%"]
  groups --> test["test ~15%"]
  outside["another hospital or collection"] --> ext["outside test<br/>never used for any choice"]
  outside -. "copies of it in training?" .-> leaked["removed from training"]
```

- A patient's pictures are all on one side. Where a publisher gives no patient numbers, near-copies still stay
  together, and the model card says so.
- **Thresholds and the best epoch are chosen on validation**, never on test or outside.
- The outside set is measured once and reported even when it is worse.

## What we found in public data

- BUSI's 780 pictures are only 623 distinct ones.
- Two brain sets offered as independent tests are largely the training set again (47% of one byte for byte).
- Some near-identical pictures carry both a benign and a malignant label.

## When the duplicate check is wrong

For tissue tiles, bare fat or glass looks the same from any patient, and matching pictures merged 18 patients into
one. Tile tasks therefore group by patient only. With very few patients of very unequal size, the validation and test
patients are named in the task file, chosen by label counts before any training.

## Where each released check's pictures went

```mermaid
flowchart LR
  subgraph breast["Breast ultrasound"]
    b1["BUS-BRA 1,875 + BUSI 780"] --> b2["train 1,891"] & b3["validation 359"] & b4["test 360<br/>(with a lesion)"]
    b1 -.-> b5["8 set aside:<br/>copies with two labels"]
    b6["BUS-UCLM 683"] --> b7["outside test 264<br/>(with a lesion)"]
    b8["BrEaST (Poland) 256"] --> b9["second outside test 252<br/>(with a lesion)"]
  end
```

```mermaid
flowchart LR
  subgraph brain["Brain MRI (version 2)"]
    m1["BRISC 2025: 5,966"] --> m2["train 4,240"] & m3["validation 864"] & m4["test 862"]
    g1["ReMIND (Boston): 378"] --> g2["train 311"] & g3["validation 40"] & g4["test 27"]
    s1["Seoul (Zenodo): 795"] --> s2["train 551"] & s3["validation 109"] & s4["test 135"]
    m6["PMRAM, copies of BRISC removed"] --> m7["outside test 938"]
  end
```

```mermaid
flowchart LR
  subgraph skin["Skin photograph"]
    s1["PAD-UFES-20: 2,298<br/>1,373 patients"] --> s2["train 1,630"] & s3["validation 327"] & s4["test 327"]
    s1 -.-> s5["14 set aside:<br/>copies with two labels"]
    s6["ISIC 2024 permissive"] --> s7["outside test 1,794"]
  end
```

```mermaid
flowchart LR
  subgraph colon["Colon tissue, by slide"]
    c1["Kather 2016"] --> c2["train 2,674<br/>7 slides"] & c3["validation 571<br/>1 slide"] & c4["test 876<br/>2 slides"]
    c6["CRC-VAL-HE-7K,<br/>every third tile"] --> c7["second test 2,111<br/>50 patients"]
  end
```

## How the labels were made

Only two of the sets say that biopsy stands behind their cancers. What each publisher states is in the
[reference standard](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/reference-standard.md).

---

Next: [Shortcut learning](Shortcut-learning.md)
