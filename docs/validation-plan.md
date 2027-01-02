# Validation plan

What has been shown, what has not, and the order in which the gaps should be closed. This is a plan: **stages 1 to 3
have not started**, and no hospital has agreed to run them yet.

## What exists today

Retrospective measurements on public data, made on the exported model files. Details are in the model cards.

| Model | Held-out test | Outside test | Weakest point |
|---|---|---|---|
| [Breast ultrasound](model-card-breast.md) | 360 cases, AUC 0.926 | 264 cases in Spain, AUC 0.909; 252 in Poland, AUC 0.867 | BI-RADS 3: 2 of 7 cancers called benign. Outlines fall from Dice 0.86 to 0.72 |
| [Brain MRI](model-card-brain.md), withdrawn | version 2: 1,024 pictures, AUC 1.000 | version 2: 98 patients in three new test sets; false alarms away from the tumour 39% and 12%, no pituitary tumour named | Does not hold on other hospitals' [scans](model-card-brain.md#tested-on-other-hospitals) |
| [Skin spot](model-card-skin.md) | 327 cases, AUC 0.980 | 1,794 crops from another camera, AUC 0.748 | Most harmless test spots never biopsied; darker skin untested |
| [Survival](model-card-survival.md) | Concordance 0.659 (alive) | 1,521 CPTAC patients, 0.646 | No treatment or molecular markers; patients of 1999 to 2013 |

The model cards give 95% intervals. No reader study has been done, and nothing has been measured in a clinic.

**Before a set is named an outside test, its pictures are looked at**, not only its folder names. The
[mouth slide check](model-card-mouth.md) was measured against a "normal" folder that mostly holds other tissue.

## What should be tested first

Breast ultrasound, because it is the one picture model with an outside test that means something. To be written down
with the clinical partner **before any data is looked at** (a [draft protocol](validation-protocol-breast.md) is
ready for a partner to read):

- **Who:** consecutive patients with a lesion seen on ultrasound, not a picked set.
- **Reference standard:** pathology, or imaging follow-up of a length set with the radiologists. Never the report
  that the model is compared with.
- **Main measure:** cancers answered "benign", overall and within BI-RADS 3, with 95% confidence intervals.
- **Also:** share answered "not sure", benign called malignant, share of pictures refused, outline agreement with a
  radiologist on a sample, results by scanner and by age.
- **Size:** set from how precise the main measure must be. As an illustration, estimating a miss rate near 5% to
  within 3 points either way takes about 200 confirmed cancers.
- **Pass or fail:** the limits, fixed in advance by the people who carry the clinical responsibility.
- **Model:** one released version with its checksums, not changed during a stage.

## Stages

