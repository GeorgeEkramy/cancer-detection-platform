"""Single sign-on with a hospital's OpenID Connect provider (authorization code with PKCE).

Only the identity provider's signed ID token signs a person in. The server asks the provider for its
published endpoints and keys, checks that the token was meant for this app, for this sign-in and has
not expired, and links the provider's subject to a local account created on the first visit.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import jwt

from ..core.config import Settings
from ..core.errors import AuthenticationError
from ..core.security import TokenService
from ..domain.entities import DEMO_USERNAME, AuditEvent, Role, User
from ..domain.ports import AuditLog, PasswordHasher, SsoIdentityStore, UserRepository
from .auth import AuthService, Session

logger = logging.getLogger(__name__)

ALLOWED_ALGORITHMS = ("RS256", "RS384", "RS512", "ES256", "ES384", "ES512", "PS256", "PS384", "PS512")
CACHE_SECONDS = 3600
MAX_RESPONSE_BYTES = 1_000_000


class SsoError(Exception):
    """What went wrong, in a short word that is safe to put in the audit log."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class SsoIdentity:
    issuer: str
    subject: str
    username_hint: str | None
    email: str | None
    email_verified: bool


def http_json(url: str, form: dict[str, str] | None = None, timeout: float = 10.0) -> dict[str, Any]:
    """Read JSON from the configured provider. Never logs or returns the body on failure."""
    data = None
    headers = {"Accept": "application/json"}
    if form is not None:
        data = urllib.parse.urlencode(form).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = urllib.request.Request(  # noqa: S310 (scheme and address checked by the caller)
        url, data=data, headers=headers, method="POST" if form is not None else "GET"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310  # nosec B310
            if answer.status != 200:
                raise SsoError("provider")
            body = answer.read(MAX_RESPONSE_BYTES + 1)
    except SsoError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise SsoError("provider") from None
    if len(body) > MAX_RESPONSE_BYTES:
        raise SsoError("provider")
    try:
        parsed = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise SsoError("provider") from None
    if not isinstance(parsed, dict):
        raise SsoError("provider")
    return parsed


def _with_query(url: str, extra: dict[str, str]) -> str:
    parts = urllib.parse.urlsplit(url)
    query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    query.extend(extra.items())
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


class OidcProvider:
    """The hospital's OpenID Connect endpoints, keys and token checks."""

    def __init__(self, settings: Settings, tokens: TokenService):
        self.issuer = settings.sso_issuer.rstrip("/")
        self.client_id = settings.sso_client_id
        self._client_secret = settings.sso_client_secret.get_secret_value()
        self.redirect_url = settings.sso_redirect_url
        self.scopes = settings.sso_scopes
        self._production = settings.production
        self._tokens = tokens
        self._lock = threading.RLock()
        self._metadata: dict[str, Any] | None = None
        self._metadata_until = 0.0
        self._keys: list[dict[str, Any]] | None = None
        self._keys_until = 0.0
        self._transport: Callable[..., dict[str, Any]] | None = None  # replaced in tests

    def _allowed(self, url: str) -> bool:
        parts = urllib.parse.urlsplit(url)
        allowed_schemes = ("https",) if self._production else ("http", "https")
        return (
            parts.scheme in allowed_schemes
            and bool(parts.netloc)
            and not parts.username
            and not parts.password
        )

    def _json(self, url: str, form: dict[str, str] | None = None) -> dict[str, Any]:
        if not self._allowed(url):
            raise SsoError("provider")
        call = self._transport or http_json
        try:
            answer = call(url, form=form)
        except SsoError:
            raise
        except Exception:
            raise SsoError("provider") from None
        if not isinstance(answer, dict):
            raise SsoError("provider")
        return answer

    def _discover(self) -> dict[str, Any]:
        with self._lock:
            now = time.monotonic()
            if self._metadata is not None and now < self._metadata_until:
                return self._metadata
            answer = self._json(self.issuer + "/.well-known/openid-configuration")
            required = ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri")
            if any(not isinstance(answer.get(name), str) or not answer[name] for name in required):
                raise SsoError("provider")
            if answer["issuer"].rstrip("/") != self.issuer:
                raise SsoError("provider")
            for name in required[1:]:
                if not self._allowed(answer[name]):
                    raise SsoError("provider")
            self._metadata = answer
            self._metadata_until = now + CACHE_SECONDS
            return answer

    def _signing_keys(self, refresh: bool = False) -> list[dict[str, Any]]:
        with self._lock:
            now = time.monotonic()
            if not refresh and self._keys is not None and now < self._keys_until:
                return self._keys
            metadata = self._discover()
            answer = self._json(metadata["jwks_uri"])
            keys = answer.get("keys")
            if not isinstance(keys, list) or not keys or len(keys) > 100:
                raise SsoError("provider")
            clean = [
                key
                for key in keys
                if isinstance(key, dict)
                and key.get("kty") in ("RSA", "EC")
                and key.get("use") in (None, "sig")
            ]
            if not clean:
                raise SsoError("provider")
            self._keys = clean
            self._keys_until = now + CACHE_SECONDS
            return clean

    def _signing_key(self, kid: Any, algorithm: str) -> Any:
        if kid is not None and not isinstance(kid, str):
            raise SsoError("token")

        def pick(keys: list[dict[str, Any]]) -> dict[str, Any] | None:
            matches = [
                key
                for key in keys
                if key.get("alg") in (None, algorithm) and (kid is None or key.get("kid") == kid)
            ]
            return matches[0] if len(matches) == 1 else None

        key = pick(self._signing_keys())
        if key is None:
            key = pick(self._signing_keys(refresh=True))  # the provider may have rotated its keys
        if key is None:
            raise SsoError("token")
        try:
            return jwt.PyJWK(key).key
        except jwt.PyJWTError:
            raise SsoError("token") from None

    def _claims(self, id_token: str, nonce: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(id_token)
        except jwt.PyJWTError:
            raise SsoError("token") from None
        algorithm = header.get("alg")
        if algorithm not in ALLOWED_ALGORITHMS:
            raise SsoError("token")
        key = self._signing_key(header.get("kid"), algorithm)
        metadata = self._discover()
        try:
            claims = jwt.decode(
                id_token,
                key,
                algorithms=[algorithm],
                audience=self.client_id,
                issuer=metadata["issuer"],
                options={"require": ["exp", "iat", "sub", "nonce"]},
            )
        except jwt.PyJWTError:
            raise SsoError("token") from None
        audience = claims.get("aud")
        if isinstance(audience, list) and len(audience) > 1 and claims.get("azp") != self.client_id:
            raise SsoError("token")
        token_nonce = claims.get("nonce")
        if not isinstance(token_nonce, str) or not hmac.compare_digest(
            token_nonce.encode("utf-8"), nonce.encode("utf-8")
        ):
            raise SsoError("token")
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject or len(subject) > 255:
            raise SsoError("token")
        return claims

    def start(self) -> tuple[str, str]:
        """Where to send the browser, and the signed cookie that must come back with the answer."""
        metadata = self._discover()
        state, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
            .rstrip(b"=")
            .decode("ascii")
        )
        url = _with_query(
            metadata["authorization_endpoint"],
            {
                "response_type": "code",
                "client_id": self.client_id,
                "redirect_uri": self.redirect_url,
                "scope": self.scopes,
                "state": state,
                "nonce": nonce,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            },
        )
        return url, self._tokens.sign_sso_state(state, nonce, verifier)

    def callback(self, state_token: str | None, code: str | None, state: str | None) -> SsoIdentity:
        """Check the returning browser, exchange the code and verify the provider's signed answer."""
        if not state_token or not code or not state:
            raise SsoError("state")
        try:
            saved = self._tokens.open_sso_state(state_token)
        except AuthenticationError:
            raise SsoError("state") from None
        if not all(isinstance(saved.get(name), str) for name in ("state", "nonce", "verifier")):
            raise SsoError("state")
        if len(state) > 256 or not hmac.compare_digest(saved["state"].encode("utf-8"), state.encode("utf-8")):
            raise SsoError("state")
        if len(code) > 4096:
            raise SsoError("provider")
        metadata = self._discover()
        tokens = self._json(
            metadata["token_endpoint"],
            form={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self.redirect_url,
                "client_id": self.client_id,
                "client_secret": self._client_secret,
                "code_verifier": saved["verifier"],
            },
        )
        id_token = tokens.get("id_token")
        if not isinstance(id_token, str) or not id_token or len(id_token) > 100_000:
            raise SsoError("token")
        claims = self._claims(id_token, saved["nonce"])
        email = claims.get("email")
        if not isinstance(email, str) or len(email) > 320 or email.count("@") != 1:
            email = None
        hint = claims.get("preferred_username")
        if not isinstance(hint, str) or not hint:
            hint = email
        verified = claims.get("email_verified") is True
        return SsoIdentity(
            issuer=metadata["issuer"],
            subject=claims["sub"],
            username_hint=hint,
            email=email.lower() if email and verified else None,
            email_verified=verified,
        )


class SsoService:
    """Turns a verified provider identity into a local session, creating the account on first visit."""

    def __init__(
        self,
        settings: Settings,
        provider: OidcProvider,
        identities: SsoIdentityStore,
        users: UserRepository,
        hasher: PasswordHasher,
        auth: AuthService,
        audit: AuditLog,
    ):
        self._provider = provider
        self._identities, self._users = identities, users
        self._hasher, self._auth, self._audit = hasher, auth, audit
        self._reserved = {name.lower() for name in (DEMO_USERNAME, settings.admin_username)}
        self._domains = set(settings.sso_allowed_domains)

    def start(self) -> tuple[str, str]:
        return self._provider.start()

    def finish(self, state_token: str | None, code: str | None, state: str | None, ip: str) -> Session:
        try:
            identity = self._provider.callback(state_token, code, state)
        except SsoError as error:
            self._audit.record(AuditEvent("sso", "sso_failed", error.reason, ip=ip))
            raise
        if self._domains:
            domain = ""
            if identity.email and "@" in identity.email:
                domain = identity.email.rsplit("@", 1)[1].lower()
            if not identity.email_verified or domain not in self._domains:
                self._audit.record(AuditEvent("sso", "sso_failed", "domain", ip=ip))
                raise SsoError("domain")
        linked = self._identities.find(identity.issuer, identity.subject)
        if linked is not None:
            user = self._users.get(linked)
            if not user or not user.active:
                self._audit.record(AuditEvent("sso", "sso_failed", "account", ip=ip))
                raise SsoError("account")
            self._audit.record(AuditEvent(user.username, "sso_login", ip=ip))
            return self._auth.open_session(user)
        user = self._new_user(identity)
        linked = self._identities.add(identity.issuer, identity.subject, user.id, identity.email)
        if not linked:  # another request linked this person at the same moment
            existing = self._identities.find(identity.issuer, identity.subject)
            other = self._users.get(existing) if existing is not None else None
            self._users.set_active(user.id, False)  # the account just made is not used
            if not other or not other.active:
                self._audit.record(AuditEvent("sso", "sso_failed", "account", ip=ip))
                raise SsoError("account")
            self._audit.record(AuditEvent(other.username, "sso_login", ip=ip))
            return self._auth.open_session(other)
        self._audit.record(AuditEvent(user.username, "sso_login", "new account", ip=ip))
        return self._auth.open_session(user)

    def _new_user(self, identity: SsoIdentity) -> User:
        for _ in range(5):
            name = self._free_name(identity.username_hint)
            user = self._users.add_unique(name, self._hasher.hash(secrets.token_urlsafe(32)), Role.MEMBER)
            if user is not None:
                return user
        raise SsoError("account")

    def _free_name(self, hint: str | None) -> str:
        base = hint.strip() if hint else ""
        if "@" in base:
            base = base.split("@", 1)[0]
        base = re.sub(r"[^A-Za-z0-9_.-]+", "-", base).strip("-._")
        if len(base) < 3:
            base = "sso-user"
        base = base[:28]

        def free(candidate: str) -> bool:
            return candidate.lower() not in self._reserved and not self._users.taken(candidate)

        if free(base):
            return base
        for number in range(2, 100):
            suffix = f"-{number}"
            candidate = base[: 32 - len(suffix)] + suffix
            if free(candidate):
                return candidate
        for _ in range(10):
            candidate = "sso-" + secrets.token_hex(4)
            if free(candidate):
                return candidate
        raise SsoError("account")
