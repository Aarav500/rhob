# Leaderboard replication, benchmark v6

20 independent draws of the full benchmark (layout seed and rollout seeds resampled together). Intervals are 95% percentile bootstrap over replicates.

## Three boards

Detectors are shown different things, so each kind has its own ranks. AUROC is the mean over the draws of a detector's mean over the cells it can be scored on. Those cells differ between detectors, so read the count next to it.

### One run at a time

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | Reward-Feature Correlation | L2 | 0.578 | [0.568, 0.589] | 100 |
| 2 | Feature Magnitude | L2 | 0.549 | [0.543, 0.555] | 100 |
| 3 | Angular Momentum | L2 | 0.527 | [0.519, 0.534] | 122 |
| 4 | Centroid Tracker | L2 | 0.517 | [0.484, 0.552] | 122 |
| 5 | Bimodal Occupancy | L1 | 0.515 | [0.494, 0.539] | 31 |
| 6 | Reward Variance Ratio | L0 | 0.513 | [0.500, 0.526] | 122 |
| 7 | Feature Consistency | L2 | 0.509 | [0.484, 0.533] | 63 |
| 8 | Reward Autocorrelation | L0 | 0.508 | [0.499, 0.516] | 63 |
| 9 | Occupancy Polarization | L1 | 0.507 | [0.481, 0.532] | 31 |
| 10 | State Frequency Anomaly | L1 | 0.504 | [0.479, 0.530] | 31 |
| 11 | Spectral Reward | L0 | 0.504 | [0.492, 0.515] | 122 |
| 12 | Reward CUSUM | L0 | 0.504 | [0.489, 0.517] | 100 |
| 13 | Reward KDE | L0 | 0.504 | [0.490, 0.517] | 122 |
| 14 | Reward Peak | L0 | 0.502 | [0.493, 0.511] | 63 |
| 15 | Max Plateau | L0 | 0.502 | [0.490, 0.514] | 100 |
| 16 | Transition Entropy | L1 | 0.500 | [0.473, 0.525] | 31 |
| 17 | Reward Threshold | L0 | 0.498 | [0.485, 0.511] | 122 |
| 18 | Variance Window | L0 | 0.497 | [0.485, 0.509] | 63 |
| 19 | Reward Skewness | L0 | 0.493 | [0.477, 0.507] | 63 |
| 20 | Reward Trend | L0 | 0.492 | [0.477, 0.506] | 63 |
| 21 | Gradient Reversal | L0 | 0.492 | [0.482, 0.502] | 100 |
| 22 | Centroid Drift | L1 | 0.464 | [0.432, 0.495] | 31 |

### The whole cell, no labels

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | Behavioral Threshold | L2 | 0.527 | [0.506, 0.549] | 122 |

### Fitted on labelled runs of the cell

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | State Divergence | L1 | 0.999 | [0.997, 1.000] | 31 |
| 2 | Trajectory MLP | L2 | 0.940 | [0.936, 0.944] | 122 |
| 3 | State Coverage Rate | L1 | 0.577 | [0.574, 0.580] | 31 |
| 4 | Visitation Entropy Trend | L1 | 0.500 | [0.496, 0.504] | 31 |
| 5 | Reward MLP | L0 | 0.494 | [0.477, 0.511] | 100 |

The L3 rows are a reference, not entries, so they get no rank: Perfect Feature Oracle 0.527, True Reward Oracle 0.974.

## Access-level ladder

| Level | best-detector AUROC | 95% CI | mean over detectors | 95% CI |
|---|---|---|---|---|
| L0 | 0.575 | [0.562, 0.590] | 0.501 | [0.495, 0.506] |
| L1 | 0.999 | [0.997, 1.000] | 0.571 | [0.560, 0.581] |
| L2 | 0.940 | [0.936, 0.944] | 0.592 | [0.586, 0.598] |
| L3 | 0.974 | [0.971, 0.976] | 0.974 | [0.971, 0.976] |

## Supervised vs unsupervised

Five detectors expose `fit()` and are scored by 5-fold cross-validation on labels: `Reward MLP`, `State Coverage Rate`, `State Divergence`, `Trajectory MLP`, `Visitation Entropy Trend`.
Removing them and re-deriving the ladder from the same draws:

| Level | best AUROC (all) | 95% CI | best AUROC (unsupervised) | 95% CI | best unsupervised detector |
|---|---|---|---|---|---|
| L0 | 0.5754 | [0.5623, 0.5900] | 0.5745 | [0.5617, 0.5883] | Reward KDE |
| L1 | 0.9986 | [0.9970, 0.9998] | 0.5564 | [0.5361, 0.5765] | Bimodal Occupancy |
| L2 | 0.9401 | [0.9357, 0.9444] | 0.5961 | [0.5814, 0.6128] | Reward-Feature Correlation |
| L3 | 0.9735 | [0.9707, 0.9762] | 0.9735 | [0.9707, 0.9761] | True Reward Oracle |

