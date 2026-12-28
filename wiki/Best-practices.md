# Best practices this project keeps

## Machine learning

| Practice | How |
|---|---|
| Data with a clear licence | Checked at download against the publisher's own statement |
| No leakage | Patient-level splits, near-copy grouping, outside sets never used for a choice |
| Choose on validation only | Epochs, temperature and thresholds |
| Test somewhere else | A check is offered only after scoring on another collection |
| Look for shortcuts | [Colour-only baseline](Shortcut-learning.md) on every picture task |
| Uncertainty | Calibration, "not sure", refusals, [95% intervals](Results.md) |
| Report failures | Held-back models keep their cards, with why |
| Measure what ships | The exported ONNX file is what is evaluated |
| Reproducible | Fixed seeds, pinned dataset revisions, checksummed model files |

## Software

| Practice | How |
|---|---|
| Layers and interfaces | Routes → services → ports ← repositories; one place chooses concrete classes |
| Configuration | Typed settings from the environment; production refuses to start without secrets |
| Errors for people | Every error a sentence a person can act on, in ten languages |
| Tests | Python and web tests, end-to-end smoke test, accessibility audit, load test |
| Supply chain | Actions and images pinned by hash, SBOMs, dependency audits, Dependabot |
| Infrastructure as code | Terraform for three clouds with tests and policy scans |

## Working on it

```mermaid
flowchart LR
  i["Issue with a done-when list"] --> b["Branch"] --> p["Pull request<br/>why, what changed, how checked"] --> c["CI green"] --> m["Merge closes the issue"]
```
