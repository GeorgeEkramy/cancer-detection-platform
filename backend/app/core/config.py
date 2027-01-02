"""Settings from environment variables (prefix ``EARLYLIGHT_``). Secrets have no defaults."""

import logging
import re
import secrets
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EARLYLIGHT_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./earlylight.db"
    rate_limit_storage: str = "memory://"  # "database" or redis://host:6379 to share limits across instances
    artifacts_dir: str = "artifacts"
    static_dir: str = ""  # serve the built web app from here too (one-container hosting)
    demo: bool = False  # let visitors enter a shared account without a password
    signup: bool = False  # let anyone create an account; each then sees only their own records

    jwt_secret: SecretStr = SecretStr("")
    access_token_minutes: int = Field(15, ge=1, le=60)
    refresh_token_days: int = Field(7, ge=1, le=30)

    admin_username: str = "admin"
    admin_password: SecretStr = SecretStr("")

    # Single sign-on with a hospital's OpenID Connect provider. All four must be set together.
    sso_issuer: str = ""
    sso_client_id: str = ""
    sso_client_secret: SecretStr = SecretStr("")
    sso_redirect_url: str = ""  # the public address of /api/v1/auth/sso/callback
    sso_scopes: str = "openid email profile"
    sso_allowed_domains: list[str] = []  # optional email domains allowed to create an account

    # Hospital studies over DICOMweb (QIDO-RS and WADO-RS). Set the address to switch it on.
    dicomweb_url: str = ""  # the archive's DICOMweb root, e.g. https://pacs.hospital.example/dicom-web
    dicomweb_token: SecretStr = SecretStr("")  # sent as a bearer token; or set a username and password
    dicomweb_username: str = ""
    dicomweb_password: SecretStr = SecretStr("")

    cors_origins: list[str] = ["http://localhost:5173"]
    allowed_hosts: list[str] = ["localhost", "127.0.0.1", "testserver"]
    enable_docs: bool | None = None

    limit_default: str = "300/minute"
    limit_login: str = "10/minute"
    limit_analyse: str = "30/minute"
    limit_signup: str = "5/hour"
    limit_dicomweb: str = "60/minute"  # searches and pictures from the hospital archive, per account
    limit_second_factor: str = "20/day"  # tries at a six-digit code, per account
    max_body_bytes: int = 6_000_000  # a PNG of a whole screen is usually well under this
    # Audit events hold names and addresses: they are removed once this old.
    audit_retention_days: int = Field(365, ge=1, le=3650)
    # Pictures the models work on at once in one process; the rest wait. Memory grows with each one.
    inference_slots: int = Field(2, ge=1, le=32)

    @field_validator("database_url")
    @classmethod
    def _installed_driver(cls, url: str) -> str:
        """Hosted PostgreSQL hands out postgres:// or postgresql:// addresses: name the driver we ship."""
        return re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", url)

    @property
    def production(self) -> bool:
        return self.environment == "production"

    @property
    def docs_enabled(self) -> bool:
        return not self.production if self.enable_docs is None else self.enable_docs

    @property
    def sso_enabled(self) -> bool:
        return all(
            (
                self.sso_issuer,
                self.sso_client_id,
                self.sso_client_secret.get_secret_value(),
                self.sso_redirect_url,
            )
        )

    @property
    def dicomweb_enabled(self) -> bool:
        return bool(self.dicomweb_url)

    @model_validator(mode="after")
    def _check_secrets(self):
        secret = self.jwt_secret.get_secret_value()
        if len(secret) < 32:
            if self.production or secret:
                raise ValueError("EARLYLIGHT_JWT_SECRET must be at least 32 characters")
            logger.warning("EARLYLIGHT_JWT_SECRET not set: using a random one, sessions end on restart")
            self.jwt_secret = SecretStr(secrets.token_urlsafe(48))
        sso = (
            self.sso_issuer,
            self.sso_client_id,
            self.sso_client_secret.get_secret_value(),
            self.sso_redirect_url,
        )
        if any(sso) and not all(sso):
            raise ValueError(
                "Set EARLYLIGHT_SSO_ISSUER, EARLYLIGHT_SSO_CLIENT_ID, EARLYLIGHT_SSO_CLIENT_SECRET and "
                "EARLYLIGHT_SSO_REDIRECT_URL together"
            )
        if all(sso):
            for name, value in (
                ("EARLYLIGHT_SSO_ISSUER", self.sso_issuer),
                ("EARLYLIGHT_SSO_REDIRECT_URL", self.sso_redirect_url),
            ):
                parts = urlsplit(value)
                if (
                    parts.scheme not in ("http", "https")
                    or not parts.netloc
                    or parts.username
                    or parts.query
                    or parts.fragment
                ):
                    raise ValueError(f"{name} must be a plain http(s) address")
                if self.production and parts.scheme != "https":
                    raise ValueError(f"{name} must use https in production")
            if "openid" not in self.sso_scopes.split():
                raise ValueError("EARLYLIGHT_SSO_SCOPES must include openid")
            self.sso_allowed_domains = [
                domain.strip().lower().lstrip("@") for domain in self.sso_allowed_domains if domain.strip()
            ]
        archive = self.dicomweb_url.strip()
        self.dicomweb_url = archive.rstrip("/")
        username, password = self.dicomweb_username.strip(), self.dicomweb_password.get_secret_value()
        token = self.dicomweb_token.get_secret_value()
        if not archive and (token or username or password):
            raise ValueError(
                "Set EARLYLIGHT_DICOMWEB_URL to use the hospital archive, or clear its sign-in settings"
            )
        if bool(username) != bool(password):
            raise ValueError("Set EARLYLIGHT_DICOMWEB_USERNAME and EARLYLIGHT_DICOMWEB_PASSWORD together")
        if token and username:
            raise ValueError("Use either EARLYLIGHT_DICOMWEB_TOKEN or the username and password, not both")
        if archive:
            parts = urlsplit(archive)
            if (
                parts.scheme not in ("http", "https")
                or not parts.netloc
                or parts.username
                or parts.password
                or parts.query
                or parts.fragment
            ):
                raise ValueError("EARLYLIGHT_DICOMWEB_URL must be a plain http(s) address")
            if self.production and parts.scheme != "https":
                raise ValueError("EARLYLIGHT_DICOMWEB_URL must use https in production")
        self.dicomweb_username = username
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
