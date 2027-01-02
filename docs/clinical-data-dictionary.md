# Clinical data dictionary

Every clinical field the app takes or gives. The sources of truth are `backend/app/api/schemas.py`,
`ml/earlylight_ml/tasks.json` and `frontend/src/lib/`.

## Picture check

`POST /api/v1/analyse/{check}`: the picture is the body of the request.

### Sent

| Field | Type | Rules |
|---|---|---|
| `check` | `breast`, `brain`, `skin`, `colon` or `cervix` | Only installed models answer. Breast, skin and colon are the released ones; brain is withdrawn |
| picture | PNG or JPEG | At least 64 pixels on each side, at most 25 million pixels, 6 MB body. Turned upright from its EXIF data. The web page takes files up to 20 MB and sends one over 4 MB as JPEG with the same width and height |
| `X-Answers` header (skin only) | JSON, at most 300 characters | All optional: `age` 0 to 120; `region` one of 14 body parts; `itch`, `grew`, `hurt`, `changed`, `bleed`, `elevation` true or false |

### Returned

| Field | Meaning |
|---|---|
| `answer` | A class of the check, `unsure`, or `other_kind` (the wrong sort of picture: everything else is then empty) |
| `probability` | Probability of anything but the harmless class: malignancy (breast), any of the three tumours (brain) |
| `probabilities` | One per class, after temperature scaling |
| `lesion.long`, `lesion.short` | Longest diameter and the one across it, in **pixels of the uploaded picture**. Absent if nothing was outlined |
| `lesion.ends` | The end points of those two lines |
| `outline`, `heat` | PNG pictures whose transparency is the shape, and what pushed the answer |
| `width`, `height` | Size of the picture as read |
| `reason` | `blurred` when a picture was refused for being too soft to read, not for its kind |
| `receipt` | This result signed by the server, good for a day, to keep it on your worklist. Absent for a refused picture |

| Check | Classes, harmless first |
|---|---|
| `breast` | `benign`, `malignant` |
| `brain` | `no_tumor`, `glioma`, `meningioma`, `pituitary` |
| `skin` | `benign`, `precancer`, `malignant` |
| `colon` (no model) | `no_tumor`, `tumor` |
| `cervix` (no model) | `normal`, `abnormal` |

`unsure` means the set of classes that cannot be ruled out holds none, or more than one. Millimetres are never
returned: the page multiplies pixels by a millimetres-per-pixel figure the clinician types (0.01 to 10).

## Survival estimate

`POST /api/v1/outlook`

| Field | Values | If left blank |
|---|---|---|
| `type` | A TCGA code, such as `BRCA` or `LUAD`: 33 types | Required |
| `age` | 0 to 120 years | The average of that cancer's patients |
| `sex` | `female`, `male` | The average of that cancer's patients |
| `stage` | `I`, `II`, `III`, `IV` | The average of that cancer's patients |
| `grade` | `G1` to `G4` | The average of that cancer's patients |

With only the cancer given, the answer is for its average patient: the one with average features, which is not the
same number as the average survival of all patients with that cancer.

For `OS` (alive) and `PFI` (no progression):

| Field | Meaning |
|---|---|
| `years`, `survival` | 1, 3 and 5 years after diagnosis, and the share at each |
| `low`, `high` | The middle 95% of 100 refits on resampled patients |
| `curve` | The share month by month |
| `inputs` | Hazard ratio of each answer given, against the average patient with that cancer |
| `patients`, `events` | How many patients of this cancer the estimate rests on, and how many had the event |
| `concordance` | How well patients of this cancer were put in order in the test; empty if too few events |

## Worklist case

Sent to keep a result: `title`, `receipt` and, optionally, `reading`. `task`, `answer`, `probability` and `model` are
read from the receipt.

| Field | Rules |
|---|---|
| `task` | The check |
| `title` | Your own label, 1 to 80 characters, no control characters, `<` or `>`. A study or bed number, never a name (asked for, not enforced) |
| `answer` | A class of the check, or `unsure` |
| `probability` | 0 to 1 |
| `reading` | The clinician's own answer, given before seeing the model's. Optional |
| `outcome` | What pathology or follow-up showed, a class of the check. Added later |
| `model` | The start of the SHA-256 of the model file that answered |
| `created_at` | Set by the server |

The server keeps only a result it signed for that account in the last day. An account holds at most 500 cases, listed
with those still without an outcome first, then by probability.

### Agreement

Counted over your cases with a known outcome, for the model and for your own reading:

| Count | Meaning |
|---|---|
| `cases` | Cases with an outcome and an answer |
| `right` | Answer equals outcome |
| `unsure` | Answered "not sure" |
| `missed` | Said harmless, and it was not |
| `to_find` | Outcomes that were not harmless |

### FHIR export

`GET /api/v1/cases/{id}/fhir` returns a FHIR R4 `DiagnosticReport` in words, with no terminology codes beyond the
category.

