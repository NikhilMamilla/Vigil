# Risk model (measured on synthetic data)

All figures are measured on synthetic data from `vigil_ml.generator`; they say nothing about real payments.

Model version `xgb-d08d8d253f`. Split by IST day: train 0-59, early stopping 60-66, calibration 67-74,
test 75 onward. The test split had already been viewed once, for model v1 (M3), before this revision;
the v2 values were fixed by the task before any v2 result was seen and were not tuned afterwards.

| split | rows | scams | base rate |
|---|---|---|---|
| train | 654,831 | 2,880 | 0.440% |
| early_stop | 80,687 | 417 | 0.517% |
| calibration | 94,131 | 472 | 0.501% |
| test | 179,802 | 1,278 | 0.711% |

## Grid (XGBoost with monotone constraints, early stopping on days 60-66)

PR-AUC is average precision on days 60-66 at the early-stopped round. The best one is shipped.

| max_depth | learning_rate | min_child_weight | rounds | PR-AUC days 60-66 |
|---|---|---|---|---|
| 3 | 0.05 | 1 | 675 | 0.8910 |
| 3 | 0.05 | 5 | 617 | 0.8913 |
| 3 | 0.1 | 1 | 345 | 0.8818 |
| 3 | 0.1 | 5 | 199 | 0.8825 |
| 4 | 0.05 | 1 | 581 | 0.8957 |
| 4 | 0.05 | 5 | 494 | 0.8925 |
| 4 | 0.1 | 1 | 257 | 0.8842 |
| 4 | 0.1 | 5 | 227 | 0.8839 |
| 5 | 0.05 | 1 | 493 | 0.8959 (chosen) |
| 5 | 0.05 | 5 | 402 | 0.8949 |
| 5 | 0.1 | 1 | 259 | 0.8875 |
| 5 | 0.1 | 5 | 172 | 0.8854 |

## Calibration choice (days 67-74, 2 payer-grouped folds)

| method | mean Brier |
|---|---|
| isotonic | 0.001304 |
| sigmoid | 0.001286 |

Chosen: **sigmoid**.

## Test results (base rate 0.711%, 179,802 payments, 1,278 scams)

Alerts flag the top share of all test payments. 95% CIs: 200 bootstrap resamples by payer.
Recall at FPR flags from the top until that share of honest payments is flagged.

| model | PR-AUC [95% CI] | recall at 1% alerts [95% CI] | recall at 0.5% alerts | honest flagged for 80% recall | recall at 0.1% FPR | recall at 1% FPR |
|---|---|---|---|---|---|---|
| rules-only | 0.121 [0.101, 0.143] | 14.95% [12.62%, 16.57%] | 14.24% | 75.53% | 13.93% | 15.10% |
| amount-only | 0.057 [0.049, 0.067] | 6.26% [4.89%, 7.35%] | 4.07% | 16.36% | 3.05% | 6.34% |
| logistic | 0.722 [0.694, 0.750] | 76.37% [73.81%, 78.62%] | 54.77% | 0.66% | 52.74% | 84.74% |
| XGBoost v2 (shipped, uncalibrated) | 0.872 [0.853, 0.889] | 87.01% [84.94%, 88.97%] | 66.43% | 0.12% | 78.79% | 92.49% |
| model + rules (calibrated risk, rule floors) | 0.861 [0.843, 0.877] | 86.38% [84.41%, 88.40%] | 66.28% | 0.15% | 73.63% | 92.33% |

## Model v1 vs v2 (test split)

v1 (`xgb-44587f1a0c`, M3) was measured on the M3 data; v2 on the regenerated data with high-value
impersonation scams. The test splits differ, so the columns are not a like-for-like comparison.

| metric | v1 shipped | v2 shipped | v1 model + rules | v2 model + rules |
|---|---|---|---|---|
| test rows / scams | 179,799 / 1,275 | 179,802 / 1,278 | | |
| base rate | 0.709% | 0.711% | | |
| PR-AUC | 0.914 | 0.872 | 0.910 | 0.861 |
| recall at 1% alerts | 91.61% | 87.01% | 91.45% | 86.38% |
| recall at 0.5% alerts | 68.86% | 66.43% | 68.86% | 66.28% |
| honest flagged for 80% recall | 0.04% | 0.12% | 0.06% | 0.15% |
| recall at 0.1% FPR | 84.00% | 78.79% | 83.61% | 73.63% |
| recall at 1% FPR | 95.06% | 92.49% | 94.98% | 92.33% |

Isolation Forest (removed in v2): in v1, PR-AUC on test was 0.914 with its anomaly_score and 0.910
without it (95% CIs overlapping), so it added nothing measurable and is no longer part of the model.

## Product view (contracts/tiers.json thresholds on calibrated risk, plus rules)

| tier | share of honest payments | share of scams |
|---|---|---|
| allow | 99.883% | 23.55% |
| nudge | 0.041% | 9.47% |
| hold | 0.074% | 59.70% |
| block | 0.001% | 7.28% |

