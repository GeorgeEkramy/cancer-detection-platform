import numpy as np

from earlylight_ml.calibrate import HOSPITALS, choose, draws, measure

CLASSES = ["no_tumor", "tumor"]


def test_calibrating_on_a_sites_own_tiles_stops_the_misses_a_shifted_score_causes():
    rng = np.random.default_rng(0)
    labels = rng.integers(0, 2, 2000)
    slides = np.arange(2000) % 10
    logit = np.where(labels == 1, 3.0, -3.0) + rng.normal(0, 1, 2000) - 4  # a site whose scores all sit low
    scores = np.stack([np.zeros(2000), logit], axis=1)

    missed, _ = measure(scores, labels, 1.0, {"no_tumor": 0.2, "tumor": 0.8}, CLASSES)  # thresholds from home
    assert missed > 0.3
    found = draws(scores, labels, slides, 400, 0.02, CLASSES, count=50)
    assert found["within_limit"] > 0.9 and found["missed_median"] <= 0.05
    # the likelier class stays the likelier one, so what was missed can only become "not sure"
    assert found["unsure_median"] > 0.3 and not found["passes"]
    # a shift can, and then the two are told apart again
    assert draws(scores, labels, slides, 400, 0.02, CLASSES, shift=True, count=50)["passes"]
    assert (
        draws(scores, np.zeros(2000, int), slides, 400, 0.02, CLASSES, shift=True, count=3)["unsure_median"]
        == 1
    )


def test_the_fewest_tiles_win_then_the_loosest_target():
    def setting(tiles, target, ok):
        return {"tiles": tiles, "target": target} | {h: {"passes": ok} for h in HOSPITALS}

    found = choose(
        [
            setting(100, 0.05, False),
            setting(200, 0.01, True),
            setting(200, 0.02, True),
            setting(400, 0.05, True),
        ]
    )
    assert (found["tiles"], found["target"]) == (200, 0.02)
    assert choose([setting(100, 0.05, False)]) is None