| FHIR element | Value |
|---|---|
| `status` | `preliminary`, always |
| `category` | `RAD` (HL7 v2-0074) |
| `code.text` | "Breast ultrasound decision support", and so on |
| `identifier` | Your label, typed "Worklist label". It is not a patient identifier |
| `effectiveDateTime`, `issued` | When the case was saved |
| `contained` Observation | The model's probability |
| `conclusion` | The answer in words, your reading and outcome if present, and "Software decision support, not a diagnosis." |

## Patient file

Worked out in the browser from the text of the reports. Nothing here is sent or kept.

### Laboratory tests

One unit per test. The range printed on the slip is used; the usual adult range below is used only when the slip
prints none. These ranges do not allow for sex or age. A value whose unit is missing or unknown is marked with an
asterisk.

| Test | Unit | Usual range | Also read |
|---|---|---|---|
| CEA | ng/mL | up to 5 | µg/L |
| CA 125 | U/mL | up to 35 | kU/L, IU/mL |
| CA 19-9 | U/mL | up to 37 | kU/L, IU/mL |
| CA 15-3 | U/mL | up to 30 | kU/L, IU/mL |
| AFP | ng/mL | up to 10 | µg/L; IU/mL × 1.21 |
| PSA (total) | ng/mL | up to 4 | µg/L |
| β-hCG | mIU/mL | up to 5 | IU/L |
| LDH | U/L | 140 to 280 | IU/L |
| Haemoglobin | g/dL | 12 to 17.5 | gm/dL; g/L × 0.1; mmol/L × 1.611 |
| White cells | 10^9/L | 4 to 11 | 10^3/µL; per µL ÷ 1000 |
| Neutrophils | 10^9/L | 1.5 to 7.5 | 10^3/µL; per µL ÷ 1000 |
| Platelets | 10^9/L | 150 to 450 | 10^3/µL; per µL ÷ 1000 |
| Creatinine | mg/dL | 0.6 to 1.3 | µmol/L ÷ 88.4 |
| ALT | U/L | 7 to 56 | IU/L |
| AST | U/L | 10 to 40 | IU/L |
| ALP | U/L | 44 to 147 | IU/L |
| Bilirubin | mg/dL | 0.1 to 1.2 | µmol/L ÷ 17.1 |
| Calcium | mg/dL | 8.6 to 10.3 | mmol/L × 4.008 |

Haemoglobin, white cells, platelets, creatinine and calcium are also found by their Arabic names.

Lines about urine, free PSA, ratios, ionised, direct or indirect values, HbA1c and binding proteins are skipped.

### RECIST 1.1

The clinician assigns each size found to a target lesion, says whether it is a lymph node (short axis) and, if they
wish, names the organ it is in, whether there are new lesions, and how non-target disease has done: gone, still there
or clearly worse. A visit whose papers hold no sizes is left out of the table, unless one of these was recorded for it.

| Response | Rule, on the sum of target lesions |
|---|---|
| Progression | New lesions, clearly worse non-target disease, or a rise of at least 20% **and** 5 mm from the smallest sum |
| Complete | Every target lesion gone, every node under 10 mm, and no non-target disease recorded as still there |
| Partial | A fall of at least 30% from the first visit |
| Stable | None of the above |

The app warns about a first visit with more than five target lesions, a lesion under 10 mm or a node under 15 mm,
and more than two target lesions given the same organ (ignoring case and extra spaces). The organ is optional, so
the two-per-organ limit is only checked where organs were named; an unnamed lesion still counts toward the five.
Non-target disease left "not recorded" is taken as none. Warnings do not stop the response being worked out.

### Timeline, pathology and brief

| Item | Values |
|---|---|
| Event kinds | scan, biopsy, surgery, drug, radiation, dose change. Dates written as numbers are read day first unless that is impossible |
| Pathology fields | histology, grade `G1` to `G4`, T, N, M, overall stage, lymph nodes (positive/examined), margins (clear or involved) |
| Markers | ER, PR, HER2, EGFR, ALK, KRAS, BRAF, PD-L1, IDH1, MGMT, MSI/MMR, p53, p16, Ki-67, Gleason |
| Brief | One section per tumour, grouped by the organ the report names; a report that calls a tumour metastatic is listed apart |

The pathology reader is measured on English reports; it also reads common Arabic and Spanish wording, unmeasured.
Measured sizes are read from English and Arabic ones.

## Audit events

`registered`, `login`, `login_failed`, `demo_login`, `refresh_token_reuse`, `password_changed`, `password_reset`,
`reset_failed`, `recovery_code_replaced`, `two_step_on`, `two_step_off`, `api_key_created`, `api_key_revoked`,
`user_created`, `user_enabled`, `user_disabled`, `account_deleted`, `case_saved`, `outcome_added`, `case_deleted`.

Each holds the time, the username, a short detail such as a case number, and for sign-in events the address.
