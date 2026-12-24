"""Request and response models for contract v1.4."""

from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
)

Tier = Literal["allow", "nudge", "hold", "block"]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ScoreRequest(Request):
    payer_id: str = Field(min_length=1, max_length=64)
    payee_id: str = Field(min_length=1, max_length=64)
    amount_inr: float = Field(gt=0, strict=True, allow_inf_nan=False)
    request_type: Literal["pay", "pull", "link", "qr"]
    timestamp: AwareDatetime
    active_call: StrictBool
    call_minutes: float = Field(default=0, ge=0, strict=True, allow_inf_nan=False)
    lang: Literal["en", "hi", "te"] = "en"

    @field_validator("timestamp", mode="before")
    @classmethod
    def iso_string_only(cls, value):
        # Without this, a bare Unix number is accepted as a timezone-aware time.
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("timestamp must be an ISO-8601 string with offset")
        return value

    @field_validator("timestamp")
    @classmethod
    def sane_year(cls, value):
        if not 2000 <= value.year <= 2100:
            raise ValueError("timestamp year out of range")
        return value

    @field_validator("payer_id")
    @classmethod
    def not_reserved(cls, value):
        if value.startswith("cand_"):
            raise ValueError("the cand_ prefix is reserved")
        return value


class FeedbackRequest(Request):
    request_id: UUID
    outcome: Literal["cancelled", "continued", "reported"]


class Reason(BaseModel):
    code: str
    text: str


class ScoreResponse(BaseModel):
    request_id: UUID
    risk: float = Field(ge=0, le=1)
    tier: Tier
    hold_seconds: int
    reasons: list[Reason]
    safe_action: Literal["proceed", "cancel", "call_bank"]
    latency_ms: int


class Health(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    status: str
    model_version: str
    scorer: Literal["ml", "stub"]
