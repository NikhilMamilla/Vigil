# Baselines (measured on synthetic data)

All figures are measured on synthetic data from `vigil_ml.generator`; they say nothing about real payments.

Split by IST calendar day: train days 0-59, validation 60-74, test 75 onward. Baselines are fit or
defined on train only. Alerts flag the top share of all payments in the split by score (ties broken
with seed 0). 95% CIs: 200 bootstrap resamples by payer, test split only.

| split | rows | scams |
|---|---|---|
| train | 654,831 | 2,880 |
| validation | 174,818 | 889 |
| test | 179,802 | 1,278 |

## Summary

Logistic PR-AUC on test is 0.722, which is not above 0.95. The most suspicious single features (highest PR-AUC alone on test) are `payee_age_days` (0.258), `payee_reports_30d` (0.169), `payee_risk_band` (0.097).

## History-poor slice (fewer than 5 earlier payments)

| split | rows | scams |
|---|---|---|
| validation | 374 | 14 |
| test | 233 | 10 |

## Single-feature PR-AUC, test split

Each feature alone as the score; `negative` means the negated feature scored higher and is shown.

| feature | PR-AUC | direction |
|---|---|---|
| payee_age_days | 0.258 | negative |
| payee_reports_30d | 0.169 | feature |
| payee_risk_band | 0.097 | feature |
| amount_ratio_median | 0.057 | feature |
| is_first_payment_to_payee | 0.057 | feature |
| amount_ratio_p90 | 0.052 | feature |
| req_pull | 0.037 | feature |
| call_minutes | 0.033 | feature |
| log_amount | 0.028 | feature |
| active_call | 0.025 | feature |
| hour_deviation | 0.018 | feature |
| high_value_new_payee | 0.016 | feature |
| req_link | 0.009 | feature |
| payments_last_hour | 0.009 | negative |
| amount_over_10k | 0.008 | feature |
| req_qr | 0.008 | negative |

## Overall, validation split

| baseline | PR-AUC | recall at 1% alerts | recall at 0.5% alerts | honest flagged for 80% recall |
|---|---|---|---|---|
| rules-only | 0.142 | 18.11% | 17.44% | 77.17% |
| amount-only | 0.059 | 10.12% | 7.31% | 19.11% |
| logistic | 0.740 | 85.26% | 68.84% | 0.35% |

## Slices, validation split

Recall uses the split-wide alert set; PR-AUC and honest-for-80% are computed within the slice.

