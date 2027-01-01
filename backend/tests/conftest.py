from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import Settings
from app.domain.entities import Case
from app.infrastructure.repositories import SqlCaseRepository
from app.main import create_app

ARTIFACTS = Path(__file__).parent / "no-models"  # tests stand a fake model in for the trained one


class FakeModel:
    """Stands in for the trained model: fast, and the same answer every time."""

    meta = {"task": "breast", "classes": ["benign", "malignant"], "sha256": {"model.onnx": "0"}, "bytes": {}}

    def answer(self, picture, given=None, within=1.0):
        outline = Image.new("L", picture.size, 0)
        outline.paste(255, (10, 10, 40, 30))
        return {
            "answer": "malignant",
            "probability": 0.9,
            "probabilities": {"benign": 0.1, "malignant": 0.9},
            "lesion": {"long": 30.0, "short": 20.0, "ends": [[10, 10], [39, 29]]},
            "outline": outline,
            "heat": Image.new("L", picture.size, 128),
        }


def fake_model(client):
    client.app.state.models = {"breast": FakeModel()}
    return client


ADMIN_PASSWORD = "correct-horse-battery-staple"
ANALYST_PASSWORD = "another-long-passphrase"
CSRF = {"X-Requested-With": "earlylight"}
TEST_KEY = "k" * 48  # signs the tokens of the tests only


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        artifacts_dir=str(ARTIFACTS),
        jwt_secret=TEST_KEY,
        admin_password=ADMIN_PASSWORD,
        limit_login="50/minute",
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield fake_model(test_client)


def add_case(client, owner: str, title: str = "Study 1", probability: float = 0.5) -> int:
    """A case on a worklist, as the save route would store it."""
    state = client.app.state
    with state.sessions() as session:
        case = Case("breast", title, "unsure", probability, owner)
        return SqlCaseRepository(session, state.secrets, owner).add(case).id


def login(client, username="admin", password=ADMIN_PASSWORD) -> dict:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client):
    return login(client)


@pytest.fixture
def analyst(client, admin):
    body = {"username": "member", "password": ANALYST_PASSWORD, "role": "member"}
    assert client.post("/api/v1/users", json=body, headers=admin).status_code == 201
    return login(client, "member", ANALYST_PASSWORD)
