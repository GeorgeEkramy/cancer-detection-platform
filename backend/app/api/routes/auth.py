"""Sessions. The refresh token lives in an HttpOnly cookie that scripts cannot read."""

from typing import Annotated
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Cookie, Depends, Header, Request, Response
from fastapi.responses import RedirectResponse

from ...core.errors import AuthenticationError, NotFoundError, PermissionDeniedError
from ...services.auth import AuthService, Session
from ...services.sso import SsoError
from ..deps import Sso, User, auth_service, client_ip, enforce_limit, ip_limit
from ..schemas import LoginRequest, SessionResponse

router = APIRouter(prefix="/auth", tags=["auth"])
Auth = Annotated[AuthService, Depends(auth_service)]
COOKIE, COOKIE_PATH = "refresh_token", "/api/v1/auth"
SSO_COOKIE, SSO_COOKIE_PATH, SSO_COOKIE_MAX_AGE = "sso_state", "/api/v1/auth/sso", 600
SSO_REASONS = {"state", "provider", "token", "domain", "account"}


def csrf_guard(x_requested_with: Annotated[str | None, Header()] = None) -> None:
    """A cross-site page cannot add this header without a CORS preflight, which is refused."""
    if x_requested_with != "earlylight":
        raise PermissionDeniedError("This request did not come from the app, so it was refused.")


def respond(
    request: Request, response: Response, session: Session, recovery_code: str | None = None
) -> SessionResponse:
    settings = request.app.state.settings
    response.set_cookie(
        COOKIE,
        session.refresh_token,
        max_age=settings.refresh_token_days * 86_400,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.production,
        samesite="strict",
    )
    return SessionResponse(
        access_token=session.access_token,
        expires_in=int(request.app.state.tokens.access_lifetime.total_seconds()),
        username=session.user.username,
        role=session.user.role,
        recovery_code=recovery_code,
    )


@router.post("/login", dependencies=[ip_limit("limit_login")])
def login(body: LoginRequest, request: Request, response: Response, auth: Auth) -> SessionResponse:
    # Also limit per account, so a distributed guessing attack is slowed too.
    enforce_limit(request, f"login-user:{body.username.lower()}", request.app.state.settings.limit_login)
    session = auth.login(body.username, body.password, client_ip(request), body.code)
    return respond(request, response, session)


@router.get("/options")
def options(request: Request) -> dict:
    """What a visitor can do without being given an account."""
    settings = request.app.state.settings
    return {
        "demo": settings.demo,
        "signup": settings.signup,
        "sso": settings.sso_enabled,
        "dicomweb": settings.dicomweb_enabled,
    }


def _app_home(request: Request) -> str:
    """The app's own front page: the origin of the configured callback address."""
    parts = urlsplit(request.app.state.settings.sso_redirect_url)
    return urlunsplit((parts.scheme, parts.netloc, "/", "", ""))


@router.get("/sso/start", dependencies=[ip_limit("limit_login")])
def sso_start(request: Request, sso: Sso) -> RedirectResponse:
    """Send the browser to the hospital's sign-in provider, with a signed cookie that must come back."""
    url, state_token = sso.start()
    response = RedirectResponse(url, status_code=303)
    response.set_cookie(
        SSO_COOKIE,
        state_token,
        max_age=SSO_COOKIE_MAX_AGE,
        path=SSO_COOKIE_PATH,
        httponly=True,
        secure=request.app.state.settings.production,
        samesite="lax",  # the provider returns by a top-level navigation from another site
    )
    return response


@router.get("/sso/callback", dependencies=[ip_limit("limit_login")])
def sso_callback(
    request: Request,
    sso: Sso,
    state: str | None = None,
    code: str | None = None,
    sso_state: Annotated[str | None, Cookie()] = None,
) -> RedirectResponse:
    """Finish sign-in and return to the app. The access token never travels in an address."""
    try:
        session = sso.finish(sso_state, code, state, client_ip(request))
    except SsoError as error:
        reason = error.reason if error.reason in SSO_REASONS else "failed"
        response = RedirectResponse(f"{_app_home(request)}login?sso_error={reason}", status_code=303)
        response.delete_cookie(SSO_COOKIE, path=SSO_COOKIE_PATH)
        return response
    response = RedirectResponse(_app_home(request), status_code=303)
    respond(
        request, response, session
    )  # the refresh cookie; the page then asks for its short-lived access token
    response.delete_cookie(SSO_COOKIE, path=SSO_COOKIE_PATH)
    return response


@router.post("/demo", dependencies=[Depends(csrf_guard), ip_limit("limit_login")])
def demo(request: Request, response: Response, auth: Auth) -> SessionResponse:
    if not request.app.state.settings.demo:
        raise NotFoundError("The demo is not open on this server.")
    return respond(request, response, auth.demo_login(client_ip(request)))


@router.post("/refresh", dependencies=[Depends(csrf_guard), ip_limit("limit_default")])
def refresh(
    request: Request,
    response: Response,
    auth: Auth,
    refresh_token: Annotated[str | None, Cookie()] = None,
) -> SessionResponse:
    if not refresh_token:
        raise AuthenticationError("Your session has ended. Please sign in again.")
    return respond(request, response, auth.refresh(refresh_token, client_ip(request)))


@router.post("/logout", status_code=204, dependencies=[Depends(csrf_guard)])
def logout(response: Response, auth: Auth, refresh_token: Annotated[str | None, Cookie()] = None) -> None:
    if refresh_token:
        auth.logout(refresh_token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/me")
def me(user: User) -> dict:
    return {"username": user.username, "role": user.role}
