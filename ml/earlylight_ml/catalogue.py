"""The cancer types the app covers, by body system (cancers.json)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Cancer:
    name: str
    group: str
    note: str = ""  # said wherever the name is shown: usually that a related tumour is benign


def catalogue() -> list[Cancer]:
    groups = json.loads(Path(__file__).with_name("cancers.json").read_text(encoding="utf-8"))
    return [
        Cancer(group=g["group"], **(c if isinstance(c, dict) else {"name": c}))
        for g in groups
        for c in g["cancers"]
    ]
