import json

import pytest

from earlylight_ml.figures import draw_all

pytest.importorskip("matplotlib")  # installed with the training libraries


def test_every_figure_is_drawn_from_the_results(tmp_path):
    side = {
        "auc": [0.9, 0.85, 0.95],
        "harmful_called_harmless": [0.05, 0.02, 0.1],
        "roc": [[0, 0], [0.1, 0.8], [1, 1]],
        "calibration": [{"said": 0.1, "happened": 0.05, "n": 10}, {"said": 0.9, "happened": 0.95, "n": 5}],
    }
    results = tmp_path / "results"
    results.mkdir()
    measured = json.dumps({"splits": {"test": side, "outside": side}})
    for task in ("breast", "brain"):  # the brain check is withdrawn: its results are not drawn as released
        (results / f"{task}.json").write_text(measured, "utf-8")
    table = {"breast": {"test": [0.9, 0.5], "outside": [0.85, 0.6]}, "cervix": {"outside": [0.6, None]}}
    (results / "colour-alone.json").write_text(json.dumps(table), "utf-8")
    cell = {"harmful_called_harmless": [0.05, 0.02, 0.1], "refused": [0.2, 0.1, 0.3]}
    (results / "robustness").mkdir()
    robust = {"sides": {"test": {"undamaged": cell, "darker": {**cell, "refused": [0.9, 0.8, 1]}}}}
    (results / "robustness" / "breast.json").write_text(json.dumps(robust), "utf-8")
    drawn = draw_all(results, tmp_path / "out")
    assert drawn == [
        "auc.svg",
        "calibration.svg",
        "colour-alone.svg",
        "missed.svg",
        "robustness.svg",
        "roc.svg",
    ]
    auc = (tmp_path / "out" / "auc.svg").read_text("utf-8")
    assert auc.count("Breast ultrasound") == 1 and "Brain" not in auc
