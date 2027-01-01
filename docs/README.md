# EarlyLight documents

EarlyLight supports a clinician's judgement. It does not diagnose, it is not a medical device and no regulator has
approved it. These documents say what it is for, where data goes, what has been measured and what has not.

| Document | The question it answers |
|---|---|
| [Intended use](intended-use.md) | Who is each function for, and what must it not be used for? |
| [Product requirements](product-requirements.md) | Who are the users, what counts as done, and what is not built? |
| [Architecture](architecture.md) | What runs where, how a check is answered, what holds under load? |
| [Data flow](data-flow.md) | What leaves the device, what is stored, and for how long? |
| [Clinical data dictionary](clinical-data-dictionary.md) | What does every field mean, in which unit, with which limits? |
| [Validation plan](validation-plan.md) | What has been shown so far, what is missing, and what comes next? |
| [Protocol draft, breast](validation-protocol-breast.md) | What would one hospital measure, and what would count as a pass? |
| [Reference standard](reference-standard.md) | How was each label in the data established, as far as anyone says? |
| [References](references.bib) | BibTeX for every dataset and method used |
| [Results with intervals](results) | Every figure with its 95% interval, ROC and calibration points; drawn in [figures](figures) |
| [Datasets](datasets.md) | Which data, from where, under which licence, and how to get it? |
| [Damaged pictures](robustness.md) | What do blur, compression, poor light and grain do to the answers? |
| [Risk register](risk-register.md) | What can go wrong, what stops it, and what is still open? |
| [Regulatory notes](regulatory-notes.md) | Which rules would apply before real use? Not legal advice. |
| [Threat model](security/threat-model.md) | What could an attacker do, and which test covers it? |
| [Secure code review checklist](security/code-review-checklist.md) | What should a reviewer ask of a change? |

## Model cards

- [Breast ultrasound](model-card-breast.md)
- [Brain MRI](model-card-brain.md) (withdrawn)
- [Skin spot photograph](model-card-skin.md)
- [Colon tissue tile](model-card-colon.md)
- [Survival estimates](model-card-survival.md)
- [Kind of picture](model-card-kinds.md), which keeps each check to its own pictures

No cervix, thyroid, mammography, lymph node, dermoscope or mouth slide model is released. A
[cervical smear model](model-card-cervix.md), a [thyroid ultrasound model](model-card-thyroid.md), a
[mammogram model](model-card-mammogram.md), a [lymph node model](model-card-lymph.md), a
[dermoscope model](model-card-dermoscopy.md) and a [mouth slide model](model-card-mouth.md) were trained and held
back: none does well enough on pictures it had not learnt from.

## Elsewhere in the repository

[Security policy](../SECURITY.md) · [Contributing](../CONTRIBUTING.md) · [Changelog](../CHANGELOG.md) ·
[Getting help](../SUPPORT.md) · [Cloud deployment](../infra/README.md) · [Wiki pages](../wiki/Home.md)

## Keeping these true

The documents describe the code and are changed by pull request, like the code. Where a document and the code
disagree, the code is what happens: please [open an issue](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/new/choose).
A change that alters what is sent, stored, answered or claimed should change the document in the same pull request.
