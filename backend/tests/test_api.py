import base64
import io
from datetime import datetime

import pytest
from conftest import ANALYST_PASSWORD, CSRF, login
from PIL import Image

from app.domain.entities import CLASSES, Case
from app.examples import EXAMPLES
from app.services import fhir

ANALYSE = "/api/v1/analyse/breast"
CASES = "/api/v1/cases"


def png(size=(200, 120), kind="PNG") -> bytes:
    out = io.BytesIO()
    Image.new("L", size, 90).save(out, kind)
    return out.getvalue()


def send(client, headers, body=None, content_type="image/png", address=ANALYSE):
    return client.post(
        address, content=png() if body is None else body, headers={**headers, "Content-Type": content_type}
    )


def test_a_picture_gets_an_answer_in_its_own_pixels(client, admin):
    result = send(client, admin).json()
    assert result["answer"] == "malignant" and (result["width"], result["height"]) == (200, 120)
    tinted = Image.open(io.BytesIO(base64.b64decode(result["outline"].split(",")[1])))
    assert tinted.size == (200, 120) and tinted.getchannel("A").getbbox() == (10, 10, 40, 30)
    assert send(client, admin, png(kind="JPEG"), "image/jpeg").status_code == 200


@pytest.mark.parametrize(
    ("body", "content_type", "sentence"),
    [
        (b"not a picture", "image/png", "could not be read"),
        (png(), "image/gif", "PNG or JPEG"),
        (png(kind="JPEG"), "image/png", "could not be read"),
        (png((40, 40)), "image/png", "at least 64 pixels"),
        (png((8000, 4000)), "image/png", "at most 25 million"),
        (png()[:60], "image/png", "could not be read"),
    ],
)
def test_a_file_that_is_not_a_usable_picture_is_explained(client, admin, body, content_type, sentence):
    response = send(client, admin, body, content_type)
    assert response.status_code == 422 and sentence in response.json()["detail"]


def test_nobody_analyses_without_signing_in(client):
    assert send(client, {}).status_code == 401


def test_a_check_that_is_not_installed_says_so(client, admin):
    response = send(client, admin, address="/api/v1/analyse/brain")
    assert response.status_code == 503 and "not installed" in response.json()["detail"]


def test_an_api_key_can_analyse_but_not_read_the_worklist(client, analyst):
    key = client.post(
        "/api/v1/auth/keys", json={"name": "PACS", "password": ANALYST_PASSWORD}, headers=analyst
    ).json()["key"]
    headers = {"Authorization": f"Bearer {key}"}
    assert send(client, headers).status_code == 200
    assert client.get(CASES, headers=headers).status_code == 403


def case(title="Study 7", probability=0.9, answer="malignant", reading="benign", task="breast"):
    return {
        "task": task,
        "title": title,
        "answer": answer,
        "probability": probability,
        "reading": reading,
    }


def test_the_worklist_puts_the_most_suspicious_open_case_first(client, analyst):
    low = client.post(CASES, json=case("low", 0.1, "benign"), headers=analyst).json()
    client.post(CASES, json=case("high", 0.95), headers=analyst)
    client.post(CASES, json=case("middle", 0.5, "unsure"), headers=analyst)
    titles = [c["title"] for c in client.get(CASES, headers=analyst).json()["items"]]
    assert titles == ["high", "middle", "low"]
    client.patch(f"{CASES}/{low['id']}", json={"outcome": "malignant"}, headers=analyst)
    assert [c["title"] for c in client.get(CASES, headers=analyst).json()["items"]][-1] == "low"
    agreement = client.get(f"{CASES}/agreement", headers=analyst).json()
    assert agreement["model"] == {"cases": 1, "right": 0, "unsure": 0, "missed": 1, "to_find": 1}
    assert agreement["reader"]["missed"] == 1
    assert client.delete(f"{CASES}/{low['id']}", headers=analyst).status_code == 204


def test_a_case_leaves_as_a_preliminary_fhir_report(client, admin, analyst):
    saved = client.post(CASES, json=case("Study 9", 0.93), headers=analyst).json()["id"]
    report = client.get(f"{CASES}/{saved}/fhir", headers=analyst).json()
    assert report["resourceType"] == "DiagnosticReport" and report["status"] == "preliminary"
    assert "93%" in report["conclusion"] and "not a diagnosis" in report["conclusion"]
    assert report["result"] == [{"reference": "#" + report["contained"][0]["id"]}]
    assert client.get(f"{CASES}/{saved}/fhir", headers=admin).status_code == 404


def test_one_account_cannot_touch_anothers_case(client, admin, analyst):
    mine = client.post(CASES, json=case(), headers=analyst).json()["id"]
    assert client.get(CASES, headers=admin).json()["total"] == 0
    assert client.patch(f"{CASES}/{mine}", json={"outcome": "benign"}, headers=admin).status_code == 404
    assert client.delete(f"{CASES}/{mine}", headers=admin).status_code == 404


def test_each_check_takes_its_own_answers(client, analyst):
    scan = case("Scan 1", 0.97, "glioma", "meningioma", "brain")
    saved = client.post(CASES, json=scan, headers=analyst).json()["id"]
    assert client.post(CASES, json=scan | {"answer": "malignant"}, headers=analyst).status_code == 422
    refused = client.patch(f"{CASES}/{saved}", json={"outcome": "benign"}, headers=analyst)
    assert refused.status_code == 422 and "Outcome is not one of" in refused.json()["detail"]
    assert client.patch(f"{CASES}/{saved}", json={"outcome": "no_tumor"}, headers=analyst).status_code == 200
    report = client.get(f"{CASES}/{saved}/fhir", headers=analyst).json()
    assert "probability of a tumour 97%" in report["conclusion"] and "no tumour." in report["conclusion"]


@pytest.mark.parametrize(
    "change",
    [{"probability": 2}, {"answer": "cancer"}, {"title": "<script>"}, {"task": "../x"}, {"extra": 1}],
)
def test_a_bad_case_is_refused(client, analyst, change):
    assert client.post(CASES, json=case() | change, headers=analyst).status_code == 422


def test_the_catalogue_and_model_results_are_public_without_file_checksums(client):
    cancers = client.get("/api/v1/cancers").json()
    assert len(cancers) == 100 and {"name", "group", "note"} <= cancers[0].keys()
    shown = client.get("/api/v1/models").json()["breast"]
    assert shown["classes"] == ["benign", "malignant"] and "sha256" not in shown


def test_the_demo_cannot_save(tmp_path, settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(settings.model_copy(update={"demo": True}))) as demo:
        token = demo.post("/api/v1/auth/demo", headers=CSRF).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert demo.get(CASES, headers=headers).json()["total"] == len(EXAMPLES)
        assert demo.post(CASES, json=case(), headers=headers).status_code == 403
        assert login(demo)


@pytest.mark.parametrize("task", sorted(CLASSES))
def test_every_check_and_answer_can_be_written_as_a_report(task):
    for answer in (*CLASSES[task], "unsure"):
        case = Case(task, "bed 4", answer, 0.5, "somebody", answer, answer, 1, datetime(2026, 1, 1))
        report = fhir.report(case)  # the clinician's reading and the outcome are worded too
        assert report["status"] == "preliminary" and report["conclusion"]
