"""Demo data. Dates in the seed file are stored as days before today (IST)."""

import json
from datetime import datetime, time, timedelta
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db import IST, to_db, utcnow
from app.models import Base, Payee, Payment, Report, User

SEED_FILE = Path(__file__).resolve().parents[2] / "seed" / "demo_seed.json"


def load() -> dict:
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


def reset(session: Session) -> None:
    """Delete everything and restore the seed, with dates relative to today."""
    data = load()
    today = utcnow().astimezone(IST).date()

    def at(days_ago: int, clock: str = "12:00") -> datetime:
        return to_db(datetime.combine(today - timedelta(days=days_ago), time.fromisoformat(clock), IST))

    for table in reversed(Base.metadata.sorted_tables):
        session.execute(delete(table))
    for p in data["payees"]:
        age = p["first_seen_days_ago"]
        session.add(Payee(payee_id=p["payee_id"], label=p["label"], kind=p["kind"],
                          first_seen_ts=None if age is None else at(age), risk_band=p["risk_band"]))
    for u in data["users"]:
        session.add(User(payer_id=u["payer_id"], name=u["name"], persona=u["persona"]))
        for days_ago, clock, payee_id, amount in u["payments"]:
            session.add(Payment(payer_id=u["payer_id"], payee_id=payee_id, amount_inr=amount,
                                ts=at(days_ago, clock), request_type="pay", status="completed"))
    for r in data["reports"]:
        session.add(Report(payee_id=r["payee_id"], reporter_id=r["reporter_id"], kind="explicit",
                           ts=at(r["days_ago"])))
    session.commit()
