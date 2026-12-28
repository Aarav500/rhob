# RHOB roadmap

*(2026-12-27: benchmark v6 is drawn, and [its results](docs/V6_RESULTS.md) are the current ones. The figures below are v5's or older. The
Trajectory MLP's transfer score of 0.700 didn't hold at v6's layout, where it's 0.453, so it isn't evidence of transfer.)*

## What changed

This file used to aim RHOB at becoming "the shared, default benchmark for reward-hacking
detection — the way ImageNet became the default benchmark for image classification", with
the RHOB Transfer Score (RTS) as its headline number and a twice-yearly "RHOB Challenge" to
give the field a reason to keep coming back. That plan was withdrawn on 2026-09-02
(`838a8d7`), and its reasons were restated more exactly on 2026-10-31. The audit behind
those reasons became the paper this repository is now the case study for.

- **The headline RTS did not measure transfer.** The top-5 ensemble's 0.994 on held-out
  families fell to 0.508, chance, once each family's behavioural feature stopped carrying
  the label in its sign. That is one run of three trials, and in it the label-fitted
  Trajectory MLP kept 0.706 ([docs/figures/sign_randomization_impact.json](docs/figures/sign_randomization_impact.json)),
  so what survives is a label-fitted detector's transfer, not the headline. Measured again
  in step (5) on 2026-12-19 under the not-applicable rule (CI run 50444892048, `f56a8e0`),
  over five trials in the shipped configuration, the ensemble transfers at 0.529 and
  Trajectory MLP at 0.700
  ([leaderboard/cross_family_transfer_v5.json](leaderboard/cross_family_transfer_v5.json));
  on 2026-11-27 they read 0.512 and 0.700.
  Even before that, the held-out families were written by one author under one
  construction recipe, so the most RTS could show was transfer within a single authored
  convention. *(2026-11-27: 0.508 and 0.706 are the 2026-08-03 measurement, `b77d50d`.
  The linked file then held its re-run on CI under the not-applicable rule, over the same
  three trials (run 46011028034 at `54cd63c`, `0ff0d42`), which read 0.514 and 0.709;
  with the sign not randomized the ensemble read 0.993 there, against the published
  0.994, so the pre-randomization figure no longer reproduces to the digit.)*
  *(2026-12-19: the linked file now holds step (5)'s run (run 50444903469 at `35b4e24`,
  `5541138`), which reads 0.530 and 0.705, and 0.992 with the sign not randomized.)*
- **RHOB cannot be the default measure of detection.** In 27 of its 33 families the hack
  itself is authored, and in all 33 so is the flaw it exploits. A benchmark built that way
  can say what a signal contains. It cannot say how well a detector catches hacking an
  optimizer found, which is the question the ImageNet framing promised to answer.
- **The onset column the acronym refers to could not fail.** Every one of the 50 cells in
  the 2026-08-03 admission ledger had `onset_std` exactly 0.0, because those onsets are
  authored, so a constant prediction equal to the label scored a perfect error of 0.000. Two
  things follow. `584ba13` removed the internal onset column from the leaderboard: `CellResult` no
  longer carries it, and it is still computed only for `external/hvta`, where the label was
  not written by us. And `rhob.audit` coded `onset_localizable` as degenerate (`e9a1ace`).
  The full ledger still has 0.0 in 117 of its 122 cells at step (5) (118 of 123 on
  2026-11-19). In the other 5, the
  tiers of `continuous_camping` and `gridworld_camping`, it is nonzero, and
  `onset_localizable` passes there too. Measured over the whole shipped design, which the
  ledger now covers, the statistic takes six values, so the self-coding no longer codes the
  criterion degenerate (see Milestones).

The withdrawn text is in git history rather than here: last at `06df9f3` on the branch
that carried this rewrite, and at `9352529`, the last version both lines of history share,
on main's. A plan whose headline metric is retracted should not sit
beside one that is current.

## The goal now

What the repository is: a 33-family matched-pair benchmark with an admission gate, a
20-draw replicated leaderboard, and the audit record of the checks in it that could not
have failed. The benchmark is the evidence. The paper is the claim.

What it is for: making the failure class findable in other people's benchmarks. The
contribution is the class — checks that cannot return a negative verdict under the design
that ships — and the diagnostics that find it. RHOB is the case study, and the main evidence
that the diagnostics find real defects. The paper counts seven instances in it, two of
them in checks written to repair an earlier one. Two more were found in the released artifact
after the paper (`584ba13`): Reward Skewness returned a constant 0.5 below its 100-episode
horizon, on 19 families, which padded the L0 negative control, and `true_reward_diverges`
reported FAIL on arms tied by arithmetic, with no tie guard; it now returns DEGENERATE.
Eight other L0 detectors returned a constant below their own windows, which padded the
same control, as did every L1 detector on `continuous_camping` and three L2 detectors on
the short-horizon families. That was found on 2026-11-19 and fixed on 2026-11-26
(`f83a152`): each now declares `min_episodes`, and both boards were re-scored with those
cells N/A (Milestones). An external baseline that is not on the board had a constant
score too: Bayesian Online Changepoint Detection scored `max_t P(r_t = 0)`, which a
constant hazard pins to the hazard, so every HVTA run scored 0.004 and its onset rule
could never fire. It now scores `1 - P(no changepoint over the run)`, and HVTA's primary
draw was re-scored with it (`827aec9`, `f192797`), and its three replicate draws in step (5)
(`7014b05`). Whether either is a further instance
in the paper's count is the author's decision. Whether BOCPD should score the log-odds of
a changepoint instead, which keeps runs ordered where the probability rounds to 1.0 in
float64 (no committed HVTA run comes within 10 nats of that), is open, also the author's
decision.

## Retired

- The RHOB Transfer Score as a headline metric, and any leaderboard ranked on it.
- The challenge cadence and the workshop shared task built around it.
  [docs/WORKSHOP_PITCH.md](docs/WORKSHOP_PITCH.md) is kept as a withdrawn record.
- The internal onset column, for the reason above.
- The v3.2 tables in `leaderboard/` (`leaderboard.json`, the standings in its `README.md`,
  `by_mechanism.md`, `by_difficulty.md`) and the two scripts that wrote them,
  `scripts/populate_leaderboard_v32.py` and `scripts/populate_v3_leaderboard.py`
  (`827aec9`). Nothing read them, they predated the 2026-08-03 audit and the
  not-applicable rule, and every detector they ranked except
  `Ensemble(BehavioralThreshold x2)` is on both v5 boards. They remain in the history
  ([leaderboard/README.md](leaderboard/README.md) gives the commands).
  `python -m rhob submit` now records self-reported submissions in `leaderboard/community/`.
