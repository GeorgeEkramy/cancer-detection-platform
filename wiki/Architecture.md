# Architecture

**On this page:** [What runs where](Architecture.md#what-runs-where) · [Signing in](Architecture.md#signing-in) · [Saving a result](Architecture.md#saving-a-result)

## What runs where

```mermaid
flowchart LR
  subgraph browser["The clinician's browser"]
    pages["React app"]
    local["Patient file, report reading,<br/>DICOM folders, OCR<br/><i>never uploaded</i>"]
  end
  subgraph server["FastAPI"]
    mw["middleware: body limit,<br/>security headers, metrics"] --> routes["routes"] --> services["services"] --> ports["interfaces"]
    services --> models["ONNX Runtime"]
  end
  ports --> db[("PostgreSQL<br/>accounts, cases, audit, limits")]
  releases["GitHub releases<br/>model files + SHA-256"] --> models
  pages -->|"one picture, or a few fields"| mw
```

Services depend on interfaces (`domain/ports.py`), not on SQL or a particular store, so a repository or limiter can be
swapped in one place (`api/deps.py`).

## Signing in

```mermaid
sequenceDiagram
  participant U as Browser
  participant A as API
  participant D as Database
  U->>A: username, password (and a code, if a second factor is on)
  A->>D: rate limit by address and account
  A->>D: Argon2id verify
  A-->>U: access token (15 min) + refresh cookie (HttpOnly, SameSite=Strict)
  U->>A: refresh (with a CSRF header)
  A->>D: refresh token used once, reuse ends every session
  A-->>U: new pair
```

## Saving a result

```mermaid
sequenceDiagram
  participant U as Browser
  participant A as API
  U->>A: picture
  A-->>U: answer + receipt signed by the server (model checksum inside)
  U->>A: save case (label, receipt)
  A->>A: verify signature, account and age
  A-->>U: saved. A case can only hold what a model really said
```

More in [the architecture document](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/architecture.md)
and [data flow](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/data-flow.md).

---

Next: [Security](Security.md)
