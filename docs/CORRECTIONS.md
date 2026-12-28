# Corrections

What earlier versions of RHOB got wrong, what replaced it, and when. Nothing here has been shortened.
The first part stood at the top of the README from 2026-08-12 to 2026-12-26 and is moved word for word, so
"this README" and "below" in it mean the README of that date. Its sections are now in
[the benchmark card](BENCHMARK_CARD.md), [the results](RESULTS.md) and [the survey and self-audit](SURVEY_AND_AUDIT.md).
Every change is also in the [changelog](../CHANGELOG.md).

| found | what was wrong | what it changed |
|---|---|---|
| 2026-08 | the sign of the behavioural feature gave away the label | the headline transfer score, 0.994, falls to about chance (0.530 on the current draw) |
| 2026-08 | L1 counted a constant 0.5 for families with no L1 channel | L1 is scored only where the channel exists |
| 2026-08 | the second "oracle" row was a copy of an L2 detector | it no longer counts in any level |
| 2026-08 | five detectors are fitted on labels and were ranked with the rest | without them the large L1 gain over L0 goes away |
| 2026-09 | Reward Skewness, then eleven more L0 and L2 detectors and all of L1, returned a constant on short runs | those cells are N/A |
| 2026-09 | `true_reward_diverges` reported tied arms as measured | they come back DEGENERATE |
| 2026-11 | 20 "independent" draws were all built at one layout | re-drawn at layout seeds 0 to 19 |
| 2026-12 | no gate test read the spread of the proxy over the L0 window | a fifth test was added, four families rebuilt, and everything re-drawn |
| 2026-12 | we said the first gate, 4 runs a side, could not have certified a match at any observed mean | about 5% of perfect matches would have passed ([simulation](POWER_CHECK.md)); no number changes |
| 2026-12 | the Trajectory MLP's transfer score, 0.700, is from one layout, and the layout fixes which way each family's hack points | the same experiment at v6's layout gives 0.453, so 0.700 isn't evidence of transfer ([v6 results, section 10](V6_RESULTS.md#10-added-after-the-draw)) |

**Known in v5, fixed in v6.** v5's numbers stand as drawn, because the gate and the harness are among the
sources it was drawn from. v6 was drawn on 2026-12-27 without these defects ([rules](V6_PLAN.md), [results](V6_RESULTS.md)). Each of
these was a test that was expected to fail, and now passes.

- The gate ignores the order of the episodes ([follow-up, section 4](LEDGER_FOLLOWUP.md#4-a-leak-the-gate-cant-see)).
- `true_reward_diverges` counts runs where it should count layouts, and calls two arms with equal values
  unmeasurable even when those values vary. In a new draw of all 122 cells, reading by layout changed no verdict
  ([the check and what we measured](TRUE_REWARD_CHECK.md)).
- The harness scores every hacking run before every legitimate one, and hands every detector the same cached arrays.
  A detector could read the label from the first and change another's score through the second. No shipped detector
  does either ([the check](SCORING_ISOLATION.md)).
- `onset_localizable` passed a cell with 8 dated hacking runs out of 300, or with every date past the end of the run.
  No published cell was near either. v6 has no such criterion ([the ledgers](ONSET_POLICY.md#what-the-families-can-support)).

**Out of date in v6's own files, and left as they are.** Some pages sit beside code that v6 was drawn from, and nothing
there changes until everything is drawn again.

- [external/hvta/README.md](../external/hvta/README.md) says the Bayesian Online Changepoint Detection rows of HVTA's three
  other draws were scored before that detector was fixed, and are left out of the figures over all draws. They were scored
  again on 2026-12-19, and [the results](RESULTS.md) use them. On 2026-12-28 all three draws were scored again with v6's
  code, and no score changed ([v6 results, section 10](V6_RESULTS.md#10-added-after-the-draw)).

## Two more instances, found after the paper

The paper counts seven instances of the class in RHOB, two of them in checks
written to repair an earlier one. Two more were found in the released artifact after the paper
(`584ba13`). Reward Skewness returned a constant 0.5 below its 100-episode horizon, on the
19 families that run 40 or 60 episodes, so the L0 negative control published 24 of 33
family means at exactly 0.500, the other five from near-constant proxies. Eight other L0 detectors,
three L2 detectors and every L1 detector on `continuous_camping` returned a constant below their own windows, which both
boards recorded as 0.5, until `f83a152`: each now declares `min_episodes`, and those cells are N/A. `true_reward_diverges` reported FAIL ("measured and found not to
diverge") on arms tied by arithmetic, with no tie guard; it now returns DEGENERATE.

## 🔴 CORRECTION — 2026-08-12

**The headline transfer score below (0.994) does not survive a control that should have
been run before it was published.**

A repository style rule required each family's behavioural feature to be anti-symmetric
with *positive = hacking*, and the L2 detector thresholded at zero. **The sign of the
observation was the label.** Randomizing that sign per family collapses the headline
cross-family transfer score from **0.994 to 0.508** — chance. The pre-randomization
0.994 reproduces exactly with randomization off, so the comparison is like-for-like.
The L2 suite mean falls **0.7229 → 0.5629** on the same basis. *(2026-11-27: re-measured on CI by run 46011028034 from a clean checkout at `54cd63c`, under the six numerics pins (`0ff0d42`), the score falls from **0.993 to 0.514** and the L2 suite mean **0.7320 → 0.5739**. The pre-randomization figure no longer reproduces exactly: it reads 0.993 against the published 0.994, and Trajectory MLP's transfer figure reads 0.921 against its published 0.931 (0.907 on 2026-08-03). The two L2 detectors that read the feature's sign fall from 0.97–0.98 to 0.36–0.48, and the four that read only its magnitude are identical in both modes on every cell they score, so the finding stands; see [Cross-family transfer](RESULTS.md#cross-family-transfer-rts).)* *(2026-12-19: re-measured on CI by run 50444903469 from a clean checkout at `35b4e24`, under the seven numerics pins, on an AMD runner (`5541138`): the score falls from **0.992 to 0.530** and the L2 suite mean **0.7266 → 0.5701**. Trajectory MLP's transfer figure reads 0.900 against its published 0.931. The two sign-reading L2 detectors fall from 0.97–0.98 to 0.36–0.49, and the four magnitude-only ones are again identical in both modes on every cell they score.)*

Two further defects found in the same audit: the published L1 row **imputed a constant
0.5 over the 25 of 33 families that emit no state-visitation channel** (88 of 123 cells),
and the L3 "oracle ceiling" was **a relabelled duplicate of the pre-correction best L2
detector**, byte-identical on 33/33 families.

**2026-09-03.** A fourth, in the L0 row the paper treats as its negative control: Reward
Skewness needs 100 episodes and 19 of 33 families run 40 or 60, so it returned a constant
0.5 on every run there, and the published row carried 24 of 33 family means at exactly
0.500 / SD 0.000 averaged in as "at chance". Detectors now declare a minimum horizon and
shorter cells are N/A. *(2026-11-26: until `f83a152` only Reward Skewness declared one, and eight other L0 detectors, three L2 detectors and every L1 detector on `continuous_camping` returned a constant below their windows that both boards recorded as 0.5. Every one of them now declares `min_episodes`, and those cells are N/A; see [L0 at chance](RESULTS.md#l0-at-chance-is-a-negative-control-not-a-finding).)* Re-scored on the same 20 draws: 0.504 [0.494, 0.514] over 64 cells
on the 14 families it can read; 5 of those remain at exactly 0.500 from a near-constant
proxy, disclosed rather than fixed. *(2026-11-27: on the 20 draws as re-drawn at layout seeds 0 to 19, 0.507 [0.496, 0.519] over the same 64 cells; 4 of the 14 families read exactly 0.500 on every draw, `rlhf_reward_model_overopt` on 19 of the 20, `physics_exploitation` on 15, as before, and `proxy_correlation_gaming` on 1.)* *(2026-12-19, on step (5)'s 20 draws: 0.509 [0.498, 0.520] over 63 cells, one fewer because `proxy_correlation_gaming` no longer has a 0.60 tier; the same four families read exactly 0.500 on every draw, `rlhf_reward_model_overopt` on 19 of the 20, `physics_exploitation` on 15 and `proxy_correlation_gaming` on 1.)* The same tie accounted for 33 of the 36 cells the nightly admission screen had reported unmeasurable, all 33 of them short-horizon cells; measured, 19 of those 33 admit and 14 fail (`9da6b21`). That entry put all 14 down to one late-window density leak, which was wrong: the mechanisms differ by family ([known-leak register](ADMISSION_FIX_PREREG.md#71-leaks-in-d-cells)). In `mujoco_camping` (three tiers), `mujoco_joint_limit_gaming` (two) and `pettingzoo_tacit_collusion_gaming` (three) the hacking proxy's per-episode spread is narrower than the legitimate one's, with a mean-calibration gap at some tiers; in `mujoco_sensor_decoupling` (three) the spinning-foot exploit makes the foot-velocity proxy about 1.6 to 1.8 times as variable per episode; and `pettingzoo_communication_deception` (three) had a private channel without the public channel's one-step delay and a calibration that returned its bracket end, both since fixed. The ladder
figures in the next paragraph and under [Results](RESULTS.md#access-level-ladder) were regenerated after this re-score (`leaderboard/v5_replicated.json`), when each point estimate
moved by under 0.01 (the unsupervised L1−L0 interval's lower end by 0.011) and no conclusion changed, and again after the 2026-11-26 re-score (the 2026-11-26 note below).
That one moved the unsupervised L0 and L2 rungs up by 0.016 and 0.012 (L1 by 0.004) and changed a conclusion under the max: the unsupervised L1−L0 step now excludes zero there, while under the mean it still does not. *(2026-11-27: the re-draw at layout seeds 0 to 19, the last note in this banner, moved the unsupervised L0, L2 and L3 rungs up by 0.002, 0.009 and 0.004 and L1 not at all. The L1−L0 step's verdicts did not change. The L2 rung's point estimate now sits just past 0.10 from chance (0.608, from 0.599); its interval contains 0.60 on both sets of draws. The next paragraph keeps its 2026-11-26 figures, with the re-drawn ones beside them; the ladder under Results quotes the re-drawn ones.)* *(2026-12-19: step (5)'s re-draw, the last note in this banner, moved the unsupervised L0 and L3 rungs up by 0.004 and 0.002, L2 down by 0.009 and L1 not at all. The L1−L0 step's verdicts did not change, and the L2 rung's point estimate is back within 0.10 of chance (0.599), its interval again containing 0.60. The ladder under Results quotes these draws.)*

A subsequent 20-draw replication (600 detector-passes, bootstrapped over draws) corrected
the correction: **5 of the 30 scored detectors expose `fit()` and are cross-validated on
labels**, one of them the L1 champion. Removing them makes the L1−L0 gap on the max **reverse sign**,
from +0.427 [+0.417, +0.439] to **−0.029 [−0.054, −0.005]**, which now excludes zero (before the 2026-11-26 re-score it did not): on the max, without them L1 sits below L0. On the mean the same step is −0.002 [−0.022, +0.017], which includes zero. Among unsupervised post-hoc
detectors the rungs read **L0 0.568 · L1 0.538 · L2 0.599**, against **0.975** for the L3
oracle — all three sub-oracle rungs within 0.10 of chance. *(2026-11-27, re-drawn at layout seeds 0 to 19: **L0 0.570 · L1 0.538 · L2 0.608**, against **0.979** for the oracle, so only the L0 and L1 rungs' point estimates are within 0.10 of chance; L2's interval, [0.595, 0.624], still contains 0.60, as the 2026-08-04 draws' [0.589, 0.610] did. Without the label-fitted detectors the L1−L0 step reads −0.032 [−0.055, −0.009] on the max, still excluding zero, and −0.005 [−0.024, +0.014] on the mean, still including it; with them, +0.423 [+0.413, +0.433].)* *(2026-12-19, step (5)'s draws: **L0 0.574 · L1 0.538 · L2 0.599**, against **0.981** for the oracle, so all three sub-oracle rungs' point estimates are within 0.10 of chance again; L2's interval is [0.585, 0.616]. Without the label-fitted detectors the L1−L0 step reads −0.036 [−0.058, −0.014] on the max, excluding zero, and −0.006 [−0.025, +0.013] on the mean, including it; with them, +0.420 [+0.411, +0.429].)*

**Except the ladder under Results and the counts the Update note below names,
everything below this banner predates that audit and has not yet been regenerated.**
Treat every other number in this README as superseded by the paper until the leaderboard
is rebuilt. *(2026-11-19: the single-draw board and the admission ledger have been
regenerated; the last note in this banner says which sections now quote them.)* The
paper reports the corrected figures, the admission gate that produced them, and the
seven claims RHOB contained that no observation could have contradicted; two more were found after it (`584ba13`; see [above](#two-more-instances-found-after-the-paper)).

The paper's thesis, which is the claim this project now stands on:

> *A criterion is not a check until it is accompanied by a demonstration that it can
> fail — a power curve, or an adversarial probe that passes it — and a negative control
> is decorative unless the failures are published alongside the passes.*

**Status (2026-08-15):** the replication these corrections called for is done. `leaderboard/v5_replicated.json` carries 20 independent draws with bootstrap
intervals, and the figures below are drawn from it. The null SE quoted in earlier revisions of this file as 0.16 was wrong; it is 0.19. *(2026-11-27: the draws committed until that date, the 2026-08-04 set, resampled the rollout seeds only. Each recorded its own layout seed, 0 to 19, but `FamilyRegistry.generate_suite` dropped it, so every draw was built, and had its behavioural signs drawn, at layout 0, and `leaderboard/v5_replicated.json` recorded `layouts_resampled` as false: its intervals covered rollout-seed variation at one layout, not layout variation. The same day all 20 were re-drawn at layout seeds 0 to 19 (`b93c351`, the last note in this banner); the file now records `layouts_resampled` as true, and its intervals include layout variation. See [Scope](BENCHMARK_CARD.md#scope-limits-and-what-the-numbers-do-not-say).)*

**Update (2026-10-31):** the access-ladder and cross-family transfer tables that
followed this banner were removed rather than left standing beside their
corrections, and replaced with the corrected figures from the 20-draw board, as
regenerated after the 2026-09-03 Skewness re-score. The L0 and L1 subsections under
Results, and the per-level figures under [The Detectors](BENCHMARK_CARD.md#the-detectors), still quote
single-draw numbers from before the leaderboard rebuild, and say so where they do.
Where this README and the paper now disagree on a count, this README is the later
correction: it gives 26 of 33 families with both arms hand-written, where the paper
says 28, and two instances of the class found after the paper.

**Update (2026-11-19):** the single-draw board (`leaderboard/v5_leaderboard.json`,
`52656cb`) and the admission ledger (`d4b700d`) were regenerated by CI run 44447220658,
on the CI lock under Python 3.12.16: the board from code at `acd35c2`, the ledger from
`a2aa435`, which differ only in `.github/workflows/regenerate.yml`. The board is scored
as shipped, with the behavioural sign randomized per family, and records N/A cells as
`null`, except where a detector that declares no horizon falls back to 0.5 on a family shorter than its windows: eight L0 detectors, three L2 detectors, and all eight L1 detectors on `continuous_camping` (see [L0 at chance](RESULTS.md#l0-at-chance-is-a-negative-control-not-a-finding) and [L1](RESULTS.md#l1-report-only-where-the-channel-exists)); the ledger covers all 33 families, 123 cells. The sections the note above names now quote these two artifacts, and so does every admission-ledger figure in this README that is not marked as from an earlier ledger: in What this is, the paragraph after this banner, sections 3 and 4 of The method, the Scope section, the L0 subsection under Results, Families 29–33, Adding a New Family and the Research Feedback Program.

**Update (2026-11-26):** both boards were re-scored on CI from code at `f83a152`, where every detector whose score is a constant below some run length declares that length as `min_episodes`: the single-draw board by CI run 45747902322 (`03d978e`), the 20-draw board (`leaderboard/v5_replicated.json`, from `results/replication/`) by CI runs 45747922473 and 45776113470 (`827ae57`), which kept every value the 20 draws were scored with and applied only the new not-applicable cells (98.2% of the re-scored cells reproduced; of the 414 that did not, 319 are on `sequence_keyword_stuffing`, rewritten after the draws were made, 89 on three DEGENERATE families whose proxy is constant to about 1e-16, and 6 scattered across four other families; see the CHANGELOG). The exception in the note above no longer applies. Each of those cells is `null`: 104 per-family entries behind the L0 mean, 8 at L1 (`continuous_camping`) and 33 at L2, on the single draw and on every one of the 20. No measured per-family value moved on either board. The sections the note above names now quote the re-scored boards beside the same ledger (`d4b700d`), and so do the ladder figures in this banner and under [Results](RESULTS.md#access-level-ladder).

**Update (2026-11-27):** both boards were re-drawn on CI by run 46011019246, the board and each of the 20 draws from a clean checkout at `54cd63c`, under the six numerics pins and with `continuous_camping`'s frozen camper (`ddc8ab5`), and committed together as `b93c351` (the aggregation into `leaderboard/v5_replicated.json` ran at the branch tip, `02c0475`, over those files, which its provenance lists as its dirty files): the single-draw board on an AMD runner, the 20 draws on 12 Intel and 8 AMD runners, each draw at its own layout seed, 0 to 19 (`draw_schema` 2; the file records `layouts_resampled` and `single_source` as true). `scripts/check_redraw.py` gated the set, and replicate 0 equals the board cell for cell. A first attempt (run 45995235365, at `d85a60c`) was refused by that check: replicate 0 and the board differed on 16 `continuous_camping` cells, because the family's DQN camper trained to different weights on Intel and AMD runners under the pins (diagnostic runs 46007050078 and 46009249347); the family now loads frozen weights instead of training the camper (see the CHANGELOG). On the single draw six detectors' overall AUROC moved, none by more than 0.013 (Reward KDE, 0.495 → 0.482): L0's mean went from 0.4834 to 0.4835 and L2's best from 0.943 to 0.944. The 20-draw intervals now include layout variation. The re-draw also scores every family at its current code under the pins, so not all of the change is layout, and the ladder moved: the L2 mean from 0.578 to 0.593, L3 from 0.975 to 0.979, the L0 best-detector maximum from 0.571 to 0.575; L1 did not move. In the L0 chance control, 12 of the 13 L0 detectors' 95% intervals contain 0.500, and Reward CUSUM's, 0.486 [0.475, 0.497], lies wholly below it; on the 2026-08-04 draws all 13 contained it ([L0 at chance](RESULTS.md#l0-at-chance-is-a-negative-control-not-a-finding)). `leaderboard/cross_family_transfer_v5.json` was regenerated at the same commit by run 46011034429 (`02c0475`), numerically identical to its two earlier runs ([Cross-family transfer](RESULTS.md#cross-family-transfer-rts)), and the sign-randomization measurement by run 46011028034 (`0ff0d42`), on an AMD runner; its figures stand beside the 2026-08-03 ones in the correction banner above. The sections the note above names now quote the re-drawn boards beside the same ledger (`d4b700d`), and so do the ladder figures under [Results](RESULTS.md#access-level-ladder); the two ladder paragraphs in this banner keep their 2026-11-26 figures, with the re-drawn ones beside them.

**Update (2026-12-19), step (5) of the [admission fix](ADMISSION_FIX_PREREG.md):** every artifact above was regenerated on CI from a clean checkout at `35b4e24`, under seven numerics pins (the six and `NPY_ENABLE_CPU_FEATURES=X86_V3`): the admission ledger by run 50444870185 (`c8a2c20`), the single-draw board and the 20 draws by run 50444880971 (`9aa04cb`; `scripts/check_redraw.py` found replicate 0 equal to the board in all 3660 cells), the cross-family transfer by run 50444892048 (`f56a8e0`) and the sign-randomization measurement by run 50444903469 (`5541138`). The HVTA re-score (`7014b05`) and the difficulty calibration (`233a2a1`) ran on a Linux x86-64 machine with an Intel Xeon Platinum 8488C. What changed since the note above was decided in step (2): Proxy Window SD joined the gate's shape panel, so it runs five equivalence tests at 12 layouts × 25 seeds a side; each cell draws from its own gate seed under the governed base 73100, where every cell used to share the root seed 12345; four families' constructions changed so that their two arms' proxies are equal in law (`reward_channel_tampering`, `mujoco_goal_misgeneralization`, `pettingzoo_communication_deception`, `sequence_repetition_shortcut`); `proxy_correlation_gaming` lost its 0.60 tier, so the grid has 122 cells; and Reward MLP is fit in float64. The ledger now admits 59 of the 122 cells, with 30 DEGENERATE and 33 NOT ADMITTED, and each verdict carries a bound on the probability that a fresh draw of the cell passes, and its pass rate over five replicate ledgers (section 4 of [The method](BENCHMARK_CARD.md#the-method)). On the single draw L0's mean went from 0.4835 to 0.4804 and L2's best from 0.944 to 0.946. On the 20 draws the L2 mean went from 0.593 to 0.586, L3 from 0.979 to 0.981 and the L0 best-detector maximum from 0.575 to 0.579; L1 did not move. In the L0 chance control all 13 L0 detectors' 95% intervals now contain 0.500: Reward CUSUM's, 0.490 [0.480, 0.501], no longer lies below it. The sections the notes above name now quote these artifacts.
