# Product requirements

What EarlyLight is for, for whom, and what counts as done. The status column describes the code on `main`. What each
function takes, gives and must not be used for is in [intended use](intended-use.md); this page does not repeat it.

## Problem

A cancer patient's file is scattered across discs, lab slips, pathology reports and several centres. Before anyone can
say whether treatment is working, somebody has to find the previous measurements, set them beside today's and apply the
response rules by hand. Meanwhile people with a worrying sign do not know whether it can wait.

## Users

| User | Their job | What they need from the product |
|---|---|---|
| Oncologist | Decide whether to continue a treatment | One page per patient: response, markers, pathology, what is missing |
| Radiologist or sonographer | Read a study and compare with earlier ones | A second read that says when it is unsure; sizes; scans sorted by date |
| Pathologist | Screen many tiles and write reports | A tile check that admits its limits; report fields with their source words |
| Dermatologist or general practitioner | Decide which spot is urgent | A triage aid that is honest about which pictures it can read |
| Patient or relative | Know whether to see a doctor | Warning signs in their own language, with no reassurance it cannot back |

No user has been interviewed or observed. These are assumptions to check with clinical partners.

## Requirements

"Done" means built and tested in code. It does not mean clinically validated: nothing here is.

### Picture checks

| ID | Requirement | Status |
|---|---|---|
| P1 | A check answers "not sure" when it cannot tell the classes apart | Done |
| P2 | A picture of the wrong kind is refused, and the right check is offered | Done |
| P3 | Every released model has a card with results on unseen cases and where it fails | Done |
| P4 | A model is offered only after it has been scored on a collection from somewhere else | Done; the brain check failed it on other hospitals' scans and is [withdrawn](model-card-brain.md#tested-on-other-hospitals) |
| P5 | DICOM, PNG and JPEG are accepted; nothing from a DICOM file but the picture leaves the device | Done |
| P6 | Volumes (3D MRI, CT) are read as volumes | Not built |

### Patient file

| ID | Requirement | Status |
|---|---|---|
| F1 | Reports and lab slips are read on the user's device | Done |
| F2 | Lab values of one test are converted to one unit, and flagged when no unit was found | Done |
| F3 | Every value in the brief can be traced to the words it was read from | Done |
| F4 | The brief says which facts no paper states and when two reports disagree | Done |
| F5 | Response is calculated by RECIST 1.1 from measurements the user can correct | Done |
| F6 | The same lesion is matched across studies from the images themselves | Not built |
| F7 | Reports in languages other than English are read | Arabic and Spanish wording, not measured ([#61](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/61)) |

### Work and records

| ID | Requirement | Status |
|---|---|---|
| W1 | Accounts with a second factor, roles and an audit trail | Done |
| W2 | A result keeps the model and version that gave it and cannot be altered by the client | Done |
| W3 | Outcomes can be recorded and compared with what the model and the clinician said | Done |
| W4 | Reports can be exported as FHIR | Done |
| W5 | Studies arrive from a hospital system over DICOMweb | Done: the Check page can search the hospital's DICOMweb archive (QIDO-RS) by patient name, patient ID, accession number or date, and bring one WADO-RS rendered picture (PNG or JPEG) into the check; the picture passes through server memory only, nothing is stored or logged, requests go only to the configured archive with redirects refused, and the feature is off until `EARLYLIGHT_DICOMWEB_URL` is set. Tested with a stand-in archive in `backend/tests/test_dicomweb.py`; not yet tried with a live hospital PACS |
| W6 | Single sign-on with a hospital's identity provider | Done for OpenID Connect providers: authorization code with PKCE, signed ID token checks (asymmetric keys, issuer, audience, expiry, nonce), a member account created on first visit, optional allowed verified email domains; SAML is not supported. Tested with a stand-in provider in `backend/tests/test_sso.py`; not yet tried with a real hospital provider |

### Quality

| ID | Requirement | Status and evidence |
|---|---|---|
| Q1 | WCAG 2.2 A, AA and AAA automated rules pass on every page | Done; [audited in CI](../.github/workflows/a11y.yml). No screen-reader user has tried it |
| Q2 | Ten languages, Arabic right to left | Done; no native-speaker review ([#64](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/64)) |
| Q3 | Common web attacks are handled and tested | [Security notes](security) |
| Q4 | No patient record is sent to an outside AI service | Done |
| Q5 | Data used for training is openly licensed | Done; checked at download against the registry |

## Not in scope

- Telling anyone they do not have cancer.
- Choosing a treatment.
- A patient-facing chat assistant.
- Survival predictions inside clinical workflow before they have been validated where they would be used.

## How success would be measured

None of these has been measured; each needs a partner.

| Measure | Why |
|---|---|
| Cancers answered "benign", with confidence intervals, on consecutive patients | The harm that matters most |
| Minutes to prepare one patient for a tumour board, with and without the patient file | The reason to adopt it |
| Share of extracted values a clinician had to correct | Whether the reading saves time or moves it |
| How often a clinician changed a correct reading after seeing a wrong answer | Over-reliance |

The order of clinical evidence, and what stops each stage, is in the [validation plan](validation-plan.md). Open risks
are in the [risk register](risk-register.md), fields in the [data dictionary](clinical-data-dictionary.md), and what a
regulator would ask for in the [regulatory notes](regulatory-notes.md).
