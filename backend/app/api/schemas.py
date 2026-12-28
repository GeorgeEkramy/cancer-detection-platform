"""Request and response contracts. Unknown fields and non-finite numbers are rejected."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from ..domain.entities import CLASSES, UNSURE, Role


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Username = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.\-]{3,32}$")]
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
Code = Annotated[str, StringConstraints(pattern=r"^\d{6}$")]  # from an authenticator app


class LoginRequest(Strict):
    username: Username
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    code: Code | None = None


OldPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class RegisterRequest(Strict):
    username: Username
    password: Password


class ResetRequest(Strict):
    username: Username
    recovery_code: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    new_password: Password


class PasswordChange(Strict):
    current_password: OldPassword
    new_password: Password


class PasswordConfirm(Strict):
    password: OldPassword


class CodeConfirm(Strict):
    code: Code


class PasswordAndCode(Strict):
    password: OldPassword
    code: Code


class NewApiKey(Strict):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[^\x00-\x1f<>]+$")
    password: str = Field(min_length=1, max_length=128)


class ApiKeyView(BaseModel):
    id: int
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyCreated(ApiKeyView):
    key: str


class TwoStepStatus(BaseModel):
    enabled: bool


class TwoStepSetup(BaseModel):
    secret: str  # to type into the app when its camera cannot be used
    uri: str
    qr: str  # the same address as a picture, in a data: URL


class RecoveryCodeResponse(BaseModel):
    recovery_code: str


class SessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    username: str
    role: Role
    recovery_code: str | None = None  # shown once, when an account is made or reset


class UserCreate(Strict):
    username: Username
    password: Password
    role: Role = Role.MEMBER


class UserState(Strict):
    active: bool


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: Role
    active: bool


class AuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    at: datetime
    actor: str
    action: str
    detail: str
    ip: str


Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f<>]+$")
]
Task = Annotated[str, StringConstraints(pattern=r"^[a-z]{1,16}$")]


class Lesion(BaseModel):
    long: float  # in the uploaded picture's pixels
    short: float
    ends: list[list[int]]


class Analysis(BaseModel):
    answer: str  # one of the check's classes, "unsure", or "other_kind" for the wrong sort of picture
    probability: float | None  # of anything but the harmless class
    probabilities: dict[str, float] | None
    lesion: Lesion | None
    outline: str | None  # PNG data addresses whose transparency is the shape
    heat: str | None
    width: int
    height: int


class Answers(Strict):
    """What the patient says about a skin spot. All of it optional."""

    age: int | None = Field(default=None, ge=0, le=120)
    region: Annotated[str, StringConstraints(pattern=r"^[A-Z]{1,16}$")] | None = None
    itch: bool | None = None
    grew: bool | None = None
    hurt: bool | None = None
    changed: bool | None = None
    bleed: bool | None = None
    elevation: bool | None = None


class OutlookIn(Strict):
    type: Annotated[str, StringConstraints(pattern=r"^[A-Z]{2,4}$")]
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["female", "male"] | None = None
    stage: Literal["I", "II", "III", "IV"] | None = None
    grade: Literal["G1", "G2", "G3", "G4"] | None = None


class Outlook(BaseModel):
    years: list[int]
    survival: list[float]  # one per year
    low: list[float]  # 95% of refits were above this
    high: list[float]
    curve: list[float]  # month by month from diagnosis
    inputs: dict[str, float]  # each answer's effect: a hazard ratio against the average patient
    patients: int
    events: int
    concordance: float | None  # how well patients of this cancer were ordered in the test; None if too few


class Outlooks(BaseModel):
    OS: Outlook | None = None
    PFI: Outlook | None = None


Word = Annotated[str, StringConstraints(pattern=r"^[a-z_]{1,16}$")]


class CaseIn(Strict):
    task: Literal[tuple(CLASSES)]
    title: Title
    answer: Word
    probability: float = Field(ge=0, le=1)
    reading: Word | None = None

    @field_validator("answer", "reading")
    @classmethod
    def one_of_the_checks_answers(cls, value: str | None, info: ValidationInfo) -> str | None:
        task = info.data.get("task")  # absent when the task itself was refused
        if value is not None and task and value not in (*CLASSES[task], UNSURE):
            raise PydanticCustomError("literal_error", "not an answer of this check")
        return value


class OutcomeIn(Strict):
    outcome: Word


class CaseView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task: str
    title: str
    answer: str
    probability: float
    reading: str | None
    outcome: str | None
    created_at: datetime


class CasePage(BaseModel):
    items: list[CaseView]
    total: int
