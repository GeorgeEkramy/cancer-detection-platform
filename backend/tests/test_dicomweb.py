"""Hospital studies over DICOMweb: searches, pictures, and what must never leak or be reached."""

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit

import pytest
from conftest import ADMIN_PASSWORD, fake_model, login
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select

from app.core.config import Settings
from app.infrastructure.db import AuditRow
from app.main import create_app
from app.services import dicomweb as dw
from app.services.dicomweb import Answer, DicomWebError, _NoRedirect, http_get

BASE = "https://pacs.hospital.test/dicom-web"
STUDY = "1.2.840.113619.2.55.3.604688119.1"
SERIES = "1.2.840.113619.2.55.3.604688119.2"
INSTANCE = "1.2.840.113619.2.55.3.604688119.3"
TOKEN = "archive-token-not-real"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 24
STUDIES = "/api/v1/dicomweb/studies"
SERIES_URL = "/api/v1/dicomweb/series"
INSTANCES_URL = "/api/v1/dicomweb/instances"
IMAGE_URL = "/api/v1/dicomweb/image"
QUERY_SENTENCE = "Search by a patient name, patient ID, accession number or date."
NOT_FOUND_SENTENCE = "That study or image was not found in the hospital archive."
UNREACHABLE_SENTENCE = "The hospital archive could not be reached. Please try again."
REFUSED_SENTENCE = "The hospital archive refused the request. Check its address and sign-in settings."
BAD_ANSWER_SENTENCE = "The hospital archive sent an answer that could not be read."
TOO_LARGE_SENTENCE = "The scan from the hospital archive is too large to open here."


def changed(settings, **changes):
    """Settings with some values replaced, validated again as the server would on start-up."""
    return Settings(**(settings.model_dump() | changes | {"_env_file": None}))


def _tag(vr: str, value) -> dict:
    return {"vr": vr, "Value": value if isinstance(value, list) else [value]}


def study_row(
    uid: str = STUDY,
    name: str = "Doe^Jane",
    patient_id: str = "P-42",
    date: str = "20260105",
    description: str = "Breast ultrasound",
    modalities: tuple[str, ...] = ("US",),
    series: int | None = 2,
    instances: int | None = 18,
) -> dict:
    row = {
        "0020000D": _tag("UI", uid),
        "00100010": _tag("PN", [{"Alphabetic": name}]),
        "00100020": _tag("LO", patient_id),
        "00080020": _tag("DA", date),
        "00081030": _tag("LO", description),
        "00080061": _tag("CS", list(modalities)),
    }
    if series is not None:
        row["00201206"] = _tag("IS", str(series))
    if instances is not None:
        row["00201208"] = _tag("IS", str(instances))
    return row


def series_row(
    uid: str = SERIES,
    description: str = "Lesion",
    modality: str = "US",
    number: int | None = 1,
    instances: int | None = 8,
    series_uid_tag: bool = True,
) -> dict:
    row = {
        "0008103E": _tag("LO", description),
        "00080060": _tag("CS", modality),
    }
    if series_uid_tag:
        row["0020000E"] = _tag("UI", uid)
    if number is not None:
        row["00200011"] = _tag("IS", str(number))
    if instances is not None:
        row["00201209"] = _tag("IS", str(instances))
    return row


def instance_row(uid: str = INSTANCE, number: int | None = 7, with_uid: bool = True) -> dict:
    row = {}
    if with_uid:
        row["00080018"] = _tag("UI", uid)
    if number is not None:
        row["00200013"] = _tag("IS", str(number))
    return row


def json_answer(rows: list[dict], status: int = 200) -> Answer:
    return Answer(status, "application/dicom+json", json.dumps(rows).encode("utf-8"))


