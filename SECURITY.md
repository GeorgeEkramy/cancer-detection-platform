# Security policy

EarlyLight handles pictures of people's bodies and records of suspected cancer. Reports are welcome and taken
seriously.

## Report a vulnerability privately

Use GitHub's private vulnerability reporting:
**[Report a vulnerability](https://github.com/GeorgeEkramy/cancer-detection-platform/security/advisories/new)**
(also under the repository's **Security** tab). Only the maintainer sees the report.

Do **not** open a public issue, discussion or pull request for a security problem. **Never attach real patient
data**, even to show that something leaks: describe it, or reproduce it with made-up data.

Please include:

- what an attacker could do, and who would be harmed;
- the steps to reproduce it, and the version or commit;
- for a model or file-handling problem, a made-up file that shows it.

## What to expect

| Step | When |
|---|---|
| First reply | Within 7 days |
| Assessment: confirmed or not, and how severe | Within 14 days |
| Fix or mitigation | As soon as it can be done safely; you are told the plan |
| Public advisory | After a fix is out, crediting you if you wish |

This is a project with one maintainer, so these are aims rather than a contract. There is no bug bounty.

## In scope

What the app defends against, and which test covers each defence, is in the
[threat model](docs/security/threat-model.md).

- Reading or changing another account's cases, keys or audit entries.
- Getting around sign-in, two-step sign-in, rate limits, API-key restrictions or the shared demo's restrictions.
- A picture, document, DICOM file or request that runs code, reads server files or takes the service down cheaply.
- Patient text, pictures or answers leaving the browser when the app says they stay, or being written to a log.
- Identifiers surviving in the "sorted copies" of a DICOM folder that the app says it removes.
- A way to load a model file other than the released, checksum-verified one.
- Secrets in the repository or its history.

## Out of scope

- A name burned into the pixels of a scan: the app says it cannot remove it.
- Reports from automated scanners with no demonstrated impact, and missing headers that change nothing.
- Denial of service that needs large volumes of traffic.
- Social engineering, physical attacks, and testing against a deployment you do not own. Please test against your
  own local copy (`uvicorn app.main:create_app --factory --app-dir backend`).

## Medical-safety problems

A wrong or unsafe answer is not a security vulnerability, but it matters as much. Use the
**[wrong or unsafe answer](https://github.com/GeorgeEkramy/cancer-detection-platform/issues/new?template=unsafe_answer.yml)**
form if it can be described without any patient data. If describing it would reveal how to make the app mislead
people on purpose, or would need patient information, report it privately instead.

Report privately as well if you find a way to make the app state that somebody does not have cancer, or advise a
treatment: the project's rules forbid both.

## Supported versions

Only the current `main` branch and the latest release receive fixes.

## This is not a medical device

EarlyLight is decision support for research and evaluation. It can be wrong. No regulator has approved it, and it
has not had an independent penetration test or a data protection assessment. Do not put real patient data on a
public demo.
