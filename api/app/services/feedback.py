"""Decisions, reports and candidate reports."""

from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.db import to_db, utcnow
from app.models import Payee, Payment, Report, Score
from app.services.state import REPORT_WINDOW

CANDIDATES_PER_REPORT = 3


class UnknownRequest(Exception):
    pass


class ConflictingDecision(Exception):
    pass


def record(session: Session, request_id: str, outcome: str, now: datetime | None = None) -> str:
    """Apply one feedback call and return "ok" or "already_recorded"."""
    when = to_db(now or utcnow())
    mine = Score.request_id == request_id
    # Write first: the conditional update takes the database write lock, so two
    # concurrent calls cannot both apply their side effects.
    if outcome == "reported":
        claim = update(Score).where(mine, Score.reported.is_(False)).values(reported=True)
    else:
        claim = update(Score).where(mine, Score.decision.is_(None)).values(decision=outcome)
    changed = session.execute(claim).rowcount
    score = session.get(Score, request_id)
    if score is None:
        raise UnknownRequest
    if not changed:
        if outcome == "reported" or score.decision == outcome:
            return "already_recorded"
        raise ConflictingDecision

    if outcome == "reported":
        _report(session, score, when)
    elif outcome == "continued":
        _complete(session, score)
    elif score.tier in ("hold", "block") and not score.reported:
        _add_candidate(session, score, when)
    session.commit()
    return "ok"


def _report(session: Session, score: Score, when: datetime) -> None:
    session.add(Report(payee_id=score.payee_id, reporter_id=score.payer_id, kind="explicit", ts=when))
    session.execute(
        delete(Report).where(Report.kind == "candidate", Report.request_id == score.request_id)
    )


def _complete(session: Session, score: Score) -> None:
    session.add(
        Payment(
            payer_id=score.payer_id, payee_id=score.payee_id, amount_inr=score.amount_inr,
            ts=score.ts, request_type=score.request_type, status="completed",
        )
    )
    payee = session.get(Payee, score.payee_id)
    if payee is None:
        session.add(Payee(payee_id=score.payee_id, label=score.payee_id, kind="new",
                          first_seen_ts=score.ts, risk_band=0))
    elif payee.first_seen_ts is None or payee.first_seen_ts > score.ts:
        payee.first_seen_ts = score.ts


def _add_candidate(session: Session, score: Score, when: datetime) -> None:
    candidates = (Report.payee_id == score.payee_id, Report.kind == "candidate")
    # One unconsumed candidate per payer per payee: the newer cancellation replaces it.
    session.execute(delete(Report).where(*candidates, Report.reporter_id == score.payer_id))
    session.add(Report(payee_id=score.payee_id, reporter_id=score.payer_id, kind="candidate",
                       ts=when, request_id=score.request_id))
    session.flush()

    recent = session.scalars(
        select(Report)
        .where(*candidates, Report.ts >= when - REPORT_WINDOW, Report.ts <= when)
        .order_by(Report.ts.desc())
    ).all()
    if len(recent) < CANDIDATES_PER_REPORT:
        return
    prefix = f"cand_{score.payee_id}_"
    done = session.scalar(
        select(func.count()).where(
            Report.payee_id == score.payee_id,
            Report.kind == "explicit",
            Report.reporter_id.startswith(prefix, autoescape=True),
        )
    )
    session.add(Report(payee_id=score.payee_id, reporter_id=f"{prefix}{done + 1}", kind="explicit", ts=when))
    for used in recent[:CANDIDATES_PER_REPORT]:
        session.delete(used)  # consumed candidates can never be reused
