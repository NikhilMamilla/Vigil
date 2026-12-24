# Risk model (measured on synthetic data)

All figures are measured on synthetic data from `vigil_ml.generator`; they say nothing about real payments.

Model version `xgb-44587f1a0c`. Split by IST day: train 0-59, early stopping 60-66, calibration 67-74,
test 75 onward. The test split was scored once, after every choice below was fixed.

| split | rows | scams | base rate |
|---|---|---|---|
| train | 654,829 | 2,878 | 0.440% |
| early_stop | 80,693 | 423 | 0.524% |
| calibration | 94,130 | 471 | 0.500% |
| test | 179,799 | 1,275 | 0.709% |

## Grid (XGBoost with anomaly_score, early stopping on days 60-66)

PR-AUC is average precision on days 60-66 at the early-stopped round. The best one is shipped.

| max_depth | learning_rate | min_child_weight | rounds | PR-AUC days 60-66 |
|---|---|---|---|---|
| 3 | 0.05 | 1 | 926 | 0.9247 (chosen) |
| 3 | 0.05 | 5 | 687 | 0.9222 |
| 3 | 0.1 | 1 | 586 | 0.9227 |
| 3 | 0.1 | 5 | 506 | 0.9205 |
| 4 | 0.05 | 1 | 436 | 0.9207 |
| 4 | 0.05 | 5 | 464 | 0.9231 |
| 4 | 0.1 | 1 | 404 | 0.9189 |
| 4 | 0.1 | 5 | 388 | 0.9192 |
| 5 | 0.05 | 1 | 373 | 0.9219 |
| 5 | 0.05 | 5 | 447 | 0.9218 |
| 5 | 0.1 | 1 | 222 | 0.9138 |
| 5 | 0.1 | 5 | 264 | 0.9161 |

## Calibration choice (days 67-74, 2 payer-grouped folds)

| method | mean Brier |
|---|---|
| isotonic | 0.001111 |
| sigmoid | 0.001096 |

Chosen: **sigmoid**.

## Test results (base rate 0.709%, 179,799 payments, 1,275 scams)

Alerts flag the top share of all test payments. 95% CIs: 200 bootstrap resamples by payer.
Recall at FPR flags from the top until that share of honest payments is flagged.

| model | PR-AUC [95% CI] | recall at 1% alerts [95% CI] | recall at 0.5% alerts | honest flagged for 80% recall | recall at 0.1% FPR | recall at 1% FPR |
|---|---|---|---|---|---|---|
| rules-only | 0.082 [0.068, 0.095] | 8.39% [7.01%, 9.67%] | 8.00% | 77.57% | 7.69% | 8.39% |
| amount-only | 0.037 [0.034, 0.040] | 1.73% [0.97%, 2.32%] | 0.16% | 17.72% | 0.00% | 1.73% |
| logistic | 0.709 [0.675, 0.741] | 77.10% [74.45%, 79.52%] | 53.65% | 0.57% | 48.71% | 85.18% |
| XGBoost without anomaly_score | 0.910 [0.896, 0.924] | 91.53% [89.74%, 92.98%] | 68.71% | 0.05% | 84.55% | 94.27% |
| XGBoost with anomaly_score (shipped, uncalibrated) | 0.914 [0.902, 0.928] | 91.61% [89.97%, 93.09%] | 68.86% | 0.04% | 84.00% | 95.06% |
| model + rules (calibrated risk, rule floors) | 0.910 [0.897, 0.924] | 91.45% [89.82%, 92.98%] | 68.86% | 0.06% | 83.61% | 94.98% |

anomaly_score: PR-AUC 0.914 with it vs 0.910 without it (no meaningful gain on this data; the 95% CIs above overlap if the difference is within noise).

## Product view (contracts/tiers.json thresholds on calibrated risk, plus rules)

| tier | share of honest payments | share of scams |
|---|---|---|
| allow | 99.920% | 18.43% |
| nudge | 0.036% | 7.53% |
| hold | 0.044% | 66.51% |
| block | 0.000% | 7.53% |

Honest payments at hold or block: 0.044% (target at most 1%: met). Thresholds and data were not changed.

## Slices (model + rules)

Scam-only slices are scored against all honest test payments. Recall uses the split-wide 1% alert set.
The history-poor slice is tiny (232 rows, 9 scams): read it as anecdotal.

