"""Read-only dashboard queries."""

import math
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import IST, from_db, to_db, utcnow
from app.models import Payee, Report, Score
from app.services.state import distinct_reporters, is_confirmed_scam


def summary(session: Session, window_hours: int) -> dict:
    since = to_db(utcnow() - timedelta(hours=window_hours))
    rows = session.scalars(select(Score).where(Score.ts >= since)).all()
    latencies = sorted(r.latency_ms for r in rows)
    count = len(rows)
    return {
        "payments_scored": count,
        "tiers": {t: sum(r.tier == t for r in rows) for t in ("allow", "nudge", "hold", "block")},
        "cancelled": sum(r.decision == "cancelled" for r in rows),
        "continued": sum(r.decision == "continued" for r in rows),
        "reported": sum(r.reported for r in rows),
        "avg_latency_ms": round(sum(latencies) / count, 1) if count else 0,
        "p95_latency_ms": latencies[math.ceil(0.95 * count) - 1] if count else 0,
    }


def _local_iso(moment: datetime) -> str:
    return from_db(moment).astimezone(IST).isoformat(timespec="seconds")


def holds(session: Session, limit: int) -> dict:
    rows = session.scalars(
        select(Score).where(Score.tier.in_(["hold", "block"])).order_by(Score.ts.desc()).limit(limit)
    )
    return {
        "holds": [
            {
                "request_id": r.request_id, "timestamp": _local_iso(r.ts), "payer_id": r.payer_id,
                "payee_id": r.payee_id, "amount_inr": r.amount_inr, "risk": r.risk, "tier": r.tier,
                "reason_codes": [x["code"] for x in r.reasons],
                "outcome": r.decision, "reported": r.reported,
            }
            for r in rows
        ]
    }


def flagged_payees(session: Session) -> dict:
    now = utcnow()
    bands = dict(session.execute(select(Payee.payee_id, Payee.risk_band)).all())
    reported = session.scalars(select(Report.payee_id).where(Report.kind == "explicit").distinct())
    flagged = []
    for payee_id in sorted(set(reported) | {p for p, band in bands.items() if band > 0}):
        count = distinct_reporters(session, payee_id, now)
        band = bands.get(payee_id, 0)
        if count or band:
            flagged.append({"payee_id": payee_id, "reports_30d": count, "risk_band": band,
                            "confirmed_scam": is_confirmed_scam(count, band)})
    return {"payees": flagged}
