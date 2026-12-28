import pytest
from conftest import FakeModel
from test_api import png

from earlylight_ml.outlook import columns

TYPES = ["BRCA"]
WIDTH = len(columns(TYPES))
CANCER = {
    "patients": 100,
    "events": 20,
    "concordance": 0.7,
    "baseline": [1 - m / 200 for m in range(121)],
    "samples": [[0.9, 0.7, 0.5]],
    "usual": [0.0] * WIDTH,
}
MODEL = {
    "types": TYPES,
    "coefficients": [0.1] * WIDTH,
    "center": [0.0] * WIDTH,
    "samples": [[0.1] * WIDTH],
    "cancers": {"BRCA": CANCER},
}


@pytest.fixture
def outlook(client):
    client.app.state.outlook = {"trained": "2026-12-28", "results": {}, "models": {"OS": MODEL, "PFI": MODEL}}
    return client


def test_answers_give_curves_for_that_cancer(outlook, admin):
    response = outlook.post(
        "/api/v1/outlook", json={"type": "BRCA", "age": 70, "stage": "III"}, headers=admin
    )
    assert response.status_code == 200, response.text
    said = response.json()["OS"]
    assert said["years"] == [1, 3, 5] and len(said["curve"]) == 121
    assert said["inputs"]["stage"] > 1 and "grade" not in said["inputs"]  # not asked, not explained
    assert outlook.get("/api/v1/outlook").json()["types"] == {"BRCA": "Breast cancer (invasive)"}


@pytest.mark.parametrize("patient", [{"type": "OV"}, {"type": "BRCA", "stage": "V"}, {"type": "brca"}, {}])
def test_what_cannot_be_estimated_is_refused_in_words(outlook, admin, patient):
    response = outlook.post("/api/v1/outlook", json=patient, headers=admin)
    assert response.status_code == 422 and response.json()["message"]


def test_estimates_need_a_sign_in_and_a_fitted_model(client, admin):
    assert client.post("/api/v1/outlook", json={"type": "BRCA"}).status_code == 401
    assert client.get("/api/v1/outlook").status_code == 503


class Skin(FakeModel):
    meta = FakeModel.meta | {"answers": {"regions": ["FACE"], "symptoms": ["itch"]}}
    heard = None

    def answer(self, picture, given=None):
        Skin.heard = given
        return super().answer(picture)


def test_a_patients_answers_reach_the_model_and_bad_ones_are_refused(client, admin):
    client.app.state.models = {"skin": Skin()}
    headers = admin | {"Content-Type": "image/png", "X-Requested-With": "earlylight"}

    def send(answers):
        return client.post("/api/v1/analyse/skin", content=png(), headers=headers | {"X-Answers": answers})

    assert send('{"age": 61, "region": "FACE", "itch": true}').status_code == 200
    assert Skin.heard == {"age": 61, "region": "FACE", "itch": True}
    for bad in ('{"region": "MOON"}', '{"age": 500}', '{"smoke": true}', "not json"):
        assert send(bad).status_code == 422, bad
