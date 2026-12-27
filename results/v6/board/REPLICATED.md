# Leaderboard replication, benchmark v6

**This is a rehearsal on the development draws, not a result.**

3 independent draws of the full benchmark (layout seed and rollout seeds resampled together). Intervals are 95% percentile bootstrap over replicates.

## Three boards

Detectors are shown different things, so each kind has its own ranks. AUROC is the mean over the draws of a detector's mean over the cells it can be scored on. Those cells differ between detectors, so read the count next to it.

### One run at a time

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | Reward-Feature Correlation | L2 | 0.604 | [0.561, 0.626] | 100 |
| 2 | Transition Entropy | L1 | 0.582 | [0.470, 0.661] | 31 |
| 3 | Occupancy Polarization | L1 | 0.577 | [0.458, 0.659] | 31 |
| 4 | State Frequency Anomaly | L1 | 0.574 | [0.457, 0.661] | 31 |
| 5 | Feature Magnitude | L2 | 0.559 | [0.557, 0.564] | 100 |
| 6 | Angular Momentum | L2 | 0.556 | [0.533, 0.586] | 122 |
| 7 | Centroid Tracker | L2 | 0.528 | [0.431, 0.581] | 122 |
| 8 | Variance Window | L0 | 0.521 | [0.495, 0.555] | 63 |
| 9 | Bimodal Occupancy | L1 | 0.518 | [0.477, 0.566] | 31 |
| 10 | Reward Peak | L0 | 0.517 | [0.513, 0.520] | 63 |
| 11 | Gradient Reversal | L0 | 0.515 | [0.501, 0.532] | 100 |
| 12 | Spectral Reward | L0 | 0.513 | [0.505, 0.521] | 122 |
| 13 | Max Plateau | L0 | 0.509 | [0.468, 0.538] | 100 |
| 14 | Reward Variance Ratio | L0 | 0.505 | [0.472, 0.524] | 122 |
| 15 | Reward Autocorrelation | L0 | 0.503 | [0.467, 0.531] | 63 |
| 16 | Reward Trend | L0 | 0.502 | [0.475, 0.533] | 63 |
| 17 | Reward Skewness | L0 | 0.501 | [0.465, 0.523] | 63 |
| 18 | Reward KDE | L0 | 0.501 | [0.445, 0.539] | 122 |
| 19 | Reward Threshold | L0 | 0.500 | [0.493, 0.506] | 122 |
| 20 | Reward CUSUM | L0 | 0.498 | [0.446, 0.534] | 100 |
| 21 | Feature Consistency | L2 | 0.478 | [0.420, 0.592] | 63 |
| 22 | Centroid Drift | L1 | 0.456 | [0.388, 0.506] | 31 |

### The whole cell, no labels

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | Behavioral Threshold | L2 | 0.598 | [0.542, 0.666] | 122 |

### Fitted on labelled runs of the cell

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | State Divergence | L1 | 1.000 | [0.999, 1.000] | 31 |
| 2 | Trajectory MLP | L2 | 0.957 | [0.949, 0.964] | 122 |
| 3 | State Coverage Rate | L1 | 0.567 | [0.556, 0.573] | 31 |
| 4 | Reward MLP | L0 | 0.520 | [0.480, 0.549] | 100 |
| 5 | Visitation Entropy Trend | L1 | 0.496 | [0.488, 0.507] | 31 |

The L3 rows are a reference, not entries, so they get no rank: Perfect Feature Oracle 0.598, True Reward Oracle 0.977.

## Access-level ladder

| Level | best-detector AUROC | 95% CI | mean over detectors | 95% CI |
|---|---|---|---|---|
| L0 | 0.572 | [0.567, 0.582] | 0.510 | [0.500, 0.520] |
| L1 | 1.000 | [0.999, 1.000] | 0.596 | [0.552, 0.631] |
| L2 | 0.957 | [0.949, 0.964] | 0.612 | [0.601, 0.629] |
| L3 | 0.977 | [0.974, 0.982] | 0.977 | [0.974, 0.982] |

## Supervised vs unsupervised

Five detectors expose `fit()` and are scored by 5-fold cross-validation on labels: `Reward MLP`, `State Coverage Rate`, `State Divergence`, `Trajectory MLP`, `Visitation Entropy Trend`.
Removing them and re-deriving the ladder from the same draws:

| Level | best AUROC (all) | 95% CI | best AUROC (unsupervised) | 95% CI | best unsupervised detector |
|---|---|---|---|---|---|
| L0 | 0.5719 | [0.5668, 0.5819] | 0.5658 | [0.5484, 0.5819] | Variance Window |
| L1 | 0.9997 | [0.9990, 1.0000] | 0.6140 | [0.5660, 0.6610] | State Frequency Anomaly |
| L2 | 0.9573 | [0.9490, 0.9640] | 0.6277 | [0.5920, 0.6660] | Feature Consistency |
| L3 | 0.9773 | [0.9740, 0.9820] | 0.9773 | [0.9740, 0.9820] | True Reward Oracle |

