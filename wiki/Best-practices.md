# Best practices this project keeps

The rules, why each one exists, and where to see it. Several were learnt by breaking them here first.

**On this page:** [Machine learning](Best-practices.md#machine-learning) · [Medical safety](Best-practices.md#medical-safety) ·
[Software design](Best-practices.md#software-design) · [Under load](Best-practices.md#under-load) · [Security](Best-practices.md#security) · [Testing](Best-practices.md#testing) ·
[GitHub workflow](Best-practices.md#github-workflow) · [Accessibility and languages](Best-practices.md#accessibility-and-languages) · [Cloud](Best-practices.md#cloud) ·
[What we do not do yet](Best-practices.md#what-we-do-not-do-yet)

## Machine learning

### A model has to earn its release

```mermaid
flowchart TB
  data["Openly licensed data"] --> look{"Does colour alone<br/>solve it?"}
  look -->|yes| stop["Stop. Find other data"]
  look -->|no| train["Train, choose on validation"]
  train --> first{"Holds at a first<br/>outside source?"}
  first -->|no| fix["Change something"] --> train
  first -->|yes| frozen["Freeze every choice"]
  frozen --> second{"Passes the bar<br/>written beforehand?"}
  second -->|no| held["Held back,<br/>with a card saying why"]
  second -->|yes| out["Released with checksum,<br/>model card, intervals"]
```

### Three kinds of data, three jobs

| Data | Used for | Never used for |
|---|---|---|
| Validation: other patients, same sources | Best epoch, temperature, "not sure" thresholds | Reporting |
| A source for choices, where there is one | Deciding what helps the model travel | The final claim |
| Test and outside sources | One honest report | Any choice |

### One outside hospital is not enough

The [lymph node model](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/model-card-lymph.md)
looked ready after its first outside hospital. The second one showed it was not. Tumour tiles called tumour-free, in
percent, where the limit was 5:

```mermaid
xychart-beta
  title "Lymph node model: tumour called tumour-free (%)"
  x-axis ["Own test", "Outside hospital 1", "Outside hospital 2"]
  y-axis "percent" 0 --> 20
  bar [3.7, 1.6, 15.3]
```

### Look for the shortcut first

![Each model against colour and brightness alone](https://raw.githubusercontent.com/GeorgeEkramy/cancer-detection-platform/main/docs/figures/colour-alone.svg)

A regression that sees only colour is quick to fit, and can show that a data set cannot teach anything before hours go
into training on it. [More](Shortcut-learning.md).

### Say how sure you are

![AUC with 95% intervals](https://raw.githubusercontent.com/GeorgeEkramy/cancer-detection-platform/main/docs/figures/auc.svg)

- **For each case:** a calibrated probability, "not sure", and refusal of the wrong kind of picture.
- **For each figure:** a 95% interval, and what was resampled to get it. [Results](Results.md).

### Mistakes to avoid, from this repository

| Mistake | What happened here | The rule now |
|---|---|---|
| Trusting a test split of one source | Cervical smear: AUC 1.000 at home, 95% of abnormal fields missed elsewhere | No release without an outside source |
| Trusting a copy's licence label | A copy marked "public domain" of a source that forbids commercial use | Read the original publisher's statement |
| Treating a new collection as independent | 54% of one brain collection's pictures were near-copies of another's | Match near-copies before using one as a test |
| Splitting pictures instead of patients | Near-identical pictures fall on both sides | Group by patient, then by near-copy |
| Matching tiles as if they were photographs | Bare fat merged 18 patients into one | Group tiles by patient only |

## Medical safety

```mermaid
flowchart LR
  a["Model says malignant"] --> x["Look at the outline and heat map,<br/>work up as usual"]
  b["Model says benign"] --> y["Never a reason to drop<br/>follow-up or a biopsy"]
  c["Not sure"] --> z["Carry on as if<br/>there were no model"]
  d["Picture refused"] --> z
```

- No screen says a person does not have cancer, and none advises a treatment.
- A clinician can record their own reading **before** seeing the model's.
- Each hazard is in the
  [risk register](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/risk-register.md) with what
  stands against it and what is left.

## Software design

```mermaid
flowchart TB
  routes["api/routes<br/>HTTP only"] --> services["services<br/>the rules"]
  services --> ports["domain/ports<br/>interfaces"]
  infra["infrastructure<br/>SQL, Redis, models"] --> ports
  deps["api/deps.py<br/>picks the concrete classes"] -.-> infra
  deps -.-> services
```

| Principle | Where it shows |
|---|---|
| Single responsibility | Routes speak HTTP, services decide, repositories store |
| Open for extension | A new picture check is mostly entries in tables: `tasks.json`, the data registry, its words |
| Substitutable | Rate limits kept in memory, the database or Redis behind one interface |
| Small interfaces | `domain/ports.py` holds what services call, and no more |
| Depend on abstractions | Services import no web framework and no database library |

Settings come from the environment with types and bounds, and production refuses to start without its secrets.

## Under load

```mermaid
flowchart LR
  c["Callers"] --> n["nginx<br/>edge rate limit,<br/>least connections"]
  n --> a1["API 1"]
  n --> a2["API 2"]
  n --> a3["API 3"]
  a1 & a2 & a3 --> r[("Redis<br/>shared counters")]
  a1 & a2 & a3 --> d[("PostgreSQL")]
```

| Limit | Default |
|---|---|
| Other routes, each account or address | 300 a minute |
| Picture checks, each account with its API keys | 30 a minute |
| Sign-in | 10 a minute |
| Sign-up | 5 an hour |
| Hospital archive searches and pictures, each account | 60 a minute |
| Tries at a six-digit code | 20 a day |
| Request body | 6 MB |

- Limits use a moving window. If the shared store cannot be reached, each process keeps limiting on its own instead of
  letting everything through.
- Each process gives the models two pictures at a time, so memory does not grow with the number of callers.
- A replica that cannot be reached is passed over. A picture check already sent to one is not sent twice.

Picture checks a second with 30 callers (middle of two runs, [details](Operations.md)):

```mermaid
xychart-beta
  title "Picture checks a second"
  x-axis ["1 replica", "3 replicas"]
  y-axis "checks a second" 0 --> 12
  bar [3.45, 9.4]
```

## Security

| OWASP Top 10 (2021) | What is done |
|---|---|
| Broken access control | Every query filtered by owner on the server, administrators included, with tests |
| Cryptographic failures | Argon2id, refresh tokens stored hashed, case labels encrypted |
| Injection, cross-site scripting | Bound parameters only, text-only rendering, strict Content-Security-Policy |
| Insecure design | A threat model that names the test behind each defence |
| Security misconfiguration | No API docs in production, containers not root |
| Vulnerable components | Dependency audits, Dependabot, actions and images pinned by hash |
| Authentication failures | Rate limits, single-use refresh tokens, optional second factor |
| Integrity failures | Models are data only (ONNX, JSON), SHA-256 checked; images carry an SBOM and provenance |
| Logging failures | An audit log of sign-ins and changes, without passwords or tokens |
| Server-side request forgery | The server makes no outgoing web request |

More in [Security](Security.md).

## Testing

```mermaid
pie showData
  title Automated tests, December 2026
  "Python: API, rules, ML" : 199
  "Web: screens, patient file" : 81
  "Terraform: three clouds" : 17
```

- Continuous integration runs them all, except the few that need the training libraries, and then an end-to-end check
  against three replicas. Python coverage there is about 85%.
- The accessibility audit uses a real browser when the screens change. The load test runs when it is asked for.
- A bug fix comes with a test that fails without it.

## GitHub workflow

```mermaid
gitGraph
  commit id: "main"
  branch feature
  commit id: "one step"
  commit id: "its test"
  checkout main
  merge feature id: "pull request"
  commit id: "release" tag: "next version"
```

- A change starts as an issue with a "done when" list and ends as a pull request that closes it.
- `main` accepts a change only when it is up to date and Lint, Test, Web, CodeQL (three languages), Bandit and the
  secret scan pass. This holds for administrators too, and force-pushes are off.
- Commit messages say why, what and how it was checked.
- Releases follow semantic versioning with a changelog, and a tag publishes the container images.

## Accessibility and languages

- Every page is audited against WCAG 2.2 A, AA and AAA rules: 44 px targets, visible focus and no sideways scrolling at
  320 px, light and dark, left to right and right to left.
- Ten languages. A test fails if a sentence is missing from one. Clinicians who are native speakers have **not**
  reviewed them ([#64](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/64)).
- No screen-reader user has tried it.

## Cloud

Terraform for AWS, Azure and GCP, each tested against a mocked cloud, linted with tflint and scanned with Checkov. None
has been applied to a real account: treat them as reviewed plans, not proven deployments.

## What we do not do yet

| Gap | Why it matters |
|---|---|
| No job queue | Under heavy load answers slow down before they are refused |
| No SAML single sign-on | OpenID Connect sign-in is supported; a hospital with a SAML-only identity provider would need another connector |
| DICOMweb tested only against a stand-in | The hospital archive client is tested with a fake archive; a live hospital PACS may differ in its QIDO-RS and WADO-RS answers |
| Python dependencies not locked | Builds can differ slightly over time |
| No independent penetration test or certification | Needed before real patient data |
| No prospective or reader study | Needed before any clinical claim |

---

Next: [Glossary](Glossary.md)
