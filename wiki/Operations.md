# Operations

**On this page:** [From a change to production](Operations.md#from-a-change-to-production) · [Where it runs](Operations.md#where-it-runs) · [Under load](Operations.md#under-load) · [Watching it](Operations.md#watching-it)

## From a change to production

```mermaid
flowchart LR
  issue["Issue"] --> branch["Branch"] --> pr["Pull request"]
  pr --> ci["CI: ruff, pytest, web tests,<br/>Terraform, containers, accessibility,<br/>security scans, load test"]
  ci --> main["main"]
  main --> tag["tag vX.Y.Z"] --> release["GHCR images with SBOM<br/>+ GitHub release"]
  main --> deploy["Deploy to Vercel"] --> smoke["deploy/smoke_test.py<br/>against the live site"]
```

## Where it runs

```mermaid
flowchart TB
  subgraph demo["Live demo"]
    v["Vercel: one container<br/>pages + API"] --> neon[("Neon PostgreSQL")]
  end
  subgraph compose["docker compose"]
    nginx["nginx"] --> a1["API 1"] & a2["API 2"] & a3["API 3"]
    a1 & a2 & a3 --> pg[("PostgreSQL")] & redis[("Redis<br/>rate limits")]
  end
  subgraph cloud["infra/: Terraform for AWS, Azure, GCP"]
    tf["validated against mocked clouds,<br/>never applied"]
  end
```

## Under load

Thirty callers for 90 seconds on a 4-processor runner, two runs of each:

| | 1 replica | 3 replicas |
|---|---|---|
| Failed requests | 0 | 0 |
| Picture checks a second | 3.4–3.5 | 9.2–9.6 |
| A breast check, median | 8.5 s | 3.0–3.1 s |
| The case list, median | 13–14 ms | 23–30 ms |

Each process gives the models two pictures at a time, so memory does not grow with the number of callers. There is no
job queue yet: heavy load shows up as slower answers, then rate limits.

## Watching it

Structured request logs, Prometheus metrics at `/metrics` (not public), health and readiness probes, and an audit log
of sign-ins, account changes and case changes.

---

Next: [Best practices](Best-practices.md)
