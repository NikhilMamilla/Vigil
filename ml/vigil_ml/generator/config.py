from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
DAY = 86_400

REQUEST_TYPES = ("pay", "qr", "link", "pull")
SCENARIOS = ("impersonation", "pull_trap", "mule")
REASON_CODES = tuple(f"R{i:02d}" for i in range(1, 11))


@dataclass(frozen=True)
class Config:
    users: int = 3000
    days: int = 90
    seed: int = 42
    scam_rate: float = 0.005  # share of all payments that are scams
    start_date: str = "2026-09-01"  # local (IST) midnight

    # Honest behaviour
    honest_request_mix: tuple = (0.70, 0.26, 0.025, 0.015)  # pay, qr, link, pull
    honest_new_payee_rate: float = 0.06
    honest_risk_band1_rate: float = 0.02
    honest_risk_band2_rate: float = 0.003  # fraud-indicator false positives; honest band 3 is never drawn
    honest_young_person_share: float = 0.12  # honest new person payees with a 1 to 30 day old account
    honest_reported_payee_share: float = 0.004  # person payees carrying one old report
    n_merchants: int = 4000

    # Scams
    scenario_mix: tuple = (0.40, 0.35, 0.25)  # impersonation, pull_trap, mule
    mask_rate: float = 0.20  # chance a scam hides one signal
    scam_old_payee_share: float = 0.30  # impersonation/pull_trap payees with a 30 to 400 day old account
    mule_victims_per_mule: int = 5
    repeat_report_rate: float = 0.10  # same reporter files a second report

    @property
    def start_epoch(self) -> int:
        d = datetime.fromisoformat(self.start_date).replace(tzinfo=IST)
        return int(d.timestamp())

    @property
    def end_epoch(self) -> int:
        return self.start_epoch + self.days * DAY