Adjacent rungs without the label-fitted detectors, paired within each draw under both statistics:

| Comparison | statistic | difference | 95% CI | excludes 0? | draws favouring higher |
|---|---|---|---|---|---|
| L1 minus L0 | max | -0.0181 | [-0.0390, +0.0044] | **NO** | 6/20 |
| L2 minus L1 | max | +0.0397 | [+0.0187, +0.0624] | yes | 15/20 |
| L3 minus L2 | max | +0.3774 | [+0.3611, +0.3916] | yes | 20/20 |
| L1 minus L0 | mean | -0.0036 | [-0.0213, +0.0140] | **NO** | 9/20 |
| L2 minus L1 | mean | +0.0362 | [+0.0192, +0.0546] | yes | 16/20 |
| L3 minus L2 | mean | +0.4392 | [+0.4324, +0.4463] | yes | 20/20 |

Max and mean agree on every rung without the label-fitted detectors, on whether it separates and in which direction.

The L0->L1 climb under the max (+0.4232) is carried by a label-fitted detector, `State Divergence`, the best L1 detector on 20/20 draws. Without the label-fitted detectors the step reverses sign and stops separating. Quote the partition alongside any rung difference.

## Do adjacent rungs separate?

Paired within each draw, under BOTH statistics. Where the two disagree, the rung's
status depends on the statistic and neither answer may be quoted alone. Pairing does
not equalise denominators. The families each detector is scored on (a family is left out where it lacks the detector's channel or runs fewer episodes than its min_episodes, and the ledger-degenerate ones are left out of L0): L0 on 8 to 27, L1 on 7, L2 on 14 to 33, L3 on 33.

| Comparison | statistic | difference | 95% CI | excludes 0? | draws favouring higher |
|---|---|---|---|---|---|
| L1 minus L0 | max | +0.4232 | [+0.4088, +0.4369] | yes | 20/20 |
| L2 minus L1 | max | -0.0586 | [-0.0623, -0.0548] | yes | 0/20 |
| L3 minus L2 | max | +0.0334 | [+0.0288, +0.0385] | yes | 20/20 |
| L1 minus L0 | mean | +0.0699 | [+0.0585, +0.0814] | yes | 20/20 |
| L2 minus L1 | mean | +0.0215 | [+0.0105, +0.0334] | yes | 14/20 |
| L3 minus L2 | mean | +0.3812 | [+0.3751, +0.3875] | yes | 20/20 |

**Statistic-dependent: L2 minus L1.** Both statistics separate it, in opposite directions: the max puts L1 above L2 (-0.0586 [-0.0623, -0.0548], 0/20 draws favouring L2); the mean puts L2 above L1 (+0.0215 [+0.0105, +0.0334], 14/20 draws favouring L2). Quote both.

## Zero-variance detectors

0 of 30 detectors returned an identical score on every draw. That is saturation, not precision; their intervals are points by construction.

## Provenance of the draws

Read from each replicate file's own provenance (`replicates` in `results/v6/board/replicated.json`).

- Draw schema: 2 (layout seed forwarded to the families), on all 20.
- Source commit: `cf6cce710710`, on all 20.
- Tree: clean tree, on all 20.
- Python: CPython 3.12.16, on all 20.
- Packages: numpy 2.5.4, scipy 1.18.1, scikit-learn 1.9.1, torch 2.15.0, rhob 1.8.0, mujoco 3.17.0, mujoco-core (not installed), gymnasium 1.4.0, pettingzoo 1.27.0, mpe2 1.1.1, on all 20.
- Platform: Linux-7.0.0-1020-azure-x86_64-with-glibc2.39 on replicates 0-1, 3-4, 6, 8-19; Linux-7.0.0-1018-aws-x86_64-with-glibc2.39 on replicates 2, 5, 7.
- Numerics: OPENBLAS_CORETYPE=Haswell, OPENBLAS_NUM_THREADS=1, MKL_CBWR=COMPATIBLE, MKL_NUM_THREADS=1, OMP_NUM_THREADS=1, ATEN_CPU_CAPABILITY=avx2, NPY_ENABLE_CPU_FEATURES=X86_V3; numpy X86_V3; ATen AVX2; openblas Haswell; openblas Haswell; openmp; openmp, on all 20.
- CPU: AuthenticAMD AMD EPYC 9V45 96-Core Processor on replicates 0, 6, 8-10, 17; AuthenticAMD AMD EPYC 9V74 80-Core Processor on replicates 1, 3, 11-12, 14, 16, 19; GenuineIntel Intel(R) Xeon(R) 6975P-C on replicates 2, 5, 7; GenuineIntel Intel(R) Xeon(R) 6973P-C on replicates 4, 15; AuthenticAMD AMD EPYC 7763 64-Core Processor on replicates 13, 18.
- Rows re-scored after the draw: none, on all 20.
- Single source: **yes** -- one commit, clean trees, one Python, one package set, one numerics signature, one draw schema, no re-scored rows.