class FakePacs:
    """Stands in for the hospital archive without a network."""

    def __init__(self):
        self.routes: dict[str, object] = {}
        self.calls: list[tuple[str, dict[str, str]]] = []

    def on(self, path: str, answer):
        self.routes[path] = answer
        return self

    def call(self, url: str, headers: dict[str, str]) -> Answer:
        self.calls.append((url, dict(headers)))
        parts = urlsplit(url)
        answer = self.routes.get(parts.path.removeprefix("/dicom-web"))
        if answer is None:
            return json_answer([], 404)
        return answer(parts) if callable(answer) else answer


@pytest.fixture
def archive(settings):
    conf = changed(settings, dicomweb_url=BASE, dicomweb_token=TOKEN)
    pacs = FakePacs()
    with TestClient(create_app(conf)) as client:
        fake_model(client)
        client.app.state.dicomweb._transport = pacs.call
        yield client, pacs, login(client)


def test_the_archive_is_off_until_configured(client, admin):
    response = client.post(STUDIES, json={"name": "Doe"}, headers=admin)
    assert response.status_code == 404
    assert response.json()["message"] == "The hospital archive is not set up on this server."
    assert client.get("/api/v1/auth/options").json()["dicomweb"] is False


def test_incomplete_or_unsafe_archive_settings_are_refused(settings):
    with pytest.raises(ValidationError):
        changed(settings, dicomweb_token="t")
    with pytest.raises(ValidationError):
        changed(settings, dicomweb_username="reader")
    with pytest.raises(ValidationError):
        changed(settings, dicomweb_url=BASE, dicomweb_username="reader")
    with pytest.raises(ValidationError):
        changed(settings, dicomweb_url=BASE, dicomweb_password="secret-not-real")
    with pytest.raises(ValidationError):
        changed(
            settings,
            dicomweb_url=BASE,
            dicomweb_token="t",
            dicomweb_username="reader",
            dicomweb_password="secret-not-real",
        )
    for bad in (
        "ftp://pacs.hospital.test/dicom-web",
        "https://reader:pw@pacs.hospital.test/dicom-web",
        "https://pacs.hospital.test/dicom-web?x=1",
        "https://pacs.hospital.test/dicom-web#part",
        "not a web address",
        "https://",
    ):
        with pytest.raises(ValidationError):
            changed(settings, dicomweb_url=bad)
    with pytest.raises(ValidationError):
        changed(settings, environment="production", dicomweb_url="http://pacs.hospital.test/dicom-web")
    ok = changed(settings, dicomweb_url="https://pacs.hospital.test/dicom-web/")
    assert ok.dicomweb_enabled is True
    assert ok.dicomweb_url == BASE
    secure = changed(settings, environment="production", dicomweb_url=BASE)
    assert secure.dicomweb_enabled is True
    off = changed(settings, dicomweb_url="   ")
    assert off.dicomweb_enabled is False


def test_search_requires_a_signed_in_person_and_refuses_api_keys(archive):
    client, pacs, headers = archive
    assert client.post(STUDIES, json={"name": "Doe"}).status_code == 401
    key = client.post(
        "/api/v1/auth/keys", json={"name": "PACS", "password": ADMIN_PASSWORD}, headers=headers
    ).json()["key"]
    refused = client.post(STUDIES, json={"name": "Doe"}, headers={"Authorization": f"Bearer {key}"})
    assert refused.status_code == 403
    assert "API key" in refused.json()["message"]
    assert pacs.calls == []


