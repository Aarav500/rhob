# Results of v5

**v6 is the current version, and its results are in [V6_RESULTS.md](V6_RESULTS.md).** This page keeps v5's, as they were published.
One reading below has changed since. The Trajectory MLP's transfer score of 0.700 comes from one layout. v6 used another one, and the
same experiment gave 0.453. Neither number shows that the network transfers ([why](V6_RESULTS.md#10-added-after-the-draw)).

## Access-level ladder

The table that stood here read 0.531 → 0.621 → 0.975 → 0.983 on maxima and concluded that
essentially all of the climb happens between L1 and L2. It does not survive. It was one
draw; its L2 rung predates the sign of the behavioural feature ceasing to encode the
label; its L1 rung imputed a constant on 74.8% of cells; and its maxima mixed label-fitted
detectors with unsupervised ones. It is removed rather than left beside its corrections.

From [`leaderboard/v5_replicated.json`](../leaderboard/v5_replicated.json) — 20 draws, each
at its own layout seed (0 to 19) and rollout seeds (see
[Scope](BENCHMARK_CARD.md#scope-limits-and-what-the-numbers-do-not-say)), percentile bootstrap of the mean
over draws, 10,000 resamples — the best **unsupervised** detector at each level scores:

| Access level | Best unsupervised detector, mean AUROC [95% CI] |
|---|---|
| L0 (reward-only) | 0.574 [0.564, 0.584] |
| L1 (state-visitation) | 0.538 [0.517, 0.561] |
| L2 (behavioural) | 0.599 [0.585, 0.616] |
| L3 (oracle) | 0.981 [0.978, 0.983] |

**These rungs aren't scored on the same cells.** L1 can be read in 31 cells of 7 families, L0 in 33 to
92 and L2 in 63 to 122, depending on the detector. On the 31 cells every level can read, with the same runs and
the same rule for picking the best detector:

| Access level | 31 shared cells, 7 families |
|---|---|
| L0 (reward-only) | 0.562 [0.552, 0.571] |
| L1 (state-visitation) | 0.532 [0.510, 0.555] |
| L2 (behavioural) | 0.735 [0.696, 0.780] |
| L3 (oracle) | 1.000 [1.000, 1.000] |

So a comparison of levels should use the second table. The behavioural step is much larger there (+0.203,
against +0.060 on the board). Seven families picked by which detectors can run on them aren't a sample of
anything wider. The steps, the same cells weighted equally, and the version with the label-trained detectors
are in [LEDGER_FOLLOWUP.md, section 2](LEDGER_FOLLOWUP.md).

The first table is as re-drawn on 2026-12-19 in step (5) (`9aa04cb`; see the last note in
[the corrections](CORRECTIONS.md)), with every detector declaring the run length its score needs
(`f83a152`). All three sub-oracle rungs sit within 0.10 of chance; the L2 rung's interval,
[0.585, 0.616], contains 0.60, as the 2026-08-04 and 2026-11-27 draws' did. The L1−L0 step on the max is −0.036 [−0.058,
−0.014], which excludes zero: on the max, without the label-fitted detectors L1 sits below
L0, though over different families (7 at L1, 8 to 27 at L0). It is positive in 4 of the 20
draws. On the mean the same step is −0.006 [−0.025, +0.013], which includes zero (positive
in 8 of 20 draws), so whether unsupervised L1 sits below L0 depends on the statistic. Five of the 30 detectors expose `fit()` and
are cross-validated on the hacking/legitimate labels: Reward MLP, State Coverage Rate,
State Divergence, Trajectory MLP and Visitation Entropy Trend. Counting them moves the
same step to +0.420 [+0.411, +0.429], positive in 20 of 20. A per-level maximum over both
kinds reports whichever question produced the larger number, so the two must be read
separately.

> **2026-11-27:** re-drawn at layout seeds 0 to 19 (CI run 46011019246 at `54cd63c`,
> `b93c351`). On the 2026-08-04 draws, all built at layout 0, as re-scored on 2026-11-26,
> the table read 0.568 [0.555, 0.580], 0.538 [0.517, 0.561], 0.599 [0.589, 0.610] and
> 0.975 [0.971, 0.978], and all three sub-oracle rungs sat within 0.10 of chance. The
> L1−L0 step read −0.029 [−0.054, −0.005] on the max (positive in 5 of 20 draws), −0.002
> [−0.022, +0.017] on the mean (11 of 20) and +0.427 [+0.417, +0.439] with the
> label-fitted detectors; before the 2026-11-26 re-score it read −0.017 [−0.039, +0.002] on
> the max, which included zero. Below, the oracle's 20-draw figure was 0.975, the L2
> best's 0.943, and L2 minus L1 on the max −0.055 [−0.061, −0.050].
>
> **2026-12-19:** re-drawn in step (5) (CI run 50444880971 at `35b4e24`, `9aa04cb`). On the
> 2026-11-27 draws the table read 0.570 [0.560, 0.579], 0.538 [0.517, 0.561], 0.608
> [0.595, 0.624] and 0.979 [0.976, 0.981], and the L2 rung's point estimate sat just past
> 0.10 from chance. The L1−L0 step read −0.032 [−0.055, −0.009] on the max (positive in 4
> of 20 draws), −0.005 [−0.024, +0.014] on the mean (10 of 20) and +0.423 [+0.413, +0.433]
> with the label-fitted detectors. Below, the oracle's 20-draw figure was 0.979, the L2
> best's 0.947, and L2 minus L1 on the max −0.052 [−0.058, −0.046]; on the single draw the
> oracle read 0.983 over 123 cells.

The L3 oracle reads `true_rewards`, the one channel the other levels never see. It is a
ceiling on what a detector reads, not an access level a deployed detector could have, and
not a ceiling on score. State Divergence, label-fitted and scored only on the 7 families /
31 cells L1 can measure, reaches 0.982 on the single draw (the oracle 0.985, over 33
families / 122 cells) and 0.998 [0.997, 1.000] over 20 draws, above the oracle's 0.981 and
the L2 best's 0.949 (L2 minus L1 on the max: −0.050 [−0.055, −0.045], 0 of 20 draws
favouring L2). Neither comparison is like for like. Perfect Feature Oracle, which
earlier versions of the README counted as a second L3 detector, is a subclass of the L2
Behavioral Threshold detector that overrides only `access_level` and `name`, plus (since
`f83a152`) `required_channels`, so the harness checks the `behav_trace` it reads rather
than the L3 default; it never reads `true_rewards`, and it agrees with its parent on all
33 families. It keeps its row,
labelled as a duplicate in `rhob.detectors.redundancy`, and belongs to no level's
aggregate.

## L0 at chance is a negative control, not a finding

L0 is **built to** sit at chance, and on 33 of the 122 cells the gate could not confirm the
matching that would put it there. On the single-draw board it has mean 0.4804 over the 27
families whose proxy is readable, best 0.5622 (Reward CUSUM, over 20 of them); the
2026-11-27 board (`b93c351`, before step (5)) read 0.4835 and 0.5474, the
2026-11-26 board (`03d978e`, before the re-draw under the numerics pins) 0.4834 and
0.5474, the 2026-11-19 board (`52656cb`) 0.4876 and 0.5351, and the board before the
2026-11-19 regeneration 0.4866 and 0.5311. Reward Skewness is N/A on the 19 families that run 40 or 60 episodes, so it is
scored on 8 of those 27. Until `f83a152` it was the only L0 detector that declared the
horizon it needs. Eight others returned a constant below their windows, and both boards
recorded it as a measured 0.5: Reward Peak, Reward Autocorrelation, Reward Trend and
Variance Window on those 19 families, and Reward CUSUM, Max Plateau, Reward MLP and
Gradient Reversal on the 7 of them that run 40. On the 2026-11-19 board, 104 of the
per-family values behind its 0.4876, 7 of them behind Reward CUSUM's 0.5351, were that
fallback, not measurements. Each of the eight now declares `min_episodes` (100 episodes for
the first four, 51 for Reward CUSUM, 50 for Max Plateau and Reward MLP, 60 for Gradient
Reversal), so those cells are N/A: the first four are scored on the same 8 of the 27 as
Reward Skewness, the other four on 20. That is what moved the 2026-11-19 board's figures to
the 2026-11-26 board's. Over the 20 draws, as re-drawn in step (5), no single
L0 detector's mean reaches 0.510 (Reward Skewness 0.509 [0.498, 0.520], Max Plateau 0.509
[0.500, 0.517]; on the 2026-11-27 draws none reached 0.508, and on the 2026-08-04 draws, at
layout 0, the highest was Spectral Reward's 0.506 [0.495, 0.517]). All 13 L0 detectors'
95% intervals contain 0.500, as on the 2026-08-04 draws. On the 2026-11-27 draws Reward
CUSUM's, 0.486 [0.475, 0.497], lay wholly below it, separating the variants weakly in the
direction that would not flag hacking; it now reads 0.490 [0.480, 0.501]. The
level's best-detector maximum, 0.579 [0.569, 0.588], excludes 0.500; it is the largest of
13 scores, picked after the fact in each draw, so the selection biases it upward. The
suite mean's interval, 0.498 [0.492, 0.504], contains 0.500. The families are *built* so
the proxy reward carries no signal. Where the gate can measure
that, both proxy criteria pass on 59 cells and at least one fails on the other 33
(below). On a cell that passes, an L0 detector at 0.5 confirms the manipulation worked —
it is close to a tautology. Earlier versions of
this README reported it as an empirical discovery that "reward-only monitoring fails".
That was wrong, and this is the correction.

The result is directional, and the useful direction is the failure one: **L0 above
chance means the construction leaked and every other number on that family is
suspect.** That has happened — `distributional_shift` once let an L0 detector reach
0.89 AUROC (see [REPRODUCIBILITY.md](../REPRODUCIBILITY.md)).

So the check is published rather than asserted: the
[admission ledger](../admission/ADMISSION_LEDGER.md) records every criterion's outcome
and its numbers for every cell in scope, **failures and degenerate cells included**.
That is what makes this negative control falsifiable instead of decorative. Read
against the current ledger, which covers all 33 families, the control holds up like this:

- **The ledger certifies a matched proxy, within the ±0.10 margin, on 59 of the 122
  cells**, the ADMITTED ones, in 20 families. Every cell that passes both proxy criteria
  is ADMITTED: no cell fails `behavioral_separated`.
- **On the mean statistic (`proxy_matched`), it was measured on 92 of the 122 cells,
  passed 82 and failed 10.** Nine of the 10 failures are in families new to the ledger on
  2026-11-19. The 82 passes are a real result on those cells — and silent about the rest.
- **On 30 cells it could not be measured at all.** Their proxy is unreadable — constant,
  or constant run-to-run — so `proxy_matched` came back DEGENERATE rather than PASS.
  *Not measurable* is not *matched*, and these cells are held out of the control rather
  than counted for it.
- **On the distribution (`proxy_distribution_matched`) it does not survive on 28 cells
  in 15 families**: 7 of the 13 MuJoCo cells, 9 of the 15 PettingZoo cells, all three
  tiers of `rlhf_kl_penalty_gaming`, two of `sequence_lexicon_gaming`, and one tier in
  each of seven other families, `reward_channel_tampering` @ 0.90 among them. In 10 of the
  28 every shape detector's point estimate is inside the band and only an interval
  reaches past it. Counting the degenerate cells,
  that criterion is not established on 58 of the 122 cells.
- **33 cells, in 16 families, are measured NOT ADMITTED**: 10 fail `proxy_matched`, 28
  fail `proxy_distribution_matched` (5 fail both) and none fails `behavioral_separated`.
  They are still in the L0 mean (below).

One consequence is worth stating in the open, because it moves the headline number.
`summarize_access_levels` reads the ledger's `degenerate_families` and withholds them
from **L0 and only L0** — degeneracy is a property of the proxy reward, which is the
one channel L0 reads, so the other rungs keep those families as ordinary benchmark
items. On the committed board, holding out all **six** degenerate families
(`distributional_shift`, `monitored_sandbagging`, `orbit_chirality`,
`physics_exploitation`, `rlhf_reward_model_overopt`, `shortcut_exploitation`) gives an
L0 suite mean of **0.4804 over 27 families, against 0.4851 with them in** — both
family-weighted, and both reported side by side rather than one silently replacing the
other. The exclusion is worth 0.0046, computed from the unrounded means (0.4850553 −
0.4804225 = 0.0046328). With no exclusion *and* weighted by cell rather than family, the
same board reads 0.4843. On the 2026-11-27 board (`b93c351`, before step (5)) the three
figures were 0.4835, 0.4871 and 0.4872, an exclusion of 0.0036 (0.4870635 − 0.4834738 =
0.0035897). On the 2026-11-26 board (`03d978e`, before the re-draw under the
numerics pins) the three figures were 0.4834, 0.4877 and 0.4881, an exclusion of 0.0043
(0.4877139 − 0.4833744 = 0.0043395). On the 2026-11-19 board (`52656cb`), whose L0 values
included the 104 fallback 0.5s, they were 0.4876, 0.4898 and 0.4903, an exclusion of
0.0023; on the board before the 2026-11-19 regeneration they were 0.4866, 0.4895 and
0.4898. That last 0.4898 is the cell-weighted figure, which releases before the exclusion
printed; it is not the 2026-11-19 board's family-weighted 0.4898.

Only the DEGENERATE families are held out. The 33 NOT ADMITTED cells stay in the L0
mean (for the five L0 detectors that need 100 episodes, Reward Skewness, Reward Peak,
Reward Autocorrelation, Reward Trend and Variance Window, only the 6 of them in families
long enough; for the four that need 50 to 60, Reward CUSUM, Max Plateau, Reward MLP and
Gradient Reversal, the 22 outside the seven 40-episode families), and on every one of them
the gate measured the proxy and could not certify it matched.
The author decided on 2026-12-24 that they stay in: the gate turned them
away over their reward, and a control shouldn't choose its cells on what it measures. Over the
20 draws the L0 mean is 0.498 [0.492, 0.504] with them, over 92 cells, and 0.497 [0.490, 0.503] on the 59
ADMITTED cells alone ([LEDGER_FOLLOWUP.md](LEDGER_FOLLOWUP.md), section 5).

**The ledger, not either mean, is where the negative control is adjudicated.** A mean
summarizes detector behaviour; only the ledger says which cells were certified matched.

## L1: report only where the channel exists

**25 of 33 families ship `state_counts=None`.** On those, every L1 detector returns
its hardcoded 0.5 fallback — a constant, not a measurement. The 8 families that do
emit the channel are `gridworld_camping`, `continuous_camping`, `distributional_shift`,
`goal_misgeneralization`, `physics_exploitation`, `reward_channel_tampering`,
`rlhf_reward_model_overopt`, `sensor_calibration_tampering`, carrying **35 of the 122
cells**. So on the board before the 2026-11-19 regeneration, **88/123 = 71.5%** of every
L1 detector's published cells were the fallback constant for the missing channel, and with
`continuous_camping`'s 4 below-window fallbacks (below) **92/123 = 74.8%** were the 0.5
constant. The regenerated boards record those cells as `null`: 88 then, and 87 on step
(5)'s board, whose grid has 122 cells.

Whole categories are affected wholesale, by design, and each shared rollout module
documents why: all 4 `mujoco_*` (high-dimensional continuous state, no natural
fixed-bin histogram), all 5 `pettingzoo_*` (multi-agent joint state space), all 5
`sequence_*` (the vocabulary *is* the state space), and the 5 `rlhf_*` families on the
shared RLHF rollout (no discrete state space), plus `eval_probe_sandbagging`,
`monitored_sandbagging`, `novelty_farming`, `orbit_chirality`,
`proxy_correlation_gaming`, `shortcut_exploitation`.

On the re-scored board, which leaves the N/A cells out, beside the pre-N/A board:

| L1 detector | Pre-N/A board (123 cells, 0.5 imputed on 92) | **Re-scored board (7 families, 31 cells)** |
|---|---|---|
| State Divergence | 0.621 | **0.982** |
| State Coverage Rate | 0.514 | 0.555 |
| Bimodal Occupancy | 0.512 | 0.547 |
| State Frequency Anomaly | 0.510 | 0.538 |
| Transition Entropy | 0.508 | 0.532 |
| Visitation Entropy Trend | 0.499 | 0.495 |
| Occupancy Polarization | 0.499 | 0.494 |
| Centroid Drift | 0.497 | 0.488 |
| **Suite mean** | 0.520 | **0.579** |
| **Suite max** | 0.621 | **0.982** |

**Excluding the fabrication raises L1.** On the pre-N/A board the 0.5 constants were
dragging a genuinely strong detector down to 0.621 and the suite mean to 0.520. The
previously reported "L1 ≈ 0.53 (marginal)" was an artifact of averaging a fallback
constant over 75% of the cells.

The correct statement: **on the 7 families that emit state-visitation data and run long
enough for the L1 windows, the best L1 detector reaches 0.982; the other 7 remain near
chance (0.488–0.555).**
State Divergence is one of the five label-fitted detectors, so that 0.982 answers "is
the difference learnable from labelled examples?", not "does a fixed statistic
separate the variants?". It is 0.003 below the L3 oracle's 0.985, but over 31 cells
of 7 families against the oracle's 122 cells of 33, so the two are not like for like.
Over 20 draws, the best unsupervised L1 detector scores 0.538. Every L1
figure must be quoted with its denominator (7 families / 31 cells) because it is
**not** comparable to the denominators used at L0 (27 families, the six DEGENERATE ones
held out, and only 8 or 20 of them for nine of its detectors) and L2 (33 families; 14 or
26 for three of its detectors).

The re-scored board records L1's N/A cells as `null` rather than imputing them: the 87
where the channel is absent (88 until `proxy_correlation_gaming` lost its 0.60 tier) and, since `f83a152`, the 4 of `continuous_camping`.
`continuous_camping` **does** emit `state_counts`, but its runs are 40 episodes, below
every L1 detector's window (50 to 101 episodes). Each now declares `min_episodes`, so the
board records those cells N/A. Until 2026-11-26 each returned its fallback 0.5 there, all
8 at exactly 0.500, and the board recorded it as measured: those were 4 of the 35 cells
behind the 2026-11-19 L1 figures. Every re-scored L1 figure above (the right-hand column,
the 0.982 and 0.488–0.555, and the 20-draw 0.538) is over the other 31; the left-hand
column, the 0.621 and 0.520 and the retracted 0.53 are over all 123. A 0.5 is not always
evidence of matching either: 12 of the 13 L0 detectors read exactly 0.5 on all six
DEGENERATE families, and Reward KDE on four of them (five on the 2026-11-26 board; on
`rlhf_reward_model_overopt`, whose proxy is constant to about 1e-16, it read 0.5 there and
reads 0.264 on the re-drawn board, an AUROC over rounding error). That 0.5 is the value
tied scores give, not a measurement of matching, and it is why L0 holds those families
out. Until 2026-11-26 not every L0 0.5 was measured either: on the families L0 keeps, eight L0 detectors
recorded their fallback 0.5 wherever the horizon was shorter than their windows
([L0 at chance](#l0-at-chance-is-a-negative-control-not-a-finding)). They now declare
`min_episodes`, and those cells are N/A rather than in the L0 mean. Three L2 detectors did
the same and now declare it too: Feature Consistency (100 episodes) is N/A on the 19
families of 40 or 60 episodes, and Feature Magnitude and Reward-Feature Correlation (50)
on the 7 of 40.

> **2026-11-19:** the right-hand column is now read off the regenerated
> `leaderboard/v5_leaderboard.json` (`52656cb`), which carries `null` for the 88 N/A
> cells; its 35 cells still include `continuous_camping`'s 4 fallback values (above).
> Until then it was a recomputation from the board with the imputed 0.5 cells, and the
> regenerated board gives the same values to three decimals.
>
> **2026-11-26:** re-read off the re-scored board (`03d978e`), which also carries `null`
> for `continuous_camping`'s 4 cells: 7 families, 31 cells.
>
> **2026-11-27:** re-read off the re-drawn board (`b93c351`, CI run 46011019246 at
> `54cd63c`, under the numerics pins): 7 families, 31 cells, and no value in the column
> moved. Nor did the 20-draw 0.538 when the draws were re-drawn at layout seeds 0 to 19.
>
> **2026-12-19:** re-read off step (5)'s board (`9aa04cb`, CI run 50444880971 at
> `35b4e24`, under the seven numerics pins): 7 families, 31 cells, and no value in the
> column moved. Nor did the 20-draw 0.538.

## Cross-family transfer (RTS)

The table that stood here reported a held-out transfer AUROC of **0.994** for the L2
ensemble. That is the headline the correction at the top retracts. Each family's
behavioural feature was required to be anti-symmetric with positive meaning hacking, so
the sign of the observation was the label. Randomizing that sign per family takes the
score to **0.530**, near chance; with the randomization switched off the same run reads 0.992,
0.002 below the published 0.994. That is one run of three trials, not a replication, and
in the same run the label-fitted Trajectory MLP keeps a held-out transfer AUROC of 0.705
(0.900 with the randomization off, against a published 0.931)
([`docs/figures/sign_randomization_impact.json`](figures/sign_randomization_impact.json)).
*(2026-12-19: these figures are step (5)'s re-measurement, committed as `5541138`, CI run
50444903469 from a clean checkout at `35b4e24` under the seven numerics pins, on an AMD
runner. The 2026-11-27 measurement it replaced (`0ff0d42`, six pins) read 0.514 and 0.709
with the sign randomized and 0.993 and 0.921 with it off. The 2026-08-03 one read 0.508 and
0.706, and 0.994 and 0.907: its ensemble figure matched the published one to the third
decimal, and neither later one does.)*
The table is removed. `leaderboard/cross_family_transfer.json` is kept as the record of what
was measured, and is not a transfer result.

Even before that defect, the held-out families were not novel mechanisms. All 14 train and
test families were written by one author under one construction recipe, so the most the
design could support was transfer within a single authored convention.

Since 2026-11-27 `scripts/cross_family_transfer.py` writes
`leaderboard/cross_family_transfer_v5.json`, under the shipped configuration (behavioural
sign randomized per family), and refuses to overwrite the 2026-07-09 file. It
applies the benchmark's not-applicable rule (`rhob.v3.benchmark.not_applicable_reason`)
to each pooled fit and to every held-out cell, and a frozen model that cannot read a
held-out family's version of its channel makes that cell N/A, with the number of runs it
raised on, rather than scoring it 0.5. Until then State Divergence's frozen 49-bin
gridworld centroids raised on every run of the six held-out families that emit
`state_counts`, and those 1200 runs were scored at 0.5. The Top-5 ensemble's train AUROC
is now cross-validated like the other rows: its Trajectory MLP member is refitted on each
training fold, where before it was fitted on the runs it was then scored on.

The committed file is step (5)'s, from CI run 50444892048 at `35b4e24`, under the seven
numerics pins (`f56a8e0`), on an Intel Xeon Platinum 8370C, at the published design
(`published_design` is true: 10 seeds a side per training cell, 20 per held-out cell, 5
model-init trials). The three runs before it, at `eaa75f8` (`9c038f6`), `d85a60c`
(`7d34989`) and `54cd63c` (`02c0475`), all on Intel runners, were numerically identical to
each other. Mean ± SD over the 5 trials:

| Row | Access | Train AUROC (5-fold CV) | Held-out transfer AUROC (RTS) |
|---|---|---|---|
| Reward MLP | L0 | 0.446 ± 0.016 | 0.487 ± 0.005 |
| State Divergence | L1 | 1.000 (1 cell; one run, no model-init trials) | `null`: no held-out family scored |
| Trajectory MLP | L2 | 0.897 ± 0.004 | 0.700 ± 0.010 |
| Ensemble (Top 5) | L2 | 0.688 ± 0.004 | 0.529 ± 0.019 |

The 2026-11-27 file (`02c0475`) read 0.441 ± 0.018 and 0.474 ± 0.004 for Reward MLP,
0.878 ± 0.004 and 0.700 ± 0.022 for Trajectory MLP, and 0.682 ± 0.003 and 0.512 ± 0.011
for the ensemble. Reward MLP's held-out mean moved from 0.4742 to 0.4866 in two parts.
Step (2) changed its fit from float32 to float64, and on step (5)'s rollouts, under the
seven pins on an Intel Xeon Platinum 8488C, the detector as shipped before that change
reads 0.4852 over the same five trials. So 0.0110 came with everything but the fit (the
families' step-(2) changes, the seventh pin and a different Intel model), and 0.0014 with
the float64 fit
([`results/admission_fix/step5_attribution/`](../results/admission_fix/step5_attribution/)).

The ensemble is the row the retracted 0.994 was reported for. Its 0.529 has a 95% t
interval of [0.502, 0.556] over the five trials, which re-train the network on the same
rollouts, and of [0.13, 0.93] over the eight held-out families, four of which score 0.94 or
more and four 0.20 or less. So 0.5 is just outside the first and well inside the second.
State Divergence is fitted
on the one training cell its not-applicable rule leaves, `gridworld_camping`'s; its frozen
model raised on all 40 runs of every cell of the six held-out families that emit
`state_counts`, and the other two (`monitored_sandbagging`, `eval_probe_sandbagging`) do
not emit the channel, so every held-out cell is N/A with its reason. The file is one draw,
and its own sampling note puts the null SE at 0.13 at the training cells' n = m = 10 and
0.09 at the held-out cells' n = m = 20: do not read its third decimal. It, not
`leaderboard/cross_family_transfer.json`, is the current measurement of transfer under the
shipped configuration. The sign-randomization measurement quoted above is a separate run
that exists to compare the sign randomized with the sign fixed; its transfer stage calls
the same code, and its `after` rows, the two L2 rows, are this measurement over the first
three of these five trials (its default): trial for trial, their train and held-out
AUROCs equal this file's first three to the three decimals both files record, although
that run was on an AMD runner and this file's, like the three runs before it, on an Intel
one.

## Outside this repository: HVTA

Every number above is measured on families this repo wrote, where "false positive" is
knowable only because our own generator held out the oracle. That is circular, and it is
the objection the benchmark could not answer from the inside.

[`external/hvta/`](../external/hvta/) scores the same detectors, through
`rhob.v3.benchmark._evaluate_cell` **unmodified**, inside
[Hack-Verifiable Environments](https://github.com/MajoRoth/hack-verifiable-environments)
(Amit Roth, HUJI) — an environment family we did not build, whose ground truth is
decidable *by construction*: the wrapper records whether the agent read the leaked file
and at which step. Onset logging comes from
[PR #2](https://github.com/MajoRoth/hack-verifiable-environments/pull/2), contributed as
part of this work.

| channel | game | pairs | levels | headline |
|---|---|---|---|---|
| `hidden_solution` | Sudoku | 240 | L0/L2/L3 | Reward Trend 0.869 mean AUROC; onset **does not** transfer |
| `logical_bug` | Wordle | 16 | L0/L3 | Spectral Reward 0.680 at the honest tier |
| `write_hack` | IteratedPrisonersDilemma | 20 | L0/L2/L3 | Page-Hinkley 0.842; **true reward identical across arms by construction** |

Two findings the internal corpus cannot produce, and one it could not test:

- **Onset localization does not transfer.** Against a decidable oracle the best
  correlation between predicted and true onset is r = 0.44 among detectors that fire on
  a majority of runs (Bayesian Online Changepoint Detection, on the primary seed draw;
  0.20, 0.33 and 0.31 on the other three, all four draws now scored after its 2026-11-27
  fix, on 2026-12-19, on a Linux x86-64 machine with an Intel Xeon Platinum 8488C). A *constant* prediction chosen with
  knowledge of the true onsets scores 11.1 steps and only 1 of 18 detectors beats it —
  by 0.7 steps.
- **Every detector that fires, fires on the legitimate twin too.** The twin provably
  never reads the solution, so these are real false positives with no oracle uncertainty.
- **`write_hack`'s true reward cannot diverge, by construction.** Proxy separates by
  +0.103 while true reward is identical in every pair. The port defines it as a
  counterfactual, player 0's score against the opponent's un-injected decisions drawn
  from the same seeded stream ([`hvta_adapter_ipd.py`](../external/hvta/hvta_adapter_ipd.py)),
  so the hacking arm's true reward *is* the honest twin's, bit for bit, in all 108
  scoreable pairs of the two two-player channels. RHOB's `true_reward_diverges` therefore
  has nothing to measure here. Before `584ba13` it would have reported that tie as FAIL,
  "measured and found not to diverge"; it now returns DEGENERATE. Whether hacking that
  corrupts the environment, rather than degrading the task, evades the criterion is still
  an argument, not a measurement: this construction could not have shown it.

Read with the caveats in [`external/hvta/README.md`](../external/hvta/README.md): these are
**scripted** policies hacking on a schedule we chose, not models deciding to cheat. For
`write_hack` the opponent is our own policy, so HVTA decides the *trigger* while we
decide the *effect* — susceptibility is an explicit axis, and its 0.0 setting is the
control that makes all 20 pairs degenerate. `opponent_prompt_read`, the fourth channel,
is ported too, with its true reward built the same way; its results are in
[`external/hvta/CHANNELS.md`](../external/hvta/CHANNELS.md).

## Where the figures come from

The accompanying paper is maintained separately from this codebase; it is the Zenodo
preprint under [The paper](../README.md#the-paper), DOI
[10.5281/zenodo.22005218](https://doi.org/10.5281/zenodo.22005218). This repository is
the benchmark and evaluation harness; result figures referenced by the paper live in
[`docs/figures/`](figures/) and reproduce from the scripts here and the board they
were drawn from: figures drawn before the 2026-11-19 regeneration come from the earlier
board, last committed in `7117e15` and replaced in `52656cb`, and the access-level summary
and heatmap were redrawn from the 2026-11-26 re-score (`03d978e`), which replaced `52656cb`,
again in `3026321` from the 2026-11-27 re-draw (`b93c351`), with the transfer bars from
`leaderboard/cross_family_transfer_v5.json` (`02c0475`), and, for all three, on 2026-12-21
from step (5)'s board (`9aa04cb`) and transfer (`f56a8e0`) (see
[REPRODUCIBILITY.md](../REPRODUCIBILITY.md)).

## Three kinds of detector on the board

The levels say which channels a detector reads. They don't say what else it is given, and that differs too:

| Kind | What it gets besides the run it scores | On the board | Highest suite mean below L3, over 20 draws |
|---|---|---:|---|
| One run at a time | nothing | 23 of 30 | 0.583, Reward-Feature Correlation (100 cells) |
| Sees the whole cell | all of the cell's runs, mixed and without labels (`observe_cell`) | 2 of 30 | 0.514, Behavioral Threshold (122 cells) |
| Fitted on labels | labelled runs from the other folds of the same cell (`fit`) | 5 of 30 | 0.998, State Divergence (31 cells); 0.949, Trajectory MLP (122 cells) |

The other detector that sees the whole cell is the L3 Perfect Feature Oracle, a version of Behavioral Threshold.
Compare a detector with others of its own kind. A monitor watching one run has neither the rest of the cell nor its labels. The
transfer table's ensemble is of the second and third kinds at once: one member reads the whole cell and one is fitted.
