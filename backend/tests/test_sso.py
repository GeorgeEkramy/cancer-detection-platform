"""Single sign-on with a hospital's OpenID Connect provider: the happy path and attacks."""

import base64
import hashlib
import time
from urllib.parse import parse_qsl, urlsplit

import jwt
import pytest
from conftest import ADMIN_PASSWORD, CSRF, TEST_KEY, fake_model, login
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.infrastructure.db import AuditRow, SsoIdentityRow, UserRow
from app.infrastructure.repositories import SqlAccountStore, SqlUserRepository
from app.main import create_app
from app.services import sso as sso_module
from app.services.sso import OidcProvider, SsoError

ISSUER = "https://idp.hospital.test"
REDIRECT = "https://app.earlylight.test/api/v1/auth/sso/callback"
CLIENT_ID = "earlylight-test"
CLIENT_SECRET = "test-secret-not-real"
SSO = {
    "sso_issuer": ISSUER,
    "sso_client_id": CLIENT_ID,
    "sso_client_secret": CLIENT_SECRET,
    "sso_redirect_url": REDIRECT,
}
START = "/api/v1/auth/sso/start"
CALLBACK = "/api/v1/auth/sso/callback"


def _b64(number: int) -> str:
    raw = number.to_bytes((number.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _jwk(key, kid: str, alg: str = "RS256") -> dict:
    numbers = key.public_key().public_numbers()
    return {"kty": "RSA", "use": "sig", "alg": alg, "kid": kid, "n": _b64(numbers.n), "e": _b64(numbers.e)}


class FakeIdp:
    """Answers the provider's published addresses without a network, signing tokens with a real RSA key."""

    def __init__(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.kid = "k1"
        self.alg = "RS256"
        self.claims: dict = {}
        self.nonce: str | None = None
        self.calls: list[tuple[str, dict | None]] = []
        self.jwks = {"keys": [_jwk(self.key, self.kid)]}
        self.token_endpoint_fails = False
        self.token_builder = None  # a function taking this fake and returning the id_token string
        self.metadata = {
            "issuer": ISSUER,
            "authorization_endpoint": f"{ISSUER}/authorize",
            "token_endpoint": f"{ISSUER}/token",
            "jwks_uri": f"{ISSUER}/keys",
        }

    def rotate(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.kid = "k2"
        self.jwks = {"keys": [_jwk(self.key, self.kid)]}

    def id_token(self, **changes) -> str:
        now = int(time.time())
        claims = (
            {
                "iss": ISSUER,
                "aud": CLIENT_ID,
                "sub": "u-1",
                "preferred_username": "nora",
                "email": "nora@hospital.example",
                "email_verified": True,
                "nonce": self.nonce,
                "iat": now,
                "exp": now + 300,
            }
            | self.claims
            | changes
        )
        return jwt.encode(claims, self.key, algorithm=self.alg, headers={"kid": self.kid})

    def __call__(self, url: str, form: dict | None = None) -> dict:
        self.calls.append((url, form))
        if url == f"{ISSUER}/.well-known/openid-configuration":
            return dict(self.metadata)
        if url == self.metadata["jwks_uri"]:
            return self.jwks
        if url == f"{ISSUER}/token":
            if self.token_endpoint_fails:
                raise OSError("connection refused")
            return {"id_token": self.token_builder(self) if self.token_builder else self.id_token()}
        raise AssertionError(f"unexpected address {url}")


def changed(settings, **changes):
    """Settings with some values replaced, validated again as the server would on start-up."""
    return Settings(**(settings.model_dump() | changes | {"_env_file": None}))


@pytest.fixture
def sso_settings(settings):
    return changed(settings, **SSO)


@pytest.fixture
def idp():
    return FakeIdp()


@pytest.fixture
def site(sso_settings, idp):
    with TestClient(create_app(sso_settings)) as client:
        fake_model(client)
        client.app.state.oidc._transport = idp
        yield client


def begin(client):
    response = client.get(START, follow_redirects=False)
    assert response.status_code == 303, response.text
    location = urlsplit(response.headers["location"])
    query = dict(parse_qsl(location.query))
    return response, location, query, response.cookies.get("sso_state")


def sign_in(client, idp, claims=None, **params):
    """Start at the app, then come back from the provider with the code, state and browser cookie."""
    _, location, query, cookie = begin(client)
    idp.nonce = query["nonce"]
    if claims:
        idp.claims.update(claims)
    response = client.get(
        CALLBACK,
        params={"code": "auth-code-1", "state": query["state"]} | params,
        cookies={"sso_state": cookie},
        follow_redirects=False,
    )
    return response, location, query, cookie


def failure_reason(response) -> str:
    assert response.status_code == 303
    location = urlsplit(response.headers["location"])
    assert f"{location.scheme}://{location.netloc}{location.path}" == "https://app.earlylight.test/login"
    return dict(parse_qsl(location.query))["sso_error"]


# The flow itself


def test_options_say_when_hospital_sign_in_is_off_and_routes_refuse(client):
    assert client.get("/api/v1/auth/options").json()["sso"] is False
    assert client.get(START, follow_redirects=False).status_code == 404
    assert client.app.state.oidc is None


def test_start_sets_a_short_lived_state_cookie_and_asks_for_pkce(site, idp):
    response, location, query, cookie = begin(site)
    assert f"{location.scheme}://{location.netloc}{location.path}" == f"{ISSUER}/authorize"
    assert query["response_type"] == "code"
    assert query["client_id"] == CLIENT_ID
    assert query["redirect_uri"] == REDIRECT
    assert query["scope"] == "openid email profile"
    assert query["code_challenge_method"] == "S256"
    assert len(query["state"]) >= 32 and len(query["nonce"]) >= 32
    headers = " ".join(response.headers.get_list("set-cookie")).lower()
    assert "httponly" in headers
    assert "samesite=lax" in headers
    assert "path=/api/v1/auth/sso" in headers
    assert "max-age=600" in headers
    assert "secure" not in headers  # only in production
    saved = site.app.state.tokens.open_sso_state(cookie)
    assert saved["state"] == query["state"] and saved["nonce"] == query["nonce"]
    digest = hashlib.sha256(saved["verifier"].encode("ascii")).digest()
    assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii") == query["code_challenge"]
    assert site.get("/api/v1/auth/options").json()["sso"] is True


def test_returning_from_the_provider_signs_in_and_creates_the_account_once(site, idp):
    response, _, query, cookie = sign_in(site, idp)
    assert response.status_code == 303
    assert response.headers["location"] == "https://app.earlylight.test/"  # no token in the address
    set_cookies = " ".join(response.headers.get_list("set-cookie")).lower()
    assert "refresh_token=" in set_cookies and "samesite=strict" in set_cookies and "httponly" in set_cookies
    assert "sso_state=" in set_cookies  # removed from the browser

    token_call = next(form for url, form in idp.calls if url == f"{ISSUER}/token")
    assert token_call["grant_type"] == "authorization_code"
    assert token_call["code"] == "auth-code-1"
    assert token_call["redirect_uri"] == REDIRECT
    assert token_call["client_id"] == CLIENT_ID
    assert token_call["client_secret"] == CLIENT_SECRET
    digest = hashlib.sha256(token_call["code_verifier"].encode("ascii")).digest()
    assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii") == query["code_challenge"]
    assert site.app.state.tokens.open_sso_state(cookie)["state"] == query["state"]

    session = site.post("/api/v1/auth/refresh", headers=CSRF)
    assert session.status_code == 200, session.text
    body = session.json()
    assert body["username"] == "nora" and body["role"] == "member"
    me = site.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.json() == {"username": "nora", "role": "member"}

    again, _, _, _ = sign_in(site, idp, claims={"preferred_username": "another-name"})
    assert again.headers["location"] == "https://app.earlylight.test/"
    with site.app.state.sessions() as db:
        users = list(db.scalars(select(UserRow)))
        links = list(db.scalars(select(SsoIdentityRow)))
    assert sorted(user.username for user in users) == ["admin", "nora"]
    assert len(links) == 1 and links[0].email == "nora@hospital.example"
    assert links[0].issuer == ISSUER and links[0].subject == "u-1"


def test_a_name_already_taken_or_reserved_gets_a_new_one(site, idp):
    for sub, wanted in (("u-1", "admin"), ("u-2", "admin"), ("u-3", "demo-visitor"), ("u-4", "Dr. O'Brien")):
        response, _, _, _ = sign_in(site, idp, claims={"sub": sub, "preferred_username": wanted})
        assert response.status_code == 303
    with site.app.state.sessions() as db:
        names = sorted(user.username for user in db.scalars(select(UserRow)))
    assert names == ["Dr.-O-Brien", "admin", "admin-2", "admin-3", "demo-visitor-2"]


def test_a_rotated_signing_key_is_fetched_again(site, idp):
    first, _, _, _ = sign_in(site, idp)
    assert first.headers["location"] == "https://app.earlylight.test/"
    idp.rotate()
    response, _, _, _ = sign_in(site, idp)
    assert response.headers["location"] == "https://app.earlylight.test/"
    key_fetches = [url for url, _ in idp.calls if url == f"{ISSUER}/keys"]
    assert len(key_fetches) == 2


def test_success_and_failure_are_audited_without_tokens(site, idp):
    sign_in(site, idp)
    bad = site.get(CALLBACK, params={"code": "x", "state": "y"}, follow_redirects=False)
    assert failure_reason(bad) == "state"
    with site.app.state.sessions() as db:
        rows = [(row.actor, row.action, row.detail) for row in db.scalars(select(AuditRow))]
    assert ("nora", "sso_login", "new account") in rows
    assert ("sso", "sso_failed", "state") in rows
    assert all("auth-code-1" not in " ".join(row) for row in rows)


def test_erasing_an_account_removes_its_hospital_link(site, idp):
    sign_in(site, idp)
    state = site.app.state
    with state.sessions() as db:
        users = SqlUserRepository(db)
        user = users.get_by_username("nora")
        SqlAccountStore(db).erase(user)
        assert users.get_by_username("nora") is None
        assert list(db.scalars(select(SsoIdentityRow))) == []


def test_a_switched_off_account_cannot_come_back_through_the_provider(site, idp):
    sign_in(site, idp)
    admin = login(site)
    listed = site.get("/api/v1/users", headers=admin).json()
    user_id = next(item["id"] for item in listed if item["username"] == "nora")
    changed = site.patch(f"/api/v1/users/{user_id}", json={"active": False}, headers=admin)
    assert changed.status_code == 200, changed.text
    response, _, _, _ = sign_in(site, idp)
    assert failure_reason(response) == "account"


# Attacks and mistakes


def test_callback_without_the_browser_cookie_is_refused(site, idp):
    _, _, query, _ = begin(site)
    site.cookies.clear()  # the browser that never started the sign-in has no state cookie
    response = site.get(CALLBACK, params={"code": "x", "state": query["state"]}, follow_redirects=False)
    assert failure_reason(response) == "state"


def test_callback_with_a_mismatched_state_is_refused(site, idp):
    response, _, _, _ = sign_in(site, idp, state="not-the-state-saved-in-the-cookie")
    assert failure_reason(response) == "state"


def test_callback_without_a_code_is_refused(site, idp):
    response, _, _, _ = sign_in(site, idp, code="")
    assert failure_reason(response) == "state"


def test_a_forged_state_cookie_is_refused(site, idp):
    _, _, query, _ = begin(site)
    response = site.get(
        CALLBACK,
        params={"code": "x", "state": query["state"]},
        cookies={"sso_state": "forged.cookie.value"},
        follow_redirects=False,
    )
    assert failure_reason(response) == "state"


def test_an_expired_state_cookie_is_refused(site, idp):
    now = int(time.time())
    expired = jwt.encode(
        {
            "state": "s",
            "nonce": "n",
            "verifier": "v",
            "iat": now - 900,
            "exp": now - 600,
            "iss": "earlylight-api",
            "aud": "earlylight:sso-state",
        },
        TEST_KEY,
        algorithm="HS256",
    )
    response = site.get(
        CALLBACK,
        params={"code": "c", "state": "s"},
        cookies={"sso_state": expired},
        follow_redirects=False,
    )
    assert failure_reason(response) == "state"


def test_a_token_signed_by_another_key_is_refused(site, idp):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def forged(fake):
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": CLIENT_ID,
            "sub": "u-1",
            "nonce": fake.nonce,
            "iat": now,
            "exp": now + 300,
        }
        return jwt.encode(claims, other, algorithm="RS256", headers={"kid": "k1"})

    idp.token_builder = forged
    response, _, _, _ = sign_in(site, idp)
    assert failure_reason(response) == "token"


@pytest.mark.parametrize(
    "claims",
    [
        {"aud": "another-app"},
        {"iss": "https://other-idp.test"},
        {"nonce": "a-different-nonce"},
        {"exp": int(time.time()) - 5},
        {"sub": ""},
    ],
)
def test_a_token_meant_for_someone_else_or_out_of_date_is_refused(site, idp, claims):
    response, _, _, _ = sign_in(site, idp, claims=claims)
    assert failure_reason(response) == "token"


@pytest.mark.parametrize("algorithm", ["none", "HS256"])
def test_an_unsigned_or_symmetric_token_is_refused(site, idp, algorithm):
    def weak(fake):
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": CLIENT_ID,
            "sub": "u-1",
            "nonce": fake.nonce,
            "iat": now,
            "exp": now + 300,
        }
        if algorithm == "none":
            return jwt.encode(claims, "", algorithm="none")
        return jwt.encode(claims, "x" * 40, algorithm="HS256")

    idp.token_builder = weak
    response, _, _, _ = sign_in(site, idp)
    assert failure_reason(response) == "token"


def test_a_provider_that_cannot_be_reached_is_reported_not_crashed(site, idp):
    idp.token_endpoint_fails = True
    response, _, _, _ = sign_in(site, idp)
    assert failure_reason(response) == "provider"


def test_a_multi_audience_token_needs_this_app_as_authorized_party(site, idp):
    response, _, _, _ = sign_in(site, idp, claims={"aud": [CLIENT_ID, "another-app"], "azp": "another-app"})
    assert failure_reason(response) == "token"
    ok, _, _, _ = sign_in(site, idp, claims={"aud": [CLIENT_ID, "another-app"], "azp": CLIENT_ID})
    assert ok.headers["location"] == "https://app.earlylight.test/"


def test_discovery_must_match_the_configured_issuer_and_use_https_in_production(settings, idp):
    secure = changed(settings, **(SSO | {"environment": "production"}))
    provider = OidcProvider(secure, None)
    provider._transport = idp
    idp.metadata["issuer"] = "https://someone-else.test"
    with pytest.raises(SsoError):
        provider.start()
    idp.metadata["issuer"] = ISSUER
    idp.metadata["jwks_uri"] = "http://idp.hospital.test/keys"
    provider = OidcProvider(secure, None)
    provider._transport = idp
    with pytest.raises(SsoError):
        provider.start()


def test_the_json_reader_refuses_oversized_or_non_json_answers(monkeypatch):
    class Answer:
        status = 200

        def __init__(self, body):
            self.body = body

        def read(self, limit):
            return self.body[:limit]

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(
        sso_module.urllib.request,
        "urlopen",
        lambda *a, **k: Answer(b"x" * (sso_module.MAX_RESPONSE_BYTES + 1)),
    )
    with pytest.raises(SsoError):
        sso_module.http_json("https://idp.test/.well-known/openid-configuration")
    monkeypatch.setattr(sso_module.urllib.request, "urlopen", lambda *a, **k: Answer(b"not json"))
    with pytest.raises(SsoError):
        sso_module.http_json("https://idp.test/.well-known/openid-configuration")


# Allowed email domains


@pytest.fixture
def limited(sso_settings, idp):
    narrowed = changed(sso_settings, sso_allowed_domains=["@Hospital.Example"])
    with TestClient(create_app(narrowed)) as client:
        fake_model(client)
        client.app.state.oidc._transport = idp
        yield client


def test_only_verified_addresses_from_allowed_hospitals_may_create_accounts(limited, idp):
    ok, _, _, _ = sign_in(limited, idp)
    assert ok.headers["location"] == "https://app.earlylight.test/"
    for claims in (
        {"sub": "u-2", "email": "someone@elsewhere.example"},
        {"sub": "u-3", "email": "someone@hospital.example", "email_verified": False},
        {"sub": "u-4", "email": None},
    ):
        rejected, _, _, _ = sign_in(limited, idp, claims=claims)
        assert failure_reason(rejected) == "domain"
    with limited.app.state.sessions() as db:
        assert sorted(user.username for user in db.scalars(select(UserRow))) == ["admin", "nora"]


# Settings


@pytest.mark.parametrize(
    "changes",
    [
        {"sso_client_id": "only-this-one"},
        {"sso_issuer": "https://idp.test", "sso_client_id": "a", "sso_client_secret": "b"},
        SSO | {"sso_issuer": "ftp://idp.test"},
        SSO | {"sso_redirect_url": "https://app.test/cb?x=1"},
        SSO | {"sso_redirect_url": "https://user:pass@app.test/cb"},
        SSO | {"sso_scopes": "email profile"},
        SSO | {"environment": "production", "sso_issuer": "http://idp.test"},
        SSO | {"environment": "production", "sso_redirect_url": "http://app.test/api/v1/auth/sso/callback"},
    ],
)
def test_incomplete_or_unsafe_single_sign_on_settings_are_refused(settings, changes):
    with pytest.raises(ValueError):
        Settings(**(settings.model_dump() | changes | {"_env_file": None}))


def test_no_single_sign_on_settings_means_it_is_off(settings):
    assert settings.sso_enabled is False
    assert changed(settings, **SSO).sso_enabled is True
    assert changed(settings, **(SSO | {"sso_allowed_domains": ["@Hospital.Example"]})).sso_enabled is True


def test_production_cookies_are_secure(sso_settings, idp):
    secure = changed(
        sso_settings, environment="production", allowed_hosts=["app.earlylight.test", "testserver"]
    )
    with TestClient(create_app(secure), base_url="https://app.earlylight.test") as client:
        fake_model(client)
        client.app.state.oidc._transport = idp
        response, _, query, cookie = begin(client)
        assert "secure" in " ".join(response.headers.get_list("set-cookie")).lower()
        idp.nonce = query["nonce"]
        back = client.get(
            CALLBACK,
            params={"code": "c", "state": query["state"]},
            cookies={"sso_state": cookie},
            follow_redirects=False,
        )
        assert back.headers["location"] == "https://app.earlylight.test/"
        assert "secure" in " ".join(back.headers.get_list("set-cookie")).lower()


def test_the_admin_password_still_works_alongside_single_sign_on(site):
    assert (
        site.post("/api/v1/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD}).status_code
        == 200
    )
