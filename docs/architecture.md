# Architecture

How EarlyLight is put together, for someone about to change it or to run it. What it is for is in
[intended use](intended-use.md); where data goes is in [data flow](data-flow.md).

## What runs where

```mermaid
flowchart LR
  subgraph browser["Browser (the clinician's device)"]
    pages["React pages"]
    local["Patient file, pathology reading,<br/>scan folders, text from photos<br/>nothing here is uploaded"]
  end
  subgraph server["API (FastAPI)"]
    routes["Routes"] --> services["Services"]
    services --> ports["Interfaces"]
    models["ONNX models, loaded at start"]
    services --> models
  end
  db[("PostgreSQL<br/>accounts, cases, limits, audit")]
  releases["GitHub releases<br/>model files"]
  pages -- "one picture, or a few fields" --> routes
  ports --> db
  releases -- "downloaded and checksum-checked<br/>when the image is built" --> models
```

The split is deliberate. Anything that needs a patient's papers runs in the browser. About a patient, the server is
sent only what a model needs: a picture (for a skin spot, also the patient's answers), or the kind of cancer, age,
sex, stage and grade for the survival estimate. A worklist case is the one thing it keeps about them.

## One picture check

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant K as Kind model
  participant C as Check model
  B->>A: POST /api/v1/analyse/{check}, the picture as the body
  A->>A: size limit, host and security headers
  A->>A: sign-in or API key, then the rate limit for this person
  A->>A: only a real PNG or JPEG, size read before any pixel is unpacked
  A->>K: what kind of picture is this?
  alt not this check's kind
    A-->>B: "other kind", and the check that does read it
  else
    A->>C: the picture
    C->>C: refuse if unlike its training pictures
    C-->>A: chances, outline, heat map
    A-->>B: answer or "not sure", with a signed receipt
  end
```

The picture is read in memory and never written. The **receipt** is the server's signature over what the model said
and which version said it. A case can only be saved with one, so a saved answer is one the model gave.

## Code

```text
backend/app/
  api/routes/        HTTP: read the request, call a service, shape the answer
  api/deps.py        the one place concrete classes are chosen
  services/          the rules: sign-in, cases, keys, analysis, FHIR
  domain/            entities and the interfaces services depend on
  infrastructure/    SQL repositories, rate limiters, model loading
  core/              settings, errors, tokens and encryption, logging
  middleware.py      body limit, security headers, request log and metrics
ml/earlylight_ml/    data preparation, training, and the code that runs a model
frontend/src/        pages, components, translations; lib/patient/ reads the papers
```

Services depend on the interfaces in `domain/ports.py`, not on SQL. From the training package the server uses only
what runs a model, the survival estimate and the cancer list: it installs neither PyTorch nor scikit-learn.

## Models

Models are files in [releases](../../../releases), not in git. `deploy/models.json` lists each with its size and
SHA-256, and `deploy/get_models.py` refuses one that does not match. A check is installed when its folder holds a
model and a description of it; the app offers only installed checks. Before an answer leaves, three things can hold it
back: the [kind model](model-card-kinds.md), the check's own refusal, and a probability too close to call ("not
sure"). The limits for the last two are chosen on validation pictures and stored beside the model.

## Guarding the service

| Risk | What stands against it |
|---|---|
| Guessed passwords | 10 sign-in tries a minute for each address; Argon2; optional second factor |
| Forged single sign-on | Only the hospital provider's signed ID token (asymmetric keys, issuer, audience, expiry, nonce); signed state cookie, short-lived, `SameSite=Lax`; PKCE; https endpoints in production |
| Hospital archive (DICOMweb) | Only the configured archive, https in production; addresses built from validated identifiers; redirects refused; answers size-limited; only PNG or JPEG pictures accepted; patient details and identifiers kept out of logs and audit rows |
| One caller taking everything | 30 checks a minute for each account, its API keys included |
| Huge or hostile uploads | Body limit before routing, pixel count before decoding |
| Stolen database | Case labels and second-factor secrets encrypted with a key outside it |
| Injection, cross-site scripting | SQL only through SQLAlchemy; React escapes text; a strict content security policy |
| Forged results | Signed receipts, with their own audience, so they cannot sign anyone in |

The [threat model](security/threat-model.md) names the test behind each.

## Watching the models

`/metrics` also counts what each check answers (`earlylight_answers_total`) and times it
(`earlylight_inference_seconds`). A check cannot know it is wrong, but a new scanner, camera or laboratory usually
shows first as more doubt and more refused pictures.

| To see | PromQL |
|---|---|
| Share answered "not sure", by check, over a day | `sum by (check) (rate(earlylight_answers_total{answer="unsure"}[1d])) / sum by (check) (rate(earlylight_answers_total[1d]))` |
| Share of pictures refused | `sum by (check) (rate(earlylight_answers_total{answer=~"other_kind\|blurred"}[1d])) / sum by (check) (rate(earlylight_answers_total[1d]))` |
| Slowest answers, 95th percentile | `histogram_quantile(0.95, sum by (check, le) (rate(earlylight_inference_seconds_bucket[5m])))` |

Compare the shares with what the model card measured, and with your own first weeks. A change says something is
different, not what: look at the pictures, and compare the clinicians' readings on the worklist. The counts are per
process and hold nothing about a person or a picture. The single-container public demo does not serve `/metrics`.

## Running it, and under load

| Where | Shape | Rate limits counted in |
|---|---|---|
| The live demo (Vercel) | One container serving pages and API, Neon PostgreSQL | the database |
| `docker compose up` | nginx, three API replicas, PostgreSQL, Redis | Redis |
| `infra/` (AWS, Azure, GCP) | Terraform; validated in CI, never applied to a real account | see each stack |

The API keeps no session state, so replicas can be added. What limits throughput is the model: it runs on the
processor, off the event loop, inside the request. Each process gives the models two pictures at a time
(`EARLYLIGHT_INFERENCE_SLOTS`) and the others wait their turn, so memory does not grow with the number of callers and
quick requests are not held up. There is **no job queue**, so a caller waits for the answer and heavy load shows up as
slower answers, then rate limits. A queue and a separate model service would be the next step
if checks took seconds or came in batches. `deploy/smoke_test.py` checks a running stack end to end, and the live demo
is checked with it after each deployment.
