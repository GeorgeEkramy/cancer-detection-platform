"""One public container: the app serves its web pages, takes a hosted database address, offers a demo."""

from pathlib import Path

import pytest
from conftest import CSRF, fake_model
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.domain.entities import Page
from app.examples import EXAMPLES
from app.infrastructure.db import build_sessions, create_schema
from app.infrastructure.repositories import SqlCaseRepository, SqlUserRepository
from app.main import create_app
from app.middleware import _PAGE_HEADERS


@pytest.fixture
def hosted(settings, tmp_path):
    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text('<div id="root"></div>')
    (web / "assets" / "app-1a2b.js").write_text("console.log(1)")
    (web / "assets" / "worker-3c4d.mjs").write_text("export {}")
    (tmp_path / "secret.txt").write_text("not for visitors")
    public = settings.model_copy(update={"static_dir": str(web), "demo": True})
    with TestClient(create_app(public)) as client:
        yield fake_model(client)


def test_pages_and_deep_links_come_with_the_page_policy(hosted):
    for path in ("/", "/worklist"):
        response = hosted.get(path)
        assert response.status_code == 200 and 'id="root"' in response.text
        assert "script-src 'self'" in response.headers["Content-Security-Policy"]
        assert response.headers["Cache-Control"] == "no-cache"
    assert "immutable" in hosted.get("/assets/app-1a2b.js").headers["Cache-Control"]
    worker = hosted.get("/assets/worker-3c4d.mjs")
    assert worker.headers["Content-Type"].startswith("text/javascript")


def test_the_page_policy_lets_the_text_reader_run_and_nothing_looser(hosted):
    # The reader for photos and scans is WebAssembly in a worker: page and worker script both need this.
    for path in ("/patient-file", "/assets/worker-3c4d.mjs"):
        policy = hosted.get(path).headers["Content-Security-Policy"]
        assert "script-src 'self' 'wasm-unsafe-eval';" in policy
        assert "'unsafe-inline'" not in policy and "'unsafe-eval'" not in policy


def test_the_proxy_sends_the_same_page_policy():
    snippet = (Path(__file__).parents[2] / "deploy/nginx/security-headers.conf").read_text(encoding="utf-8")
    assert _PAGE_HEADERS["Content-Security-Policy"] in snippet


def test_what_is_missing_stays_missing(hosted):
    assert hosted.get("/assets/gone.js").status_code == 404
    missing = hosted.get("/api/v1/nothing-here")
    assert missing.status_code == 404 and missing.json()["message"]
    assert missing.headers["Content-Security-Policy"].startswith("default-src 'none'")


def test_nothing_outside_the_web_folder_or_internal_is_served(hosted):
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%5csecret.txt"):
        assert "not for visitors" not in hosted.get(path).text
    assert "http_requests_total" not in hosted.get("/metrics").text


def test_a_visitor_enters_the_demo_as_a_member_only(hosted):
    assert hosted.get("/api/v1/auth/options").json() == {
        "demo": True,
        "signup": False,
        "sso": False,
        "dicomweb": False,
    }
    assert hosted.post("/api/v1/auth/demo").status_code == 403  # another site cannot do it for someone

    session = hosted.post("/api/v1/auth/demo", headers=CSRF).json()
    assert session["role"] == "member"
    token = {"Authorization": f"Bearer {session['access_token']}"}
    new_user = {"username": "intruder", "password": "a-long-enough-password", "role": "admin"}
    assert hosted.post("/api/v1/users", json=new_user, headers=token).status_code == 403


def test_a_visitor_reads_the_admin_screens_without_seeing_other_people(hosted):
    hosted.post("/api/v1/auth/login", json={"username": "admin", "password": "a-mistyped-secret"})
    session = hosted.post("/api/v1/auth/demo", headers=CSRF).json()
    token = {"Authorization": f"Bearer {session['access_token']}"}

    users = hosted.get("/api/v1/users", headers=token).json()
    assert [u["username"] for u in users] == ["demo-visitor"]  # not even the administrator's name
    events = hosted.get("/api/v1/audit", headers=token).json()
    assert events and all(e["ip"] == "" and e["actor"] == "demo-visitor" for e in events)


def test_the_shared_demo_shows_examples_and_keeps_nothing_of_a_visitor(hosted):
    session = hosted.post("/api/v1/auth/demo", headers=CSRF).json()
    token = {"Authorization": f"Bearer {session['access_token']}"}

    listed = hosted.get("/api/v1/cases", headers=token).json()
    assert listed["total"] == len(EXAMPLES)
    mine = {"task": "breast", "title": "Mine", "answer": "benign", "probability": 0.1}
    refused = hosted.post("/api/v1/cases", json=mine, headers=token)
    assert refused.status_code == 403 and "shared" in refused.json()["message"]
    assert hosted.delete(f"/api/v1/cases/{listed['items'][0]['id']}", headers=token).status_code == 403
    assert hosted.get("/api/v1/cases", headers=token).json()["total"] == len(EXAMPLES)


def test_the_demo_is_closed_unless_asked_for(client):
    assert client.get("/api/v1/auth/options").json() == {
        "demo": False,
        "signup": False,
        "sso": False,
        "dicomweb": False,
    }
    assert client.post("/api/v1/auth/demo", headers=CSRF).status_code == 404


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_a_hosted_database_address_works_as_given(scheme):
    given = f"{scheme}://user:pass@host.example/db?sslmode=require"
    url = Settings(_env_file=None, database_url=given).database_url
    assert url == "postgresql+psycopg://user:pass@host.example/db?sslmode=require"


def test_two_instances_starting_at_once_add_the_examples_once(settings, monkeypatch):
    # each instance looks before the other has written anything: no account and no cases yet
    monkeypatch.setattr(SqlUserRepository, "get_by_username", lambda self, name: None)
    monkeypatch.setattr(SqlCaseRepository, "search", lambda self, offset, limit: Page([], 0))
    demo = settings.model_copy(update={"demo": True})
    with (
        TestClient(create_app(demo)),
        TestClient(create_app(demo)) as second,
        second.app.state.sessions() as session,
    ):
        assert session.scalar(text("select count(*) from cases")) == len(EXAMPLES)


def test_a_database_from_an_older_release_gains_the_new_columns(tmp_path):
    address = f"sqlite:///{tmp_path / 'old.db'}"
    sessions = build_sessions(address)
    create_schema(sessions)
    with sessions.begin() as session:  # the worklist as it was before a case recorded its model
        session.execute(text("ALTER TABLE cases DROP COLUMN model"))
        session.execute(
            text(
                "INSERT INTO cases (created_at, created_by, task, sealed_title, answer, probability) "
                "VALUES ('2026-01-01', 'mona', 'breast', 'x', 'benign', 0.1)"
            )
        )
    create_schema(sessions)
    create_schema(sessions)  # and again, as at the next start
    with sessions() as session:
        assert session.execute(text("SELECT answer, model FROM cases")).all() == [("benign", None)]
