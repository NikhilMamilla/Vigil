"""ORM tables."""

from datetime import datetime

from sqlalchemy import JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    payer_id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    persona: Mapped[str]


class Payee(Base):
    __tablename__ = "payees"
    payee_id: Mapped[str] = mapped_column(primary_key=True)
    label: Mapped[str]
    kind: Mapped[str]
    first_seen_ts: Mapped[datetime | None]
    risk_band: Mapped[int] = mapped_column(default=0)


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    payer_id: Mapped[str] = mapped_column(index=True)
    payee_id: Mapped[str]
    amount_inr: Mapped[float]
    ts: Mapped[datetime]
    request_type: Mapped[str]
    status: Mapped[str]


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    payee_id: Mapped[str] = mapped_column(index=True)
    reporter_id: Mapped[str]
    kind: Mapped[str]  # explicit | candidate (candidates never count as reports)
    ts: Mapped[datetime]
    request_id: Mapped[str | None]  # set on candidates so a later report can remove them


class Score(Base):
    __tablename__ = "scores"
    request_id: Mapped[str] = mapped_column(primary_key=True)
    payer_id: Mapped[str]
    payee_id: Mapped[str]
    amount_inr: Mapped[float]
    request_type: Mapped[str]
    risk: Mapped[float]
    tier: Mapped[str]
    reasons: Mapped[list] = mapped_column(JSON)
    latency_ms: Mapped[int]
    ts: Mapped[datetime] = mapped_column(index=True)
    decision: Mapped[str | None]  # cancelled | continued
    reported: Mapped[bool] = mapped_column(default=False)
