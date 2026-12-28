"""Plain data objects, independent of the web framework and the database."""

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from importlib.resources import files

DEMO_USERNAME = "demo-visitor"  # the shared account of the optional public demo

# What each check can answer, the harmless class first: the same list the models are trained with.
CLASSES = {
    task: tuple(config["classes"])
    for task, config in json.loads(files("earlylight_ml").joinpath("tasks.json").read_text("utf-8")).items()
}
UNSURE = "unsure"  # the model's or the clinician's answer when no class can be named
# A case never holds the picture or a patient's name.
MOST_CASES = 500  # per account


class Role(StrEnum):
    MEMBER = "member"
    ADMIN = "admin"


@dataclass(frozen=True)
class User:
    id: int
    username: str
    password_hash: str
    role: Role
    active: bool = True


@dataclass(frozen=True)
class SecondFactor:
    """An authenticator app on an account. In use once a first code has confirmed it."""

    sealed_secret: str
    confirmed: bool = False
    last_step: int = 0  # the 30-second step of the last accepted code, which cannot be used again


@dataclass(frozen=True)
class ApiKey:
    """A key a program uses. Only its first characters are kept in the clear, to tell keys apart."""

    id: int
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None = None


@dataclass(frozen=True)
class Principal:
    """The authenticated caller, as proven by the access token."""

    id: int
    username: str
    role: Role


@dataclass(frozen=True)
class Case:
    """One analysed picture on somebody's worklist: the answers only."""

    task: str
    title: str  # the owner's own label, such as a bed or study number
    answer: str
    probability: float
    created_by: str
    reading: str | None = None  # the clinician's answer, given before seeing the model's
    outcome: str | None = None  # what pathology or follow-up showed, added later
    id: int | None = None
    created_at: datetime | None = None
    model: str | None = None  # which released model file answered, as the start of its SHA-256


@dataclass(frozen=True)
class AuditEvent:
    actor: str
    action: str
    detail: str = ""
    ip: str = ""
    at: datetime | None = None


@dataclass(frozen=True)
class Page[T]:
    items: list[T] = field(default_factory=list)
    total: int = 0
