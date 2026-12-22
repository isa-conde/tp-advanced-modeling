# Task 3 ANOVA: baseline vs policy G (global selection)

Generated: 2026-12-22T08:57:21. Script: `anova_task3_gpu.py`. All numbers below are taken from `output/anova_task3_tables.xlsx`.

## 1. Data and design

- Source file: `anova_input/tp-advanced-modeling/policy_results/task3_factorial_g_dirty_only/task3_all_runs.csv` (copied to `input/task3_all_runs.csv`).
- SHA-256: `128c88ef2bc97f9dcc2eb90bcf35825e94c5715b861c1e601f91f3ee3311d9f2`.
- Design: scenario (baseline, g_global_selection) x demand (5000, 7000, 9000 RTI/day) x screening capacity (15, 20, 25 UL/day) x 20 seeds (101-120, blocks) = 360 runs. The same seed uses the same demand plan in both scenarios, so observations are paired.
- Data validations (sheet `checks`):

| check | result |
|---|---|
| rows == 360 | PASS |
| no duplicate (scenario, capacity, demand, seed) | PASS |
| each (scenario, capacity, demand) has 20 rows and seeds 101-120 | PASS |
| no missing values in KPIs and factors | PASS |
| inventory_conserved True in all rows | PASS |
| demand_plan_sha256 identical between scenarios within (capacity, demand, seed) | PASS |
| pool_backorders cell means match reference (abs tol 0.5) | PASS |

## 2. Method

