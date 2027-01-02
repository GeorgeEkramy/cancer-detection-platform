# Risk register

What can go wrong, what in the code stands against it, and what is left. It is a first register, written from the
code and the model cards. **It is not an ISO 14971 risk management file**, no clinician has reviewed it, and the
ratings are the maintainers' judgement, not measured probabilities.

**Left over:** High means do not rely on the function for care. Medium means a person has to check. Low means the
remaining harm is limited.

## Wrong or misleading answers

| ID | Hazard | Cause | What stands against it | Left over |
|---|---|---|---|---|
| C1 | A breast cancer is read as benign and follow-up is dropped | 4.3% of test cancers, 6.7% in Spain, 2.0% in Poland; 2 of 7 among BI-RADS 3 | "Not sure" answers (`ml/earlylight_ml/picture.py`); warning beside a benign answer (`frontend/src/components/Finding.tsx`); outcomes recorded | **High**. [#59](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/59) |
| C19 | A benign breast lump is read as malignant: worry, and a biopsy that was not needed | 8.6% on test patients and 6.9% in Spain, but 24% in Poland | "Not sure" answers; the answer says to see a doctor, never that it is cancer; optional own reading first | **High** where the check has not been measured locally |
| C2 | A brain lesion is read as "no tumour seen" | Metastases, lymphoma, stroke and abscess were never shown to the model; on the MOTUM metastases set version 2 called 29 of 38 glioma or meningioma and one "no tumour"; one slice only | The check is [withdrawn](model-card-brain.md#tested-on-other-hospitals) | None while it is withdrawn |
| C3 | Worse performance at another site | Other scanners and settings. Breast outlines fall from Dice 0.86 to 0.72; the brain check missed its limits on new hospitals twice (version 1 mostly gave no answer; version 2 called too many tumours away from the tumour and never named the pituitary type) and is withdrawn | Outside results published; wrong-picture gate (`ml/earlylight_ml/gate.py`) | **High** until checked at the site. [#66](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/66) |
| C4 | The brain scores are believed | BRISC numbers no patients; the outside set shares a source; scores on its own collections are near-perfect while new hospitals fail | Check [withdrawn](model-card-brain.md#tested-on-other-hospitals); said in the model card and README | Low |
| C5 | An answer for the wrong kind of picture | A photograph, X-ray or other scan is sent | A [kind-of-picture model](model-card-kinds.md) before each check; colour checks refuse grey pictures; each check's own refusal. A thyroid ultrasound still reaches the breast check about one time in three ([#117](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/117)), and 7% of dermoscope pictures still reach the phone-photo skin check ([#169](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/169)) | Medium |
| C18 | A cancer is read as benign because the picture is soft | A 1 pixel blur took the breast check from 6.7% to 20% missed at the unseen hospital | Pictures softer than 99% of validation pictures are refused (`ml/earlylight_ml/predict.py`); [measured](robustness.md) | **Medium**: heavy JPEG compression still doubles misses and is not caught |
| C16 | A skin cancer is read as benign and the spot is left | 2.7% on unseen patients, 27% on another kind of camera; harmless test spots mostly never biopsied | "Not sure" answers; warning beside a benign answer | **High** |
| C17 | The skin answer is wrong for darker skin, or swayed by a pen mark | Nine darker-skin test pictures; ink raises the chance given | Said in the [model card](model-card-skin.md) and on the results page | **High** for darker skin, Medium for ink |
| C6 | A wrong size is used | Poor outline, or wrong millimetres per pixel typed in | Size given in pixels until the clinician types the scale; asked to check with calipers | Medium |
| C7 | The clinician follows the answer against their own judgement | Automation bias | Optional reading first; outline and heat map; "not sure" | **High**: never studied |
| C8 | A survival figure is taken as a forecast for one person | Numbers look exact | Ranges, concordance for that cancer, warning when deaths are few | Medium |
| C9 | A partly filled survival form is read as being about this patient | A blank field takes the average of that cancer's patients | Only the answers given are listed as moving the estimate; checked by a test (`ml/tests/test_survival.py`) | Medium |
| C10 | The patient file misreads a size, lab value, date, stage or marker | Fixed rules on free text and on text read from photographs | The words each value came from; printed range preferred; asterisk on unknown units | Medium |
| C11 | Two tumours' facts are mixed in the brief | One patient, several cancers | Grouped by organ (`frontend/src/lib/patient/tumours.ts`); a notice | Medium: two cancers in one organ still share a section |
| C12 | A RECIST response is wrong | Lesions and non-target disease recorded by hand; organ is optional, so the two-per-organ limit is only checked when organs are named | Warnings on the first visit (more than five target lesions, too small, more than two named in one organ); the note asks to check sizes and non-target disease on the images | Medium |
| C13 | A report in another language is half read | Pathology rules read English, and common Arabic and Spanish wording (unmeasured); sizes English and Arabic | Fields shown with their words, so gaps are visible | Medium. [#61](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/61) |
| C14 | A warning sign or a button is mistranslated | Ten languages, not reviewed by clinicians who are native speakers | Tests require every string to be translated, which says nothing about quality | Medium. [#64](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/64) |
| C15 | Compression changes an answer | A picture over 4 MB is sent as JPEG (`frontend/src/lib/api.ts`) | Width and height are kept, so sizes stay true; the model reads a 256 pixel copy | Low; the effect on answers has not been measured |

## Privacy

| ID | Hazard | Cause | What stands against it | Left over |
|---|---|---|---|---|
| P1 | A patient's name is sent inside a picture | Text burnt into the pixels | Tip on the page to crop it; pictures never stored | Medium |
| P2 | A name is typed as a case label | Free text | Hint; encrypted; only the owner reads it | Medium: not enforced |
| P3 | A "de-identified" copy still identifies | Text in pixels or descriptions; dates and unique identifiers kept | Identifying tags and private tags written over (`frontend/src/lib/dicom.ts`); series likely to show a name in the pixels are marked, and their top can be blacked out; the page says what stays | Medium |
| P4 | Real patient data goes into the public demo | The demo is open to anyone | Demo saves nothing; example pictures offered | Medium: a picture checked is still sent |
| P5 | Audit entries keep usernames and addresses longer than needed | A log nobody prunes | Removed after 365 days, adjustable per deployment; only administrators read them all | Low: copies in database backups last as long as the backups |

## Integrity and operation

| ID | Hazard | Cause | What stands against it | Left over |
|---|---|---|---|---|
| S1 | A saved case or its FHIR report holds an answer no model gave | A changed or made-up request | Only a result the server signed for that account in the last day is kept | Low |
| S2 | Outcomes cannot be tied to the model that answered | A model is replaced | Each case records the model file; releases are versioned and checksummed | Low |
| S3 | A model file is changed | Tampering or a broken download | SHA-256 checked on download (`deploy/get_models.py`) and on load (`ml/earlylight_ml/predict.py`) | Low |
| S4 | Changing the server secret blanks case labels and stops authenticator codes and API keys | Their protection is derived from `EARLYLIGHT_JWT_SECRET` | Unreadable labels show blank rather than wrong | Medium: keep the secret safe; there is no rotation procedure |
| S5 | All visitors share one address limit | A host's proxy in front of the single container may hide visitors' addresses | Checked on the public demo: the audit log holds the visitor's address and a forged header is ignored | Low there; check again on any other host |
| S6 | One demo visitor uses up everyone's analyses | The demo is one account | Demo analyses are counted per visitor address | Low |
| S7 | The service is down when wanted | A single host that sleeps; no on-call | It is not offered for care | Low as long as that holds |
| S8 | A schema change breaks an existing database | Tables are created, not migrated | None | Medium: it bites at the first schema change |

Attacks and their tests are in the [threat model](security/threat-model.md).

## Keeping it up to date

A pull request that adds a function, changes what is answered or stored, or fixes a row here should edit this page.
Report a wrong or unsafe answer with the
[issue form](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/new/choose), **without any patient data**.