| slice | rows | scams | PR-AUC | recall at 1% alerts | scams at hold/block | honest at hold/block |
|---|---|---|---|---|---|---|
| scenario=impersonation | 535 | 535 | 0.869 | 91.78% | 75.14% | n/a |
| scenario=pull_trap | 435 | 435 | 0.776 | 85.29% | 62.76% | n/a |
| scenario=mule | 305 | 305 | 0.941 | 99.67% | 88.20% | n/a |
| compromised-contact scams (payee paid before) | 373 | 373 | 0.537 | 72.12% | 37.53% | n/a |
| other scams (first payment to payee) | 902 | 902 | 0.975 | 99.45% | 89.14% | n/a |
| persona=salaried | 49,638 | 378 | 0.916 | 92.06% | 75.13% | 0.04% |
| persona=senior | 8,764 | 322 | 0.961 | 92.86% | 74.84% | 0.04% |
| persona=shopkeeper | 91,823 | 250 | 0.830 | 87.60% | 67.20% | 0.04% |
| persona=student | 29,574 | 325 | 0.925 | 92.31% | 77.23% | 0.05% |
| history-poor (<5 earlier payments) | 232 | 9 | 0.977 | 100.00% | 77.78% | 0.45% |
| history >= 5 earlier payments | 179,567 | 1,266 | 0.909 | 91.39% | 74.01% | 0.04% |

## Calibration on test (model risk before rules)

| risk bin | payments | scams | mean predicted | observed |
|---|---|---|---|---|
| 0.00-0.01 | 176,808 | 63 | 0.0002 | 0.0004 |
| 0.01-0.05 | 1,254 | 47 | 0.0229 | 0.0375 |
| 0.05-0.10 | 292 | 45 | 0.0716 | 0.1541 |
| 0.10-0.30 | 296 | 80 | 0.1688 | 0.2703 |
| 0.30-0.60 | 162 | 96 | 0.4473 | 0.5926 |
| 0.60-0.90 | 200 | 169 | 0.7641 | 0.8450 |
| 0.90-1.00 | 787 | 775 | 0.9831 | 0.9848 |

Brier score on test: calibrated 0.001581, uncalibrated 0.001606.

## Reason check

Test scams at hold or block: 944. Share where at least one of the top 3 driver reason codes also
holds under `eval.reasons.reason_truth`: **100.00%**.

## Demo check (api/seed/demo_seed.json, report only, nothing tuned)

Each payer scored on 2026-12-24 at their latest usual clock time. The honest case is the web
app's usual payment for that payer. Reasons are what the API would show (show_if, tier cap).