| baseline | slice | rows | scams | PR-AUC | recall at 1% | recall at 0.5% | honest flagged for 80% recall |
|---|---|---|---|---|---|---|---|
| rules-only | scenario=impersonation (+ all honest) | 174,297 | 368 | 0.133 | 25.00% | 24.46% | 74.26% |
| rules-only | scenario=pull_trap (+ all honest) | 174,248 | 319 | 0.005 | 2.19% | 1.57% | 76.49% |
| rules-only | scenario=mule (+ all honest) | 174,131 | 202 | 0.298 | 30.69% | 29.70% | 63.75% |
| rules-only | persona=salaried | 48,362 | 266 | 0.150 | 19.17% | 19.17% | 69.74% |
| rules-only | persona=senior | 8,346 | 223 | 0.131 | 12.56% | 11.21% | 75.77% |
| rules-only | persona=shopkeeper | 89,376 | 184 | 0.150 | 23.91% | 22.28% | 78.57% |
| rules-only | persona=student | 28,734 | 216 | 0.169 | 17.59% | 17.59% | 70.76% |
| rules-only | history-poor (<5 earlier payments) | 374 | 14 | 0.106 | 14.29% | 7.14% | 75.00% |
| rules-only | history >= 5 earlier payments | 174,444 | 875 | 0.143 | 18.17% | 17.60% | 75.90% |
| rules-only | scams to confirmed-scam payees (+ all honest) | 173,990 | 61 | 1.000 | 100.00% | 100.00% | 0.00% |
| rules-only | scams to other payees (+ all honest) | 174,757 | 828 | 0.065 | 12.08% | 11.35% | 79.47% |
| amount-only | scenario=impersonation (+ all honest) | 174,297 | 368 | 0.096 | 24.46% | 17.66% | 6.37% |
| amount-only | scenario=pull_trap (+ all honest) | 174,248 | 319 | 0.006 | 0.00% | 0.00% | 26.78% |
| amount-only | scenario=mule (+ all honest) | 174,131 | 202 | 0.005 | 0.00% | 0.00% | 21.48% |
| amount-only | persona=salaried | 48,362 | 266 | 0.082 | 10.90% | 8.27% | 17.46% |
| amount-only | persona=senior | 8,346 | 223 | 0.206 | 7.17% | 6.73% | 18.16% |
| amount-only | persona=shopkeeper | 89,376 | 184 | 0.031 | 6.52% | 2.72% | 27.00% |
| amount-only | persona=student | 28,734 | 216 | 0.099 | 15.28% | 10.65% | 14.87% |
| amount-only | history-poor (<5 earlier payments) | 374 | 14 | 0.125 | 7.14% | 0.00% | 42.22% |
| amount-only | history >= 5 earlier payments | 174,444 | 875 | 0.059 | 10.17% | 7.43% | 18.45% |
| amount-only | scams to confirmed-scam payees (+ all honest) | 173,990 | 61 | 0.001 | 0.00% | 0.00% | 23.77% |
| amount-only | scams to other payees (+ all honest) | 174,757 | 828 | 0.060 | 10.87% | 7.85% | 18.32% |
| logistic | scenario=impersonation (+ all honest) | 174,297 | 368 | 0.645 | 88.86% | 75.27% | 0.24% |
| logistic | scenario=pull_trap (+ all honest) | 174,248 | 319 | 0.499 | 78.06% | 57.37% | 0.69% |
| logistic | scenario=mule (+ all honest) | 174,131 | 202 | 0.700 | 90.10% | 75.25% | 0.22% |
| logistic | persona=salaried | 48,362 | 266 | 0.797 | 88.72% | 72.18% | 0.25% |
| logistic | persona=senior | 8,346 | 223 | 0.770 | 84.30% | 66.82% | 1.22% |
| logistic | persona=shopkeeper | 89,376 | 184 | 0.669 | 87.50% | 70.11% | 0.20% |
| logistic | persona=student | 28,734 | 216 | 0.768 | 80.09% | 65.74% | 0.44% |
| logistic | history-poor (<5 earlier payments) | 374 | 14 | 0.856 | 85.71% | 57.14% | 2.22% |
| logistic | history >= 5 earlier payments | 174,444 | 875 | 0.740 | 85.26% | 69.03% | 0.35% |
| logistic | scams to confirmed-scam payees (+ all honest) | 173,990 | 61 | 1.000 | 100.00% | 100.00% | 0.00% |
| logistic | scams to other payees (+ all honest) | 174,757 | 828 | 0.706 | 84.18% | 66.55% | 0.41% |

## Overall, test split

| baseline | PR-AUC | recall at 1% alerts | recall at 0.5% alerts | honest flagged for 80% recall |
|---|---|---|---|---|
| rules-only | 0.121 [0.101, 0.143] | 14.95% [12.62%, 16.57%] | 14.24% | 75.53% |
| amount-only | 0.057 [0.049, 0.067] | 6.26% [4.89%, 7.35%] | 4.07% | 16.36% |
| logistic | 0.722 [0.694, 0.750] | 76.37% [73.81%, 78.62%] | 54.77% | 0.66% |

## Slices, test split

Recall uses the split-wide alert set; PR-AUC and honest-for-80% are computed within the slice.

