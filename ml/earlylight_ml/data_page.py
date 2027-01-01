"""docs/datasets.md, written from datasets.json so that it cannot fall behind it.

python -m earlylight_ml.data_page --out docs/datasets.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).parent
PAGES = {
    "zenodo": "https://zenodo.org/records/{ref}",
    "mendeley": "https://data.mendeley.com/datasets/{ref}/{version}",
    "kaggle": "https://www.kaggle.com/datasets/{ref}",
    "figshare": "https://doi.org/10.6084/m9.figshare.{ref}",
    "huggingface": "https://huggingface.co/datasets/{ref}",
    "gdc": "https://portal.gdc.cancer.gov/",
    "openneuro": "https://openneuro.org/datasets/{ref}",
}
ROLES = {"train": "Training", "outside test": "Outside test", "choosing": "Choosing a threshold"}
# uses that no list of the picture checks records
OTHER = {
    "cdd-cesm-notes": "Labels for cdd-cesm",
    "apcdata-cervix": "Outside test: cervix",
    "camelyon17-hospital1": "Choosing a threshold: lymph",
    "tcga-reports": "Training: reading report text",
    "tcga-clinical": "Training: survival",
    "tcga-cdr": "Training: survival",
    "cptac-clinical": "Outside test: survival",
    "brain-meningioma": "Outside test: brain",
    "brain-pituitary": "Outside test: brain",
    "brain-glioma": "Outside test: brain",
}
INTRO = """# Datasets

Every dataset the project was built or tested on: {count} of them, about {total:.0f} GB in all. None is stored in the
repository; each keeps its own licence. This page is written from
[`datasets.json`](../ml/earlylight_ml/datasets.json), and a scheduled job asks each host every month whether it still
serves its set.

## Get them

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/GeorgeEkramy/cancer-detection-platform/blob/main/notebooks/download_data_colab.ipynb)

or on your own machine, with Python 3.11 or later:

```bash
pip install -e ".[data]"
python -m earlylight_ml.fetch --data data/raw                  # all of them but the very large
python -m earlylight_ml.fetch --data data/raw bus-bra busi     # or only some, by the name in the last column
python -m earlylight_ml.fetch --data data/raw {large}   # the very large, by name
python -m earlylight_ml.fetch --check                          # are they all still there?
```

A download that breaks off carries on where it stopped. The downloader asks each host what the licence is and stops if
it differs from what the original publisher states.
"""  # noqa: E501


def link(entry: dict) -> str:
    if "page" in entry:
        return entry["page"]
    return PAGES[entry["source"]].format(ref=entry.get("ref"), version=entry.get("version"))


def size(mb: int) -> str:
    return f"{mb / 1000:.1f} GB" if mb >= 1000 else f"{mb} MB"


def use(entry: dict, checks: list[str], known_kinds: set[str]) -> str:
    if entry["role"] == "excluded":
        return f"**Left out.** {entry['why']}"
    role = ROLES[entry["role"]]
    if checks:
        return f"{role}: {', '.join(checks)}"
    if entry["id"] in OTHER:
        return OTHER[entry["id"]]
    if entry["id"] in known_kinds:
        return f"{role}: kind-of-picture model"
    return f"{role}: no released check"


def page() -> str:
    entries = json.loads((HERE / "datasets.json").read_text(encoding="utf-8"))
    tasks = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))
    kinds = json.loads((HERE / "kinds.json").read_text(encoding="utf-8"))["kinds"]
    listed = (name for k in kinds.values() for name in k.get("learn", []) + k.get("outside", []))
    known = {name.split(":")[-1] for name in listed}
    total = sum(e["mb"] for e in entries if e["role"] != "excluded") / 1000
    large = " ".join(e["id"] for e in entries if e.get("large"))
    lines = [INTRO.format(count=len(entries), total=total, large=large)]
    for organ in dict.fromkeys(e["organ"] for e in entries):  # in the registry's order
        lines.append(f"## {organ.capitalize() if organ not in ('many', 'all') else 'Many cancers'}\n")
        lines.append("| Dataset | What it is | From | Licence | Size | Used for | Name |")
        lines.append("|---|---|---|---|---:|---|---|")
        for e in (e for e in entries if e["organ"] == organ):
            checks = [name for name, task in tasks.items() if e["id"] in task["datasets"]]
            cells = [f"[{e['id']}]({link(e)})", e["about"], e["country"], e["licence"]]
            cells += [size(e["mb"]), use(e, checks, known), f"`{e['id']}`"]
            lines.append(f"| {' | '.join(cells)} |")
        lines.append("")
    credit = [f"- **{e['id']}**: {e['cite']}" for e in entries if "cite" in e]
    lines.append("## Citations the publishers ask for\n")
    lines += credit
    lines.append("\nBibTeX for the datasets and methods is in [`references.bib`](references.bib).")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=Path("docs/datasets.md"))
    args = parser.parse_args()
    args.out.write_text(page(), encoding="utf-8", newline="\n")
    print(args.out)


if __name__ == "__main__":
    main()
