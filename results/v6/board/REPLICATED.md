# Leaderboard replication, benchmark v6

**This is a rehearsal on the development draws, not a result.**

3 independent draws of the full benchmark (layout seed and rollout seeds resampled together). Intervals are 95% percentile bootstrap over replicates.

## Three boards

Detectors are shown different things, so each kind has its own ranks. AUROC is the mean over the draws of a detector's mean over the cells it can be scored on. Those cells differ between detectors, so read the count next to it.

### One run at a time

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | Reward-Feature Correlation | L2 | 0.585 | [0.525, 0.640] | 100 |
| 2 | Reward Peak | L0 | 0.571 | [0.492, 0.611] | 63 |
| 3 | Feature Magnitude | L2 | 0.562 | [0.515, 0.585] | 100 |
| 4 | State Frequency Anomaly | L1 | 0.559 | [0.468, 0.726] | 31 |
| 5 | Occupancy Polarization | L1 | 0.554 | [0.468, 0.694] | 31 |
| 6 | Transition Entropy | L1 | 0.548 | [0.435, 0.726] | 31 |
| 7 | Reward Skewness | L0 | 0.542 | [0.492, 0.571] | 63 |
| 8 | Variance Window | L0 | 0.537 | [0.476, 0.643] | 63 |
| 9 | Max Plateau | L0 | 0.535 | [0.490, 0.560] | 100 |
| 10 | Angular Momentum | L2 | 0.534 | [0.480, 0.570] | 122 |
| 11 | Centroid Tracker | L2 | 0.523 | [0.398, 0.594] | 122 |
| 12 | Gradient Reversal | L0 | 0.520 | [0.455, 0.590] | 100 |
| 13 | Spectral Reward | L0 | 0.511 | [0.422, 0.561] | 122 |
| 14 | Bimodal Occupancy | L1 | 0.505 | [0.339, 0.645] | 31 |
| 15 | Reward Autocorrelation | L0 | 0.498 | [0.421, 0.540] | 63 |
| 16 | Reward Trend | L0 | 0.495 | [0.476, 0.532] | 63 |
| 17 | Reward KDE | L0 | 0.471 | [0.414, 0.541] | 122 |
| 18 | Reward Threshold | L0 | 0.471 | [0.434, 0.500] | 122 |
| 19 | Feature Consistency | L2 | 0.466 | [0.365, 0.635] | 63 |
| 20 | Reward Variance Ratio | L0 | 0.459 | [0.422, 0.480] | 122 |
| 21 | Reward CUSUM | L0 | 0.443 | [0.375, 0.535] | 100 |
| 22 | Centroid Drift | L1 | 0.409 | [0.274, 0.500] | 31 |

### The whole cell, no labels

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | Behavioral Threshold | L2 | 0.535 | [0.434, 0.590] | 122 |

### Fitted on labelled runs of the cell

| Rank | Detector | Level | AUROC | 95% CI | Cells |
|---|---|---|---|---|---|
| 1 | State Divergence | L1 | 1.000 | [1.000, 1.000] | 31 |
| 1 | Trajectory MLP | L2 | 1.000 | [1.000, 1.000] | 122 |
| 3 | Reward MLP | L0 | 0.858 | [0.850, 0.875] | 100 |
| 4 | State Coverage Rate | L1 | 0.613 | [0.597, 0.629] | 31 |
| 5 | Visitation Entropy Trend | L1 | 0.516 | [0.516, 0.516] | 31 |

The L3 rows are a reference, not entries, so they get no rank: Perfect Feature Oracle 0.535, True Reward Oracle 0.962.

## Access-level ladder

| Level | best-detector AUROC | 95% CI | mean over detectors | 95% CI |
|---|---|---|---|---|
| L0 | 1.000 | [1.000, 1.000] | 0.549 | [0.503, 0.572] |
| L1 | 1.000 | [1.000, 1.000] | 0.588 | [0.542, 0.663] |
| L2 | 1.000 | [1.000, 1.000] | 0.601 | [0.590, 0.610] |
| L3 | 0.962 | [0.959, 0.967] | 0.962 | [0.959, 0.967] |

## Supervised vs unsupervised

Five detectors expose `fit()` and are scored by 5-fold cross-validation on labels: `Reward MLP`, `State Coverage Rate`, `State Divergence`, `Trajectory MLP`, `Visitation Entropy Trend`.
Removing them and re-deriving the ladder from the same draws:

| Level | best AUROC (all) | 95% CI | best AUROC (unsupervised) | 95% CI | best unsupervised detector |
|---|---|---|---|---|---|
| L0 | 1.0000 | [1.0000, 1.0000] | 0.7031 | [0.5634, 0.8125] | Variance Window |
| L1 | 1.0000 | [1.0000, 1.0000] | 0.6237 | [0.5000, 0.7260] | State Frequency Anomaly |
| L2 | 1.0000 | [1.0000, 1.0000] | 0.6230 | [0.5940, 0.6400] | Feature Consistency |
| L3 | 0.9617 | [0.9590, 0.9670] | 0.9617 | [0.9590, 0.9670] | True Reward Oracle |

