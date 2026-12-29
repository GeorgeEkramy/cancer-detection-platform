# Intended use

## Status

EarlyLight is decision support under development. **It is not a medical device, no regulator has approved it, and it
has not been studied on patients going through a real clinic.** Its picture models have only been measured on public
data sets.

This page states what it is designed for. It is not a permission to use it in care: that needs the work in the
[validation plan](validation-plan.md) and the [regulatory notes](regulatory-notes.md).

## Functions

| Function | For | Takes | Gives | Must not be used for |
|---|---|---|---|---|
| Breast ultrasound check | A clinician who is already looking at the picture | One B-mode picture, PNG, JPEG or DICOM | Benign, malignant or "not sure", the probability, an outline and a heat map; or a refusal of the picture | Screening people without symptoms; deciding against a biopsy or follow-up; use by patients |
| Brain MRI check | A clinician who is already reading the scan | One T1-weighted slice | No tumour seen, glioma, meningioma, pituitary tumour or "not sure", with the same extras | Ruling a tumour out; screening; any other brain disease |
| Skin spot check | A clinician who is looking at the spot | One close-up phone photograph, and optionally where it is and what the patient noticed | Benign, precancer, malignant or "not sure", the probability and a heat map; or a refusal of the picture | Reassuring anyone that a spot is harmless; screening; use by patients; dermoscopy or scanner images |
| Colon tissue check | Someone who reads histology | One H&E-stained tile about 0.07 mm across | Tumour, no tumour or "not sure", the probability and a heat map; or a refusal of the picture | Diagnosing from a slide; grading, staging or margins; other organs; use by patients |
| Survival estimates | A clinician talking through outlook or planning follow-up | Kind of cancer and, where known, age, sex, stage, grade | Share alive and share without progression at 1, 3 and 5 years, with ranges | Choosing a treatment; saying what will happen to one person |
| Patient file | A clinician putting one patient's papers together | Report text, PDFs, photographs of lab slips | Sizes, a RECIST 1.1 calculation, lab trends, a timeline, pathology fields, a one-page brief | Replacing the reports; relying on a value without reading the words it came from |
| Scan folders | Someone sorting DICOM folders from several places | DICOM folders | A list by date, type and body part; copies with details written over | Certified de-identification |
| Worklist | A clinician keeping track of pictures checked | The answer, the clinician's own label and reading, later the outcome | A list, how often model and clinician were right, a preliminary FHIR report | A medical record |
| Warning signs | Patients and the public | Signs ticked on their own device | When to see a doctor and when to call for help | Finding out whether they have cancer. It never says there is none |
| Cancer list | Anyone | Nothing | 100 cancer types, and what the app can do for each | Clinical reference |

Code to train cervix smear, thyroid ultrasound and mammography checks exists. No model of them is released, so the app
does not offer their answers.

## Who the data came from

A model is only known to work on people and machines like the ones it was measured on.

- **Breast:** pictures from Brazil and Egypt for training, from one Spanish hospital as the outside test.
- **Brain:** public T1 slices without patient numbers. The scores are higher than the data can justify; read the
  [model card](model-card-brain.md#why-the-scores-flatter-it) first.
- **Skin:** phone photographs from one Brazilian programme, mostly older people with fair skin. Read the
  [model card](model-card-skin.md#read-the-headline-number-with-care) first.
- **Survival:** TCGA patients, mostly diagnosed between 1999 and 2013 and mostly in the United States.

The ultrasound and MRI sets record no age or ethnicity. The skin set records age, sex and skin type, with almost no
darker skin. No model has been checked for children.

## Human oversight

The clinician decides. The design is meant to keep it that way:

| What the app does | Where |
|---|---|
| Answers "not sure" when one class cannot be told from another | `ml/earlylight_ml/predict.py`, split conformal thresholds |
| Refuses a picture that does not look like the kind it was trained on | `ml/earlylight_ml/gate.py` |
| Refuses a breast ultrasound picture too blurred to read | `ml/earlylight_ml/predict.py` |
| Lets the clinician record a reading before seeing the answer (optional) | `frontend/src/pages/Check.tsx` |
| Shows the outline and the heat map, so that they can be checked | `frontend/src/components/ScanView.tsx` |
| Says next to a harmless answer what it does not rule out | `frontend/src/components/Finding.tsx` |
| Shows the words each value in the brief was read from | `frontend/src/components/Brief.tsx` |
| Keeps the outcome, so that answers can be checked against it | `backend/app/services/cases.py` |

None of this has been tested with clinicians. Whether people lean on the answer too much is an open question, listed
in the [risk register](risk-register.md).

## Uses we can foresee and do not support

- Using a "benign" answer to cancel a follow-up.
- Sending pictures that show a patient's name.
- Putting real patient data into the public demo at <https://earlylight-cancer.vercel.app>. It is for the example
  pictures and made-up data. The demo account saves nothing, but a picture you check is still sent to the server.
- Using the checks for an emergency. They are not built for one.
