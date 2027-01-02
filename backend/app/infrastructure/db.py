"""SQLAlchemy models. All queries are built by the ORM, so values are always bound parameters."""

from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    Engine,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    func,
    inspect,
    select,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}


class UserRow(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16))
    active: Mapped[bool] = mapped_column(default=True)


class SsoIdentityRow(Base):
    """Links one identity at a hospital's sign-in provider to a local account."""

    __tablename__ = "sso_identities"
    __table_args__ = (UniqueConstraint("issuer", "subject", name="uq_sso_identity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    issuer: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    email: Mapped[str | None] = mapped_column(String(320), default=None)
    created_at: Mapped[datetime] = mapped_column(default=now)


class RefreshTokenRow(Base):
    __tablename__ = "refresh_tokens"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime]
    revoked: Mapped[bool] = mapped_column(default=False)


class RecoveryRow(Base):
    """What resets a forgotten password: the digest of a code only its owner has seen."""

    __tablename__ = "recovery_codes"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    digest: Mapped[str] = mapped_column(String(64))


class SecondFactorRow(Base):
    """An authenticator app: its secret encrypted, and the last code used."""

    __tablename__ = "second_factors"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    sealed_secret: Mapped[str] = mapped_column(String(255))
    confirmed: Mapped[bool] = mapped_column(default=False)
    last_step: Mapped[int] = mapped_column(default=0)


class ApiKeyRow(Base):
    """A program's key: its digest, and enough of it to recognise it in a list."""

    __tablename__ = "api_keys"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(40))
    prefix: Mapped[str] = mapped_column(String(16))
    digest: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=now)
    last_used_at: Mapped[datetime | None] = mapped_column(default=None)


class CaseRow(Base):
    """A case on a worklist. Its label is encrypted with a key that is not in the database."""

    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=now)
    created_by: Mapped[str] = mapped_column(String(64), index=True)
    task: Mapped[str] = mapped_column(String(16))
    sealed_title: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(String(16))
    probability: Mapped[float] = mapped_column(Float)
    reading: Mapped[str | None] = mapped_column(String(16), default=None)
    outcome: Mapped[str | None] = mapped_column(String(16), default=None)
    model: Mapped[str | None] = mapped_column(String(16), default=None)


class RateLimitRow(Base):
    """A counted request, shared by every instance. See ``rate_limit.SqlRateLimiter``."""

    __tablename__ = "rate_limit_hits"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(200), index=True)
    until: Mapped[float] = mapped_column(Float, index=True)  # seconds since 1970


class AuditRow(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(default=now, index=True)
    actor: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64))
    detail: Mapped[str] = mapped_column(String(255))
    ip: Mapped[str] = mapped_column(String(64))


def build_sessions(url: str) -> sessionmaker:
    sqlite = url.startswith("sqlite")
    options = (
        {"connect_args": {"check_same_thread": False, "timeout": 30}}
        if sqlite
        else {"pool_size": 10, "max_overflow": 20, "pool_pre_ping": True, "pool_recycle": 1800}
    )
    engine = create_engine(url, **options)
    if sqlite:

        @event.listens_for(engine, "connect")
        def _wal(connection, _):
            connection.execute("PRAGMA journal_mode=WAL")  # readers do not block the writer
            connection.execute("PRAGMA synchronous=NORMAL")

    return sessionmaker(engine, expire_on_commit=False)


def create_schema(sessions: sessionmaker) -> None:
    engine = sessions.kw["bind"]
    Base.metadata.create_all(engine)
    _add_new_columns(engine)


def _add_new_columns(engine: Engine) -> None:
    """create_all leaves a table that exists as it is. A column added since is added here. It has to be
    nullable, so that old rows stay valid. ponytail: columns only; use Alembic for more than that."""
    quote = engine.dialect.identifier_preparer.quote
    with engine.begin() as connection:
        if engine.dialect.name == "postgresql":  # one instance at a time, when several start together
            connection.execute(select(func.pg_advisory_xact_lock(func.hashtext("earlylight schema"))))
        existing = inspect(connection)
        for table in Base.metadata.sorted_tables:
            have = {column["name"] for column in existing.get_columns(table.name)}
            for column in table.columns:
                if column.name not in have:
                    kind = column.type.compile(engine.dialect)
                    connection.execute(
                        text(f"ALTER TABLE {quote(table.name)} ADD COLUMN {quote(column.name)} {kind}")
                    )