def test_search_finds_studies_and_keeps_patient_details_out_of_logs(archive, capsys):
    client, pacs, headers = archive
    capsys.readouterr()  # drop what signing in printed
    pacs.on("/studies", json_answer([study_row()]))
    response = client.post(STUDIES, json={"name": "Doe"}, headers=headers)
    assert response.status_code == 200
    assert response.json() == [
        {
            "study": STUDY,
            "patient_name": "Doe^Jane",
            "patient_id": "P-42",
            "study_date": "20260105",
            "description": "Breast ultrasound",
            "modalities": ["US"],
            "series_count": 2,
            "instances_count": 18,
        }
    ]
    url, sent = pacs.calls[0]
    assert url.startswith(BASE + "/studies?")
    assert dict(parse_qsl(urlsplit(url).query)) == {"PatientName": "Doe", "limit": "20"}
    assert sent["Authorization"] == f"Bearer {TOKEN}"
    assert sent["Accept"] == "application/dicom+json"
    printed = capsys.readouterr().out
    assert "Doe" not in printed and STUDY not in printed and "P-42" not in printed
    with client.app.state.sessions() as session:
        rows = list(session.scalars(select(AuditRow).order_by(AuditRow.id)))
    assert rows[-1].action == "dicomweb_search"
    assert rows[-1].actor == "admin"
    assert rows[-1].detail == ""


def test_search_maps_fields_to_the_archive_query_and_checks_dates(archive):
    client, pacs, headers = archive
    pacs.on("/studies", json_answer([]))
    cases = [
        ({"patient_id": "P-42"}, {"PatientID": "P-42"}),
        ({"accession": "ACC-7"}, {"AccessionNumber": "ACC-7"}),
        ({"date": "2026-01-05"}, {"StudyDate": "20260105"}),
        ({"date": "2026-01-05-2026-01-07"}, {"StudyDate": "20260105-20260107"}),
        ({"date": "20260105"}, {"StudyDate": "20260105"}),
        ({"name": "  Doe  "}, {"PatientName": "Doe"}),
        ({"name": "Doe", "date": "2026-01-05"}, {"PatientName": "Doe", "StudyDate": "20260105"}),
    ]
    for body, expected in cases:
        response = client.post(STUDIES, json=body, headers=headers)
        assert response.status_code == 200, response.text
        sent = dict(parse_qsl(urlsplit(pacs.calls[-1][0]).query))
        assert sent == expected | {"limit": "20"}
    before = len(pacs.calls)
    for body in (
        {},
        {"name": "   "},
        {"date": "2026-02-30"},
        {"date": "yesterday"},
        {"date": "20260105-20260107-20260109"},
        {"name": "x" * 101},
        {"name": "Doe\x00"},
        {"date": "\u0661\u0660\u0662\u0660\u0662\u0666\u0660\u0661"},
    ):
        bad = client.post(STUDIES, json=body, headers=headers)
        assert bad.status_code == 422, body
        assert bad.json()["message"] == QUERY_SENTENCE
    assert len(pacs.calls) == before  # nothing reached the archive


def test_an_empty_search_and_unusable_rows_are_handled(archive):
    client, pacs, headers = archive
    pacs.on("/studies", Answer(204, "", b""))
    response = client.post(STUDIES, json={"name": "Nobody"}, headers=headers)
    assert response.status_code == 200 and response.json() == []
    rows = [
        study_row(uid="not-a-uid"),
        {},
        study_row(uid=STUDY, name="", series=None, instances=None, modalities=("CT\\MR", "US")),
    ]
    pacs.on("/studies", json_answer(rows))
    response = client.post(STUDIES, json={"name": "Doe"}, headers=headers)
    assert response.status_code == 200
    assert response.json() == [
        {
            "study": STUDY,
            "patient_name": "",
            "patient_id": "P-42",
            "study_date": "20260105",
            "description": "Breast ultrasound",
            "modalities": ["CT", "MR", "US"],
            "series_count": None,
            "instances_count": None,
        }
    ]


