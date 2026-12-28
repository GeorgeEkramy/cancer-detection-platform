"""TCGA's pathology reports beside what its registry records, for scoring the report reader.

    python -m earlylight_ml.pathology_set --data DIR --out FILE

A quarter of the patients are for writing rules against ("dev"), the rest only for measuring ("held"). Who is
in which is fixed by a hash of the patient's code, so that it cannot drift between runs.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path

from earlylight_ml.outlook import grade_of, stage_of


def side(patient: str) -> str:
    return "dev" if hashlib.sha256(patient.encode()).digest()[0] < 64 else "held"


def category(value: str | None) -> str:
    """ "T2a" is "2". Unknown ("TX") is nothing to score against."""
    return value[1] if value and len(value) > 1 and value[1] in "01234" else ""


def registry(data: Path) -> dict[str, dict]:
    cases = json.loads((data / "tcga-clinical" / "cases.json").read_text(encoding="utf-8"))["data"]["hits"]
    out = {}
    for case in cases:
        diagnoses = case.get("diagnoses") or []

        def first(key: str, diagnoses=diagnoses):
            return next((d[key] for d in diagnoses if d.get(key)), None)

        out[case["submitter_id"]] = {
            "t": category(first("ajcc_pathologic_t")),
            "n": category(first("ajcc_pathologic_n")),
            "stage": stage_of(first("ajcc_pathologic_stage")),
            "grade": grade_of(first("tumor_grade")),
        }
    return out


def build(data: Path) -> list[dict]:
    truth = registry(data)
    csv.field_size_limit(10**8)
    with (
        zipfile.ZipFile(data / "tcga-reports" / "TCGA_Reports.csv.zip") as archive,
        archive.open("TCGA_Reports.csv") as handle,
    ):
        rows = list(csv.DictReader(io.TextIOWrapper(handle, encoding="utf-8")))
    out = []
    for row in rows:
        patient = row["patient_filename"][:12]  # "TCGA-D7-8573.<file id>"
        if patient in truth:
            out.append({"side": side(patient), "text": row["text"], "truth": truth[patient]})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cases = build(args.data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(json.dumps(case) + "\n")
    print(len(cases), "reports,", sum(c["side"] == "held" for c in cases), "held out")


if __name__ == "__main__":
    main()
