import csv

import numpy as np

from earlylight_ml.shortcut import score


def prepared(folder, shade):
    """A prepared task of flat grey pictures; `shade(label)` says how bright a class is."""
    (folder / "toy").mkdir(parents=True)
    rows = [
        (side, label) for side in ("train", "test") for label in ("benign", "malignant") for _ in range(20)
    ]
    rng = np.random.default_rng(0)
    images = np.stack([np.clip(rng.normal(shade(label), 3, (8, 8)), 0, 255) for _, label in rows])
    np.save(folder / "toy" / "images.npy", images.astype(np.uint8))
    with (folder / "toy" / "table.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerows([("side", "label"), *rows])
    return score(folder, "toy", ["benign", "malignant"])["test"]["auc"]


def test_classes_told_apart_by_brightness_alone_are_found_out(tmp_path):
    assert prepared(tmp_path / "told", lambda label: 90 if label == "benign" else 160) == 1.0
    assert 0.2 < prepared(tmp_path / "alike", lambda label: 120) < 0.8
