"""FastAPI application for contract v1.4. Run with: uvicorn app.main:create_app --factory"""

import uuid
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas
from app.config import Settings
from app.db import make_db, to_db
from app.models import Base, Score, User
from app.scoring.engine import load_engine
from app.services import dashboard, explain, feedback, seed, state, tiering


def get_session(request: Request):
    with request.app.state.sessions() as session:
        yield session


Db = Annotated[Session, Depends(get_session)]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = load_engine(settings)  # fails here, loudly, if the model is unavailable
    database, sessions = make_db(settings.db_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(database)
        with sessions() as session:
            if session.scalar(select(User).limit(1)) is None:
                seed.reset(session)
        yield
        database.dispose()

    app = FastAPI(title="Vigil API", version="1.4", lifespan=lifespan)
    app.state.sessions = sessions
    app.add_middleware(CORSMiddleware, allow_origins=settings.origins,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        # Never echo submitted values back: a rejected body may hold a PIN or card number.
        detail = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": detail})

    @app.get("/v1/health", response_model=schemas.Health)
    def health():
        return {"status": "ok", "model_version": engine.version, "scorer": engine.name}

    @app.post("/v1/score", response_model=schemas.ScoreResponse)
    def score(body: schemas.ScoreRequest, db: Db):
        started = perf_counter()
        payment = body.model_dump(exclude={"lang"})
        user = state.user_state(db, body.payer_id, body.payee_id, body.timestamp)
        payee = state.payee_state(db, body.payee_id, body.timestamp)
        features = engine.build_features(payment, user, payee)
        # The model reads 32-bit floats: a larger number becomes infinite and cannot be scored.
        features = {name: min(value, 1e12) for name, value in features.items()}
        model_risk, drivers = engine.scorer.score(features)
        ruled = engine.apply_rules(features, payee, model_risk)
        risk, tier = tiering.decide(ruled.risk, ruled.tier_floor, ruled.rule_hits)
        reasons = explain.reasons(features, drivers, ruled.forced_reasons, tier, body.lang)
        latency_ms = round((perf_counter() - started) * 1000)
        request_id = str(uuid.uuid4())
        db.add(Score(request_id=request_id, payer_id=body.payer_id, payee_id=body.payee_id,
                     amount_inr=body.amount_inr, request_type=body.request_type, risk=risk, tier=tier,
                     reasons=reasons, latency_ms=latency_ms, ts=to_db(body.timestamp)))
        db.commit()
        return {"request_id": request_id, "risk": risk, "tier": tier,
                "hold_seconds": tiering.hold_seconds(tier), "reasons": reasons,
                "safe_action": tiering.safe_action(tier), "latency_ms": latency_ms}

    @app.post("/v1/feedback")
    def give_feedback(body: schemas.FeedbackRequest, db: Db):
        try:
            return {"status": feedback.record(db, str(body.request_id), body.outcome)}
        except feedback.UnknownRequest:
            raise HTTPException(404, "unknown request_id") from None
        except feedback.ConflictingDecision:
            raise HTTPException(409, "a different decision is already recorded") from None

    @app.get("/v1/demo/personas")
    def personas(db: Db):
        samples = {u["payer_id"]: u["sample_payees"] for u in seed.load()["users"]}
        payees = {p["payee_id"]: {k: p[k] for k in ("payee_id", "label", "kind")}
                  for p in seed.load()["payees"]}
        return {"personas": [
            {"payer_id": u.payer_id, "name": u.name,
             "payees": [payees[i] for i in samples.get(u.payer_id, [])]}
            for u in db.scalars(select(User).order_by(User.payer_id))
        ]}

    @app.post("/v1/demo/reset")
    def reset(db: Db):
        seed.reset(db)
        return {"status": "ok"}

    @app.get("/v1/dashboard/summary")
    def summary(db: Db, window_hours: Annotated[int, Query(ge=1, le=8760)] = 24):
        return dashboard.summary(db, window_hours)

    @app.get("/v1/dashboard/holds")
    def holds(db: Db, limit: Annotated[int, Query(ge=1, le=500)] = 50):
        return dashboard.holds(db, limit)

    @app.get("/v1/dashboard/payees/flagged")
    def flagged(db: Db):
        return dashboard.flagged_payees(db)

    return app
