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


def test_each_set_is_scored_on_its_own_and_a_set_of_one_kind_has_no_auc(tmp_path):
    (tmp_path / "toy").mkdir()
    rows = [("train", "benign", "a"), ("train", "malignant", "a")] * 10
    rows += [("outside", "benign", "b"), ("outside", "malignant", "b"), ("outside", "malignant", "c")] * 5
    shades = {"benign": 90, "malignant": 160}
    pictures = np.stack([np.full((8, 8), shades[label], np.uint8) for _, label, _ in rows])
    np.save(tmp_path / "toy" / "images.npy", pictures)
    with (tmp_path / "toy" / "table.csv").open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows([("side", "label", "dataset"), *rows])
    found = score(tmp_path, "toy", ["benign", "malignant"])
    assert found["outside:b"] == {"pictures": 10, "auc": 1.0}
    assert found["outside:c"] == {"pictures": 5, "auc": None}
    assert set(found) == {"outside", "outside:b", "outside:c"}
