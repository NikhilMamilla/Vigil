# Baselines (measured on synthetic data)

All figures are measured on synthetic data from `vigil_ml.generator`; they say nothing about real payments.

Split by IST calendar day: train days 0-59, validation 60-74, test 75 onward. Baselines are fit or
defined on train only. Alerts flag the top share of all payments in the split by score (ties broken
with seed 0). 95% CIs: 200 bootstrap resamples by payer, test split only.

| split | rows | scams |
|---|---|---|
| train | 654,829 | 2,878 |
| validation | 174,823 | 894 |
| test | 179,799 | 1,275 |

## Summary

Logistic PR-AUC on test is 0.709, which is not above 0.95. The most suspicious single features (highest PR-AUC alone on test) are `payee_age_days` (0.269), `payee_reports_30d` (0.162), `payee_risk_band` (0.094).

## History-poor slice (fewer than 5 earlier payments)

| split | rows | scams |
|---|---|---|
| validation | 377 | 10 |
| test | 232 | 9 |

## Single-feature PR-AUC, test split

Each feature alone as the score; `negative` means the negated feature scored higher and is shown.

| feature | PR-AUC | direction |
|---|---|---|
| payee_age_days | 0.269 | negative |
| payee_reports_30d | 0.162 | feature |
| payee_risk_band | 0.094 | feature |
| is_first_payment_to_payee | 0.056 | feature |
| amount_ratio_median | 0.037 | feature |
| call_minutes | 0.035 | feature |
| amount_ratio_p90 | 0.033 | feature |
| req_pull | 0.033 | feature |
| active_call | 0.026 | feature |
| hour_deviation | 0.019 | feature |
| log_amount | 0.018 | feature |
| req_link | 0.009 | feature |
| payments_last_hour | 0.009 | negative |
| high_value_new_payee | 0.008 | feature |
| req_qr | 0.008 | negative |
| amount_over_10k | 0.007 | feature |

## Overall, validation split

| baseline | PR-AUC | recall at 1% alerts | recall at 0.5% alerts | honest flagged for 80% recall |
|---|---|---|---|---|
| rules-only | 0.083 | 8.84% | 8.39% | 79.23% |
| amount-only | 0.027 | 1.79% | 0.34% | 19.38% |
| logistic | 0.743 | 85.23% | 68.12% | 0.36% |

## Slices, validation split

Recall uses the split-wide alert set; PR-AUC and honest-for-80% are computed within the slice.