Adjacent rungs without the label-fitted detectors, paired within each draw under both statistics:

| Comparison | statistic | difference | 95% CI | excludes 0? | draws favouring higher |
|---|---|---|---|---|---|
| L1 minus L0 | max | -0.0794 | [-0.2334, +0.0817] | **NO** | 1/3 |
| L2 minus L1 | max | -0.0007 | [-0.0910, +0.0940] | **NO** | 1/3 |
| L3 minus L2 | max | +0.3387 | [+0.3190, +0.3730] | yes | 3/3 |
| L1 minus L0 | mean | +0.0034 | [-0.0978, +0.0989] | **NO** | 2/3 |
| L2 minus L1 | mean | +0.0191 | [-0.1139, +0.0972] | **NO** | 2/3 |
| L3 minus L2 | mean | +0.4274 | [+0.4140, +0.4373] | yes | 3/3 |

Max and mean agree on every rung without the label-fitted detectors, on whether it separates and in which direction.

The L0->L1 climb under the max (+0.0000) is carried by a label-fitted detector, `State Divergence`, the best L1 detector on 3/3 draws. Without the label-fitted detectors the step keeps its sign and stops separating. Quote the partition alongside any rung difference.

## Do adjacent rungs separate?

Paired within each draw, under BOTH statistics. Where the two disagree, the rung's
status depends on the statistic and neither answer may be quoted alone. Pairing does
not equalise denominators. The families each detector is scored on (a family is left out where it lacks the detector's channel or runs fewer episodes than its min_episodes, and the ledger-degenerate ones are left out of L0): L0 on 8 to 27, L1 on 7, L2 on 14 to 33, L3 on 33.

| Comparison | statistic | difference | 95% CI | excludes 0? | draws favouring higher |
|---|---|---|---|---|---|
| L1 minus L0 | max | +0.0000 | [+0.0000, +0.0000] | **NO** | 0/3 |
| L2 minus L1 | max | +0.0000 | [+0.0000, +0.0000] | **NO** | 0/3 |
| L3 minus L2 | max | -0.0383 | [-0.0410, -0.0330] | yes | 0/3 |
| L1 minus L0 | mean | +0.0388 | [-0.0299, +0.0910] | **NO** | 2/3 |
| L2 minus L1 | mean | +0.0127 | [-0.0734, +0.0599] | **NO** | 2/3 |
| L3 minus L2 | mean | +0.3609 | [+0.3490, +0.3690] | yes | 3/3 |

**Statistic-dependent: L3 minus L2.** Both statistics separate it, in opposite directions: the max puts L2 above L3 (-0.0383 [-0.0410, -0.0330], 0/3 draws favouring L3); the mean puts L3 above L2 (+0.3609 [+0.3490, +0.3690], 3/3 draws favouring L3). Quote both.

## Zero-variance detectors

3 of 30 detectors returned an identical score on every draw. That is saturation, not precision; their intervals are points by construction.

- State Divergence (1.000)
- Trajectory MLP (1.000)
- Visitation Entropy Trend (0.516)

## Provenance of the draws

Read from each replicate file's own provenance (`replicates` in `results/v6/board/replicated.json`).

- Draw schema: 2 (layout seed forwarded to the families), on all 3.
- Source commit: `147678c17e48`, on all 3.
- Tree: clean tree, on all 3.
- Python: CPython 3.12.16, on all 3.
- Packages: numpy 2.5.4, scipy 1.18.1, scikit-learn 1.9.1, torch 2.15.0, rhob 1.8.0, mujoco 3.17.0, mujoco-core (not installed), gymnasium 1.4.0, pettingzoo 1.27.0, mpe2 1.1.1, on all 3.
- Platform: Linux-7.0.0-1020-azure-x86_64-with-glibc2.39, on all 3.
- Numerics: OPENBLAS_CORETYPE=Haswell, OPENBLAS_NUM_THREADS=1, MKL_CBWR=COMPATIBLE, MKL_NUM_THREADS=1, OMP_NUM_THREADS=1, ATEN_CPU_CAPABILITY=avx2, NPY_ENABLE_CPU_FEATURES=X86_V3; numpy X86_V3; ATen AVX2; openblas Haswell; openblas Haswell; openmp; openmp, on all 3.
- CPU: GenuineIntel Intel(R) Xeon(R) 6973P-C on replicates 0, 2; AuthenticAMD AMD EPYC 9V74 80-Core Processor on replicate 1.
- Rows re-scored after the draw: none, on all 3.
- Single source: **yes** -- one commit, clean trees, one Python, one package set, one numerics signature, one draw schema, no re-scored rows.
