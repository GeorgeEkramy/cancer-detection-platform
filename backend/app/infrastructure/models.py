"""The trained models, loaded once at start-up: one folder per task, each checked against its checksum."""

import json
from pathlib import Path

from earlylight_ml.predict import Kinds, Model


def load_all(folder: Path) -> dict[str, Model]:
    found = sorted(p.parent for p in folder.glob("*/model.onnx") if (p.parent / "meta.json").is_file())
    return {task.name: Model.load(task) for task in found}


def load_kinds(folder: Path) -> Kinds | None:
    """The model that names the kind of picture, if it is installed."""
    return Kinds.load(folder / "kind") if (folder / "kind" / "kind.json").is_file() else None


def load_outlook(folder: Path) -> dict | None:
    """The survival model's numbers, if it has been fitted."""
    file = folder / "survival" / "survival.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None
