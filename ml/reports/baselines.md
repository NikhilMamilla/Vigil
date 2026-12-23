# Baselines (measured on synthetic data)

All figures are measured on synthetic data from `vigil_ml.generator`; they say nothing about real payments.

Split by IST calendar day: train days 0-59, validation 60-74, test 75 onward. Baselines are fit or
defined on train only. Alerts flag the top share of all payments in the split by score (ties broken
with seed 0). 95% CIs: 200 bootstrap resamples by payer, test split only.

| split | rows | scams |
|---|---|---|
| train | 720,622 | 3,528 |
| validation | 179,834 | 961 |
| test | 180,152 | 914 |

## DATA WARNING

A baseline reaches PR-AUC 0.974 (> 0.95). The generator may be too easy to separate;
treat model results on this data with suspicion. The data was not tuned to change this.

## Overall, validation split

| baseline | PR-AUC | recall at 1% alerts | recall at 0.5% alerts | honest flagged for 80% recall |
|---|---|---|---|---|
| rules-only | 0.118 | 12.17% | 11.97% | 76.16% |
| amount-only | 0.030 | 3.02% | 0.52% | 19.83% |
| logistic | 0.974 | 99.79% | 88.55% | 0.00% |

## Slices, validation split

Recall uses the split-wide alert set; PR-AUC and honest-for-80% are computed within the slice.

| baseline | slice | rows | scams | PR-AUC | recall at 1% | recall at 0.5% | honest flagged for 80% recall |
|---|---|---|---|---|---|---|---|
| rules-only | scenario=impersonation (+ all honest) | 179,250 | 377 | 0.002 | 0.80% | 0.80% | 81.08% |
| rules-only | scenario=pull_trap (+ all honest) | 179,199 | 326 | 0.048 | 5.83% | 5.21% | 77.71% |
| rules-only | scenario=mule (+ all honest) | 179,131 | 258 | 0.365 | 36.82% | 36.82% | 71.40% |
| rules-only | persona=salaried | 49,496 | 295 | 0.114 | 11.53% | 11.53% | 76.59% |
| rules-only | persona=senior | 8,782 | 227 | 0.146 | 13.66% | 13.22% | 77.91% |
| rules-only | persona=shopkeeper | 91,834 | 176 | 0.104 | 11.36% | 10.80% | 71.08% |
| rules-only | persona=student | 29,722 | 263 | 0.126 | 12.17% | 12.17% | 72.93% |
| rules-only | history-poor (<5 earlier payments) | 0 | 0 | n/a | n/a | n/a | n/a |
| rules-only | history >= 5 earlier payments | 179,834 | 961 | 0.118 | 12.17% | 11.97% | 76.16% |
| rules-only | scams to confirmed-scam payees (+ all honest) | 178,982 | 109 | 1.000 | 100.00% | 100.00% | 0.00% |
| rules-only | scams to other payees (+ all honest) | 179,725 | 852 | 0.005 | 0.94% | 0.70% | 77.57% |
| amount-only | scenario=impersonation (+ all honest) | 179,250 | 377 | 0.027 | 7.69% | 1.33% | 5.13% |
| amount-only | scenario=pull_trap (+ all honest) | 179,199 | 326 | 0.005 | 0.00% | 0.00% | 31.98% |
| amount-only | scenario=mule (+ all honest) | 179,131 | 258 | 0.006 | 0.00% | 0.00% | 17.62% |
| amount-only | persona=salaried | 49,496 | 295 | 0.027 | 0.00% | 0.00% | 22.47% |
| amount-only | persona=senior | 8,782 | 227 | 0.161 | 0.44% | 0.00% | 18.87% |
| amount-only | persona=shopkeeper | 91,834 | 176 | 0.008 | 0.00% | 0.00% | 27.98% |
| amount-only | persona=student | 29,722 | 263 | 0.066 | 10.65% | 1.90% | 16.09% |
| amount-only | history-poor (<5 earlier payments) | 0 | 0 | n/a | n/a | n/a | n/a |
| amount-only | history >= 5 earlier payments | 179,834 | 961 | 0.030 | 3.02% | 0.52% | 19.83% |
| amount-only | scams to confirmed-scam payees (+ all honest) | 178,982 | 109 | 0.003 | 0.00% | 0.00% | 18.47% |
| amount-only | scams to other payees (+ all honest) | 179,725 | 852 | 0.028 | 3.40% | 0.59% | 19.92% |
| logistic | scenario=impersonation (+ all honest) | 179,250 | 377 | 0.974 | 99.73% | 93.63% | 0.00% |
| logistic | scenario=pull_trap (+ all honest) | 179,199 | 326 | 0.946 | 100.00% | 87.73% | 0.01% |
| logistic | scenario=mule (+ all honest) | 179,131 | 258 | 0.897 | 99.61% | 82.17% | 0.02% |
| logistic | persona=salaried | 49,496 | 295 | 0.980 | 100.00% | 89.15% | 0.00% |
| logistic | persona=senior | 8,782 | 227 | 0.996 | 100.00% | 88.99% | 0.00% |
| logistic | persona=shopkeeper | 91,834 | 176 | 0.939 | 98.86% | 87.50% | 0.00% |
| logistic | persona=student | 29,722 | 263 | 0.987 | 100.00% | 88.21% | 0.01% |
| logistic | history-poor (<5 earlier payments) | 0 | 0 | n/a | n/a | n/a | n/a |
| logistic | history >= 5 earlier payments | 179,834 | 961 | 0.974 | 99.79% | 88.55% | 0.00% |
| logistic | scams to confirmed-scam payees (+ all honest) | 178,982 | 109 | 1.000 | 100.00% | 100.00% | 0.00% |
| logistic | scams to other payees (+ all honest) | 179,725 | 852 | 0.968 | 99.77% | 87.09% | 0.01% |