| baseline | slice | rows | scams | PR-AUC | recall at 1% | recall at 0.5% | honest flagged for 80% recall |
|---|---|---|---|---|---|---|---|
| rules-only | scenario=impersonation (+ all honest) | 174,318 | 389 | 0.002 | 1.03% | 0.51% | 78.04% |
| rules-only | scenario=pull_trap (+ all honest) | 174,248 | 319 | 0.017 | 2.82% | 2.51% | 79.09% |
| rules-only | scenario=mule (+ all honest) | 174,115 | 186 | 0.350 | 35.48% | 34.95% | 66.67% |
| rules-only | persona=salaried | 48,366 | 270 | 0.079 | 8.52% | 8.15% | 79.24% |
| rules-only | persona=senior | 8,334 | 211 | 0.118 | 10.43% | 9.95% | 79.18% |
| rules-only | persona=shopkeeper | 89,381 | 189 | 0.065 | 7.41% | 6.35% | 77.53% |
| rules-only | persona=student | 28,742 | 224 | 0.088 | 8.93% | 8.93% | 71.85% |
| rules-only | history-poor (<5 earlier payments) | 377 | 10 | 0.221 | 20.00% | 20.00% | 30.79% |
| rules-only | history >= 5 earlier payments | 174,446 | 884 | 0.082 | 8.71% | 8.26% | 78.15% |
| rules-only | scams to confirmed-scam payees (+ all honest) | 173,999 | 70 | 1.000 | 100.00% | 100.00% | 0.00% |
| rules-only | scams to other payees (+ all honest) | 174,753 | 824 | 0.005 | 1.09% | 0.61% | 83.14% |
| amount-only | scenario=impersonation (+ all honest) | 174,318 | 389 | 0.020 | 4.11% | 0.77% | 8.46% |
| amount-only | scenario=pull_trap (+ all honest) | 174,248 | 319 | 0.006 | 0.00% | 0.00% | 25.67% |
| amount-only | scenario=mule (+ all honest) | 174,115 | 186 | 0.005 | 0.00% | 0.00% | 17.78% |
| amount-only | persona=salaried | 48,366 | 270 | 0.029 | 0.00% | 0.00% | 17.91% |
| amount-only | persona=senior | 8,334 | 211 | 0.136 | 0.00% | 0.00% | 19.12% |
| amount-only | persona=shopkeeper | 89,381 | 189 | 0.009 | 0.00% | 0.00% | 25.61% |
| amount-only | persona=student | 28,742 | 224 | 0.048 | 7.14% | 1.34% | 15.71% |
| amount-only | history-poor (<5 earlier payments) | 377 | 10 | 0.080 | 0.00% | 0.00% | 43.60% |
| amount-only | history >= 5 earlier payments | 174,446 | 884 | 0.027 | 1.81% | 0.34% | 19.00% |
| amount-only | scams to confirmed-scam payees (+ all honest) | 173,999 | 70 | 0.002 | 0.00% | 0.00% | 17.62% |
| amount-only | scams to other payees (+ all honest) | 174,753 | 824 | 0.026 | 1.94% | 0.36% | 19.38% |
| logistic | scenario=impersonation (+ all honest) | 174,318 | 389 | 0.613 | 87.15% | 72.75% | 0.26% |
| logistic | scenario=pull_trap (+ all honest) | 174,248 | 319 | 0.552 | 79.94% | 60.50% | 0.58% |
| logistic | scenario=mule (+ all honest) | 174,115 | 186 | 0.701 | 90.32% | 71.51% | 0.26% |
| logistic | persona=salaried | 48,366 | 270 | 0.818 | 87.78% | 72.22% | 0.21% |
| logistic | persona=senior | 8,334 | 211 | 0.839 | 82.46% | 67.30% | 0.64% |
| logistic | persona=shopkeeper | 89,381 | 189 | 0.604 | 87.83% | 64.02% | 0.34% |
| logistic | persona=student | 28,742 | 224 | 0.778 | 82.59% | 67.41% | 0.43% |
| logistic | history-poor (<5 earlier payments) | 377 | 10 | 0.780 | 90.00% | 60.00% | 0.82% |
| logistic | history >= 5 earlier payments | 174,446 | 884 | 0.743 | 85.18% | 68.21% | 0.36% |
| logistic | scams to confirmed-scam payees (+ all honest) | 173,999 | 70 | 1.000 | 100.00% | 100.00% | 0.00% |
| logistic | scams to other payees (+ all honest) | 174,753 | 824 | 0.704 | 83.98% | 65.41% | 0.39% |

## Overall, test split

| baseline | PR-AUC | recall at 1% alerts | recall at 0.5% alerts | honest flagged for 80% recall |
|---|---|---|---|---|
| rules-only | 0.082 [0.068, 0.095] | 8.39% [7.01%, 9.67%] | 8.00% | 77.57% |
| amount-only | 0.037 [0.034, 0.040] | 1.73% [0.97%, 2.32%] | 0.16% | 17.72% |
| logistic | 0.709 [0.675, 0.741] | 77.10% [74.45%, 79.52%] | 53.65% | 0.57% |

## Slices, test split

Recall uses the split-wide alert set; PR-AUC and honest-for-80% are computed within the slice.