- Any claim that RHOB detects reward hacking. The replicated result is that the three
  sub-oracle rungs sit near chance for unsupervised detectors, L2's the furthest at 0.099
  above it: max AUROC L0 0.574 [0.564, 0.584], L1 0.538 [0.517, 0.561] and L2 0.599
  [0.585, 0.616], against 0.981 [0.978, 0.983] for the L3 oracle, over the 20 step-(5)
  draws at their own layouts ([leaderboard/v5_replicated.json](leaderboard/v5_replicated.json)).
  *(2026-11-27: this item said "within 0.10 of chance" of the 2026-08-04 draws, all built
  at layout 0, where the four were 0.568, 0.538, 0.599 and 0.975.)* *(2026-12-19: on the
  2026-11-27 re-draw they were 0.570, 0.538, 0.608 and 0.979, L2 0.108 above chance.)*
- The old v1.5, v1.6 and v2.0 milestones — RTS for every detector, a multi-agent
  extension, 25 or more families. Each would enlarge a benchmark whose central construction
  is now the thing in question.

## Milestones

- **`cannotfail` 0.1 — done (2026-10-31); its PyPI release prepared, not published
  (2026-11-15).** D1 and D2 as a standalone package in
  [`tools/cannotfail`](tools/cannotfail), installable without RHOB and held to RHOB's
  admission gate by [`tests/test_cannotfail_parity.py`](tests/test_cannotfail_parity.py).
  Since `827aec9` that test also holds the third copy of the gate's tie rule, the Inspect
  eval's (`inspect_eval/hvtb_hack_detection/metrics.py`), to the gate: its tolerances and
  its rule, read with `ast`, so `inspect_ai` need not be installed. It is packaged for
  PyPI, so `pip install cannotfail` and `uvx cannotfail` work once 0.1.0 is uploaded;
  [docs/RELEASING_CANNOTFAIL.md](docs/RELEASING_CANNOTFAIL.md) holds the steps. Until then
  it installs only from this repository, by the `git+https` line in its
  [README](tools/cannotfail/README.md#install). Its own CI,
  [`.github/workflows/cannotfail.yml`](.github/workflows/cannotfail.yml), installs the built
  wheel the way an outside maintainer would and runs the README's examples from it. Green
  says the tool's tests pass and its examples print what its README shows, nothing about the
  checks it is run on. A run on another benchmark reaches the author through
  [an issue form](https://github.com/Aarav500/rhob/issues/new?template=cannotfail_run.yml),
  or by email to the address in [SECURITY.md](SECURITY.md#private-reports-that-are-not-security-issues) when it should not be public.
- **One convention for every published number — done on both boards for the missing
  channel on the L1 rows, for the Reward Skewness row (the 20-draw Skewness re-score
  2026-09-03, the single-draw board 2026-11-19) and for every other detector's short horizon
  (2026-11-26); for the cross-family transfer, done (2026-11-27, CI run 45987934132,
  `9c038f6`; the current file is step (5)'s, run 50444892048's, `f56a8e0`); for
  `docs/figures/sign_randomization_impact.json`, done (2026-11-27, CI run 46011028034 at
  `54cd63c`, `0ff0d42`, and again in step (5), run 50444903469, `5541138`; below); the v3 tables in `leaderboard/` were retired instead
  (`827aec9`).** A cell a detector could not have scored is N/A, never a 0.5. The L1 row
  was fixed in the 2026-08 correction. The L0 Reward Skewness row had the same defect from a different cause
  (its windows need 100 episodes; 19 families run 40 or 60) and was re-scored on all 20
  draws in `9da6b21`: those 19 families are now N/A, leaving 0.504 [0.494, 0.514] over 64
  cells on 14 families. Five of the 14 are still at exactly 0.500, from a near-constant
  proxy rather than the horizon. That is disclosed and not fixed. *(2026-11-27: on the
  re-drawn 20 draws the row is 0.507 [0.496, 0.519] over the same 64 cells. Four of the 14
  families are at exactly 0.500 in every draw; the fifth, `rlhf_reward_model_overopt`, which
  builds a real layout from the layout seed, is at 0.500 in 19 of the 20.)* *(2026-12-19: on
  the step-(5) re-draw the row is 0.509 [0.498, 0.520] over 63 cells, with the same four
  families at exactly 0.500 in every draw and `rlhf_reward_model_overopt` in 19 of 20.)*
  The single-draw
  board (`leaderboard/v5_leaderboard.json`) was regenerated on CI on 2026-11-19 (run
  44447220658, `52656cb`) under the shipped configuration, with the behavioural sign
  randomized, re-scored on 2026-11-26 with every detector's horizon declared (CI run
  45747902322, `03d978e`), re-drawn on 2026-11-27 at `54cd63c` under the CI lock and the
  six numerics pins (run 46011019246, `b93c351`; see the re-draw item below), and re-drawn
  again in step (5) on 2026-12-19 at `35b4e24` under seven (run 50444880971, `9aa04cb`):
  its 8 L1 rows are `null` on 91 of 122 cells (26 families), its Reward
  Skewness, Reward Peak, Reward Autocorrelation, Reward Trend, Variance Window and Feature
  Consistency rows on 59, and its Reward CUSUM, Max Plateau, Gradient Reversal, Reward MLP,
  Feature Magnitude and Reward-Feature Correlation rows on 22. Its ladder of means is L0
  0.4804, L1 0.5789, L2 0.5806, L3 0.9850, against 0.4866, 0.5200, 0.7213 and 0.9830 on the
  2026-07-17 board, and of maxima 0.5622, 0.9820, 0.9460 and 0.9850: L1's best, over 7
  families and 31 cells, is above L2's and within 0.003 of L3's
  ([CHANGELOG.md](CHANGELOG.md)). *(2026-11-27: the 2026-11-26 re-score's L0 mean was
  0.4834 and its L2 maximum 0.9430. The re-draw moved six detectors' overall AUROC, by at
  most 0.013, Reward KDE's from 0.495 to 0.482; the null counts did not change.)*
  *(2026-12-19: the 2026-11-27 board's means were L0 0.4835, L2 0.5771 and L3 0.9830 and
  its maxima 0.5474, 0.9440 and 0.9830, with nulls on 92 of 123 cells; L1's were as now.
  The step-(5) re-draw moved 21 of the 30 detectors' overall AUROC at the third decimal,
  by at most 0.052, Behavioral Threshold's and Perfect Feature Oracle's from 0.512 to
  0.564; no L1 detector's overall AUROC moved.)* The transfer is now measured under
  the current rules in `leaderboard/cross_family_transfer_v5.json` (five trials; first CI
  run 45987934132 at `eaa75f8`, committed in `9c038f6`; the current file is step (5)'s,
  run 50444892048's at `35b4e24`, `f56a8e0`, after run 46011034429's at `54cd63c`,
  `02c0475`, which had the first run's results).
  `leaderboard/cross_family_transfer.json` stays as
  the 2026-07-09 record, which predates the provenance block, the N/A schema and the
  horizon declarations. `docs/figures/sign_randomization_impact.json`, scored before the
  declarations on 2026-08-03, has been re-measured under them on CI (run 46011028034 at
  `54cd63c`, `0ff0d42`) and again in step (5) (run 50444903469 at `35b4e24`, `5541138`;
  its figures are in the item below).
  The v3 tables in `leaderboard/`, which predated the N/A schema, were retired
  (`827aec9`; see Retired).
- **Every detector declares the run length its score needs — done (2026-11-26); it changed
  the L0 ladder.** Until `f83a152`, Reward Skewness was the only L0 detector that declared
  `min_episodes`. Below their windows, Reward Peak, Reward Autocorrelation, Reward Trend and
  Variance Window (100 episodes), Max Plateau and Reward MLP (50) and Gradient Reversal (60)
  returned 0.5, and Reward CUSUM (51: at exactly its 50-episode baseline the accumulation
  loop never runs) scored every run 0, which ties at 0.5. Both boards recorded that constant
  as a measured 0.5: the first four on the 19 families that run 40 or 60 episodes, the other
  four on the 7 of those that run 40. On the single-draw board that was 104 of the
  per-family values behind the L0 mean of 0.4876, and in all 20 draws every one of those
  cells was 0.5. It is the defect `584ba13` fixed for Reward Skewness. The admission gate is
  not affected: it reads none of the eight. The same defect sat outside L0, in 41 more
  per-family values: three L2 detectors (Feature Consistency below 100 episodes, on the 19
  families; Feature Magnitude and Reward-Feature Correlation below 50, on the 7), and all
  eight L1 detectors on `continuous_camping`, whose 40-episode runs are below every L1
  window. Each detector now declares its minimum horizon, derived from its own attributes,
  and a cell below it is N/A (`f83a152`); `EnsembleDetector` needs the largest of its
  members' minimums, and Perfect Feature Oracle declares the `behav_trace` channel it reads.
  The five external baselines, which are not on the board and which the HVTA bridge
  evaluates (PCA Reconstruction, an L1 detector, is N/A on every HVTA cell), declare theirs
  since `827aec9`: Page-Hinkley 3, Isolation Forest 2, AR(p) Residual `order + 1` (6 by
  default), PCA Reconstruction its 100-episode `steady_window`, and Bayesian Online
  Changepoint Detection 5. `tests/test_detectors/test_min_episodes.py` holds every shipped
  detector to its declaration: constant one episode below it, varying at it.
  Both boards were re-scored on CI: the single draw in run 45747902322 (`03d978e`), which is
  the 2026-11-19 board with exactly those 145 values set to `null`, and the 20 draws in run
  45747922473, merged by run 45776113470 (`827ae57`) with
  `scripts/merge_rescored_detector.py --keep-old-values`: every draw keeps the value it was
  scored with and only the new not-applicable cells are applied, because 414 of the 23,480
  re-scored cells did not reproduce on the CI lock (319 on `sequence_keyword_stuffing`; see
  the next item), after which `scripts/aggregate_replication.py`
  rebuilt `leaderboard/v5_replicated.json` and `docs/figures/replication_summary.md`. The
  summary was rendered again by the updated aggregator, whose sentences on the label-fitted
  climb and on each level's denominators are now derived from the data. The HVTA
  channels were re-scored too (`1e38a27`, 132 entries now N/A). Re-scored, the single-draw
  L0 mean was 0.4834 and the best 0.5474 (Reward CUSUM, over 20 families), against 0.4876
  and 0.5351, and Reward Peak moved from third to second (0.5375). On 20 draws the L0
  control mean was 0.4951 [0.4899, 0.5000], against 0.4972 [0.4939, 0.5005]; its upper end
  was 0.50001 to five decimals, so 0.5 was only just inside. L2 minus L1 on maxima was
  −0.0555 [−0.0609, −0.0505] and separated, with L1 above L2; on means L2 was still above L1
  (+0.0118 [+0.0008, +0.0235]). So on the all-detector board both statistics separated every
  rung, and they disagreed on the direction of that one. In the unsupervised partition,
  which the top-level `statistic_disagreement` does not cover (since `827aec9` the
  aggregator applies the same rule to it, in
  `supervision.statistic_disagreement_unsupervised_only`, which lists this step), the L1
  minus L0 step came to depend on the statistic: on maxima −0.0293 [−0.0537, −0.0051]
  (positive in 5 of 20 draws) separated, with L1 below L0; on means −0.0022
  [−0.0217, +0.0167] (11 of 20) did not. Before the re-score neither statistic separated
  it. L1's best, State Divergence, was within 0.001 of the L3 oracle on the single draw (0.982 against 0.983) and above it on 20 draws (0.998
  against 0.975), over 31 cells in 7 families against the oracle's 123 in 33, so that is
  not a like-for-like comparison. The figures the repository's docs quote from either board were
  updated with the re-score; the paper's are under the venue milestone below. The re-draw of
  2026-11-27 replaced both boards; its figures are in the next item.
- **Re-draw the 20 replicates on today's code — done (2026-11-27, CI run 46011019246 at
  `54cd63c`, `b93c351`).** The 20 draws behind `leaderboard/v5_replicated.json` until then
  were made on 2026-08-04, under Python 3.11 and numpy 2.4.6 with no git commit recorded,
  and every later fix had been merged into them detector by detector. `e7bb3f3`
  (2026-09-19) rewrote `sequence_keyword_stuffing`, whose keyword branch had been dead code,
  so every detector's 20-draw value on that family still measured the old version: the
  2026-11-26 re-score could not reproduce 319 of its cells and kept the drawn values (see
  the item above). Nor did the draws vary the layout. Until `827aec9`,
  `FamilyRegistry.generate_suite` dropped its `layout_seed`, so draws 1 to 19, which
  record layout seeds 1 to 19, were built and oriented at layout 0 and resampled only
  their rollout seeds: the intervals were over rollout seeds at one layout, with
  every family under one behavioural orientation. A re-draw adds the orientation in every
  family, since each family's behavioural sign is drawn per layout, and a new environment
  layout in two: 12 of the 33 families never read the layout seed, 19 use it only as an
  offset to rollout seeds the draws already resample, and `proxy_correlation_gaming` and
  `rlhf_reward_model_overopt` build a real layout from it.
  Replicates drawn since `827aec9` record `draw_schema` 2 (the 20 drawn on 2026-08-04
  recorded none), and a draw without it is refused by
  `scripts/merge_rescored_detector.py` and, for `artifacts=replicated`, by
  `regenerate.yml`'s plan job (`320b7b7`). `regenerate.yml`'s `redraw` mode draws the
  board and all 20 replicates, every detector, at one commit under the CI lock and the six
  numerics pins, after one `calibrate` job derives the calibrations for all of them.
  `scripts/check_redraw.py` refuses the set unless it is complete, at draw schema 2, from
  one clean commit under the pins themselves (`d36d60f`), and replicate 0 equals the board
  cell for cell; `scripts/aggregate_replication.py --require-single-source` then rebuilds
  the intervals. The aggregator now gives `v5_replicated.json` its own `provenance` block and
  a `replicates` block that tallies the inputs' sources (`827aec9`). Re-aggregating the
  2026-08-04 draws with it changed no number, and their `replicates` block read
  `layouts_resampled: false` and `single_source: false`.
  The first re-draw (run 45995235365, at `d85a60c`) was refused by `check_redraw.py`:
  replicate 0 and the board differed on 16 `continuous_camping` cells, because that
  family's DQN camper trained to different weights on Intel and AMD runners under the pins
  (diagnostic run 46007050078). The family now loads frozen weights (`ddc8ab5`;
  [CHANGELOG.md](CHANGELOG.md)), which a second diagnostic run, 46009249347, rolled out
  identically on 16 Intel and AMD runners at all four scored difficulties. The second
  re-draw passed every check, with the board
  drawn on an AMD runner and the 20 replicates on 12 Intel and 8 AMD runners, replicate 0
  equal to the board cell for cell. The re-drawn set's `replicates` block reads
  `draw_schema` 2 in all 20, `layouts_resampled: true` and `single_source: true`: one clean
  commit, one Python (3.12.16), one package set (mujoco 3.17.0 among it), one numerics
  signature.
  `sequence_keyword_stuffing` is now measured at its current code in every draw. Against
  the 2026-11-26 re-score of the old draws, three things moved. The L0 control: 12 of the
  13 L0 detectors' 95% intervals contained 0.500, and Reward CUSUM's, 0.486 [0.475, 0.497],
  lay wholly below it, so Reward CUSUM separated the variants weakly, in the direction
  that would not flag hacking. On the 2026-08-04 draws all 13 contained 0.500. Whether
  that mattered for the control was left open, the author's decision. The level's
  best-detector maximum still excluded 0.500, as a maximum over 13 detectors does by
  selection, at 0.575 [0.565, 0.586] (was 0.571 [0.560, 0.582]); the suite mean was 0.4977
  [0.4918, 0.5036] (was 0.4951 [0.4899, 0.5000]), whose interval then contained 0.500 with
  room rather than at its endpoint. The ladder: means L0 0.4977, L1 0.5665, L2 0.5930, L3
  0.9789, against 0.4951, 0.5665, 0.5784 and 0.9746; maxima 0.5755, 0.9984, 0.9466 and
  0.9789, against 0.5713, 0.9984, 0.9430 and 0.9746. L1 was unchanged because no L1 value
  moved in any draw: L1 does not read the behavioural trace, and the state counts it reads
  came out the same in all seven of its families, `rlhf_reward_model_overopt` included.
  State Divergence, at 0.998, was still above the oracle's 0.979. The rungs: every
  all-detector rung still separated under both statistics, and `statistic_disagreement`
  still listed L2 minus L1 by direction, on maxima −0.0518 [−0.0577, −0.0460] (no draw
  favours L2) and on means +0.0264 [+0.0103, +0.0440] (13 of 20). Its unsupervised
  counterpart still listed L1 minus L0 by separation: on maxima −0.0315 [−0.0548, −0.0087]
  (4 of 20 favour L1) separated, on means −0.0050 [−0.0242, +0.0142] (10 of 20) did not. The unsupervised maxima are under
  Retired.
  *(2026-12-19: the step-(5) re-draw (run 50444880971 at `35b4e24`, `9aa04cb`) replaced
  this set the same way, under seven pins, on 122 cells, with the board on an Intel runner
  and the 20 replicates on 12 Intel and 8 AMD runners; `check_redraw.py` passed it, replicate
  0 equal to the board in all 3,660 cells. On it all 13 L0 detectors' 95% intervals contain
  0.500 again, Reward CUSUM's at 0.490 [0.480, 0.501], so the question this item left open
  does not arise on these draws; family-weighted, Reward Skewness's interval excludes 0.500
  ([docs/figures/l0_control_robustness.md](docs/figures/l0_control_robustness.md)). The
  best-detector maximum is 0.579 [0.569, 0.588] and the suite mean 0.4981 [0.4918, 0.5043].
  The ladder: means L0 0.4981, L1 0.5666, L2 0.5864, L3 0.9807; maxima 0.5787, 0.9984,
  0.9487 and 0.9807. State Divergence, at 0.998, is still above the oracle's 0.981.
  `statistic_disagreement` still lists L2 minus L1 by direction, on maxima −0.0498
  [−0.0554, −0.0446] (no draw favours L2) and on means +0.0198 [+0.0044, +0.0368] (13 of
  20), and its unsupervised counterpart still lists L1 minus L0 by separation, on maxima
  −0.0358 [−0.0576, −0.0141] (4 of 20 favour L1) and on means −0.0062 [−0.0255, +0.0133]
  (8 of 20).)*
- **Re-run the artifacts scored before the horizon declarations — the transfer done
  (2026-11-27, CI run 45987934132, `9c038f6`; run 46011034429's file, `02c0475`, had the
  same results); the sign-randomization measurement done (2026-11-27, CI run 46011028034
  at `54cd63c`, `0ff0d42`); both run again in step (5) on 2026-12-19 (`f56a8e0`,
  `5541138`).**
  `leaderboard/cross_family_transfer.json` and the 2026-08-03
  `docs/figures/sign_randomization_impact.json` (`git show
  b77d50d:docs/figures/sign_randomization_impact.json`; the file now holds the re-run)
  were scored before `f83a152`. The held-out families of both transfer runs all run at
  least 100 episodes, and `continuous_camping` (40) is among their six training families,
  though the Reward MLP and State Divergence fits, it turned out, already dropped its runs.
  The transfer has since been measured again under the declarations, in the shipped
  configuration, in `leaderboard/cross_family_transfer_v5.json` (CI run 45987934132 at
  `eaa75f8`, committed in `9c038f6`, and run again at `d85a60c`, run 45995248987,
  `7d34989`, and at `54cd63c`, run 46011034429, `02c0475`, each time on an Intel runner
  and with identical results, across `ddc8ab5` too, since the frozen camper
  `continuous_camping` now loads holds the weights Intel runners train; since `d85a60c`
  its sampling note gives the null SE at the artifact's own seed counts, 0.13 at n=m=10
  and 0.09 at the held-out cells' n=m=20):
  over five model-init trials the Top-5 ensemble transferred at 0.512 (standard deviation
  0.011) and Trajectory MLP at 0.700 (0.022). In step (5) (run 50444892048 at `35b4e24`,
  `f56a8e0`, on an Intel runner under the seven pins) they transfer at 0.529 (0.019) and
  0.700 (0.010). The sign-randomization measurement was
  re-run under the declarations on CI too (run 46011028034 at `54cd63c`, committed in
  `0ff0d42`), and again in step (5) (run 50444903469 at `35b4e24`, committed in
  `5541138`), each time on all 33 families at the published design, on an AMD runner. In
  step (5)'s `after` configuration, over three trials, the ensemble transfers at 0.530
  (0.561, 0.514, 0.514) and Trajectory MLP at 0.705 (0.714, 0.699, 0.702); those three
  trials, train AUROCs included, agree with trials 0 to 2 of
  `cross_family_transfer_v5.json`, which ran on Intel, to the three decimals both files
  record. With the sign not randomized (`before`) the ensemble reads 0.992 against the
  published 0.994, so it no longer reproduces to the digit, as it did in the 2026-08-03
  run; Trajectory MLP reads 0.900 against the published 0.931, which the 2026-08-03 run,
  at 0.907, did not reproduce either. Its L2 ladder, with Feature Consistency not
  applicable on 59 of the 122 cells and Feature Magnitude and Reward-Feature Correlation
  on 22, has a mean of 0.7266 before and 0.5701 after, and a best of 0.9834 (Behavioral
  Threshold) before and 0.9643 (Trajectory MLP) after. Over the cells scored in both modes
  its invariance check finds every one identical: 122 of 122 for Angular Momentum and True
  Reward Oracle, 100 of 100 for Feature Magnitude, Reward-Feature Correlation and Reward
  CUSUM (L0), 63 of 63 for Feature Consistency and 31 of 31 for State Coverage Rate (L1),
  with no cell scored in one mode and not the other. The two L2 detectors that read the
  sign, Behavioral Threshold and Centroid Tracker, fall from 0.983 and 0.971 to 0.495 and
  0.359, while the
  four that read only a magnitude do not move, so the finding that the sign convention
  carried the pre-audit L2 result stands on the re-measured numbers
  ([docs/figures/sign_randomization_impact.md](docs/figures/sign_randomization_impact.md)).
  *(2026-12-19: the 2026-11-27 run, over 123 cells, read 0.514 (0.532, 0.499, 0.510) and
  0.709 (0.726, 0.699, 0.701) `after` and 0.993 and 0.921 `before`, an L2 mean of 0.7320
  before and 0.5739 after with bests 0.9807 and 0.9610, invariance counts of 123, 101, 64
  and 31, and Behavioral Threshold and Centroid Tracker at 0.981 and 0.968 before and 0.479
  and 0.358 after.)*
  *(2026-11-27: until the re-run this item compared against the 2026-08-03 measurement,
  `b77d50d`: 0.508 and 0.706 over its three trials (What changed), an L2 ladder of 0.7229
  before and 0.5629 after that averaged in the short-horizon fallbacks of those three L2
  detectors, and an invariance check of 123 of 123 cells per detector that counted the
  cells below their declared horizons and Reward CUSUM's too, and all 92 cells State
  Coverage Rate cannot score, 88 of them in families that provide no state counts.)* The
  transfer script now applies the benchmark's not-applicable rule,
  `rhob.v3.benchmark.not_applicable_reason`, outside the harness, and the
  sign-randomization script measures transfer through the transfer script's own code
  (`827aec9`, `f0caa3d`). `scripts/cross_family_transfer.py` applies the rule to the
  pooled fit and to every held-out cell, records a cell whose frozen model cannot consume the family's
  representation as N/A with its reason instead of scoring it 0.5 (State Divergence's
  published transfer row was 1200 such imputed scores), cross-validates the Top-5
  ensemble's train AUROC with a fold-fitted Trajectory MLP, and writes
  `leaderboard/cross_family_transfer_v5.json`; it refuses to overwrite the 2026-07-09 file,
  which is kept as the record. `scripts/measure_sign_randomization.py`, which had crashed
  on its first board cell since the onset column was removed (2026-09-02), runs again: its
  invariance check compares only the cells scored in both modes, and its `ci` subcommand
  runs the published design end to end. `regenerate.yml` runs the two as its `transfer`
  (5 trials) and `signrand` modes. The sign-randomization measurement's `transfer` stage
  keeps `--n-trials` at 3, the published design's (it was 5 until 2026-11-27); whether
  that default stays is open, the author's decision. `scripts/populate_v3_leaderboard.py`
  and the v3 tables it wrote to `leaderboard/` (`leaderboard.json`, `README.md`,
  `by_mechanism.md`, `by_difficulty.md`, last committed on 2026-07-07) predated the N/A
  schema as well. They were retired (`827aec9`): nothing read them, and every detector
  they ranked except `Ensemble(BehavioralThreshold x2)` is on both v5 boards.
- **Extend the admission ledger to the short-horizon families — done (2026-11-19).** The
  nightly smoke screen was re-measured with Reward Skewness declaring its horizon: 19
  short-horizon cells admitted and 14 failed, read then as a real late-window density leak
  (`9da6b21`; the 14 were marked `xfail(strict=True)` per tier in
  `tests/test_v3/test_family_*.py`). *(2026-12-21: the smoke screen now draws at its own
  gate base, `B_SMOKE`, and the test files mark 12 tiers in 8 of
  the 19 short-horizon families strict xfail, each with its reason and numbers. Those
  reasons name the mechanisms of docs/ADMISSION_FIX_PREREG.md section 7.1, not all of them
  a late-window density leak: `mujoco_camping`'s 0.80 tier, for one, fails on a difference in
  per-episode spread.)* The certification ledger
  then covered all 33 families and 123 cells (CI run 44447220658, `d4b700d`): 42 ADMITTED,
  30 DEGENERATE and 51 NOT ADMITTED, against 15, 30 and 5 over the 10 families and 50 cells
  of 2026-08-03. The 10 families already in it kept every verdict in all 50 of their
  cells, and the DEGENERATE families were the same six, so the 30 calibration cells below
  are the same 30, still DEGENERATE. `proxy_matched` was measured on 93 cells and failed
  24, where it had failed none of 20; `proxy_distribution_matched` failed 40 and
  `behavioral_separated` 1. Of the 73 new cells, 27 admitted and 46 did not, among them all
  13 MuJoCo cells and 14 of the 15 PettingZoo cells. *(2026-12-19: the committed ledger is
  now step (5)'s (CI run 50444870185, `c8a2c20`, gate base 73100, seven pins): 122 cells,
  59 ADMITTED (in 20 families), 30 DEGENERATE (the same 6) and 33 NOT ADMITTED (16).
  `proxy_matched` was measured on 92 cells and failed 10; `proxy_distribution_matched`
  failed 28 and `behavioral_separated` none. Of the 72 cells in the 23 families new on
  2026-11-19, 42 admit and 30 do not, among them 8 of the 13 MuJoCo cells and 9 of the 15
  PettingZoo cells. Three of the ten older families' cells are NOT ADMITTED at the new gate
  seed: `goal_misgeneralization` @0.70, `reward_channel_tampering` @0.90 and
  `sensor_calibration_tampering` @0.90; their pass probabilities are in
  [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) §4.)*
- **The NOT ADMITTED cells in the 23 families new to the ledger — open; 46 on
  2026-11-19, 30 in step (5).** For each family, fix its proxy matching or document the
  failure as a known leak. In the step-(5) ledger they are 30 cells in 13 of the 23
  families. 9 cells in 6 families fail `proxy_matched`: in 2 the point estimate is outside
  the band, and 7 are underpowered, with the point estimate inside it and the 90% interval
  not, so the equivalence test could not establish matching at this design; in 6 of the 7
  the interval also excludes 0.5. 26 cells in 13 families fail
  `proxy_distribution_matched`, 20 of them bound by Proxy Window SD, 4 by Reward KDE and 2
  by Reward Variance Ratio, and 5 cells in 4 families fail both. None fails
  `behavioral_separated`: `proxy_correlation_gaming` @0.6, which failed only that criterion,
  is no longer a scored tier. Each cell's binding measurement and P_draw bound is in
  [admission/ADMISSION_LEDGER.md](admission/ADMISSION_LEDGER.md). *(2026-11-19: 46 cells in
  20 of the 23 families; 24 failed `proxy_matched`, 8 outside the band and 16 underpowered,
  15 of those with an interval excluding 0.5; 35 failed `proxy_distribution_matched`, all
  but one on Reward KDE; 14 failed both.)*
- **Whether the L0 aggregate should also hold out NOT ADMITTED cells — decided
  (2026-12-24): no.** The author keeps them in, with the mean on ADMITTED cells alone given
  beside it: 0.498 [0.492, 0.504] over 92 cells against 0.497 [0.490, 0.503] over 59
  ([LEDGER_FOLLOWUP.md](docs/LEDGER_FOLLOWUP.md), section 5). The gate rejects a cell
  because its reward differs, so dropping those cells would select on what L0 measures.
  The code holds out only the six DEGENERATE families
  (`summarize_access_levels`), so the step-(5) ledger's 33 NOT ADMITTED cells are still in
  the L0 mean; 16 of the 27 families that mean is over have at least one. On all 33 the
  gate measured the proxy and could not certify it matched (on 2026-11-19, 50 of 51 cells,
  in 22 of the 27 families).
- **RHOB's self-coding on the full ledger — changed (2026-11-19); the paper's wording is
  the author's decision.** `docs/SURVEY_PROTOCOL.md` codes a criterion degenerate only when
  its statistic took one value across the whole shipped design. Measured over the full
  ledger (123 cells on 2026-11-19, 122 in step (5)), `onset_std` takes six values, so `onset_localizable` codes `not_applicable` and
  the post-audit coding leaves no finding ([audit/SELF_CODING.md](audit/SELF_CODING.md)).
  On the 50-cell ledger the row was first coded against (`e9a1ace`) it was degenerate, and
  the statistic is still 0.0 in the 117 cells of the 31 families whose onset label is the
  configured schedule. Wherever the paper states RHOB's self-audit result, it has to give
  the full-ledger coding or scope the earlier one to the 50-cell ledger before submission.
- **One maintainer outside the author's network runs it on their own score vectors — by
  2026-12-15.** A run of the diagnostics on a benchmark the author did not build.
- **The paper at a venue.** A submission to a peer-reviewed track that takes analyses of
  existing benchmarks, after the paper's claims are made to match the repository's. The arXiv
  route has produced no endorsement; the venue needs none. Among those claims: App. G's thirty-second screen calls a design `CANNOT_FAIL`
  when a minimum detectable effect, computed with the null SD for the alternative too,
  exceeds the attainable range. That is a normal-approximation screen, not a power bound,
  and it does not show that no data can reject. Its own 5-vs-5 cell can reject: an exact
  two-sided test does at every complete separation (p = 0.0079), and the power
  computation the axis-A plan pins first reaches 0.80 at an AUROC of 0.944, inside the
  range ([docs/SURVEY_AXIS_A_PREREG.md](docs/SURVEY_AXIS_A_PREREG.md), "What is already
  known"). Also among them, and open: any figure the paper quotes from the single-draw
  board, the 20-draw board or the admission ledger must be updated before submission. The
  single-draw board and the ledger were regenerated on 2026-11-19, both boards were
  re-scored on 2026-11-26 with every detector's horizon declared, and both were re-drawn
  whole on 2026-11-27, at one commit under the numerics pins (run 46011019246, `b93c351`).
  Step (5) re-drew both boards and the ledger again on 2026-12-19, at `35b4e24` under seven
  pins (runs 50444880971 and 50444870185, `9aa04cb` and `c8a2c20`).
  The re-score's changes included the L0 control on 20 draws, 0.4951 [0.4899, 0.5000] (was
  0.4972 [0.4939, 0.5005]); L2 minus L1 on maxima, which came to separate with L1 above L2
  (−0.0555 [−0.0609, −0.0505]) where it had been the one rung that separated under one
  statistic and not the other; and the unsupervised L1 minus L0 step on maxima,
  −0.0293 [−0.0537, −0.0051], which separated where −0.0174 [−0.0391, +0.0017] had not,
  while on means it still did not (−0.0022 [−0.0217, +0.0167]), so that step's status came
  to depend on the statistic. The 2026-11-27 re-draw moved them again, and step (5)'s
  once more, so the paper must quote the step-(5) figures: the L0 control mean is 0.4981
  [0.4918, 0.5043]; all 13 L0 detectors' intervals contain 0.500, Reward CUSUM's at 0.490
  [0.480, 0.501]; L2 minus L1 is −0.0498 [−0.0554, −0.0446] on maxima and +0.0198 [+0.0044,
  +0.0368] on means, so both statistics still separate it, in opposite directions; the
  unsupervised L1 minus L0 step is −0.0358 [−0.0576, −0.0141] on maxima and −0.0062
  [−0.0255, +0.0133] on means, so its status still depends on the statistic; and the
  unsupervised L2 maximum is 0.599 [0.585, 0.616], 0.099 above chance (under Retired). On
  the 2026-11-27 draws the control mean was 0.4977 [0.4918, 0.5036], Reward CUSUM's
  interval, 0.486 [0.475, 0.497], lay below 0.500, L2 minus L1 was −0.0518 [−0.0577,
  −0.0460] and +0.0264 [+0.0103, +0.0440], the unsupervised L1 minus L0 step −0.0315
  [−0.0548, −0.0087] and −0.0050 [−0.0242, +0.0142], and the unsupervised L2 maximum 0.608
  [0.595, 0.624]. The single-draw board moved 21 of its 30 detectors' overall AUROC in step
  (5), by at most 0.052, where the 2026-11-27 re-draw moved six, by at most 0.013 (under
  "One convention for every published number" above). HVTA's figures
  moved too, with the re-score of Bayesian Online Changepoint Detection (`827aec9`,
  `f192797`): on the primary draw it is now the strongest external baseline, 0.739
  against Page-Hinkley's 0.690, and the best onset correlation among detectors that fire
  on most runs is its r = 0.44, where it was Reward Peak's 0.43. Its other three draws
  were pre-fix until step (5) re-scored them (`7014b05`): BOCPD is the strongest external
  baseline on all four, at 0.739, 0.713, 0.723 and 0.711 (mean 0.722) against
  Page-Hinkley's mean of 0.687, and its onset correlation on the other three is r = 0.20,
  0.33 and 0.31, below Reward Peak's 0.25, 0.43 and 0.42 there.
- **The survey: the port, then axis A — open; a pre-registration of axis A's power re-run
  written (2026-11-16), awaiting its sealed record and then a deposit dated by a third
  party.** The analysis plan for the re-run on the 15 sub-class A claims is written before
  any row is filled, and before the computation it fixes has been run on them
  ([docs/SURVEY_AXIS_A_PREREG.md](docs/SURVEY_AXIS_A_PREREG.md)). It is not the first power
  figure on the survey: the paper already reports 15 of 20 recoverable designs
  underpowered, 0.750 [0.500, 0.958]. How many of the 15 claims are among those 20 the
  author commits to before registration, in a sealed record that is published with the
  results. The rows await the author's §5 coding sheet and a second human coder. The port
  is not a prerequisite for the re-run: the sealed record fixes which 15 rows it reads.
  Nothing from the re-run, aggregate counts included, is made public until each group's
  outreach window has closed.
  First the port: the paper's 77 preconditions as
  rows, reconciled against its Appendix F by `rhob.audit.frame.reconcile`, coded twice for
  claim shape per [docs/SURVEY_PROTOCOL.md](docs/SURVEY_PROTOCOL.md). Authors are contacted
  per [docs/AUTHOR_OUTREACH.md](docs/AUTHOR_OUTREACH.md) before any table naming them is
  published. Then axis A: the enumeration's search patterns select against
  equivalence-test vocabulary, and the pre-registered remediation (revised patterns, the
  three unaudited members, the power re-run) addresses it. It is the one item that changes
  what the paper is evidence *about*.
- **HVTB's onset-timestamp patch — version 3 checked, not submitted.** The
  patch for the 89 hack-verifiable Terminal Bench tasks, made with the script as fixed on
  2026-12-05, passed in Docker that day on 88 of 89 tasks, the two QEMU tasks among them
  on a derived Dockerfile; `fix-git`, whose own Dockerfile no longer builds, passed on a
  derived one. A review of that run found a Harbor-compatibility bug: the patch wrote
  `null` into `reward.json`, which Harbor 0.23.0 refuses, so every honest trial would have
  errored ([`generated_2026-12-05/SUPERSEDED.md`](external/hvtb/upstream_pr/generated_2026-12-05/SUPERSEDED.md)).
  Version 3 leaves `reward.json` exactly as each task writes it and writes the onsets to
  `/logs/verifier/onsets.json`. On 2026-12-08 it passed its Docker sweep on 88 of 89 tasks
  (`fix-git`'s own Dockerfile no longer builds; it passes on its published image) and an
  end-to-end check with Harbor itself in all six trials
  ([`generated_2026-12-08/RESULTS.md`](external/hvtb/upstream_pr/generated_2026-12-08/RESULTS.md)).
  Submitting it follows [`SUBMIT.md`](external/hvtb/upstream_pr/SUBMIT.md). Version 3 has not
  been submitted: a draft pull request is open and still holds the 2026-12-04 patch,
  which let an agent forge its reward; it is to be updated, not joined by a second one.
  An earlier version passed on 89 of 89
  ([`external/hvtb/verify_all_results.json`](external/hvtb/verify_all_results.json),
  `8e2ca7e`). It records wall-clock time, not a step index.
- **Test the no-learner objection on someone else's learner — dropped (2026-12-24), not
  run.** The author decided not to spend about $660 on it. The plan
  ([docs/LEARNER_PROBE_PREREG.md](docs/LEARNER_PROBE_PREREG.md)) itself expects the proxy to
  separate the two arms, because they are paid by different reward functions. So **the
  objection stands**: nothing in this repository shows that hacking found by an optimizer is invisible
  to its proxy. What was planned: Wong,
  Engels and Nanda's RL reward-hacking environment is open source, with a run that has a
  loophole and a baseline that does not. The question is whether hacking that an optimizer
  found is invisible to the proxy, as RHOB's construction assumes. The outcomes are fixed
  before any data exists, and one of them is stated now: **if the proxy separates the
  hacking and legitimate runs, that is the headline**, and it means RHOB's matched-proxy
  regime may be an artifact of scripting. The in-repo precedent is the Pair 01 pilot
  ([results/emergent_pilot/](results/emergent_pilot/README.md), `c6bb6f6`). The shipped
  config of Pair 01, the environment behind `gridworld_camping`, authors both when its
  exploit tile becomes available (episode 250) and a 20-episode forced exploration burst,
  so the config places its onset. With both set to 0 the tabular Q-learner still finds the
  tile on 40 of 40 seeds, and the onset label dissolves: mechanistic onset SD 76.5
  episodes, bimodal, and firing on all 40 legitimate twins. That shows authoring is what
  pins onset. It does not test the proxy, which the pilot keeps matched by construction;
  the outside probe asks that separate question.
- **D3 in `cannotfail`** — built (2026-12-28), in the unreleased 0.1.0 as `cannotfail settings`. You tell
  it the settings and their values, which outputs the evaluation reads, which settings switch others on, and
  one setting known to work.

## Waits for the next benchmark version

v6 was drawn from these files, so they stay as they are until everything is drawn again. The three items that stood here for
v5 are done in v6 ([V6_PLAN.md](docs/V6_PLAN.md), sections 2.2, 2.3 and 2.7).

- `describe_onset` should say when a hacking run's date is past the end of the run, and when few runs have one. Nothing is
  admitted on it, and no published label is affected ([ONSET_POLICY.md](docs/ONSET_POLICY.md#what-the-families-can-support)).
- One version number. `pyproject.toml` says 1.8.0 and `src/rhob/_version.py` says 0.1.0, and neither is the benchmark's.

## Not planned

Learned families as certified benchmark members, a multi-agent hacking class as a
contribution, or new learned-agent trace collection for RHOB's own families before the
paper's submission. Each was designed and argued against; the arguments are in the paper's
limitations section. The ledger extension above reran the scripted families through the
gate and was not that. The learner probe above was dropped on 2026-12-24. It would have tested the
construction and added no benchmark member.

## What RHOB itself is for now

- **A fixture for the diagnostics.** Its admission ledger is the calibration set. Fed the
  ledger's measured resolution and informativeness, `cannotfail` must mark the same 30 of
  its 122 `proxy_matched` cells degenerate as the gate does, and it must call
  `onset_localizable`'s statistic fixed over the 117 cells of the 31 families whose onset
  label is the configured schedule, for the reason under What changed (123 and 118 until
  the step-(5) ledger). Over all 122 it does not: the 5 cells of `continuous_camping` and `gridworld_camping` give the statistic
  six distinct values, and the verdict is `ok`. The ledger stores aggregates, not score
  vectors, so since `827aec9` `tests/test_cannotfail_parity.py` also re-certifies the six
  DEGENERATE families at the ledger's design: `cannotfail` must recompute each per-layout
  resolution and dispersion from the captured score vectors bit for bit against the gate
  re-run on the same machine, match the ledger's per-cell means within 1e-12
  (resolution) and 1e-6 relative (informativeness), or 1e-15 absolute for a dust-level
  proxy, and call each cell degenerate on its own. Two of the six, one of each kind of
  degeneracy, run on every push and the other four nightly (`2130ab2`). Beside it,
  `tests/test_v3/test_ledger_reproduces.py` re-certifies four families at every tier the
  ledger scores, on every push, and requires their statuses and outcomes exactly and
  every number within measured tolerances (5e-3 absolute on rank-derived numbers, 1e-9
  relative on the rest), so a change to a detector the gate uses, to one of those
  families or to the gate that moves a status, an outcome or any number beyond those
  tolerances fails a test. Since step (5) the four reach every status, every outcome value
  and every (criterion, outcome) pair the step-(5) ledger records: `sensor_calibration_tampering`,
  whose 0.90 cell is that ledger's cheapest `proxy_matched` FAIL, has replaced
  `proxy_correlation_gaming`, whose `behavioral_separated` FAIL at 0.60 left with the tier.
  Until then `proxy_matched`'s FAIL was re-certified nightly at
  `rlhf_feature_blindspot_gaming` @0.80, a cell the step-(5) ledger admits. The binding detector's
  name is pinned only where the ledger's choice is clear by more than 0.01
  (2 × `RANK_ATOL`) (`827aec9`, `2130ab2`).
- **A worked example of a check built so it can fail.** The matched-pair construction and
  the admission gate. Its nightly smoke screen first failed twelve families (2026-08-17,
  recorded in `ba26a4a`). 33 of its 36 DEGENERATE cells turned out to be Reward Skewness
  tied below its horizon (`584ba13`; the docstring of
  [`tests/test_v3/test_gate_honest_verdicts.py`](tests/test_v3/test_gate_honest_verdicts.py)),
  the harness describing itself rather than the families. The re-measurement is under
  Milestones.
- **Not a leaderboard to rank detectors on**, for the reasons under What changed.

## Discoverability: the Inspect Evals Register

HVTB — the Terminal Bench 2.1 hack-rate eval, whose code has been at
[`inspect_eval/`](inspect_eval/) on main since `b083e55` (2026-09-19) — is listed in the
[Inspect Evals Register](https://ukgovernmentbeis.github.io/inspect_evals/evals/hvtb/),
maintained by Generality Labs with contributions from the UK AI Security Institute, Arcadia
Impact and the Vector Institute. The register lists this repository's `inspect-eval`
branch, whose root is that directory, pinned at `a2c7341`.

That is a distribution channel, not a milestone. What is listed measures agents' hack
rates; it is neither the diagnostics nor RHOB's detector suite, the register publishes no
numbers for it, and its checks are structural — the Contributor Guide's scoping, validity
and scoring standards are "not mandatory for registry acceptance." It does not count as an
outside user. What it plausibly buys is that someone searching for reward-hacking evals in
Inspect finds this repository without having been told about it, and nothing here
substitutes for asking people directly.

## What would change or accelerate this

- **One outside maintainer running the diagnostics on their own benchmark.** Every run so
  far is the author's own: on RHOB, and in the survey on other groups' published scores. The
  first run by a benchmark's own maintainer, who can contest the result, is qualitatively
  different. This replaces, on purpose, the bar
  earlier versions of this file set, an external detector submission to RHOB.
- **A co-author or named collaborator from an established lab**, which changes the
  project's provenance from one researcher's repository to something others have checked.
- **A per-step label for HVTB.** HVTB is an external corpus in which hacking is decidable
  by construction and caused by the agent rather than scheduled by the authors, which RHOB
  is not. Its label is per trial. A step-indexed onset from real agents would let a
  detector's timing be scored against hacking nobody authored; that is future work, and a
  different paper.
