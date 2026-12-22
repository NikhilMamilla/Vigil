"""Payer and payee state as of a payment time, read from the database."""

import math
import statistics
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import TIERS
from app.db import IST, from_db, to_db
from app.models import Payee, Payment, Report

REPORT_WINDOW = timedelta(days=30)


def percentile_90(ordered: list[float]) -> float:
    """Linear interpolation between the closest ranks."""
    position = 0.9 * (len(ordered) - 1)
    low = math.floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def circular_mean_hour(hours: list[float]) -> float | None:
    if not hours:
        return None
    angles = [h * math.tau / 24 for h in hours]
    mean = math.atan2(sum(map(math.sin, angles)), sum(map(math.cos, angles)))
    return (mean * 24 / math.tau) % 24


def user_state(session: Session, payer_id: str, payee_id: str, at: datetime) -> dict:
    before = to_db(at)
    past = (Payment.payer_id == payer_id, Payment.status == "completed", Payment.ts < before)
    recent = session.scalars(
        select(Payment).where(*past).order_by(Payment.ts.desc()).limit(30)
    ).all()
    amounts = sorted(p.amount_inr for p in recent)
    local = [from_db(p.ts).astimezone(IST) for p in recent]
    last_hour = session.scalar(
        select(func.count()).where(*past, Payment.ts > before - timedelta(hours=1))
    )
    paid = session.scalar(select(func.count()).where(*past, Payment.payee_id == payee_id))
    return {
        "n_payments": len(recent),
        "median_amount": statistics.median(amounts) if amounts else None,
        "p90_amount": percentile_90(amounts) if amounts else None,
        "usual_hour": circular_mean_hour([t.hour + t.minute / 60 for t in local]),
        "payments_last_hour": last_hour,
        "has_paid_payee": paid > 0,
    }


def distinct_reporters(session: Session, payee_id: str, at: datetime) -> int:
    """Distinct reporter_ids in the 30 days before `at`. Candidates are not reports."""
    before = to_db(at)
    return session.scalar(
        select(func.count(func.distinct(Report.reporter_id))).where(
            Report.payee_id == payee_id,
            Report.kind == "explicit",
            Report.ts < before,
            Report.ts >= before - REPORT_WINDOW,
        )
    )


def is_confirmed_scam(reports_30d: int, risk_band: int) -> bool:
    limits = TIERS["confirmed_scam"]
    return reports_30d >= limits["min_distinct_reports_30d"] or risk_band >= limits["or_risk_band"]


def payee_state(session: Session, payee_id: str, at: datetime) -> dict:
    payee = session.get(Payee, payee_id)
    seen = payee.first_seen_ts if payee else None
    band = payee.risk_band if payee else 0
    reports = distinct_reporters(session, payee_id, at)
    return {
        "first_seen_ts": from_db(seen) if seen and seen <= to_db(at) else None,
        "reports_30d": reports,
        "risk_band": band,
        "confirmed_scam": is_confirmed_scam(reports, band),
    }
