# Vigil

A pre-payment scam shield for UPI apps. One API call before the PIN returns a risk score, a tier (`allow`, `nudge`, `hold`, `block`) and up to three plain-language reasons.

**Status:** prototype under development; all evaluation is on synthetic data; no real bank or UPI integration.

## Layout

| Path | Contents | Owner |
|------|----------|-------|
| `ml/` | Features, rules, scorer, training | Mukundh |
| `api/` | Scoring and dashboard API | Nikhil |
| `web/` | Demo app and dashboard | Nikhil |
| `contracts/` | Features, reason codes, tiers | Shared |
| `docs/` | Rules, architecture, API contract | Shared |

Start with [docs/ENGINEERING_RULES.md](docs/ENGINEERING_RULES.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/API_CONTRACT.md](docs/API_CONTRACT.md).

## Team

Team Abhyudaya (Nikhil Mamilla, Yagna Sri Hasa Telu, Mukundh Dubasi).
