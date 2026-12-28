import numpy as np
import pytest

from earlylight_ml.outlook import encode, estimate, grade_of, stage_of


def test_stages_and_grades_are_read_as_written_in_records():
    written = ("Stage IIIA", "stage iv", "Stage IB2", "I", "[Not Available]", "I/II", None)
    assert [stage_of(s) for s in written] == ["III", "IV", "I", "I", "", "", ""]
    assert [grade_of(g) for g in ("G3", "High Grade", "low", "GX", "")] == ["G3", "G3", "G1", "", ""]


def test_what_a_record_lacks_fills_no_column():
    assert not encode(["A"], {"type": "A"})[:10].any()
    assert not encode(["A"], {"type": "A", "age": float("nan")}).any()  # as a table says "missing"
    assert encode(["A"], {"type": "A", "age": 70, "sex": "Male", "stage": "III"})[:2].tolist() == [1, 1]


def test_the_exported_numbers_give_the_fitted_models_curves():
    pd = pytest.importorskip("pandas")
    pytest.importorskip("lifelines")
    from earlylight_ml.survival import columns, design, export, fit_cox

    rng = np.random.default_rng(1)
    n, types = 600, ["AAA", "BBB"]
    table = pd.DataFrame(
        {
            "type": rng.choice(types, n),
            "age": rng.uniform(30, 85, n),
            "sex": rng.choice(["male", "female"], n),
            "stage": rng.choice(["I", "II", "III", "IV", ""], n),
            "grade": rng.choice(["G1", "G3", ""], n),
        }
    )
    worse = table["stage"].map({"IV": 3.0, "III": 2.0}).fillna(1.0) * np.where(table["type"] == "BBB", 2, 1)
    lasted = rng.exponential(80 / worse)
    cut = rng.uniform(5, 130, n)
    table["OS months"], table["OS event"] = np.minimum(lasted, cut), (lasted <= cut).astype(float)
    model = export(types, table, "OS", resamples=5)
    fitted, _, _ = fit_cox(types, table, "OS")
    person = {"type": "BBB", "age": 72, "sex": "male", "stage": "III", "grade": "G3"}
    frame = pd.DataFrame(design(types, pd.DataFrame([person])), columns=columns(types))
    expected = fitted.predict_survival_function(frame.assign(type="BBB"), times=[12, 36, 60]).to_numpy()[:, 0]
    said = estimate(model, person)
    assert said["survival"] == pytest.approx(expected, abs=0.01)
    assert all(
        low <= now + 0.02 and now <= high + 0.02
        for low, now, high in zip(said["low"], said["survival"], said["high"], strict=True)
    )
    assert said["inputs"]["stage"] > 1  # stage III raises the risk here

    # With only the cancer given this is its average patient, not a woman of 60 with no stage recorded.
    cancer = model["cancers"]["BBB"]
    risk = np.exp(np.dot(model["coefficients"], np.subtract(cancer["usual"], model["center"])))
    alone = estimate(model, {"type": "BBB"})
    assert alone["survival"] == pytest.approx([cancer["baseline"][month] ** risk for month in (12, 36, 60)])
    assert alone["inputs"] == {}
    unreadable = {"type": "BBB", "age": float("nan"), "sex": "", "stage": "I/II", "grade": "GX"}
    assert estimate(model, unreadable)["survival"] == alone["survival"]
    assert said["curve"][0] == 1 and np.all(np.diff(said["curve"]) <= 1e-9)
    with pytest.raises(KeyError):
        estimate(model, person | {"type": "CCC"})
