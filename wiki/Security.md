# Security

Designed around the [OWASP Top 10](https://owasp.org/Top10/). Every defence in the
[threat model](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/security/threat-model.md)
names the test that fails if it is removed.

```mermaid
flowchart LR
  caller["Caller"] --> edge["Proxy / host<br/>TLS, edge limits"]
  edge --> mw["Middleware<br/>body cap, security headers, CSP"]
  mw --> auth["Token or API key<br/>Argon2id, TOTP, rotating refresh"]
  auth --> limit["Rate limit<br/>shared across replicas"]
  limit --> valid["Typed, bounded input<br/>picture size before decode"]
  valid --> authz["Owner and role checks<br/>on every query"]
  authz --> data[("Encrypted case labels<br/>and TOTP secrets")]
  authz --> audit["Audit log"]
```

| Attack | Main defence |
|---|---|
| SQL injection | SQLAlchemy bound parameters only |
| Cross-site scripting | React renders text; strict Content-Security-Policy without inline script |
| CSRF | Bearer tokens; refresh cookie `SameSite=Strict` plus a custom header |
| Credential stuffing | Argon2id, per-address and per-account limits, optional second factor |
| Forged results | Receipts signed by the server, with their own audience |
| Hostile files | PNG/JPEG only on the server, size checked before pixels are unpacked |
| Tampered models | ONNX and JSON only, SHA-256 checked at download and at start |

## Checked on every change

```mermaid
flowchart LR
  pr["Pull request"] --> codeql["CodeQL"]
  pr --> secrets["Secret scan"]
  pr --> bandit["Bandit"]
  pr --> audit["pip-audit<br/>npm audit"]
  pr --> trivy["Trivy<br/>image scan"]
  pr --> zap["OWASP ZAP<br/>baseline"]
  pr --> checkov["Checkov<br/>Terraform"]
```

Review what scanners cannot judge with the
[review checklist](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/security/code-review-checklist.md).
Report a vulnerability privately, as
[SECURITY.md](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/SECURITY.md) describes.

**Not done:** an independent penetration test, certification or a data protection assessment. All three come before
any real patient data.

---

Next: [Operations](Operations.md)
