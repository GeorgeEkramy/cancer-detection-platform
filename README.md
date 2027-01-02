# EarlyLight

**Cancer decision support for doctors and patients: read the scan, follow the tumour, see the whole case on one page.**

[![Live demo](https://img.shields.io/badge/live%20demo-try%20it-0f766e)](https://earlylight-cancer.vercel.app)
[![CI](https://github.com/GeorgeEkramy/cancer-detection-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/GeorgeEkramy/cancer-detection-platform/actions/workflows/ci.yml)
[![Security](https://github.com/GeorgeEkramy/cancer-detection-platform/actions/workflows/security.yml/badge.svg)](https://github.com/GeorgeEkramy/cancer-detection-platform/actions/workflows/security.yml)
[![Accessibility](https://github.com/GeorgeEkramy/cancer-detection-platform/actions/workflows/a11y.yml/badge.svg)](https://github.com/GeorgeEkramy/cancer-detection-platform/actions/workflows/a11y.yml)
[![Release](https://img.shields.io/github/v/release/GeorgeEkramy/cancer-detection-platform?filter=v*&color=0f766e)](https://github.com/GeorgeEkramy/cancer-detection-platform/releases)
![License](https://img.shields.io/badge/licence-MIT-blue)
![Data](https://img.shields.io/badge/data-open%20licences%20only-15803d)

**[Try the live demo](https://earlylight-cancer.vercel.app)**: press *Try the demo* and a made-up account opens. Each
picture check has a built-in example, and the patient file fills itself with a made-up patient in one click. Do not
upload a real patient's data there.

> [!IMPORTANT]
> EarlyLight supports a clinician's judgement. It does not diagnose, it is not a medical device and no regulator has
> approved it. It is never used to tell anyone they do not have cancer.

**New here?** The [wiki](wiki/Home.md) explains the whole project with diagrams, for clinicians, researchers and
engineers.

## Contents

[The problem](#the-problem) · [What it does](#what-it-does) · [The app](#the-app) · [Results](#results) · [Which cancers](#which-cancers) ·
[How it is built](#how-it-is-built) · [Data](#data) · [Rules it keeps](#rules-it-keeps) · [Run it](#run-it) ·
[Train a model](#train-a-model) · [Citing](#citing) ·
[Roadmap](#roadmap)

## The problem

A cancer patient's file is scattered: scans from three centres on discs, lab slips as photographs, pathology reports
of ten pages. Before a doctor can judge whether treatment is working, someone has to find the last measurements, put
them next to today's and apply the response rules by hand. Meanwhile a skin spot waits weeks for a specialist because
nobody can say which one is urgent.

## What it does

| Area | Feature | Status |
|---|---|---|
| **Images** | Breast ultrasound: benign or malignant, with the lesion outlined and measured | [Model ready](#results) |
| | Brain MRI: glioma, meningioma, pituitary tumour or none, with the tumour outlined | [Withdrawn](#brain-mri-withdrawn): on other hospitals' scans the first version mostly gave no answer and the second called too many tumours away from the tumour |
| | Skin spot photograph: benign, precancer or malignant, using the patient's answers too (itch, growth, bleeding) | [Model ready](#skin-spot-photograph) |
| | Colon tissue tile (H&E): tumour or not | [Model ready](#colon-tissue-tile) |
| | Heat map of what the model looked at; "not sure, examine" when it cannot tell; refusal of the wrong kind of image, first by [a small model that names the kind](docs/model-card-kinds.md), then by the check itself | [Breast](docs/model-card-breast.md#wrong-pictures), [skin](docs/model-card-skin.md#wrong-pictures) and [colon](docs/model-card-colon.md#wrong-pictures) ready |
| **Patient file** | Sizes pulled from radiology reports into one table; RECIST 1.1 response with new and non-target disease, each target lesion optionally placed in an organ to check the limit of two per organ | [Ready](#the-app) |
| | Lab slips and tumour markers in one unit per test, with trends | [Ready](#the-app) |
| | Timeline of biopsies, surgery, treatment cycles and scans; one-page brief, one section for each tumour when a patient has more than one, saying when a fact is missing or reports disagree, each with a link to recruiting trials | [Ready](#the-app) |
| | Pathology reports read into histology, grade, stage and markers, each with its sentence | [Ready](#pathology-reports) |
| | DICOM folders from several centres merged by date, scan type and body region, patient details removed | [Ready](#scan-folders) |
| **Prognosis** | Survival curves from registry data, with the inputs that moved them | [Model ready](#survival) |
| **Daily work** | Worklist sorted by suspicion; blind second read (you answer first, then see the model) | [Ready](#the-app) |
| | Ten languages, Arabic right to left; accounts, optionally with the hospital's own single sign-on; studies from the hospital's DICOMweb archive; API with FHIR reports | [Ready](#the-app) |
| **Patients** | Warning signs to tick, when to see a doctor and when to call for help, printable, in ten languages | [Ready](#warning-signs) |

## The app

![A walkthrough of the app: a doctor signs in, gives a reading, and a breast ultrasound is checked with the lump outlined; the case goes on a worklist; a study comes in from the hospital archive (a stand-in) and is checked; a skin photo given to the breast check is turned away; survival figures, the tested figures of every check, and the app in Arabic](docs/demo.webp)

[The same in full quality (MP4, about a minute and a half)](docs/demo.mp4). Example pictures: BUSI and PAD-UFES-20, CC BY 4.0.
Recorded from the app by [`deploy/record_demo.py`](deploy/record_demo.py), with a small stand-in hospital archive that it starts itself.

It fits a phone too:

<img src="docs/app-phone.png" width="22%" alt="A breast ultrasound checked on a phone">

An account can use a username and password with an optional authenticator-app code. When the server is given a
hospital's OpenID Connect provider (the four `EARLYLIGHT_SSO_*` variables in [`.env.example`](.env.example)), the
sign-in page also offers **Sign in with hospital account**: the browser signs in at the hospital, and a member
account is made on the first visit (optionally restricted to verified email domains). Tested against a stand-in
provider in `backend/tests/test_sso.py`; it has not yet been tried with a real hospital's provider.

**Check a scan** takes PNG, JPEG or DICOM. The picture is taken out of a DICOM file in the browser, so nothing else
in the file is sent, and the file's pixel spacing gives sizes in millimetres. Uncompressed, baseline JPEG and
lossless JPEG files open, the last being how many hospital archives store them. An ultrasound uploaded as a capture of the
whole scanner screen is read from its scan ([measured](docs/model-card-breast.md#whole-screen-captures)).

When the server is given a hospital's DICOMweb archive address (the `EARLYLIGHT_DICOMWEB_*` variables in
[`.env.example`](.env.example)), the Check page also offers **From hospital archive**: search studies by patient name,
patient ID, accession number or date, choose a study, a series and an image, and one rendered picture is brought into
the check. The address comes only from server settings, redirects are refused, and the picture passes through server
memory only. Search terms and study numbers travel in request bodies, so patient details never reach access logs; the
audit log records that a search or import happened, without names or UIDs. Tested with a stand-in archive in
`backend/tests/test_dicomweb.py`; it has not yet been tried with a live hospital PACS.

The patient file reads pasted, PDF or photographed reports and lab slips **in the browser**: nothing is uploaded. Four
made-up patients fill it in one click, to see response, lab trends and the one-page brief without typing anything. The
tests run axe on the pages, and [a job](.github/workflows/a11y.yml) audits every page in a real browser: WCAG 2.2 A, AA
and AAA rules, 44px targets, visible focus and no sideways scrolling at 320px, in both themes and right to left. The
same job reads a picture of a report on the built site. An automated audit does not replace trying it with a screen
reader, which nobody has done yet.

## Scan folders

Scans arrive on discs from different places. Add the folders one after another and get one list by date, type and body
part, with screenshots and other files named apart. **Try an example** fills the page with made-up scans, one of them
with a made-up name written into the picture. A zip of sorted copies can be made with names, numbers, dates of
birth and the makers' private fields written over, each at its own length so that nothing else in the file moves. It
all happens in the browser, and the files chosen are never changed.

It cannot read a name burned into the pixels or typed into a description, and it is not a certified de-identification
tool. It marks the series most likely to carry a burned-in name (those whose file says so, and ultrasound, endoscopy,
photographs and screen captures whose file does not say). You can black out the top tenth, fifth or three tenths of
those pictures, with a preview of the first one. That works for uncompressed pictures and ordinary colour JPEG, as
most ultrasound machines write; for other forms the page says how many it could not change. Look at the copies before
sharing them.

## Warning signs

For patients, with no account: tick what you have noticed and read what to do. It runs on the device, never says there is
no cancer, and puts the emergencies first. The signs are adapted from the
[National Cancer Institute](https://www.cancer.gov/about-cancer/diagnosis-staging/symptoms), and when a stroke or a fit
needs an ambulance from the Centers for Disease Control and Prevention
([stroke](https://www.cdc.gov/stroke/signs-symptoms/), [seizures](https://www.cdc.gov/epilepsy/first-aid-for-seizures/)).
Neither endorses EarlyLight. The translations are ours; the NCI does not endorse them.

## Results

Each model is measured on cases kept away from training and, where data allows, on a collection it never saw.

### How sure are these figures

![AUC of each released check with its 95% interval](docs/figures/auc.svg)

The brain MRI check is not in these figures: it was [withdrawn](#brain-mri-withdrawn).

![Share of cancers each check called harmless, with its 95% interval](docs/figures/missed.svg)

Uploads are not always as clean as published data. [What blur, compression and poor light do](docs/robustness.md): heavy
damage is mostly refused. A slight blur tripled the breast check's missed cancers at an unseen hospital, so it now
refuses blurred pictures.

Intervals come from running the released files again: AUC by resampling 2,000 times (patients where a set numbers them;
otherwise pictures, which likely makes the interval too narrow), shares by Wilson's score interval. Every figure is in [`docs/results`](docs/results), with ROC and
[calibration](docs/figures/calibration.svg) points, and `python -m earlylight_ml.confidence` reproduces them.

![Each model against what colour and brightness alone reach](docs/figures/colour-alone.svg)

Where the grey square sits close to the blue dot, the pictures give the answer away without their content. That is why
the cervical check is held back, and why the skin check is only for phone photographs: on the other camera it knows
hardly more than colour does.

How each set's labels were made: [reference standard](docs/reference-standard.md).

### Breast ultrasound

Trained on patients from Brazil and Egypt, then tested on patients it had not seen, on a Spanish hospital and, after
release, on centres in Poland. [Model card](docs/model-card-breast.md).

| | Unseen patients | Unseen hospital, Spain | Unseen centres, Poland |
|---|---|---|---|
| Cases (malignant) | 360 (117) | 264 (90) | 252 (98) |
| AUC | 0.926 | 0.909 | 0.867 |
| Accuracy when it does answer | 90.3% | 90.3% | 78.6% |
| Answered "not sure" | 26% | 30% | 28% |
| Cancers called benign | 4.3% | 6.7% | 2.0% |
| Benign called malignant | 8.6% | 6.9% | 24.0% |
| Outline overlap (Dice) | 0.861 | 0.719 | 0.767 |

![ROC, calibration, decision curve and learning curve](docs/breast-results.png)

**Where it fails:** among lesions radiologists rate "probably benign" (BI-RADS 3), it called 2 of 7 cancers benign.
In Poland it called a quarter of the benign lumps malignant. Its outlines are clearly worse at new hospitals. A benign
answer is never a reason to skip follow-up, and a malignant one is not a diagnosis.

### Brain MRI (withdrawn)

One T1 slice: no tumour, glioma, meningioma or pituitary tumour. **Taken out of the app on 1 January 2027.** The first
version mostly could not answer scans from other hospitals; a second version, taught from Boston and Seoul scans too,
was tested once on new hospitals on 2 January 2027 and missed its limits as well. [Model card](docs/model-card-brain.md).

| One slice a patient, limits fixed before training ([#242](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/242)) | Glioma, MOTUM | Meningioma, OpenNeuro | Pituitary, London (unread) |
|---|---|---|---|
| Patients | 29 | 35 | 34 |
| No answer, "not sure" or refused (limit 50%) | 10% | 5.7% | 29% |
| Tumours called "no tumour" (limit 5%) | 0% | 0% | **5.9%** |
| Tumour named right | 86% | 94% | **0%** |
| Slices away from any tumour called a tumour (limit 10%) | **39%** | **12%** | 3.9% |

All three sets missed at least one limit: glioma and meningioma on calls of a tumour away from the tumour, pituitary on
calling 2 of 34 "no tumour" and never naming the pituitary type (22 were called glioma). Full figures:
[version 2](docs/results/brain-second.json).

The first version ([#37](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/37)) gave no answer to 77%
of Boston gliomas and 96% of London pituitary tumours; its Seoul meningiomas were not a fair test
([why](docs/model-card-brain.md#meningiomas-measured-but-not-a-fair-test),
[figures](docs/results/brain-independent.json)).

On the public collections they were built from, version 2 scored 98.0% and 94.8% right (version 1: 98.7% and 97.1%).
BRISC numbers no patients, and the "outside" collection shared pictures with the training set, so those could not
show this ([why](docs/model-card-brain.md#why-the-scores-flatter-it)).

### Skin spot photograph

A close-up phone photograph, with where the spot is and whether it itches, grew, hurts, changed, bleeds or is raised.
[Model card](docs/model-card-skin.md).

| | Unseen patients | Another camera (body scanner crops) |
|---|---|---|
| Cases (cancer or precancer) | 327 (259) | 1,794 (294) |
| AUC | 0.980 | 0.748 |
| Accuracy when it does answer | 91.7% | 86.4% |
| Answered "not sure" | 41% | 48% |
| Cancer or precancer called benign | 2.7% | **26.9%** |

![ROC, calibration, confusion table and learning curve](docs/skin-results.png)

**Read the first column with care.** Nearly every harmless spot in that test was judged by eye and never biopsied, so
it mostly measures telling apart what a dermatologist would and would not cut out. On biopsied spots the model
answers "not sure" 57% of the time. It is for phone photographs only, and darker skin is essentially untested.
[Why](docs/model-card-skin.md#read-the-headline-number-with-care).

### Colon tissue tile

One H&E-stained tile about 0.07 mm across: tumour or not. [Model card](docs/model-card-colon.md).

| | Unseen slides | Second tile set (50 other patients) |
|---|---|---|
| Tiles (with tumour) | 876 (137) | 2,111 (411) |
| AUC | 0.998 | 0.983 |
| Accuracy when it does answer | 92.9% | 97.4% |
| Answered "not sure" | 18% | 17% |
| Tumour tiles called tumour-free | 0.0% | 1.7% |

**A small base.** It learnt from seven slides and was tested on two, from one hospital's archive. The second set was
assembled by the same research group with its colours evened out, so it is **not another laboratory**, and even there
18% of tiles were refused as the wrong kind of picture. [Why](docs/model-card-colon.md#the-second-set-is-not-another-laboratory).

### Thyroid ultrasound: trained, not released

AUC 0.958 on its publisher's test pictures, 0.755 on a second collection, where it called 38% of cancers benign. A
check like that is not offered. [Model card](docs/model-card-thyroid.md).

### Mammogram: trained, not released

Trained on 3,377 mammograms from two collections at 512 pixels, it ranks cancers well on one outside collection (AUC
0.96, Iraq) and poorly on another (0.72, Cyprus), and misses the limits fixed before training: it calls 51% of the
Cypriot cancers benign and says "not sure" to 58% of its CMMD test pictures.
[Model card](docs/model-card-mammogram.md).

### Cervical smear: trained, not released

AUC 1.000 on its own test pictures; on another laboratory's it calls 95% of abnormal fields normal. The training set can
be solved from colour alone (also AUC 1.000), so the model never had to look at a cell.
[Model card](docs/model-card-cervix.md).

### Lymph node tissue: trained, not released

AUC 0.987 on its own test tiles and 1.6% of tumour tiles missed at a first outside hospital. At the second it calls
**15% of tumour tiles tumour-free**, past the 5% it had to stay under. It still ranks well there (AUC 0.963): the
threshold does not travel. A second attempt with the stain colours varied did worse, and missed 63% of tumour tiles on
PatchCamelyon. [Model card](docs/model-card-lymph.md).

### Dermoscope picture: trained, not released

Five answers, from harmless to melanoma. AUC 0.82 on unseen patients and 0.83 at four unseen hospitals, but there it
calls **9.1% of cancers harmless**, past the 5% limit: at one of them 36 of 75 melanomas. A second attempt with more
than twice the pictures missed 1.0% of cancers at a new hospital, but said "not sure" about 73% of harmless keratoses
at a second new place, so it stays out too. [Model card](docs/model-card-dermoscopy.md).

### Mouth tissue slide: trained, not released

Trained again with 150 more patients, it misses 1.3% of carcinomas on unseen patients of the Indian collection it
mostly learnt from, but calls 65% of unseen Brazilian carcinomas and 61% of another laboratory's "no carcinoma".
[Model card](docs/model-card-mouth.md).

**Before trusting a picture model here**, it is scored on a collection from somewhere else, and compared with what
[colour alone](ml/earlylight_ml/shortcut.py) can do. Each model card gives both.

### Would a larger model do better?

Two large models trained on other pictures were tried on the same splits (`python -m earlylight_ml.compare`): as they
are, with a logistic regression on their frozen features, and for breast also adapted with LoRA (`--adapt`, Hu et al.,
2021), which trains small additions inside them.

| AUC · balanced accuracy (parameters) | Breast, unseen patients | Breast, unseen hospital | Brain (version 1), unseen pictures | Brain (version 1), outside collection |
|---|---|---|---|---|
| **Ours: EfficientNet-B0, fine-tuned** (4M) | **0.926 · 86%** | **0.909 · 82%** | **1.000 · 99%** | **0.996 · 97%** |
| BiomedCLIP ViT-B/16, adapted with LoRA (86M) | 0.915 · 83% | 0.881 · 75% | not run | not run |
| BiomedCLIP ViT-B/16, frozen | 0.837 · 74% | 0.769 · 69% | 0.997 · 96% | 0.973 · 80% |
| DINOv2 ViT-S/14, adapted with LoRA (22M) | 0.900 · 83% | 0.886 · 77% | not run | not run |
| DINOv2 ViT-S/14, frozen | 0.776 · 69% | 0.776 · 67% | 0.999 · 91% | 0.954 · 76% |

Adapting closes most of the gap. The adapted models' AUC is 0.011 to 0.028 below ours, and all four 95% intervals of
that difference include zero (patients resampled 2,000 times,
[figures](docs/results/compare-breast.json)), so these numbers do not show that either is better. One figure goes the
other way: at 95% specificity, DINOv2 with LoRA finds 71% of cancers in unseen patients against our 62%. Settings were
chosen on validation patients; each adapted model is a single run, ours is three averaged and also draws the outline.
On the brain sets part of our lead may come from learning the look of the collections; those columns were measured on
version 1 before it failed on other hospitals' scans, and the check is [withdrawn](#brain-mri-withdrawn).

### Survival

From the kind of cancer, age, sex, stage and grade: the share of patients like this alive, and with no progression,
1, 3 and 5 years after diagnosis, with a range. 33 cancer types. [Model card](docs/model-card-survival.md).

| Model | OS cross-validation | OS held out | PFI cross-validation | PFI held out |
|---|---:|---:|---:|---:|
| Cox, one baseline per cancer | 0.666 ± 0.011 | 0.659 | 0.624 ± 0.014 | 0.608 |
| DeepSurv | 0.665 ± 0.007 | 0.656 | 0.617 ± 0.008 | 0.604 |
| Boosted trees | 0.663 ± 0.007 | 0.660 | 0.621 ± 0.010 | 0.592 |
| Random survival forest | 0.659 ± 0.011 | 0.651 | 0.617 ± 0.007 | 0.608 |

![Calibration at five years, and concordance cancer by cancer](docs/survival-results.png)

The score is how often, of two patients with the same cancer, the one who did worse was given the higher risk: 0.5 is
chance, so **0.66 is modest**. It knows nothing of treatment or molecular markers, and these patients were mostly
diagnosed before today's drugs.

### Pathology reports

The report reader is a set of rules, not a language model, so it runs on the doctor's device and shows the sentence
each answer came from. Scored on 7,115 [TCGA reports](https://doi.org/10.1016/j.patter.2024.100933) it was not written
against, beside what the registry records:

| Field | Found in | Agrees with the registry when found |
|---|---|---|
| T category | 66% | 94.9% |
| N category | 57% | 96.8% |
| Grade | 81% | 91.0% |
| Overall stage | 6% | 79.4% |

A pathology report rarely states the overall stage, which is why it is seldom found. The scores are for English
reports. Common Arabic and Spanish wording is read too, but **not measured**: no labelled set of such reports is at
hand. The doctor confirms every field.

## Which cancers

The [catalogue](ml/earlylight_ml/cancers.json) lists **100 cancer types** in ten groups. Not all can be read from an image: open, trustworthy image
data exists for only some. The app says which is which for every type.

| Group | Types | Image analysis planned | Outcome data (TCGA) |
|---|---:|---|---|
| Skin | 7 | Basal cell, squamous cell, melanoma | Melanoma |
| Breast and female reproductive | 11 | Breast (ultrasound) | Breast, ovary, womb, cervix |
| Brain, spinal cord and nerves | 10 | None ([brain MRI check withdrawn](#brain-mri-withdrawn)) | Glioma, glioblastoma |
| Digestive | 14 | Colon (tissue tile); later: stomach, gullet | Colon, rectum, stomach, liver, pancreas and more |
| Respiratory and chest | 6 | Later: lung | Lung, mesothelioma, thymoma |
| Male reproductive and urinary | 10 | Later: kidney | Prostate, testis, bladder, kidney |
| Blood, bone marrow and lymph | 16 | Later: leukaemia cells | AML, DLBCL |
| Head and neck | 10 | Later: mouth ([slide check held back](docs/model-card-mouth.md)) | Head and neck squamous cell |
| Endocrine | 7 | None ([thyroid ultrasound held back](docs/model-card-thyroid.md)) | Thyroid, adrenal |
| Bone, soft tissue and eye | 9 | None | Sarcoma, uveal melanoma |

### Not built, and why

A check is built only where its score could be believed.

- **Liver ultrasound.** In the open set ([Zenodo 7272660](https://zenodo.org/records/7272660)) the scanner goes with
  the diagnosis (308 of 435 malignant pictures share one size, against 44 of 200 benign) and no patient is numbered. A
  second set with patient numbers ([TCIA](https://doi.org/10.7937/TCIA.2021.v4z7-tc39)) has only 4 purely benign
  patients in 120, so it could not measure false alarms.
- **Lung CT.** The set here ([IQ-OTH/NCCD](https://data.mendeley.com/datasets/bhmdr45bh2/4), used only to recognise a
  chest CT) numbers slices, not patients, so one person's slices would fall on both sides of any split, and there is
  no second source. LIDC-IDRI is over 100 GB of volumes, mostly rated by radiologists rather than proven by biopsy.

## How it is built

```mermaid
flowchart LR
  subgraph sources["Open data, licence checked at the source"]
    skin["Skin photos"]
    breast["Breast ultrasound"]
    brain["Brain MRI"]
    tissue["Stained tissue"]
    records["Clinical records"]
  end
  sources --> prepare["Prepare<br/>split by patient, drop duplicates"]
  prepare --> train["Train"]
  train --> outside{"Test on a hospital<br/>never trained on"}
  outside --> models["Compressed ONNX models"]
  models --> api["API<br/>reads a picture, does not keep it"]
  api --> web["Web app"]
  api --> fhir["FHIR export"]
  web --> file["Patient file<br/>sizes, labs, timeline, brief<br/>stays on the doctor's device"]
```

React, TypeScript and Tailwind in the browser; FastAPI and PostgreSQL on the server; PyTorch for training, ONNX for
running. [Architecture](docs/architecture.md) follows one picture check through the code.

## Data

Every dataset is listed in [`datasets.json`](ml/earlylight_ml/datasets.json). The downloader asks the host what the
licence is and stops if it differs from what the original publisher states. A copy's label proves nothing: one
popular copy of a skin dataset is marked "public domain" although its source forbids commercial use.

**Get them all:** [the full catalogue](docs/datasets.md) lists every set with its link, licence and size.
`python -m earlylight_ml.fetch --data data/raw` downloads them, or use
[the download notebook](https://colab.research.google.com/github/GeorgeEkramy/cancer-detection-platform/blob/main/notebooks/download_data_colab.ipynb)
in Colab. The main ones:

| Dataset | What | From | Licence | Used for |
|---|---|---|---|---|
| [PAD-UFES-20](https://data.mendeley.com/datasets/zr7vgbcyr2) | 2,298 phone photos of skin lesions with patient answers, 1,373 patients | Brazil | CC BY 4.0 | Training |
| [ISIC 2024 SLICE-3D Permissive](https://doi.org/10.34970/2024-slice-3d-permissive) | 1,794 lesion close-ups used: all 294 malignant and 1,500 benign | Several centres | CC BY 4.0 | Outside test |
| [BUS-BRA](https://zenodo.org/records/8231412) | 1,875 breast ultrasound images with outlines, 1,064 patients | Brazil | CC BY 4.0 | Training |
| [BUSI](https://doi.org/10.1016/j.dib.2019.104863) | 780 breast ultrasound images with outlines | **Egypt** | CC BY 4.0 | Training |
| [BUS-UCLM](https://data.mendeley.com/datasets/7fvgj4jsp7) | 683 breast ultrasound images with outlines | Spain | CC BY 4.0 | Outside test |
| [BrEaST-Lesions-USG](https://www.cancerimagingarchive.net/collection/breast-lesions-usg/) | 256 breast ultrasound images with BI-RADS grades, one a patient | Poland | CC BY 4.0 | Outside test |
| [BRISC 2025](https://doi.org/10.1038/s41597-026-06753-y) | Brain MRI with outlines | Several sources | CC BY 4.0 | Training (version 2) |
| [PMRAM](https://data.mendeley.com/datasets/m7w55sw88b) | Brain MRI images, 938 used after removing copies | Bangladesh | CC BY 4.0 | Outside test |
| [ReMIND](https://doi.org/10.7937/3RAG-D070) | Brain MRI before surgery, 44 glioma patients | USA (Boston) | CC BY 4.0 | Training (version 2); version 1 test (check withdrawn) |
| [Zenodo 5945963](https://zenodo.org/records/5945963) | Brain MRI of meningiomas and normal brains, skull cut away | South Korea | CC BY 4.0 | Training (version 2); version 1 test, not a fair one (check withdrawn) |
| [Figshare 27894084](https://doi.org/10.6084/m9.figshare.27894084) | Brain MRI of pituitary tumours, every second patient | UK (London) | CC BY 4.0 | Test (versions 1 and 2, check withdrawn); its unread patients are the version 2 test |
| [MOTUM](https://doi.gin.g-node.org/10.12751/g-node.tvzqc5/) | Brain MRI of high-grade gliomas and metastases, with outlines | Several hospitals | CC BY 4.0 | Test (version 2, check withdrawn) |
| [OpenNeuro ds007345](https://openneuro.org/datasets/ds007345) | Brain MRI of olfactory groove meningiomas before surgery | Russia | CC0 1.0 | Test (version 2, check withdrawn) |
| [BDNeuro-MRI](https://data.mendeley.com/datasets/zwr4ntf94j) | 5,941 brain MRI images | Bangladesh | CC BY 4.0 | **Left out**: copies |
| [Brain Cancer MRI 2026](https://data.mendeley.com/datasets/82mtzd8x72) | 1,137 brain MRI images | Not stated | CC BY 4.0 | **Left out**: copies |
| [Kather 2016](https://zenodo.org/records/53169) | 4,121 of 5,000 colon tissue tiles from 10 slides | Germany | CC BY 4.0 | Training |
| [CRC-VAL-HE-7K](https://zenodo.org/records/1214456) | Colon tissue tiles from 50 patients, every third one used | Germany | CC BY 4.0 | Second test |
| [Camelyon17](https://camelyon17.grand-challenge.org/Data/) | Lymph node tiles, a sample by hospital | Netherlands | CC0 | Training and outside test (model held back) |
| [PatchCamelyon](https://github.com/basveeling/pcam) | Lymph node tiles, the test part | Netherlands | CC0 | Outside test (model held back) |
| [ORCHID](https://zenodo.org/records/12636426) | Mouth slide fields from 150 patients: normal, fibrosis, carcinoma | India | CC BY 4.0 | Training and test (model held back) |
| [NDB-UFES](https://doi.org/10.17632/bbmmm4wgr8.4) | 237 mouth slide photos of carcinoma and leukoplakia, 69 patients | Brazil | CC BY 4.0 | Training and test (model held back) |
| [Rahman et al.](https://data.mendeley.com/datasets/ftmp4cvtmb/2) | 1,224 mouth slide pictures, no patient numbers | Not stated | CC BY 4.0 | Outside test (model held back) |
| [SinaiU-OMP](https://doi.org/10.17632/y9cjhmf8rz.1) | 300 mouth slide photos | **Egypt** | CC BY 4.0 | Outside test (model held back) |
| [TCGA-CDR](https://doi.org/10.1016/j.cell.2018.02.052) | Curated outcomes of TCGA patients, 33 cancer types | United States mostly | NIH open access | Survival |
| [CPTAC](https://proteomics.cancer.gov/programs/cptac) through the GDC | Clinical records of 2,208 patients | Several | NIH open access | Outside test |

### What we found in the data

- **BUSI repeats itself.** Its 780 pictures are only 623 distinct ones once near-copies are matched (it gives no
  patient numbers). Splitting them at random puts the same picture in training and testing.
- **Two brain sets meant as outside tests are largely the training set again.** 47% of BDNeuro's files are byte for
  byte files of BRISC (55% near copies), and 54% of the pictures of another set are near copies, with the same
  labels. A model tested on them would be marked on pictures it had studied.
- **Some copies disagree.** A few near-identical pictures carry both a benign and a malignant label. They are set
  aside.
- **A popular mouth set files 16 pictures as both normal and carcinoma**, 14 of them the very same file.
- **A folder name is not a check of its pictures.** One set's "normal oral mucosa" is mostly gland, bone and
  liver-like tissue ([card](docs/model-card-mouth.md#the-egyptian-normal-folder-is-mostly-not-mouth-lining)).

The duplicate threshold was calibrated on BUS-BRA, whose 1,064 patients are known to be different people: no pair
of them comes within it.

The results shown here are in whole or part based upon data generated by the
[TCGA Research Network](https://www.cancer.gov/tcga).

## Rules it keeps

1. **No "you do not have cancer".** It shows how likely, and says when it cannot tell.
2. **One patient, one side.** A patient's images are all in training or all in testing, never both.
3. **Outside results are reported.** Each model is also tested on a hospital it never saw, and that number is shown
   even when it is worse.
4. **No treatment advice from registry data.** Sicker patients get different treatment, so such data cannot say what
   a treatment would do for one person.
5. **Pictures are not kept.** A picture is read in memory and thrown away; a saved case holds the answer and your
   own label. Reports and lab slips in the patient file never leave your device.
6. **Fairness is measured** by age, sex and skin type wherever the data records them.

## Run it

```bash
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m earlylight_ml.fetch --data data/raw bus-bra busi bus-uclm # any id in datasets.json
pip install -e ".[data]"
python -m earlylight_ml.prepare breast --data data/raw --out data/work
python deploy/get_models.py                                # the released models, into artifacts/
pytest
uvicorn app.main:create_app --factory --app-dir backend   # the API, on http://127.0.0.1:8000/docs
cd frontend && npm ci && npm run dev                      # the app, on http://127.0.0.1:5173
```

The API reads models from `artifacts/`, either [the released ones](https://github.com/GeorgeEkramy/cancer-detection-platform/releases)
or ones you train (see below), and says plainly when one is not there. Settings are
environment variables starting `EARLYLIGHT_`; [`.env.example`](.env.example) lists the ones a deployment needs.

## Deploy

```bash
cp .env.example .env        # fill in the three secrets
docker compose up --build   # http://localhost:8080: nginx, three API replicas, PostgreSQL, Redis
EARLYLIGHT_ADMIN_PASSWORD=... python deploy/smoke_test.py http://localhost:8080
```

The images fetch the released models and check them. `Dockerfile.vercel` builds the whole app as one container for
hosting. Terraform for [AWS](infra/aws), [Azure](infra/azure) and [GCP](infra/gcp) is tested against mocked clouds
and has never been applied to a real one. [`loadtest/`](loadtest) holds the load test that CI runs.

### Under load

Thirty callers sending request after request for 90 seconds, on a GitHub runner with 4 processors and 1 GiB per API
container, rate limits raised so that the app is what is measured. Two runs of each:

| | 1 API replica | 3 API replicas |
|---|---|---|
| Failed requests | 0 | 0 |
| Picture checks a second | 3.4 to 3.5 | 9.2 to 9.6 |
| A breast check, median | 8.5 s | 3.0 to 3.1 s |
| The case list, median | 13 to 14 ms | 23 to 30 ms |
| Memory in an API container afterwards | 686 to 697 MiB | 674 to 719 MiB |

Picture checks queue for the processor, so their time grows with the number of callers; the rest of the app stays
quick. Shared runners vary: the same code has measured up to 1.5 times faster or slower between runs.

## Train a model

No graphics card: [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/GeorgeEkramy/cancer-detection-platform/blob/main/notebooks/train_colab.ipynb)
Colab downloads the data from its publishers itself, trains a picture model and hands back the files the app loads.

On your own NVIDIA card (2 GB is enough, about an hour for the breast model):

```bash
pip install -e ".[train]"
python -m earlylight_ml.train breast --work data/work --out artifacts
python -m earlylight_ml.report breast --out artifacts --docs docs     # the chart and table above

# survival, about half an hour on four cores
python -m earlylight_ml.fetch --data data/raw tcga-cdr cptac-clinical
python -m earlylight_ml.survival --data data/raw --out artifacts
```

Training carries on from its last epoch if stopped, and waits when the card gets hot. The exported file, not the
model in memory, is what gets measured.

## Roadmap

Work is tracked in [milestones](../../milestones), [issues](../../issues) and the
[roadmap board](https://github.com/users/GeorgeEkramy/projects/1).

| Milestone | What it holds | State |
|---|---|---|
| v1.0.0 | Live app with the first picture checks, patient file, survival outlook | Released |
| v1.1.0 | DICOM on the check page, whole-screen captures, a kind-of-picture guard, names blacked out in scans | Released |
| v1.2.0 | 95% intervals and figures for every released check, reference standard, BibTeX, wiki | Released |
| v1.3.0 | Blurred and dermoscope pictures turned away, lump shape, downloadable data catalogue, robustness tests | Released |
| v1.4.0 | Brain MRI check withdrawn after outside testing, more checks tested and held back, a video of the app | Released |
| Ongoing | More cancer checks: brain MRI (withdrawn), cervix, thyroid, mammogram, lymph node, dermoscope, mouth slide. Held back until they hold elsewhere | In progress |
| Next | Clinical workflow: tumour-board pages, more report languages | Planned |
| v2.0 | Clinical validation on consecutive cases from a partner hospital | Needs a partner |

## Citing

To cite the software, use **Cite this repository** on this page ([`CITATION.cff`](CITATION.cff)). Cite the datasets
and methods you rely on as well: [`docs/references.bib`](docs/references.bib) holds their BibTeX, fetched from the DOI
registry. For reporting, the [CLAIM 2024 table](docs/validation-plan.md#claim-2024) says what is covered and what is
still missing.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems privately as [SECURITY.md](SECURITY.md) describes.

## Support

EarlyLight is free and open. If it helps your work, you can [support it on Patreon](https://www.patreon.com/cw/GeorgeEkramy).
Support changes nothing about the results: models are measured the same way and held back by the same rules.

## Licence

Code: [MIT](LICENSE). Datasets keep their own licences and are not part of this repository.