Honest payments at hold or block: 0.076% (target at most 1%: met). Thresholds were not changed. v1 had 0.044% honest at hold or block.

Rule hits on test (all rules in contracts/tiers.json):

| rule | honest payments | scams |
|---|---|---|
| R_BLOCK_CONFIRMED_SCAM | 2 | 93 |
| R_FLOOR_PULL_NEW_HIGH | 37 | 3 |
| R_FLOOR_CALL_NEW_HIGH | 59 | 84 |

v1 scam tiers (M3 data): allow 18.43%, nudge 7.53%, hold 66.51%, block 7.53%.

## Slices (model + rules)

Scam-only slices are scored against all honest test payments. Recall uses the split-wide 1% alert set.
The history-poor slice is tiny (233 rows, 10 scams): read it as anecdotal.

| slice | rows | scams | PR-AUC | recall at 1% alerts | scams at hold/block | honest at hold/block |
|---|---|---|---|---|---|---|
| scenario=impersonation | 533 | 533 | 0.782 | 85.18% | 66.60% | n/a |
| scenario=pull_trap | 484 | 484 | 0.711 | 80.58% | 57.02% | n/a |
| scenario=mule | 261 | 261 | 0.905 | 99.62% | 86.21% | n/a |
| compromised-contact scams (payee paid before) | 373 | 373 | 0.332 | 57.64% | 22.25% | n/a |
| other scams (first payment to payee) | 905 | 905 | 0.948 | 98.23% | 85.41% | n/a |
| persona=salaried | 49,626 | 366 | 0.866 | 86.61% | 67.21% | 0.08% |
| persona=senior | 8,753 | 311 | 0.937 | 86.50% | 67.20% | 0.05% |
| persona=shopkeeper | 91,839 | 266 | 0.767 | 87.22% | 63.16% | 0.09% |
| persona=student | 29,584 | 335 | 0.897 | 85.37% | 69.55% | 0.05% |
| history-poor (<5 earlier payments) | 233 | 10 | 0.891 | 90.00% | 60.00% | 0.45% |
| history >= 5 earlier payments | 179,569 | 1,268 | 0.861 | 86.36% | 67.03% | 0.08% |

## Calibration on test (model risk before rules)

| risk bin | payments | scams | mean predicted | observed |
|---|---|---|---|---|
| 0.00-0.01 | 176,308 | 79 | 0.0003 | 0.0004 |
| 0.01-0.05 | 1,795 | 98 | 0.0229 | 0.0546 |
| 0.05-0.10 | 298 | 37 | 0.0704 | 0.1242 |
| 0.10-0.30 | 284 | 87 | 0.1810 | 0.3063 |
| 0.30-0.60 | 212 | 123 | 0.4341 | 0.5802 |
| 0.60-0.90 | 215 | 186 | 0.7914 | 0.8651 |
| 0.90-1.00 | 690 | 668 | 0.9875 | 0.9681 |

Brier score on test: calibrated 0.002059, uncalibrated 0.002094.

## Reason check

Test scams at hold or block: 856. Share where at least one of the top 3 driver reason codes also
holds under `eval.reasons.reason_truth`: **100.00%**.

## Demo check (api/seed/demo_seed.json, report only, nothing tuned)

Each payer scored on 2026-12-24 at their latest usual clock time. The honest case is the web
app's usual payment for that payer. Reasons are what the API would show (show_if, tier cap).