| baseline | slice | rows | scams | PR-AUC | recall at 1% | recall at 0.5% | honest flagged for 80% recall |
|---|---|---|---|---|---|---|---|
| rules-only | scenario=impersonation (+ all honest) | 179,057 | 533 | 0.073 | 16.70% | 15.95% | 75.18% |
| rules-only | scenario=pull_trap (+ all honest) | 179,008 | 484 | 0.009 | 2.07% | 1.65% | 79.54% |
| rules-only | scenario=mule (+ all honest) | 178,785 | 261 | 0.334 | 35.25% | 34.10% | 64.13% |
| rules-only | persona=salaried | 49,626 | 366 | 0.140 | 17.49% | 16.12% | 77.94% |
| rules-only | persona=senior | 8,753 | 311 | 0.149 | 12.86% | 12.22% | 77.96% |
| rules-only | persona=shopkeeper | 91,839 | 266 | 0.076 | 15.79% | 15.41% | 74.12% |
| rules-only | persona=student | 29,584 | 335 | 0.135 | 13.43% | 13.13% | 75.71% |
| rules-only | history-poor (<5 earlier payments) | 233 | 10 | 0.234 | 20.00% | 20.00% | 82.51% |
| rules-only | history >= 5 earlier payments | 179,569 | 1,268 | 0.120 | 14.91% | 14.20% | 78.10% |
| rules-only | scams to confirmed-scam payees (+ all honest) | 178,617 | 93 | 0.979 | 100.00% | 100.00% | 0.00% |
| rules-only | scams to other payees (+ all honest) | 179,709 | 1,185 | 0.040 | 8.27% | 7.51% | 77.61% |
| amount-only | scenario=impersonation (+ all honest) | 179,057 | 533 | 0.072 | 15.01% | 9.76% | 9.07% |
| amount-only | scenario=pull_trap (+ all honest) | 179,008 | 484 | 0.011 | 0.00% | 0.00% | 20.99% |
| amount-only | scenario=mule (+ all honest) | 178,785 | 261 | 0.006 | 0.00% | 0.00% | 22.79% |
| amount-only | persona=salaried | 49,626 | 366 | 0.061 | 6.56% | 4.92% | 19.68% |
| amount-only | persona=senior | 8,753 | 311 | 0.255 | 5.14% | 4.50% | 12.59% |
| amount-only | persona=shopkeeper | 91,839 | 266 | 0.017 | 3.38% | 1.50% | 23.31% |
| amount-only | persona=student | 29,584 | 335 | 0.106 | 9.25% | 4.78% | 12.25% |
| amount-only | history-poor (<5 earlier payments) | 233 | 10 | 0.250 | 10.00% | 0.00% | 8.97% |
| amount-only | history >= 5 earlier payments | 179,569 | 1,268 | 0.057 | 6.23% | 4.10% | 16.37% |
| amount-only | scams to confirmed-scam payees (+ all honest) | 178,617 | 93 | 0.002 | 0.00% | 0.00% | 22.35% |
| amount-only | scams to other payees (+ all honest) | 179,709 | 1,185 | 0.057 | 6.75% | 4.39% | 15.70% |
| logistic | scenario=impersonation (+ all honest) | 179,057 | 533 | 0.610 | 77.67% | 57.60% | 0.56% |
| logistic | scenario=pull_trap (+ all honest) | 179,008 | 484 | 0.508 | 70.87% | 46.07% | 0.95% |
| logistic | scenario=mule (+ all honest) | 178,785 | 261 | 0.680 | 83.91% | 65.13% | 0.35% |
| logistic | persona=salaried | 49,626 | 366 | 0.747 | 77.60% | 54.92% | 0.49% |
| logistic | persona=senior | 8,753 | 311 | 0.794 | 77.81% | 54.66% | 1.31% |
| logistic | persona=shopkeeper | 91,839 | 266 | 0.629 | 78.20% | 52.63% | 0.48% |
| logistic | persona=student | 29,584 | 335 | 0.769 | 72.24% | 56.42% | 0.70% |
| logistic | history-poor (<5 earlier payments) | 233 | 10 | 0.836 | 80.00% | 60.00% | 2.24% |
| logistic | history >= 5 earlier payments | 179,569 | 1,268 | 0.721 | 76.34% | 54.73% | 0.65% |
| logistic | scams to confirmed-scam payees (+ all honest) | 178,617 | 93 | 1.000 | 100.00% | 100.00% | 0.00% |
| logistic | scams to other payees (+ all honest) | 179,709 | 1,185 | 0.683 | 74.51% | 51.22% | 0.74% |

Run time: 103 s.
