"""Composition root for each request: the only place concrete classes are chosen."""

from collections.abc import Iterator
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..core.errors import (
    AuthenticationError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
    UnavailableError,
)
from ..core.security import API_KEY_PREFIX
from ..domain.entities import DEMO_USERNAME, Principal, Role
from ..infrastructure.repositories import (
    SqlAccountStore,
    SqlApiKeyStore,
    SqlAuditLog,
    SqlCaseRepository,
    SqlRefreshTokenStore,
    SqlSecondFactorStore,
    SqlSsoIdentityStore,
    SqlUserRepository,
)
from ..services.account import AccountService
from ..services.api_keys import ApiKeyService
from ..services.auth import AuthService
from ..services.cases import CaseService
from ..services.dicomweb import DicomWebClient
from ..services.second_factor import SecondFactorService
from ..services.sso import SsoService

_bearer = HTTPBearer(auto_error=False)

# Routes marked with this also take an API key. Everything else needs a signed-in person.
MACHINE = {"x-api-key-allowed": True}


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as session:
        yield session


DbSession = Annotated[Session, Depends(get_session)]


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def audit_log(request: Request, session: DbSession) -> SqlAuditLog:
    return SqlAuditLog(session, timedelta(days=request.app.state.settings.audit_retention_days))


def second_factor_service(request: Request, session: DbSession) -> SecondFactorService:
    state = request.app.state
    return SecondFactorService(
        SqlSecondFactorStore(session),
        state.secrets,
        state.limiter,
        audit_log(request, session),
        state.settings.limit_second_factor,
    )


Second = Annotated[SecondFactorService, Depends(second_factor_service)]


def api_key_service(request: Request, session: DbSession) -> ApiKeyService:
    return ApiKeyService(
        SqlApiKeyStore(session),
        SqlUserRepository(session),
        request.app.state.secrets,
        audit_log(request, session),
    )


Keys = Annotated[ApiKeyService, Depends(api_key_service)]


def auth_service(request: Request, session: DbSession, second: Second) -> AuthService:
    state = request.app.state
    return AuthService(
        SqlUserRepository(session),
        SqlRefreshTokenStore(session),
        state.hasher,
        state.tokens,
        audit_log(request, session),
        second,
        state.settings.refresh_token_days,
    )


def sso_service(
    request: Request,
    session: DbSession,
    second: Second,
    auth: Annotated[AuthService, Depends(auth_service)],
) -> SsoService:
    state = request.app.state
    if state.oidc is None:
        raise NotFoundError("Single sign-on is not set up on this server.")
    return SsoService(
        state.settings,
        state.oidc,
        SqlSsoIdentityStore(session),
        SqlUserRepository(session),
        state.hasher,
        auth,
        audit_log(request, session),
    )


Sso = Annotated[SsoService, Depends(sso_service)]


def archive_client(request: Request) -> DicomWebClient:
    archive = request.app.state.dicomweb
    if archive is None:
        raise NotFoundError("The hospital archive is not set up on this server.")
    return archive


Archive = Annotated[DicomWebClient, Depends(archive_client)]


def account_service(
    request: Request,
    session: DbSession,
    auth: Annotated[AuthService, Depends(auth_service)],
    second: Second,
    keys: Keys,
) -> AccountService:
    state = request.app.state
    return AccountService(
        SqlUserRepository(session),
        SqlAccountStore(session),
        SqlRefreshTokenStore(session),
        state.hasher,
        auth,
        audit_log(request, session),
        second,
        SqlSecondFactorStore(session),
        keys,
        SqlApiKeyStore(session),
        reserved={state.settings.admin_username},
    )


def current_user(
    request: Request,
    session: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if not credentials:
        raise AuthenticationError("Please sign in to continue.", {"WWW-Authenticate": "Bearer"})
    if credentials.credentials.startswith(API_KEY_PREFIX):
        if not (request.scope["route"].openapi_extra or {}).get("x-api-key-allowed"):
            raise PermissionDeniedError("An API key can only analyse pictures. Sign in to do this.")
        return api_key_service(request, session).authenticate(credentials.credentials)
    caller = request.app.state.tokens.verify(credentials.credentials)
    # A token outlives its account by minutes: a deleted or disabled account must not keep working.
    user = SqlUserRepository(session).get(caller.id)
    if not user or not user.active or user.username != caller.username:
        raise AuthenticationError("Your session has ended. Please sign in again.")
    return caller


User = Annotated[Principal, Depends(current_user)]


def require_own_account(user: User) -> None:
    """Every demo visitor sees the same account: what one saved, the next would read."""
    if user.username == DEMO_USERNAME:
        raise PermissionDeniedError(
            "The demo is shared, so nothing can be saved in it. Create your own account to keep your results."
        )


OwnAccount = Depends(require_own_account)


def installed_model(task: str, request: Request):
    """The loaded model for the task named in the address."""
    if task not in request.app.state.models:
        raise UnavailableError("This check is not installed on this server.")
    return request.app.state.models[task]


def case_service(request: Request, session: DbSession, user: User) -> CaseService:
    # A case belongs to the person who saved it: nobody else reads it, administrators included.
    repository = SqlCaseRepository(session, request.app.state.secrets, user.username)
    return CaseService(repository, audit_log(request, session), user.username)


Cases = Annotated[CaseService, Depends(case_service)]


def require_admin(user: User) -> Principal:
    if user.role is not Role.ADMIN:
        raise PermissionDeniedError
    return user


Admin = Annotated[Principal, Depends(require_admin)]


def require_reader(user: User) -> Principal:
    """Who may read the admin screens: administrators, and demo visitors, who can change nothing."""
    if user.role is not Role.ADMIN and user.username != DEMO_USERNAME:
        raise PermissionDeniedError
    return user


Reader = Annotated[Principal, Depends(require_reader)]


def enforce_limit(request: Request, key: str, rule: str) -> None:
    if retry_after := request.app.state.limiter.check(key, rule):
        raise RateLimitedError(headers={"Retry-After": str(retry_after)})


def user_limit(setting: str):
    """Limit per authenticated user with the rule named by a ``Settings`` field."""

    def dependency(request: Request, user: User) -> None:
        # The demo is one account that every visitor shares: count each visitor's address apart, or a few busy
        # ones would shut everyone else out.
        who = f"{user.id}:{client_ip(request)}" if user.username == DEMO_USERNAME else str(user.id)
        enforce_limit(request, f"{setting}:{who}", getattr(request.app.state.settings, setting))

    return Depends(dependency)


def ip_limit(setting: str):
    def dependency(request: Request) -> None:
        rule = getattr(request.app.state.settings, setting)
        enforce_limit(request, f"{setting}:{client_ip(request)}", rule)

    return Depends(dependency)