| payer | case | model risk | final risk | tier | rules | reasons shown | top 3 drivers |
|---|---|---|---|---|---|---|---|
| payer_demo_1 | honest repeat | 0.000 | 0.000 | allow | - | - | req_qr 0.32, payments_last_hour 0.19, amount_ratio_p90 0.04 |
| payer_demo_1 | pull, new payee, 25,000 | 0.934 | 0.934 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | req_pull 3.57, payee_age_days 3.18, is_first_payment_to_payee 3.00 |
| payer_demo_1 | impersonation on a 15 min call, 49,000 | 0.883 | 0.883 | hold | R_FLOOR_CALL_NEW_HIGH | R05, R01, R10 | is_first_payment_to_payee 3.36, payee_age_days 3.01, amount_ratio_median 1.91 |
| payer_demo_1 | Quick Refund Desk, 2,000 | 0.999 | 0.999 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 5.85, is_first_payment_to_payee 5.51, payee_risk_band 3.20 |
| payer_demo_1 | small new contact on a 5 min call, 300 | 0.002 | 0.002 | allow | - | - | payee_age_days 3.22, is_first_payment_to_payee 2.47, call_minutes 0.57 |
| payer_demo_2 | honest repeat | 0.000 | 0.000 | allow | - | - | payments_last_hour 0.17, req_qr 0.15, payee_age_days 0.12 |
| payer_demo_2 | pull, new payee, 25,000 | 0.934 | 0.934 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | req_pull 3.57, payee_age_days 3.17, is_first_payment_to_payee 3.00 |
| payer_demo_2 | impersonation on a 15 min call, 49,000 | 0.883 | 0.883 | hold | R_FLOOR_CALL_NEW_HIGH | R05, R01, R10 | is_first_payment_to_payee 3.36, payee_age_days 3.01, amount_ratio_median 1.91 |
| payer_demo_2 | Quick Refund Desk, 2,000 | 0.999 | 0.999 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 5.92, is_first_payment_to_payee 5.53, payee_risk_band 3.13 |
| payer_demo_2 | small new contact on a 5 min call, 300 | 0.604 | 0.604 | hold | - | R01, R03, R05 | payee_age_days 3.28, is_first_payment_to_payee 3.17, amount_ratio_median 1.45 |
| payer_demo_3 | honest repeat | 0.000 | 0.000 | allow | - | - | req_qr 0.33, payments_last_hour 0.22, log_amount 0.06 |
| payer_demo_3 | pull, new payee, 25,000 | 0.933 | 0.933 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | req_pull 3.57, payee_age_days 3.17, is_first_payment_to_payee 3.00 |
| payer_demo_3 | impersonation on a 15 min call, 49,000 | 0.815 | 0.815 | hold | R_FLOOR_CALL_NEW_HIGH | R05, R01, R10 | is_first_payment_to_payee 3.35, payee_age_days 3.00, amount_ratio_median 1.80 |
| payer_demo_3 | Quick Refund Desk, 2,000 | 0.884 | 0.900 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 5.77, is_first_payment_to_payee 5.22, payee_risk_band 3.56 |
| payer_demo_3 | small new contact on a 5 min call, 300 | 0.001 | 0.001 | allow | - | - | payee_age_days 3.16, is_first_payment_to_payee 2.46, call_minutes 0.56 |
| payer_demo_4 | honest repeat | 0.000 | 0.000 | allow | - | - | payments_last_hour 0.24, req_qr 0.15, payee_age_days 0.14 |
| payer_demo_4 | pull, new payee, 25,000 | 0.934 | 0.934 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | req_pull 3.57, payee_age_days 3.17, is_first_payment_to_payee 3.00 |
| payer_demo_4 | impersonation on a 15 min call, 49,000 | 0.883 | 0.883 | hold | R_FLOOR_CALL_NEW_HIGH | R05, R01, R10 | is_first_payment_to_payee 3.36, payee_age_days 3.01, amount_ratio_median 1.91 |
| payer_demo_4 | Quick Refund Desk, 2,000 | 0.999 | 0.999 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 5.92, is_first_payment_to_payee 5.53, payee_risk_band 3.13 |
| payer_demo_4 | small new contact on a 5 min call, 300 | 0.040 | 0.040 | allow | - | - | payee_age_days 3.43, is_first_payment_to_payee 2.53, call_minutes 0.58 |
| payer_demo_5 | honest repeat | 0.000 | 0.000 | allow | - | - | req_qr 0.26, payments_last_hour 0.19, log_amount 0.03 |
| payer_demo_5 | pull, new payee, 25,000 | 0.933 | 0.933 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | req_pull 3.57, payee_age_days 3.18, is_first_payment_to_payee 3.00 |
| payer_demo_5 | impersonation on a 15 min call, 49,000 | 0.883 | 0.883 | hold | R_FLOOR_CALL_NEW_HIGH | R05, R01, R10 | is_first_payment_to_payee 3.36, payee_age_days 3.01, amount_ratio_median 1.91 |
| payer_demo_5 | Quick Refund Desk, 2,000 | 0.998 | 0.998 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 5.72, is_first_payment_to_payee 5.50, payee_risk_band 3.24 |
| payer_demo_5 | small new contact on a 5 min call, 300 | 0.001 | 0.001 | allow | - | - | payee_age_days 3.16, is_first_payment_to_payee 2.46, call_minutes 0.56 |
| payer_demo_6 | honest repeat | 0.000 | 0.000 | allow | - | - | payments_last_hour 0.20, payee_age_days 0.14, req_qr 0.13 |
| payer_demo_6 | pull, new payee, 25,000 | 0.934 | 0.934 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | req_pull 3.57, payee_age_days 3.17, is_first_payment_to_payee 3.00 |
| payer_demo_6 | impersonation on a 15 min call, 49,000 | 0.883 | 0.883 | hold | R_FLOOR_CALL_NEW_HIGH | R05, R01, R10 | is_first_payment_to_payee 3.36, payee_age_days 3.01, amount_ratio_median 1.91 |
| payer_demo_6 | Quick Refund Desk, 2,000 | 0.999 | 0.999 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 5.92, is_first_payment_to_payee 5.53, payee_risk_band 3.13 |
| payer_demo_6 | small new contact on a 5 min call, 300 | 0.606 | 0.606 | hold | - | R01, R03, R05 | payee_age_days 3.21, is_first_payment_to_payee 3.11, amount_ratio_median 1.56 |

## Serving

- Scorer.score latency over 1,000 calls: p50 1.80 ms, p95 2.04 ms
- Memory of a fresh process after loading the scorer: 152 MB
- Artifact size: 0.97 MB
- Training 157 s, evaluation 99 s