- **Model (Part A, CPU, statsmodels OLS):** `y ~ C(scenario) * C(demand) * C(capacity) + C(seed)`. The seed is an additive block (randomized complete block design: every seed appears in all 18 cells). The design is balanced, so type I/II/III sums of squares coincide; type II is reported, with partial eta squared = SS_effect / (SS_effect + SS_residual). Residual df = 323.
- **Transformation:** `pool_backorders`, `producer_backorders` and `zero_stock_pct` are analysed as `log1p(x)`; `cycle_days` and `turnover` are analysed on the original scale. The three transformed KPIs have many exact zeros and very long tails (cell means differ by several orders of magnitude), so an ANOVA on the original scale would violate homogeneity of variances in an extreme way.
- **Assumptions:** Shapiro-Wilk on the 360 residuals; Brown-Forsythe (Levene, median-centred) on residuals grouped by the 18 scenario x demand x capacity cells; number of cells with zero variance in y.
- **Part B (GPU, float64, CUDA):** paired differences D = y_G - y_baseline (transformed scale) per (capacity, demand, seed). (i) Exact sign-flip test per cell enumerating all 2^20 sign vectors, statistic = mean(D), two-sided; Holm correction over the 9 cells within each KPI. (ii) Percentile bootstrap 95% CI (200,000 resamples) of the mean original-scale difference per cell. (iii) Global effect: Monte Carlo sign-flip test on the 180 paired differences (1,000,000 resamples). (iv) Omnibus interaction test: block ANOVA of D on capacity x demand with seed blocks; within-seed permutation of the 9 cells (100,000 permutations), p = (1 + #{F_perm >= F_obs}) / (1 + B).
- Global random seed: 20261222 (torch CUDA generator and NumPy).

## 3. Results per KPI

### Pooler backorders (`pool_backorders`, primary; analysed as log(1 + backorders [RTI]))

Significant ANOVA terms (p < 0.05):

| term | df | F | p | partial eta sq |
|---|---|---|---|---|
| C(scenario) | 1 | 278.70 | 1.51e-45 | 0.463 |
| C(demand) | 2 | 487.45 | 2.80e-98 | 0.751 |
| C(capacity) | 2 | 756.03 | 1.44e-122 | 0.824 |
| C(scenario):C(capacity) | 2 | 13.06 | 3.52e-06 | 0.075 |
| C(demand):C(capacity) | 4 | 70.18 | 1.03e-42 | 0.465 |
| C(scenario):C(demand):C(capacity) | 4 | 61.24 | 1.83e-38 | 0.431 |
| C(seed) | 19 | 6.77 | 5.26e-15 | 0.285 |

Non-significant terms: C(scenario):C(demand).

Assumptions: Shapiro-Wilk W = 0.8881 (p = 1.47e-15); Brown-Forsythe = 4.111 (p = 1.56e-07); cells with zero variance in y: 5 of 18. At least one assumption test has p < 0.05, so the parametric tests are interpreted as approximate and are backed by the permutation tests of Part B.

Paired differences per cell (G minus baseline, original scale):

| capacity | demand | mean diff G-base [RTI] | 95% bootstrap CI | better/equal/worse | p exact | p Holm | degenerate |
|---|---|---|---|---|---|---|---|
| 15 | 5000 | -21,156.000 | [-32,080.936, -12,178.625] | 19/1/0 | 3.81e-06 | 2.29e-05 | False |
| 15 | 7000 | -61,914.575 | [-71,172.963, -52,639.727] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 15 | 9000 | -51,523.781 | [-60,028.858, -43,919.797] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 20 | 5000 | -95.041 | [-229.041, -4.740] | 4/16/0 | 0.1250 | 0.3750 | False |
| 20 | 7000 | -4,483.205 | [-9,833.786, -907.203] | 17/3/0 | 1.53e-05 | 7.63e-05 | False |
| 20 | 9000 | -34,244.904 | [-43,507.543, -26,197.635] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 25 | 5000 | 0.000 | [0.000, 0.000] | 0/20/0 | 1.0000 | 1.0000 | True |
| 25 | 7000 | -5.945 | [-16.329, 0.000] | 3/17/0 | 0.2500 | 0.5000 | False |
| 25 | 9000 | -3,865.397 | [-8,410.745, -634.110] | 16/4/0 | 3.05e-05 | 1.22e-04 | False |

### Zero-stock frequency (`zero_stock_pct`, primary; analysed as log(1 + zero-stock frequency [%]))

Significant ANOVA terms (p < 0.05):

| term | df | F | p | partial eta sq |
|---|---|---|---|---|
| C(scenario) | 1 | 112.39 | 9.89e-23 | 0.258 |
| C(demand) | 2 | 422.30 | 7.38e-91 | 0.723 |
| C(capacity) | 2 | 672.98 | 6.48e-116 | 0.806 |
| C(scenario):C(capacity) | 2 | 35.92 | 8.18e-15 | 0.182 |
| C(demand):C(capacity) | 4 | 115.06 | 7.17e-61 | 0.588 |
| C(scenario):C(demand):C(capacity) | 4 | 21.22 | 1.49e-15 | 0.208 |
| C(seed) | 19 | 7.44 | 1.02e-16 | 0.304 |

Non-significant terms: C(scenario):C(demand).

Assumptions: Shapiro-Wilk W = 0.9541 (p = 3.63e-09); Brown-Forsythe = 8.404 (p = 6.67e-18); cells with zero variance in y: 9 of 18. At least one assumption test has p < 0.05, so the parametric tests are interpreted as approximate and are backed by the permutation tests of Part B.

Paired differences per cell (G minus baseline, original scale):

| capacity | demand | mean diff G-base [%] | 95% bootstrap CI | better/equal/worse | p exact | p Holm | degenerate |
|---|---|---|---|---|---|---|---|
| 15 | 5000 | -4.802 | [-7.773, -2.399] | 17/3/0 | 1.53e-05 | 9.16e-05 | False |
| 15 | 7000 | -14.642 | [-17.013, -12.218] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 15 | 9000 | -4.866 | [-5.880, -3.886] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 20 | 5000 | 0.000 | [0.000, 0.000] | 0/20/0 | 1.0000 | 1.0000 | True |
| 20 | 7000 | -0.881 | [-2.279, -0.036] | 8/12/0 | 0.0078 | 0.0391 | False |
| 20 | 9000 | -5.832 | [-7.395, -4.345] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 25 | 5000 | 0.000 | [0.000, 0.000] | 0/20/0 | 1.0000 | 1.0000 | True |
| 25 | 7000 | 0.000 | [0.000, 0.000] | 0/20/0 | 1.0000 | 1.0000 | True |
| 25 | 9000 | -0.562 | [-1.406, -0.009] | 5/15/0 | 0.0625 | 0.2500 | False |

### Cycle time (`cycle_days`, primary; analysed as cycle time [days])

Significant ANOVA terms (p < 0.05):

| term | df | F | p | partial eta sq |
|---|---|---|---|---|
| C(demand) | 2 | 25,574.16 | < 1e-300 (underflow) | 0.994 |
| C(capacity) | 2 | 17.49 | 6.15e-08 | 0.098 |
| C(scenario):C(demand) | 2 | 14.57 | 8.72e-07 | 0.083 |
| C(demand):C(capacity) | 4 | 113.23 | 3.23e-60 | 0.584 |
| C(scenario):C(demand):C(capacity) | 4 | 3.44 | 0.0090 | 0.041 |
| C(seed) | 19 | 3.01 | 3.24e-05 | 0.151 |

Non-significant terms: C(scenario), C(scenario):C(capacity).

Assumptions: Shapiro-Wilk W = 0.9633 (p = 7.45e-08); Brown-Forsythe = 7.584 (p = 5.72e-16); cells with zero variance in y: 0 of 18. At least one assumption test has p < 0.05, so the parametric tests are interpreted as approximate and are backed by the permutation tests of Part B.

Paired differences per cell (G minus baseline, original scale):

| capacity | demand | mean diff G-base [days] | 95% bootstrap CI | better/equal/worse | p exact | p Holm | degenerate |
|---|---|---|---|---|---|---|---|
| 15 | 5000 | 1.231 | [0.315, 2.148] | 4/0/16 | 0.0193 | 0.1158 | False |
| 15 | 7000 | -0.211 | [-0.671, 0.227] | 11/0/9 | 0.3882 | 1.0000 | False |
| 15 | 9000 | -0.730 | [-1.013, -0.471] | 19/0/1 | 1.14e-05 | 9.16e-05 | False |
| 20 | 5000 | 0.370 | [0.057, 0.713] | 7/0/13 | 0.0395 | 0.1976 | False |
| 20 | 7000 | -0.099 | [-0.420, 0.277] | 13/0/7 | 0.6123 | 1.0000 | False |
| 20 | 9000 | -0.088 | [-0.445, 0.221] | 10/0/10 | 0.6424 | 1.0000 | False |
| 25 | 5000 | 0.291 | [0.161, 0.433] | 2/0/18 | 2.04e-04 | 0.0014 | False |
| 25 | 7000 | -0.439 | [-0.519, -0.358] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 25 | 9000 | -0.141 | [-0.347, 0.085] | 13/0/7 | 0.2262 | 0.9047 | False |

### Producer backorders (`producer_backorders`, secondary; analysed as log(1 + backorders [RTI]))

Significant ANOVA terms (p < 0.05):

| term | df | F | p | partial eta sq |
|---|---|---|---|---|
| C(scenario) | 1 | 148.40 | 2.39e-28 | 0.315 |
| C(demand) | 2 | 415.32 | 5.14e-90 | 0.720 |
| C(capacity) | 2 | 721.70 | 6.78e-120 | 0.817 |
| C(scenario):C(capacity) | 2 | 29.19 | 2.22e-12 | 0.153 |
| C(demand):C(capacity) | 4 | 95.95 | 1.05e-53 | 0.543 |
| C(scenario):C(demand):C(capacity) | 4 | 28.23 | 4.03e-20 | 0.259 |
| C(seed) | 19 | 6.05 | 3.80e-13 | 0.262 |

Non-significant terms: C(scenario):C(demand).

Assumptions: Shapiro-Wilk W = 0.9063 (p = 3.91e-14); Brown-Forsythe = 4.958 (p = 1.32e-09); cells with zero variance in y: 9 of 18. At least one assumption test has p < 0.05, so the parametric tests are interpreted as approximate and are backed by the permutation tests of Part B.

Paired differences per cell (G minus baseline, original scale):

| capacity | demand | mean diff G-base [RTI] | 95% bootstrap CI | better/equal/worse | p exact | p Holm | degenerate |
|---|---|---|---|---|---|---|---|
| 15 | 5000 | -6,848.491 | [-12,721.525, -2,212.077] | 18/2/0 | 7.63e-06 | 4.58e-05 | False |
| 15 | 7000 | -41,605.700 | [-51,844.542, -31,845.353] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 15 | 9000 | -52,072.066 | [-60,810.758, -44,340.060] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 20 | 5000 | 0.000 | [0.000, 0.000] | 0/20/0 | 1.0000 | 1.0000 | True |
| 20 | 7000 | -1,118.072 | [-2,977.550, -13.795] | 9/11/0 | 0.0039 | 0.0195 | False |
| 20 | 9000 | -27,243.065 | [-38,096.050, -17,729.137] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 25 | 5000 | 0.000 | [0.000, 0.000] | 0/20/0 | 1.0000 | 1.0000 | True |
| 25 | 7000 | 0.000 | [0.000, 0.000] | 0/20/0 | 1.0000 | 1.0000 | True |
| 25 | 9000 | -925.965 | [-2,430.976, -4.745] | 8/12/0 | 0.0078 | 0.0312 | False |

### Turnover (`turnover`, secondary; analysed as turnover [cycles per RTI])

Significant ANOVA terms (p < 0.05):

| term | df | F | p | partial eta sq |
|---|---|---|---|---|
| C(scenario) | 1 | 83.26 | 7.95e-18 | 0.205 |
| C(demand) | 2 | 25,735.83 | < 1e-300 (underflow) | 0.994 |
| C(capacity) | 2 | 545.65 | 2.65e-104 | 0.772 |
| C(scenario):C(demand) | 2 | 16.39 | 1.67e-07 | 0.092 |
| C(scenario):C(capacity) | 2 | 41.36 | 1.02e-16 | 0.204 |
| C(demand):C(capacity) | 4 | 257.03 | 5.27e-99 | 0.761 |
| C(scenario):C(demand):C(capacity) | 4 | 7.72 | 5.91e-06 | 0.087 |
| C(seed) | 19 | 7.92 | 6.15e-18 | 0.318 |

Non-significant terms: none.

Assumptions: Shapiro-Wilk W = 0.9589 (p = 1.69e-08); Brown-Forsythe = 6.413 (p = 3.71e-13); cells with zero variance in y: 0 of 18. At least one assumption test has p < 0.05, so the parametric tests are interpreted as approximate and are backed by the permutation tests of Part B.

Paired differences per cell (G minus baseline, original scale):

| capacity | demand | mean diff G-base [cycles per RTI] | 95% bootstrap CI | better/equal/worse | p exact | p Holm | degenerate |
|---|---|---|---|---|---|---|---|
| 15 | 5000 | 0.070 | [0.022, 0.132] | 17/0/3 | 2.31e-04 | 0.0014 | False |
| 15 | 7000 | 0.431 | [0.351, 0.508] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 15 | 9000 | 0.437 | [0.388, 0.491] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 20 | 5000 | -1.261e-04 | [-7.402e-04, 3.831e-04] | 12/0/8 | 0.6870 | 1.0000 | False |
| 20 | 7000 | 0.014 | [-1.270e-04, 0.040] | 7/4/9 | 0.2180 | 0.8722 | False |
| 20 | 9000 | 0.224 | [0.161, 0.294] | 20/0/0 | 1.91e-06 | 1.72e-05 | False |
| 25 | 5000 | -6.521e-05 | [-4.803e-04, 3.024e-04] | 12/0/8 | 0.7705 | 1.0000 | False |
| 25 | 7000 | 5.081e-05 | [2.478e-06, 1.242e-04] | 13/5/2 | 0.0717 | 0.3586 | False |
| 25 | 9000 | 0.011 | [-4.012e-05, 0.030] | 2/14/4 | 0.5000 | 1.0000 | False |

## 4. Global effect and interaction

| KPI | mean D (transformed) | mean diff (original) | median diff (original) | p (sign-flip, 1e6) |
|---|---|---|---|---|
| pool_backorders | -2.828 | -19,698.761 | -1,360.274 | 1.00e-06 |
| zero_stock_pct | -0.505 | -3.509 | -0.011 | 1.00e-06 |
| cycle_days | 0.020 | 0.020 | -0.127 | 0.8021 |
| producer_backorders | -2.022 | -14,423.707 | -4.710 | 1.00e-06 |
| turnover | 0.132 | 0.132 | 7.265e-04 | 1.00e-06 |

Omnibus test of whether the effect of G depends on demand and/or capacity. The three p-values test the same global null hypothesis (the distribution of the G minus baseline difference is the same in the 9 cells) with different statistics, sensitive to different patterns (capacity, demand, interaction).

| KPI | term | F (D) | p permutation | p parametric | SS_err | note |
|---|---|---|---|---|---|---|
| pool_backorders | scenario:capacity | 12.67 | 1.00e-05 | 8.11e-06 | 808.872 |  |
| pool_backorders | scenario:demand | 2.89 | 0.0586 | 0.0587 | 808.872 |  |
| pool_backorders | scenario:demand:capacity | 59.43 | 1.00e-05 | 3.95e-30 | 808.872 |  |
| zero_stock_pct | scenario:capacity | 50.53 | 1.00e-05 | 1.50e-17 | 44.137 |  |
| zero_stock_pct | scenario:demand | 3.16 | 0.0436 | 0.0451 | 44.137 |  |
| zero_stock_pct | scenario:demand:capacity | 29.85 | 1.00e-05 | 2.52e-18 | 44.137 |  |
| cycle_days | scenario:capacity | 0.69 | 0.5092 | 0.5056 | 140.336 |  |
| cycle_days | scenario:demand | 18.23 | 1.00e-05 | 8.04e-08 | 140.336 |  |
| cycle_days | scenario:demand:capacity | 4.30 | 0.0019 | 0.0025 | 140.336 |  |
| producer_backorders | scenario:capacity | 31.83 | 1.00e-05 | 2.85e-12 | 691.250 |  |
| producer_backorders | scenario:demand | 0.54 | 0.5852 | 0.5865 | 691.250 |  |
| producer_backorders | scenario:demand:capacity | 30.78 | 1.00e-05 | 9.17e-19 | 691.250 |  |
| turnover | scenario:capacity | 226.93 | 1.00e-05 | 2.29e-46 | 1.045 |  |
| turnover | scenario:demand | 89.92 | 1.00e-05 | 1.70e-26 | 1.045 |  |
| turnover | scenario:demand:capacity | 42.38 | 1.00e-05 | 7.67e-24 | 1.045 |  |

## 5. Operational relevance

Cells considered: those where the baseline mean of `pool_backorders` is greater than 0 ((15, 5000), (15, 7000), (15, 9000), (20, 5000), (20, 7000), (20, 9000), (25, 7000), (25, 9000); capacity, demand).

- **Pooler backorders:** mean G minus baseline difference across these 8 cells ranges from -61,914.575 RTI (capacity 15, demand 7000) to -5.945 RTI (capacity 25, demand 7000); Holm-significant cells: 6 of 8.
- **Zero-stock frequency:** mean G minus baseline difference across these 8 cells ranges from -14.642 % (capacity 15, demand 7000) to 0.000 % (capacity 20, demand 5000); Holm-significant cells: 5 of 8.
- **Cycle time:** mean G minus baseline difference across these 8 cells ranges from -0.730 days (capacity 15, demand 9000) to 1.231 days (capacity 15, demand 5000); Holm-significant cells: 2 of 8.
- **Producer backorders:** mean G minus baseline difference across these 8 cells ranges from -52,072.066 RTI (capacity 15, demand 9000) to 0.000 RTI (capacity 20, demand 5000); Holm-significant cells: 6 of 8.
- **Turnover:** mean G minus baseline difference across these 8 cells ranges from -1.261e-04 cycles per RTI (capacity 20, demand 5000) to 0.437 cycles per RTI (capacity 15, demand 9000); Holm-significant cells: 4 of 8.

## 6. Limitations

- Normality and/or homogeneity of variance are only approximately satisfied where the assumption tests reject (Section 3); the parametric p-values are therefore approximate and are backed by permutation tests.
- Degenerate cells (all 20 paired differences exactly 0, p set to 1): 7: pool_backorders (25, 5000), zero_stock_pct (20, 5000), zero_stock_pct (25, 5000), zero_stock_pct (25, 7000), producer_backorders (20, 5000), producer_backorders (25, 5000), producer_backorders (25, 7000).
- The same 20 seeds are shared across all cells, so cell-level tests are not independent of each other.
- Each run simulates a single year (365 days) per seed.
- Conclusions only cover the tested ranges: demand 5000-9000 RTI/day and screening capacity 15-25 UL/day.

## 7. GPU execution summary

- Device: NVIDIA GeForce GTX 1650 Ti (4096 MiB), torch 2.11.0+cu128, CUDA 12.8
- Max GPU utilization during GPU stage (nvidia-smi, 0.5 s sampling, 5 samples): 50 %
- Max GPU memory used (nvidia-smi): 605 MiB
- torch.cuda.max_memory_allocated(): 247.5 MiB
- GPU stage wall time: 2.09 s
- Exact sign combinations evaluated: 47,185,920
- Bootstrap resamples: 9,000,000
- Global sign-flip resamples: 5,000,000
- Omnibus within-seed permutations: 500,000
- Total permutations and resamples on GPU: 61,685,920