def test_series_and_instances_come_back_ordered_and_normalised(archive):
    client, pacs, headers = archive
    pacs.on(
        f"/studies/{STUDY}/series",
        json_answer(
            [
                series_row(uid="9.9", description="Second", modality="US", number=2, instances=3),
                series_row(description="First", number=1, instances=8),
                series_row(uid="8.8", series_uid_tag=False),
            ]
        ),
    )
    pacs.on(
        f"/studies/{STUDY}/series/{SERIES}/instances",
        json_answer(
            [
                instance_row(uid="5.5", number=2),
                instance_row(uid="4.4", number=1),
                instance_row(uid="6.6", number=None),
                instance_row(with_uid=False, number=0),
            ]
        ),
    )
    series = client.post(SERIES_URL, json={"study": STUDY}, headers=headers)
    assert series.status_code == 200
    assert series.json() == [
        {"series": SERIES, "description": "First", "modality": "US", "number": 1, "instances_count": 8},
        {"series": "9.9", "description": "Second", "modality": "US", "number": 2, "instances_count": 3},
    ]
    assert pacs.calls[-1][0] == f"{BASE}/studies/{STUDY}/series"
    instances = client.post(INSTANCES_URL, json={"study": STUDY, "series": SERIES}, headers=headers)
    assert instances.status_code == 200
    assert instances.json() == [
        {"instance": "4.4", "number": 1},
        {"instance": "5.5", "number": 2},
        {"instance": "6.6", "number": None},
    ]
    assert pacs.calls[-1][0] == f"{BASE}/studies/{STUDY}/series/{SERIES}/instances"


@pytest.mark.parametrize(
    "bad",
    ["../series", "1.2/../3", "abc", "1..2", "1" * 65, "", "1.2.3?x=1", "1.2#part", "\u0661.\u0662", "01.2"],
)
def test_bad_identifiers_never_reach_the_archive(archive, bad):
    client, pacs, headers = archive
    attempts = [
        (SERIES_URL, {"study": bad}),
        (INSTANCES_URL, {"study": bad, "series": SERIES}),
        (INSTANCES_URL, {"study": STUDY, "series": bad}),
        (IMAGE_URL, {"study": bad, "series": SERIES, "instance": INSTANCE}),
        (IMAGE_URL, {"study": STUDY, "series": bad, "instance": INSTANCE}),
        (IMAGE_URL, {"study": STUDY, "series": SERIES, "instance": bad}),
    ]
    for address, body in attempts:
        response = client.post(address, json=body, headers=headers)
        assert response.status_code == 404, (address, body)
        assert response.json()["message"] == NOT_FOUND_SENTENCE
    assert pacs.calls == []


def test_bad_field_types_and_unknown_fields_are_refused(archive):
    client, pacs, headers = archive
    wrong_type = client.post(STUDIES, json={"name": 5}, headers=headers)
    assert wrong_type.status_code == 422
    assert wrong_type.json()["errors"][0]["detail"] == "Name is not valid."
    extra = client.post(STUDIES, json={"name": "Doe", "url": "https://elsewhere.test"}, headers=headers)
    assert extra.status_code == 422
    assert extra.json()["errors"][0]["detail"] == "url is not expected here."
    assert pacs.calls == []


def test_archive_failures_become_fixed_sentences(archive, monkeypatch):
    client, pacs, headers = archive
    cases = [
        (Answer(500, "text/plain", b"stack trace with secret"), 503, UNREACHABLE_SENTENCE),
        (Answer(429, "text/plain", b"slow down"), 503, UNREACHABLE_SENTENCE),
        (Answer(401, "text/plain", b"sign in"), 503, REFUSED_SENTENCE),
        (Answer(403, "text/plain", b"no"), 503, REFUSED_SENTENCE),
        (Answer(400, "text/plain", b"bad"), 503, BAD_ANSWER_SENTENCE),
        (Answer(200, "application/dicom+json", b"{not json"), 503, BAD_ANSWER_SENTENCE),
        (Answer(200, "application/dicom+json", b"{}"), 503, BAD_ANSWER_SENTENCE),
        (Answer(200, "application/dicom+json", b"[1]"), 503, BAD_ANSWER_SENTENCE),
        (json_answer([], 404), 404, NOT_FOUND_SENTENCE),
    ]
    for answer, status, sentence in cases:
        pacs.on("/studies", answer)
        response = client.post(STUDIES, json={"name": "Doe"}, headers=headers)
        assert response.status_code == status, answer
        assert response.json()["message"] == sentence
        assert "secret" not in response.text
    pacs.on("/studies", lambda parts: (_ for _ in ()).throw(RuntimeError("boom with secret")))
    response = client.post(STUDIES, json={"name": "Doe"}, headers=headers)
    assert response.status_code == 503
    assert response.json()["message"] == UNREACHABLE_SENTENCE
    assert "boom" not in response.text
    monkeypatch.setattr(dw, "MAX_JSON_BYTES", 10)
    pacs.on("/studies", json_answer([study_row()]))
    too_big = client.post(STUDIES, json={"name": "Doe"}, headers=headers)
    assert too_big.status_code == 503 and too_big.json()["message"] == BAD_ANSWER_SENTENCE


