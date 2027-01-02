# Data flow

The short version: **a scan picture is sent to the server, read in memory and thrown away. Report text, lab slips,
scan folders and warning-sign ticks never leave your device.**

## Where each thing goes

```mermaid
flowchart LR
  subgraph device["Your device, in the browser"]
    picture["Scan picture, PNG or JPEG"]
    shown["Answer on screen"]
    form["Survival form"]
    papers["Reports and lab slips:<br/>typed, PDF or photograph"]
    folders["DICOM folders"]
    ticks["Warning signs ticked"]
    local["Read and worked out here:<br/>text, OCR, sizes, labs, timeline, RECIST"]
    files["Files you choose to save:<br/>zip of copies, CSV of lab values"]
  end
  software["Hospital software with an API key"]
  subgraph server["Server"]
    check["Picture check, in memory"]
    surv["Survival estimate, in memory"]
    work["Worklist"]
    acct["Accounts and sessions"]
  end
  db[("Database:<br/>SQLite or PostgreSQL")]
  counts[("Rate-limit counters:<br/>memory, database or Redis")]
  log["Request log on standard output"]
  idp["Hospital sign-in provider<br/>(OpenID Connect), only if switched on"]
  archive["Hospital archive<br/>(DICOMweb), only if switched on"]

  picture -->|"POST /api/v1/analyse"| check
  check -->|"answer, probability, outline, heat map"| shown
  form -->|"POST /api/v1/outlook"| surv
  shown -.->|"only if you press Save"| work
  software --> check
  software --> surv
  work --> db
  acct --> db
  acct -->|"browser sent there to sign in;<br/>code and signed identity come back"| idp
  server -->|"asks for public keys, exchanges the code"| idp
  server -->|"study searches and one image request;<br/>only the configured archive"| archive
  archive -->|"study list, one rendered PNG or JPEG<br/>(kept in memory only)"| check
  check -->|"the picture, as if uploaded"| shown
  server --> counts
  server --> log
  papers --> local
  folders --> local
  ticks --> local
  local --> files
```

The page loads nothing from any other site: its security policy allows its own origin only, and the text reader for
photographs is served by the same server. If a hospital switches on single sign-on, the browser is sent to that
hospital's OpenID Connect provider to sign in, and the server asks that provider for its public keys and exchanges the
one-time code. No picture, report, case or password is sent to it; what comes back is the signed identity (provider
subject, username, email address).

If a hospital switches on its DICOMweb archive, the server asks only that configured archive: QIDO-RS searches for
studies, series and images (search terms and study numbers travel in request bodies, not addresses), and one WADO-RS
rendered picture for the image the clinician chooses. Study lists pass to the browser; the one picture is passed on
from memory to the browser and is not stored. Logs and audit rows record that a search or import happened, never the
patient's name, ID, study details or DICOM identifiers.

## Each kind of data

| Data | Leaves the device? | Stored on the server? | Protection | Removed when |
|---|---|---|---|---|
| Scan picture | Yes, to be read | No. Never written to disk or logged | PNG or JPEG only (a DICOM file is turned into one in the browser), size limits, `Cache-Control: no-store`. A large one is first re-saved as JPEG in the browser | Straight after the answer |
| Outline and heat map | Sent back to you | No | | With the page |
| Survival answers: cancer, age, sex, stage, grade | Yes | No | Typed and bounded | Straight after the answer |
| Case label you type | Only on Save | Yes | Encrypted with a key that is not in the database; only you read it | You delete the case or your account |
| Case answer, probability, your reading, outcome, check, model file | Only on Save | Yes, **not encrypted** | Only you read them | You delete the case or your account |
| Username | Yes | Yes, in plain text | | Account deleted (but see the audit log) |
| Password | Yes | Argon2id hash only | Rate limited | Account deleted |
| Hospital sign-in link: provider issuer and subject, email address if the provider sends one | To the hospital's provider, if switched on | Yes, on the account | Signed identity checked; optional allowed email domains; only the sign-in code is exchanged | Account deleted |
| Hospital archive requests: search terms, DICOM study/series/image identifiers | To the hospital's DICOMweb archive, if switched on | No. The rendered picture is passed to the browser from memory and not stored; logs and audit rows hold no patient details or identifiers | Address fixed in server settings, https in production, redirects refused, answers size-limited, only PNG or JPEG pictures accepted | Straight after the request |
| Recovery code, refresh token | Yes | SHA-256 digest only | Refresh token in an `HttpOnly`, `SameSite=Strict` cookie, used once | Account deleted |
| Authenticator secret | Shown to you once | Encrypted | | Turned off, password reset or account deleted |
| API key | Shown to you once | Keyed digest, first characters and name | Can analyse and estimate, never read the worklist | Deleted, password reset or account deleted |
| Audit events: who, what, when, address | | Yes | Administrators read them all; a demo visitor sees the demo's, without addresses | After 365 days (`EARLYLIGHT_AUDIT_RETENTION_DAYS`), when the next event is written |
| Request log: time, method, path, status, duration, address | | Written to standard output | No bodies, no headers | Up to whoever runs the server |
| Rate-limit counters: account number or address, sometimes a username | | For the length of the window | | The window passes |
| Report text, PDFs, lab photographs | **No** | No | Read in the browser | You close the page |
| DICOM folders | **No** | No | The files you chose are never changed | You close the page |
| Warning signs ticked | **No** | No | | You close the page |

In the browser, only the language and the colour theme are kept in local storage. The access token lives in memory
and the refresh token in a cookie that scripts cannot read.

## What leaves under your control

| Export | Holds | Watch for |
|---|---|---|
| FHIR report of a case | Your label, the answer, probability, reading and outcome | Do not use a name as a label |
| CSV of lab values | Dates, tests, values, ranges | It is a plain file |
| Zip of DICOM copies | Pictures with identifying fields written over | Text **in the pixels** stays unless the user blacks out the top of marked pictures (uncompressed or colour JPEG ones). Text typed into descriptions stays. Dates and unique identifiers are kept |
| Printed brief | What the reports said | It is paper about a patient |
| Trial search link, if you open it | The kind of tumour and at most one marker, to ClinicalTrials.gov from your browser | A rare tumour is still a detail about someone |

## Where the server is

| Way of running | Database | Rate-limit counters | TLS |
|---|---|---|---|
| Development | SQLite file | Memory | None |
| `docker compose` | PostgreSQL | Redis | None: it listens on the local machine only |
| One container (`Dockerfile.vercel`), as the public demo | `DATABASE_URL`, or a file that goes when the host sleeps | Database | The host's |
| Terraform (`infra/`), never applied to a real account | Managed PostgreSQL | Managed Redis | Load balancer |

Whoever runs the server, and the company hosting it, can technically see what reaches it. Before real patient data
goes anywhere near a server, read the [regulatory notes](regulatory-notes.md#personal-data).