| baseline | slice | rows | scams | PR-AUC | recall at 1% | recall at 0.5% | honest flagged for 80% recall |
|---|---|---|---|---|---|---|---|
| rules-only | scenario=impersonation (+ all honest) | 179,059 | 535 | 0.003 | 1.12% | 0.37% | 79.88% |
| rules-only | scenario=pull_trap (+ all honest) | 178,959 | 435 | 0.010 | 1.38% | 1.38% | 80.50% |
| rules-only | scenario=mule (+ all honest) | 178,829 | 305 | 0.306 | 31.15% | 30.82% | 72.11% |
| rules-only | persona=salaried | 49,638 | 378 | 0.107 | 11.64% | 11.11% | 73.47% |
| rules-only | persona=senior | 8,764 | 322 | 0.112 | 8.70% | 8.07% | 80.09% |
| rules-only | persona=shopkeeper | 91,823 | 250 | 0.075 | 7.20% | 7.20% | 82.44% |
| rules-only | persona=student | 29,574 | 325 | 0.060 | 5.23% | 4.92% | 77.38% |
| rules-only | history-poor (<5 earlier payments) | 232 | 9 | 0.146 | 11.11% | 11.11% | 62.78% |
| rules-only | history >= 5 earlier payments | 179,567 | 1,266 | 0.082 | 8.37% | 7.98% | 78.34% |
| rules-only | scams to confirmed-scam payees (+ all honest) | 178,620 | 96 | 1.000 | 100.00% | 100.00% | 0.00% |
| rules-only | scams to other payees (+ all honest) | 179,703 | 1,179 | 0.007 | 0.93% | 0.51% | 78.91% |
| amount-only | scenario=impersonation (+ all honest) | 179,059 | 535 | 0.025 | 4.11% | 0.37% | 9.15% |
| amount-only | scenario=pull_trap (+ all honest) | 178,959 | 435 | 0.009 | 0.00% | 0.00% | 21.88% |
| amount-only | scenario=mule (+ all honest) | 178,829 | 305 | 0.007 | 0.00% | 0.00% | 20.95% |
| amount-only | persona=salaried | 49,638 | 378 | 0.034 | 0.00% | 0.00% | 19.14% |
| amount-only | persona=senior | 8,764 | 322 | 0.202 | 0.00% | 0.00% | 15.10% |
| amount-only | persona=shopkeeper | 91,823 | 250 | 0.012 | 0.00% | 0.00% | 20.60% |
| amount-only | persona=student | 29,574 | 325 | 0.067 | 6.77% | 0.62% | 14.76% |
| amount-only | history-poor (<5 earlier payments) | 232 | 9 | 0.182 | 0.00% | 0.00% | 38.12% |
| amount-only | history >= 5 earlier payments | 179,567 | 1,266 | 0.037 | 1.74% | 0.16% | 17.59% |
| amount-only | scams to confirmed-scam payees (+ all honest) | 178,620 | 96 | 0.002 | 0.00% | 0.00% | 19.10% |
| amount-only | scams to other payees (+ all honest) | 179,703 | 1,179 | 0.035 | 1.87% | 0.17% | 17.59% |
| logistic | scenario=impersonation (+ all honest) | 179,059 | 535 | 0.539 | 80.19% | 55.33% | 0.44% |
| logistic | scenario=pull_trap (+ all honest) | 178,959 | 435 | 0.468 | 70.11% | 45.06% | 1.16% |
| logistic | scenario=mule (+ all honest) | 178,829 | 305 | 0.667 | 81.64% | 62.95% | 0.39% |
| logistic | persona=salaried | 49,638 | 378 | 0.714 | 79.10% | 56.08% | 0.52% |
| logistic | persona=senior | 8,764 | 322 | 0.837 | 76.40% | 58.07% | 0.97% |
| logistic | persona=shopkeeper | 91,823 | 250 | 0.602 | 80.00% | 51.20% | 0.42% |
| logistic | persona=student | 29,574 | 325 | 0.770 | 73.23% | 48.31% | 0.69% |
| logistic | history-poor (<5 earlier payments) | 232 | 9 | 0.847 | 77.78% | 66.67% | 6.73% |
| logistic | history >= 5 earlier payments | 179,567 | 1,266 | 0.708 | 77.09% | 53.55% | 0.57% |
| logistic | scams to confirmed-scam payees (+ all honest) | 178,620 | 96 | 1.000 | 100.00% | 100.00% | 0.00% |
| logistic | scams to other payees (+ all honest) | 179,703 | 1,179 | 0.662 | 75.23% | 49.87% | 0.69% |

Run time: 82 s.