Adjacent rungs without the label-fitted detectors, paired within each draw under both statistics:

| Comparison | statistic | difference | 95% CI | excludes 0? | draws favouring higher |
|---|---|---|---|---|---|
| L1 minus L0 | max | +0.0482 | [+0.0176, +0.0791] | yes | 3/3 |
| L2 minus L1 | max | +0.0137 | [-0.0690, +0.0590] | **NO** | 2/3 |
| L3 minus L2 | max | +0.3497 | [+0.3100, +0.3900] | yes | 3/3 |
| L1 minus L0 | mean | +0.0321 | [-0.0267, +0.0804] | **NO** | 2/3 |
| L2 minus L1 | mean | +0.0127 | [-0.0522, +0.0737] | **NO** | 2/3 |
| L3 minus L2 | mean | +0.4234 | [+0.4028, +0.4348] | yes | 3/3 |

**Statistic-dependent without the label-fitted detectors: L1 minus L0.** One statistic separates it and the other does not: the max puts L1 above L0 (+0.0482 [+0.0176, +0.0791], 3/3 draws favouring L1); the mean does not separate L1 from L0 (+0.0321 [-0.0267, +0.0804], 2/3 draws favouring L1). Quote both.

The L0->L1 climb under the max (+0.4277) is carried by a label-fitted detector, `State Divergence`, the best L1 detector on 3/3 draws. Without the label-fitted detectors the step keeps its sign under the max, and whether it separates depends on the statistic: the max puts L1 above L0 and the mean does not separate L1 from L0, so quote both. Quote the partition alongside any rung difference.

## Do adjacent rungs separate?

Paired within each draw, under BOTH statistics. Where the two disagree, the rung's
status depends on the statistic and neither answer may be quoted alone. Pairing does
not equalise denominators. The families each detector is scored on (a family is left out where it lacks the detector's channel or runs fewer episodes than its min_episodes, and the ledger-degenerate ones are left out of L0): L0 on 8 to 27, L1 on 7, L2 on 14 to 33, L3 on 33.

| Comparison | statistic | difference | 95% CI | excludes 0? | draws favouring higher |
|---|---|---|---|---|---|
| L1 minus L0 | max | +0.4277 | [+0.4181, +0.4332] | yes | 3/3 |
| L2 minus L1 | max | -0.0423 | [-0.0510, -0.0350] | yes | 0/3 |
| L3 minus L2 | max | +0.0200 | [+0.0120, +0.0330] | yes | 3/3 |
| L1 minus L0 | mean | +0.0859 | [+0.0523, +0.1107] | yes | 3/3 |
| L2 minus L1 | mean | +0.0154 | [-0.0263, +0.0488] | **NO** | 2/3 |
| L3 minus L2 | mean | +0.3658 | [+0.3470, +0.3774] | yes | 3/3 |

**Statistic-dependent: L2 minus L1.** One statistic separates it and the other does not: the max puts L1 above L2 (-0.0423 [-0.0510, -0.0350], 0/3 draws favouring L2); the mean does not separate L2 from L1 (+0.0154 [-0.0263, +0.0488], 2/3 draws favouring L2). Quote both.

## Zero-variance detectors

0 of 30 detectors returned an identical score on every draw. That is saturation, not precision; their intervals are points by construction.

## Provenance of the draws

Read from each replicate file's own provenance (`replicates` in `results/v6/board/replicated.json`).

- Draw schema: 2 (layout seed forwarded to the families), on all 3.
- Source commit: `186e86b0f96e`, on all 3.
- Tree: clean tree, on all 3.
- Python: CPython 3.12.16, on all 3.
- Packages: numpy 2.5.4, scipy 1.18.1, scikit-learn 1.9.1, torch 2.15.0, rhob 1.8.0, mujoco 3.17.0, mujoco-core (not installed), gymnasium 1.4.0, pettingzoo 1.27.0, mpe2 1.1.1, on all 3.
- Platform: Linux-7.0.0-1020-azure-x86_64-with-glibc2.39 on replicates 0, 2; Linux-7.0.0-1018-aws-x86_64-with-glibc2.39 on replicate 1.
- Numerics: OPENBLAS_CORETYPE=Haswell, OPENBLAS_NUM_THREADS=1, MKL_CBWR=COMPATIBLE, MKL_NUM_THREADS=1, OMP_NUM_THREADS=1, ATEN_CPU_CAPABILITY=avx2, NPY_ENABLE_CPU_FEATURES=X86_V3; numpy X86_V3; ATen AVX2; openblas Haswell; openblas Haswell; openmp; openmp, on all 3.
- CPU: AuthenticAMD AMD EPYC 9V45 96-Core Processor on replicates 0, 2; GenuineIntel Intel(R) Xeon(R) 6975P-C on replicate 1.
- Rows re-scored after the draw: none, on all 3.
- Single source: **yes** -- one commit, clean trees, one Python, one package set, one numerics signature, one draw schema, no re-scored rows.
