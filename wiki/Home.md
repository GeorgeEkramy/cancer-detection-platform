# EarlyLight: cancer decision support, explained

Cancer decision support for doctors and patients, built in the open: picture checks that say when they are unsure, a
patient file that stays on the doctor's device, and results that state where each model fails.

> **Not a medical device.** No regulator has approved it and no clinic has studied it. It supports a clinician's
> judgement; it never tells anyone they do not have cancer.

[Live demo](https://earlylight-cancer.vercel.app) · [Code](https://github.com/GeorgeEkramy/cancer-detection-platform) ·
[Model cards](https://github.com/GeorgeEkramy/cancer-detection-platform/tree/main/docs)

**On this page:** [Read this wiki by what you are](Home.md#read-this-wiki-by-what-you-are) · [The whole thing on one page](Home.md#the-whole-thing-on-one-page) · [Status](Home.md#status)

## Read this wiki by what you are

| You are | Start with |
|---|---|
| A clinician | [How a picture is read](How-a-picture-is-read.md), [Not sure and refusals](Not-sure-and-refusals.md), [Results](Results.md) |
| A researcher | [Data and splits](Data-and-splits.md), [Shortcut learning](Shortcut-learning.md), [Results](Results.md), [Reproducing](Reproducing.md) |
| An engineer | [Architecture](Architecture.md), [Security](Security.md), [Operations](Operations.md), [Best practices](Best-practices.md) |
| New to the words | [Glossary](Glossary.md) |

## The whole thing on one page

```mermaid
flowchart TB
  subgraph research["Research: from open data to a released model"]
    direction LR
    data["Open data<br/>licence checked at source"] --> split["Split by patient<br/>outside hospital kept apart"]
    split --> shortcut{"Colour alone<br/>solves it?"}
    shortcut -->|yes| hold["Held back"]
    shortcut -->|no| train["Train 3 seeds<br/>calibrate, set thresholds"]
    train --> outside{"Works somewhere<br/>else?"}
    outside -->|no| hold
    outside -->|yes| release["Release<br/>ONNX + checksums + model card"]
  end
  subgraph product["Product: what a doctor uses"]
    direction LR
    scan["Picture check"] --- file["Patient file"] --- work["Worklist"] --- outlook["Survival outlook"]
  end
  release --> scan
```

## Status

| Check | State |
|---|---|
| Breast ultrasound, skin photograph, colon tissue | Released |
| Brain MRI | **Withdrawn**: it mostly could not answer scans from other hospitals, and a second version tested on new ones missed its limits too |
| Cervical smear, thyroid ultrasound, mammogram, lymph node, dermoscope, mouth slide | Trained, **held back**: not good enough on pictures from elsewhere |

Milestones and open work are in [issues](https://github.com/GeorgeEkramy/cancer-detection-platform/issues).

---

Next: [How a picture is read](How-a-picture-is-read.md)
