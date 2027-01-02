# Changelog

All notable changes to EarlyLight are recorded here, in the format of
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- The RECIST 1.1 card in the patient file now lets each target lesion name the organ it is in (free text with
  suggestions of common organs) and warns when the first visit has more than two target lesions from one organ,
  ignoring case and extra spaces, as RECIST 1.1 requires. The organ is optional and shown beside the lesion in the
  printed list; the response itself is worked out as before. The made-up patients carry their organs (two liver
  lesions for the colon patient). All new text is in the nine other languages
  ([#254](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/254)).
- Studies from a hospital's DICOMweb archive ([#250](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/250)):
  when the server is configured with the archive's address (and optional bearer token, or username and password), the
  Check page offers **From hospital archive**. A signed-in clinician can search studies (QIDO-RS) by patient name,
  patient ID, accession number or date, then choose a study, series and image and bring one rendered picture (WADO-RS,
  PNG or JPEG) into the check. Only the configured archive is contacted, at addresses built from validated DICOM
  identifiers; redirects are refused and answers are size-limited. Search terms and identifiers travel in request
  bodies, not addresses; logs and audit rows record only that a search or import happened, never patient details or
  UIDs, and the picture is held in memory only. Off by default; accounts only, rate limited (60 a minute), all new
  text in the nine other languages. Tested with a stand-in archive in `backend/tests/test_dicomweb.py`, not yet with a
  live hospital PACS.
- Single sign-on with a hospital's OpenID Connect provider ([#248](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/248)):
  when the server is configured with the hospital's issuer, client, secret and callback address, the sign-in page
  offers **Sign in with hospital account**. Sign-in uses authorization code with PKCE and a short-lived signed state
  cookie; only the provider's signed ID token (asymmetric algorithms, issuer, audience, expiry, nonce) is accepted;
  the provider's subject is linked to a member account created on first visit, optionally only for verified email
  addresses of allowed domains; disabled accounts are refused and erasing an account removes its hospital link.
  All new text is in the nine other languages. The provider's settings are documented in `.env.example`, the
  [threat model](docs/security/threat-model.md) and [data flow](docs/data-flow.md).
- Training shows its progress while it runs: ten reports an epoch give the step, percent, running loss, seconds a
  step and time left in the epoch, and each epoch line adds the time it took and the time left in the run
  ([#243](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/243)). `--device cuda` refuses to start
  without a graphics card instead of training on the CPU, `--log FILE` saves every line shown, and
  `deploy/train_window.py` opens the run in a console window of its own on Windows, on the GPU.
- A second brain MRI model, taught from BRISC, Boston gliomas and Seoul meningiomas and healthy brains, was scored
  once on new hospitals with limits fixed before training ([#242](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/242)):
  it called a tumour on 39% of glioma-set slices away from the tumour and 12% of meningioma-set ones (limit 10%), and
  called 5.9% of London pituitary tumours "no tumour" (limit 5%) while never naming the pituitary type. Every figure
  is published in [`docs/results/brain-second.json`](docs/results/brain-second.json); the check stays withdrawn.
- The brain fetcher reads OpenNeuro runs that list notes without a scan, retries a refused range request, reads a
  packed scan with stray bytes after its gzip stream, and asks for sixteen pieces of a large archive at a time.
  New test sets: MOTUM gliomas and metastases, OpenNeuro olfactory groove meningiomas, and London pituitary patients
  no version had read.

### Changed

- The README's walkthrough video and its description were recorded again with the current app, now showing a study
  coming in from the hospital archive (a stand-in archive that `deploy/record_demo.py` starts itself), and
  `CONTRIBUTING.md` says which settings recording needs
  ([#252](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/252)).

## [1.4.0] - 2027-01-01

The brain MRI check is withdrawn: on scans from hospitals it had never seen, it mostly gave no answer. More checks were
tested and held back, and the README now shows the app working.

### Added

- A short video of the app in the README, recorded by `deploy/record_demo.py` so that it can be recorded again
  whenever the app changes ([#236](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/236)).
- A second dermoscope check, trained on 11,074 pictures, is **held back**: at Imperial College London it called 1.0% of
  cancers benign, but it answered "not sure" to 73% of Dr. Navarrete's harmless keratoses, over the 50% limit
  ([#168](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/168),
  [card](docs/model-card-dermoscopy.md#second-attempt-more-pictures-two-new-places)).
- A task can name sets to learn from only (`train_only`), so validation and test patients stay the same when pictures
  are added. Two dermoscope sets are listed by a pinned list in release `data-4`.
- Brain MRI of patients from three hospitals the model never saw (ReMIND, Zenodo 5945963, Figshare 27894084), and
  `python -m earlylight_ml.independent` to judge the brain check on each tumour type against limits fixed before any
  scan was downloaded ([#37](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/37)). Meningiomas, 89
  patients: 35% called "no tumour", reported as no fair test because that set comes without the skull.
- The breast check's machine-to-machine augmentation was compared on hospitals it never saw
  ([#66](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/66)): outlines gain 0.031 Dice when one
  hospital trains and another judges, but 0.006 with three sources together, and it misses the release rule, so the
  released model is unchanged ([card](docs/model-card-breast.md#tried-and-not-adopted)).
- A second lymph node model, trained with each tissue stain's strength varied, is **held back**: it misses more tumour
  than the first, and 63% of it on PatchCamelyon, a test set read for the first time
  ([#153](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/153),
  [card](docs/model-card-lymph.md#a-second-attempt-stain-colours-varied)).
- `earlylight_ml.train` can vary how strongly each tissue stain shows (`augment: stain`), and `earlylight_ml.fetch`
  reads PatchCamelyon's test tiles.
- The lymph node check's per-site calibration was studied (`python -m earlylight_ml.calibrate`): refitting its
  output on up to 1,600 of a hospital's own tiles does not keep missed tumour under 5% at both hospitals with
  "not sure" under 30%, so the check stays held back
  ([#153](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/153)).
- A draft protocol for validating the breast check on one hospital's consecutive patients, with proposed pass
  limits ([#65](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/65)).
- The one-page brief lets the doctor mark each value **checked against the report**; a mark belongs to the words
  the value was read from, and paper shows which values were checked
  ([#217](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/217)).
- The patient file records **non-target disease** at each follow-up (gone, still there, clearly worse), so RECIST 1.1
  is judged on all of it, and the printed brief says which visits had new or worse disease
  ([#213](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/213)).
- The mouth slide check was trained again with [ORCHID](https://zenodo.org/records/12636426) (150 numbered patients,
  normal lining included) and stays **held back**: it misses 1.3% of carcinomas on unseen ORCHID patients but 65% on
  unseen Brazilian ones and 61% on another laboratory's slides
  ([#193](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/193),
  [card](docs/model-card-mouth.md)).
- A mammogram check was trained again on nearly five times more pictures (CMMD with CDD-CESM, cropped to the breast) and
  tested on a second outside set from Cyprus. It reads elsewhere far better than before (AUC 0.89, up from 0.78) and is
  **held back**: it calls 43% of the Cyprus cancers benign and says "not sure" to 71% of the CMMD test pictures
  ([#133](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/133),
  [card](docs/model-card-mammogram.md)). A third attempt at 512 px validates better (mean AUC 0.86, from 0.80) and is
  held back too: it calls 51% of the Cyprus cancers benign.
- `earlylight_ml.train` can keep a pretrained encoder's batch statistics and add up gradients over several steps
  (`freeze_norm`, `accumulate`), for pictures too large for many at a time on a small card.
- **Try an example** on the Scan folders page: made-up scans from two visits and an ultrasound with a made-up name
  written into the picture, built in the browser, to see the sorting, the name removal and the cover without a disc
  ([#208](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/208)).
- Audit events, which hold names and addresses, are now removed after 365 days
  (`EARLYLIGHT_AUDIT_RETENTION_DAYS`) instead of being kept for ever
  ([#200](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/200)).
- DICOM pictures compressed with **lossless JPEG**, common in hospital archives, open in the check, decoded in the
  browser by a small decoder loaded only when such a file is chosen
  ([#198](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/198)).
- `earlylight_ml.confidence` also measures each dataset on its own wherever a side holds several, so a set the
  model fails on cannot hide behind a larger one it passes; a set of cancers only reports what was missed
  ([#196](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/196)).
- `earlylight_ml.fetch` can take a set that is too large to keep: scans from The Cancer Imaging Archive, MRI
  volumes, and single pictures out of very large zips are turned into the pictures a check reads as they arrive
  ([#194](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/194)).
- A mouth tissue slide check was trained on newly added patient-numbered data and **held back**: "not sure" to 66% of
  unseen Brazilian slides, and never "no carcinoma" on Egyptian ones. Found on the way: an outside set whose "normal"
  folder is mostly not mouth lining, and 16 pictures in an older set filed as both normal and carcinoma
  ([#191](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/191),
  [card](docs/model-card-mouth.md)).
- Naming the tissue of a colon tile with no tumour was tried twice and **held back**: right 86% and 82% of the time
  on tiles never learnt from, under the 90% bar ([#177](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/177),
  [card](docs/model-card-colon.md#naming-the-tissue-tried-twice-not-released)).
- BiomedCLIP and DINOv2 adapted with LoRA on the breast data (`earlylight_ml.compare --adapt`): both come close to
  the released network and neither beats it beyond chance ([#178](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/178)).
- `/metrics` counts what each check answers, refusals included, and times each check, so a change in the pictures
  being sent can be seen ([#179](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/179)).
- The released breast check measured at centres in Poland, a second country it never learnt from: 2 of 98 cancers
  called benign, but 24% of benign lumps called malignant, against 7% in Spain
  ([#183](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/183),
  [card](docs/model-card-breast.md#a-second-unseen-country)).
- What the breast check answers in Poland, by age and by breast tissue: no group is shown to fare worse, and the groups
  are too small to rule it out ([#186](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/186)).
- Calling a lesion's shape irregular from the model's outline was measured and **not added**: it agrees too little with
  radiologists ([#189](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/189)).
- `earlylight_ml.confidence --local` measures what re-fitting the thresholds on a site's own cases would give. In
  Poland it removed the false alarms only by answering "not sure" to half of the cases or more, so the app offers no
  such option ([#185](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/185)).

### Removed

- **The brain MRI check is withdrawn.** On the slice where each patient's tumour is largest it gave no answer for 34 of
  44 gliomas from Boston and 65 of 68 pituitary tumours from London, against a limit of half. Saved brain answers are
  marked "Check withdrawn" and the "How good is it" page says why
  ([#37](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/37),
  [card](docs/model-card-brain.md#tested-on-other-hospitals)).

### Fixed

- A reading given before the first picture was silently cleared when the picture was added
  ([#238](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/238)).
- On a slow connection a picture check gave up after 30 seconds, although the server would have answered. A request
  carrying a picture now has three minutes ([#232](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/232)).
- The Colab training notebook stopped at its last training step for seven of the ten tasks, which had no set of
  other pictures to learn to refuse ([#11](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/11)).
- A thyroid scan sent as a capture of the whole screen reached the breast check far more often than its
  model card said (42% of one collection, not 12%): the second look at the scan cut out of the screen undid the
  guard. That look is now stricter, and a screen of another organ gets none (#221).
- Training validated 32 pictures at once whatever their size, which ran a 2 GB card out of memory on 512-pixel
  pictures; it now takes twice the training batch.
- The glioma test set downloads: its outlines name no source series, so each is now matched to the post-contrast T1
  of its own study, and only pre-operative outlines count
  ([#206](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/206)).
- In the public demo, one visitor's reused refresh token no longer signs every other visitor out; the token is still
  refused, and real accounts still end every session
  ([#204](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/204)).
- A dataset download that slows to a crawl is dropped and taken up again where it stopped; before, a connection
  trickling a few kilobytes a second could hold `earlylight_ml.fetch` for hours
  ([#202](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/202)).
- The dataset link check asks a busy host again, so one brief server error no longer fails the monthly run.

## [1.3.0] - 2026-12-29

Uploads are guarded better, and every dataset can be fetched again by anyone.

### Added

- A dermoscope check with five answers, trained and **held back**: at unseen hospitals it calls 9.1% of cancers
  harmless ([#165](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/165),
  [card](docs/model-card-dermoscopy.md)). Its pictures are named by a pinned list in release `data-2`. A check with many
  answers can now decide harmless against the rest first (`harmless_first`).
- The breast check says when a lump's outline is taller than it is wide, a warning sign, with how often cancers and
  benign lumps had that shape in testing.
- A catalogue of every dataset with links, licences and sizes, a `--check` that asks each host whether it still serves
  its set (run monthly), and a Colab notebook that downloads them
  ([#163](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/163)). Two small label files whose publisher
  was not answering have a checksummed copy in release `data-1`.
- What blur, JPEG compression, poor light and grain do to each released check, with a command that reproduces it
  ([#159](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/159)).

### Fixed

- The phone-photo skin check turns away dermoscope pictures, which it never learnt: it had called 36 of 722 cancers in
  them benign, now 10 ([#169](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/169), release
  `models-6`).
- A download whose connection drops partway is picked up where it stopped, instead of failing.
- The breast check refuses a picture too blurred to read, and says so. A slight blur had raised cancers called benign
  at an unseen hospital from 7% to 20% ([#160](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/160),
  release `models-5`).

## [1.2.0] - 2026-12-29

The release to cite in research: every released figure now has an interval, a source and a way to reproduce it.

### Added

- 95% intervals, ROC and calibration points for every released picture check, computed from the released files, with
  charts in the README ([#149](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/149)).
- What each publisher says about how its labels were made, and BibTeX for every dataset and method.
- A wiki with diagrams, kept in `wiki/` and published by a workflow ([#151](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/151)).
- Downloading and preparing a sample of Camelyon17 lymph node tiles, split by hospital. A model was trained and is not
  released: at the second outside hospital it calls 15% of tumour tiles tumour-free
  ([#144](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/144)).

## [1.1.0] - 2026-12-28

### Added

- "Check a scan" opens DICOM files. The picture is taken out on the user's own device, so nothing else in the file is
  sent, and the file's pixel spacing fills in millimetres per pixel ([#138](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/138)).
- A small model names the kind of picture before a check reads it, and a refused picture comes with a button that
  switches to the check it belongs to ([#117](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/117), release `models-4`).
- Scan folders marks the series that may show the patient's name in the picture itself, and can black out the top of
  those pictures in the copies, with a preview: uncompressed pictures, and ordinary colour JPEG as most ultrasound
  machines write ([#125](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/125)).
- Pathology reports with Arabic or Spanish wording are read for type, grade, stage, lymph nodes, margins and
  receptors. Not measured: no labelled set of such reports is at hand ([#61](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/61)).
- The patient brief says which facts no paper states and when two reports give different values ([#113](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/113)).
- Two tools for judging a picture model: `earlylight_ml.elsewhere` scores it on a collection from somewhere else, and
  `earlylight_ml.shortcut` shows how far colour and brightness alone get. The released model cards give both.

- The kind-of-picture model is scored on thyroid ultrasound, liver ultrasound and mammograms from places it never
  learnt from; the strays it stopped before, it stops there too ([#121](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/121)).
- Code to train a mammography check from a Cairo collection (CDD-CESM); no model of it has been released
  ([#108](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/108)).

### Fixed

- The breast check no longer refuses captures of a whole scanner screen: a refused picture gets a second look with the
  scan cut out of it. On made-up screens, refusals went from 41% to none.
- The brain MRI check answered mammograms and liver ultrasound, and the breast ultrasound check answered thyroid
  ultrasound ([#117](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/117)). The first two are stopped; a thyroid ultrasound still reaches the breast check about one
  time in three.
- Under load the API stays well inside its memory limit, and quick requests no longer wait behind pictures: idle model
  threads do not spin, and each process works on two pictures at a time ([#127](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/127)).

### Trained and not released

Each of these failed on pictures from elsewhere, and its model card says how.

- Cervical smear: perfect on its own test pictures, it calls 95% of abnormal fields from another laboratory normal
  ([card](docs/model-card-cervix.md), [#141](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/141)).
- Thyroid ultrasound: on a second collection it calls 38% of cancers benign
  ([card](docs/model-card-thyroid.md), [#131](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/131)).
- Mammogram: "not sure" to 98.5% of pictures from a second collection
  ([card](docs/model-card-mammogram.md), [#133](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/133)).

## [1.0.0] - 2026-12-28

The first release. Live at <https://earlylight-cancer.vercel.app> with four picture checks: breast ultrasound, brain
MRI, skin spot photograph and colon tissue tile. It is not a medical device.

### Added

- A colon tissue tile check (tumour or not) with its model card (release `models-3`).
- Refusal thresholds for breast and brain fitted again: they turn away far fewer real pictures (brain, other
  collection: 20% to 11%; breast: about 1% to under 0.5%).
- Printing the patient file now gives the tumour-board pages: the brief, the lab trends and the RECIST 1.1 table
  with the sentence each size was read from ([#62](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/62)).
- A link from the one-page brief to recruiting trials on ClinicalTrials.gov for each tumour.
- Dataset registry that asks each host for the licence and stops when it differs from the publisher's
  ([#29](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/29)).
- Catalogue of 100 cancer types in ten groups ([#31](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/31)).
- Patient-file calculations: sizes from radiology reports, RECIST 1.1 response, one unit per lab test
  ([#30](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/30)).
- Image preparation that splits by patient and keeps near-copies together
  ([#32](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/32)).
- Clinical measures, temperature scaling and a conformal "not sure" answer
  ([#33](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/33)).
- Breast ultrasound model with lesion outline and model card
  ([#34](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/34)).
- Single-picture inference with measurement, heat map and refusal of the wrong kind of picture
  ([#35](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/35)).
- Brain MRI model with tumour outline and model card
  ([#38](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/38)).
- Code to train a skin-spot check that reads the photograph with the patient's answers
  ([#39](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/39)).
- Comparison with frozen BiomedCLIP and DINOv2 features
  ([#40](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/40)).
- Survival estimates for 33 cancer types ([#41](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/41)).
- API: picture checks, worklist, accounts with two-step sign-in and API keys, survival, FHIR reports
  ([#42](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/42)).
- Web app in ten languages, with the patient file processed on the device
  ([#43](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/43)).
- Warning-signs page for patients ([#44](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/44)).
- DICOM folders from several discs, with copies that do not name the patient
  ([#45](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/45)).
- Script that downloads the released models and checks their SHA-256
  ([#46](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/46)).
- Colab notebook for training a picture model; not yet run on Colab
  ([#50](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/50)).
- Audit of every page in a real browser in CI: WCAG 2.2 rules up to AAA, reflow, target size, focus and reading a
  picture of a report ([#47](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/47)).
- Container images and a compose stack with a proxy and three API replicas, a one-container image for hosting,
  Terraform for AWS, Azure and Google Cloud (never applied to a real account), a load test and a release workflow
  ([#51](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/51)).
- Code of conduct, support guide, changelog, issue forms for unsafe answers and clinician feedback
  ([#53](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/53)).
- Documents on intended use, data flow, clinical fields, validation, risks, regulation and security, under `docs/`.
- Four made-up patients that fill the patient file in one click
  ([#78](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/78)).
- Open thyroid ultrasound, liver ultrasound and Egyptian mammography sets in the dataset registry; no model uses them
  yet ([#82](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/82)).
- Code to train colon tissue and cervix smear checks; no model of either has been released
  ([#83](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/83)).
- Skin spot model, its model card, an example photograph and its results page
  ([#89](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/89)).

### Changed

- Two brain MRI sets meant as outside tests are excluded: they largely repeat the training set
  ([#36](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/36)).
- Contributing guide, security policy, pull request template and citation file rewritten for this project.
- Training reads pictures from disk as it needs them, so large sets train on a laptop with little memory
  ([#57](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/57)).
- Training can vary what differs between scanners (stretch, grain, depth gain, shadows, stains), switched on per
  check. The released models are unchanged
  ([#67](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/67)).

### Fixed

- The worklist kept whatever answer the browser sent. The server now signs each result and keeps only its own, and
  records which model file answered ([#91](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/91)).
- Colon and cervix cases broke the FHIR export before those checks had words
  ([#90](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/90)).
- A skin check could answer about a grey scan; colour checks now refuse grey pictures
  ([#85](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/85)).
- All visitors to the public demo shared one analysis limit
  ([#88](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/88)).
- A visit without sizes, such as a lab slip, no longer blocks the RECIST table
  ([#78](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/78)).
- A field left blank in the survival form now takes that cancer's average, not "none recorded"; for some cancers the
  old figure was tens of points off ([#75](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/75)).
- Large pictures were refused by the hosting service; they are now sent as JPEG at the same size in pixels
  ([#71](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/71)).
- The one-page brief could put one tumour's grade beside another's type when a patient had two cancers; it now has
  a section for each tumour ([#69](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/69)).
- Photos and scanned pages could not be read on the hosted pages, because the content security policy forbade
  WebAssembly ([#49](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/49)).
- Sentences quoted from a report as evidence were cut in the middle of words, and one code box was 43 pixels high
  ([#47](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/47)).

### Security

- Lint, CodeQL, secret scanning of the whole history and Dependabot on every change
  ([#28](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/28)).
- Bandit and a dependency audit of the server, with one recorded exception for a Pillow advisory that has no fix
  and is in code not used here ([#42](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/42)).
- Model files are loaded only when their SHA-256 matches
  ([#35](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/35),
  [#46](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/46)).
- Image and Terraform scans and a ZAP baseline on every change
  ([#51](https://github.com/GeorgeEkramy/cancer-detection-platform/pull/51)).

## Model files: models-3, 2026-12-28

Released as [models-3](https://github.com/GeorgeEkramy/cancer-detection-platform/releases/tag/models-3): the colon
tissue model, and new wrong-picture thresholds for breast and brain (same weights).

## Model files: models-2, 2026-12-28

Released as [models-2](https://github.com/GeorgeEkramy/cancer-detection-platform/releases/tag/models-2): the skin spot
model, its metadata and its wrong-picture gate.

## Model files: models-1, 2026-12-28

Released as [models-1](https://github.com/GeorgeEkramy/cancer-detection-platform/releases/tag/models-1): the breast
ultrasound and brain MRI models with their metadata and input checks, and the survival coefficients. Read the
[model cards](docs/model-card-breast.md) before using one.

[Unreleased]: https://github.com/GeorgeEkramy/cancer-detection-platform/compare/v1.4.0...main
[1.4.0]: https://github.com/GeorgeEkramy/cancer-detection-platform/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/GeorgeEkramy/cancer-detection-platform/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/GeorgeEkramy/cancer-detection-platform/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/GeorgeEkramy/cancer-detection-platform/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/GeorgeEkramy/cancer-detection-platform/releases/tag/v1.0.0
