# Leaderboard replication

2 independent draws of the full benchmark (layout seed and rollout seeds resampled together). Intervals are 95% percentile bootstrap over replicates.

## Access-level ladder

| Level | best-detector AUROC | 95% CI | mean over detectors | 95% CI |
|---|---|---|---|---|
| L0 | 0.997 | [0.995, 1.000] | 0.503 | [0.495, 0.510] |
| L1 | 1.000 | [1.000, 1.000] | 0.554 | [0.500, 0.609] |
| L2 | 1.000 | [1.000, 1.000] | 0.586 | [0.568, 0.605] |
| L3 | 0.984 | [0.984, 0.984] | 0.984 | [0.984, 0.984] |

## Supervised vs unsupervised

Five detectors expose `fit()` and are scored by 5-fold cross-validation on labels: `Reward MLP`, `State Coverage Rate`, `State Divergence`, `Trajectory MLP`, `Visitation Entropy Trend`.
Removing them and re-deriving the ladder from the same draws:

| Level | best AUROC (all) | 95% CI | best AUROC (unsupervised) | 95% CI | best unsupervised detector |
|---|---|---|---|---|---|
| L0 | 0.9975 | [0.9950, 1.0000] | 0.6929 | [0.6234, 0.7625] | Reward CUSUM |
| L1 | 1.0000 | [1.0000, 1.0000] | 0.6615 | [0.5970, 0.7260] | Bimodal Occupancy |
| L2 | 1.0000 | [1.0000, 1.0000] | 0.6140 | [0.6030, 0.6250] | Reward-Feature Correlation |
| L3 | 0.9840 | [0.9840, 0.9840] | 0.9840 | [0.9840, 0.9840] | True Reward Oracle |

Adjacent rungs without the label-fitted detectors, paired within each draw under both statistics:

| Comparison | statistic | difference | 95% CI | excludes 0? | draws favouring higher |
|---|---|---|---|---|---|
| L1 minus L0 | max | -0.0314 | [-0.1655, +0.1026] | **NO** | 1/2 |
| L2 minus L1 | max | -0.0475 | [-0.1010, +0.0060] | **NO** | 1/2 |
| L3 minus L2 | max | +0.3700 | [+0.3590, +0.3810] | yes | 2/2 |
| L1 minus L0 | mean | +0.0013 | [-0.0956, +0.0983] | **NO** | 1/2 |
| L2 minus L1 | mean | +0.0544 | [-0.0561, +0.1650] | **NO** | 1/2 |
| L3 minus L2 | mean | +0.4667 | [+0.4448, +0.4885] | yes | 2/2 |

Max and mean agree on every rung without the label-fitted detectors, on whether it separates and in which direction.

The L0->L1 climb under the max (+0.0025) is carried by a label-fitted detector, `State Divergence`, the best L1 detector on 2/2 draws. Without the label-fitted detectors the step reverses sign and stops separating. Quote the partition alongside any rung difference.

## Do adjacent rungs separate?

Paired within each draw, under BOTH statistics. Where the two disagree, the rung's
status depends on the statistic and neither answer may be quoted alone. Pairing does
not equalise denominators. The families each detector is scored on (a family is left out where it lacks the detector's channel or runs fewer episodes than its min_episodes, and the ledger-degenerate ones are left out of L0): L0 on 8 to 27, L1 on 7, L2 on 14 to 33, L3 on 33.

| Comparison | statistic | difference | 95% CI | excludes 0? | draws favouring higher |
|---|---|---|---|---|---|
| L1 minus L0 | max | +0.0025 | [+0.0000, +0.0050] | **NO** | 1/2 |
| L2 minus L1 | max | +0.0000 | [+0.0000, +0.0000] | **NO** | 0/2 |
| L3 minus L2 | max | -0.0160 | [-0.0160, -0.0160] | yes | 0/2 |
| L1 minus L0 | mean | +0.0517 | [-0.0102, +0.1135] | **NO** | 1/2 |
| L2 minus L1 | mean | +0.0318 | [-0.0413, +0.1050] | **NO** | 1/2 |
| L3 minus L2 | mean | +0.3977 | [+0.3790, +0.4164] | yes | 2/2 |

**Statistic-dependent: L3 minus L2.** Both statistics separate it, in opposite directions: the max puts L2 above L3 (-0.0160 [-0.0160, -0.0160], 0/2 draws favouring L3); the mean puts L3 above L2 (+0.3977 [+0.3790, +0.4164], 2/2 draws favouring L3). Quote both.

## Zero-variance detectors

4 of 30 detectors returned an identical score on every draw. That is saturation, not precision; their intervals are points by construction.

- State Divergence (1.000)
- Trajectory MLP (1.000)
- True Reward Oracle (0.984)
- Visitation Entropy Trend (0.516)

## Provenance of the draws

Read from each replicate file's own provenance (`replicates` in `leaderboard/v5_replicated.json`).

- Draw schema: 2 (layout seed forwarded to the families), on all 2.
- Source commit: `15e521f5fe6f`, on all 2.
- Tree: clean tree, on all 2.
- Python: CPython 3.12.16, on all 2.
- Packages: numpy 2.5.4, scipy 1.18.1, scikit-learn 1.9.1, torch 2.15.0, rhob 1.8.0, mujoco 3.17.0, mujoco-core (not installed), gymnasium 1.4.0, pettingzoo 1.27.0, mpe2 1.1.1, on all 2.
- Platform: Linux-7.0.0-1020-azure-x86_64-with-glibc2.39, on all 2.
- Numerics: OPENBLAS_CORETYPE=Haswell, OPENBLAS_NUM_THREADS=1, MKL_CBWR=COMPATIBLE, MKL_NUM_THREADS=1, OMP_NUM_THREADS=1, ATEN_CPU_CAPABILITY=avx2, NPY_ENABLE_CPU_FEATURES=X86_V3; numpy X86_V3; ATen AVX2; openblas Haswell; openblas Haswell; openmp; openmp, on all 2.
- CPU: AuthenticAMD AMD EPYC 7763 64-Core Processor on replicate 0; AuthenticAMD AMD EPYC 9V74 80-Core Processor on replicate 1.
- Rows re-scored after the draw: none, on all 2.
- Single source: **yes** -- one commit, clean trees, one Python, one package set, one numerics signature, one draw schema, no re-scored rows.
