# Contributing to EarlyLight

EarlyLight supports a clinician's judgement about cancer. A mistake here can reach a person, so the rules below are
stricter than in most projects. They are short.

**Never put patient data anywhere in this repository**: not in issues, pull requests, commits, test files,
screenshots or logs. That includes pictures with a name burned into them and reports with the name blanked by hand.
Use the bundled examples, open datasets named in [`datasets.json`](ml/earlylight_ml/datasets.json), or made-up text.

## Ways to help

| You are | Useful contributions |
|---|---|
| A clinician | Tell us what your day needs ([clinician feedback form](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/new?template=clinician_feedback.yml)), check the warning-sign wording and the translations, report an answer that is wrong or unsafe |
| A developer | Issues labelled [`good first issue`](https://github.com/GeorgeEkramy/cancer-detection-platform/labels/good%20first%20issue) or [`help wanted`](https://github.com/GeorgeEkramy/cancer-detection-platform/labels/help%20wanted) |
| A machine-learning engineer | Better tests of the existing models before new ones: see the [validation plan](docs/validation-plan.md) |
| Someone who reads another language | Fix a translation in `frontend/src/i18n/locales/` |
| Anyone | Accessibility problems, unclear wording, a dataset suggestion |

Questions and ideas that are not yet a task belong in
[Discussions](https://github.com/GeorgeEkramy/cancer-detection-platform/discussions). See [SUPPORT.md](SUPPORT.md).

## Set up

Python 3.12 or later (CI uses 3.13) and Node 26.

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[data,dev]"                      # add "train" only to train models (large download)
python deploy/get_models.py                       # the released models, checked against their SHA-256
uvicorn app.main:create_app --factory --app-dir backend   # API on http://127.0.0.1:8000/docs
cd frontend && npm ci && npm run dev              # web app on http://127.0.0.1:5173
```

## Run what CI runs

```bash
ruff check . && ruff format --check .
pytest --cov --cov-report=term-missing
bandit -r ml/earlylight_ml backend/app deploy
cd frontend && npm run lint && npm run typecheck && npm test && npm run build && npm audit --audit-level=high
```

Tests that need the training libraries (`torch`, `lifelines`, `pandas`) skip themselves when those are not
installed, and CI does not install them. If you change training code, install `".[train,dev]"` and run `pytest`
yourself, and say so in the pull request.

Train on the graphics card. On Windows,
`python deploy/train_window.py TASK --work DIR --out DIR` opens the run in its own console window and shows
progress during every epoch (step, percent, running loss, seconds a step, time left), also saved to
`<out>/train-<task>.log`. It always asks for the GPU (`--device cuda`), which stops with a plain sentence instead of
training on the CPU when no usable card is found; `--device cpu` is for tests only.

CI also builds the containers and runs `deploy/smoke_test.py` against them, and checks the Terraform
([how to run that](infra/README.md)).

## Where things live

| Path | What it holds |
|---|---|
| `ml/earlylight_ml/` | Dataset registry and download, preparation, training, export, inference, survival |
| `backend/app/` | FastAPI: `api/` routes and contracts, `services/` rules, `domain/` plain objects, `infrastructure/` database, rate limits, model loading, `core/` settings and security |
| `frontend/src/` | React app: `pages/`, `components/`, `lib/` (the patient-file and DICOM logic runs here, in the browser), `i18n/` |
| `deploy/` | Model manifest and download script, container images, proxy, end-to-end checks |
| `infra/`, `loadtest/` | Terraform for three clouds, load test |
| `docs/` | Model cards and [project documents](docs/README.md) |
| `wiki/` | The wiki's pages. Edit them here: a workflow copies them to the wiki tab and overwrites changes made there |

New code keeps to the same shape: the services do not import FastAPI or SQLAlchemy, concrete classes are chosen in
`backend/app/api/deps.py`, and anything a deployment may want to change is a setting in
`backend/app/core/config.py`, not a constant buried in a function.

Before a release that changes what the app shows, record the README's video again and commit both files.
The server needs the released models (`python deploy/get_models.py`), the built web app
(`cd frontend && npm run build`), `EARLYLIGHT_STATIC_DIR=frontend/dist`, `EARLYLIGHT_SIGNUP=true`, and the hospital
archive switched on at `EARLYLIGHT_DICOMWEB_URL=http://127.0.0.1:8765/dicom-web`: the script starts a small stand-in
DICOMweb archive on that port itself and stops with a message if the server was not given the matching address.

```bash
pip install playwright==1.65.3 imageio-ffmpeg && python -m playwright install chromium
python deploy/record_demo.py http://127.0.0.1:8000
```

## How a change gets in

1. Open an issue, or pick one. Say what the problem is and how we will know it is solved.
2. Branch from `main`: `feat/…`, `fix/…`, `docs/…`, `chore/…`.
3. Commit in small steps that each make sense on their own.
4. Open a pull request with `Closes #<issue>` and fill in the whole template. Reviewers use the
   [secure review checklist](docs/security/code-review-checklist.md).
5. `main` accepts only pull requests that are up to date with it and pass Lint, Test, Web, CodeQL (three
   languages), Bandit and the secret scan.

### Commit messages

A subject in the imperative, under 72 characters, then a blank line and a body that says **why** the change is
needed, **what** it does and **how it was checked**.

```
Refuse a picture larger than 25 million pixels before unpacking it

A small PNG can unpack to gigabytes. The size is now read from the header and
checked first. A test sends such a file and expects a 422 with a sentence.
```

## Rules for every change

- A dataset enters only with an open licence stated by its original publisher.
- All of one patient's data is on one side of every split.
- A model change states its measured results, how they were measured and where it fails, in the model card.
- Nothing may tell a person they do not have cancer, or advise a treatment.
- Every bug fix comes with a test that fails without it.
- Every sentence a person can see is translatable. The web tests fail if one of the nine non-English files lacks a
  string or has different placeholders; a Python test fails if a sentence the server can send is missing.
- Pages stay usable by keyboard and screen reader, with controls at least 44 pixels high.
- Never commit datasets, patient data, secrets or `.env` files.

## Adding a dataset

Open a [dataset suggestion](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/new?template=dataset.yml)
first. Only CC0, CC BY or an equivalent open licence can be used, as stated on the original publisher's page. A copy's
label proves nothing: the registry records what the publisher says, and the download stops if the host disagrees.

## Conduct, security and licence

Everyone here follows the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems privately as
[SECURITY.md](SECURITY.md) describes, never in an issue. Contributions are licensed under the [MIT licence](LICENSE).