def test_a_rendered_png_is_returned_and_recorded(archive, capsys):
    client, pacs, headers = archive
    capsys.readouterr()
    pacs.on(f"/studies/{STUDY}/series/{SERIES}/instances/{INSTANCE}/rendered", Answer(200, "image/png", PNG))
    body = {"study": STUDY, "series": SERIES, "instance": INSTANCE}
    response = client.post(IMAGE_URL, json=body, headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == PNG
    url, sent = pacs.calls[-1]
    assert url == f"{BASE}/studies/{STUDY}/series/{SERIES}/instances/{INSTANCE}/rendered"
    assert "image/png" in sent["Accept"] and "image/jpeg" in sent["Accept"]
    assert sent["Authorization"] == f"Bearer {TOKEN}"
    printed = capsys.readouterr().out
    assert STUDY not in printed and SERIES not in printed and INSTANCE not in printed
    with client.app.state.sessions() as session:
        rows = list(session.scalars(select(AuditRow).order_by(AuditRow.id)))
    assert rows[-1].action == "dicomweb_import"
    assert rows[-1].actor == "admin"
    assert rows[-1].detail == ""


def test_jpeg_and_multipart_answers_are_read(archive):
    client, pacs, headers = archive
    path = f"/studies/{STUDY}/series/{SERIES}/instances/{INSTANCE}/rendered"
    body = {"study": STUDY, "series": SERIES, "instance": INSTANCE}
    pacs.on(path, Answer(200, "image/jpeg", JPEG))
    response = client.post(IMAGE_URL, json=body, headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content == JPEG
    boundary = "part-boundary-7"
    multipart = (
        f"--{boundary}\r\nContent-Type: image/png\r\n\r\n".encode() + PNG + f"\r\n--{boundary}--\r\n".encode()
    )
    pacs.on(path, Answer(200, f'multipart/related; type="image/png"; boundary={boundary}', multipart))
    response = client.post(IMAGE_URL, json=body, headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == PNG


def test_a_picture_that_is_not_an_image_or_too_large_is_refused(archive, monkeypatch):
    client, pacs, headers = archive
    path = f"/studies/{STUDY}/series/{SERIES}/instances/{INSTANCE}/rendered"
    body = {"study": STUDY, "series": SERIES, "instance": INSTANCE}
    pacs.on(path, Answer(200, "text/html", b"<html>sign in</html>"))
    response = client.post(IMAGE_URL, json=body, headers=headers)
    assert response.status_code == 503
    assert response.json()["message"] == BAD_ANSWER_SENTENCE
    assert "html" not in response.text
    pacs.on(path, Answer(200, "image/png", b""))
    response = client.post(IMAGE_URL, json=body, headers=headers)
    assert response.status_code == 503 and response.json()["message"] == BAD_ANSWER_SENTENCE
    pacs.on(path, Answer(200, "multipart/related; boundary=x", b"no boundary present"))
    response = client.post(IMAGE_URL, json=body, headers=headers)
    assert response.status_code == 503 and response.json()["message"] == BAD_ANSWER_SENTENCE
    pacs.on(path, json_answer([], 404))
    response = client.post(IMAGE_URL, json=body, headers=headers)
    assert response.status_code == 404 and response.json()["message"] == NOT_FOUND_SENTENCE
    monkeypatch.setattr(dw, "MAX_IMAGE_BYTES", 8)
    pacs.on(path, Answer(200, "image/png", PNG))
    response = client.post(IMAGE_URL, json=body, headers=headers)
    assert response.status_code == 413
    assert response.json()["message"] == TOO_LARGE_SENTENCE


def test_basic_sign_in_is_sent_when_configured(settings):
    conf = changed(settings, dicomweb_url=BASE, dicomweb_username="reader", dicomweb_password="pw-not-real")
    pacs = FakePacs().on("/studies", json_answer([]))
    with TestClient(create_app(conf)) as client:
        fake_model(client)
        client.app.state.dicomweb._transport = pacs.call
        headers = login(client)
        response = client.post(STUDIES, json={"name": "Doe"}, headers=headers)
        assert response.status_code == 200
    sent = pacs.calls[0][1]["Authorization"]
    assert sent == "Basic " + base64.b64encode(b"reader:pw-not-real").decode("ascii")


def test_archive_calls_are_rate_limited(settings):
    conf = changed(settings, dicomweb_url=BASE, limit_dicomweb="2/minute")
    pacs = FakePacs().on("/studies", json_answer([]))
    with TestClient(create_app(conf)) as client:
        fake_model(client)
        client.app.state.dicomweb._transport = pacs.call
        headers = login(client)
        for _ in range(2):
            assert client.post(STUDIES, json={"name": "Doe"}, headers=headers).status_code == 200
        third = client.post(STUDIES, json={"name": "Doe"}, headers=headers)
        assert third.status_code == 429
        assert third.headers["Retry-After"]


def test_the_archive_is_identified_by_a_stable_public_contract(settings):
    conf = changed(settings, dicomweb_url=BASE)
    with TestClient(create_app(conf)) as client:
        assert client.get("/api/v1/auth/options").json()["dicomweb"] is True
        schema = client.get("/openapi.json").json()
        assert "/api/v1/dicomweb/studies" in schema["paths"]
        assert "/api/v1/dicomweb/image" in schema["paths"]


def test_a_redirect_from_the_archive_is_not_followed():
    assert _NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://elsewhere.test/") is None

    seen: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            seen.append(self.path)
            if self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/picture")
                self.end_headers()
            elif self.path == "/picture":
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(PNG)))
                self.end_headers()
                self.wfile.write(PNG)
            elif self.path == "/huge":
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(10**12))
                self.end_headers()
            elif self.path == "/missing":
                self.send_response(404)
                self.end_headers()
            elif self.path == "/forbidden":
                self.send_response(403)
                self.end_headers()
            else:
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.end_headers()
                self.wfile.write(b"hello")

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    root = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        answer = http_get(root + "/picture", {"Accept": "image/png"}, timeout=5)
        assert answer == Answer(200, "image/png", PNG)
        with pytest.raises(DicomWebError) as caught:
            http_get(root + "/redirect", {}, timeout=5)
        assert caught.value.reason == "unreachable"
        assert seen == ["/picture", "/redirect"]  # the redirect target was never requested
        for path, reason in (("/missing", "not_found"), ("/forbidden", "refused"), ("/huge", "too_large")):
            with pytest.raises(DicomWebError) as caught:
                http_get(root + path, {}, timeout=5)
            assert caught.value.reason == reason
        with pytest.raises(DicomWebError) as caught:
            http_get("ftp://127.0.0.1/picture", {}, timeout=5)
        assert caught.value.reason == "unreachable"
        with pytest.raises(DicomWebError) as caught:
            http_get("http://127.0.0.1:1/unreachable", {}, timeout=2)
        assert caught.value.reason == "unreachable"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
