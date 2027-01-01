"""The brain check on three hospitals it never saw, with limits fixed on issue #37 before any scan was scored.

Each tumour type comes from its own hospital: glioma from Boston (ReMIND), meningioma from Seoul and pituitary
tumours from London. Every slice is answered exactly as the app answers an upload: the kind-of-picture model
first, then the brain model. The limits are on one slice a patient, the one where the expert's outline of the
tumour is largest.

    python -m earlylight_ml.independent --data data/raw --model artifacts/brain --kinds artifacts/kind \
        --out docs/results/brain-independent.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from earlylight_ml.confidence import as_the_app_reads, wilson

SETS = {"brain-glioma": "glioma", "brain-meningioma": "meningioma", "brain-pituitary": "pituitary"}
TUMOURS = tuple(SETS.values())
NO_ANSWER = ("unsure", "other_kind", "blurred")
MISSED_AT_MOST = 0.05  # tumours called "no tumour"
NO_ANSWER_AT_MOST = 0.50


def tally(counts: Counter, tumour: str | None) -> dict:
    """What slices of one kind were told. `tumour` is what they hold, None for no tumour."""
    total = sum(counts.values())
    none = sum(counts[name] for name in NO_ANSWER)
    out = {"slices": total, "answers": dict(sorted(counts.items())), "no_answer": wilson(none, total)}
    if tumour:
        out["called_no_tumour"] = wilson(counts["no_tumor"], total)
        out["named_right"] = wilson(counts[tumour], total)
        out["any_tumour"] = wilson(total - none - counts["no_tumor"], total)
    else:
        out["false_alarms"] = wilson(sum(counts[name] for name in TUMOURS), total)
    return out


def judged(told: dict, tumour: str) -> dict:
    """One set's figures from the counts of `as_the_app_reads`, and whether the limits are met."""
    main = tally(told["role_max"][tumour], tumour)
    out = {"patients": main["slices"], "main": main}
    if more := told.get("role_more", {}).get(tumour):
        out["more_slices"] = tally(more, tumour)
    if clear := told.get("role_clear", {}).get("no_tumor"):
        out["away_from_the_tumour"] = tally(clear, None)
    if normal := told.get("role_normal", {}).get("no_tumor"):
        out["healthy_brains"] = tally(normal, None)
    for group in ("enhancement_yes", "enhancement_no"):  # gliomas that take up contrast, and that do not
        if found := told.get(group, {}).get(tumour):
            out[group] = tally(found, tumour)
    out["passed"] = bool(
        main["called_no_tumour"][0] <= MISSED_AT_MOST and main["no_answer"][0] <= NO_ANSWER_AT_MOST
    )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True, help="the released brain model")
    parser.add_argument("--kinds", type=Path, required=True, help="the released kind-of-picture model")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    meta = json.loads((args.model / "meta.json").read_text(encoding="utf-8"))
    out = {
        "model_sha256": meta["sha256"]["model.onnx"],
        "limits": {"called_no_tumour": MISSED_AT_MOST, "no_answer": NO_ANSWER_AT_MOST},
        "sets": {},
    }
    for dataset, tumour in SETS.items():
        told = as_the_app_reads("brain", args.data, dataset, args.model, args.kinds)
        out["sets"][dataset] = judged(told, tumour)
        print(dataset, json.dumps(out["sets"][dataset]["main"]), out["sets"][dataset]["passed"], flush=True)
    out["passed"] = all(found["passed"] for found in out["sets"].values())
    args.out.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print("passed" if out["passed"] else "FAILED", flush=True)


if __name__ == "__main__":
    main()