| Stage | What happens | Do the answers reach care? | Ends when |
|---|---|---|---|
| 0, done | Public data, held-out and outside tests | No | |
| 1. Local retrospective ([#65](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/65)) | Past consecutive cases from one partner hospital, read once, after ethics approval and data protection steps | No | The pre-set limits are met, or the model goes back to training |
| 2. Silent prospective | The model reads new cases as they come; nobody treating the patient sees it | No | Performance holds on new patients, and refusals and failures are understood |
| 3. Assisted, early live use | Clinicians see the answer **after** recording their own reading; errors and near misses are logged; there is a stop rule | Yes, as advice | A report to DECIDE-AI, and a decision on a proper trial |

Each case records the model file that answered and holds the answer as the server produced it. Stages 2 and 3 still
need the reading-first step to be compulsory for a study.

## Gaps against published checklists

Status: **Done**, **Partly** or **Missing**, judged by the maintainers from what is in the repository. None of this
is a claim of conformity.

### CLAIM 2024

Reporting items for AI in medical imaging (Tejani et al., *Radiology: Artificial Intelligence*, 2024,
[doi:10.1148/ryai.240300](https://doi.org/10.1148/ryai.240300);
[open copy](https://escholarship.org/uc/item/9zf6q2rb)). There is no manuscript, so items about one are marked so.

| # | Item | Status | Where, or what is missing |
|---:|---|---|---|
| 1, 2 | Title and abstract | Not applicable | No manuscript |
| 3 | Background, intended use and role | Done | [Intended use](intended-use.md) |
| 4 | Aims and hypotheses | Partly | This plan; nothing registered |
| 5 | Prospective or retrospective | Done | Retrospective, this page |
| 6 | Study goal | Done | Model cards |
| 7 | Data sources | Done | Model cards, `ml/earlylight_ml/datasets.json` |
| 8 | Inclusion and exclusion | Partly | Copies and contradicting labels removed; the sources' own patient criteria are not restated |
| 9 | Preprocessing | Done | Model cards, `ml/earlylight_ml/picture.py` |
| 10 | Selection of data subsets | Partly | Stated for BUS-UCLM and BrEaST (pictures with a lesion) |
| 11 | De-identification | Partly | Relies on the publishers of the data; not checked again here |
| 12 | Missing data | Partly | Blank fields in the survival form are described in its [model card](model-card-survival.md#fields-left-blank); gaps in the records only in the code |
| 13 | Image acquisition protocol | Partly | Scanner stated for some sets only: [reference standard](reference-standard.md) |
| 14, 15 | Reference standard and why | Partly | Each publisher's statement in [reference standard](reference-standard.md); for several sets the method is not stated |
| 16, 17 | Who annotated, and the test set | Partly | As far as the publishers say ([reference standard](reference-standard.md)); numbers of annotators not stated |
| 18 | Inter- and intra-rater variability | Missing | |
| 19 | How data was divided | Done | `ml/earlylight_ml/prepare.py`, about 70/15/15 |
| 20 | Level at which parts are disjoint | Partly | By patient where patients are numbered; otherwise by near-copy only |
| 21 | Intended sample size | Missing | All usable public data was taken |
| 22 | Model description | Done | Model cards |
| 23 | Software libraries | Done | `pyproject.toml`; the versions behind the intervals in `docs/results/` |
| 24 | Initialisation | Done | ImageNet weights |
| 25, 26 | Training and choice of final model | Done | `tasks.json`, `train.py`: best epoch on validation patients |
| 27 | Ensembling | Done | Three seeds averaged |
| 28 | Performance measures | Done | Model cards |
| 29 | Significance and uncertainty | Partly | 95% intervals for AUC and error rates (`docs/results/`); no significance tests between models |
| 30 | Robustness or sensitivity analysis | Partly | One outside hospital; scanner variation is being worked on ([#66](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/66)) |
| 31 | Explainability | Partly | Heat map and outline shown; not evaluated |
| 32 | Evaluation on internal data | Done | Model cards |
| 33 | Testing on external data | Partly | Good for breast (one hospital); the brain check failed it twice and is withdrawn |
| 34 | Trial registration | Missing | Not a trial yet |
| 35 | Numbers included and excluded | Partly | Counts and flow diagrams in the [wiki](../wiki/Data-and-splits.md#where-each-released-checks-pictures-went); reasons for exclusion not counted one by one |
| 36 | Demographics of each part | Missing | The data records no age or ethnicity |
| 37, 38 | Results with uncertainty and precision | Done | Model cards, with 95% intervals, ROC and calibration curves |
| 39 | Failure analysis | Partly | BI-RADS 3 weakness found; no case review |
| 40, 41 | Limitations and implications | Done | Model cards |
| 42 | Full protocol | Missing | |
| 43 | Availability of software, model, data | Done | MIT code, released models, listed data licences |
| 44 | Funding | Missing | Not stated in the repository |

### FUTURE-AI

Guideline for trustworthy AI in healthcare (Lekadir et al., *BMJ*, 2025,
[doi:10.1136/bmj-2024-081554](https://doi.org/10.1136/bmj-2024-081554); read from the
[preprint](https://arxiv.org/abs/2309.12325)).

| Recommendation | Status | Evidence or gap |
|---|---|---|
| Fairness 1: define sources of bias | Partly | Country and scanner named; no structured list |
| Fairness 2: collect attributes | Missing | Age and ethnicity not in the picture data |
| Fairness 3: evaluate fairness | Partly | By country and BI-RADS (breast), sex and race (survival) |
| Universality 1: define clinical settings | Partly | [Intended use](intended-use.md) names the user, not the kind of centre |
| Universality 2: use existing standards | Partly | FHIR R4 export, DICOM reading, RECIST 1.1; no terminology codes |
| Universality 3: external data | Partly | See CLAIM 33 |
| Universality 4: local clinical validity | Missing | Stage 1 above |
| Traceability 1: risk management | Partly | [Risk register](risk-register.md); no ISO 14971 process |
| Traceability 2: documentation | Partly | Model cards and these documents |
| Traceability 3: continuous quality control | Partly | Answers and refusals counted per check ([watching the models](architecture.md#watching-the-models)); no alert rules, no outcomes from real use |
| Traceability 4: periodic audit and update | Missing | |
| Traceability 5: AI logging | Partly | A kept case records the model file and the signed answer; nothing else is logged |
| Traceability 6: AI governance | Missing | |
| Usability 1: user requirements | Missing | No study with users; [clinician feedback is open](https://github.com/GeorgeEkramy/cancer-detection-platform/discussions) |
| Usability 2: human-AI interaction and oversight | Partly | See [human oversight](intended-use.md#human-oversight); untested |
| Usability 3: training | Missing | |
| Usability 4: clinical usability | Missing | |
| Usability 5: clinical utility | Missing | Decision curve on public data only |
| Robustness 1: define data variations | Partly | Named in the model cards |
| Robustness 2: representative training data | Partly | Few countries and scanners |
| Robustness 3: evaluate robustness | Partly | Outside tests; wrong-picture gate |
| Explainability 1: define needs | Missing | |
| Explainability 2: evaluate explainability | Missing | |
| General 1: engage stakeholders | Missing | |
| General 2: data protection | Partly | [Data flow](data-flow.md); no impact assessment |
| General 3: measures against AI risks | Partly | Unsure answers, gate, warnings, checksums |
| General 4: evaluation plan | Partly | This page |
| General 5: comply with regulations | Missing | [Regulatory notes](regulatory-notes.md) |
| General 6: ethical issues | Partly | Never says there is no cancer; no ethics review |
| General 7: social issues | Partly | Ten languages, translations not reviewed by clinicians ([#64](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/64)) |

### DECIDE-AI

Reporting guideline for the early live evaluation of AI decision support, which is stage 3 (Vasey et al.,
*Nature Medicine*, 2022, [doi:10.1038/s41591-022-01772-9](https://doi.org/10.1038/s41591-022-01772-9);
[open copy](https://ora.ox.ac.uk/objects/uuid:f3d4d76c-cfc7-40dc-a5c3-4f3a460c5901)). Nothing can be reported
against it until there is a live study. What can be prepared now:

| AI-specific items | Ready | Still to define |
|---|---|---|
| Intended use, the AI system | [Intended use](intended-use.md), model cards | The care pathway it would sit in |
| Participants, implementation, ethics | | Patients and users, site setup, approval, consent |
| Safety and errors | [Risk register](risk-register.md) | How errors are defined, collected and reviewed; the stop rule |
| Human factors, support for intended use | Reading-first step exists | Usability testing, how users are trained |
| Modifications, data availability | Released, checksummed models | A change log tied to study dates |
| Human-computer agreement | The app counts model and reader against outcomes | How often clinicians change their mind after seeing the answer is not recorded |