| payer | case | model risk | final risk | tier | rules | reasons shown | top 3 drivers |
|---|---|---|---|---|---|---|---|
| payer_demo_1 | honest repeat | 0.000 | 0.000 | allow | - | - | log_amount 0.29, payments_last_hour 0.05 |
| payer_demo_1 | pull, new payee, 25,000 | 0.000 | 0.600 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | is_first_payment_to_payee 2.69, req_pull 2.46, payee_age_days 2.42 |
| payer_demo_1 | impersonation on a 15 min call, 49,000 | 0.001 | 0.001 | allow | - | - | is_first_payment_to_payee 3.51, payee_age_days 2.29, call_minutes 1.21 |
| payer_demo_1 | Quick Refund Desk, 2,000 | 0.997 | 0.997 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | is_first_payment_to_payee 4.44, payee_reports_30d 4.11, payee_risk_band 3.63 |
| payer_demo_1 | small new contact on a 5 min call, 300 | 0.001 | 0.001 | allow | - | - | payee_age_days 2.74, is_first_payment_to_payee 2.70, call_minutes 0.45 |
| payer_demo_2 | honest repeat | 0.000 | 0.000 | allow | - | - | payments_last_hour 0.03 |
| payer_demo_2 | pull, new payee, 25,000 | 0.000 | 0.600 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | is_first_payment_to_payee 2.69, req_pull 2.46, payee_age_days 2.42 |
| payer_demo_2 | impersonation on a 15 min call, 49,000 | 0.001 | 0.001 | allow | - | - | is_first_payment_to_payee 3.51, payee_age_days 2.29, call_minutes 1.21 |
| payer_demo_2 | Quick Refund Desk, 2,000 | 0.995 | 0.995 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 4.23, is_first_payment_to_payee 4.12, payee_risk_band 3.25 |
| payer_demo_2 | small new contact on a 5 min call, 300 | 0.194 | 0.194 | allow | - | - | is_first_payment_to_payee 3.14, payee_age_days 2.93, call_minutes 0.62 |
| payer_demo_3 | honest repeat | 0.000 | 0.000 | allow | - | - | payments_last_hour 0.04 |
| payer_demo_3 | pull, new payee, 25,000 | 0.629 | 0.629 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | req_pull 3.03, is_first_payment_to_payee 2.69, payee_age_days 2.61 |
| payer_demo_3 | impersonation on a 15 min call, 49,000 | 0.114 | 0.114 | allow | - | - | is_first_payment_to_payee 3.49, payee_age_days 2.29, amount_ratio_median 1.20 |
| payer_demo_3 | Quick Refund Desk, 2,000 | 0.628 | 0.900 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | is_first_payment_to_payee 4.19, payee_reports_30d 3.98, payee_risk_band 3.71 |
| payer_demo_3 | small new contact on a 5 min call, 300 | 0.001 | 0.001 | allow | - | - | payee_age_days 2.74, is_first_payment_to_payee 2.70, call_minutes 0.45 |
| payer_demo_4 | honest repeat | 0.000 | 0.000 | allow | - | - | hour_deviation 0.45, payments_last_hour 0.06 |
| payer_demo_4 | pull, new payee, 25,000 | 0.002 | 0.600 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | is_first_payment_to_payee 2.69, req_pull 2.46, payee_age_days 2.44 |
| payer_demo_4 | impersonation on a 15 min call, 49,000 | 0.004 | 0.004 | allow | - | - | is_first_payment_to_payee 3.51, payee_age_days 2.31, call_minutes 1.21 |
| payer_demo_4 | Quick Refund Desk, 2,000 | 0.999 | 0.999 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 4.25, is_first_payment_to_payee 4.09, payee_risk_band 3.25 |
| payer_demo_4 | small new contact on a 5 min call, 300 | 0.094 | 0.094 | allow | - | - | is_first_payment_to_payee 2.80, payee_age_days 2.76, call_minutes 0.59 |
| payer_demo_5 | honest repeat | 0.000 | 0.000 | allow | - | - | log_amount 1.50, anomaly_score 0.11, payments_last_hour 0.05 |
| payer_demo_5 | pull, new payee, 25,000 | 0.000 | 0.600 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | is_first_payment_to_payee 2.69, req_pull 2.46, payee_age_days 2.42 |
| payer_demo_5 | impersonation on a 15 min call, 49,000 | 0.001 | 0.001 | allow | - | - | is_first_payment_to_payee 3.51, payee_age_days 2.29, call_minutes 1.21 |
| payer_demo_5 | Quick Refund Desk, 2,000 | 0.995 | 0.995 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | is_first_payment_to_payee 4.39, payee_reports_30d 4.07, payee_risk_band 3.78 |
| payer_demo_5 | small new contact on a 5 min call, 300 | 0.001 | 0.001 | allow | - | - | payee_age_days 2.74, is_first_payment_to_payee 2.70, call_minutes 0.45 |
| payer_demo_6 | honest repeat | 0.000 | 0.000 | allow | - | - | payments_last_hour 0.05 |
| payer_demo_6 | pull, new payee, 25,000 | 0.001 | 0.600 | hold | R_FLOOR_PULL_NEW_HIGH | R02, R01, R10 | is_first_payment_to_payee 2.69, req_pull 2.46, payee_age_days 2.42 |
| payer_demo_6 | impersonation on a 15 min call, 49,000 | 0.002 | 0.002 | allow | - | - | is_first_payment_to_payee 3.51, payee_age_days 2.29, call_minutes 1.21 |
| payer_demo_6 | Quick Refund Desk, 2,000 | 0.997 | 0.997 | block | R_BLOCK_CONFIRMED_SCAM | R04, R08, R01 | payee_reports_30d 4.23, is_first_payment_to_payee 4.12, payee_risk_band 3.25 |
| payer_demo_6 | small new contact on a 5 min call, 300 | 0.546 | 0.546 | nudge | - | R01 | is_first_payment_to_payee 3.23, payee_age_days 2.98, amount_ratio_median 1.08 |

## Serving

- Scorer.score latency over 1,000 calls: p50 12.82 ms, p95 16.63 ms
- Memory of a fresh process after loading the scorer: 164 MB
- Artifact size: 1.27 MB
- Training 293 s, evaluation 152 s