## Overall, test split

| baseline | PR-AUC | recall at 1% alerts | recall at 0.5% alerts | honest flagged for 80% recall |
|---|---|---|---|---|
| rules-only | 0.091 [0.076, 0.110] | 9.96% [7.97%, 11.54%] | 9.08% | 79.64% |
| amount-only | 0.028 [0.025, 0.031] | 3.17% [2.01%, 4.44%] | 0.44% | 24.15% |
| logistic | 0.962 [0.954, 0.970] | 99.56% [98.77%, 100.00%] | 88.40% | 0.01% |

## Slices, test split

Recall uses the split-wide alert set; PR-AUC and honest-for-80% are computed within the slice.

| baseline | slice | rows | scams | PR-AUC | recall at 1% | recall at 0.5% | honest flagged for 80% recall |
|---|---|---|---|---|---|---|---|
| rules-only | scenario=impersonation (+ all honest) | 179,616 | 378 | 0.002 | 1.06% | 0.26% | 80.58% |
| rules-only | scenario=pull_trap (+ all honest) | 179,542 | 304 | 0.041 | 6.25% | 5.26% | 78.05% |
| rules-only | scenario=mule (+ all honest) | 179,470 | 232 | 0.285 | 29.31% | 28.45% | 74.32% |
| rules-only | persona=salaried | 49,487 | 273 | 0.097 | 10.62% | 9.89% | 82.21% |
| rules-only | persona=senior | 8,819 | 221 | 0.074 | 7.24% | 5.88% | 81.58% |
| rules-only | persona=shopkeeper | 92,400 | 176 | 0.107 | 11.93% | 10.80% | 74.33% |
| rules-only | persona=student | 29,446 | 244 | 0.106 | 10.25% | 9.84% | 75.86% |
| rules-only | history-poor (<5 earlier payments) | 0 | 0 | n/a | n/a | n/a | n/a |
| rules-only | history >= 5 earlier payments | 180,152 | 914 | 0.091 | 9.96% | 9.08% | 79.64% |
| rules-only | scams to confirmed-scam payees (+ all honest) | 179,315 | 77 | 1.000 | 100.00% | 100.00% | 0.00% |
| rules-only | scams to other payees (+ all honest) | 180,075 | 837 | 0.005 | 1.67% | 0.72% | 79.35% |
| amount-only | scenario=impersonation (+ all honest) | 179,616 | 378 | 0.024 | 7.67% | 1.06% | 6.70% |
| amount-only | scenario=pull_trap (+ all honest) | 179,542 | 304 | 0.005 | 0.00% | 0.00% | 34.04% |
| amount-only | scenario=mule (+ all honest) | 179,470 | 232 | 0.005 | 0.00% | 0.00% | 24.74% |
| amount-only | persona=salaried | 49,487 | 273 | 0.025 | 0.00% | 0.00% | 29.87% |
| amount-only | persona=senior | 8,819 | 221 | 0.157 | 0.00% | 0.00% | 23.69% |
| amount-only | persona=shopkeeper | 92,400 | 176 | 0.008 | 0.00% | 0.00% | 34.90% |
| amount-only | persona=student | 29,446 | 244 | 0.053 | 11.89% | 1.64% | 17.84% |
| amount-only | history-poor (<5 earlier payments) | 0 | 0 | n/a | n/a | n/a | n/a |
| amount-only | history >= 5 earlier payments | 180,152 | 914 | 0.028 | 3.17% | 0.44% | 24.15% |
| amount-only | scams to confirmed-scam payees (+ all honest) | 179,315 | 77 | 0.002 | 0.00% | 0.00% | 36.00% |
| amount-only | scams to other payees (+ all honest) | 180,075 | 837 | 0.026 | 3.46% | 0.48% | 23.55% |
| logistic | scenario=impersonation (+ all honest) | 179,616 | 378 | 0.946 | 98.94% | 92.33% | 0.01% |
| logistic | scenario=pull_trap (+ all honest) | 179,542 | 304 | 0.932 | 100.00% | 90.13% | 0.01% |
| logistic | scenario=mule (+ all honest) | 179,470 | 232 | 0.862 | 100.00% | 79.74% | 0.05% |
| logistic | persona=salaried | 49,487 | 273 | 0.978 | 99.63% | 89.74% | 0.00% |
| logistic | persona=senior | 8,819 | 221 | 0.993 | 99.55% | 88.69% | 0.01% |
| logistic | persona=shopkeeper | 92,400 | 176 | 0.930 | 100.00% | 89.77% | 0.01% |
| logistic | persona=student | 29,446 | 244 | 0.970 | 99.18% | 85.66% | 0.03% |
| logistic | history-poor (<5 earlier payments) | 0 | 0 | n/a | n/a | n/a | n/a |
| logistic | history >= 5 earlier payments | 180,152 | 914 | 0.962 | 99.56% | 88.40% | 0.01% |
| logistic | scams to confirmed-scam payees (+ all honest) | 179,315 | 77 | 1.000 | 100.00% | 100.00% | 0.00% |
| logistic | scams to other payees (+ all honest) | 180,075 | 837 | 0.956 | 99.52% | 87.34% | 0.02% |

Run time: 153 s.
