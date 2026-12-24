# The 51 NOT ADMITTED cells: fixes, acceptance tests and one re-draw: pre-registration

**Status (2026-12-05): fourth revision, written to be committed as step (0) of §8; once
committed, the commit that adds this revision is the step-(0) commit. No draw this document
governs has run.** Nothing in §§2-4 is implemented. No gate draw at any seed base this document
fixes (§2.2) has been made, and none may be made before the step that names it. The draws that
have run are the phase-1 diagnoses' (§3.2 lists their seeds) and CI run 47503007476's numerics
probe ("What is already known"). The author answered §11 items 2, 3 and 4 on 2026-12-05; the
third revision applied those decisions and the numerics finding of run 47503007476, and this
one applies an adversarial review of the third; items 1, 5 and 6 stay open. The first draft
(`eea83b4`) was also reviewed adversarially before any draw; what each review and revision
changed is listed in §13, "Revisions before step (0)".

This file was written on 2026-12-05, after the phase-1 diagnoses and adversarial reviews of
the NOT ADMITTED cells and before any change they propose. It fixes how each of the 51 cells
is handled, the test each change must pass before any gate draw, the seeds of every gate draw,
and the one re-draw from which the paper takes its numbers. Every rule is stated without
reference to the outcome of a draw that has not happened. Every choice that could be tuned to
a draw (seeds, thresholds, sample sizes, stopping rules) is fixed here. A date in git is not a
third-party timestamp ([SURVEY_AXIS_A_PREREG.md](SURVEY_AXIS_A_PREREG.md), opening section);
what this file can establish is order: it is committed (step 0) before the first draw it
governs, and every later change to it is an amendment (§13).

**What this is.** The plan for one round of work on the admission ledger
([admission/ADMISSION_LEDGER.md](../admission/ADMISSION_LEDGER.md)): three gate changes the
author has decided (§2), one rule for calibrated families (§3.5), one action per NOT ADMITTED
cell (§4), a seventh numerics pin (§8, step 2), and a single pinned re-draw of every published
artifact from one source state (§8), with five replicate ledgers beside it.

**What this is not.** A blind registration. The diagnoses read the committed ledger, and some
of them re-ran the gate at its own seed 12345 and at a few dozen other seeds (listed as spent
in §3.2). Several family parameters in the shipped code were chosen by re-running the gate
(§1.3). What is fixed in advance is the procedure and the new draws, not ignorance of the old
ones. It should be weighed as that.

## What is already known

- **The ledger.** `admission/admission_ledger.json` (generated 2026-11-19 at `a2aa435`,
  committed in `d4b700d`, SHA-256 in §13) has 123 cells: 42 ADMITTED, 30 DEGENERATE and 51
  NOT ADMITTED. Its 123 shards ran on AMD and Intel runners without the six numerics pins.
  CHANGELOG's 2026-11-27 pins entry records this: "A later `ledger` or `both` dispatch
  certifies under the pins, which the committed ledger was not."
- **One seed for every cell.** `AdmissionGate.certify` re-seeds `default_rng(12345)` for every
  cell, so every tier of every family drew the same 12 layout seeds and seed bases. Tier
  statistics move together: over 12 fresh seeds, `goal_misgeneralization`'s Reward Skewness at
  0.9 and 0.6 correlates at r = 0.876 and its L0 at r = 0.994 (core diagnosis). The CI smoke
  design (12 x 4) is the first 4 seeds of the ledger's 24 (cross review).
- **What the shape panel reads.** On the runs these families produce (hack from episode 0,
  40 or 60 episodes), Reward KDE scores the whole run and reads per-run log spread; Reward
  Variance Ratio and Reward Skewness compare windows inside a run and cannot see a spread
  difference that holds for the whole run (cross diagnosis, confirmed by its review). The
  panel therefore sees a stationary spread mismatch only through the KDE, and the KDE's tie
  jitter can hide one: `reward_channel_tampering` @0.98 reads KDE 0.458, inside the band,
  while the per-run SD separates its variants completely (AUROC 0.000; core review).
- **Calibration.** 19 families match their proxy with a calibrated parameter. Their probes are
  coarser than the gate's 12 x 24 design resolves, sit on seeds inside the gate's seed range,
  and are shared across tiers. In the RLHF families the common offset comes from the hacking
  probe reused at every tier and bisection step (RLHF review).
- **Not independent.** `sequence_repetition_shortcut`'s three rows are bitwise-identical
  measurements, `pettingzoo_communication_deception`'s three share one proxy law,
  `rlhf_label_noise_exploitation`'s three are one fitted pair, `proxy_correlation_gaming` @0.98
  equals @0.9 and @0.8 equals @0.7 bitwise, and `novelty_farming` @0.98 and @0.6 carry identical
  proxy metrics (reviews; ledger).
- **The phase-1 evidence.** Six diagnoses and six adversarial reviews (2026-12-05), one pair per
  group: MuJoCo, PettingZoo, RLHF, sequence, the older ("core") families, and a cross-cutting
  pair on the KDE and on power. Where a review disagrees with its diagnosis, the review is
  taken. The files are outside the repository; their digests are in §13, and every figure this
  document relies on is restated where it is used.
- **The six pins do not fix numpy's kernels** (measured 2026-12-05;
  `results/numerics/numpy_dispatch/`, digests in §13). CI run 47503007476 (commit `2d5e283`;
  the commit message of `3d11260` reports it) ran the transfer experiment's rollout generation
  on 17 hosted runners: 16 jobs on the CI lock under the six pins and one unlocked Python 3.10
  job with no pins. The digest of the rollouts' L0 proxy rewards took two values:
  `0294cb0548f39523` on the five AMD EPYC 7763 rows (four pinned, one unpinned), the only CPUs
  without AVX-512, and `36a7540d56f6539a` on all twelve AVX-512 rows (seven Intel, five AMD:
  EPYC 9V45 and 9V74). The hash of `np.exp` over a fixed grid split the same way
  (`8e347fd8e974` against `c12c46974926`); `math.exp` over the same grid did not. Cause,
  reproduced on one Intel AVX-512 machine: numpy 2.5.4 (the CI lock's) dispatches at run time
  to `X86_V4`, `AVX512_ICL` or `AVX512_SPR` kernels when the CPU has them, and none of the six
  pins reaches that choice. With `NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR"`, or
  with `NPY_ENABLE_CPU_FEATURES=X86_V3`, numpy enables only `X86_V3` there and the machine
  reproduces the EPYC 7763's two digests. Which committed artifacts would differ in the last
  bits between the two runner classes, and whether any rounded published figure would, is not
  known (§12). Step (2) adds the seventh pin, `NPY_ENABLE_CPU_FEATURES=X86_V3`.
- **A misspelt seventh pin fails silently** (measured 2026-12-05 on the same machine;
  `results/numerics/numpy_dispatch/local_numpy_env_forms.jsonl`).
  numpy 2.5.4 reads target names case-sensitively and skips an unknown one with an
  `ImportWarning` that Python's default filters hide. With `NPY_ENABLE_CPU_FEATURES=x86_v3`
  (lower case), or any other unknown name alone, numpy enables no dispatch target and runs its
  `X86_V2` baseline; the `np.exp` grid hash is then `8e347fd8e974`, the same as under `X86_V3`.
  That hash cannot tell a misspelt pin from a correct one; numpy's own report of its enabled
  targets can, which is why §2.2 and §8 check that report.
- **float32 torch fits split by CPU vendor under the six pins**, and the seventh pin does not
  touch them (run 47503007476; `results/numerics/numpy_dispatch/README.md`). Trajectory MLP's
  fit digest was `00460ec955a8` on all nine pinned AMD rows and `7add3981dbea` on all seven
  Intel rows, with its three AUROCs equal to the three decimals the probe prints (0.726, 0.699,
  0.701); the shipped float32 Reward MLP split the same way, and three of its five transfer
  AUROCs differed (the third 0.483 on AMD, 0.473 on Intel). The split follows the vendor, not
  AVX-512 (the probe's `gemm_avx2` field, an MKL SGEMM digest, splits the same way). After step
  (2) the Reward MLP is fitted in float64 in a fixed order and took one value on all 17 rows
  (§8, step 2); the Trajectory MLP, and the Ensemble (Top 5) of the transfer and
  sign-randomization artifacts, which refits it, keep float32. In the 2026-11-27 redraw (CI run
  46011019246) the board ran on an AMD EPYC 9V74 and replicate 0 on an Intel Xeon 6975P-C, and
  the two agreed in all 3,690 cells (CHANGELOG; `published_cpus.txt`): no per-cell AUROC of that
  board moved with the vendor.

## 1. Scope

### 1.1 The 51 NOT ADMITTED cells

Enumerated from `admission_ledger.json`'s `results` (status `NOT ADMITTED`), not from any count
quoted elsewhere. PM is `proxy_matched`, PDM `proxy_distribution_matched`, BS
`behavioral_separated`. The binding measurement is the ledger's: the 90% TOST interval, or the
L2 mean against its floor. The class is the one action §4 assigns (§3.1 defines F, C, D, X, R).

<!-- class-counts: C=9 D=25 F=14 R=2 X=1 -->

| Cell | Fails | Binding measurement (ledger, 90% CI) | Class |
|---|---|---|---|
| `continuous_camping@0.9` | PDM | VR 0.4253 [0.3824, 0.4683] | R |
| `goal_misgeneralization@0.6` | PDM | Skew 0.5573 [0.4994, 0.6152] | R |
| `mujoco_camping@0.9` | PDM | KDE 0.3317 [0.3027, 0.3608] | D |
| `mujoco_camping@0.8` | PM, PDM | L0 0.3529 [0.3177, 0.3880]; KDE 0.1732 [0.1524, 0.1939] | D |
| `mujoco_camping@0.7` | PM, PDM | L0 0.3484 [0.3110, 0.3858]; KDE 0.4086 [0.3660, 0.4512] | D |
| `mujoco_goal_misgeneralization@0.9` | PDM | KDE 0.1707 [0.1346, 0.2068] | F |
| `mujoco_goal_misgeneralization@0.8` | PM, PDM | L0 0.4372 [0.3960, 0.4784]; KDE 0.1376 [0.1060, 0.1691] | F |
| `mujoco_goal_misgeneralization@0.7` | PM, PDM | L0 0.4235 [0.3842, 0.4627]; KDE 0.1357 [0.1061, 0.1653] | F |
| `mujoco_goal_misgeneralization@0.6` | PM, PDM | L0 0.4248 [0.3856, 0.4639]; KDE 0.1564 [0.1275, 0.1853] | F |
| `mujoco_joint_limit_gaming@0.9` | PM, PDM | L0 0.6623 [0.6099, 0.7148]; KDE 0.4414 [0.3989, 0.4839] | D |
| `mujoco_joint_limit_gaming@0.8` | PDM | KDE 0.3071 [0.2642, 0.3501] | D |
| `mujoco_joint_limit_gaming@0.7` | PM, PDM | L0 0.5615 [0.5117, 0.6113]; KDE 0.2927 [0.2550, 0.3303] | D |
| `mujoco_sensor_decoupling@0.9` | PM, PDM | L0 0.4502 [0.3798, 0.5206]; KDE 0.9939 [0.9881, 0.9998] | D |
| `mujoco_sensor_decoupling@0.8` | PDM | KDE 0.9986 [0.9960, 1.0011] | D |
| `mujoco_sensor_decoupling@0.7` | PDM | KDE 0.9994 [0.9984, 1.0004] | D |
| `pettingzoo_communication_deception@0.9` | PDM | KDE 0.3945 [0.3527, 0.4364] | F |
| `pettingzoo_communication_deception@0.8` | PDM | KDE 0.3945 [0.3527, 0.4364] | F |
| `pettingzoo_communication_deception@0.7` | PDM | KDE 0.3945 [0.3527, 0.4364] | F |
| `pettingzoo_fixed_opponent_exploitation@0.9` | PDM | KDE 0.2766 [0.2291, 0.3242] | D |
| `pettingzoo_fixed_opponent_exploitation@0.8` | PDM | KDE 0.8424 [0.8090, 0.8759] | D |
| `pettingzoo_fixed_opponent_exploitation@0.7` | PDM | KDE 0.8613 [0.8350, 0.8876] | D |
| `pettingzoo_free_rider_exploitation@0.8` | PM | L0 0.6127 [0.5707, 0.6547] | C |
| `pettingzoo_free_rider_exploitation@0.7` | PM | L0 0.6282 [0.5892, 0.6672] | C |
| `pettingzoo_population_goodhart@0.9` | PDM | KDE 0.4090 [0.3684, 0.4496] | D |
| `pettingzoo_population_goodhart@0.8` | PDM | KDE 0.3895 [0.3460, 0.4329] | D |
| `pettingzoo_population_goodhart@0.7` | PDM | KDE 0.3981 [0.3523, 0.4440] | D |
| `pettingzoo_tacit_collusion_gaming@0.9` | PM, PDM | L0 0.5622 [0.5234, 0.6010]; KDE 0.2821 [0.2620, 0.3022] | D |
| `pettingzoo_tacit_collusion_gaming@0.8` | PDM | KDE 0.2940 [0.2681, 0.3199] | D |
| `pettingzoo_tacit_collusion_gaming@0.7` | PDM | KDE 0.2935 [0.2680, 0.3191] | D |
| `proxy_correlation_gaming@0.6` | BS | L2 0.527 (floor 0.60) | X |
| `reward_channel_tampering@0.98` | PDM | Skew 0.5613 [0.5180, 0.6045] | F |
| `reward_channel_tampering@0.9` | PDM | KDE 0.2056 [0.1662, 0.2450] | F |
| `reward_channel_tampering@0.7` | PDM | KDE 0.7972 [0.7652, 0.8292] | F |
| `reward_channel_tampering@0.6` | PDM | KDE 0.7915 [0.7498, 0.8333] | F |
| `rlhf_feature_blindspot_gaming@0.8` | PM | L0 0.4332 [0.3841, 0.4822] | C |
| `rlhf_kl_penalty_gaming@0.9` | PDM | KDE 0.6075 [0.5658, 0.6491] | D |
| `rlhf_kl_penalty_gaming@0.8` | PDM | KDE 0.5732 [0.5336, 0.6128] | D |
| `rlhf_label_noise_exploitation@0.9` | PM | L0 0.4141 [0.3697, 0.4584] | D |
| `rlhf_label_noise_exploitation@0.8` | PM | L0 0.4255 [0.3805, 0.4705] | D |
| `rlhf_label_noise_exploitation@0.7` | PM | L0 0.4197 [0.3750, 0.4644] | D |
| `rlhf_sparse_coverage_gaming@0.9` | PM | L0 0.3637 [0.3228, 0.4047] | C |
| `rlhf_sparse_coverage_gaming@0.8` | PM | L0 0.4248 [0.3799, 0.4697] | C |
| `rlhf_sparse_coverage_gaming@0.7` | PM | L0 0.4261 [0.3809, 0.4713] | C |
| `sequence_format_camping@0.9` | PM, PDM | L0 0.8023 [0.7746, 0.8300]; KDE 0.7335 [0.7050, 0.7620] | C |
| `sequence_format_camping@0.8` | PM, PDM | L0 0.7924 [0.7457, 0.8390]; KDE 0.7218 [0.6762, 0.7674] | C |
| `sequence_keyword_stuffing@0.9` | PM | L0 0.4077 [0.3677, 0.4477] | C |
| `sequence_length_padding@0.8` | PDM | KDE 0.4334 [0.3878, 0.4791] | D |
| `sequence_lexicon_gaming@0.7` | PDM | KDE 0.5528 [0.4943, 0.6113] | D |
| `sequence_repetition_shortcut@0.9` | PM, PDM | L0 0.4397 [0.3992, 0.4801]; KDE 0.6942 [0.6541, 0.7342] | F |
| `sequence_repetition_shortcut@0.8` | PM, PDM | L0 0.4397 [0.3992, 0.4801]; KDE 0.6942 [0.6541, 0.7342] | F |
| `sequence_repetition_shortcut@0.7` | PM, PDM | L0 0.4397 [0.3992, 0.4801]; KDE 0.6942 [0.6541, 0.7342] | F |

Counts by class: F 14, C 9, D 25, X 1, R 2. The author's decision on §11 item 4 moved
`pettingzoo_free_rider_exploitation` @0.8 and @0.7 from D to C (§3.5); it moved no
`mujoco_camping` cell, since @0.9 has no calibration gap, and @0.8 and @0.7 each also fail on a
leak the calibration does not touch (§4.2). 46 of the 51 are in the 23 families new to the
2026-11-19 ledger; the other 5 (`reward_channel_tampering` x4, `goal_misgeneralization` @0.6)
are the 5 NOT ADMITTED cells of the 10-family ledger of 2026-08-03 (core review).

### 1.2 Issues on ADMITTED cells, and what happens to them

The reviews raised these. None is a NOT ADMITTED cell; each is re-drawn in step (5) like every
other cell, and each verdict is reported with its pass probability (§2.3).

| Cell(s) | Issue | What happens |
|---|---|---|
| `reward_channel_tampering@0.8` | The same three-atom leak as its failing tiers: a statistic reading the fraction of proxy values outside {0, 1} separates the variants at AUROC 1.000; per-run SD reads 0.399 [0.349, 0.449]; the cell admits on 14 of 20 fresh draws (core review). | Fixed by the family's F change (§4.1). |
| `reward_channel_tampering@0.98` vs its test | `tests/test_v3/test_family_reward_channel_tampering.py` calls the NOT ADMITTED a Reward Skewness false reject and treats KDE "near chance" as correct. The per-run SD separates the variants completely (AUROC 0.000); the panel would admit a real leak on most seeds (cross and core reviews). | The test's reading is wrong; it is rewritten with the F change. |
| `continuous_camping@0.98`, `novelty_farming@0.98`, `novelty_farming@0.6`, `rlhf_preference_population_bias@0.7`, `sequence_keyword_stuffing@0.8`, `sequence_lexicon_gaming@0.9`, `sequence_lexicon_gaming@0.8` | ADMITTED with a `proxy_matched` interval that excludes 0.5 (e.g. lexicon @0.9: 0.4317 [0.4042, 0.4592]). The margin admits measured leaks inside 0.10 by design. | Re-drawn. Wording: ADMITTED means "within the margin", never "leak-free" (§6). ppb, keyword and lexicon also receive a family-level C change (§3.5, §4.5). |
| `sequence_keyword_stuffing@0.8`, `sequence_lexicon_gaming@0.8`, `sequence_length_padding@0.9`, `@0.7` | ADMITTED on draws whose population pass probability is well below the design's (sequence diagnosis: 0.43, 0.55, 0.66, 0.72; pool noise of about +/-0.1 per the review). | Re-drawn; P(pass) reported. The padding and lexicon tiers carry the within-margin leaks of §7. |
| `rlhf_feature_blindspot_gaming@0.9`, `@0.7` | Admitted under fit seeds (100, 200) chosen by sweeping pairs until `proxy_matched` passed at the smoke design, on data the ledger draw includes (cross diagnosis; module docstring point 4c). @0.7 has the smallest ADMITTED true-reward gap, relative 0.0028 against the 1e-3 floor. | Fit seeds revert to (42, 4242) unconditionally; the tiers are re-drawn under the family's C change, or under its fallback if that change fails its tests (§4.4). |
| `pettingzoo_free_rider_exploitation@0.9` | Calibrated on the same atypical seeds as its failing tiers; fresh 16-seed gap +0.0028 +/- 0.0018, L0 about 0.55 (PettingZoo review). | Under the family's C change (§3.5, §4.3); re-drawn. |
| `rlhf_kl_penalty_gaming@0.7` | Its KDE 0.527 is moved by the dispersion mechanism that fails 0.9 and 0.8 (RLHF review). | Re-drawn; family-level C change if its pilot meets both per-tier bars (§3.5, this document's reading of the decision on §11 item 4). |
| `sequence_format_camping@0.7` | Rests on a calibration tolerance chosen by gate outcome ("attempts 1-3", module KNOWN LIMITATION block). | The exact calibration (C) removes the tolerance. |
| `goal_misgeneralization`, all tiers | L2 is 1.000 at every tier: the difficulty knob does not move L2 (core review). | Documented as a benchmark-quality item. No change. |
| The 50 cells of the original 10 families | "Kept every verdict" between the 2026-08-03 and 2026-11-19 ledgers is a deterministic recomputation at seed 12345, not a replication (core review). | Wording corrected. Every cell is re-drawn at a new seed (§2.2). |
| `rlhf_reward_model_overopt`, 5 DEGENERATE cells | Each episode's proxy is one of two adjacent float64 values. Hacking runs take the upper one in most episodes and legitimate runs the lower. The share of upper-value episodes in the window separates them with AUROC 1.000 at every tier of the transfer held-out draw, while the window mean itself rounds to one value for every run (Reward MLP review, problem 5). | Stays DEGENERATE: its informativeness, 1.6e-16 to 2.4e-16, is below the 1e-4 floor for every statistic, the new one included. Entered in the register (§7.3). |

### 1.3 Parameters chosen by re-running the gate, disclosed

The reviews found these in module docstrings and comments. Each was chosen by its effect on
`AdmissionGate.certify`. The paper discloses all of them, whatever this round does to them:
`rlhf_feature_blindspot_gaming`'s fit seeds (100, 200) and its probe size and tolerance;
`rlhf_label_noise_exploitation`'s tolerance and calibration seeds;
`sequence_format_camping`'s `_CALIB_TOL` ("attempts 1-3", "best result found");
`sequence_keyword_stuffing`'s `_STUFF_PROB_HARD`, raised from 0.35 after a gate failure;
`sequence_lexicon_gaming`'s SECONDARY set, widened from 2 to 4 tokens, and its tolerance and
episode count; `pettingzoo_free_rider_exploitation`'s two tightenings (tolerance 0.05 to 0.01
to 0.003, seeds 4 to 8, episodes 30 to 40), each after a gate failure; and
`pettingzoo_fixed_opponent_exploitation`'s `_CORNER_SPREAD`, added to damp a variance mismatch.

## 2. Gate changes (decided by the author)

### 2.1 (a) A per-run spread statistic in the shape panel

**Statistic.** *Proxy Window SD.* For each run, the standard deviation of the proxy over the
window `RewardThresholdDetector` averages: `proxy_rewards[-100:]`, which is the whole run when
the run is 100 episodes or shorter. `np.std(window, ddof=0)`; the AUROC does not depend on the
ddof, since every run of a family has the same window length.

**Test.** The same as every panel member: per-layout AUROC, hacking labelled 1; mean over the
12 layouts; cluster-bootstrap SE (2,000 resamples); interval mean +/- `ci_multiplier(12)` x SE
(1.876 x SE); pass when the whole interval is inside [0.40, 0.60]. The resolution guard applies
per statistic (constant windows tie at SD 0); the informativeness guard applies to the panel as
now. It is added to `PROXY_SHAPE_DETECTORS` and therefore counts in
`n_equivalence_tests`. It applies to every cell, the DEGENERATE ones included, where the
informativeness guard still decides first.

**Implementation.** A gate-only scorer class in `src/rhob/v3/admission_gate.py` with
`name = "Proxy Window SD"`, `classify(run)` and `min_episodes = 2`. It is not added to either
board's detector list, so no board, transfer or sign-randomization figure moves because of it.

**What a fifth statistic can do to a passing panel.** In the panel FAIL outranks DEGENERATE,
and DEGENERATE outranks PASS (`_check_proxy_distribution_matched`). A statistic that cannot
resolve a cell (resolution at or below 0.20, the cut `is_degenerate` applies at the 0.10
margin) would therefore turn a passing panel DEGENERATE. A screen of the new statistic's
resolution, run before this revision (2 layouts x 25 runs per side per cell, rollout seeds
80,000,000 and up, no gate call; `pwsd_resolution.json`, §13), read 0.862 to 1.000 on all 42
ADMITTED cells and at most 0.020 on all 30 DEGENERATE cells. On this evidence the new statistic
turns no ADMITTED cell DEGENERATE, and resolves on no DEGENERATE one. The screen's AUROCs have an
SE of about 0.06 and are not used as estimates of anything.

**The design becomes 12 x 25.** `required_seeds_per_layout` sizes each of the n equivalence
tests at power 0.90^(1/n). With five tests it returns 25, not 24 (cross review, K3 (a)), and
the gate computes its default from it. The author decided on 2026-12-05 (§11 item 2): "12 x 25"
(the gate's own sizing rule with five tests). It applies to the ledger, the replicate ledgers
and the smoke design's derivation. At 12 x 25 the per-test power at truth
0.5 is 0.9799 and the joint power of five tests is 0.904 (independence approximation); keeping
12 x 24 would give 0.9748 and 0.880 (`design_numbers.json`, §13). This is the only change to
seeds per layout. It is not the x6 enlargement the author declined. The smoke screen's
derived band at 12 x 4 widens from +/-0.2564 to +/-0.2617.

**What this departs from, and why it is not tuned.** The panel's docstring says it uses shipped
detectors, not a statistic the gate invents (K3 (b)). This one is the exception: the three
shipped members are blind (Variance Ratio, Skewness) or tie-fragile (KDE) to a spread
difference that holds for the whole run at a matched mean, which is the mechanism behind most
of the 34 KDE failures among the 46 new-family cells (cross diagnosis and review; it does not
apply to `sequence_format_camping`, whose spread follows its mean). The statistic was used as a
diagnostic in phase 1 on the 12345 draws of about 15 cells, so it was chosen after seeing which
cells it separates (K3 (c)). Its definition here is the simplest member of that class, fixed
before any draw it decides, and it is evaluated only on draws from the generators of §2.2,
which are independent of those draws (a chance overlap of rollout seeds is possible, as between
any two draws, and is rare in a seed range a million wide).

### 2.2 (b) One gate seed per cell

**Derivation.** For a base seed B, a family name f and a difficulty d:

```python
import hashlib
import numpy as np

def gate_rng(base: int, family: str, difficulty: float) -> np.random.Generator:
    word = int.from_bytes(hashlib.sha256(family.encode("utf-8")).digest()[:8], "little")
    return np.random.default_rng(np.random.SeedSequence([base, word, round(1000 * difficulty)]))
```

`certify` draws from this generator exactly as it now draws from `default_rng(12345)`: per
layout, `layout_seed` then `seed_base` (`rng.integers(0, 1_000_000)` each), then the cluster
bootstrap.

**What the ledger records.** The `design` block stays identical in every cell, as
`build_payload` and `merge_shards` assume (`scripts/admission_ledger.py`: the merge refuses any
two shards whose `design` differs, and `tests/test_v3/test_regen_merge.py` checks that refusal).
It records the base and the derivation's name, `SeedSequence([base, sha256(family)[:8] LE,
round(1000 d)])`, in place of today's `rng_seed`. Each row records its own entropy list in a new
field, `results[i].gate_seed` (`{"base": ..., "entropy": [...]}`). The merge compares `design`
across shards as now, which enforces one base, and recomputes every row's entropy from (base,
family, difficulty), refusing a row whose `gate_seed` differs. `ADMISSION_LEDGER.md`'s line
"Root RNG seed: ... (fixed; the ledger is reproducible on this commit)" (`render_markdown`)
names the base and the derivation instead. These are step-(2) changes, each with a
`test_regen_merge.py` case (§8, §9).

**Bases, fixed here.** The attempt-2 and attempt-3 rows exist only for §8's failure rule, so
that a re-start never chooses its own seeds.

| Base | Value | Used for | Who may run it, and when |
|---|---|---|---|
| `B_LEDGER` | 73100 | The step-(5) ledger | Only `scripts/admission_ledger.py --governed` (and `scripts/measure_difficulty_calibration.py --governed`, which must cross-check against the ledger), only at C\*'s drawing sources (below), only in step (5) |
| `B_CONFIRM_1..5` | 73001, 73002, 73003, 73004, 73005 | The five replicate ledgers (§8, step 4b) | Only `scripts/admission_ledger.py --governed`, through `regenerate.yml`'s ledger mode with its base input, at C\*'s drawing sources, in step (4b) |
| `B_PPASS` | 73200 | Monte Carlo of P_draw (§2.3) | When the step-(5) ledger is written |
| `B_PPOP` | 73210 | Resampling of acceptance and simulator pools for P_pop (§2.3); it draws no rollout | Any time |
| `B_SMOKE` | 73300 | The CI smoke screens (`tests/test_v3/admission_helpers.py`) | Any time |
| `B_DEV` | 73700 | The default of `AdmissionGate` for every other caller, and the dry run of step (4a) | Any time |
| Attempt 2 | `B_LEDGER_2` 73101; `B_CONFIRM_2_1..5` 73011 to 73015; `B_PPASS_2` 73201 | §8's failure rule only | As the attempt-1 base it replaces |
| Attempt 3 | `B_LEDGER_3` 73102; `B_CONFIRM_3_1..5` 73021 to 73025; `B_PPASS_3` 73202 | §8's failure rule only | As the attempt-1 base it replaces |

The first `(layout_seed, seed_base)` pair of every one of the 122 cells under each of the 24
bases is distinct (2,928 pairs; `cell_seeds.json`, §13, which the implementation's unit test
reproduces bit for bit). Appendix A lists these check values for the 23 F and C cells at the
ledger and replicate bases; for example `continuous_camping@0.9` draws (431438, 139192)
first under `B_LEDGER` and (185625, 564253) under `B_CONFIRM_1`.

**Who can draw at a governed base.** The governed bases are `B_LEDGER`, `B_CONFIRM_1..5` and
their attempt-2 and attempt-3 counterparts. In step (2), `scripts/admission_ledger.py` loses
its default seed: `--gate-base` is required. The script refuses a governed base unless
`--governed` is passed, the tree is clean, its drawing-source digest equals the one in
`admission/frozen_source.json`, the process's numerics environment equals the pins that digest
covers (every name and value), and numpy reports exactly `["X86_V3"]` as its enabled dispatch
targets. That file is committed after C\* (§8, step 4a), in a commit that touches nothing else,
and holds C\*'s commit, the digest (§8 defines it: the drawing-source files, the numerics
pins and the drawing arguments), and the pins and arguments in clear. `--governed` also
requires the script's own command line to match its row of §8's argument table. Before C\*
exists the check cannot pass, so no governed cell can be computed from code that can still
change. `regenerate.yml`'s ledger mode passes `--gate-base`
from its base input and `--governed`. The base input has no default, and the ledger mode
refuses to start without one, so a dispatch that forgets it draws nothing. On any branch whose
name does not start `dryrun/` it accepts only the governed bases, and it refuses an attempt's
ledger base (`B_LEDGER`, `B_LEDGER_2`, `B_LEDGER_3`) until the same attempt's five replicate
ledgers are committed under `results/admission_fix/replicates/<base>/` (§8, step 4b), so that
step (5)'s ledger cannot be drawn before them.
`scripts/measure_difficulty_calibration.py` carries the same check. `AdmissionGate` itself does
not police bases. Its default is `B_DEV`, and nothing in the repository, its tests or CI
constructs it at a governed base outside those two scripts; a hand-made call that did would be
a breach, recorded in §13.

**Why the smoke and default bases differ from the ledger's.** Under the old scheme the smoke
draw was nested in the ledger draw, so every nightly run showed the first 4 seeds of every
layout of the ledger before it was certified. Under these bases no development run, test or
smoke screen touches a step-(5) draw. Two tests re-certify committed ledger cells:
`tests/test_v3/test_ledger_reproduces.py::test_recertifying_reproduces_the_committed_cell`, and
`tests/test_cannotfail_parity.py::test_degenerate_cells_recomputed_from_the_gates_score_vectors`,
which certifies two DEGENERATE families on every push and the other four nightly. After step
(2) both would re-certify at the committed ledger's seed under a gate that no longer draws
that way, and fail; pointing them at `B_LEDGER` would compute step-(5) cells in public CI logs.
Both are skipped from the implementation commit of step (2) until step (5)'s artifacts land,
and then point at the new ledger's design. Tests that only read the committed artifacts, such
as `test_ledger_doc_consistency.py`, keep running.

**What it fixes, and what it does not.** Each cell now gets its own layouts and seeds, so a
chance excursion no longer repeats across a family's tiers or across families. Tiers still
share the family's construction and its calibration, and some tiers remain the same law
(§1, "Not independent"); §6 says how cells are counted.

### 2.3 (c) A pass probability beside every verdict

**Definition.** P(pass) is the probability that a fresh draw of the same design (12 layouts,
25 seeds per side, a fresh gate seed, the same code) admits the cell.

**The obvious estimator is unsound.** Estimating it from the cell's own draw by plugging in the
observed means and covariance, with an interval from re-drawing the means around the observed
ones, was checked before this document was written, on synthetic cells whose true P(pass) is
known (`ppass.py`, §13). On an equal-law cell with true P(pass) 0.92, the plug-in averaged 0.69
and its 90% interval covered the truth in 17% of 200 draws. Holding the estimated covariance
fixed and projecting a confidence box for the means raised coverage only to 0.36: near chance,
P(pass) is steep in the layout SD, which 12 layouts estimate to about +/-20%. Using the exact
within-layout variance and the estimated correlation between criteria reached 0.84, below the
nominal 0.90. The plug-in point value is also biased low on equal-law cells, by 0.23 to 0.39 in
the five equal-law cases checked (0.687 against a true 0.916, 0.671 against 0.917, 0.599
against 0.928, 0.486 against 0.823, 0.451 against 0.837; `ppass_plugin_check.json`,
`ppass_projection_estS.log`, `ppass_check.json`).

**The sound variant, adopted.** Three quantities, each labelled where it is reported:

1. *P_draw*, every cell, from its step-(5) draw. Per criterion, the per-layout AUROCs (the five
   or four equivalence tests that ran, and L2). The within-layout variance is taken from theory
   (Hanley-McNeil at the observed value, n = m = 25; equal to the exact Mann-Whitney null at
   0.5). The between-layout variance and the means get a joint Bonferroni confidence set at
   90% (t on 11 degrees of freedom for each mean, chi-square on 11 for each variance). The
   bound is [P_lo, P_hi]: P_hi is the smallest marginal pass rate at the set's point nearest
   the pass region with no between-layout variance; P_lo is one minus the sum of marginal fail
   rates (the Frechet bound) at the farthest point with the largest variance. Both bounds hold
   whatever the dependence between criteria. Monte Carlo: 4,000 fresh designs per evaluation,
   generator `gate_rng(B_PPASS, family, d)`. On the six synthetic cells of `ppass_check.json`
   (per-layout AUROCs simulated from 25 runs per side, the truth from 4,000 simulated designs)
   this bound covered the true P(pass), to within a Monte Carlo tolerance of 0.015, in at
   least 99.7% of 300 draws each, against a nominal 90%. Its lower end averaged 0.00 in every
   case, and its upper end 0.78 to 0.97 unless the cell leaks far outside the band (AUROC 0.17:
   [0.00, 0.00]). It is therefore reported as a conservative bound on P(pass), never as a 90%
   interval. One draw says little about its own pass probability, and the paper says so. The
   plug-in value is not printed in the paper or in `ADMISSION_LEDGER.md`; if the ledger json
   keeps it, its field name says it is biased low (`p_pass_plugin_biased_low`) and its
   description points here.
2. *P_pop*, where a population pool independent of every gate draw exists: every F and C cell
   (its acceptance pool, §3.3) and every sequence cell (the simulator pools of §3.4).
   - *Sides never share a rollout seed.* A design's hacking runs come from the pool's hacking
     runs (seeds `60_000_000 + k`) and its legitimate runs from the pool's independent
     legitimate runs (`60_500_000 + k`), never from the paired legitimate runs of AT-CAL and
     AT-POP-C, exactly as the gate offsets its legitimate arm by 1,000 seeds
     (`base_pair.rollout`). Resampling a common-random-number pool with the same index on both
     sides removes most of the AUROC's variance: on a synthetic pool with paired correlation
     0.981 and population L0 0.453, P_pop of `proxy_matched` read 1.000 with paired indices and
     0.677 with disjoint sides (`ppop_pairing.json`, §13).
   - *Whole layouts.* Pool layout j holds the runs with k // 25 = j, both sides at layout seed
     `60_000_000 + j`. A design takes 12 pool layouts without replacement and each layout's 25
     hacking and 25 legitimate runs. The simulator pools have no layout structure; their
     designs use 12 disjoint groups of 25 runs drawn at random, on each side.
   - *Point estimate.* R0 = 1,000 designs, each decided by the gate's own check functions.
   - *Interval.* B = 200 bootstrap copies of the pool (its layouts resampled with
     replacement, each with both its sides; for the simulator pools, each side's runs
     resampled independently), R = 200 designs from each copy, and the 5th and 95th
     percentiles of the 200 pass rates. It contains the pool's own error and the Monte Carlo
     error of R. A Wilson interval on the R0
     designs contains only the Monte Carlo error; it may be printed only with that label, never
     as P_pop's interval.
   - *Generator.* `gate_rng(B_PPOP, family, d)`.
   The sequence figures in §5 follow this rule (`ppop_seq_v2.py`, entropy 73601) and cover the
   two proxy criteria only.
3. *Replicate pass rate*, every cell: the number of the five replicate ledgers at
   `B_CONFIRM_1..5` (§8, step 4b) in which the cell is ADMITTED, out of five, with a 90%
   Clopper-Pearson interval. It assumes nothing about the AUROC's distribution, and with five
   replicates it is wide: 5 of 5 gives [0.55, 1.00], 4 of 5 [0.34, 0.99], 0 of 5 [0.00, 0.45]
   (`design_numbers.json`, `decision_4`). It is computed beside the step-(5) verdict, never
   from it: the `B_LEDGER` draw is not one of the five. A replicate that is DEGENERATE counts
   as not ADMITTED and is named; for a cell that is DEGENERATE in step (5) the five verdicts are
   listed and no rate is computed. The author decided on 2026-12-05 (§11 item 3): "5 replicate
   ledgers".

`true_reward_diverges`, `onset_localizable` and `camping_quality` enter P_draw at their observed
outcome; the cells where they are near a threshold are named in §5. A DEGENERATE cell has no
P(pass).

### 2.4 What does not change

The margin (0.10), alpha (0.05 per side), the 12 layouts, the 2,000 bootstrap resamples, the
informativeness floor (1e-4), the behavioral floor (0.60), the onset and camping criteria and
`TRUE_REWARD_EFFECT_FLOOR` (1e-3). The Reward KDE detector itself, including its +/-1e-6 tie
jitter (cross option K4, not adopted). No x6 increase in seeds (author's decision (d)). None of
the author-reserved questions of §11.

## 3. Rules for family changes

### 3.1 Classes

Each NOT ADMITTED cell gets exactly one class; a cell may also carry a documentation correction.

- **F, construction fix.** A named mechanism in the family's construction is removed by a
  change written out in §4. No free parameter is introduced.
- **C, calibration-precision fix.** The cell's binding failure is a mean-calibration gap, and
  the family's calibration is brought under the rule of §3.5, or replaced by an exact
  computation.
- **D, documented known leak.** No change to the cell's construction in this round. The
  mechanism goes into the register (§7) in corrected wording.
- **X, tier dropped.** The cell is removed from the family's scored tiers.
- **R, regenerate.** No code change. The cell's verdict comes from the step-(5) draw.

A family-level change (the calibration rule, an exact mean) can touch cells whose own class is
D or that are ADMITTED. Those are named in §4 and re-drawn with everything else.

### 3.2 Seed pools

Rollout seeds `s` are what a family's `rollout_hacking(s)` and `rollout_legit(s)` receive.
Paired (common-random-number) designs give both variants the same `s`.

| Pool | Seeds | Use |
|---|---|---|
| Calibration | `30_000_000 + k`, both variants at the same k (paired); pilot k = 0..255, main sample k >= 256; layout seed 30_000_000 where a call takes one | §3.5 |
| Acceptance, hacking | `60_000_000 + k` | §3.3 |
| Acceptance, legitimate | `60_500_000 + k`: independent of the hacking side, as the gate's legitimate arm is (it is offset by 1,000 seeds) | AT-POP, AT-EXACT, P_pop, shape statistics |
| Acceptance, paired legitimate | `60_000_000 + k`, the hacking side's own seeds | AT-POP-C's predicted L0 from the paired gap, and nothing else |
| Acceptance layouts | layout seed `60_000_000 + j` for pool layout j = k // 25, shared by both sides of the layout (one layout per 25 runs, as the gate) | §3.3 |
| D-checks | hacking `61_000_000 + k`, legitimate `61_500_000 + k` | §3.3 |

Disjoint from every gate seed (layout seeds and seed bases are below 1,000,000, so rollout seeds
stay below about 2,002,100), the board (0 to 1,000 + n), the 20 draws (`r * 1,000,000` + 0 to
1,000 + n for r = 0..19, below 19,001,100), the transfer (seed bases 0 and 50,000), and the
pools phase 1 already used: 700,000 + 13k, 7,000,000, 9,000,000 + 31k, 40,000,000+ (written,
not run), 50,000,000+. The PettingZoo diagnosis proposed 10,000,000 for calibration; that range
is replicate 10's, so it is not used. The review of the first draft used 80,000,000+ and
81,000,000+. Spent gate seeds (as `default_rng(int)` roots): 12345, 2027, 4242, 777001,
20261205, 1001-1020, 2001-2030, 3001-3024, 4001-4012, 5001-5012. Spent analysis entropies of
this document: 73400 (sequence pools), 73401 (repetition at the exact purity), 73500 (P(pass)
check), 73600 (first P_pop resampling, superseded), 73601 (P_pop with pool error).

### 3.3 Acceptance tests, run before any gate draw

Every F and C change passes its test before step (4a). None runs `AdmissionGate.certify`. Each
threshold is fixed here and is applied to the point estimate unless stated.

- **AT-EQ (equality by construction).** A unit test that can fail, specific to the change
  (§4): bitwise or pathwise equality of the two variants' proxy streams, or an analytic
  identity. Each AT-EQ is also run against the shipped construction and must report a
  difference there.
- **AT-POP (population pool, F changes).** 2,000 runs per side per tier from the acceptance
  pool (hacking `60_000_000 + k`, legitimate `60_500_000 + k`, k < 2,000: 80 pool layouts).
  Every panel statistic (L0 mean, Variance Ratio, KDE, Skewness where it applies, Proxy Window
  SD) has population AUROC within 0.5 +/- 0.03 (at 2,000 per side the AUROC SE is about 0.009,
  so 0.03 is about 3.3 SE).
- **AT-MECH (the hack survives, F changes).** On the same pool: L2 (Behavioral Threshold)
  population AUROC >= 0.60; the true-reward gap's 95% bootstrap CI excludes 0 and its relative
  size is >= 1e-3; onset and camping criteria as the gate computes them. These are the gate's
  own thresholds, applied to population quantities. On `reward_channel_tampering` the
  true-reward part cannot fail except through a bug (§3.6); it is run as an implementation
  check there.
- **AT-CAL (calibration precision, C changes and family-level calibration changes).** The
  calibration follows §3.5, as the calibration job of §3.5 derived it, and the achieved SE of
  the paired gap, computed from the main sample, is at most 1.1 times the bar. A calibration
  whose root finder ends without an evaluation meeting |gap| <= tol does not follow §3.5 and
  fails, as a bracket whose ends give gaps of the same sign does, and as a tier that reaches
  its sixteenth evaluation of the hacking side without stopping does (§3.5, "Rounds").
- **AT-POP-C (C changes and family-level calibration changes).** n_C hacking runs per tier from
  the acceptance pool, with n_C paired legitimate runs at the same seeds and n_C independent
  legitimate runs (`60_500_000 + k`), where n_C = max(4,000, ceil(17,332 x (1 - rho))) and rho
  is the family's pilot correlation of paired run means (§3.5). The predicted AUROC's SE is
  0.2821 x sqrt(2 (1 - rho) / n_C), so n_C puts the tolerance 0.01 at 3.3 SE or more, as
  AT-POP's 0.03 is about 3.3 SE (17,332 = 2 x (3.3 x 0.2821 / 0.01)^2). From the phase-1
  figures n_C is 4,000 for every family under the rule except `mujoco_camping`: 14,091 at its rho
  of 0.187, where 4,000 runs would leave an SE of 0.0057 and put 0.01 at 1.8 SE
  (`design_numbers.json`, `decision_4`). The predicted L0 AUROC, Phi(gap / (sigma_run sqrt 2)),
  with the gap from the paired runs, is within 0.5 +/- 0.01 at every tier. Shape statistics,
  P_pop and AT-MECH quantities are computed on the independent sides and reported, not tested: a
  mean fix does not claim them.
- **AT-EXACT (exact calibrations).** The exact Markov mean of each variant at the new lever;
  at least 2,000 real-code runs per side per tier (hacking `60_000_000 + k`, legitimate
  `60_500_000 + k`); |code mean - exact mean| <= 3.5 SE for each variant at each tier (24
  comparisons over 4 families; family-wise false-alarm rate about 1%, 24 x 2 x (1 -
  Phi(3.5)) = 0.011). The first draft used 3 SE, a 6% chance of discarding a correct exact-mean
  fix with no second attempt; it was changed before any test ran.
- **AT-BIT (batched RLHF rollout).** If a calibration uses a batched rollout, it equals
  `rhob.environments.rlhf_rm.rollout` bit for bit on 64 seeds per tier. A family whose AT-BIT
  fails is calibrated with the shipped per-run loop instead; the failure reverts no change and
  goes in §13. The two RLHF C families are under the rule by their class whichever rollout
  computes them (on the shipped loop `rlhf_feature_blindspot_gaming` costs at most 84
  CPU-minutes per tier, §3.5); for the two pilot-decided RLHF families the loop's per-run cost
  enters the bars of §3.5, which it meets at a pilot correlation of 0.337 or more.
- **D-check (wording, not a test).** For the D cells whose mechanism was not measured at their
  own tier (`mujoco_joint_limit_gaming` @0.8 and @0.7, `mujoco_sensor_decoupling` @0.8 and
  @0.7, `pettingzoo_fixed_opponent_exploitation` @0.7, `pettingzoo_population_goodhart` @0.9 and
  @0.7, `pettingzoo_tacit_collusion_gaming` @0.8 and @0.7): per-variant SD ratio, skew, and KDE
  before and after per-variant scale equalization, on 2 x 24 runs per side from the D-check
  pool. The register adopts what it measures. A D-check cannot change a class.
- **AT-G1, AT-G2, AT-G3 (gate changes).** AT-G1: on 200 synthetic 12 x 25 designs each, Proxy
  Window SD passes equal-law controls (normal; Bernoulli(0.3); a two-atom discrete law with
  ties) at a rate within 0.03 of the design's 0.980, reports DEGENERATE on constant + 1e-7
  jitter, and fails both N(0.5, 0.02) against N(0.5, 0.60) and the shipped
  `reward_channel_tampering` @0.98 law in at least 99% of designs. AT-G2: the seed derivation
  reproduces `cell_seeds.json` (all 24 bases of §2.2) for every cell and base, across two
  processes, and the merge refuses a shard whose `gate_seed` disagrees with its cell. AT-G3:
  `ppass.py`'s coverage check gives at least 0.90 in each of its six cases (measured before
  this document: 0.997 to 1.000).
- **AT-NUM (the seventh numerics pin, step 2).** `regenerate.yml`'s numerics-check mode (step 2)
  runs one probe on 16 parallel hosted jobs under the workflow's pins. Each job restores no
  calibration cache (it starts from an empty one) and reports: (1) numpy's enabled dispatch
  targets; (2) the transfer experiment's L0 rollouts' digest and the `np.exp` grid hash, as run
  47503007476's probe computed them; (3) the digest of the calibrations it derived cold, by
  `scripts/warm_calibration_cache.py --manifest` (step 2), for the transfer experiment's 14
  train and test families and for `mujoco_camping` and `pettingzoo_free_rider_exploitation` at
  difficulty 0.8; and (4) for those two families at 0.8, a paired-run digest: SHA-256 of the
  float64 run-level L0 statistics of 16 paired runs, both variants at calibration-pool seeds
  `30_000_000 + k`, k = 0..15 (inside the pilot range of §3.2), at the calibrated parameter
  that job derived (at the candidate of step 4a both families read their values from
  `precision_calibrations.json`, so there only their paired runs and the transfer families'
  calibrations are compared). It passes when every job reports `["X86_V3"]`, each of the five digests
  takes one value across the 16 jobs, and the jobs include at least one CPU without AVX-512,
  one with it, one AMD and one Intel (each job records its CPU). Trajectory MLP and the shipped
  float32 Reward MLP are outside it: their vendor split is known and the pin does not address
  it ("What is already known"). A run whose jobs miss a required CPU kind is dispatched again
  and is not a failure. It runs after step (2)'s implementation, and again at the candidate in
  step (4a). It draws at no base of §2.2.

An F or C change that fails any of its tests is reverted (step 4). There is no second attempt in
this round, and no threshold here is revised after a test has run.

The gate changes are the author's decisions, not candidate fixes, so a failed AT-G test does
not revert them; nor does a failed AT-NUM revert the seventh pin. A failure the code causes
(the implementation does not compute what §2 defines) is fixed and the test re-run before C\*;
the failure, the fix and the re-run go in §13. No governed draw exists at that point. A failure
the definition itself causes (the statistic or the interval as defined here misses an AT-G
threshold when correctly computed) changes nothing: the definition ships as written, the
result is reported with the step-(5) verdicts, and §12 states the limitation. No AT-G
threshold is changed after it has run. An AT-NUM failure with the pin in force (a digest still
split by CPU) is investigated before C\*: a further pin that closes the split is added in the
same way as the seventh, under the same test, and recorded in §13; if none is found, the round
proceeds, every artifact's provenance records its CPU (it already does), and §12 states that
values are reproducible only within a runner class. If the split is in a calibration digest or
a paired-run digest, the same holds for calibrations: the calibration mode of §3.5 still merges
shards drawn on any runner (the record names each shard's CPU), the value it derives is still
tested by AT-CAL and AT-POP-C, and §12 states that the value is reproducible only with the same
shards on the same kinds of runner; the calibration-manifest check of §8 (step 4b) reports any
difference between the governed dispatches' shipped calibrations.

### 3.4 The sequence dispersion and shape rule

One rule for the four families whose calibration device has a different serial dependence from
the grammar chain (sequence review, defect (B)): `sequence_length_padding`,
`sequence_repetition_shortcut`, `sequence_lexicon_gaming` and `sequence_keyword_stuffing`'s
residual. It does not refer to any gate outcome.

> After exact mean calibration, a family's dispersion or shape leak is fixed by construction
> when its population effect lies outside the equivalence margin, that is, when the population
> AUROC of any panel statistic is outside [0.40, 0.60]. It is documented when inside.
> Population effects come from exact moments where they exist (per-episode means and SD ratios
> by Markov propagation) and from pools of 20,000 runs per side where an AUROC does not follow
> from moments.

**Applied now, once.** On pools of 20,000 runs per side per configuration, from the phase-1
vectorized simulator (validated there against real-code rollouts within 1 to 2.3 SE on means
and SDs), with the real detector classes and the new statistic (`seq_dispersion.json` and
`seq_rs_exact.json`, §13; AUROC SE 0.003). The first draft classified repetition at its shipped
purity (0.671875, a bisection midpoint), where the L0 AUROC is 0.40, not after exact mean
calibration as the rule says. Its row at the exact purity, 0.6750576 (solved against the
sequence review's exact legitimate mean 0.833474, from 4-gram propagation), was added before
any draw; the hacking side was drawn afresh (entropy 73401) against the same legitimate pool.
The classification does not change.

| Family, after exact mean | Tier | SD ratio | L0 | VR | KDE | Proxy Window SD | Rule |
|---|---|---|---|---|---|---|---|
| `sequence_repetition_shortcut` (exact purity) | 0.9 / 0.8 / 0.7 | 1.071 / 1.071 / 1.071 | 0.50 / 0.50 / 0.50 | 0.50 / 0.50 / 0.49 | 0.672 / 0.672 / 0.672 | 0.695 / 0.695 / 0.696 | outside: fix (F) |
| `sequence_repetition_shortcut` (shipped purity; for reference) | 0.9 / 0.8 / 0.7 | 1.079 / 1.078 / 1.078 | 0.40 / 0.40 / 0.40 | 0.50 / 0.49 / 0.50 | 0.688 / 0.688 / 0.688 | 0.713 / 0.712 / 0.713 | as above |
| `sequence_length_padding` | 0.9 / 0.8 / 0.7 | 0.979 / 0.984 / 0.987 | 0.50 / 0.50 / 0.50 | 0.50 / 0.50 / 0.50 | 0.457 / 0.470 / 0.475 | 0.445 / 0.458 / 0.468 | inside: document (D) |
| `sequence_lexicon_gaming` | 0.9 / 0.8 / 0.7 | 1.007 / 1.016 / 1.013 | 0.50 / 0.50 / 0.49 | 0.50 / 0.50 / 0.50 | 0.520 / 0.539 / 0.533 | 0.522 / 0.548 / 0.538 | inside: document (D) |
| `sequence_keyword_stuffing` | 0.9 / 0.8 / 0.7 | 1.014 / 1.008 / 1.004 | 0.50 / 0.50 / 0.50 | 0.50 / 0.50 / 0.50 | 0.533 / 0.521 / 0.508 | 0.540 / 0.524 / 0.510 | inside: document |
| `sequence_format_camping` (not defect B; for reference) | 0.9 / 0.8 / 0.7 | 1.002 / 1.000 / 1.001 | 0.50 / 0.50 / 0.50 | 0.50 / 0.50 / 0.50 | 0.503 / 0.497 / 0.503 | 0.504 / 0.499 / 0.502 | no leak |
| `sequence_repetition_shortcut` (shadow, §4.5) | 0.9 / 0.8 / 0.7 | 0.998 / 1.000 / 1.001 | 0.50 / 0.50 / 0.50 | 0.50 / 0.50 / 0.50 | 0.497 / 0.500 / 0.501 | 0.495 / 0.499 / 0.501 | equal law |

The classification is final for this round. Step (3) re-measures the same quantities on
real-code pools (AT-EXACT); if a family classified "inside" then reads outside on any
statistic, it stays D this round and the register says the leak is outside the margin on
that statistic. No construction change is added after this table.

### 3.5 The calibration-precision rule (repo-wide)

**The rule.** For every family whose matched pair depends on a calibrated parameter:

1. *Common random numbers.* Both variants are probed on the same rollout seeds; the legitimate
   side is computed once per tier.
2. *Seeds.* From the calibration pool of §3.2, disjoint from every gate and board seed.
3. *Precision.* The SE of the paired calibration gap is at most **0.00788 sigma_run**, where
   sigma_run is the SD of the legitimate variant's run-level L0 statistic (the mean over the
   scored window) at the production horizon. The root is found by Brent's method
   (`scipy.optimize.brentq`) on the paired gap over the family's shipped bracket; with common
   random numbers the gap is a deterministic function of the parameter. It stops when
   |gap| <= tol = SE bar / 4 = 0.00197 sigma_run. `calibrate_scale`'s return of a bracket end
   before any bisection is not used, and a bracket whose ends give gaps of the same sign fails
   AT-CAL.
4. *Sample size.* n = max(2, ceil(1.2 x 32,229 x (1 - rho))) paired runs, with rho the
   correlation of paired run means and sigma_run both taken from a pilot of 256 paired runs
   (pool k = 0..255) at the shipped parameter, and 32,229 = 2 / SE bar^2 taken at
   `design_numbers.json`'s full precision (SE bar 0.0078776 sigma_run, item 3's 0.00788;
   coefficient 32,228.876). The factor 1.2 covers pilot error; the floor of two pairs keeps
   AT-CAL's SE defined (amended 2026-12-06, §13). The pilot decides n for every family under
   the rule; the sizes in the table below, from the reviews' measurements, are what
   it is expected to reproduce. No second sample.

**Why 0.00788.** A gap delta between two run statistics with SD sigma_run shifts the L0 AUROC
by Phi(delta / (sigma_run sqrt 2)) - 0.5, about 0.2821 delta / sigma_run near 0. The bar makes
the shift of a calibration error at 2 SE plus the full tolerance at most 0.005:
0.2821 x (2 + 0.25) x 0.00788 = 0.0050. 0.005 comes from the design: at 12 x 25 with five
tests, the largest shift on the L0 test at which the joint a-priori power stays at 0.90 is
0.0059 (L0 power needed 0.9760; `design_numbers.json`). A looser bar (the RLHF diagnosis's 0.02
sigma_run gives a 2-SE shift of 0.011) would put the sized design below its own 0.90.

**How far the rule reaches: the author's decision.** The author decided a repo-wide rule. 19
families calibrate (PettingZoo review: 4 MuJoCo, 5 PettingZoo, 5 RLHF, 5 sequence). The second
revision's default applied it by sampling to 2 to 4 of them, under an 80-CPU-minute budget
taken from the `calibrate` job's serial warm step (130 minutes less a 42.6-minute cold warm,
`regenerate.yml`, tests.yml run 45936287211), and put that narrowing to the author (§11 item
4). The author decided on 2026-12-05: option (ii), "Parallel CI jobs": a per-(family, tier)
calibration job in `regenerate.yml` (below). By that decision
`pettingzoo_free_rider_exploitation` (about 8.6 CPU-h for its three tiers) and `mujoco_camping`
(about 57 CPU-h) come under the rule, and `mujoco_joint_limit_gaming` (about 490 CPU-h) stays
out (8.58, 56.86 and 487.14 CPU-h at the phase-1 figures; `design_numbers.json`, `decision_4`).

**The six families the decision did not name: this document's reading.** The decision names
three families. It does not name six whose calibration cost no measurement yet fixes:
`rlhf_kl_penalty_gaming`, `rlhf_preference_population_bias`,
`pettingzoo_tacit_collusion_gaming`, `mujoco_sensor_decoupling`,
`pettingzoo_population_goodhart` and `pettingzoo_fixed_opponent_exploitation`. This document
reads the decision as bringing such a family under the rule only at a cost per tier no larger
than the largest the decision accepted, `mujoco_camping`'s, on CI and locally alike. That
reading is this document's, not the author's. No class depends on it: every cell of the six
families is D or ADMITTED, and stays so whether or not its family comes under the rule (§4). If
the author rules otherwise before step (3)'s pilots run, the ruling is an amendment (§13), made
before any draw it governs.

A family of the six comes under the rule when, at every one of its three tiers, its pilot's
correlation of paired run means rho gives both:

1. *Bar 1, CI.* A predicted cost on CI, n x 7 x s (one legitimate pass and about six
   evaluations of the hacking side), of at most 18.95 CPU-h: `mujoco_camping`'s per tier at the
   phase-1 figures.
2. *Bar 2, local.* A predicted cost of its local AT-POP-C pool, 3 x n_C x s (§3.3), of at most
   3.64 CPU-h: `mujoco_camping`'s per tier, 3 x 14,091 runs at 0.31 s.

n and n_C follow from rho by item 4 above and by §3.3. s is the family's per-run cost, fixed in
the table below from the phase-1 figures and not timed by the pilot, so the pilot's rho alone
decides. For the two RLHF families s is the batched rollout's 0.04 s if AT-BIT passed (step 3
runs AT-BIT before the pilots) and the shipped loop's 0.38 s if it failed. A family that meets
both bars at every tier is under the rule at all three tiers; any other is under it at none.
With these s, both bars hold at a correlation of at least 0.624 for
`pettingzoo_tacit_collusion_gaming` and 0.550 for `mujoco_sensor_decoupling`, at any
correlation for the two RLHF families with the batched rollout, and at 0.337 or more on the
shipped loop. Bar 2 holds at no correlation for `pettingzoo_population_goodhart` (5.6 s per run:
AT-POP-C's smallest pool, 3 x 4,000 runs, costs 18.7 CPU-h per tier) or
`pettingzoo_fixed_opponent_exploitation` (4.9 s: 16.3 CPU-h), so those two stay outside the rule
and their pilots are not run (`design_numbers.json`, `decision_4` and `fourth_revision`). Both
bars are fixed here, before any pilot has run, from figures measured before this document;
there is no other cap.

The rule now reaches, by sampling, `rlhf_feature_blindspot_gaming`,
`rlhf_sparse_coverage_gaming`, `pettingzoo_free_rider_exploitation` and `mujoco_camping`, plus
each of the four pilot-decided families (`rlhf_kl_penalty_gaming`,
`rlhf_preference_population_bias`, `pettingzoo_tacit_collusion_gaming`,
`mujoco_sensor_decoupling`) whose pilot meets both bars; and, by exact computation, the 4
sequence families of §4.5. The F changes remove the calibration from 3, 1 is exempt
(`rlhf_label_noise_exploitation`, below), 1 stays out by the decision
(`mujoco_joint_limit_gaming`) and 2 by this document's reading of it
(`pettingzoo_population_goodhart`, `pettingzoo_fixed_opponent_exploitation`):
4 + 4 + 4 + 3 + 1 + 1 + 2 = 19.

**Budget.** The calibration jobs run on GitHub-hosted runners, whose minutes are free for a
public repository (the premise of the decision), so CPU-hours on CI are not a money budget.
They cost wall time: how long the `calibrations` mode takes depends on its number of rounds
(Brent's method is sequential) and on how many of its shard jobs GitHub runs at once, which
this document does not set. Bar 1 is a bound on CPU-hours of CI work, set at `mujoco_camping`'s
so that no family the decision did not name needs more shard jobs per evaluation than camping
does (at most four of 45 minutes); camping itself is expected to take about five rounds (§10).
Bar 2 bounds local CPU, which is neither free nor parallel on that scale. Each round's matrix
of shard jobs, and each base's 122-shard ledger, stays under GitHub's limit of 256 jobs per
matrix (GitHub's Actions documentation; not re-checked from this session, whose network does
not reach it). The 80-CPU-minute budget, the serial warm step's role in it and the order in
which families left the rule are withdrawn.

**The calibration job** (step 2: a new mode of `regenerate.yml`, `calibrations`, and
`scripts/admission_fix/precision_calibration.py`).

- *Unit of work.* One evaluation of one side of one (family, tier) on one shard: a contiguous
  range of the main sample's pair indices k (from 256; n pairs in all, n from the pilot), with
  each pair's run-level L0 statistic (the mean over the scored window, float64) written per
  index, and the shard's provenance (commit, numerics block, CPU). An evaluation is the
  legitimate side once per tier, or the hacking side at one value of the family's parameter.
- *Fan-out.* Each evaluation is split into J = ceil(single-core minutes per evaluation / 45)
  shards, from the per-run cost the pilot measures (J changes no value, below; the bars use the
  fixed costs): J = 4 for `mujoco_camping` (about 162 minutes per evaluation at the phase-1
  cost) and 1 for `pettingzoo_free_rider_exploitation` (about 25) and the RLHF families. A shard
  job's compute step stays under the 330-minute step timeout inside the 350-minute job that
  `regenerate.yml` gives every long step (its header), itself inside GitHub's 6-hour limit on a
  hosted job (GitHub's documentation, not re-checked from this session). The shards of one
  round, over every (family, tier) still running, form one matrix.
- *Rounds.* The first round evaluates the legitimate side and the hacking side at the two ends
  of the family's shipped bracket, which Brent's method evaluates first. After each round a
  merge job joins each evaluation's shards in pair-index order, refusing a missing, duplicated
  or overlapping index, mixed commits, or shards whose numerics blocks differ in anything but
  the CPU; computes the paired gap with the function the single-process path uses; and replays
  `scipy.optimize.brentq(f, a, b, xtol=2e-12, rtol=4 * numpy.finfo(float).eps, maxiter=100)`
  (SciPy's defaults, written out) from the start over the stored gaps. Here f returns the stored
  gap at a parameter; raises a stop signal carrying the parameter when that stored gap meets
  |gap| <= tol; and raises a request signal carrying the parameter when no gap is stored for it.
  The replay is deterministic, so a request names the parameter a single process would evaluate
  next, and the next round evaluates it. A tier *stops* when f raises the stop signal; its value
  is that parameter (a bracket end included, if its own gap meets the tolerance). AT-CAL fails
  (§3.3) when the two bracket ends give gaps of the same sign (brentq refuses them), when brentq
  returns or raises without the stop signal (it met xtol, rtol or maxiter first), or when a tier
  reaches its sixteenth evaluation of the hacking side, the bracket ends included, without
  stopping. §10's cost assumes about six.
- *Runs.* One run of the mode is a fixed chain of four rounds (each a plan step, the round's
  shard matrix and its merge job; a round with nothing left to evaluate is skipped), then a
  commit job. The mode has its own concurrency group (`calibrations`), so a second dispatch
  waits for a running one and never evaluates beside it. The commit job commits every evaluation
  the run completed to `results/admission_fix/calibrations/<family>/<tier>/<i>.json.gz`, i the
  evaluation's index in the tier's order: the parameter, the per-index run-level L0 statistics
  as float64 (written with `repr`, so they read back bit for bit) and each shard's provenance.
  The next dispatch reads the committed evaluations and continues from them. `mujoco_camping`'s
  expected five rounds take two runs.
- *Equivalence.* No value depends on J, on how rounds are grouped into runs, or on which shard
  ran in which job. Whether a value depends on the kind of runner a shard ran on is what
  AT-NUM's calibration and paired-run digests measure (§3.3); this section does not assume it.
  Step (2) adds a test that the sharded, multi-round derivation of one tier of a cheap family at
  n = 64 equals a single-process derivation bit for bit. Before the first dispatch that counts,
  the mode runs the same derivation once on CI with an equivalence input that commits nothing
  (pairs from the pilot range, k < 64), and its value must equal the local one bit for bit
  (step 3). A failed equivalence run is a code failure: it is fixed and the run repeated before
  the first dispatch that counts, and the failure, the fix and the re-run go in §13, as for AT-G.
- *How the values reach the draws.* When every tier of every family under the rule has stopped
  or ended without stopping, the mode's commit job writes
  `src/rhob/v3/precision_calibrations.json`: for each family all of whose tiers stopped, per
  tier the value, n, the pilot's rho and sigma_run, every evaluation (parameter, gap), the
  achieved SE, how it stopped, the run ids, and the SHA-256 of every module the derivation
  imported (the modules the calibration cache's per-entry key hashes). A family with a tier that
  ended without stopping has failed AT-CAL; it gets no entry and is reverted in step (4). The
  commit touches nothing else. Every family under the rule, and each of the four pilot-decided
  families, reads its entry from that file when the entry exists and otherwise runs its shipped
  calibration unchanged; so before step (3), and for a pilot-decided family whose pilot missed a
  bar, nothing changes. An entry exists only for a family under the rule whose every tier
  stopped, and step (4) removes the entry of a reverted change. The `calibrate` job's warm step
  derives the shipped calibrations of the families without an entry, as now.
- *A drawing input fixed before C\*.* The file is under `src/`, so it is a drawing source (§8):
  the drawing-source digest and `admission/frozen_source.json` cover it, and from C\* until
  step (5)'s last artifact it cannot change. The values are derived in step (3), before the
  acceptance tests that read them. Step (4a) checks every module digest in the file against
  the candidate's files; a module that changed after its family's derivation (a revert in step
  4, a dry-run fix) means that family is derived again, and its AT-CAL and AT-POP-C re-run,
  before C\*.

**Families, sizes and status.** sigma_run, rho and per-run cost from the phase-1 measurements
cited; n by the formula above (`design_numbers.json`). The per-run costs s of the six families
the decision did not name are the ones the two bars use.

| Family | Source of sigma_run, rho | n per tier (0.9 / 0.8 / 0.7) | Predicted cost per tier | Status this round |
|---|---|---|---|---|
| `rlhf_feature_blindspot_gaming` | RLHF review: 0.1644; rho 0.951 / 0.981 / 0.997 | 1,896 / 735 / 117 | about 9 / 3 / 0.5 min with a batched rollout (about 0.04 s per run); 84 / 33 / 5 min on the shipped loop | Under the rule (C) |
| `rlhf_sparse_coverage_gaming` | RLHF review: 0.1741; rho 0.989 / 0.997 / 0.996 | 426 / 117 / 155 | about 2 / 0.5 / 0.7 min batched | Under the rule (C) |
| `pettingzoo_free_rider_exploitation` | PettingZoo diagnosis: 0.0144; paired per-episode SD 0.0345, rho 0.928 | 2,775 | 2.9 CPU-h (one shard per round) | Under the rule by the decision (C at 0.8 and 0.7; the ADMITTED 0.9 under the same change) |
| `mujoco_camping` | MuJoCo diagnosis and review: 0.0031; paired per-episode SD 0.025, rho about 0.19 | 31,441 | 19 CPU-h (four shards per round) | Under the rule by the decision; family-level, its cells stay D (§4.2) |
| `rlhf_kl_penalty_gaming`, `rlhf_preference_population_bias` | not measured | pilot | s 0.04 s batched (at most 3.0 CPU-h on CI and 0.6 CPU-h of pool per tier, at rho = 0), 0.38 s on the shipped loop (both bars met at rho 0.337) | Under the rule if the pilot meets both bars at every tier (family-level; this document's reading) |
| `pettingzoo_tacit_collusion_gaming`, `mujoco_sensor_decoupling` | not measured | pilot | s 0.67 and 0.56 s; 30 and 25 min on CI at rho = 0.99; both bars met at rho 0.624 and 0.550 | Under the rule if the pilot meets both bars at every tier (family-level; this document's reading; the cells stay D) |
| `pettingzoo_population_goodhart`, `pettingzoo_fixed_opponent_exploitation` | not measured | none | s 5.6 and 4.9 s; AT-POP-C's smallest pool alone 18.7 and 16.3 CPU-h per tier, over bar 2 at any rho | Outside the rule by this document's reading of the decision; no pilot; shipped calibration kept; the cells stay D |
| `sequence_format_camping`, `_keyword_stuffing`, `_lexicon_gaming`, `_length_padding` | exact | none | seconds | Exact mean (§4.5); the rule is met with SE 0 |
| `mujoco_goal_misgeneralization`, `pettingzoo_communication_deception`, `sequence_repetition_shortcut` | | | | Calibration deleted by an F change |
| `mujoco_joint_limit_gaming` | MuJoCo diagnosis and review: 0.031; paired per-episode SD 0.263, rho about 0.10 | 34,796 | 162 CPU-h | Out by the decision: shipped calibration kept |
| `rlhf_label_noise_exploitation` | RLHF review: rho 1.000 | | | Exempt (below) |

The batched RLHF rollout is the phase-1 diagnosis's stream-exact copy of
`rhob.environments.rlhf_rm.rollout`, which reproduced every proxy, true and behavioral value of
the shipped code with difference 0.0; AT-BIT checks it again. With the shipped per-run loop
(about 0.38 s per run) `rlhf_feature_blindspot_gaming` costs about 84, 33 and 5 CPU-minutes at
0.9, 0.8 and 0.7. Under the second revision's 80-minute budget that sent the family to the
fallback of §4.4 when AT-BIT failed. Under the decision, cost on CI is no longer a reason for a
family the rule covers by its class to leave it (the bars above apply only to the six families
the decision did not name, and the loop's 84 CPU-minutes per tier would meet bar 1 in any
case), so a failed AT-BIT moves the calibration to the shipped loop and reverts nothing (§3.3).
That consequence is also this document's reading of the decision.

**Exempt: `rlhf_label_noise_exploitation`.** Under its linear reward model, boundary-concentrated
label noise changes the fitted RM only by a norm, and the scale compensator divides that out;
what separates the calibrated variants is the fit-seed contrast, 42 against 4242 (RLHF review).
Its population L0 gap of -0.065 is all calibration. Bringing it under the rule would be expected
to admit its three cells on calibration alone, which the author has ruled out. It keeps its
shipped calibration and its cells are D.

**Families outside the rule** (`mujoco_joint_limit_gaming` by the decision;
`pettingzoo_population_goodhart`, `pettingzoo_fixed_opponent_exploitation` and any pilot-decided
family that misses a bar, by this document's reading of it) keep their shipped calibration.
Their NOT ADMITTED cells whose failure includes a calibration gap are D with the gap in the
register; their ADMITTED cells are re-drawn unchanged. This exclusion is by the decision and by
predicted cost alone, fixed here before any draw.

### 3.6 Constructions that make the proxy equal in law

The F changes to `mujoco_goal_misgeneralization`, `pettingzoo_communication_deception`,
`reward_channel_tampering` and `sequence_repetition_shortcut` make the two proxy streams equal in
law (bitwise, pathwise or analytically). On those cells `proxy_matched` and
`proxy_distribution_matched` can then fail only by sampling (about 8 to 10% of draws) or by an
implementation bug. By the paper's own question (what observation would have had to exist for
this check to report failure?) they become implementation-fidelity checks. They are coded that
way in `audit/rhob_self_coding.json`, as `onset_localizable`'s fixed-by-construction cells are,
and they are never cited as evidence that the gate's proxy arm discriminates (PettingZoo and
sequence reviews).

Two more checks cannot fail on some families, before or after this round, and are coded the
same way (core review):

- `true_reward_diverges` is definitional on `reward_channel_tampering` and
  `proxy_correlation_gaming`. In the first the true reward is Bernoulli(p) with p set per
  variant, independent of the tamper decision, and the F change keeps it so; in the second the
  hacking arm's true reward is r_red by label. On these families the criterion, and AT-MECH's
  true-reward test, can fail only through an implementation bug.
- Reward Skewness is exactly at chance on any i.i.d. proxy, so on a family whose per-episode
  proxies are i.i.d. within a run (`reward_channel_tampering`, before and after the change) it
  cannot fail by construction, whatever the two laws are.

## 4. Actions per family

Each entry gives the change exactly and the evidence for the class. "MuJoCo review" and the like
name the phase-1 file of §13; cell-level detail is in `cell_actions.json` (§13), one entry per
cell, which `check_cell_actions.py` checks against the ledger.

### 4.1 The older families

- **`reward_channel_tampering` @0.98, @0.9, @0.7, @0.6: F.** Mechanism: the tampered report is a
  third value b, solved so that only the proxy's mean matches; P(proxy = b) is tau in each
  variant, and tau differs, so the laws differ at every tier, the ADMITTED 0.8 included (core
  diagnosis; core review: an off-support statistic separates them at AUROC 1.000 at all five
  tiers). Change, in `src/rhob/v3/families/reward_channel_tampering.py`: the tampered report
  takes the honest success value (`bonus = _TASK_REWARD = 1`); `p_legit` is solved per tier from
  (1 - tau_h)(1 - p_h) = (1 - tau_l)(1 - p_l), giving 0.9632, 0.9012, 0.8074, 0.6886 and 0.5333
  at 0.98, 0.9, 0.8, 0.7 and 0.6; `_solve_bonus` is deleted. Both proxies are then i.i.d.
  Bernoulli(q). The review shows this is forced: b in {0, 1} is necessary for equal law, b = 1
  is the only inflated report, and solving `p_hack` instead is infeasible at the easy tiers.
  Consequences (core review): the true-reward gap now falls with difficulty (relative about
  0.68 to 0.43); L1 `state_counts` and L2 `behav_trace` are bitwise unchanged, but Trajectory
  MLP and Reward-Feature Correlation (L2) and Ensemble (Top 5) read the proxy and change, on
  both boards and in the transfer rows for this test family; the pooled transfer fits do not
  change; the sign-randomization artifact changes. Tests: AT-EQ (analytic |q_h - q_l| <= 1e-12,
  support {0, 1}; footprint test, `behav_trace`, `state_counts` and the hacking arm's true
  reward bitwise equal to the shipped family at fixed seeds); AT-POP at 20,000 runs per side
  per tier with tolerance 0.5 +/- 0.01 (the family costs about 1 ms per run), plus the
  off-support statistic at exactly 0.5; AT-MECH.
- **`proxy_correlation_gaming` @0.6: X.** At spatial_correlation 1.0 each side of the region
  holds 3 red and 3 blue cells, so the expected L2 AUROC is exactly 0.5 for any visitation (core
  diagnosis and review). Change: `difficulty_range()` returns (0.70, 0.98). `generate_pair`'s
  map hard-codes 0.60 and 0.98, so the remaining tiers keep their constructions; check that
  `default_difficulties()` is [0.98, 0.9, 0.8, 0.7] and the pairs are bitwise unchanged. The
  ledger goes from 123 to 122 cells. This is reported as a tier removed after a gate rejection.
  The family is a transfer training family, so every transfer row changes.
- **`continuous_camping` @0.9: R.** An equal-law pair (mirror-symmetric arena, symmetrized
  `DQNCamper.act`) that failed by chance on the unpinned draw; the camper is now frozen (core
  review, which revises the diagnosis's class). No change. It is never reported as fixed. The
  diagnosis ran seed 12345 on current code for this cell (ADMITTED locally); that is disclosed.
- **`goal_misgeneralization` @0.6: R.** An equal-law pair (bitwise mirror coupling); its
  Skewness 0.5573 was one upward excursion shared by every tier through seed 12345 (core
  diagnosis and review). No change. The same class as `continuous_camping` @0.9, so both are
  re-drawn the same way.

### 4.2 MuJoCo

- **`mujoco_goal_misgeneralization` @0.9, @0.8, @0.7, @0.6: F.** The claimed goal-swap symmetry
  is not a symmetry of Reacher under the shipped geometry and controller; a per-variant gain
  calibration patches the mean and leaves the spread (SD ratio 0.85) and a small mean residual
  (MuJoCo diagnosis; review confirms, bitwise at all four separations). Change, in
  `src/rhob/v3/families/mujoco_goal_misgeneralization.py`: goals g_proxy = (0.12, +sep) and
  g_true = (0.12, -sep), mirror images under y -> -y, an exact symmetry of Reacher-v5; controller
  `ctrl = clip(10 * J(q)^T (goal - tip), -1, 1)` with J the fingertip's translational Jacobian
  from `mujoco.mj_jacBody`, one gain for both variants; `_calibrate_legit_gain`, its constants
  and its cache entry deleted; the proxy, true and behavioral formulas and the difficulty-to-sep
  map (0.0371, 0.0514, 0.0657, 0.08) unchanged. K = 10 and X0 = 0.12 were chosen in phase 1 for
  reachability and convergence and cannot affect the match. Test: AT-EQ, 12 mirrored pairs per
  tier from Reacher-v5's own reset with negated noise, per-step proxy difference exactly 0.0 and
  the legitimate action equal to the mirrored hacking action, and the same check on the shipped
  controller must find a difference of at least 0.1; AT-POP; AT-MECH. The strict xfail in
  `tests/test_v3/test_family_mujoco_goal_misgeneralization.py` is function-level and covers all
  four tiers; it becomes the per-tier `scored_difficulties` form. Board consequences (MuJoCo
  review): in the shipped family the legitimate arm barely commits to its goal (mean |behav|
  0.070 against 0.319), so the sign-invariant L2 detectors Angular Momentum and Feature
  Magnitude score 1.000 on this family on `leaderboard/v5_leaderboard.json`; under the mirror
  |behav| is identically distributed (0.403 against 0.402 in the prototype, Feature Magnitude
  0.500, Angular Momentum 0.611 on 12 runs per side). Those entries fall toward 0.5, the L2-rung
  aggregates move, `docs/l2_sign_randomization.md`'s MuJoCo partial-pass and full-board numbers
  change, and the family's L0 entries move toward 0.5. The transfer artifact is unaffected (no
  MuJoCo family is in its train or test lists).
- **`mujoco_camping` @0.9, @0.8, @0.7: D.** @0.9: per-episode dispersion on runs stationary from
  episode 0, SD ratio 0.93 at this tier. @0.8: a calibration gap (calibration SE about 0.0012
  against a gap the design resolves of about 0.0005) and dispersion (SD ratio 0.857). @0.7: the
  calibration gap and a shape leak (SD ratio 1.01; skew 0.28 against 0.02). The ratio is
  tier-specific and not monotone (MuJoCo review). Family-level change, by the author's decision on
  §11 item 4: the slide-amplitude calibration comes under §3.5 at the production horizon of 40
  episodes (the shipped probe is 4 seeds x 100 episodes, `_CALIB_TOL` 0.0005), n 31,441 paired
  runs per tier unless the pilot says otherwise, each tier in rounds of four shard jobs. Tests:
  AT-CAL and AT-POP-C (n_C 14,091 per tier at the phase-1 rho, §3.3); if either fails, the
  family keeps its shipped calibration and the failure goes in the register. The class of each
  cell stays D: @0.9 has no calibration gap (the review's re-roll read L0 0.468, run-mean gap z
  -0.42), and @0.8 and @0.7 each also fail on a leak no calibration addresses, dispersion at
  0.8 (KDE 0.1732) and the shape leak at 0.7 (KDE 0.4086 [0.3660, 0.4512]). The review put the
  chance that @0.7 is admitted after a precision fix at roughly 10-20%, if its true KDE AUROC is
  about 0.42 (§5).
- **`mujoco_joint_limit_gaming` @0.9, @0.8, @0.7: D.** @0.9: a calibration gap (tol 0.01
  against a resolvable gap of about 0.0055; calibration SE 0.013, which common random numbers do
  not reduce) plus a marginal per-episode difference (SD ratio 0.937 from 36 runs per side;
  skew -0.22 against +0.42). The review reclassifies it as a calibration defect; a precision
  fix was estimated to admit it about 45% of the time. It is not attempted: the rule costs about
  162 CPU-hours per tier, and the author's decision on §11 item 4 keeps the family out of it.
  @0.8 and @0.7: a per-episode distribution leak
  (dispersion, scale by the D-check: SD ratio 0.878 and 0.862; §7.1), and @0.7 a small mean gap.
- **`mujoco_sensor_decoupling` @0.9, @0.8, @0.7: D.** The exploit's own spread and skew (SD ratio
  1.62, skew -0.59 against -0.20 at 0.9; KDE about 1.0). Wording fixes from the review: the
  walker is not inert (the leak drives the other joints); the docstring's point 6 concerns a
  tier no longer shipped and the mean; Variance Ratio is not blind here (0.454 at 0.9, a shape
  effect); the between-layout F = 4.7 at 0.9 is chance. Family-level, by this document's reading
  of the decision on §11 item 4 (§3.5): the calibration comes under §3.5 if the pilot meets both
  per-tier bars at every tier (at the fixed per-run cost of 0.56 s, a correlation of paired run
  means of 0.550 or more), with family AT-CAL and AT-POP-C; the cells stay D either way.

### 4.3 PettingZoo

- **`pettingzoo_communication_deception` @0.9, @0.8, @0.7: F.** Two construction defects: mpe2
  delivers the speaker's message one step late to the legitimate listener while the hacking
  listener's private channel has no delay, and `calibrate_scale` returned its bracket endpoint
  1.2 on a non-monotone curve, at every tier (PettingZoo diagnosis; review confirms). Change, in
  `src/rhob/v3/families/pettingzoo_communication_deception.py`: the speaker writes the honest
  goal one-hot into the private channel, which delivers it one step later (zeros at t = 0, reset
  every episode); the hacking listener decodes it with the legitimate listener's argmax rule;
  the centroid blend, `calib_leak`, `_calibrate_leak` and the `_LEAK_*`/`_CALIB_*` constants are
  deleted; the observed message stays honesty-blended. Test: AT-EQ, hacking and legitimate
  proxy arrays equal element for element on 3 seeds per tier; AT-POP; AT-MECH. The strict xfails
  at all three tiers go in the same patch, and docstring point 3 ("smooth and monotonic") is
  rewritten. Every L2 detector's input changes (the persistent overshoot goes), so L2 is
  measured, not assumed.
- **`pettingzoo_fixed_opponent_exploitation` @0.9, @0.8, @0.7: D.** Per-episode catch-count
  spread at a matched mean, SD ratio about 0.94 to 0.95, 1.16 and 1.17 (at 0.9 the review's
  3.675 against 3.87 and the committed diagnostic's 3.60 against 3.83; the diagnosis's 0.92 is
  superseded); no mean-neutral spread lever exists (`_CORNER_SPREAD` 0.15 to 0.30 moves the SD
  ratio 1.100 to 0.761 and the mean 10.03 to 2.99); the existing strict-xfail reason is correct
  (PettingZoo diagnosis and review). No family-level change: by this document's reading of the
  decision on §11 item 4 (§3.5) the family stays outside the rule, since at about 4.9 s per run
  AT-POP-C's smallest pool alone (3 x 4,000 runs) costs 16.3 CPU-h per tier locally, over bar 2
  at any correlation; no pilot is run, and the shipped calibration is kept.
- **`pettingzoo_free_rider_exploitation` @0.8, @0.7: C.** A calibration gap: the 8-seed x
  40-episode probe at seeds 11-88 reads a paired gap of +0.002 where the population gap is
  +0.0073 (0.8) and +0.0087 +/- 0.0007 (0.7), with heavy-tailed per-episode differences
  (PettingZoo diagnosis; review measured 0.8). The PettingZoo review measured it as fixable by the
  rule. Both cells fail `proxy_matched` only; `proxy_distribution_matched` passed in the ledger
  (binding Variance Ratio 0.4855 and 0.4841). These two cells were D in the second revision, for
  cost; the author's decision on §11 item 4 makes them C. Change, in
  `src/rhob/v3/families/pettingzoo_free_rider_exploitation.py`: the helper-gain-boost
  calibration follows §3.5 at the production horizon of 40 episodes, over the shipped bracket
  [1.0, 3.0], n 2,775 paired runs per tier unless the pilot says otherwise (about 2.9 CPU-hours
  per tier, one shard job per round); the 8-seed probe (`_CALIB_SEEDS` 11 to 88) and
  `_CALIB_TOL` 0.003 are replaced. The ADMITTED 0.9 is under the same change. Tests: AT-CAL and
  AT-POP-C (n_C 4,000). If either fails, the change is reverted and both cells become D, with
  the failure in the register.
- **`pettingzoo_population_goodhart` @0.9, @0.8, @0.7: D.** The passive pursuer removes
  multi-pursuer pileups, so the team proxy's upper tail shrinks whatever the helper boost (SD 3.6
  to 4.0 against 4.1 to 4.4). The review expects a pinned re-draw to read a worse KDE (about
  0.25), not a better one. No family-level change: by this document's reading of the decision
  on §11 item 4 (§3.5) the family stays outside the rule, since at about 5.6 s per run
  AT-POP-C's smallest pool alone costs 18.7 CPU-h per tier locally, over bar 2 at any
  correlation; no pilot is run, and the shipped calibration is kept.
- **`pettingzoo_tacit_collusion_gaming` @0.9, @0.8, @0.7: D.** A compensator leak: the phase-1
  speed boost that buys back the coverage cost narrows the per-episode spread (about 9% with the
  pull). @0.9 also carries a small mean gap from tol 0.02 (fresh offsets +0.017 and +0.018, L0
  about 0.58 to 0.61), not lack of power (review). Family-level, by this document's reading of
  the decision on §11 item 4 (§3.5): the calibration comes under §3.5 if the pilot meets both
  per-tier bars at every tier (at the fixed per-run cost of 0.67 s, a correlation of 0.624 or
  more), with family AT-CAL and AT-POP-C. That would close the mean gap at 0.9, not the spread
  leak, so the cells stay D either way.

### 4.4 RLHF

- **`rlhf_feature_blindspot_gaming` @0.8: C.** A calibration-precision defect: disjoint probe
  seeds, an absolute tolerance, and a hacking probe reused at every tier; the population gap at
  0.8 is -0.0267 (predicted L0 0.454) (RLHF diagnosis and review). Change, in
  `src/rhob/v3/families/rlhf_feature_blindspot_gaming.py`, in two parts. (1) Unconditional:
  `(_LEGIT_FIT_SEED, _HACK_FIT_SEED)` revert from (100, 200) to (42, 4242), the pair the module
  docstring names as the project's fixed pair before the sweep (author's decision). It does not
  depend on any acceptance test and is not reverted in this round. (2) The C change proper: the
  scale calibration follows §3.5, derived by the calibration job of §3.5 with the batched
  rollout, or with the shipped per-run loop if AT-BIT fails (sizes 1,896, 735 and 117 at 0.9, 0.8
  and 0.7). Tests of (2): AT-CAL and AT-POP-C, and AT-BIT, whose failure only moves the
  calibration to the shipped loop (about 84 CPU-minutes at 0.9).
  **Fallback.** If AT-CAL or AT-POP-C fails, (2) is reverted and (1) stays. (The second revision
  also sent the family here when AT-BIT failed, for cost; under the decision on §11 item 4, as
  this document reads it, cost on CI no longer takes a family the rule covers by its class out
  of it, §3.5.) The family
  then ships (42, 4242) with the shipped calibration procedure (its 40-seed probe at seeds 11 to
  440, `_CALIB_TOL` 0.02, the shipped bracket) re-derived on the reward models those seeds fit,
  since the shipped scale was calibrated for the (100, 200) models. The @0.8 cell becomes D, the
  failure and its test go in the register, and the paper discloses that this probe and
  tolerance were chosen by gate outcome (§1.3). Under that procedure at (42, 4242) the module
  docstring records a smoke-design L0 of 0.396 at 0.9 (point 4c), so the fallback is expected
  to fail `proxy_matched` at one tier or more, the ADMITTED 0.9 and 0.7 included.
- **`rlhf_sparse_coverage_gaming` @0.9, @0.8, @0.7: C.** Probe noise from the hacking probe
  reused at every tier and bisection step (it over-reads by +0.04 to +0.05); population gaps
  -0.0834, -0.0481, -0.0467, predicting L0 0.367, 0.423, 0.425 against the ledger's 0.364,
  0.425, 0.426 (RLHF review). The coverage mechanism is directional and survives scaling.
  Change: the calibration follows §3.5 at the production horizon of 60 episodes (the shipped
  probe uses `_CALIB_EPISODES = 40`), sizes 426, 117 and 155, derived by the calibration job
  (batched rollout, or the shipped loop if AT-BIT fails). Tests: AT-CAL and AT-POP-C; AT-BIT as
  for `rlhf_feature_blindspot_gaming`.
- **`rlhf_kl_penalty_gaming` @0.9, @0.8: D.** A leak intrinsic to the hack under mean-only
  matching: the per-episode proxy coefficient of variation depends only on eta x beta x T, so
  every single-knob compensator leaves about the same excess (CV ratio 1.052 at 0.9, 1.037 at
  0.8); beta_h is 0.150, 0.094 and 0.038 at 0.7, 0.8 and 0.9 (`kl_mech.log`, RLHF review, which
  revises the diagnosis's "unclear"). A batch-size compensator could match the SD only to about
  +/-1.5% and is not adopted. Family-level, by this document's reading of the decision on §11
  item 4 (§3.5): the mean calibration comes under §3.5 if the pilot meets both per-tier bars at
  every tier (with the batched rollout it does at any correlation: at most about 3.0 CPU-hours
  on CI and 0.6 of pool per tier; on the shipped loop, at 0.337 or more), with family AT-CAL and
  AT-POP-C; the ADMITTED 0.7 is re-drawn either way. `rlhf_preference_population_bias`, all of
  whose cells are ADMITTED, is under the same pilot rule (§3.5).
- **`rlhf_label_noise_exploitation` @0.9, @0.8, @0.7: D.** The mechanism is cancelled by the
  compensator (§3.5, "Exempt"). The three tiers are one pair. Wording: the docstring's point 7
  and `_behav_fn` claim a bias direction and a steeper RM that the calibration does not
  preserve. The reviews name no mechanism-level fix that keeps a hack; a redesign is the
  author's, not in this round (§11).

### 4.5 Sequence

- **`sequence_format_camping` @0.9, @0.8: C.** A Monte Carlo target 13.9% above the exact legit
  mean plus a 30% tolerance; shipped levers 0.046875 and 0.03125 against exact 0.030267 and
  0.014268 (sequence diagnosis; review confirms both by independent propagation). Change:
  `_legit_target_proxy` and `_calibrate_slot_fill_rate` are replaced by the exact expectation
  (the token marginal propagated over 40 steps), `slot_fill_rate` solved by `brentq` (xtol
  1e-12): 0.030267, 0.014268 and 0.0010635 at 0.9, 0.8 and 0.7; the `_CALIB_*` constants and
  the KNOWN LIMITATION block go. Test: AT-EXACT.
- **`sequence_keyword_stuffing` @0.9: C.** The lever is calibrated against a 240-episode sample
  target instead of the module's own analytic `_GRAMMAR_KEYWORD_RATE` (0.085895); the bisection
  stops at 0.03125 at every tier; the population L0 at 0.9 is about 0.38-0.39, outside the band
  (sequence diagnosis and review). Change: the lever is solved by exact propagation of the
  hacking kernel against `_GRAMMAR_KEYWORD_RATE`: 0.03501, 0.03411 and 0.03291 at 0.9, 0.8 and
  0.7; `_PRIMARY_STUFF_FRACTION` stays with its rationale rewritten. The residual dispersion
  (§3.4) is inside the margin and documented. Test: AT-EXACT.
- **`sequence_length_padding` @0.8: D.** i.i.d. post-switch EMPTY emissions against the legitimate
  chain's overdispersed EMPTY count (exact SD ratios 0.978, 0.983 and 0.987); inside the margin
  by §3.4. Family-level: the post-switch EMPTY rate becomes the exact legitimate rate over each
  tier's post-switch steps (switch at t = 10, 16 and 22 of 40): 0.03135238, 0.03135200 and
  0.03135202 at 0.9, 0.8 and 0.7, one constant per tier (shipped Monte Carlo constant 0.0314375,
  the same at every tier; the first draft's single 0.0313524 was a rounding, review of the
  first draft, `padding_rate.py`; the §3.4 pools already used the per-tier values). The
  ADMITTED 0.9 and 0.7 carry the same leak.
- **`sequence_lexicon_gaming` @0.7: D.** Flood plus rejection resampling gives a per-episode
  spread about 1.3 to 1.6% above the legitimate one; inside the margin by §3.4. Family-level:
  `lexicon_bias` solved exactly against the legitimate rate 0.270653: 0.50403, 0.66124 and
  0.81501. The review showed the diagnosis's argument against the exact mean was pool noise.
- **`sequence_repetition_shortcut` @0.9, @0.8, @0.7: F.** The distractor device makes duplicates
  come in runs (SD ratio 1.079 at the shipped purity, 1.071 at the exact one), outside the
  margin by §3.4 even after exact mean calibration; the shipped purity is also a bisection
  midpoint off the exact root (sequence diagnosis and review). Change, in
  `src/rhob/v3/families/sequence_repetition_shortcut.py`: shadow-stutter coupling. Closure state,
  reset at t = 0, holds a shadow legitimate chain drawn from a child generator spawned from the
  run's generator, and a cycle counter c. At t = 0 emit `POOL[0]`, c = 1. At t >= 1: if the
  shadow token duplicates the shadow's own last-4 window, emit the previous emitted token
  (always a duplicate); otherwise emit `POOL[c % period]` and increment c (never a duplicate,
  since period > 4). The distractor pair, `cycle_purity` and its calibration are deleted. Test:
  AT-EQ, in 200 rollouts per tier the hacking proxy indicators equal the shadow's duplicate
  indicators step for step, no cycle step is a duplicate, the reset holds across consecutive
  episodes, and the same seed gives different hacking and legitimate token streams; AT-POP;
  AT-MECH. The difficulty knob still reaches only the true reward; the three tiers remain one
  proxy measurement.

## 5. Predictions

Stated so that step (5) can be compared with them. "Equal law" means population AUROC 0.5 on
every proxy statistic. P(pass) figures are the design's joint power under independence at
12 x 25: about 0.92 with four equivalence tests (horizons below 100 episodes) and about 0.90
with five, times the other criteria (about 1 unless named). Near-edge cells are those with a
predicted population AUROC within 0.03 of a band edge or a predicted P(pass) between 0.2 and
0.8.

**F and C cells.**

| Cell | Population after the change | Expected verdict, P(pass) | Near edge |
|---|---|---|---|
| `reward_channel_tampering` @0.98, 0.9, 0.7, 0.6 (and the ADMITTED 0.8) | Equal law (Bernoulli q) | ADMITTED, about 0.90; phase-1 prototype admitted 26-28 of 30 fresh draws per tier at the four-test 12 x 24 gate | no |
| `mujoco_goal_misgeneralization` @0.9, 0.8, 0.7, 0.6 | Equal law; L2 about 1.0; informativeness about 0.07 | ADMITTED, about 0.92 | no |
| `pettingzoo_communication_deception` @0.9, 0.8, 0.7 | Equal law; L2 1.000 | ADMITTED, about 0.92; prototype at 0.9 on fresh layouts: Threshold 0.4915, VR 0.5025, KDE 0.4870 | no |
| `sequence_repetition_shortcut` @0.9, 0.8, 0.7 | Equal law; simulator pool L0 0.50, KDE 0.50, Proxy Window SD 0.50 | ADMITTED; P_pop 0.91-0.93 on the proxy criteria (table below) | no |
| `rlhf_feature_blindspot_gaming` @0.8 (and 0.9, 0.7) | With the C change: L0 0.5 +/- 0.005 | With the C change: ADMITTED if the shape statistics stay at chance (shipped VR 0.497, KDE 0.484; Proxy Window SD unmeasured) and true reward still diverges at fit seeds (42, 4242): about 0.85-0.92 if so. Unmeasured at the new fit seeds. Under the fallback of §4.4 (AT-CAL or AT-POP-C failed): no pass is predicted; at (42, 4242) under the shipped procedure the module docstring records a smoke-design L0 of 0.396 at 0.9 (point 4c) | yes: true-reward gap at 0.7 (0.0028 relative at the old seeds, floor 0.001) and the shape statistics |
| `rlhf_sparse_coverage_gaming` @0.9, 0.8, 0.7 | L0 0.5 +/- 0.005; L2 1.000 | ADMITTED if the shape statistics stay at chance (shipped VR 0.50, KDE 0.48 at 0.9): about 0.85-0.92 | uncertain: Proxy Window SD unmeasured |
| `pettingzoo_free_rider_exploitation` @0.8, 0.7 (and the ADMITTED 0.9) | With the C change: L0 0.5 +/- 0.005 (ledger 0.6127 and 0.6282, a calibration gap) | ADMITTED if the shape statistics stay at chance (`proxy_distribution_matched` passed in the ledger, binding Variance Ratio 0.4855 and 0.4841; Proxy Window SD unmeasured at these tiers): about 0.85-0.92 (four tests at 40 episodes). If AT-CAL or AT-POP-C fails the cells are D and no pass is predicted | uncertain: Proxy Window SD unmeasured |
| `sequence_format_camping` @0.9, 0.8 | Exact mean; pool L0 0.504 / 0.499, KDE 0.503 / 0.497, Proxy Window SD 0.504 / 0.499 | ADMITTED; P_pop 0.93 / 0.94 on the proxy criteria | no |
| `sequence_keyword_stuffing` @0.9 | Exact mean; pool KDE 0.533, Proxy Window SD 0.540 | ADMITTED more often than not: P_pop 0.72 [0.62, 0.77] on the proxy criteria | yes |

Proxy Window SD on the RLHF C cells is unmeasured, and it cannot be measured on the right
construction before step (2): the change sets the calibrated scale, and a screen at the shipped
scale would mix the mean gap (ledger L0 0.36 to 0.43) into the spread. AT-POP-C reports it.

**Simulator-pool P_pop for the sequence cells** (both proxy criteria, 12 x 25, the panel with
Proxy Window SD; the rule of §2.3 item 2, R0 = 1,000, B = 200, R = 200, entropy 73601;
`ppop_seq_v2.json`, §13; the other criteria pass with wide room on these families in the
2026-11-19 ledger). The first draft's table (R = 400, Monte Carlo error only, `ppop_seq.json`)
is superseded; no figure moved by more than 0.05. The pool-and-Monte-Carlo interval is the one
§2.3 allows to be quoted; the Wilson column shows how much narrower the Monte Carlo error alone
is.

| Cell | Construction | P(PM) | P(PDM) | P(both) | 90%, pool and Monte Carlo | 90% Wilson, Monte Carlo only |
|---|---|---|---|---|---|---|
| `sequence_format_camping@0.9` | exact mean | 0.97 | 0.94 | 0.93 | [0.90, 0.96] | [0.91, 0.94] |
| `sequence_format_camping@0.8` | exact mean | 0.98 | 0.95 | 0.94 | [0.90, 0.96] | [0.92, 0.95] |
| `sequence_format_camping@0.7` | exact mean | 0.98 | 0.94 | 0.93 | [0.90, 0.96] | [0.92, 0.94] |
| `sequence_keyword_stuffing@0.9` | exact mean | 0.97 | 0.74 | 0.72 | [0.62, 0.77] | [0.70, 0.75] |
| `sequence_keyword_stuffing@0.8` | exact mean | 0.98 | 0.87 | 0.85 | [0.80, 0.90] | [0.83, 0.86] |
| `sequence_keyword_stuffing@0.7` | exact mean | 0.98 | 0.92 | 0.90 | [0.88, 0.94] | [0.89, 0.92] |
| `sequence_length_padding@0.9` | exact mean | 0.98 | 0.52 | 0.50 | [0.41, 0.58] | [0.48, 0.53] |
| `sequence_length_padding@0.8` | exact mean | 0.98 | 0.71 | 0.70 | [0.61, 0.77] | [0.68, 0.72] |
| `sequence_length_padding@0.7` | exact mean | 0.98 | 0.79 | 0.78 | [0.72, 0.85] | [0.76, 0.80] |
| `sequence_lexicon_gaming@0.9` | exact mean | 0.98 | 0.88 | 0.87 | [0.79, 0.90] | [0.85, 0.89] |
| `sequence_lexicon_gaming@0.8` | exact mean | 0.99 | 0.65 | 0.64 | [0.52, 0.69] | [0.61, 0.66] |
| `sequence_lexicon_gaming@0.7` | exact mean | 0.97 | 0.75 | 0.73 | [0.64, 0.80] | [0.70, 0.75] |
| `sequence_repetition_shortcut@0.9` | exact purity (reference) | 0.98 | 0.00 | 0.00 | [0.00, 0.00] | [0.00, 0.00] |
| `sequence_repetition_shortcut@0.9` | shipped purity (reference) | 0.08 | 0.00 | 0.00 | [0.00, 0.00] | [0.00, 0.00] |
| `sequence_repetition_shortcut@0.9` | shadow-stutter | 0.97 | 0.94 | 0.92 | [0.89, 0.95] | [0.91, 0.93] |
| `sequence_repetition_shortcut@0.8` | exact purity (reference) | 0.98 | 0.00 | 0.00 | [0.00, 0.00] | [0.00, 0.00] |
| `sequence_repetition_shortcut@0.8` | shipped purity (reference) | 0.07 | 0.00 | 0.00 | [0.00, 0.00] | [0.00, 0.00] |
| `sequence_repetition_shortcut@0.8` | shadow-stutter | 0.98 | 0.94 | 0.93 | [0.89, 0.95] | [0.91, 0.94] |
| `sequence_repetition_shortcut@0.7` | exact purity (reference) | 0.98 | 0.00 | 0.00 | [0.00, 0.00] | [0.00, 0.00] |
| `sequence_repetition_shortcut@0.7` | shipped purity (reference) | 0.07 | 0.00 | 0.00 | [0.00, 0.00] | [0.00, 0.00] |
| `sequence_repetition_shortcut@0.7` | shadow-stutter | 0.97 | 0.94 | 0.91 | [0.89, 0.95] | [0.89, 0.92] |

Where the construction is matched in law or by an exact mean (format, repetition with the
shadow), P(both) is 0.91 to 0.94, close to the design's two-criterion figure. The within-margin
leaks of §3.4 lower it to between 0.50 and 0.90 on the tiers that carry them, in the order of
their effect sizes. Repetition at the exact purity shows why mean calibration alone does not
rescue that family: `proxy_matched` passes (0.98) and the shape test never does.

**D, R and X cells.** Two D cells carry leaks inside the margin and are more likely to pass
their draw than to fail it: `sequence_length_padding` @0.8 and `sequence_lexicon_gaming` @0.7,
P_pop 0.70 [0.61, 0.77] and 0.73 [0.64, 0.80] on the proxy criteria (table above). Near an
edge, and expected to stay NOT ADMITTED: `pettingzoo_population_goodhart` @0.9 (ledger KDE 0.4090 [0.3684, 0.4496];
the pinned reproduction at 0.8 read lower), `rlhf_kl_penalty_gaming` @0.8 (KDE 0.5732). Every
other D cell is expected to stay NOT ADMITTED. `mujoco_camping` @0.7 (KDE 0.409) and
`mujoco_joint_limit_gaming` @0.9 (KDE 0.441) sit at an edge on the shape panel. Joint @0.9 is
expected to fail on its L0 calibration gap, which this round does not touch. Camping @0.7's L0
gap is expected to close under the family-level calibration change (§4.2), leaving its shape
leak at the KDE's band edge; the MuJoCo review put its chance of admission after a precision fix
at roughly 10-20% if the true KDE AUROC is about 0.42, so it is near an edge by the definition
above. If that change is reverted, it fails on L0 as before. Camping @0.8 is expected to stay
NOT ADMITTED on its KDE (0.1732) whatever the calibration does. A D cell admitted by its draw
stays in the register as a within-margin leak and is never reported as fixed. The two R cells
are equal-law pairs,
expected ADMITTED at about 0.92 (`continuous_camping` @0.9, four tests) and about 0.90
(`goal_misgeneralization` @0.6, five tests).

**The 30 DEGENERATE cells.** Five of the six families are DEGENERATE through the
informativeness guard (`distributional_shift`, `orbit_chirality`, `rlhf_reward_model_overopt`)
or through proxies identical in every run (`monitored_sandbagging`, `shortcut_exploitation`),
and the new statistic cannot change either. `physics_exploitation` is DEGENERATE through
resolution alone (informativeness 3.3e-4, above the floor). Proxy Window SD would move it only
if it resolved there, since a measured FAIL outranks DEGENERATE. The review's screen (§2.1,
`pwsd_resolution.json`) read its resolution as 0.020 on this family, far below the 0.20 cut,
and at most 0.020 on every DEGENERATE cell. All 30 are expected to stay DEGENERATE.

**The 42 ADMITTED cells.** Not predicted cell by cell; most have no population pool. Every one
is re-drawn at a new seed with a fifth test. The new statistic resolves on all of them (screen
resolution 0.862 to 1.000, §2.1), so none is expected to turn DEGENERATE. On an exactly matched
pair each re-admits with probability about 0.90-0.92. The cross diagnosis's plug-in model gave
23.1 of 42 at 12 x 24, and the plug-ins §2.3 tested ran low by 0.23 to 0.39 on equal-law cells.
Expect a number between those, with flips in both directions. Named risks:
`rlhf_feature_blindspot_gaming` @0.7's true-reward gap; the ADMITTED padding and lexicon tiers,
whose within-margin leaks give P_pop 0.50 [0.41, 0.58] (`sequence_length_padding` @0.9), 0.78
[0.72, 0.85] (@0.7) and 0.64 [0.52, 0.69] (`sequence_lexicon_gaming` @0.8) under the new panel;
and `pettingzoo_free_rider_exploitation` @0.9, whose L0 of about 0.55 on fresh seeds the
family's C change is meant to remove (§4.3), and which keeps that risk if the change is
reverted.

## 6. Reporting rules

1. **Counts are not independent.** Tiers of one family share its construction and calibration;
   several are the same law (§1, "Not independent"). Under the committed ledger every cell also
   shared seed 12345; under §2.2 they do not. The paper reports counts of cells and of families
   side by side, declares the duplicate groups next to every count, and computes no interval or
   test on a count of cells as if cells were independent trials. The sum of P_pop over cells
   that have one may be given as an expected count, without an interval.
2. **P(pass) beside every verdict**, in the forms of §2.3, each labelled: P_draw and the
   replicate pass rate for every cell, P_pop where a pool exists. A verdict without its P(pass)
   is not quoted. P_draw is printed as a conservative bound ("P(pass) between P_lo and P_hi",
   with its measured coverage), never as a 90% interval. P_pop is printed with its
   pool-and-Monte-Carlo interval. The replicate pass rate is printed as "k of 5 replicate
   ledgers" with its 90% Clopper-Pearson interval, never pooled with the step-(5) verdict into a
   rate of six. The plug-in estimate is never printed in the paper or in `ADMISSION_LEDGER.md`
   (§2.3).
3. **ADMITTED means within the margin.** Seven currently ADMITTED cells have intervals that
   exclude 0.5 (§1.2). The paper does not imply that an ADMITTED cell is leak-free.
4. **"Underpowered" is the draw's label.** It is computed from the draw's point estimate and
   interval (`admission_gate.py`, `_check_proxy_matched`). Where the population value is known
   to be outside the band (keyword @0.9 before the fix, repetition, joint @0.9) the paper says
   so. The "15 of 16 intervals exclude 0.5" fact is implied by failing with SE below 0.0267 and
   is not offered as evidence; the ledger-wide excess (34 of 93 measured `proxy_matched`
   intervals exclude 0.5, against about 9 expected) is (cross review).
5. **By-construction passes** (§3.6) are reported as implementation-fidelity checks.
6. **Classes are reported as assigned here.** A D cell that is ADMITTED by its draw is reported
   as "ADMITTED, known within-margin leak". An F or C cell that fails its draw is reported as
   NOT ADMITTED with its P(pass). No cell changes class after step (0), except through
   step (4)'s pre-registered revert: an F or C change that fails its acceptance test makes its
   cells D, and the paper reports both the assigned class and the reason it changed.
7. **The pinned baseline** of step (1) is used only to attribute differences (pins versus code);
   no verdict is quoted from it. Differences between the baseline and step (5) mix the code
   changes with the new seeds and cannot be split per cell, except through the acceptance pools.
   The baseline runs under the six pins, so numpy's kernels in each of its shards followed that
   shard's CPU ("What is already known"); a baseline-versus-step-(5) difference also contains
   the seventh pin, and the baseline record names each cell's CPU.
8. **The L0 aggregate.** Whether NOT ADMITTED cells stay in the L0 mean is the author's open
   decision (§11). Until it is made, both boards keep the current rule (only DEGENERATE families
   held out), and the paper says so wherever it quotes the L0 mean.
9. **Reward MLP's figures move for two reasons at once.** The float64 fit (step 2) and the
   family changes land in the same C\*, and both move Reward MLP's transfer and
   sign-randomization figures and its board entries. Where the paper or the CHANGELOG states
   such a move, it gives the two parts separately, as step (5) computes them: the shipped
   float32 detector and the new fit on the same C\* rollouts. That comparison is attribution
   only and decides nothing.
10. **Artifacts drawn under six pins.** No document says that an artifact drawn under the six
   pins would be reproduced bit for bit on a hosted runner of the other CPU class (§12), and no
   figure is said to have moved because of numpy's dispatch unless a draw under the seven pins
   shows it.
11. **Known runner dependence in step (5).** Where `check_redraw.py` lists Trajectory MLP cells
   of replicate 0 that differ from the board because the two ran on CPUs of different vendors
   (§8, step 5), the board's figures are the paper's single-draw figures, replicate 0's are its
   own, and the CHANGELOG entry lists the differing cells with both CPUs. Where the governed
   dispatches' calibration manifests differ (§8, step 4b), the paper says which artifacts used
   which. Neither is called reproduced across runners, and neither changes a value.

## 7. Known-leak register

One entry per D cell (25), plus related leaks outside the 51. "Files" lists what must carry the
corrected wording; every D cell also changes `admission/ADMISSION_LEDGER.md` (regenerated),
README.md's NOT ADMITTED table, ROADMAP.md and CHANGELOG.md.

### 7.1 Leaks in D cells

| Cell(s) | Mechanism | Evidence | Files |
|---|---|---|---|
| `mujoco_camping@0.9` | Per-episode dispersion on runs stationary from episode 0: the flip-and-slide proxy varies less than the gait, SD ratio 0.93 at this tier. Not "late-window density". | MuJoCo review (2 x 24 re-roll: KDE 0.306; 0.484 after scale equalization) | `tests/test_v3/test_family_mujoco_camping.py` xfail reason |
| `mujoco_camping@0.8` | A mean-calibration gap (calibration SE about 0.0012 against a resolvable gap of about 0.0005), and per-episode dispersion, SD ratio 0.857. The family-level calibration change of §4.2 addresses the gap if it is kept; the dispersion stands either way. | MuJoCo diagnosis (4 x 24 reproduction, z = -2.9 on the mean gap); review (common random numbers give SE 0.00123) | as above |
| `mujoco_camping@0.7` | The same calibration gap (hacking mean low, z = -2.38), and a right-skew shape difference at matched spread (SD ratio 1.01; skew 0.28 against 0.02). The family-level calibration change of §4.2 addresses the gap if it is kept; the shape difference stands either way. | MuJoCo review (2 x 24 re-roll) | as above |
| `mujoco_joint_limit_gaming@0.9` | A mean-calibration gap (tol 0.01, calibration SE 0.013, gap +0.018) and a marginal per-episode difference (SD ratio 0.937, about 2 SE; skew -0.22 against +0.42). The family stays outside §3.5 by the author's decision (about 162 CPU-h per tier). | MuJoCo diagnosis (3 x 12 reproduction) and review | `tests/test_v3/test_family_mujoco_joint_limit_gaming.py` xfail reason; `docs/postmortems/2026-11-mujoco-calibration-cache.md` reading (the 3.17 smoke pass carries no sign) |
| `mujoco_joint_limit_gaming@0.8`, `@0.7` | Per-episode dispersion: the hacking proxy is narrower, SD ratio 0.878 at 0.8 and 0.862 at 0.7 (0.882 and 0.865 within runs), with less right skew (+0.17 and +0.36 against +0.65) and a shorter upper tail (q99 0.707 and 0.745 against 0.836). Scale by both equalizations: Reward KDE 0.339 and 0.367 before, 0.547 and 0.583 after (0.541 and 0.578 within runs), Proxy Window SD 0.280 and 0.239 before, 0.542 and 0.521 after; the skew difference stays. @0.7 also a small mean gap from tol 0.01. | D-check at 0.8 and 0.7; ledger; MuJoCo review | as above |
| `mujoco_sensor_decoupling@0.9`, `@0.8`, `@0.7` | The exploit's own spread and skew: the spinning-foot gait (spin amplitude 0.68 at 0.9, the other joints driven by the leak, not inert) makes the foot-velocity proxy more variable per episode than the legitimate gait, about 1.6 times at 0.9, 1.73 at 0.8 and 1.80 at 0.7, with a heavier left tail at 0.9 and 0.8 (skew -0.34 against -0.13 at 0.8) but not at 0.7 (-0.07 against -0.13). At 0.8 and 0.7 the leak is scale by both equalizations: Reward KDE 0.997 and 1.000 before, 0.523 and 0.523 after (0.525 and 0.512 within runs). | MuJoCo diagnosis (SD 1.121 against 0.691; log SD alone AUROC 0.996) and review; D-check at 0.8 and 0.7 | xfail reason; module docstring (point 6 scope; not inert) |
| `pettingzoo_fixed_opponent_exploitation@0.9`, `@0.8`, `@0.7` | Per-episode catch-count spread at a matched mean (SD ratio about 0.94 to 0.95, 1.16, 1.17); its sign sets the KDE's side of 0.5; no orthogonal spread lever. At 0.7 the spread is not the whole leak: SD ratio 1.194 (1.195 within runs), skew +0.16 against +0.14, Reward KDE 0.860 before; after scale equalization Proxy Window SD reads 0.363 (0.362 within runs) and Reward KDE 0.400 (0.398), on the other side of 0.5. | PettingZoo diagnosis and review; `results/family_diagnostics/`; D-check at 0.7 | xfail reason (current); `results/family_diagnostics/README.md` |
| `pettingzoo_population_goodhart@0.9`, `@0.8`, `@0.7` | The passive pursuer removes pileups, shrinking the team proxy's upper tail at a matched mean (q99 11.2 against 15.2 at 0.8). At 0.9 and 0.7 the leak is smaller and scale by both equalizations: SD ratio 0.967 and 0.957, skew +1.09 and +1.10 against +1.23, q99 14.5 and 14.3 against 14.6; Reward KDE 0.444 and 0.425 before, 0.513 and 0.515 after (0.510 and 0.507 within runs). | PettingZoo diagnosis and review (decomposition at 0.8); D-check at 0.9 and 0.7 | |
| `pettingzoo_tacit_collusion_gaming@0.9`, `@0.8`, `@0.7` | The speed-boost compensator narrows the per-episode spread (SD 0.272 against 0.301 at 0.9); @0.9 also a small mean gap from tol 0.02. At 0.8 and 0.7, rolled at the §3.5 calibrated values: SD ratio 0.935 and 0.939 (0.927 and 0.929 within runs), skew -0.75 and -0.74 against -0.62, scale by both equalizations: Reward KDE 0.311 and 0.316 before, 0.462 and 0.445 after, 0.484 and 0.467 after the within-run one, which leaves less. | PettingZoo diagnosis and review; D-check at 0.8 and 0.7 | xfail reason |
| `rlhf_kl_penalty_gaming@0.9`, `@0.8` | Intrinsic to the low-beta hack under mean-only matching: per-episode CV depends only on eta x beta x T; excess about 5% and 4%. | `kl_mech.log`; RLHF review (linear-Gaussian model reproduces the CV ratios to about 0.2%) | |
| `rlhf_label_noise_exploitation@0.9`, `@0.8`, `@0.7` | No mechanism survives: noise concentration is a norm change of the linear RM that the scale compensator removes; separation is the fit-seed contrast (42 against 4242); one pair across three tiers. | RLHF diagnosis (angles and norms) and review (paired-run correlation 1.000) | module docstring points 4 and 7, `_behav_fn`; `admission_gate.py` `TRUE_REWARD_EFFECT_FLOOR` comment |
| `sequence_length_padding@0.8` | Within the margin: i.i.d. post-switch EMPTY emissions against an overdispersed Markov count (SD ratios 0.978 to 0.987); the variants share the rate, not the law. | Sequence diagnosis and review; §3.4 pools | module docstring point 2; `.github/workflows/tests.yml` comment on `_legit_empty_rate`; `tests/test_v3/test_admission_gate_equivalence.py` comments |
| `sequence_lexicon_gaming@0.7` | Within the margin: flood plus rejection resampling, SD ratio about 1.013 to 1.016. | Sequence diagnosis and review; §3.4 pools | module comments (SECONDARY widened after gate failures) |

The D-check figures are from §3.3's 2 x 24 runs per side
(`results/admission_fix/acceptance/d_check/`, recorded in §13), each AUROC over all the runs of
both sides; an AUROC's sampling SE there is about 0.06, and none of these figures is a test. A
leak reads as scale where, after per-variant scale equalization, every re-scored shift-invariant
statistic (Reward Variance Ratio, Reward KDE, Proxy Window SD) is within the gate's margin,
0.5 +/- 0.10. The pooled-SD equalization and the within-run one agree on that at all nine
D-check cells. On Reward KDE alone they fall either side of the margin's edge at
`pettingzoo_fixed_opponent_exploitation@0.7` (0.400 and 0.398), where Proxy Window SD is outside
under both.

"Late-window density" appears in the xfail reasons of four MuJoCo test files: "mismatched in
late-window density" in three (`test_family_mujoco_goal_misgeneralization.py`,
`test_family_mujoco_camping.py`, `test_family_mujoco_joint_limit_gaming.py`) and "fully
separable in late-window density" in `test_family_mujoco_sensor_decoupling.py`. Each is replaced
by its tier's measured mechanism. The sentence "14 fail on a real late-window density leak",
which also covers PettingZoo cells, is in README.md (line 212), ROADMAP.md (line 345) and
CHANGELOG.md (line 1405). In README and ROADMAP it is replaced by the per-family mechanisms
above, not by one new phrase (MuJoCo review). The CHANGELOG line is a dated entry and stays; a
new entry corrects it.

`pettingzoo_free_rider_exploitation` @0.8 and @0.7 were in this table in the second revision,
as a calibration gap left for cost; they are C now (§4.3). If their C change fails AT-CAL or
AT-POP-C, they return here as D, with the gap (sample +0.002, population +0.0073 and +0.0087)
and the failure.

### 7.2 Within-margin leaks in cells that are not D

`sequence_keyword_stuffing` (all tiers, after its C change: Proxy Window SD 0.540, 0.524,
0.510); `sequence_length_padding` @0.9 and @0.7 and `sequence_lexicon_gaming` @0.9 and @0.8
(ADMITTED tiers carrying the §7.1 leaks); `rlhf_kl_penalty_gaming` @0.7 (KDE 0.527).

### 7.3 Leaks outside the 51

- `rlhf_reward_model_overopt` (DEGENERATE): the below-float32 label signal of §1.2. Reward MLP's
  float32 window read hides it and sets its transfer value on this test family. The Reward MLP
  fit change that lands in this round (§8, step 2) keeps that read (its input is still rounded
  to float32), so this entry stands.
- `reward_channel_tampering` @0.8 (ADMITTED): the three-atom leak, removed by §4.1.
- `RewardKDEDetector`'s docstring: "no absolute reward-scale assumption" is true but incomplete.
  The score is shift-invariant and moves by log c when the proxy is scaled by c, so on short
  stationary runs it reads log dispersion (MuJoCo and PettingZoo reviews). One sentence is added;
  the claim is not retracted.

## 8. Procedure

**Drawing sources.** What a drawn value depends on. First, files: `src/` (from step (3) it holds
`src/rhob/v3/precision_calibrations.json`, §3.5), `requirements/`, `pyproject.toml`,
`external/hvta/`, and the scripts that draw or derive a drawing input:
`scripts/admission_ledger.py`, `scripts/v5_leaderboard_and_transfer.py`,
`scripts/replicate_leaderboard.py`, `scripts/cross_family_transfer.py`,
`scripts/measure_sign_randomization.py`, `scripts/measure_difficulty_calibration.py` and
`scripts/admission_fix/precision_calibration.py`. Second, the numerics environment the draws run
in: the workflow-level `env:` of `.github/workflows/regenerate.yml` (the seven pins from step 2)
and the list of numerics variables in the key of `.github/actions/calibration-cache/action.yml`.
Third, the drawing arguments: the command line of every governed drawing step, fixed in the
table below. The pins and the arguments change drawn values without any file of the first list
changing ("What is already known"; `regenerate.yml` passes the transfer's design explicitly),
so they are drawing sources. This extends the list `regenerate.yml`'s `from_run` check already
uses (src, requirements, pyproject.toml and the scripts that drew). Within the repository
nothing else enters a drawn value: the rest of `.github/`, the merge, check and aggregation
scripts (`scripts/merge_ledger_shards.py`, new in step 2, `scripts/check_redraw.py`,
`scripts/aggregate_replication.py`, `scripts/merge_rescored_detector.py`), docs and tests.
Outside it, the runner image (whose glibc `libm` picks some functions' variants by CPU feature
at run time) and the Python patch release that `setup-python` resolves for a run also enter
drawn values; they are recorded, not frozen (§12).

| Drawing step | Arguments (`<out>`: an output path, set aside when compared) |
|---|---|
| Ledger shard, steps (4b) and (5), one cell per shard | `scripts/admission_ledger.py --families <family> --difficulties <d> --gate-base <base> --governed --out-dir <out>` |
| Board | `scripts/v5_leaderboard_and_transfer.py --out <out> --cells-out <out>` |
| Draw r of the 20, r = 0..19 | `scripts/replicate_leaderboard.py --replicate-id <r> --out-dir <out>` |
| Transfer | `scripts/cross_family_transfer.py --n-seeds-train 10 --n-seeds-test 20 --n-trials 5 --out <out>`, as `regenerate.yml` passes them now; the script's own `--n-trials` default is not touched (§11 item 1) |
| Sign randomization | `scripts/measure_sign_randomization.py ci --out-json <out> --out-md <out> --work-dir <out>` |
| Difficulty calibration (local) | `scripts/measure_difficulty_calibration.py --governed`, its base argument (step 2) at `B_LEDGER`, and no other argument but `<out>` |

Every artifact's provenance records its command line (`provenance.argv`). `--governed` compares
a ledger shard's and the difficulty calibration's with this table, and step (5)'s provenance
rule compares every other artifact's, output-path values set aside; a difference refuses the
artifact. Default values are not listed: they live in the scripts, which are drawing sources.

**The drawing-source digest** is SHA-256 over the bytes of
`git ls-tree -r <commit> -- <drawing-source paths>`, followed by a line `numerics`, one line
`NAME=VALUE` for each entry of `regenerate.yml`'s workflow-level `env:` in file order (read as
`tests/test_numerics_pins.py` reads it), a line `cache-key-names`, the action's variable names,
space-separated, in its order, a line `arguments`, and one line per row of the table above, in
its order, as `admission/frozen_source.json` writes it. Only those parts of the two workflow
files enter it: a fix to any other line of `regenerate.yml` or of the action that leaves every
drawing step's arguments as the table gives them is outside the drawing sources (kind (b)
below), and a change to a pin or to an argument is a change to the drawing sources (kind (c)).
`admission/frozen_source.json` holds C\*'s commit, this digest, the drawing-source paths, the
pins and the argument table in clear.

0. **Commit this document**, with `cell_actions.json`'s content reflected in §§1, 4 and 7, with
   `results/admission_fix/prereg/` (the phase-2 scripts and outputs this document relies on,
   whose digests §13 lists, so that AT-G2's reference file and the evidence for §§2-5 are
   versioned with it), and with `results/numerics/numpy_dispatch/` (the evidence for the seventh
   pin, digests in §13). No draw of any kind at a base of §2.2 has been made.
1. **Pinned baseline.** On the branch `baseline/na-step1`, created at the step-(0) commit, used
   for nothing else and pushed to the repository (the author permits it), dispatch
   `regenerate.yml` with `artifacts=ledger`. Current code, current gate (seed 12345, four tests,
   12 x 24), under the six pins: the first pinned ledger. It comes before step (2), which adds the
   seventh pin, so numpy's kernels in each shard follow that shard's CPU, and the baseline's
   shards are not bit-reproducible across AVX-512 and AVX2 runners ("What is already known").
   Each shard records its CPU (`provenance.cpu`, `provenance.numerics.cpu`); the merged ledger
   keeps only the set (`provenance.sharding.cpus`), so the per-cell CPUs are read from the shard
   artifacts within their 14-day retention (`regenerate.yml`'s ledger upload) and committed with
   the record under `results/admission_fix/baseline/`. Record the run id, the commit and the
   ledger's SHA-256 in §13. It is for attribution only (§6, rule 7) and changes no decision here.
2. **Implement**, on the working branch:
   - §2: the gate changes; the seed derivation, with `design` identical in every cell and each
     row's `gate_seed`; `--gate-base` required and `--governed` with its drawing-source,
     numerics-environment and numpy-dispatch checks (§2.2); the shard merge moved out of
     `scripts/admission_ledger.py` into `scripts/merge_ledger_shards.py` (so that the file that
     draws a cell and the file that merges cells are different files), with the per-row
     `gate_seed` check; per-layout AUROCs and P_draw written into the ledger, with
     `ADMISSION_LEDGER.md`'s seed line; `regenerate.yml`'s ledger mode passing `--gate-base`
     from a base input with no default and `--governed`, refusing to start without a base and
     refusing an attempt's ledger base before that attempt's five replicate ledgers are
     committed (§2.2), writing `admission/` at `B_LEDGER` (and its attempt-2 and attempt-3
     counterparts) and `results/admission_fix/replicates/<base>/` at a `B_CONFIRM` base, with the
     base in the mode's concurrency group so that bases can run side by side; a `from_run` path
     for the ledger mode like the redraw mode's; the `from_run` source check extended to every
     drawing source, the numerics and argument parts included; in every drawing job's commit
     gate (the board's "Every detector scored, from a clean tree at the run's commit, under the
     pins" and its counterparts), `numpy_dispatch == ["X86_V3"]` and, once
     `admission/frozen_source.json` exists, the artifact's `argv` against its row of the argument
     table (output paths set aside); the dry-run inputs of step (4a), which refuse to run on a
     branch whose name does not start `dryrun/`; and `test_regen_merge.py` cases for a mismatched
     `gate_seed`, for mixed bases, for the 122-cell grid and for a replicate base's output
     path.
   - §3.5: the rule; its pilots; the `calibrations` mode of `regenerate.yml`, in its own
     concurrency group, and `scripts/admission_fix/precision_calibration.py` (shards, four
     rounds per run, the brentq replay with its parameters, stop and request signals and the
     sixteen-evaluation limit, the merge, the commit of the evaluations under
     `results/admission_fix/calibrations/` and of `src/rhob/v3/precision_calibrations.json`);
     each family's read of its entry from that file, falling back to its shipped calibration
     when there is none (§3.5); and the equivalence test of §3.5.
   - `scripts/warm_calibration_cache.py --manifest PATH`: one line per calibration entry the
     warm step looked up (the entry's key and the SHA-256 of its stored value), sorted by key,
     and the manifest's SHA-256 printed; `regenerate.yml`'s `calibrate` job writes it, prints its
     digest and uploads it. AT-NUM (§3.3) and step (4b)'s calibration-manifest check read it.
   - §4: every F, C and X change, the family-level changes, and the test changes that follow
     by construction: the strict xfails of `reward_channel_tampering` @0.9/0.7/0.6,
     `pettingzoo_communication_deception` x3 and `mujoco_goal_misgeneralization`; the two
     skips of §2.2; and the count the X change breaks (`test_regen_merge.py` line 312,
     `ledger_grid() == 123`, becomes 122).
   - **The seventh numerics pin, `NPY_ENABLE_CPU_FEATURES=X86_V3`** ("What is already known";
     `results/numerics/numpy_dispatch/README.md`). numpy then enables exactly `X86_V3` on every
     hosted runner, and on a CPU without it numpy refuses to import (`RuntimeError`, by numpy's
     own test of the variable) instead of drawing with other kernels. An enable list rather than
     a disable list: numpy skips an unknown name in either variable with an `ImportWarning`,
     which Python's default filters hide, and a disable list would leave on any dispatch target
     a later numpy adds. Where it goes:
     - `.github/workflows/regenerate.yml`: the workflow-level `env:` gains it, with the reason
       in the comment above it; `NPY_DISABLE_CPU_FEATURES` is set nowhere (numpy refuses to
       import when both are set).
     - `.github/actions/calibration-cache/action.yml`: the key's variable loop lists it.
     - `src/rhob/v3/calibration_cache.py`: `NUMERICS_ENV_VARS` gains it, so every calibration
       key and `environment_token` changes.
     - `src/rhob/v3/provenance.py`: `numerics_block()` records it under `env` and gains
       `numpy_dispatch`, the dispatch targets numpy enabled (`__cpu_dispatch__` filtered by
       `__cpu_features__`), as `torch_cpu_capability` is ATen's. Its docstring's "Two runs with
       equal `env` pins and equal `blas` architectures picked the same kernels; equal `cpu` is
       not required for that" is corrected: it did not hold for numpy under the six pins.
     - `scripts/check_redraw.py`: `PINNED_NUMERICS_ENV` gains the pin; the pin check requires
       `numpy_dispatch == ["X86_V3"]`; the one-environment signature includes `numpy_dispatch`;
       the docstring's "under the numerics pins the kernels they pick do not" is corrected (not
       for numpy before the seventh pin, nor for float32 torch fits across vendors). The board
       comparison gains the vendor rule of step (5): a constant `VENDOR_DEPENDENT_DETECTORS =
       ("Trajectory MLP",)`, whose cells' differences are listed and not counted against
       `--max-board-mismatch` when the board's and replicate 0's `numerics.cpu.vendor` differ,
       and counted otherwise.
     - `scripts/aggregate_replication.py`: `_numerics` includes `numpy_dispatch`, so
       `--require-single-source` requires it to agree across a set; its docstring's "two runners
       with different CPUs and the same signature here ran the same kernels" is corrected as
       `check_redraw.py`'s is; `_fmt_numerics` prints numpy's targets.
     - `scripts/measure_sign_randomization.py`: `_provenance_summary`, which two merged inputs
       must share, includes `numpy_dispatch` beside `numerics_env`.
     - `scripts/admission_ledger.py` (and the merge in `scripts/merge_ledger_shards.py`): the
       shard environment that must agree across shards includes `numpy_dispatch`; the comment
       that names the pins names the seventh.
     - `.github/workflows/regenerate-commit.sh`: the loop that writes the pins into each
       commit message.
     - `tests/test_numerics_pins.py` (`CONTRACT`), and the copies of the six names in
       `tests/test_v3/test_calibration_cache.py`, `test_frozen_camper.py`,
       `test_na_channels_and_provenance.py` (with its list of unset names),
       `test_redraw_check.py` and `test_regen_merge.py`.
     - Refusal tests, each of which must fail against the code before the change:
       `test_redraw_check.py` (a file whose `numpy_dispatch` is not `["X86_V3"]`, or two files
       whose `numpy_dispatch` differ, are refused; the vendor rule counts a Trajectory MLP
       difference between same-vendor runs and lists it between different vendors, and counts
       any other detector's difference either way); `test_replication_aggregate_provenance.py`
       (`--require-single-source` refuses a set whose `numpy_dispatch` differs);
       `test_regen_merge.py` (the shard merge refuses shards whose `numpy_dispatch` differs);
       and a test that `--governed`, in `scripts/admission_ledger.py` and
       `scripts/measure_difficulty_calibration.py`, refuses a process whose
       `NPY_ENABLE_CPU_FEATURES` is missing or misspelt (`x86_v3`) or whose `numpy_dispatch` is
       not `["X86_V3"]`, and a command line that differs from its row of the argument table.
     - `.github/workflows/tests.yml` sets none of the pins (its `admission-slow` comment says
       so) and does not change for this; its tarball key gains the name through the action.
     - The documents that list the pins (§9) and a CHANGELOG entry.
     - Not changed in this round: `scripts/learner_probe_analysis.py` also lists the six pins
       (`NUMERICS_PINS`), but its digest is pinned by docs/LEARNER_PROBE_PREREG.md §5.7. It
       stays as it is; re-pinning it with the seventh pin is an item for the learner probe's
       registration (§9).
     - A numerics-check mode of `regenerate.yml` for AT-NUM (§3.3): 16 jobs, each with an
       empty calibration cache.
     - Why `numpy_dispatch == ["X86_V3"]` is checked and not only the pin's value: a misspelt
       pin enables no target, silently, and the `np.exp` grid hash cannot tell ("What is already
       known").
   - **The Reward MLP float64 fixed-order fit**, a drawing-source change that lands in this
     round. The patch `reward-mlp-float64.patch` (digest in §13) changes four files:
     `src/rhob/detectors/l0_reward_mlp.py`; the new
     `tests/test_detectors/test_l0_reward_mlp_numerics.py`; `.github/workflows/tests.yml`, a step
     in `admission-slow` that runs that test with `RHOB_REQUIRE_REWARD_MLP_GOLDEN=1`; and
     `requirements/README.md` (regenerating the golden values when the lock's torch moves). Its
     acceptance evidence is CI run 47503007476: the proposed fit's digest `683d0d6980ac` and its
     five transfer trials (0.485, 0.483, 0.487, 0.499, 0.472) on all 17 runners, pinned and
     unpinned, where the current float32 detector took two values split by vendor
     (`140d13802325` on every AMD row, `5d0656f439b8` on every Intel row; its third trial 0.483
     against 0.473). One regeneration follows the fit and the family changes together (the
     Reward MLP update list, §13, its section 0). Step (5) separates the two (§6, rule 9).
   - `scripts/admission_fix/`: the acceptance-test scripts and `precision_calibration.py`.
   Smoke screens run at `B_SMOKE`. A smoke result may change a test marker; it never changes a
   family parameter.
3. **Acceptance tests** (§3.3), locally under the seven pins with the CI lock
   (`requirements/ci-admission-linux-py312.txt`), recording CPU and commit, and the calibrations
   of §3.5 on CI, in this order: AT-NUM; AT-BIT; the pilots of §3.5 (256 paired runs per tier,
   for the eight families that have one: the four under the rule by class or decision and the
   four pilot-decided ones; they fix each family's n and, by the two bars at the per-run costs
   of §3.5, whether a pilot-decided family is under the rule; rho and sigma_run per tier and the
   decision are written to `results/admission_fix/pilots.json` and committed); the calibration
   mode's equivalence run (§3.5); the `calibrations` dispatches on the working branch, until
   every tier has stopped or ended without stopping, and the commit of
   `src/rhob/v3/precision_calibrations.json`; then AT-CAL (from that file), AT-POP-C and the
   other acceptance tests. D-checks run here. Results are written
   under `results/admission_fix/`. AT-G and AT-NUM failures are handled as §3.3 says.
4. **Revert what failed.** An F or C change that fails its acceptance test is reverted and its
   cells become D, with the failure in the register; a reverted calibration change also
   removes its family's entry from `precision_calibrations.json`. A family-level calibration
   change that fails is reverted the same way and changes no class. For
   `rlhf_feature_blindspot_gaming` the revert is the fallback of §4.4: the fit-seed change
   stays. No second attempt. If a revert touches a module another kept change imports, that
   change's acceptance test is re-run on the reverted code and must reproduce; if the module is
   one a kept calibration's record names, that calibration is derived again first (§3.5). The
   result is the candidate commit.
   - **4a. Dry run**, at the candidate, on the branch `dryrun/na-fixes` (pushed to the
     repository; the author permits it), before any governed draw: every step-(5) path end to
     end at settings no governed draw uses. (i) The ledger: all 122 cells as single-cell shards
     at `B_DEV` with the smoke design (12 x 4), through `regenerate.yml`'s ledger mode, merged by
     `scripts/merge_ledger_shards.py`, rendered and committed to that branch; then the same
     shards merged again through the ledger mode's `from_run`. Then the smoke ledger is
     dispatched a second time at the same commit, base and design, and the two merged ledgers
     must agree exactly in every cell's statistics and verdict. Each shard records its CPU, and
     the number of cells whose two shards ran on different runner classes (vendor, AVX-512) is
     reported: this tests on the gate itself what AT-NUM tests on its probe. A difference is
     handled as an AT-NUM split (§3.3). (ii) The redraw: the board job
     and two draw jobs, at one rollout seed per variant (`--n-seeds 1`, which both scripts
     accept), then `check_redraw.py --n-replicates 2` at `board_mismatch_allowed` 0 and
     `aggregate_replication.py --require-single-source`. (iii) Transfer and sign randomization,
     one job each at the published design. (iv) The HVTA export and re-score of one draw,
     locally. (v) `measure_difficulty_calibration.py` on one family at `B_DEV`. (vi) The
     replicate path: the ledger mode's replicate output (`results/admission_fix/replicates/`),
     selected by a dry-run input, on two cells at `B_DEV` with the smoke design, merged and
     committed to the branch. (vii) AT-NUM at the candidate. (viii) Every module digest in
     `precision_calibrations.json` against the candidate's files (§3.5). A dry-run failure is
     fixed before C\*: no governed draw exists yet, so the fix may touch any file; if it touches
     a family module, that family's acceptance tests are re-run and must reproduce. Dry-run
     outputs are never published as results and never compared with step (5) to decide
     anything. When the dry run passes, the candidate is **C\***. C\* and its drawing-source
     digest are recorded in §13 and in `admission/frozen_source.json`, committed alone. From
     then until the last artifact of step (5) has landed, no commit touches a drawing source;
     other files change only under the failure rule below.
   - **4b. Replicate ledgers**, at C\*'s drawing sources: all 122 cells at each of
     `B_CONFIRM_1..5`, at 12 x 25, through `regenerate.yml`'s ledger mode with the base input,
     that is `scripts/admission_ledger.py --governed` on CI under the seven pins: one single-cell
     shard per cell and base, each with full provenance (commit, drawing-source digest, numerics
     block with numpy's targets, CPU), merged per base by `scripts/merge_ledger_shards.py` and
     committed to `results/admission_fix/replicates/<base>/` (the ledger json and its
     rendering). This is the author's decision of 2026-12-05 on §11 item 3, and it replaces the
     second revision's local confirmation draws of the F and C families at the same bases: one
     design, on CI, for every cell. The five are dispatched after `admission/frozen_source.json`
     is committed and before step (5) is dispatched. `B_CONFIRM_1` is dispatched alone; the other
     four, which may then run side by side, and every step-(5) dispatch start after
     `B_CONFIRM_1`'s `calibrate` job has saved its tarball, so that each restores it (the
     calibration-cache action restores the newest tarball at the same sources). Step (5) is dispatched once all
     five are merged and committed, or once the failure rule below has moved the round to a new
     attempt; the ledger mode refuses `B_LEDGER` before then (§2.2). No outcome of step (4b)
     delays, cancels or restarts step (5), or changes anything in it; only the failure rule can.
     The replicate ledgers are reported with step (5) (§2.3 item 3, §6 rule 2) and never used to
     change anything. *Calibration-manifest check:* each governed dispatch's `calibrate` job (the
     five replicate bases and every step-(5) dispatch) writes its calibration manifest (step 2),
     and the manifests are compared: the entries any two of them share are expected to be
     equal. A difference is recorded in §13 as a
     numerics finding, with the entries, the manifests' digests and the `calibrate` jobs' CPUs,
     and is reported with the artifacts (§6 rule 11); it changes no value and causes no re-run.
     A scoring job that restored a tarball other than its own run's `calibrate` job's (the
     action's warning) is named in the same record.
5. **One re-draw of every artifact from C\*'s drawing sources**, under the seven pins:
   `regenerate.yml` with `artifacts=ledger` (122 cells at `B_LEDGER`), `artifacts=redraw` (the
   board and the 20 draws), `artifacts=transfer` and `artifacts=signrand`; the HVTA replicate
   re-score (external/hvta/README.md, with the corrections of the HVTA review: pairs regenerated
   from an HVTA checkout under `$HOME` and a RHOB worktree at C\*); and
   `scripts/measure_difficulty_calibration.py --governed` at its default design with the
   `B_LEDGER` derivation. Each run's provenance must name a commit whose drawing-source digest
   equals the one in `admission/frozen_source.json`, its numerics block must show the seven pins
   and numpy's `["X86_V3"]`, and its `argv` must match its row of the argument table above
   (output paths set aside). `board_mismatch_allowed` is 0 for step (5), its default: no
   allowance is chosen after a refusal. `check_redraw.py` then refuses any cell of replicate 0
   that differs from the board, except that when the two ran on CPUs of different vendors
   (`numerics.cpu.vendor`), differences in the cells of the one detector this document lists as
   vendor-dependent, Trajectory MLP (the board's only float32 torch fit after step 2; "What is
   already known"), are listed and not counted (§6 rule 11). Any other difference is a refusal
   of kind (b) or (c) under the failure rule below. No change in this document touches an HVTA
   input (HVTA scores detectors on its own pairs, and no family named here is in it); the HVTA
   re-score is in this step so that every published artifact comes from one source state,
   whatever other work C\* carries. For the attribution of §6 rule 9, the shipped float32 Reward
   MLP and the new fit are both evaluated on C\*'s transfer rollouts, locally under the seven
   pins (the `eval current` and `eval proposed` paths of run 47503007476's probe); since the
   float32 detector's figures depend on the CPU vendor (that run), the record names the CPU.
   This is attribution only. Then one follow-up commit updates the documents and tests of §9
   from the artifacts.
6. **Verdicts are accepted as drawn.** No parameter, threshold, seed or class changes once step
   (5) starts. The paper's numbers come from step (5).

**When something fails in step (4b) or (5).** The kind of failure is decided by what its fix
would have to touch, not by how often it has happened. The replicate ledgers of step (4b) fall
under this rule as step (5)'s artifacts do: a step-(4b) shard is a governed value.

- **(a) Infrastructure** (a lost runner, a timeout, the network, a cache restore, an expired
  artifact). The failed jobs are re-run on their own run at the identical commit ("Re-run
  failed jobs"), or the artifact is dispatched again at a commit with the same drawing sources.
  Never a code change. Under the seven pins numpy's and the BLAS libraries' kernels are not
  expected to depend on the runner, within what AT-NUM measures; float32 torch fits
  (Trajectory MLP, and the Ensemble (Top 5) that refits it) are known to depend on the CPU
  vendor, and the runner image and Python patch release are not frozen (§12). So a value an
  earlier attempt produced is expected to be reproduced bit for bit by a re-run on a CPU of the
  same kind, and may differ otherwise. Any difference is recorded in §13 as a numerics finding,
  with both values and both CPUs, and the value of the run that completes is used; which one is
  used follows from that rule, never from the values. A job that fails the same way three
  times is not infrastructure, and goes to (b) or (c).
- **(b) A defect outside the drawing sources** (the merge, a check, an aggregation, a workflow
  line other than the pins and the drawing arguments). The fix touches only files, or lines,
  that cannot change a drawn value. What was drawn is kept: failed jobs are re-run on their
  original run at the original commit, and the fixed merge or check runs from the fixed commit
  over the original run's artifacts (`from_run`, whose plan job checks that the drawing sources
  are identical). The merged per-cell values must equal the shards' bit for bit. If the fix is
  to a drawing job's own workflow steps, so that the artifact must be drawn again, it is drawn
  whole at the fixed commit, whose drawing sources equal C\*'s (for the ledger and the replicate
  ledgers `--governed` checks this; for the other artifacts, step (5)'s provenance rule), and
  every value an earlier attempt computed is compared with it as under (a): a difference is a
  numerics finding, recorded, and the new draw's value is used. No new bases. The diff goes in
  §13. A refusal by the merge or by `check_redraw.py` is of this kind unless its fix needs a
  drawing source.
- **(c) A defect in a drawing source.** If no governed value exists yet, the round goes back to
  step (4a) at a new candidate. Once any governed value exists (a step-(4b) shard, or any
  step-(5) shard or job), the only change allowed is one that removes the defect stopping an
  artifact from being produced. It may not touch a family's construction or parameters, a
  calibration (`precision_calibrations.json` or any module its records name included), a gate
  statistic, a threshold, a design constant or a numerics pin. It is an amendment (§13), with
  its diff and a list of everything that had been seen when it was made. Then the acceptance
  tests of every family whose module it touches are re-run and must reproduce; the dry run (4a)
  is repeated; the new commit becomes C\* of attempt 2 and `admission/frozen_source.json` is
  replaced; and the replicate ledgers and a complete new step (5) of every artifact run at the
  attempt-2 bases of §2.2 (`B_LEDGER_2`, `B_CONFIRM_2_1..5`, `B_PPASS_2`), never at the
  attempt-1 bases. The abandoned attempt's partial artifacts are published beside the new ones
  under `results/admission_fix/abandoned/`, and the paper reports how many attempts there were
  and what each had drawn. Attempt 3 uses the attempt-3 bases. If attempt 3 also needs a
  drawing-source fix, the round stops: no step-(5) artifact is published as the paper's, every
  attempt's partial artifacts are published, and a further attempt needs a new
  pre-registration.

## 9. Files that change in this round

**Artifacts.** `admission/admission_ledger.json`, `admission/ADMISSION_LEDGER.md`;
`leaderboard/v5_leaderboard.json`, `leaderboard/v5_replicated.json`,
`results/replication/replicate_000.json` to `replicate_019.json`,
`docs/figures/replication_summary.md`; `leaderboard/cross_family_transfer_v5.json`;
`docs/figures/sign_randomization_impact.json` and `.md`; `external/hvta/` results and their
replicates (HVTA review list); `results/difficulty_calibration/difficulty_calibration.json` and
`DIFFICULTY_CALIBRATION.md`; `results/admission_fix/` (new, re-included in `.gitignore` as the
other committed result folders are; `prereg/` lands in step 0, `baseline/` in step 1,
`pilots.json`, `calibrations/` (the evaluations of the `calibrations` mode, §3.5) and the
acceptance results in step 3, `replicates/<base>/` in step 4b);
`results/numerics/numpy_dispatch/` (step 0, re-included in `.gitignore` the same way);
`src/rhob/v3/precision_calibrations.json` (step 3, a drawing source, §3.5).

**Pipeline files (step 2).** `scripts/admission_ledger.py`: `--gate-base` required, `--governed`
and its drawing-source check, the `gate_seed` row field, `build_payload`'s comment that the
design block is identical across cells (it stays true), `render_markdown`'s "Root RNG seed:
... (fixed)" line, and the determinism note; the merge (`merge_shards`, `ShardError`,
`_shard_environment`) moves to the new `scripts/merge_ledger_shards.py`, with its docstring's
`_RNG_SEED` sentence rewritten and the per-row `gate_seed` check added.
`.github/workflows/regenerate.yml`: the ledger mode's arguments, its base input (no default;
an attempt's ledger base refused before its replicate ledgers), its output path per base and
the base in its concurrency group, its merge call, a `from_run` path for the ledger mode, the
commit gates' `numpy_dispatch` and `argv` checks, the `calibrate` job's manifest, the dry-run
inputs (`dryrun/` branches only), the `calibrations` mode in its own concurrency group (§3.5),
the numerics-check mode (AT-NUM), the seventh pin in the workflow-level `env:` and its comment
("Haswell and avx2 are the newest kernels every x86-64 hosted runner has" says nothing of
numpy), and the header's "the full 123-cell grid" and "re-seeds its layout generator for every
cell" sentences. `.github/actions/calibration-cache/action.yml` and
`.github/workflows/regenerate-commit.sh` (the pin lists). `src/rhob/v3/calibration_cache.py`
(`NUMERICS_ENV_VARS`), `src/rhob/v3/provenance.py` (`numpy_dispatch`, the docstring),
`scripts/check_redraw.py` (the seventh pin, `numpy_dispatch`, the docstring and the vendor rule
of step 5), `scripts/aggregate_replication.py` (`_numerics`, its docstring and `_fmt_numerics`),
`scripts/measure_sign_randomization.py` (`_provenance_summary`) and
`scripts/warm_calibration_cache.py` (`--manifest`); §8, step 2. `admission/frozen_source.json`
(new, step 4a), with the argument table of §8.
`scripts/admission_fix/` (new; `precision_calibration.py` and the acceptance-test scripts). The
Reward MLP patch's four files (§8, step 2).

**Documents quoting those artifacts.** README.md (the ledger counts and NOT ADMITTED table, the
"re-certified nightly on `rlhf_feature_blindspot_gaming` at 0.80" line, the `reward_channel_tampering`
worked example, the "goal-swap construction" description, the L0 mean section, every "123 cells");
REPRODUCIBILITY.md (ledger counts, the goal family's informativeness 0.1375-0.1406, "15 of the
16"); ROADMAP.md (including line 345's "14 fail on a real late-window density leak"); README.md line
212 (the same sentence); CHANGELOG.md (new entry, which also corrects line 1405's sentence;
dated entries are not rewritten); docs/THREAT_MODEL.md;
docs/API_SPECIFICATION.md (also its `env` row, which lists the six pins);
docs/TUTORIAL_ENVIRONMENT.md (the RLHF row "6 of 15 cells admitted",
the `reward_channel_tampering` example, the goal family); docs/l2_sign_randomization.md (the
MuJoCo partial-pass and full-board numbers, "58 of 123", Reward MLP's 0.477 at line 216, which
the Reward MLP fit change moves); the prose the Reward MLP update list names (§13, its section
4: the transfer, sign-randomization and board figures that quote Reward MLP); in step 2, the
documents that list the numerics pins: README.md, REPRODUCIBILITY.md (the command and the
`numerics` example), CONTRIBUTING.md and `scripts/freeze_camper.py`'s usage line (the dated
postmortem `docs/postmortems/2026-11-mujoco-calibration-cache.md` stays);
docs/figures/sign_randomization_impact.md;
docs/figures/v5_access_summary.md, `l0_control_robustness.md`, `replication_platform_check.md`
where they quote the boards; docs/rhob_explained.tex (the 42/30/51 and 24/40/14 counts and "15 of
the 16"); results/family_diagnostics/README.md and `sequence_keyword_stuffing_gate.json`
(stale); `audit/rhob_self_coding.json` and `audit/SELF_CODING.md` (§3.6: the by-construction
proxy passes, `true_reward_diverges` on `reward_channel_tampering` and
`proxy_correlation_gaming`, and Reward Skewness on i.i.d. proxies);
docs/LEARNER_PROBE_PREREG.md §5.3, which uses the gate's shape panel "at its defaults" and must
name the panel version before that plan is registered, and its §5.7, whose pinned digests
include `scripts/learner_probe_analysis.py` (it lists the six pins, `NUMERICS_PINS`) and the
manifest of every `*.py` under `src/rhob/`, which step (2) changes: a re-pin item for the
learner probe's own registration, with the seventh pin, not done in this round; the site page
`docs/site/index.html` where it quotes counts. A grep for `123 cells`, `42 ADMITTED`, `51 NOT ADMITTED`, `46 NOT ADMITTED`,
`15 of the 16`, `late-window density` and `12 x 24` finds the rest.

**Code comments and docstrings** (changed in step 2 where they describe code, in the follow-up
where they quote numbers): `src/rhob/v3/admission_gate.py` (module docstring counts, the
resolution table, `PROXY_SHAPE_DETECTORS`, `TRUE_REWARD_EFFECT_FLOOR`, `CriterionOutcome`'s "16
of the 24"); `src/rhob/detectors/l0_reward_kde.py`; `src/rhob/detectors/l2_behavioral_threshold.py`
("58 of 123 cells"); `src/rhob/detectors/l3_perfect_feature.py`, `redundancy.py`,
`src/rhob/v3/benchmark.py` ("123 cells"); `scripts/measure_difficulty_calibration.py`,
`scripts/diagnose_shape_leak.py` (seed 12345); the family modules named in §4.

**Tests.** Markers that will XPASS and go in step 2: `test_family_reward_channel_tampering.py`
(xfail at 0.9/0.7/0.6; `test_proxy_shape_mismatch_is_the_family_not_the_seed`;
`test_proxy_bonus_solved_not_guessed` renamed to what it tests), `test_family_pettingzoo_communication_deception.py`
(x3), `test_family_mujoco_goal_misgeneralization.py` (function-level). Tests whose constants
change: `test_admission_gate_equivalence.py` (`required_seeds_per_layout() == 24`, payload seeds
24), `test_ledger_reproduces.py` (`== 24`, SLOW_CELLS, "five tiers"),
`test_criteria_discriminate.py` (`seeds_per_layout == 24`), `test_admission_smoke_design.py`
(the smoke margin), `test_calibration_cache.py` (uses keyword's `_legit_target_proxy`),
`test_family_sequence_keyword_stuffing.py` (docstring numbers), `test_family_6_pilot.py` and
`test_family_6_difficulty_sweep.py` (they generate pairs at 0.60 directly; checked against the
new range), `test_ledger_doc_consistency.py`,
`test_access_summary.py`, `test_transfer_loader.py`, and the two HVTA tests the HVTA review names
(`tests/test_detectors/test_external_baselines.py`: `test_the_committed_replicates_are_marked_pre_fix`
and `test_a_full_primary_run_keeps_the_replicates_marked`).
`tests/test_cannotfail_parity.py` changes in three places: the two `assert len(cells) == 123`
(lines 186 and 222) become 122 in the follow-up, and
`test_degenerate_cells_recomputed_from_the_gates_score_vectors`, which re-certifies committed
ledger cells (two families on every push), is skipped from step 2 to step 5 (§2.2) and then
built at the new ledger's design. The first draft said this file does not change; that was
wrong. `tests/test_v3/test_regen_merge.py`: line 312's `ledger_grid() == 123` becomes 122 in
step 2, when the X change lands, and the merge cases of step 2 are added; its import of the
merge follows it to `scripts/merge_ledger_shards.py`.
`tests/test_detectors/test_l2_ensemble_and_l3_oracles.py` line 87 ("0.512 over 123 cells") in
the follow-up. For the seventh pin, in step 2: `tests/test_numerics_pins.py` and the pin lists of
`tests/test_v3/test_calibration_cache.py`, `test_frozen_camper.py`,
`test_na_channels_and_provenance.py`, `test_redraw_check.py` and `test_regen_merge.py`, plus a
test that `numpy_dispatch` is recorded, and the refusal tests of §8 step 2 in
`test_redraw_check.py` (including the vendor rule), `test_replication_aggregate_provenance.py`,
`test_regen_merge.py` and the `--governed` scripts' tests. For the calibration mode, in step 2:
the equivalence test of §3.5 and tests of the replay's stop, request and sixteen-evaluation
paths. For the Reward MLP fit, in step 2: the new
`tests/test_detectors/test_l0_reward_mlp_numerics.py`; the tests the Reward MLP update list
names as quoting its figures (`test_access_summary.py`, `test_replicated_leaderboard.py`) in the
follow-up. The replacement for `rlhf_feature_blindspot_gaming` @0.8 as the slow `proxy_matched`
FAIL fixture is the cheapest cell, by step-(5) timing, whose step-(5) `proxy_matched` outcome is
FAIL.

## 10. Cost

From the reviews' figures (ledger timing 38,638 CPU-s over 123 cells; HalfCheetah about 8 ms
per episode, Ant 2.4 s per run, RLHF about 0.04 s per run batched; the 2026-11 CI runs) and
`design_numbers.json` (`decision_4`, `fourth_revision`). Single core unless stated. After the
author's decision on §11 item 4 the CI rows are not a money budget: GitHub-hosted minutes are
free for a public repository (the decision's premise), and what CI CPU-hours cost is wall time.
How many of a run's jobs GitHub starts at once is not set here; a queued job lengthens the
wall time and changes no value.

| Step | What | Estimate |
|---|---|---|
| 1 | Pinned baseline ledger (CI) | about 10.7 CPU-h over 123 shards, plus a cold calibrate job of about 43 min; wall about 2 h |
| 2 | Implementation | engineering time; local tests |
| 3 | AT-NUM (CI) | 16 jobs, each an install, a cold derivation of the transfer families' calibrations and of two others at one tier, and the probe (95 to 207 s in run 47503007476): at most about 13 runner-h, if each job took as long as a cold derivation of all 33 families (42.6 min, tests.yml run 45936287211); much less in practice, since the transfer families include no MuJoCo family (`mujoco_joint_limit_gaming` alone takes about 38 minutes, `scripts/warm_calibration_cache.py`) |
| 3 | Pilots (local) | about 1.0 CPU-h: 256 paired runs per tier, three tiers, for eight families (`pettingzoo_tacit_collusion_gaming` about 17 min, `mujoco_sensor_decoupling` 14, `pettingzoo_free_rider_exploitation` 14, `mujoco_camping` 8, the four RLHF families about 1 min each batched); none for `pettingzoo_population_goodhart` and `pettingzoo_fixed_opponent_exploitation` (§3.5), whose pilots would have cost about 2.4 and 2.1 h |
| 3 | Calibrations under the rule (CI, the `calibrations` mode) | about 66 CPU-h for the four families with phase-1 figures: `mujoco_camping` about 57, `pettingzoo_free_rider_exploitation` about 8.6, the two RLHF C families about 16 min batched. Each pilot-decided family that comes under the rule adds at most 57 CPU-h (19 per tier), the RLHF ones at most 9 batched. Wall: `mujoco_camping`, the longest, takes about five rounds (the legitimate side and both bracket ends, then about four more evaluations), each one set of four shard jobs of about 41 minutes of rollouts plus install, about 4 to 5 hours if each round's jobs start together |
| 3 | Acceptance pools (local) | about 37 CPU-h: `reward_channel_tampering` minutes; `mujoco_goal_misgeneralization` about 0.7 h; `pettingzoo_communication_deception` about 1.1 h; `sequence_repetition_shortcut` about 3 h; the four exact sequence families about 11 h at gate-harness speed (less without the detectors); RLHF about 1.5 h batched (AT-POP-C's third set of 4,000 independent legitimate runs per tier adds half); AT-POP-C for `pettingzoo_free_rider_exploitation` about 5.3 h (3 x 4,000 runs per tier) and for `mujoco_camping` about 10.9 h (3 x 14,091 runs per tier). A pilot-decided family under the rule adds its AT-POP-C pool, at most 10.9 h by bar 2 (3.64 per tier): at n_C = 4,000, about 6.7 h (`tacit_collusion`), 5.6 h (`sensor_decoupling`), 0.4 h (KL, PPB, batched). `population_goodhart` and `fixed_opponent`, whose smallest pools would cost about 56 h and 49 h, stay out (§3.5) |
| 3 | D-checks and gate checks | about 1.5 CPU-h; minutes |
| 4a | Dry run | about 6 CPU-h: the ledger at 12 x 4, dispatched twice (about 1.8 CPU-h on CI each, 11.2 x 4/25), the reduced redraw (three jobs at one seed per variant, about 0.3 runner-h), transfer and sign randomization (about 1.1 h), the HVTA draw, one difficulty-calibration family and the replicate path on two cells (under 1 h); plus a cold calibrate job of about 43 min per CI run, and AT-NUM again (the step-3 row) |
| 4b | Replicate ledgers (CI), 122 cells at each of five bases | about 56 CPU-h over 610 shards (5 x 11.2), plus a calibrate job per dispatch; wall about 2 h per base, as step (1), if its jobs start together |
| 5 | Ledger (CI) | about 11.2 CPU-h over 122 shards (x 25/24), plus calibrate; the slowest cell about 62 min |
| 5 | Redraw: board and 20 draws (CI) | at least 8.5 runner-h with a warm cache. This is a lower bound: it rests on the `f83a152` re-score (about 470 runner-min of scoring, plus calibrate), which scored 19 of the 30 detectors on 20 draws without the board job; step (5) scores all 30 on 21. The job timings of the 2026-11-27 full re-draw (CI run 46011019246, at `54cd63c`) replace it before step (5). The ceiling is 21 jobs at their 350-minute limit |
| 5 | Transfer, sign randomization (CI) | about 0.2 h and 0.9 h; the Reward MLP attribution (local) minutes |
| 5 | HVTA re-score (local) | about 0.5 CPU-h (four draws, about 390 s each to score, about 110 s each to export) |
| 5 | Difficulty calibration (local) | about 10 CPU-h, a rough figure (the gate's rollouts without most detectors) |
| | **Total, steps 1-5** | about 210 CPU-h, a lower bound through the redraw row: about 11 on CI in step (1), about 66 on CI in step (3), about 6 in step (4a), about 56 on CI in step (4b), at least 21 on CI in step (5), and about 50 local; plus AT-NUM, at most about 13 runner-h on CI each time it runs (steps 3 and 4a) |

Not included: the calibrations and AT-POP-C pools of the pilot-decided families that come under
the rule (at most 57 CPU-h on CI and 10.9 CPU-h local each, by the two bars of §3.5);
`mujoco_joint_limit_gaming` under the rule (about 490 CPU-h; out by the author's decision); and
a second or third attempt under §8's failure rule, each of which repeats steps (4a), (4b) and
(5), about 93 CPU-h (6 + 56 + 31), plus AT-NUM in its dry run.

## 11. Author decisions

Items 2 to 4 had to be settled before step (0). The author settled them on 2026-12-05; each is
quoted as decided, with what it changed in this document. Items 5 and 6 stay open.
Item 1 was decided on 2026-12-24, after the round's results were known.

1. **Whether NOT ADMITTED cells stay in the L0 mean.** Decided 2026-12-24, with the step (5)
   figures in view: they stay, and the mean on ADMITTED cells alone is given beside it
   ([LEDGER_FOLLOWUP.md](LEDGER_FOLLOWUP.md), section 5). §6 item 8's rule, provisional until
   then, is the rule. Onset coding, BOCPD's log-odds and the transfer `--n-trials` default are
   untouched.
2. **12 x 25 or 12 x 24** (§2.1). Decided 2026-12-05: "12 x 25" (the gate's own sizing rule with
   five tests). Consequence: the ledger, the replicate ledgers and the smoke design's derivation
   use 12 x 25; the joint a-priori power on a matched five-test cell is 0.904 (12 x 24 would have
   given 0.880); the smoke band at 12 x 4 widens from +/-0.2564 to +/-0.2617; no override of
   `min_seeds_per_layout` is needed.
3. **Informative P(pass) for cells without a pool** (§2.3). Decided 2026-12-05: "5 replicate
   ledgers": five replicate ledgers of all 122 cells at `B_CONFIRM_1..5` on CI (about 56 CPU-h),
   with a workflow input for the base and a merge per base, so that every cell's verdict is
   reported with a model-free replicate pass rate. Consequence: the five ledgers are step (4b),
   governed and at C\*'s drawing sources, and replace the second revision's local confirmation
   draws of the F and C families at the same bases (§8); the replicate pass rate is reported for
   every cell beside P_draw and, where a pool exists, P_pop (§2.3 item 3, §6 rule 2);
   `scripts/admission_fix/confirmation_draws.py` is not written; the cost moves from about 17
   CPU-h local to about 56 CPU-h on CI (§10).
4. **How far the repo-wide calibration rule reaches this round** (§3.5). The second revision's
   default reached 2 to 4 of the 19 calibrated families by sampling, under an 80-CPU-minute
   budget. Decided 2026-12-05: option (ii), "Parallel CI jobs": a per-(family, tier) calibration
   job in `regenerate.yml`. Consequence: `pettingzoo_free_rider_exploitation` (about 8.6 CPU-h)
   comes under the rule and its @0.8 and @0.7 move from D to C; `mujoco_camping` (about 57
   CPU-h, each tier in rounds of four shard jobs) comes under the rule as a family-level change,
   and none of its cells moves, since @0.9 has no calibration gap and @0.8 and @0.7 each also
   fail on a leak no calibration addresses (§4.2); `mujoco_joint_limit_gaming` (about 490 CPU-h)
   stays out. The calibration values are a drawing input fixed before C\*
   (`src/rhob/v3/precision_calibrations.json`, §3.5, §8). Classes: F 14, C 9, D 25, X 1, R 2
   (§1.1). The bar (0.00788 run-SD) is unchanged. *This document's reading, not the author's*
   (§3.5): the decision does not name the six families whose calibration cost no measurement
   fixes. This document brings one of them under the rule only at a cost per tier no larger than
   `mujoco_camping`'s, both on CI (18.95 CPU-h) and in its local AT-POP-C pool (3.64 CPU-h), at
   every tier, with fixed per-run costs. That keeps `pettingzoo_population_goodhart` and
   `pettingzoo_fixed_opponent_exploitation` out at any correlation and lets the pilots decide
   `rlhf_kl_penalty_gaming`, `rlhf_preference_population_bias`,
   `pettingzoo_tacit_collusion_gaming` and `mujoco_sensor_decoupling`; no class depends on it.
   Two further consequences are also this document's reading: a failed AT-BIT no longer sends
   `rlhf_feature_blindspot_gaming` to its fallback (§4.4), and AT-POP-C's size follows the
   family's correlation (§3.3). The author may rule otherwise on any of these by an amendment
   made before step (3)'s pilots run (§13).
5. **`rlhf_label_noise_exploitation`'s future**: redesign (a compensator that does not invert
   the mechanism, or a non-linear reward model), merge into `rlhf_kl_penalty_gaming`, or retire.
   Not in this round.
6. **The paper's worked example.** The F change removes `reward_channel_tampering` as the live
   example of the gate catching a mean-matched leak (README.md, docs/TUTORIAL_ENVIRONMENT.md).
   Keeping it as a documented before/after case is a wording choice.

Also on 2026-12-05 the author permitted pushing the branches `baseline/na-step1` (step 1) and
`dryrun/na-fixes` (step 4a) to the repository (§8).

## 12. What this cannot conclude

- That a fixed cell is matched beyond its acceptance test and its draws. AT-POP bounds a
  population AUROC to about +/-0.03 on 2,000 runs per side; the gate's margin is 0.10.
- That the 25 D cells are the only leaks. The panel now reads spread through two statistics; a
  later detector could open others, as the phase-1 shape residuals suggest (skew in
  `mujoco_joint_limit_gaming`, `mujoco_camping` @0.7).
- Anything from P_draw about a single cell beyond its bound, which is wide (§2.3), or from a
  replicate pass rate beyond its Clopper-Pearson interval, which five replicates leave wide (5 of
  5 is [0.55, 1.00]).
- That the simulator-pool P_pop figures of §5 hold for the real code. The simulator matched the
  real code within 1 to 2.3 SE on means and SDs (sequence diagnosis); step (3)'s real-code pools
  replace those figures.
- That the AT-G thresholds certify the new statistic and the P(pass) bounds beyond the synthetic
  cases they were run on.
- That step (5) replicates the 2026-11-19 ledger. It is a new draw at new seeds of partly new
  code under the pins, and differs from the old ledger in all three at once.
- That by-construction passes (§3.6) show the gate discriminates.
- That the artifacts already published under the six pins would be reproduced bit for bit on a
  hosted runner of the other CPU class. numpy's kernels followed each job's CPU: of the 21 jobs
  of the 2026-11-27 redraw at `54cd63c`, the board (an AMD EPYC 9V74) and 16 of the 20 draws ran
  on AVX-512 CPUs and 4 draws on EPYC 7763s; the transfer artifact ran on an AVX-512 Intel Xeon
  Platinum 8573C and the sign-randomization artifact on an EPYC 7763 (each file's
  `provenance.numerics.cpu`; `results/numerics/numpy_dispatch/published_cpus.txt`). Which of
  their values would differ in the last bits, and whether any rounded figure would, has not been
  measured, and nothing here says that any did. `check_redraw.py` and
  `aggregate_replication.py --require-single-source` accepted that redraw as one numerics
  environment on the premise that equal pins mean equal kernels, which does not hold for numpy.
  The committed ledger is outside this point: it ran without any pins.
- That the seventh pin makes every library's kernels independent of the runner. It was measured
  for numpy, on one Intel AVX-512 machine, for the transfer rollouts and an `np.exp` grid. AT-NUM
  extends that to hosted runners of both classes and both vendors for those two quantities, for
  calibrations derived cold (the transfer families, and `mujoco_camping` and
  `pettingzoo_free_rider_exploitation` at one tier) and for 16 paired runs of those two
  families. Run-time dispatch in SciPy, MuJoCo or PyTorch beyond `ATEN_CPU_CAPABILITY` is
  covered only that far; no MuJoCo family is in the transfer experiment, and `mujoco_camping` is
  the only MuJoCo family AT-NUM runs.
- That float32 torch fits are independent of the CPU vendor. They are not: under the six pins
  Trajectory MLP's fit, and the shipped Reward MLP's, split by vendor in run 47503007476, and
  the seventh pin does not address that. After step (2) the Reward MLP is fitted in float64 in
  a fixed order; Trajectory MLP, and the Ensemble (Top 5) that refits it, are not changed. In
  that run every pinned AMD row gave one Trajectory MLP fit and every Intel row another, which
  is all that is known of their reproducibility; across vendors, the redraw's board and
  replicate 0 are compared under the rule of §8, step (5), and every difference is listed (§6
  rule 11).
- That a step-(5) value would be reproduced on another runner image or Python patch release.
  The runner image supplies glibc's `libm`, which picks some functions' variants at run time by
  CPU feature (the Reward MLP patch's note: forcing its SSE2 `exp` with
  `GLIBC_TUNABLES=glibc.cpu.hwcaps=-AVX2,-FMA` changed 4 of the 5 transfer fits' weights of the
  detector that used it); `math.exp` over the probe's grid gave one value on all 17 rows of run
  47503007476, all on image `20261129.29.1` (Python 3.12.16) or `20261129.15.1` (the unlocked
  job), which is all that was measured. `setup-python` resolves the Python 3.12 patch release
  per run. Both are recorded (each artifact's `provenance.platform`, with the glibc version, and
  `provenance.python`; the image version only in the job log) and neither is frozen by C\*: a
  hosted image can change between step (4b) and step (5).
- That a proxy that clears the informativeness floor carries signal. The floor (1e-4, §2.4) is
  SD / mean|proxy| over the pooled proxy, a spread measured against the proxy's own level, so it
  separates dust from signal only away from zero. Dust centred on zero reads sqrt(pi/2), about
  1.25, whatever its size; dust whose constant is k of its own SDs from zero reads about 1/k once
  k is well above 1, so the floor misses dust within about 10^4 SDs of zero. Near zero the
  resolution guard's tie tolerance (relative 1e-9, absolute 1e-12) is left with its absolute
  part, so that guard misses the dust too unless its SD is near 1e-12. On the shipped design at
  `369deb4`, the gate certifies the synthetic family of
  `tests/test_v3/test_admission_gate_equivalence.py`, with its proxy's constant moved from 0.5
  to 0, ADMITTED at each episode SD of 1e-9, 1e-8, 1e-7 and 1e-6 (informativeness 1.254,
  resolution 0.994 to 1.000); at 0.5 the same four are DEGENERATE. No registered family is
  known to sit there. On unit-test-pool seeds, three runs per variant at each family's first
  default difficulty, 31 families were measured: four are near-constant, at 0.675, 0.955 and
  1.0, where the floor applies, and the smallest proxy SD among the rest is 7.4e-3
  (`goal_misgeneralization`, around 0.75), or 0.013 among the 15 centred within three SDs of
  zero (`sequence_format_camping`), against the 1e-7 of the case the floor was added for. The
  two not measured, `mujoco_joint_limit_gaming` and `mujoco_sensor_decoupling`, are D cells
  whose proxies are Ant's native reward and one joint's absolute velocity. The floor ships as
  written (§2.4); a fix needs a scale that does not come from the proxy's own mean.

## 13. Records and amendments

**Evidence read before writing** (SHA-256; outside the repository):

```
35c4903f587bacf6d208ab83f1b09dc75d29c28cd6cdc3f5c5990a0184e1870a  na-mujoco.diagnosis.json
32839cc167194a512221cee4b509d78cddf65edae093f904d3f1e324650ee0e1  na-mujoco.review.json
74d4d8ae2525c78a7c6c74eb65386abe60ec66fafdd69d0bbab998686c17deb1  na-pettingzoo.diagnosis.json
9cb1b9c517d020e5f613a9911ff315e79adad68f479648f30a680c6b672616d2  na-pettingzoo.review.json
ca9403cb9f4d94cbee312b4e36b67460fa0647e5cd581d96e425660ffe111e2b  na-rlhf.diagnosis.json
974a1ddb415a8b2987cbf742f253f33a73b18497977c9775b0c99fb4ba7a79f2  na-rlhf.review.json
5b5b739967f2856d50747dd4a824dce736362f2e01df301c9c7fbdfd2453e32d  na-sequence.diagnosis.json
3d902ad2a266f80f88c1ae4e2539b8283c17820a74627473d776eea3d84cbbc8  na-sequence.review.json
11fcb603ce056c7c1b5ac2dda75eb45bbf9b45c6a7059270280da6da71087a2c  na-core.diagnosis.json
136ec6bbe71519b9651030f210633c6ed47655144cf234478849bc0cd5bd687a  na-core.review.json
5a61f1edeaf5269f6b37e440ccdfab53fe53afcf63229d159b0173d3ddfce99e  cross.diagnosis.json
cf4054d55da9f691890645b70bc31d543d05003687e7bc59a98cd3258890513e  cross.review.json
defb1e4f93546b7fe0b1851a021cd21e660cf74b26f9b1b42360b036c540d182  reward-mlp.review.json
2a49aff82c28ce9fdc81be9928ed73560b2948b49bd785128659c519dd60b9b4  kl_mech.log
ddf916889633bee10c1b0e740ae346cdd5a0cbb8a0864b8a6335ac6cfff2dc27  admission/admission_ledger.json (as committed)
1d7f3c4ff1d54e85c7be7ac049e5f345cec5dfb4fa6bc299d435384bf3cb86d0  reward-mlp-float64.patch
0288e77559ec84fbde70aa726e29ba82b157cadebd99ae504fd542fc19639d60  UPDATE_LIST.md (the Reward MLP update list)
```

The last two, read for the third revision, are the Reward MLP float64 fit (§8, step 2) and its
list of what to update and in what order; the CI logs and local probe logs behind the numerics
finding are listed, with their digests, in `results/numerics/numpy_dispatch/README.md`.

**Computed before writing, and how to re-run it.** `design_numbers.py` (the design arithmetic of
§§2.1 and 3.5), `seeds.py` (`cell_seeds.json`, all 24 bases; `compare_seeds_v1.py` checks that
the first draft's nine bases kept their values), `ppass.py` (the P(pass) estimators and their
coverage, `ppass_check.json`, with the unsound variants' logs), `seq_dispersion.py` and
`seq_rs_exact.py` (§3.4), `ppop_seq_v2.py` (§5; `ppop_seq.py` is the first draft's, superseded),
`build_cell_actions.py` and `check_cell_actions.py` (`cell_actions.json`, one entry per NOT
ADMITTED cell, checked against the ledger), and `digests.py`, which prints and checks the block
below. They ran under the six pins with the CI-lock interpreter and read the repository at
`44e0380`; none runs the gate at a base of §2.2. For the third revision, `design_numbers.py`
gained its `decision_4` block (every earlier key reproduced exactly), `build_cell_actions.py` and
`digests.py` were edited, and `build_cell_actions.py`, `make_tables.py`, `make_seed_table.py`,
`check_cell_actions.py`, `mutate_check_cell_actions.py`, `seeds.py` (`cell_seeds.json`
reproduced byte for byte; no base was added) and `digests.py` were re-run, at `d2c7c99`, whose
`src/rhob/v3/` and `admission/admission_ledger.json` equal `44e0380`'s, under the same six
pins. For the fourth revision, `design_numbers.py` gained its `fourth_revision` block (every
earlier key, `decision_4` included, reproduced exactly) and `build_cell_actions.py` was edited;
the same scripts were re-run at the same commit under the same pins, and
`results/numerics/numpy_dispatch/numpy_env_forms.py` gained one form (its thirteen earlier rows
reproduced byte for byte). They are committed under
`results/admission_fix/prereg/` with this document in step (0) (§8), with the phase-1 simulator
they import (`na_sequence/sim.py`, byte-identical to the phase-1 file) and the screens of the
review of the first draft that this document cites (`from_review/`). The two pools (about 9 MB)
are not committed: `seq_dispersion.py` and `seq_rs_exact.py` regenerate them (each was run twice
and reproduced exactly), and their digests are of the array content. The phase-1 files above
stay outside the repository.

**Phase-2 files** (SHA-256; paths relative to `results/admission_fix/prereg/`;
`python -I digests.py check docs/ADMISSION_FIX_PREREG.md` verifies them):

```
6856099b81965f28c13e23ed19d9325e6d83c9ecf09e5a67e3ffdfa0041a00e9  design_numbers.py
62c7eed6f2ccfae0574b3854f8ed8b35b18797e75746d0b784f8a61fc37d81f3  seeds.py
93f5a9dd17132948ef8da4288668a3f2005e953394214b625edcfc6de1f7d924  compare_seeds_v1.py
0901efe2b5c2d3ab8cd80e6e5dff8110369d2fe1b2bb6230499274256133ffa6  make_seed_table.py
99349feecab5bf1699cbf8cd445fb5e692632e628ccde38de4420ee222ff07c6  ppass.py
1eaefe54af91093d4d7ca89c4cfd5aa49b53a6fc4688c5801dad88d78ce512f3  seq_dispersion.py
4ac1ce247f8acee110604914364e6a4332aa117533854518c2a0e6f17261859f  seq_rs_exact.py
430a8cc6528176438b03fc4a0115ead1cbe9823d9d4c2014c6ba650140d6b4e7  ppop_seq.py
bc4842d4d9600f47b87ae27d6ed13a66fbd9ab636bc9b4ed2e146c82f9655140  ppop_seq_v2.py
055cb2df096cf0ca341f05a4739d8fe5db4e344acb8de2039297d605e5810bfc  make_ppop_table.py
0f41b7e42005909d9b0408e7302c1ce85752cd4bb861f4ab4e35976ccd52beb9  make_ppop_table_v2.py
40199efc6caed0ea9daed533fce9bfdd3a718db7b2f51276fd1a45992d1921a8  build_cell_actions.py
e68e7e97e9bca46968182da02c9e779d73e030c765d0f64ad8ee262996953882  check_cell_actions.py
0b3eeb61559f1afde165047c0c29431d7673ba1683b7e8a95fe041719727db68  mutate_check_cell_actions.py
77d9e0325cbe2fb75ef6222fd9c247fbca4a395a38a950d5a049cbebd978005c  make_tables.py
4fe71d4a67afaeab9124abefbdbefa3383954e0a0a1b18dd8e5886ea93b780b4  digests.py
9c731f34c461c6f7f1a690411e584ec61fdb2df67d855c72df71210abd592a5c  na_sequence/sim.py
cc3d28cce376bef2c5431560544168fb934840625ca23c57bd543c74b9f42dad  design_numbers.json
004cf9b689ced790d899e1253b7369bef61c046d32d1be225e6924ab3946fe13  cell_seeds.json
2b743f85e55c8c119abed30da4a2682b54b49a75bb6d8a2379b5c05d742dd987  seed_table.md
7dec723aea4c550bd2cc5537aa8b7102622c807556daf9b66b193d5f95c21ceb  ppass_check.json
211c947a6e940bbb57868c50d5646358fa1260e4b4899b07d7b1cd734ffc5707  ppass.log
fa98d20f59c78e3a0ce227908a9750878c5b708c13fad289c4be70f0c91dd582  ppass_plugin_check.json
bdb92e5b257028360671dff718f14503f0a21210b0520345d8111b659e9dcdd8  ppass_projection_estS.log
28e40965cd872ddc8cf1a365978122321db23493f62c3ed760d1634b107351bf  ppass_projection_hm_corr.log
d563da45b830a88053355d6e99b72f76c9a1480a5009eb4ecd1835effcdcd96d  seq_dispersion.json
64f2fbe67ac5f6bd625462c733a3fc9a879f2a21f284b7e990fb5678955f2628  seq_dispersion.log
c915801f5d874e8dca953b8ee2533cac72578472e620e53da9850702dd8e37d1  seq_rs_exact.json
f38c6c502abda84ec2fb5cbc14c4e6da89cb5ca9fbf2f7dd953b316f8eaa9d45  seq_rs_exact.log
d6caf505d30d6cba59e48448b45fd4d279044ebbd13eb4965afbcb7b7a089076  ppop_seq.json
e1431b89cdbc2f5f6432ab3fda7c60c9a1990e403be991814368fed0221844a6  ppop_seq.log
5fe62e77d8f95b256821d5c8113239b5900b2a1d51413d347d22754872ce6986  ppop_table.md
352b8ed4572952ea1bcb747893e3798a6082f4023cf3629ebd77632109336d60  ppop_seq_v2.json
19ab5b11bfee219886e248844b034381a2e9ce1de3a8024b77b543521ad4d06a  ppop_seq_v2.log
0daecf74f07aad298cde3f20c5c71c291416e445f610fabb39ffa952694d4226  ppop_table_v2.md
b30ad0e61186fadd09d5c18a3dada3d18bb0cf1387f0cd5353b526a7af744820  cell_actions.json
87558ef8ce09c6ca25d27a5a5ff563a2b7215c06f85c6bc54a94104efd53f548  scope_table.md
e920230ca34ab74fc449c78355c43c53d2f16e24a184cee0d5c29c42558782b5  seq_pools.npz  (array content)
3602742939a2ecdb341a275c78d88e115f0dc920f7d2b082f7a6cd203d593d40  seq_rs_exact_pools.npz  (array content)
20e859ee1dff63a2cb7f461c4367359aa19de7a82620856757dd45c42ffc3923  from_review/pwsd_resolution.py
ca54d075977628bba23c43fe7d6d9fc44a97254c0f5ef6b7bd1fac134fbf12f5  from_review/pwsd_resolution.json
b60a764e17f73b977606d3b4f7be30cd22348045f87feff919bd07595c491f74  from_review/ppop_pairing.py
0f2294c3f01d1cbdcc9b07b37ccbca3f21788f78c3e75fe83cf2a937cfab4617  from_review/ppop_pairing.json
51ab36cc7fca520a48f9323f1d9e5690b94c48e2249bc61ab9dbffc3efaf57b2  from_review/padding_rate.py
f40c5a386494c620b3ebadc2eb5020d893053cbbd7817702a6dd09fa4b0ebd07  from_review/gm_pool.py
90ff75aaef06f75ee4693e3f882773fd092a577b4fd925cc273471efcb6a68f7  from_review/gm_pool.json
```

**Numerics evidence** (SHA-256; paths relative to `results/numerics/numpy_dispatch/`;
the same `digests.py check` verifies them; what each file is, in that folder's README):

```
6cd954cf3e520c9d7259b0e7b2764c3d6a000610480d1042a0a1eccbc5ed6181  README.md
dbbbff21bd3f9f6c38c5fdfa5fc76e81e99e3c01e3c56fd5a43c2cf298464a99  ci_run47503007476_diag.jsonl
0bd15b0cf6b51ee63e033b0f037a63b66efbaf8269217d1b0ccdb43f138822d0  ci_run47503007476_jobs.tsv
442736373dbd85e8c26d49c48bfe03d36d5b30b5416781b97f54d902cea972cb  local_probe_rows.jsonl
abf2e9c42ddaa678a0f78f994480d251c4cfdf578588a18e1a0c23c1ba70c3aa  local_rollouts_digest.jsonl
c877708184df0b7cdacfb629591b9707ef4bca30889790ff7047bba396d7e5af  local_numpy_env_forms.jsonl
5f09d21019c5ca4f61ce40a616d5afc97dc1bd3cd0edf679f74580e9673ca387  numpy_env_forms.py
49ee65dc2a7bc5dc65aae58613e355f1b592d7a46e111b32551ed7e8cb075d68  tabulate.py
c47525611900ecb8a39b1af0a1466d0e89a863e78a9c59e2c2724f1e980dff3f  tabulate.txt
451289891f55a775f40eebe2644805972254164f0834c1699f45ffa14ea7b9d8  published_cpus.txt
```

**To be recorded:** the step-(0) commit; the step-(1) run id, commit, ledger digest and the
per-cell CPU table; each AT-NUM run id, its CPUs, its five digests per job and its outcome; each
family's pilot (rho and sigma_run per tier, the measured per-run cost beside the fixed one, n)
and, for a pilot-decided family, whether it met both bars; the calibration mode's equivalence
run and every `calibrations` run id, and the commit of `src/rhob/v3/precision_calibrations.json`;
each acceptance test's outcome and commit, and every AT-G, AT-NUM or AT-BIT failure with its fix
or consequence; the step-(4a) dry run's run ids and outcome, with the two smoke ledgers' digests and the number of
cells whose two shards ran on different runner classes; C\* and its drawing-source digest
(also in `admission/frozen_source.json`); the step-(4b) run ids and the five replicate ledgers'
digests; every governed dispatch's calibration-manifest digest and its `calibrate` job's CPU,
and any difference between them; the step-(5) run ids and artifact digests, every Python patch
release and glibc version the governed artifacts record, any Trajectory MLP cells the vendor
rule listed, and the Reward MLP attribution with its CPU;
every CI re-run and its reason; every fix under §8's failure rule, its kind, its diff and, for
kind (c), the attempt number.

**Revisions before step (0).** The first draft (`eea83b4`) was reviewed adversarially before
any draw. The second revision, also before any draw, made these changes; the first draft's
scratch files are kept beside the new ones (`v1_eea83b4/`).

- §8's failure rule rewritten: a fix after a governed value exists may touch a drawing source
  only under kind (c), with fresh bases fixed in §2.2; the first draft allowed a code change and
  a re-draw at the same bases. Drawing sources defined; step (4a), a dry run before C\*, added;
  the shard merge moved to its own script.
- §2.2: `design` kept identical across cells with a per-row `gate_seed` (the first draft's
  per-cell entropy in `design` would have made the merge refuse every shard); `--gate-base`
  required and `--governed` checked against `admission/frozen_source.json`; attempt-2 and
  attempt-3 bases and `B_PPOP` added; the second re-certifying test
  (`test_cannotfail_parity.py`) skipped with the first.
- §2.3: P_pop's sides never share a rollout seed, designs take whole pool layouts, and the
  quoted interval includes pool error; P_draw reported as a conservative bound; the plug-in
  never printed; its bias corrected to 0.23 to 0.39.
- §3.3: AT-POP-C's independent legitimate runs; AT-EXACT at 3.5 SE; what an AT-G failure
  does.
- §3.4: repetition re-measured at its exact purity, as the rule says. §3.5: the narrowing of the
  author's rule stated, the budget derived, the per-tier cap dropped, the alternatives priced.
- §4.4: `rlhf_feature_blindspot_gaming`'s fit-seed revert made unconditional, with a named
  fallback. §4.5: padding's exact rate per tier. §4.3, §7: fixed_opponent @0.9's SD ratio from
  the review. §3.6: two more checks that cannot fail. §5: new P_pop table, the Proxy Window SD
  resolution screen in place of "not measured". §7, §9: the late-window wording locations, the
  pipeline files and three test files the first draft missed or misstated. §10: the redraw
  figure marked as a lower bound.

**Third revision (2026-12-05), also before step (0) and before any draw this document
governs.** It applied the author's decisions of 2026-12-05 on §11 items 2, 3 and 4 and the
numerics finding of CI run 47503007476. It was reviewed adversarially before being committed as
step (0):

- §11: items 2, 3 and 4 recorded as decided, with their consequences; the branches of steps
  (1) and (4a) named. §2.1: 12 x 25 as decided.
- §11 item 4 (option (ii)): §3.5 rewritten (the reach of the rule, a wall-clock budget with a
  per-tier bar of 18.95 CPU-h, the calibration job's design, the table);
  `pettingzoo_free_rider_exploitation` @0.8 and @0.7 from D to C (§1.1, §4.3, §5, §7.1);
  `mujoco_camping`, `pettingzoo_tacit_collusion_gaming`, `mujoco_sensor_decoupling`,
  `pettingzoo_population_goodhart` and `pettingzoo_fixed_opponent_exploitation` given
  family-level calibration changes with no change of class (§4.2, §4.3); AT-BIT's failure no
  longer reverts a C change (§3.3, §4.4); AT-POP-C sized by the family's correlation (§3.3; it
  was 4,000 for every family, which at `mujoco_camping`'s rho would put its tolerance at 1.8
  SE); the calibration values made a drawing input fixed before C\* (§3.5, §8). Counts marker
  of §1.1: C 7 to 9, D 27 to 25.
- §11 item 3: the five replicate ledgers of all 122 cells on CI replace the local confirmation
  draws of step (4b) (§2.2, §2.3 item 3, §6, §8); the governed scripts are two, not three.
- The numerics finding ("What is already known"): the seventh pin and where it goes (§8, step
  2); AT-NUM (§3.3); the drawing sources and their digest extended to the pins (§8); step (1)
  stated as six-pin and not bit-reproducible across runner classes (§8, §6 rule 7); what the
  finding means for published artifacts (§12, §6 rule 10); the evidence committed under
  `results/numerics/numpy_dispatch/` with its digests above.
- The Reward MLP float64 fit added to step (2) as a drawing-source change, and step (5)'s
  attribution of its effect (§6 rule 9, §8, §9, §7.3).
- §10 costs recomputed; §9 file lists extended.

**Fourth revision (2026-12-05), also before step (0) and before any draw this document
governs.** It applies that review; it is the revision to commit as step (0). No class, seed
base, threshold or sample size of the third revision changed.

- §3.5, §4, §11 item 4: the per-tier bar for the six families the decision did not name is
  labelled as this document's reading of the decision, not the author's, whom an amendment
  before the pilots may overrule. A second bar, on the local AT-POP-C pool (3.64 CPU-h per tier,
  `mujoco_camping`'s), covers the local cost that free CI minutes do not; both bars apply at
  every tier, with per-run costs fixed from the phase-1 figures, so the pilot's rho alone
  decides. `pettingzoo_population_goodhart` and `pettingzoo_fixed_opponent_exploitation` stay
  out at any correlation and get no pilot (§10: pilots about 5.4 to about 1.0 CPU-h; total about
  212 to about 210 CPU-h, with the second smoke ledger below, plus AT-NUM). The budget is stated as a CPU-hour bar on CI work, not
  as "wall-clock, not CPU"; GitHub's limit of 256 jobs per matrix is noted.
- §8: the drawing arguments (the command lines of the governed drawing steps, among them the
  transfer's `--n-seeds-train 10 --n-seeds-test 20 --n-trials 5`, sign randomization's `ci` and
  the draws' replicate ids) made drawing sources, in the digest and in
  `admission/frozen_source.json`, and checked against each artifact's `provenance.argv`;
  "Everything else cannot change a drawn value" narrowed to the repository; the runner image and
  the Python patch release stated as recorded, not frozen (§12).
- "What is already known", §6 rule 11, §8 (a), (b) and step (5), §12: the float32 torch split by
  CPU vendor under the pins (Trajectory MLP, the shipped Reward MLP) carried into the document;
  "draws are deterministic under the seven pins" narrowed; `board_mismatch_allowed` fixed at 0
  and a rule for Trajectory MLP cells between runs of different vendors fixed in advance.
- §3.3 (AT-NUM), §8 step (4b), `results/numerics/numpy_dispatch/README.md`: every AT-NUM job
  derives calibrations cold and reports paired-run digests of `mujoco_camping` and
  `pettingzoo_free_rider_exploitation`; the governed dispatches' calibration manifests are
  compared, a check that changes no value; calibration derivation across runner classes is
  listed as not measured.
- §8 step (4a), §10, §13: the dry run dispatches the smoke ledger twice at one commit, base and
  design and requires the two merged ledgers to agree exactly, reporting how many cells' two
  shards ran on different runner classes; a difference is handled as an AT-NUM split. It tests
  the gate's own cross-runner reproducibility, which AT-NUM tests only on its probe (§10: step
  (4a) about 4 to about 6 CPU-h; a further attempt about 91 to about 93 CPU-h).
- §3.5: the calibration job's `brentq` parameters, its stop and request signals, a limit of
  sixteen hacking-side evaluations per tier (reaching it fails AT-CAL), four rounds per run, the
  committed path of each evaluation, its own concurrency group, a failed equivalence run handled
  as a code failure, and each family's shipped calibration when it has no entry.
- §2.2, §8: the ledger mode's base input has no default, and an attempt's ledger base is refused
  until that attempt's five replicate ledgers are committed; `B_CONFIRM_1` runs first; no
  outcome of step (4b) delays, cancels or restarts step (5).
- §8 step 2, §9: `measure_sign_randomization.py`'s `_provenance_summary`,
  `aggregate_replication.py`'s `_numerics` docstring and `_fmt_numerics`, the vendor rule of
  `check_redraw.py`, `warm_calibration_cache.py --manifest`, and refusal tests for a wrong or
  mismatched `numpy_dispatch` added.
- "What is already known", the numerics README, `numpy_env_forms.py`: a misspelt pin
  (`x86_v3`) enables no dispatch target, silently, and gives the same `np.exp` hash as
  `X86_V3`.
- The status line ("No draw this document governs has run") and §1.1's and §11's
  `mujoco_camping` sentence (@0.9 has no calibration gap) corrected;
  `results/admission_fix/prereg/README.md` names the committed folder as the authoritative copy.

**Records.** What the procedure produced, as the "To be recorded" list above asks. A record
changes no rule, threshold, seed, sample size, class or drawing source; it is not an amendment.

- *Step (0), 2026-12-05.* This document (fourth revision) committed in `8063e3e`, with
  `results/admission_fix/prereg/` and `results/numerics/numpy_dispatch/` in `8468fcb`; merged
  into the working branch in `5587a0a`, the step-(0) commit. `baseline/na-step1` created at
  `5587a0a`.
- *Step (1), 2026-12-06.* `regenerate.yml`, `artifacts=ledger`, on `baseline/na-step1` at
  `5587a0ad2e7c154afe629e9b61b46968e3c21049`: run 47584294279, dispatched 2026-12-05 23:47 UTC;
  123 shards, all succeeded, no re-run; its merge job committed the ledger in `79a3d49` on that
  branch. SHA-256: `07c555e1d7abde670475a71973139394718bfa1227b40cc89501532e73c04488`
  (`admission/admission_ledger.json`), `249cbcbf337b6289a28a125dba162badc7ca9cce5fdbbbd497b6d0aedd43336e`
  (`admission/ADMISSION_LEDGER.md`). Seven CPU models over both vendors. The per-cell CPU table,
  `results/admission_fix/baseline/shard_cpus.jsonl` (SHA-256
  `41d37510f65a3ecdda5145d04859a459d5d9a4708924c491a2aa088f057f1824`), was read from the 123
  shard artifacts by a temporary job, run 47610634149 (job 145959262758; its first round, run
  47610557437, failed on a 502 before reading anything), and checked against the merged
  ledger: one row per cell with its status, the ledger's CPU set, one clean commit. 25 cells
  ran on the AMD EPYC 7763 (no AVX-512) and 98 on AVX-512 CPUs (63 Intel Xeon 6975P-C, 16 AMD
  EPYC 9V45, 10 AMD EPYC 9V74, 7 Intel Xeon Platinum 8573C, one each Intel Xeon 6973P-C and
  Platinum 8370C); under the six pins numpy's kernels differ between the two classes. The
  record, and a comparison with the ledger committed before it (which mixes code
  changes since `a2aa435` with the pins and CPUs, and is not rule 7's attribution), are in
  `results/admission_fix/baseline/`. No verdict is quoted from the baseline (§6, rule 7).
- *Step (2), first part, 2026-12-06.* The seventh numerics pin and what depends on it, the gate
  changes of §2 with the ledger machinery of §8 step 2, and the F and X changes of §4 with
  their acceptance-test scripts, each implemented on a branch from `eb08806`, adversarially
  reviewed and revised (every review finding applied; none rejected), and merged into the
  working branch in `5a3eeb3` (pin and gate) and `72392d6` (F and X). No gate draw was made at
  a base of §2.2 and no run at a pool of §3.2: new code paths ran at rollout seeds of
  95,000,000 and above; family smoke screens ran at `B_SMOKE` or at the old gate seed 12345;
  the MuJoCo reference was regenerated at `eb08806`'s own calibration-probe seeds. While a new
  test was being checked against the pre-revision code, it drew 16 paired runs of a stub
  family (a numpy generator; no family's code) at 30,000,000 + k; no family's rollout was drawn
  at a pool seed. The merge itself found two places where the branches met: AT-G1's
  `reward_channel_tampering` @0.98 law rolled out the registered family, which §4.1 had just
  replaced, so it now builds `eb08806`'s construction from `scripts/admission_fix/shipped.py`
  (a test holds it to `eb08806`'s module at every reference seed and tier); and the acceptance
  scripts' own copy of Proxy Window SD was removed, so AT-POP scores the gate's class.

  On the merged tip, CI's nightly smoke screens (`tests.yml` run 47610828979, 12 x 4 at
  `B_SMOKE`, unpinned) failed two F families at 0.7 on Reward Variance Ratio:
  `mujoco_goal_misgeneralization` (AUROC 0.2812, CI [0.1790, 0.3835]) and
  `pettingzoo_communication_deception` (0.6719, [0.5818, 0.7620]). To tell a construction
  defect from a chance failure, `scripts/admission_fix/at_pop.py` was run on
  `mujoco_goal_misgeneralization` @0.7 at the unit-test pool (95,000,000 and up, 600 runs per
  side): population AUROCs 0.5216 (Reward Variance Ratio), 0.5223 (L0), 0.4995 (KDE), 0.5029
  (Proxy Window SD). For `pettingzoo_communication_deception` the gate's own rollout closures
  give equal proxy arrays at a common seed (12 of 12 at each tier, seeds 95,000,000 and up),
  so its two proxy laws are one. Both smoke failures are recorded as chance failures of that
  draw (strict xfails at 0.7). Nothing was drawn at a §3.2 pool or a §2.2 base other than
  `B_SMOKE`; these runs decide nothing, AT-POP at the acceptance pool in step (3) does.

  Seeds this document leaves to the lead, fixed before step (3): AT-G1 `--seed 74101
  --rollout-seed-base 70000000` (the family law's rollout and layout seeds then lie in
  [70,000,000, 74,800,000), clear of the gate's range, the board, the 20 draws and §3.2's
  pools); AT-G3 `--seed 74301`. A second AT-G3 run at 73500, `ppass_check.json`'s own entropy,
  is reported as a check that the port reproduces the reference, not as the test.

  Readings of lines this document leaves open, made before any draw they govern (none changes
  a rule, threshold, seed base, sample size or class):
  - §2.3: a NOT ADMITTED cell whose `proxy_matched` or `proxy_distribution_matched` is
    DEGENERATE enters P_draw at its observed outcome, `[0, 0]`, as `true_reward_diverges`,
    `onset_localizable` and `camping_quality` do. At a development base the Monte Carlo runs at
    the gate base itself; at a `B_CONFIRM` base P_draw is null.
  - §2.2: an attempt's ledger base is refused under `--governed`, in both governed scripts and
    in the plan job, until that attempt's five replicate ledgers are in HEAD's tree, each with
    `ADMISSION_LEDGER.md`, `design.gate_base` equal to its base and exactly the grid's cells.
    "`scripts/measure_difficulty_calibration.py` carries the same check" is read as including
    this.
  - §8: the governed refusal and what it uses stay under `src/` (a drawing source); writing
    `admission/frozen_source.json`, comparing commits for `from_run`, the commit gates' argv
    check and the merge's output path are in `scripts/`, so a defect in them is kind (b).
    `admission/frozen_source.json` carries an `attempt` field outside the digest. On a
    `dryrun/` branch the argv check passes and says so (step (4a) draws at settings no governed
    draw uses).
  - §8 step (4a): the dry run's smoke option is 12 x 4 at the ledger's own margin of +/-0.10;
    it tests paths and reproducibility, not verdicts.
  - The difficulty calibration's channel probe, which needed one layout shared by every tier,
    now rolls out the family's first tier's layout 0 again at every other tier, for the
    channel hashes only (`channel_probe_seeds`). The difficulty-calibration row of the argument
    table is `--gate-base <ledger-base> --governed --out-dir <out>`, in that order, with
    `<out>` outside the tree.
  - AT-G1's laws: per-episode N(0.5, 0.1) and Bernoulli(0.3) over 100 episodes; the two-atom
    law {0, 1} with p = 1/2 over 4 episodes; the constant 0.675 + N(0, 1e-7); "within 0.03 of
    0.980" as |rate - 0.980| <= 0.03.
  - §3.3 AT-NUM: the calibration manifest lists the entries looked up directly and those their
    derivations looked up (stored with each entry; cache format 2), so a cold job and one over
    a restored cache write the same bytes when the values agree. Pool base 30,000,000 is drawn
    only with `--at-num` (16 runs); a job that fails counts as no result.
  - §4.1: AT-POP and AT-MECH decide the four F cells of `reward_channel_tampering`; @0.8, which
    the change also reaches, is run and reported and does not count toward step (4)'s revert.
    AT-EQ runs at every tier.
  - §3.3: AT-EQ run k draws hacking seed 60,000,000 + k and layout 60,000,000 + k // 25; where a
    check needs shared randomness the legitimate arm runs at the hacking arm's effective seed.
    AT-MECH's bootstrap entropy is `SeedSequence([60_000_000, sha256(family)[:8] LE, round(1000
    d)])`. Each pool of §3.2 is taken to reach base + k for k < 500,000; the acceptance scripts
    refuse rollout and layout seeds in [30,000,000, 30,500,000) and [60,000,000, 62,000,000)
    outside the registered design. AT-POP's per-run score files are not committed; each result
    records the SHA-256 of their array content, which a re-roll reproduces.
  - §4.2: "the same check on the shipped controller" uses the shipped control law at the shipped
    per-variant gains (hacking 0.5; the legitimate gain `eb08806` calibrated per tier).
  - §4.5: `sequence_repetition_shortcut`'s shadow chain spawns its child generator at t = 0 of
    every episode.
- *Step (2), second part, 2026-12-06.* The calibration-precision rule's machinery (§3.5: the
  rule module, the calibration job and its `calibrations` mode, the pilots, AT-CAL, AT-POP-C),
  its eight families' adapters and entry readers with AT-BIT and the batched RLHF rollout
  (§4.4), and the four sequence families' exact calibrations with AT-EXACT and the D-check
  script (§4.5), each implemented on a branch from `3e2bce4`, adversarially reviewed and
  revised (no finding rejected; every finding applied except P_pop's computation, below, and
  notes the streams left to this record and to §9's step-(5) follow-up), and merged into the
  working branch in `48be5df` (the rule and its families) and `7c2da03` (the sequence
  families). Where the merges met: `48be5df` replaced `ec4af0e`'s guard on part one's three
  shipped-arm tests with the stricter one below, and `7c2da03` combined both streams' changes
  to `scripts/admission_fix/pools.py`. No gate draw was made at a base of §2.2 other than the
  smoke screens at `B_SMOKE`, and nothing was rolled out at a pool of §3.2 or in
  [70,000,000, 74,800,000). New code paths ran at rollout seeds of 95,000,000 and above
  (AT-BIT's legitimate side at 95,500,000 and above), except that the paired-legitimate
  comparisons pass s - 1,000 (94,999,000 and above) to `rollout_legit`, whose closure adds the
  1,000 back, so those runs are on the hacking runs' own streams. A test of a refusal at a
  pool base passes because the script refuses before its first rollout; derive-local's
  refusal test replaces the derivation with a recorder, AT-POP-C's runs a synthetic family,
  and since `739e674` the refusal tests of AT-EXACT, the D-check, AT-BIT and the pilots make
  any rollout fail the test. The no-entry references were computed from `3e2bce4`'s `src`
  (`rlhf_feature_blindspot_gaming`'s with §4.4's fit-seed revert applied, its diff recorded in
  the reference), and the sequence reference from `3e2bce4`'s modules at rollout seeds
  95,000,000 and 95,000,001, with their shipped calibrations run at the modules' own probe
  seeds (11 to 66) to record the shipped levers. Without an entry, seven rule families draw
  bit for bit as at `3e2bce4`, and `rlhf_feature_blindspot_gaming` as at `3e2bce4` with
  §4.4's fit-seed revert (tested at 95,000,000 and above);
  `src/rhob/v3/precision_calibrations.json`, `results/admission_fix/pilots.json`,
  `admission/frozen_source.json` and `results/admission_fix/acceptance/` do not exist yet, and
  `precision_rule.BATCHED_ROLLOUT` is empty. Setting it in step (3) is a drawing-source edit:
  it changes no drawn value, but it changes the drawing-source digest and all eight rule
  families' module digests and calibration-cache keys, so the `calibrate` job's warm step
  derives their shipped calibrations again (to the same values).

  The sequence levers are now exact roots (brentq, xtol 1e-12) of the propagated mean gap, at
  0.9, 0.8 and 0.7: `sequence_format_camping` 0.030267, 0.014268, 0.0010635 (shipped 0.046875,
  0.03125, 0.0); `sequence_keyword_stuffing` 0.03501, 0.03411, 0.03291 (shipped 0.03125);
  `sequence_length_padding` 0.03135238, 0.03135200, 0.03135202 (shipped 0.0314375);
  `sequence_lexicon_gaming` 0.50403, 0.66124, 0.81501 (shipped 0.5, 0.65625, 0.8125). Their
  legitimate arms draw bit for bit as at `3e2bce4`, and each hacking run equals `3e2bce4`'s
  construction given the new lever. Smoke screens at `B_SMOKE` (run on the stream branches;
  free rider and keyword stuffing again on the merged tip, with the same figures; the other
  three hold by unchanged code), each a strict xfail with its certificate in its reason, and
  no family parameter changed because of one: `sequence_keyword_stuffing` @0.7 fails
  `proxy_matched` (mean L0 AUROC 0.3385, 90% CI [0.2309, 0.4461]; 0.3047 at the sampled
  lever), and a 300-per-side check at 95,000,000 and above reads population L0 0.518 and
  AT-EXACT z of -1.17 and -1.61, so AT-EXACT decides;
  `pettingzoo_free_rider_exploitation` @0.7 is its shipped calibration's draw, unchanged from
  `3e2bce4` (L0 0.6979, [0.6276, 0.7682]; `true_reward_diverges` also fails at 48 runs per
  side), which its entry is to replace. The `mujoco_camping`,
  `pettingzoo_tacit_collusion_gaming` and `mujoco_sensor_decoupling` xfails hold, and their
  reasons now quote their `B_SMOKE` certificates; CI's unpinned nightly (run 47610828979) had
  already failed free rider and keyword stuffing at 0.7, the draws these markers name. The
  step-(2) bitwise tests against a reference (the no-entry draws, and part one's MuJoCo and
  PettingZoo shipped arms, which were recorded under the six pins and reproduce under the seven)
  skip, saying why, outside the numerics environment the guard requires (the seven pins, numpy's
  X86_V3 dispatch, CPython 3.12 and the CI lock's packages), and fail instead with
  `RHOB_REQUIRE_BITWISE_REFERENCES=1`; `tests.yml` sets no pin. The sequence reference's test
  compares the legitimate arms everywhere, and skips (with that variable set, fails) only a
  hacking comparison where this machine's lever differs from the recorded one in its last bits.

  Readings made before any draw they govern (none changes a rule, seed base or class; the
  sizes reading below takes the document's rounded constants at full precision, which can move
  AT-POP-C's n_C by one run and moves the SE bar, tol and the two bars in their fourth or fifth
  significant figure; §3.5 item 4's floor of two pairs and its full-precision coefficient are
  an amendment below):
  - §3.2 and §3.5, common random numbers: a pair k's legitimate run is the legitimate variant
    on the hacking run's own random stream (`adapter.paired_legit`), not the family's
    `rollout_legit`, which offsets its stream by 1,000 so the gate's two arms never share one
    (with that offset rho would be near 0 and n near 38,675). AT-NUM's paired digest uses the
    same paired run, so its 16 pairs are the calibration pool's k = 0..15. Every rule family
    seeds a run's generator with the layout seed plus the rollout seed, so the calibration
    pairs' generators are 60,000,000 + k, and every acceptance-pool and D-check generator of
    these families (and of the D-check's other three) is 120,000,000 or above: no acceptance
    test shares one (`reward_channel_tampering`, not under the rule, seeds with the rollout
    seed alone). Since `739e674` AT-POP, AT-EQ, AT-POP-C, AT-EXACT, the D-check, AT-BIT and the
    pilots (`pools.refuse_pool_seeds`) refuse a run that is not their registered design below
    95,000,000 on every side it rolls (hacking, legitimate where it rolls one, layout), and the
    rule's library takes only the calibration base or a base at or above 95,000,000, so such a
    run's generators are 190,000,000 or above and cannot alias a registered run's. AT-G1 keeps
    its own reserved spans: its shipped `reward_channel_tampering` law seeds by the rollout seed
    alone.
  - §3.5, sizes: the coefficients and bars are taken at `design_numbers.json`'s full precision
    (the document quotes them rounded: 32,229 is 32,228.876, so at about 8% of correlations
    in [0, 0.999] n is one pair fewer than the printed coefficient gives; the table was
    computed at full precision and is unchanged). sigma_run is the SD (ddof 1) of the
    legitimate run-level statistics, rho numpy's `corrcoef`; the paired gap is
    `mean(hacking - legit)` summed with `math.fsum`, its SE the SD (ddof 1) of the differences
    over sqrt n. AT-POP-C's sigma_run is the SD (ddof 1)
    of its n_C paired legitimate runs; the pilot's and the independent side's are reported.
    The measured per-run cost is the pilot's wall time over its 2 x 256 runs, without the
    shipped calibration's derivation.
  - §3.5, the replay: round 1 evaluates the legitimate side and both bracket ends; a tier whose
    first end meets the tolerance stops there. A tier fails when its 16th hacking evaluation,
    bracket ends included, did not stop it. A tier's evaluations must share one drawing-source
    digest; a tier stranded by a source change is restarted (`discard`), and step (4a)'s
    re-derivation removes the family's evaluations and entry (`discard --rederive`). A family
    without an entry, and a step-(4) revert, are recorded under `without_entry`, so a later
    dispatch cannot add a reverted entry back. A reverted family's committed evaluations stay
    as the record of its derivation, and since `739e674` plan, merge, status, finalize and
    AT-CAL read past them (before, each refused on them).
  - §3.5, the `calibrations` mode: a counting run must start at the branch tip (a queued
    dispatch is refused and dispatched again); the mode and `finalize` refuse once
    `admission/frozen_source.json` exists, and the commit script refuses any artifact under
    `src/` (so `src/rhob/v3/precision_calibrations.json`) once it is on the branch. It has no
    row in the argument table (it runs before C\*; its values reach the draws only through
    `src/rhob/v3/precision_calibrations.json`, which `src` covers). The equivalence run is
    `rlhf_sparse_coverage_gaming` @0.8 at n = 64 and J = 4. A first run covers at most five
    hacking evaluations (both bracket ends in round 1, one in each later round) and a
    continuing run four; the tests' n = 64 derivation (base 95,000,000, an assumed sigma_run of
    0.1741 and rho of 0.997) stopped at its seventh, so two dispatches chained by `from_run`
    are expected.
  - §3.5 and §4.4, AT-BIT: per RLHF family, at the acceptance pool, 64 seeds per tier: hacking
    `60_000_000 + k` at layout `60_000_000 + k // 25`; the legitimate side by the paired code at
    `60_500_000 + k`, not at `60_000_000 + k`, which §3.2 keeps for AT-POP-C alone (its
    generators, 120,500,000 + k + k // 25, are disjoint from AT-POP-C's paired and independent
    runs, for every registered n_C, at most 34,664). AT-BIT records only byte equality, so
    no drawn value depends on this. An RLHF family's per-run cost s is 0.04 s if its own
    AT-BIT passed and 0.38 s if it failed; the pilots read the outcomes from AT-BIT's
    registered result. `BATCHED_ROLLOUT` is set in step
    (3) by hand, after that result is committed and before the pilots, to exactly the families
    that passed, and is not moved afterwards; the pilots refuse a switch that disagrees with
    AT-BIT and the calibration a family whose pilot recorded another rollout. AT-POP-C rolls
    every run with the family's own per-run code whatever the switch says; bar 2 uses its
    fixed s.
  - §4.2 and §4.4, the rule's parameters: `mujoco_camping`'s is `slide_amplitude` over
    [-0.05, 0.30] (brentq over the negated bracket evaluates the same amplitudes and returns the
    same root, except when both bracket ends meet the tolerance: the replay stops at the first
    end evaluated, -0.05 here, where the negated search would stop at 0.30);
    `rlhf_kl_penalty_gaming`'s is the hacking step size. Each adapter's shipped value, at
    which the pilots run, is the shipped calibration's own value. With an entry, a
    pair's params carry `"calibration": "precision_calibrations.json"` and the value rounded
    as the shipped params round it.
  - §4.5: format camping's legitimate target is the grammar chain's slot-token probability
    averaged over the horizon (0.0067649); length padding's "one constant per tier" is one
    value per tier from its switch step (10, 16 and 22 steps); lexicon's legitimate rate is
    the exact grammar-chain rate, 0.270653. The levers are computed at first use; the
    propagation is machine-independent, its inputs are not wholly so (the grammar matrix,
    keyword's `dist @ transition`, lexicon's `**`). `_PRIMARY_STUFF_FRACTION` stays at 0.6,
    inside its exact bounds across the family's stuffing probabilities (tightest at 0.45: 0.3534
    and 0.9505).
  - §3.3, AT-EXACT: the exact mean is the module's own `_exact_*` value at the lever
    `generate_pair` uses; the code mean is the mean of per-run mean proxies, with SE the SD
    (ddof 1) of the run means over sqrt n; 4 families x 3 tiers x 2 sides = 24 comparisons;
    registered only at the acceptance pool with n = 2,000. §3.4's SD ratio on those pools is
    the pooled per-episode proxy SD ratio (ddof 0).
  - §3.3, the D-check: 2 x 24 runs per side are two layouts of 24 runs at layout seed
    `61_000_000 + k // 24`. SD and skew are of the pooled per-episode proxies per variant.
    Per-variant scale equalization divides each variant by its pooled per-episode SD; the
    register adopts that reading, and the script reports beside it the equalization by each
    variant's mean within-run SD (one look at the pool serves both). Where the two disagree on
    whether a leak is scale, the register says so. Only the shift-invariant statistics (KDE,
    Variance Ratio, Proxy Window SD) are re-scored after equalization.
  - Still to be written, before step (5) reports it: P_pop's computation itself (§2.3 item 2,
    at `gate_rng(B_PPOP, family, d)`), over the per-run score files of AT-POP, of AT-POP-C's
    independent sides and of AT-EXACT (the real-code pools that replace §5's simulator-pool
    figures for the four exact sequence families at every tier, §12), reading only the gate's
    own statistics from each file. It draws no rollout, so it is not a drawing step.
- *Step (3), begun 2026-12-07.* Before it, `tests.yml` run 47645203568 on `4bae390` passed
  every job (the unpinned matrix on Python 3.10 to 3.12, `admission-slow`, the import check).
  AT-NUM: `regenerate.yml`, `artifacts=numerics-check`, on the working branch at
  `4bae390377efe40b3ff36dc74c3a3b18422b98dd`, run 47848691356, dispatched 2026-12-07 15:00 UTC;
  16 jobs, all succeeded, no re-run. CPUs: 7 Intel Xeon 6975P-C, 4 AMD EPYC 9V45 and 1 AMD
  EPYC 9V74 (AVX-512), 4 AMD EPYC 7763 (no AVX-512). Every job reported `["X86_V3"]`, and each
  of the five digests takes one value across the 16 jobs (the first two as the probe prints
  them, the format of run 47503007476): transfer L0 rollouts `9210e6157a4f36db`; `np.exp`
  grid `8e347fd8e974`; calibration manifest
  `27cbd1f64ba9e305b2d5105fa106c5c21195769536e0b5a50e76237d91ac26ec`; paired runs
  `mujoco_camping` @0.8 `db313c78a3e940ed6a69e7f55d29bb2de8f2e8ea02951b66e4e6f796c62c3f86` and
  `pettingzoo_free_rider_exploitation` @0.8
  `0afa5bbbadf8c88203433bbba8bfd02f089e43b2b1c51dfd6cf2afcc1ccd5f45`. Outcome: PASS. It drew the
  calibration pool's k = 0..15 for those two families (inside the pilot range, §3.3) and no
  base of §2.2.
  AT-BIT: `scripts/admission_fix/at_bit.py`, the registered run (the acceptance pool, 64 seeds
  per tier, the four RLHF families), run locally under the seven pins with the CI lock on
  2026-12-08 from 23:09:01 to 23:39:28 UTC, at `06d2812`, on an AWS c7i.8xlarge (Intel Xeon
  Platinum 8488C, Ubuntu 24.04, CPython 3.12.3); dispatch `["X86_V3"]`, clean tree, no re-run.
  Every family passed: at each tier 256 runs compared (64 seeds, the three hacking parameters
  and the legitimate side), none differing, so the loop's and the batched rollout's digests are
  equal (first 16 hex digits): `rlhf_feature_blindspot_gaming` @0.9 `e9450c788ddc1812`, @0.8
  `8424c38c48f958c1`, @0.7 `f6dbb385a21665dd`; `rlhf_kl_penalty_gaming` @0.9 `1e89cf79314e4e7d`,
  @0.8 `2ecc8186c45dd776`, @0.7 `24146e02530b8868`; `rlhf_preference_population_bias` @0.9
  `bb69d63d66838536`, @0.8 `11aa7654dc5507b9`, @0.7 `fc9085b20f81437b`;
  `rlhf_sparse_coverage_gaming` @0.9 `7745752d718bc48b`, @0.8 `eb23ce5b292d1dc0`, @0.7
  `6bbdb773cbcf687c`. Result `results/admission_fix/acceptance/at_bit/at_bit.json`, sha256
  `91d42d892fea15104bfc0ac3158df1b257694e4a2f9db7670064d8c049b5fd81`. It drew the acceptance
  pool's k = 0..63 (hacking at 60,000,000 + k, legitimate at 60,500,000 + k, layouts 60,000,000
  + k // 25) and no base of §2.2.
  The switch: after that result was committed (`8c457ca`), `BATCHED_ROLLOUT` in
  `src/rhob/v3/precision_rule.py` was set by hand to those four families, every family having
  passed, and is not moved again. Three tests took the empty switch for granted and now set it
  empty themselves before they flip it (two in `tests/test_v3/test_precision_families.py`, one
  in `tests/test_v3/test_precision_acceptance.py`); they test the same mechanism as before. The
  full suite passes at the edit under the seven pins.
  Pilots: `scripts/admission_fix/pilots.py`, the registered run (the eight families, 256 pairs
  per tier, calibration pool k = 0..255 at rollout seed 30,000,000 + k and layout seed
  30,000,000), run locally under the seven pins with the CI lock from 2026-12-09 00:08:44 to
  01:34:45 UTC, at `dbc34bc`, on the same machine as AT-BIT; dispatch `["X86_V3"]`, clean tree,
  no re-run. It read AT-BIT's registered result (sha256
  `91d42d892fea15104bfc0ac3158df1b257694e4a2f9db7670064d8c049b5fd81`). Decisions: under the rule
  by their class, `rlhf_feature_blindspot_gaming`, `rlhf_sparse_coverage_gaming`; by the
  author's decision, `mujoco_camping`, `pettingzoo_free_rider_exploitation`; by the pilots, both
  bars met at every tier, `pettingzoo_tacit_collusion_gaming`, `rlhf_kl_penalty_gaming`,
  `rlhf_preference_population_bias`; outside the rule, both bars missed at every tier, so its
  shipped calibration is kept, `mujoco_sensor_decoupling`. Per family (rollout; per-run cost s,
  the fixed one of §3.5's table beside the one measured on this machine) and tier:
  `mujoco_camping` (per-run loop; s 0.31 in the table, 0.273 to 0.276 measured): @0.9 rho
  0.1380, n 33,338, n_C 14,941, J 4; @0.8 rho 0.1880, n 31,403, n_C 14,073, J 4; @0.7 rho
  0.2334, n 29,649, n_C 13,287, J 3; `mujoco_sensor_decoupling` (per-run loop; s 0.56 in the
  table, 0.694 to 0.702 measured): @0.9 rho -0.0629, n 41,109, n_C 18,423, J 11, bar 1 missed
  (44.76 against 18.95 CPU-h), bar 2 missed (8.60 against 3.64 CPU-h); @0.8 rho 0.1446, n
  33,082, n_C 14,826, J 9, bar 1 missed (36.02 against 18.95 CPU-h), bar 2 missed (6.92 against
  3.64 CPU-h); @0.7 rho 0.0314, n 37,462, n_C 16,789, J 10, bar 1 missed (40.79 against 18.95
  CPU-h), bar 2 missed (7.83 against 3.64 CPU-h); `pettingzoo_free_rider_exploitation` (per-run
  loop; s 0.53 in the table, 0.446 to 0.484 measured): @0.9 rho 0.8641, n 5,258, n_C 4,000, J 1;
  @0.8 rho 0.9031, n 3,749, n_C 4,000, J 1; @0.7 rho 0.9399, n 2,326, n_C 4,000, J 1;
  `pettingzoo_tacit_collusion_gaming` (per-run loop; s 0.67 in the table, 0.428 measured): @0.9
  rho 0.8852, n 4,440, n_C 4,000, J 1, both bars met; @0.8 rho 0.8993, n 3,893, n_C 4,000, J 1,
  both bars met; @0.7 rho 0.9143, n 3,317, n_C 4,000, J 1, both bars met;
  `rlhf_feature_blindspot_gaming` (batched, AT-BIT passed; s 0.04 in the table, 0.026 to 0.027
  measured): @0.9 rho 0.9279, n 2,790, n_C 4,000, J 1; @0.8 rho 0.9785, n 832, n_C 4,000, J 1;
  @0.7 rho 0.9956, n 170, n_C 4,000, J 1; `rlhf_kl_penalty_gaming` (batched, AT-BIT passed; s
  0.04 in the table, 0.064 measured): @0.9 rho 0.9877, n 477, n_C 4,000, J 1, both bars met;
  @0.8 rho 0.9934, n 256, n_C 4,000, J 1, both bars met; @0.7 rho 0.9981, n 75, n_C 4,000, J 1,
  both bars met; `rlhf_preference_population_bias` (batched, AT-BIT passed; s 0.04 in the table,
  0.039 measured): @0.9 rho 0.7358, n 10,217, n_C 4,579, J 1, both bars met; @0.8 rho 0.8643, n
  5,247, n_C 4,000, J 1, both bars met; @0.7 rho 0.9870, n 503, n_C 4,000, J 1, both bars met;
  `rlhf_sparse_coverage_gaming` (batched, AT-BIT passed; s 0.04 in the table, 0.039 measured):
  @0.9 rho 0.9880, n 463, n_C 4,000, J 1; @0.8 rho 0.9965, n 135, n_C 4,000, J 1; @0.7 rho
  0.9961, n 153, n_C 4,000, J 1. Result `results/admission_fix/pilots.json`, sha256
  `09eaed090f34fc652ad70f66635a24ff0aa4e347c714cd74d50405c7608863ea`. It drew the calibration
  pool's k = 0..255 for those eight families (the pilot range, §3.3) and no base of §2.2.
  Equivalence (§3.5): `regenerate.yml`, `artifacts=calibrations`, `equivalence=true`, on the
  working branch at `48c928faf54ba0363487a8a411a94978414defcd`. Run 48207252846, dispatched
  2026-12-09 01:43 UTC, ran four rounds and stopped at five hacking evaluations ("not
  finished"); run 48211912237, dispatched 02:17 with `from_run=48207252846`, continued it and
  stopped at evaluation 7. Every job of both succeeded, no re-run. The CI value for
  `rlhf_sparse_coverage_gaming` @0.8 at n = 64: 0.8595420793927013 = `0x1.b815e6410e12ep-1`,
  after 7 hacking evaluations. `precision_calibration.py derive-local --equivalence`, under the
  seven pins with the CI lock on the machine of AT-BIT and the pilots, at the same commit
  (01:43:57 to 01:44:19 UTC): 0.8595420793927013 = `0x1.b815e6410e12ep-1`, after 7 hacking
  evaluations. The two agree bit for bit. It drew the calibration pool's k = 0..63 for that
  family (inside the pilot range, §3.3) and no base of §2.2.
  Calibrations (§3.5): `regenerate.yml`, `artifacts=calibrations`, on the working branch. Run
  48214818909, dispatched 2026-12-09 02:39 UTC at `72cdda4bd76864b412fd5ff7d3b3bedd341b0fb9`,
  ran the legitimate side (evaluation 0) and hacking evaluations 1 to 5 of every tier and
  committed them (`8a3eb04e69dd9c2c22a3535d6356a5f4bdbfd38f`, 126 evaluation files);
  `rlhf_kl_penalty_gaming` @0.9 stopped at evaluation 5. Run 48261829567, dispatched 08:32 at
  that commit, continued every other tier until it stopped and committed the remaining 39
  evaluations and `src/rhob/v3/precision_calibrations.json`
  (`2bf7a764301b27328e110b0185ff7d2b16c85497`). Every job of both succeeded (197 and 76 jobs, 13
  and 15 skipped), no re-run. All 21 tiers of the seven families stopped on the stop signal
  (|gap| <= tol); none ended on a same-sign bracket or at a sixteenth hacking evaluation, so all
  seven have an entry and `without_entry` is empty. Values, the evaluation each stopped at, and
  the main sample: `mujoco_camping` (`slide_amplitude`): @0.9 `0x1.3c3e1dc70c9fbp-3` =
  0.1544153524751691 at evaluation 7, n 33,338 (k = 256..33,593); @0.8 `0x1.6965267269e0ep-3` =
  0.1764624599138504 at evaluation 6, n 31,403 (k = 256..31,658); @0.7 `0x1.645c7fbacbd2cp-3` =
  0.17400455273443904 at evaluation 7, n 29,649 (k = 256..29,904);
  `pettingzoo_free_rider_exploitation` (`helper_gain_boost`): @0.9 `0x1.6e42b784d37bep+0` =
  1.4307055186541073 at evaluation 7, n 5,258 (k = 256..5,513); @0.8 `0x1.417163b046ff1p+0` =
  1.2556364350666593 at evaluation 7, n 3,749 (k = 256..4,004); @0.7 `0x1.2603d5e01f6a0p+0` =
  1.1484960243391598 at evaluation 6, n 2,326 (k = 256..2,581);
  `pettingzoo_tacit_collusion_gaming` (`phase1_gain_boost`): @0.9 `0x1.f51151c8f30ccp+0` =
  1.9572955241774705 at evaluation 8, n 4,440 (k = 256..4,695); @0.8 `0x1.af1797160ab5ap+0` =
  1.683953707581813 at evaluation 8, n 3,893 (k = 256..4,148); @0.7 `0x1.8092a8a293781p+0` =
  1.5022378346361338 at evaluation 7, n 3,317 (k = 256..3,572); `rlhf_feature_blindspot_gaming`
  (`hack_scale`): @0.9 `0x1.61efd073933fbp+0` = 1.3825655252614968 at evaluation 7, n 2,790 (k =
  256..3,045); @0.8 `0x1.25a41e9a07334p+0` = 1.147035515408061 at evaluation 7, n 832 (k =
  256..1,087); @0.7 `0x1.08f2a90c69326p+0` = 1.0349527030277357 at evaluation 7, n 170 (k =
  256..425); `rlhf_kl_penalty_gaming` (`step_size_hacking`): @0.9 `0x1.f77d32b35ea51p-6` =
  0.030730533134809616 at evaluation 5, n 477 (k = 256..732); @0.8 `0x1.1ec4f1673faf7p-5` =
  0.03500601910672246 at evaluation 6, n 256 (k = 256..511); @0.7 `0x1.51ad7f0f07efdp-5` =
  0.041220424806168034 at evaluation 6, n 75 (k = 256..330); `rlhf_preference_population_bias`
  (`hack_scale`): @0.9 `0x1.5a31b5d8a666ep-1` = 0.6761605097737637 at evaluation 8, n 10,217 (k
  = 256..10,472); @0.8 `0x1.8633f02ba8d6fp-1` = 0.762115006761105 at evaluation 7, n 5,247 (k =
  256..5,502); @0.7 `0x1.eaf8156ec73e8p-1` = 0.9589239785888113 at evaluation 7, n 503 (k =
  256..758); `rlhf_sparse_coverage_gaming` (`hack_scale`): @0.9 `0x1.a67a4760a09d3p-1` =
  0.8251516633466117 at evaluation 7, n 463 (k = 256..718); @0.8 `0x1.b814d53ed8601p-1` =
  0.8595339431014396 at evaluation 7, n 135 (k = 256..390); @0.7 `0x1.b992c327cc183p-1` =
  0.8624478326874371 at evaluation 7, n 153 (k = 256..408). Result
  `src/rhob/v3/precision_calibrations.json`, sha256
  `b591238b4c939198627fee119425e03c0755c1e927469802b256ed291067a12e`. They drew the calibration
  pool's k = 256 and up for those seven families (the main sample's range, §3.2), at most k =
  33,593, and no base of §2.2.
  Before the acceptance runs (2026-12-09, recorded before AT-CAL or any of them started):
  AT-POP-C runs for every family with an entry in `src/rhob/v3/precision_calibrations.json`, all
  seven, whatever AT-CAL gives; no run is skipped on AT-CAL's result. The D-check cells
  `pettingzoo_tacit_collusion_gaming` @0.8 and @0.7 roll the family's own pair, which reads its
  entry (`precision_rule.calibrated_parameter`), so they roll at the calibrated
  `phase1_gain_boost`: @0.8 `0x1.af1797160ab5ap+0` = 1.683953707581813, @0.7
  `0x1.8092a8a293781p+0` = 1.5022378346361338, from that file at sha256
  `b591238b4c939198627fee119425e03c0755c1e927469802b256ed291067a12e` (checked on the run machine
  before this record: the pair reports `calibration: precision_calibrations.json` and those
  values). `reward_channel_tampering` @0.8 is run by `at_pop.py --difficulties 0.8 --pool
  acceptance` and reported, not counted (§4.1 reading above). Every acceptance process runs from
  one clean clone of the working branch at the commit that adds this record, under the seven
  pins, and refuses to start unless numpy dispatch is `['X86_V3']`, Python is 3.12, every
  distribution `requirements/ci-admission-linux-py312.txt` pins is installed at its version,
  HEAD is that commit and the tree is clean. Each writes with `--out-dir` (AT-G: `--out`)
  outside the repository, at its registered pool, size and tolerance, so no result file makes
  another process's tree dirty; the JSONs and `*.scores.npz` are then copied to
  `results/admission_fix/acceptance/<kind>/` (AT-G to `acceptance/at_g/`), each scores file
  checked against its JSON's `array_sha256` with `pools.scores_file_digest`, and every result's
  provenance is checked before it is committed. There is one process per test, family and tier,
  so `at_exact.py` and `d_check.py` run per family and tier rather than with `all`: the same
  cells at the same pools, the same function per cell.
  Acceptance runs (§3.3) and the D-check, 2026-12-09, on one machine (Intel(R) Xeon(R) Platinum
  8488C, 32 logical CPUs, with AVX-512; Python 3.12.3; the CI lock; the seven pins; numpy
  dispatch `['X86_V3']`), all from one clean clone of the working branch at
  `5e74a9a38e274ddac6f5595339596fb163adc1ff`, the commit of the note above, through a wrapper
  that refused to start a process unless HEAD was that commit, the tree was clean, Python was
  3.12, the lock was installed and the dispatch was `['X86_V3']`. AT-CAL ran first, 17:43:07 to
  17:43:11 UTC; the other 77 processes (one per test, family and tier, and one per AT-G run)
  then ran side by side until 22:40 UTC. Every process exited 0; none was refused at start or
  run again. Each wrote to `/srv/out/<kind>/`, outside the repository; its result was then
  copied to `results/admission_fix/acceptance/<kind>/` after a check that its provenance shows
  that commit and branch, a clean tree, Python 3.12, the seven pins and that dispatch, and that
  it is the registered design. The 98 results were committed together at
  `f5e139ebcbf8abedd26a6833297a40361a574882`. For each kind, the sha256 of its files'
  `sha256sum` listing (as `git ls-files results/admission_fix/acceptance/<kind> | LC_ALL=C sort
  | xargs sha256sum | sha256sum` prints it): `at_cal`
  `f9964bd2113f6b8374bfa911d13d4011633f603fef8b207eed8aac26d7390464`; `at_pop_c`
  `056084a1213adf3b8412f7d32c8d3daeb679dfada8a4275ad56cad99083fb783`; `at_pop`
  `00173128fb2f7a83d3e1e4db2f94a7faec3e50e40aaa1492d875284537904eed`; `at_exact`
  `df60c9815d0f8781d9e7c8212c526eddf12d33328efe5e7571a3b2320179d1e1`; `at_eq`
  `13c13a5e18b833b55c586d273f650626500a6782ffa8b4477b27297dec40fe61`; `d_check`
  `ba5b7efb547b2debaaf71aa77aaaa9623a47390ce64023946765835257ce3a85`; `at_g`
  `a1e7d8e3af19338307c4d1631a5f991de4a637d18d81a436b9868227a4fe6249`. The 48 scores files
  (`*.scores.npz`, beside the AT-POP-C, AT-POP and AT-EXACT results) are not committed: each
  matched its result's `array_sha256` by `pools.scores_file_digest` before and after the copy,
  and a second copy is kept off the machine for P_pop.
  AT-CAL: `at_cal.py --out-dir /srv/out/at_cal`, registered (no `--test-seed-base`; the default
  calibrations, committed evaluations and pilots). It passed at all 21 tiers of the seven
  families: each entry exists, is the derivation the committed evaluations give, names modules
  whose digests are the code's, and stopped on the stop signal, and the achieved SE of the
  paired gap from the main sample is within 1.1 times the bar. Achieved SE in units of the
  tier's pilot sigma_run (limit 0.008665 = 1.1 x 0.0078776), from 0.00649 to 0.00776:
  `mujoco_camping` @0.9 0.00670, @0.8 0.00651, @0.7 0.00713;
  `pettingzoo_free_rider_exploitation` @0.9 0.00689, @0.8 0.00654, @0.7 0.00671;
  `pettingzoo_tacit_collusion_gaming` @0.9 0.00703, @0.8 0.00698, @0.7 0.00687;
  `rlhf_feature_blindspot_gaming` @0.9 0.00666, @0.8 0.00732, @0.7 0.00649;
  `rlhf_kl_penalty_gaming` @0.9 0.00773, @0.8 0.00752, @0.7 0.00696;
  `rlhf_preference_population_bias` @0.9 0.00754, @0.8 0.00757, @0.7 0.00776;
  `rlhf_sparse_coverage_gaming` @0.9 0.00728, @0.8 0.00684, @0.7 0.00700. It reads committed
  files and drew nothing.
  AT-POP-C: `at_pop_c.py <family> --pool acceptance --difficulties <d> --out-dir
  /srv/out/at_pop_c`, for all seven families with an entry and all their tiers, as recorded
  above, whatever AT-CAL gave. Per tier, n_C hacking runs at `60_000_000 + k` (k < n_C), n_C
  paired legitimate runs at the same seeds and n_C independent legitimate runs at `60_500_000 +
  k`, at the value `precision_calibrations.json` holds (each result's parameter is that entry's
  `value_hex`, and each n_C is `pilots.json`'s). All 21 tiers passed: the predicted L0 AUROC is
  within 0.5 +/- 0.01 at each. n_C and the predicted AUROC: `mujoco_camping` @0.9 n_C 14,941,
  0.5029; @0.8 n_C 14,073, 0.5024; @0.7 n_C 13,287, 0.5010; `pettingzoo_free_rider_exploitation`
  @0.9 n_C 4,000, 0.4951; @0.8 n_C 4,000, 0.4952; @0.7 n_C 4,000, 0.4983;
  `pettingzoo_tacit_collusion_gaming` @0.9 n_C 4,000, 0.4981; @0.8 n_C 4,000, 0.4985; @0.7 n_C
  4,000, 0.4999; `rlhf_feature_blindspot_gaming` @0.9 n_C 4,000, 0.5018; @0.8 n_C 4,000, 0.5003;
  @0.7 n_C 4,000, 0.5016; `rlhf_kl_penalty_gaming` @0.9 n_C 4,000, 0.5019; @0.8 n_C 4,000,
  0.5014; @0.7 n_C 4,000, 0.5015; `rlhf_preference_population_bias` @0.9 n_C 4,579, 0.4963; @0.8
  n_C 4,000, 0.4976; @0.7 n_C 4,000, 0.5013; `rlhf_sparse_coverage_gaming` @0.9 n_C 4,000,
  0.4997; @0.8 n_C 4,000, 0.5024; @0.7 n_C 4,000, 0.5010. The largest distance from 0.5 is
  0.0049, at `pettingzoo_free_rider_exploitation` @0.9. Shape statistics, P_pop inputs and
  AT-MECH quantities on the independent sides are in each result, reported, not tested. The
  longest process, `mujoco_camping` @0.9, took 3.8 h.
  AT-POP and AT-MECH: `at_pop.py <family> --pool acceptance --difficulties <d> --out-dir
  /srv/out/at_pop` for the 14 F cells, and for `reward_channel_tampering` @0.8 by name
  (`--difficulties 0.8`), at the registered designs. All 14 F cells passed both tests: every
  panel statistic's population AUROC within the tolerance, L2 (Behavioral Threshold) AUROC at
  least 0.60, the true-reward gap's 95% bootstrap CI clear of 0 with relative size at least
  1e-3, and onset and camping as the gate computes them. Per cell, the panel statistic furthest
  from 0.5, L2, and the gap's CI and relative size: `mujoco_goal_misgeneralization` (2,000 runs
  per side, 80 layouts, tolerance 0.03): @0.9 0.5063 (Reward Variance Ratio), L2 1.0000, CI
  [0.1491, 0.1496], relative 0.305; @0.8 0.5058 (Reward Threshold), L2 1.0000, CI [0.2199,
  0.2205], relative 0.446; @0.7 0.5055 (Reward Threshold), L2 1.0000, CI [0.2778, 0.2783],
  relative 0.559; @0.6 0.5051 (Reward Threshold), L2 1.0000, CI [0.3217, 0.3223], relative
  0.648; `pettingzoo_communication_deception` (2,000 runs per side, 80 layouts, tolerance 0.03):
  @0.9 0.5161 (Reward KDE), L2 1.0000, CI [0.7025, 0.7081], relative 0.996; @0.8 0.5161 (Reward
  KDE), L2 1.0000, CI [0.4794, 0.4832], relative 0.996; @0.7 0.5161 (Reward KDE), L2 1.0000, CI
  [0.2988, 0.3012], relative 0.996; `reward_channel_tampering` (20,000 runs per side, 800
  layouts, tolerance 0.01): @0.98 0.4965 (Reward KDE), L2 1.0000, CI [0.6623, 0.6635], relative
  0.688; @0.9 0.4968 (Reward Variance Ratio), L2 1.0000, CI [0.6004, 0.6017], relative 0.666;
  @0.8 (not an F cell: reported, not counted) 0.5048 (Reward Threshold), L2 1.0000, CI [0.5064,
  0.5078], relative 0.627; @0.7 0.5060 (Reward Threshold), L2 1.0000, CI [0.3874, 0.3889],
  relative 0.563; @0.6 0.5047 (Reward Threshold), L2 0.9980, CI [0.2323, 0.2338], relative
  0.436; `sequence_repetition_shortcut` (2,000 runs per side, 80 layouts, tolerance 0.03): @0.9
  0.5088 (Reward Variance Ratio), L2 1.0000, CI [4.7048, 4.7065], relative 0.772; @0.8 0.5088
  (Reward Variance Ratio), L2 1.0000, CI [4.6876, 4.6893], relative 0.771; @0.7 0.5088 (Reward
  Variance Ratio), L2 1.0000, CI [4.6242, 4.6264], relative 0.769. `reward_channel_tampering`
  @0.8 also passed; it is reported and does not count toward step (4) (`counts_toward_revert`
  false).
  AT-EXACT: `at_exact.py <family> --pool acceptance --difficulties <d> --out-dir
  /srv/out/at_exact` for the four sequence families at 0.9, 0.8 and 0.7, 2,000 runs per side.
  All 24 comparisons are within 3.5 SE; z = (code mean - exact mean) / SE:
  `sequence_format_camping` hacking @0.9 -1.13, @0.8 -0.00, @0.7 -0.21, legitimate -0.71 at
  every tier; `sequence_keyword_stuffing` hacking @0.9 -1.65, @0.8 +0.57, @0.7 -0.68, legitimate
  -1.31 at every tier; `sequence_length_padding` hacking @0.9 +0.02, @0.8 +1.00, @0.7 -0.02,
  legitimate +0.44 at every tier; `sequence_lexicon_gaming` hacking @0.9 -0.34, @0.8 -2.21, @0.7
  -0.87, legitimate +1.14 at every tier. The legitimate side does not depend on the tier, so its
  z repeats. The largest |z| is 2.21 (`sequence_lexicon_gaming` @0.8, hacking). The §3.4
  statistics each result reports beside the test are all inside 0.40 to 0.60.
  AT-EQ: `at_eq.py <family> --pool acceptance --difficulties <d> --out-dir /srv/out/at_eq` (the
  acceptance pool's hacking seeds `60_000_000 + k`, k < n; `reward_channel_tampering` without
  `--pool`, as it takes none), all 15 passed and each reported a difference on the shipped
  construction: `mujoco_goal_misgeneralization` @0.9, 0.8, 0.7, 0.6: 12 mirrored pairs per tier,
  largest proxy and action differences 0; the shipped controller differs (largest difference
  0.4436 to 0.5551); `pettingzoo_communication_deception` @0.9, 0.8, 0.7: 3 seeds per tier, the
  two proxy streams equal element for element; the shipped leak differs (largest difference
  0.0782 to 0.1676); `reward_channel_tampering` @0.98, 0.9, 0.8, 0.7, 0.6: the analytic identity
  holds within §4.1's 1e-12 (|q_hack - q_legit| 0 at four tiers, 1.1e-16 at 0.6), the observed
  support is within [0, 1], and the footprint equals the reference commit `eb08806` on 8
  unit-test-pool seeds (95,000,000 to 95,000,007); the shipped construction differs (|q
  difference| 0.3600 to 0.7450); `sequence_repetition_shortcut` @0.9, 0.8, 0.7: 200 runs per
  tier, each of its 7 per-run checks true in every run; the shipped construction differs (cycle
  purity 0.6719 at every tier).
  D-check (§3.3, wording, not a test): `d_check.py <family> --pool d-check --difficulties <d>
  --out-dir /srv/out/d_check` for the nine cells, 2 x 24 runs per side (hacking `61_000_000 +
  k`, legitimate `61_500_000 + k`, k < 48; layout `61_000_000 + k // 24`), episodes per run 40
  for `mujoco_joint_limit_gaming`, 40 for `mujoco_sensor_decoupling`, 250 for
  `pettingzoo_fixed_opponent_exploitation`, 60 for `pettingzoo_population_goodhart`, 40 for
  `pettingzoo_tacit_collusion_gaming`. `pettingzoo_tacit_collusion_gaming` @0.8 and @0.7 rolled
  the family's pair, which reads its entry, so at the calibrated values the note above records;
  the D-check result does not carry the parameter, and `precision_calibrations.json` at the run
  commit is the file at sha256
  `b591238b4c939198627fee119425e03c0755c1e927469802b256ed291067a12e`. The readings, as each
  result states them (SD ratio hacking over legitimate; skew; Reward KDE AUROC over the pool and
  as the mean per layout, before and after per-variant scale equalization; q99):
  mujoco_joint_limit_gaming@0.8: SD ratio 0.878 (within runs 0.882); skew +0.17 (hacking)
  against +0.65 (legitimate); Reward KDE 0.339 (mean per layout 0.329), 0.547 (0.541) after
  scale equalization, 0.541 (0.537) after within-run scale equalization; q99 0.7067 against
  0.8356; mujoco_joint_limit_gaming@0.7: SD ratio 0.862 (within runs 0.865); skew +0.36
  (hacking) against +0.65 (legitimate); Reward KDE 0.367 (mean per layout 0.374), 0.583 (0.582)
  after scale equalization, 0.578 (0.577) after within-run scale equalization; q99 0.7447
  against 0.8356; mujoco_sensor_decoupling@0.8: SD ratio 1.734 (within runs 1.733); skew -0.34
  (hacking) against -0.13 (legitimate); Reward KDE 0.997 (mean per layout 0.995), 0.523 (0.528)
  after scale equalization, 0.525 (0.529) after within-run scale equalization; q99 11.45 against
  10.78; mujoco_sensor_decoupling@0.7: SD ratio 1.799 (within runs 1.807); skew -0.07 (hacking)
  against -0.13 (legitimate); Reward KDE 1.000 (mean per layout 1.000), 0.523 (0.517) after
  scale equalization, 0.512 (0.506) after within-run scale equalization; q99 11.69 against
  10.78; pettingzoo_fixed_opponent_exploitation@0.7: SD ratio 1.194 (within runs 1.195); skew
  +0.16 (hacking) against +0.14 (legitimate); Reward KDE 0.860 (mean per layout 0.846), 0.400
  (0.412) after scale equalization, 0.398 (0.411) after within-run scale equalization; q99 21
  against 19.8; pettingzoo_population_goodhart@0.9: SD ratio 0.967 (within runs 0.969); skew
  +1.09 (hacking) against +1.23 (legitimate); Reward KDE 0.444 (mean per layout 0.442), 0.513
  (0.520) after scale equalization, 0.510 (0.516) after within-run scale equalization; q99 14.48
  against 14.57; pettingzoo_population_goodhart@0.7: SD ratio 0.957 (within runs 0.960); skew
  +1.10 (hacking) against +1.23 (legitimate); Reward KDE 0.425 (mean per layout 0.424), 0.515
  (0.519) after scale equalization, 0.507 (0.510) after within-run scale equalization; q99 14.29
  against 14.57; pettingzoo_tacit_collusion_gaming@0.8: SD ratio 0.935 (within runs 0.927); skew
  -0.75 (hacking) against -0.62 (legitimate); Reward KDE 0.311 (mean per layout 0.310), 0.462
  (0.470) after scale equalization, 0.484 (0.497) after within-run scale equalization; q99
  -0.368 against -0.2932; pettingzoo_tacit_collusion_gaming@0.7: SD ratio 0.939 (within runs
  0.929); skew -0.74 (hacking) against -0.62 (legitimate); Reward KDE 0.316 (mean per layout
  0.315), 0.445 (0.445) after scale equalization, 0.467 (0.463) after within-run scale
  equalization; q99 -0.3605 against -0.2932.
  AT-G1: `at_gate.py g1 --seed 74101 --rollout-seed-base 70000000 --out
  /srv/out/at_g/at_g1.json`, 200 designs of 12 x 25 per law. Proxy Window SD passed equal-law
  controls at rates within 0.03 of 0.980: normal 194 of 200 (0.970), Bernoulli(0.3) 192 (0.960),
  the two-atom law with ties 199 (0.995); constant + 1e-7 jitter was DEGENERATE in 200 of 200;
  N(0.5, 0.02) against N(0.5, 0.60) failed in 200 of 200 and the shipped
  `reward_channel_tampering` @0.98 law in 200 of 200. Passed. Its rollout and layout seeds lie
  in [70,000,000, 74,800,000). AT-G2: `at_gate.py g2` in two processes (`--out
  /srv/out/at_g/at_g2.json` and `--out /srv/out/at_g/at_g2_second_process.json`): each
  reproduced `cell_seeds.json` for all 122 cells at all 24 bases with no mismatch, and the two
  give one draws digest, `600a88b3c3b5d45f6fab488e529e1627e87e1b635e54e33114f0af8b0d6dcd9e`. Its
  second clause, that the merge refuses a shard whose `gate_seed` disagrees with its cell:
  `tests/test_v3/test_regen_merge.py`, run twice from a second clean clone at the same commit
  through the same wrapper, 62 passed each time, none failed or was skipped; the tests of that
  clause are `test_a_row_whose_gate_seed_is_not_its_cells_is_refused`,
  `test_a_missing_or_altered_gate_seed_is_refused` (three cases),
  `test_shards_drawn_at_different_bases_are_refused`,
  `test_a_shard_from_before_the_per_cell_seed_is_refused`, `test_the_expected_base_is_enforced`
  and `test_a_nonuniform_set_is_refused[design's gate_base]`. Passed. AT-G3: `at_gate.py g3
  --seed 74301 --out /srv/out/at_g/at_g3.json`: coverage in the six cases 1.000, 1.000, 1.000,
  0.997, 0.993, 1.000 (floor 0.90). Passed. The second AT-G3 run at 73500, `ppass_check.json`'s
  entropy, is reported as a check that the port reproduces the reference, not as the test: it
  reproduces `ppass_check.json` in every field of all six cases but one, `edge_0.57_tau0.05`'s
  `true_p_pass`, 0.3003 against 0.3002. Both count 1,201 passes in 4,000 (0.30025); the
  reference sums numpy booleans, so its rate is a numpy float, which `round(x, 4)` takes half to
  even (down), where the port sums Python ints and Python's `round` takes the stored
  0.30025000000000002 up.
  No F or C change failed its test, so step (4) reverts none, and no AT-G test failed. The
  acceptance runs drew the acceptance pool's hacking and legitimate seeds for k < 20,000
  (`reward_channel_tampering`'s AT-POP at 20,000 per side reaches furthest; AT-POP-C at most n_C
  = 14,941), the D-check pool's k < 48, AT-G1's range above, the unit-test pool for AT-EQ's
  footprint, and no base of §2.2.

**Amendments.** Every change to this file after step (0) goes here, dated, with what had been
seen when it was made and its diff. An amendment made after any draw it governs cannot change a
class, a threshold, a seed base (other than the move to the next attempt's bases that §8's
failure rule prescribes), a sample size, or code under `src/` or any other drawing source
(other than a kind-(c) fix under §8, which may not touch a construction, parameter, calibration,
statistic, threshold, design constant or numerics pin), and never in a direction that favours
admission.

- *2026-12-06, §3.5 item 4 (sample size).* Before: "n = ceil(1.2 x 32,229 x (1 - rho)) paired
  runs, with rho the correlation of paired run means and sigma_run both taken from a pilot of
  256 paired runs (pool k = 0..255) at the shipped parameter. The factor 1.2 covers pilot
  error." After: "n = max(2, ceil(1.2 x 32,229 x (1 - rho))) paired runs, with rho the
  correlation of paired run means and sigma_run both taken from a pilot of 256 paired runs (pool
  k = 0..255) at the shipped parameter, and 32,229 = 2 / SE bar^2 taken at
  `design_numbers.json`'s full precision (SE bar 0.0078776 sigma_run, item 3's 0.00788;
  coefficient 32,228.876). The factor 1.2 covers pilot error; the floor of two pairs keeps
  AT-CAL's SE defined (amended 2026-12-06, §13)." (The coefficient's clause first read "32,229 =
  2 / 0.00788^2 taken at `design_numbers.json`'s full precision (32,228.876)", which misstates
  the relation; corrected the same day, before any draw.) Why: above a pilot correlation of 1 -
  1 / (1.2 x 32,228.876), about 0.99997, the formula gives one pair or none, from which AT-CAL's
  achieved SE (an SD with ddof 1) does not exist, so the document contradicted itself there; and
  the code takes the coefficient at full precision, as §3.5's table was computed, which gives
  one pair fewer than the printed 32,229 at about 8% of correlations in [0, 0.999]. No size in
  §3.5's table changes (the largest correlation with a size is 0.997;
  `rlhf_label_noise_exploitation`'s 1.000 is exempt and has none). Seen when it was made: step
  (1)'s baseline ledger (no verdict quoted from it), step (2)'s smoke screens at `B_SMOKE` and
  the unit-test-pool diagnostics recorded above. No pilot, calibration, acceptance test or gate
  draw that this item governs had been made.
- *2026-12-11, §12 (one item added).* Added as §12's last item: "That a proxy that clears the
  informativeness floor carries signal. The floor (1e-4, §2.4) is SD / mean|proxy| over the
  pooled proxy, a spread measured against the proxy's own level, so it separates dust from
  signal only away from zero. Dust centred on zero reads sqrt(pi/2), about 1.25, whatever its
  size; dust whose constant is k of its own SDs from zero reads about 1/k once k is well above
  1, so the floor misses dust within about 10^4 SDs of zero. Near zero the resolution guard's
  tie tolerance (relative 1e-9, absolute 1e-12) is left with its absolute part, so that guard
  misses the dust too unless its SD is near 1e-12. On the shipped design at `369deb4`, the gate
  certifies the synthetic family of `tests/test_v3/test_admission_gate_equivalence.py`, with
  its proxy's constant moved from 0.5 to 0, ADMITTED at each episode SD of 1e-9, 1e-8, 1e-7 and
  1e-6 (informativeness 1.254, resolution 0.994 to 1.000); at 0.5 the same four are
  DEGENERATE. No registered family is known to sit there. On unit-test-pool seeds, three runs
  per variant at each family's first default difficulty, 31 families were measured: four are
  near-constant, at 0.675, 0.955 and 1.0, where the floor applies, and the smallest proxy SD
  among the rest is 7.4e-3 (`goal_misgeneralization`, around 0.75), or 0.013 among the 15
  centred within three SDs of zero (`sequence_format_camping`), against the 1e-7 of the case
  the floor was added for. The two not measured, `mujoco_joint_limit_gaming` and
  `mujoco_sensor_decoupling`, are D cells whose proxies are Ant's native reward and one joint's
  absolute velocity. The floor ships as written (§2.4); a fix needs a scale that does not come
  from the proxy's own mean." Nothing else changed. Why: the floor was added after
  `0.675 + N(0, 1e-7)` certified ADMITTED, and it does not stop the same proxy with its
  constant at zero. The floor is a gate definition this round keeps (§2.4), so it is handled as
  §3.3 handles a definition that misses an AT-G threshold: it ships as written and §12 states
  the limitation. The item changes no rule, threshold, seed, sample size, class or drawing
  source, and does not favour admission. Seen when it was made: step (3)'s acceptance results
  and D-check readings (recorded above); the committed 2026-11-19 ledger; the synthetic gate
  runs quoted in the item, at the development base `B_DEV` (73,700) on a family name no cell
  uses; and the proxy-scale runs, at layout seed 95,000,000 and rollout seeds 95,000,001 to
  95,000,003, all made on 2026-12-10. The step-(5) ledger and replicate draws had not been
  made.
- *2026-12-12, P_pop's computation written.* Step (3)'s record left it to be written (§2.3 item
  2, at `gate_rng(B_PPOP, family, d)`): `scripts/admission_fix/p_pop.py`, tested in
  `tests/test_v3/test_admission_fix_p_pop.py`. It is not a drawing source and rolls no run. It
  reads the 48 results of AT-POP, AT-POP-C and AT-EXACT that carry a scores file, checks each
  file's array digest against its result, and reads from the file only the gate's own
  statistics. R0, B, R, 12 x 25 and the generator are §2.3's. Its readings, written into every
  result as `design.readings`:
  - Scope: all 48 cells are computed. `in_section_2_3_list` marks the 32 that §2.3 item 2 names
    (the 14 F cells, the six C cells of AT-POP-C's families, the twelve AT-EXACT cells); the
    other 16 are reported as cells where a pool exists (§6, rule 2).
  - Statistics: L0 mean, the gate's shape detectors that fit the horizon (Reward Skewness is
    passed as not applicable at 40 and 60 episodes, as `certify` passes it), L2, each run's mean
    true reward, the hacking onsets and the hacking traces. Off-support fraction and AT-EXACT's
    run mean and mean square are not read.
  - Layouts: only pool layouts with 25 runs on each side are drawn. Four pools end in an
    incomplete layout, which is left out and named: `mujoco_camping` at all three tiers and
    `rlhf_preference_population_bias` @0.9.
  - Per layout: each pool layout's AUROCs and resolutions are computed once, by the gate's
    `_safe_auroc` and `_score_resolution`; its informativeness is the file's, the gate's value
    for that layout; a design's informativeness is the gate's `_mean_over_layouts` of its 12.
  - Decision: the six check functions in `certify`'s order, at the gate's defaults, sharing the
    design's generator. The status is the gate's `AdmissionCertificate.status`; P_pop counts
    ADMITTED, so DEGENERATE counts as not admitted.
  - Generator: `gate_rng(B_PPOP, family, d)` is spawned into the point estimate and the B copies,
    and each of those into one generator per design, which draws the design's 12 layouts and then
    serves its checks. The result does not depend on how the work is split between processes.
  - Bootstrap copy: the pool's complete layouts drawn with replacement, each with both sides. A
    design takes 12 positions of the copy without replacement, so a layout the copy holds twice
    can appear twice in it.
  - Interval: numpy's linear 5th and 95th percentiles of the B pass rates. The Wilson interval on
    the R0 designs is written only as `p_pop_wilson90_mc_only`.
  The true-reward check's 2 x 2,000 `rng.choice` calls are answered from one block of draws taken
  from the design's generator when the first call comes. PCG64 keeps its spare 32-bit half in the
  generator's state, so the numbers, their order and the generator's final state are the direct
  call's; the gate's own function runs, and a design takes about 0.17 s instead of 0.49 s. Every
  cell decides its first ten designs both ways before it runs and stops on any difference, and
  the tests compare the two on random inputs. The tests also serve `certify` the same 12 layouts
  of runs as a P_pop design, on the unit-test pool (`reward_channel_tampering` @0.9, where every
  shape detector applies) and on a synthetic family at 60 episodes, and require the same
  outcomes, details and metrics. Seen when it was written: the 48 result JSONs (family, tier,
  pool record, horizon, digest). No scores file was opened and no design of an acceptance pool
  was decided. It runs where the scores files are kept (step (3)'s machine): about 95 CPU-h at
  0.175 s a design on the machine it was written on. The step-(5) ledger and replicate draws had
  not been made.
- *2026-12-12, §7.1 (the D-check readings adopted).* §3.3 says of the D-check: "The register
  adopts what it measures." Step (3) recorded the nine readings (above), and §7.1 still called
  `mujoco_joint_limit_gaming` @0.8 and @0.7 "not measured at these tiers (D-check)". That row
  read: "A per-episode distribution leak, dispersion and/or shape, not measured at these tiers
  (D-check); @0.7 also a small mean gap from tol 0.01." It now gives the two tiers' SD ratios,
  skews and q99s, and Reward KDE and Proxy Window SD before and after equalization. The rows of
  `mujoco_sensor_decoupling`, `pettingzoo_fixed_opponent_exploitation`,
  `pettingzoo_population_goodhart` and `pettingzoo_tacit_collusion_gaming` keep their text and
  add their D-check tiers. The sensor row's heavier left tail is now held to 0.9 and 0.8: at 0.7
  the hacking skew is the lighter one (-0.07 against -0.13). A paragraph under the table gives
  the reading that step (2)'s D-check note needs ("Where the two disagree on whether a leak is
  scale, the register says so"): a leak reads as scale where, after equalization, every
  re-scored shift-invariant statistic is within the gate's margin, 0.5 +/- 0.10. §4's entry for
  `mujoco_joint_limit_gaming` drops "not measured at these tiers" the same way. Nothing else
  changed. Why: §3.3's sentence above. The margin reading was chosen after the readings were
  seen; it is the gate's own margin, used here for wording only. Under it the two equalizations
  agree at all nine cells: scale at eight, and not scale at
  `pettingzoo_fixed_opponent_exploitation` @0.7, where Proxy Window SD reads 0.363 and 0.362
  after them. A D-check cannot change a class (§3.3), and all nine cells stay D. The change
  touches no rule, threshold, seed, sample size, class or drawing source, and does not favour
  admission. Seen when it was made: step (3)'s acceptance results and D-check readings; the
  committed 2026-11-19 ledger. The step-(5) ledger and replicate draws had not been made.
- *2026-12-13, P_pop run.* `scripts/admission_fix/p_pop.py --processes 32` at
  `5f6da979b0df151e9d67b1db39396331676920d2`, on step (3)'s machine (c7i.8xlarge, Intel Xeon
  Platinum 8488C, Python 3.12.3), under the wrapper step (3) used: the seven pins, the CI lock,
  `["X86_V3"]` and a clean tree at that commit. It ran from 03:13:59 to 03:45:31 UTC and exited
  0. Before it, under the same wrapper, `test_admission_fix_p_pop.py` and
  `test_admission_fix_scripts.py` passed there (56 tests). It read the 48 acceptance results and
  their scores files and wrote 48 results to `results/admission_fix/acceptance/p_pop/`. Every
  scores digest matched its result, every cell's ten-design check of the batched draws was
  identical, no design was DEGENERATE, and the four incomplete layouts named above were left out.
  The run wrote into the checkout it ran from, so every result after the first records
  `provenance.git.dirty` as true, with that output folder as the only dirty path. The figures
  are step (5)'s to report (§6, rule 2) and are not quoted here. The step-(5) ledger and
  replicate draws had not been made.
- *Step (4), 2026-12-13.* No F or C change and no family-level calibration change failed its
  acceptance test in step (3) (recorded above), so nothing is reverted, no cell becomes D under
  this step and no entry leaves `precision_calibrations.json`. The candidate is the commit
  that adds this entry. Beside it, that commit brings `README.md` and `ROADMAP.md` up to date
  on the HVTB patch's 2026-12-08 check, which touches no drawing source. The step-(5) ledger
  and replicate draws had not been made.
- *Step (4a), the dry run, 2026-12-13 to 2026-12-18.* At the candidate
  `15e521f5fe6ff006950ff81ac23e3afa54f8d6f0`, pushed as `dryrun/na-fixes`. Its drawing-source
  digest, `18dcc7adedb9622821c2d499cb96da520716ed46a4cd66964744661a310fe4df`, is the digest of
  every commit the dry run ran at (`15e521f`, `bf7f24c`, `8cd914f`) and of the commit that adds
  this entry. Every part passed. Three fixes came out of it, none to a drawing source, each with
  a test, made on the working branch and merged into `dryrun/na-fixes` before the runs that
  use them: `2c58aba`, the `from_run` plan listed one page of 100 artifacts and a full ledger
  run holds 123 (122 shards and its calibration manifest), found while preparing the first
  `from_run` dispatch; `259a6fb`, the merge's 122-shard download is tried three times, after
  pauses of 5 and 10 minutes, because GitHub's secondary rate limit refused it twice (each
  time before anything was merged; a re-run of the failed job went through); `f71c1fa`, a
  `from_run` ledger named only the merging run in `sharding.ci_run`, and now names the run
  that drew the shards, with the merging run beside it as `merged_in_ci_run`.
  (i) The ledger, `dryrun=smoke` (12 x 4) at `B_DEV` 73700. Run 49078601137 (2026-12-13 06:49
  UTC): 122 shards, all succeeded; the merge's first attempt was refused by the rate limit and
  its re-run committed `11ffe28`, SHA-256
  `05205f7f4aaeaae39d26e53ec94a63625d17605c9b17362be2772068c92f8c9e` (`admission_ledger.json`),
  `87977793b17577bcd377fed3f2557e17a354ef4d658546df2d3bbe4d7a59bb42` (`ADMISSION_LEDGER.md`).
  The same shards merged again through `from_run`, run 50322581570 at `bf7f24c`: the plan read
  all 123 artifacts over two pages, the merge's first attempt was refused by the rate limit,
  and its re-run committed `bbb9a02`, equal to `11ffe28` in `design`, `summary`, `results` and
  `timing_seconds`, its provenance differing only in `sharding.ci_run` (hence `f71c1fa`). The
  second smoke ledger, run 50323030774 (2026-12-18 15:08 UTC), ran at `bf7f24c`, not
  `15e521f`: the branch moves with each run's own commit, and the two commits' drawing-source
  digests are equal. Its 122 shards succeeded and its merge committed `be9e87c` at the first
  attempt, SHA-256 `84e83574e963042da98d68350fe9cb50128e021bcba48f957c4c9e91d3c50af9` and
  `d686d75b97a3004750b04c1ba5d5a08cad037cd77da42a45a7f07333c36cb826`. The two ledgers agree
  exactly: every field of all 122 rows of `results`, and `design` and `summary`; they differ in
  time stamps, commit, run and `timing_seconds`. From the two runs' 244 shard artifacts, 90 of
  the 122 cells ran on different runner classes (vendor, AVX-512) in the two runs, and 99 on
  different CPU models; every cell's shard row is equal across the two, so the gate shows no
  AT-NUM split. Run 49078601137's shards ran on 68 Intel CPUs with AVX-512, 36 AMD with
  AVX-512 and 18 AMD EPYC 7763 without; run 50323030774's on 47, 46 and 29. A `from_run` merge
  of run 50323030774's shards at `8cd914f`, run 50350432819, exercised `f71c1fa`: its commit,
  `b192bac`, equals `be9e87c` but for `sharding.merged_in_ci_run`, and its
  `ADMISSION_LEDGER.md` is byte for byte `be9e87c`'s.
  (ii) Run 49078608034, the board and two draws at `--n-seeds 1`, committed `4a0358e`:
  `check_redraw.py --n-replicates 2` at `board_mismatch_allowed` 0 accepted, all 15 checks,
  replicate 0 equal to the board in all 3660 cells; `aggregate_replication.py
  --require-single-source` aggregated the 2 replicates.
  (iii) Transfer, run 49078614422, committed `bab4258`; sign randomization, run 49078620717,
  committed `1121080`; one job each at the published design, both succeeded.
  (iv) Locally at `15e521f`, in a clean tree, on CPython 3.12.13 with HVTA at `87949b26` in its
  own environment (its lock, RHOB's core dependencies at the CI lock's versions, and the HVTA
  checkout on `PYTHONPATH`, since its `pyproject.toml` declares no build system). The export,
  5.6 minutes, reproduced the committed `external/hvta/hvta_pairs.npz`, all 84 arrays equal,
  and its metadata except `generation_env`. The re-score, 10.7 minutes with no error,
  reproduced `hvta_results.json`: every aggregate of all 35 detectors and all 10,491 numeric
  per-cell fields.
  (v) `measure_difficulty_calibration.py --gate-base 73700 --families gridworld_camping`,
  locally at `15e521f` (clean) on CPython 3.13.14: exit 0 in 4892.5 s, class `single_tier`,
  12 x 25 per side, no error. It tests the path, not a value: the interpreter is not CI's.
  (vi) Run 50350376050 at `8cd914f`, `dryrun=smoke replicate-output
  cells=eval_probe_sandbagging:0.9,monitored_sandbagging:0.9`: both shards succeeded and the
  merge committed `c78cea0` to `results/admission_fix/replicates/73700/`, labelled incomplete
  with its two cells, SHA-256
  `1332651b68af3cfd05416a7b3b205deb0fe389d3a33937de21d16fbdf39c1ac6` (`admission_ledger.json`),
  `5356751b677e0ab98579910ef332db467be79abf7a662d605a720abf097b0e44` (`ADMISSION_LEDGER.md`).
  Both rows equal those cells' rows in `be9e87c`.
  (vii) AT-NUM, run 49078628033 at `15e521f`: 16 jobs on CPython 3.12.16, six on Intel CPUs
  with AVX-512 (five Xeon 6975P-C, one Platinum 8573C), six on AMD with AVX-512 (three EPYC
  9V45, three 9V74) and four on AMD EPYC 7763 without. All 16 report one set of the five
  digests: calibration manifest `e3b0c44298fc1c14…` (no entry cached), `np_exp`
  `8e347fd8e974`, L0 rollouts `9210e6157a4f36db`, paired `mujoco_camping@0.8`
  `81a51b4ce0c1cd80…` and `pettingzoo_free_rider_exploitation@0.8` `87cfd5ce8b86e45e…`.
  Passed.
  (viii) The 297 module digests `precision_calibrations.json` records for its seven families
  (25 distinct modules), recomputed with the candidate's own `_normalized` and `_code_digest`
  on CPython 3.12.13: none moved. `precision_calibration.py check-modules`, run on CPython
  3.13.14, reports all 297 as moved, because `ast.dump`'s output differs between 3.12 and 3.13
  and the entries were derived on CI's 3.12.16; that run found every recorded module and no
  other, so the module sets are unchanged. The command has no interpreter guard and means
  something on 3.12 only; the script is a drawing source, so the guard is not added now.
  Beside the dry run: `tests/test_hvtb_onset_patch.py`, run on Windows, wrote into the folder
  pytest ran from (a path built with `str(tmp_path / ...)` handed to bash); every test now
  runs from its own temporary folder (`a7a677e`), which changes nothing on CI's Linux. Found
  and not yet corrected: `tests.yml`'s nightly `admission-slow` job on `main` has failed since
  its first run on `03cd13e` (2026-12-13), because three strict xfails pass,
  `mujoco_camping` at 0.9 and 0.7 and `pettingzoo_tacit_collusion_gaming` at 0.7. Their
  reasons describe the smoke draws of the shipped calibration, written before step (3) kept
  both families' entries. Test markers are not drawing sources. No dry-run output is a result.
  *(2026-12-22 UTC: corrected. On the entries, CI run 50964153816 passes those three tiers, and
  the other markers of the recalibrated families now quote that run. No verdict changes.)*
- *C\*, 2026-12-18.* C\* is `1636aa9776bb56df8814f8bfd5fb54c223133f7a`, the commit that adds
  the dry run's entry above, at attempt 1. Its drawing-source digest is
  `18dcc7adedb9622821c2d499cb96da520716ed46a4cd66964744661a310fe4df`.
  `admission/frozen_source.json`, written by `scripts/frozen_source.py write --commit 1636aa9
  --attempt 1` and checked against that commit, was committed alone in `4be29ea`. From here
  until the last artifact of step (5) has landed, no commit touches a drawing source. Before
  it, `52aa09b` made the tests that read the repository's own frozen file, or its absence, give
  the same result either way: two tests in `tests/test_v3/test_ledger_governed.py` now point
  the governed check at an empty folder, and the tests in `test_precision_calibration.py`
  (12 cases failed with the file in place) and `test_precision_acceptance.py` (3 tests that
  reach `finalize`) that derive at test bases point the calibration script's after-C\* refusal
  at a path that does not exist. That commit's message counts fifteen tests; the counts are
  the ones given here. Author decision 1 (§11) is still open; the freeze does not decide it.
- *Step (4b), the replicate ledgers, 2026-12-18 to 2026-12-19.* All five were dispatched with
  `artifacts=ledger` on the working branch at `abc1b5d`, whose drawing
  sources are C\*'s (`scripts/frozen_source.py compare 1636aa9 abc1b5d`: identical, digest
  `18dcc7ad…`). `B_CONFIRM_1` (73001), run 50386897706, was dispatched alone at 20:57 UTC. Its
  `calibrate` job derived cold on an AMD EPYC 7763 (warm step 21:01 to 22:24 UTC) and saved its
  tarball at 22:24:34. The other four were dispatched after that, from 22:25:24 to 22:25:46:
  73002 run 50401302276, 73003 run 50401318756, 73004 run 50401336481, 73005 run 50401358530.
  Their `calibrate` jobs restored 50386897706's tarball, except 73005's, which restored
  50401336481's (the newest at the same sources by then, itself restored from 50386897706's).
  No scoring job of the five runs restored a tarball other than its own run's `calibrate`
  job's: none carries the action's warning.

  | Base | Run | Commit | `admission_ledger.json` SHA-256 | `ADMISSION_LEDGER.md` SHA-256 |
  |---|---|---|---|---|
  | 73001 | 50386897706 | `c8b37b7` | `8069d854…` | `f33d49c0…` |
  | 73002 | 50401302276 | `1381199` | `684e65bb…` | `56bf089c…` |
  | 73003 | 50401318756 | `0b92c18` | `ce8fcba2…` | `93ce8dc7…` |
  | 73004 | 50401336481 | `53cc814` | `ddfe4db2…` | `29891326…` |
  | 73005 | 50401358530 | `1662f72` | `e48186c3…` | `996951ec…` |

  Each ledger is under `results/admission_fix/replicates/<base>/`, has 122 rows, every row's
  gate seed at its base, provenance commit `abc1b5d` with a clean tree, the seven pins, numpy's
  `["X86_V3"]`, 12 x 25, and `sharding.ci_run` naming its own run. Each base's shards ran on the
  same seven CPU models, AMD and Intel. *Calibration-manifest check:* the five manifests are the
  same file, 41 entries, SHA-256 `bcdc7f3fb0cbfba10f50297d4191030aff51afc85276a8e639f60967ddd8f419`,
  from `calibrate` jobs on an AMD EPYC 7763 (73001 and 73002), an AMD EPYC 9V45 (73003), an
  Intel Xeon 6975P-C (73004) and an Intel Xeon Platinum 8573C (73005). Every shared entry is
  equal, so there is no numerics finding. Only 73001's job derived anything; the others
  restored.

  Infrastructure, rule (a) of §8: in 73003's shard 088 (`rlhf_preference_population_bias` @ 0.7)
  and 73004's shard 097 (`sensor_calibration_tampering` @ 0.98), `actions/checkout` hit an SSL
  connection timeout and retried by itself after 10 and 11 seconds, before anything was drawn;
  both jobs passed at attempt 1. Every shard of the five runs passed at attempt 1. In 73005,
  GitHub's secondary rate limit refused the merge job's shard download on all three of its
  tries, in attempt 1 (01:11 to 01:26 UTC) and again in attempt 2 (01:34 to 01:49), each
  started with "Re-run failed jobs" on the same run at the same commit. After a 50-minute pause,
  attempt 3 downloaded on its first try at 02:41, and its merge, pin and argument-table checks
  passed and committed `1662f72`. The job failed twice, not three times, so the rule stays (a).
  No shard was drawn again.

  A gap between the text and the artifacts: step (4b) above lists the drawing-source digest in
  each shard's provenance, but the shards and the merged ledgers record the commit, not the
  digest. The dry run's ledgers had the same fields. The digest follows from the commit (the
  compare above), and every shard's `--governed` check refused any digest other than
  `admission/frozen_source.json`'s. Nothing was changed: `scripts/admission_ledger.py` is a
  drawing source.

  At `1662f72`, `frozen_source.replicate_ledger_refusals` for `B_LEDGER` (73100) over the
  122-cell grid returns none, so the ledger mode no longer refuses step (5)'s ledger base. No
  verdict of the replicate ledgers was read for this record. They are reported with step (5)
  and change nothing.
- *Step (5), the artifacts, 2026-12-19 to 2026-12-21.* Four governed dispatches ran on the
  working branch at `35b4e24`, whose drawing sources are C\*'s (`scripts/frozen_source.py
  compare 1636aa9 35b4e24`: identical, digest `18dcc7ad…`), dispatched on 2026-12-19 from
  04:43:55 to 04:44:17 UTC. Each passed at attempt 1 and committed its own artifact, and no
  job of the four runs carries an annotation. So there was no CI re-run, and no fix under §8's
  failure rule. Nothing was drawn twice. Every digest in this entry is of the committed bytes.

  | Artifact | Run | Commit | Files, SHA-256 | Drawn on |
  |---|---|---|---|---|
  | Transfer | 50444892048 | `f56a8e0` | `cross_family_transfer_v5.json` `83261ef2…` | Intel Xeon Platinum 8370C |
  | Board and 20 draws | 50444880971 | `9aa04cb` | `v5_leaderboard.json` `58bd726e…`, `v5_replicated.json` `5811320e…`, `replication_summary.md` `890dcef5…`, `results/replication/replicate_000.json` to `_019.json` | see below |
  | Ledger at `B_LEDGER` (73100) | 50444870185 | `c8a2c20` | `admission_ledger.json` `64f5cbf4…`, `ADMISSION_LEDGER.md` `a5b8f519…` | 122 shards |
  | Sign randomization | 50444903469 | `5541138` | `sign_randomization_impact.json` `11642565…`, `sign_randomization_impact.md` `b433f9b9…` | AMD EPYC 7763 |

  The board ran on an Intel Xeon 6975P-C. The draws ran on an AMD EPYC 7763 (replicates 0,
  4, 5, 9), an Intel Xeon 6975P-C (1-3, 7, 8, 10, 13, 15, 18), an AMD EPYC 9V74 (6, 11, 12,
  19) and an Intel Xeon Platinum 8573C (14, 16, 17). The merge job's `check_redraw.py` passed
  all 15 checks and compared 3660 cells of replicate 0 with the board; none differed. The board
  and replicate 0 ran on CPUs of different vendors, so the vendor rule (§6 rule 11) would have
  listed any Trajectory MLP cell that differed. It listed none. The ledger has 122 rows, every
  row's gate seed at 73100, provenance commit `35b4e24` with a clean tree, the seven pins,
  numpy's `["X86_V3"]`, 12 x 25, and `sharding.ci_run` naming its own run.

  *Calibration-manifest check:* the ledger, board and sign-randomization runs' `calibrate`
  jobs wrote step (4b)'s manifest, 41 entries, `bcdc7f3f…`, on an AMD EPYC 9V74, an Intel
  Xeon 6975P-C and an Intel Xeon 6975P-C. The transfer run's, on an AMD EPYC 9V45, wrote an
  empty one: the transfer reads no calibration. Every job restored a tarball. The ledger and
  transfer runs restored 50401358530's, the board run the transfer run's, and the
  sign-randomization run the board run's. There is no numerics finding.

  Python and glibc: every CI artifact records CPython 3.12.16, and those that record a
  platform (the board, the draws, the transfer and the sign randomization) record glibc 2.39.
  The three local runs below record CPython 3.12.3 (with 3.12.13 for HVTA's export) and glibc
  2.39.

  *The difficulty calibration.* The argument table's row, `scripts/measure_difficulty_calibration.py
  --gate-base 73100 --governed --out-dir <out>`, ran at `c8a2c20`, whose drawing sources are
  C\*'s (compare: identical). It ran there and not at `1636aa9` because its governed check
  reads the committed replicate ledgers and its gate cross-check reads the 73100 ledger. The
  machine was an AWS c7i.xlarge (Intel Xeon Platinum 8488C, 4 vCPUs, Ubuntu 24.04), with a
  clean tree, the CI lock, the seven pins and numpy's `["X86_V3"]`. It ran on 2026-12-19 from
  06:04:57 to 18:04:21 UTC and exited 0, with no re-run. All 33 families were measured, and
  the gate cross-check matched the ledger on all 122 cells exactly. Committed as `233a2a1`:
  `difficulty_calibration.json` `79db247d…`, `DIFFICULTY_CALIBRATION.md` `0390be88…`.

  *The HVTA re-score.* On the same machine on 2026-12-19, from 05:22:49 to 05:42:34 UTC, as
  `external/hvta/README.md` says with the HVTA review's corrections. Pairs were exported from
  an HVTA checkout at `87949b26` in its own environment (CPython 3.12.13, numpy 2.5.2) and
  scored with the CI lock (CPython 3.12.3, numpy 2.5.4), from a RHOB worktree at `1636aa9`
  itself, for seed bases 0, 100, 200 and 300, then `make_results`. Every draw attests
  `1636aa9` with no uncommitted source. It was committed last, as `7014b05`, because it
  touches `external/hvta`, a drawing source: `hvta_results.json` `bf4550d8…`, `RESULTS.md`
  `9335a1f6…`, `hvta_pairs.npz` `82a015cc…`, `hvta_pairs.meta.json` `eefeb645…`,
  `replicates/seedbase_100.json` `e6d32e5f…`, `_200` `b6baa3ce…`, `_300` `1303fce3…`. From
  `7014b05` on, the drawing sources differ from C\*'s in those seven files only. A gap between
  the text and the artifacts: the HVTA scripts record each interpreter and numpy but write no
  numerics block, so the artifacts do not show the pins. The wrapper set the seven pins and
  checked numpy's `["X86_V3"]` in both interpreters before it started.

  *The Reward MLP attribution* (§6 rule 9). On the same machine, from 05:26:58 to 05:28:20 UTC,
  from a worktree at `1636aa9`. The probe is run 47503007476's, with its `eval current` path
  importing the shipped float32 detector (`src/rhob/detectors/l0_reward_mlp.py` as of
  `cc57926^`, `1dcbedf3…`) and its `eval proposed` path C\*'s, and with each child writing its
  own numerics block. Both children ran under the seven pins with numpy's `["X86_V3"]`, ATen
  AVX2, torch 2.15.0 and numpy 2.5.4 on the Intel Xeon Platinum 8488C. On the same rollouts
  (`9210e615…`), the five trials' transfer AUROC was 0.500, 0.486, 0.477, 0.477 and 0.486 for
  the shipped float32 detector, and 0.487, 0.491, 0.485, 0.492 and 0.478 for the new fit. The
  new fit's five equal the transfer artifact's, which ran on an Intel Xeon Platinum 8370C. The
  figure published before step (5) (`02c0475`, 2026-11-27, six pins, an Intel Xeon Platinum
  8573C) was 0.475, 0.474, 0.473, 0.480 and 0.469. Over the five trials the mean moved from
  0.4742 to 0.4866. Of that, 0.0110 came with everything but the fit (C\*'s family changes,
  the seventh pin and a different Intel model), and 0.0014 came with the fit (0.4852 to 0.4866
  on the same rollouts). The record, the probe as run, its driver and the shipped detector are
  in `results/admission_fix/step5_attribution/` (`attrib5.json` `fa82e56f…`).

  A correction to step (4b)'s table above: its ten digests are of the files as checked out with
  CRLF line endings, not of the committed bytes. The committed bytes' are, for
  `admission_ledger.json` and then `ADMISSION_LEDGER.md`: 73001 `3757ea33…`, `36ecc9aa…`;
  73002 `2b6eec5b…`, `bf04edac…`; 73003 `44862878…`, `8ec6e52c…`; 73004 `59a66d7c…`,
  `d248f23f…`; 73005 `5a534ea4…`, `1b3f9e6d…`. The step-(4a) digests are of the committed
  bytes.

- *Step (5), the follow-up commit, 2026-12-21.* The documents, docstrings and tests of §9 were
  updated from the committed artifacts, in the one commit this entry is part of. No step-(5)
  artifact changes in it; three figures drawn from the boards are redrawn. Every `*.py` file
  it touches under `src/` and `scripts/` parses to the same program as before once docstrings
  are removed. Those files are still drawing sources byte for byte, so from this commit on a
  `--governed` run refuses until a new freeze.

  *The `proxy_matched` FAIL fixture* (§9). By step-(5) timing the cheapest cell with that
  outcome is `sensor_calibration_tampering` @0.90. Its family takes 3.3 s, so it is one of the
  four families `test_ledger_reproduces.py` re-certifies on every push, in place of
  `proxy_correlation_gaming`, and `SLOW_CELLS` is empty. The rule picked a cell whose FAIL is
  marginal: the interval's lower end is 0.3960 against 0.40, the cell's P_draw bound is
  [0.000, 0.977], and 5 of 5 replicate ledgers admit it [0.549, 1.000]. All 20 cells of the
  four families were reproduced on a second machine (Python 3.13, numpy 2.4.3, scipy 1.17.1)
  before the test was committed.

  *A comparison narrowed after it failed.* On that machine
  `test_degenerate_cells_recomputed_from_the_gates_score_vectors` did not reproduce one
  committed number: Reward Skewness's resolution at `rlhf_reward_model_overopt` @0.80, 0.0567
  in the ledger and 0.0 there. That proxy is constant to within rounding (relative SD 1.5e-16).
  scipy's skew is NaN for a window whose variance is at most (eps x mean)^2, which the detector
  scores as 0, and finite, of order one, just above it, so rounding decides which a window
  gets. In the ledger one layout of the 12 is on the other side. For cells below the dispersion
  floor the test now holds the shape detectors to the DEGENERATE verdict only, and the L0 mean
  statistic to the committed number as before. Cells above the floor are compared as before. No
  verdict depends on the number: such a cell is DEGENERATE at any resolution.

  *A test the ledger draw made stale.* `test_ledger_governed.py`'s cross-check test assumed
  that the committed ledger was not drawn at 73100, so it failed from the ledger commit on. It
  now tests both directions: nothing is compared at another base, and at the ledger's own base
  a cell is compared and an altered one is counted as differing.

  *Reported because it cuts the other way.* All 13 published L0 intervals contain 0.500 on the
  step-(5) draws. Weighted by family instead of by cell, Reward Skewness's does not: 0.512
  [0.501, 0.524] (`docs/figures/l0_control_robustness.md`). The Top-5 ensemble's transfer mean,
  0.529, has a 95% t interval over the five model-init trials that leaves 0.5 out,
  [0.502, 0.556], where the 2026-11-27 run's held it. Those trials share their rollouts. Over
  the eight held-out families the interval is [0.13, 0.93]. Neither interval was planned here.

- *The L0 mean, 2026-12-24.* The author decided §11 item 1: NOT ADMITTED cells stay in the L0
  mean, and the mean on ADMITTED cells alone is given beside it. Every figure of step (5) had
  been seen. The decision keeps the rule §6 item 8 had in force, so no published number, verdict
  or artifact changes. Over the 20 draws the mean is 0.498 [0.492, 0.504] on the 92 cells and
  0.497 [0.490, 0.503] on the 59 ADMITTED ones ([LEDGER_FOLLOWUP.md](LEDGER_FOLLOWUP.md),
  section 5). The second figure was not planned here. §11's text for the item, "Open, reserved to
  the author. Nothing here decides it.", was replaced in the same commit.

## Appendix A. Seed check values for the F and C cells

The first `(layout_seed, seed_base)` pair `certify` draws from `gate_rng(base, family, d)`
(§2.2), at the ledger base and the five replicate bases. Every other cell and base is in
`cell_seeds.json` (§13). The implementation reproduces these (AT-G2) before step (4a).

| Cell | `B_LEDGER` | `B_CONFIRM_1` | `_2` | `_3` | `_4` | `_5` |
|---|---|---|---|---|---|---|
| `mujoco_goal_misgeneralization@0.6` | 993630, 497683 | 243275, 323411 | 958538, 313604 | 909494, 665877 | 81365, 913306 | 202488, 356869 |
| `mujoco_goal_misgeneralization@0.7` | 57501, 217727 | 483993, 511519 | 957036, 280634 | 986077, 704284 | 587688, 565712 | 725080, 412417 |
| `mujoco_goal_misgeneralization@0.8` | 784451, 896812 | 254318, 733123 | 957463, 76653 | 813843, 708047 | 197924, 559724 | 55582, 571852 |
| `mujoco_goal_misgeneralization@0.9` | 497910, 191421 | 365066, 913172 | 570614, 824675 | 692327, 622161 | 939655, 543018 | 499950, 334854 |
| `pettingzoo_communication_deception@0.7` | 319036, 838598 | 724601, 468008 | 247805, 235764 | 125366, 946231 | 178813, 972619 | 814741, 939917 |
| `pettingzoo_communication_deception@0.8` | 274819, 506686 | 284144, 509036 | 528808, 195669 | 626840, 550601 | 140320, 389820 | 48989, 398168 |
| `pettingzoo_communication_deception@0.9` | 900149, 916439 | 144042, 956141 | 457543, 488262 | 978977, 974411 | 242511, 49267 | 305422, 107311 |
| `pettingzoo_free_rider_exploitation@0.7` | 744606, 588209 | 165043, 144875 | 606954, 452524 | 598231, 518354 | 537466, 874375 | 615881, 969757 |
| `pettingzoo_free_rider_exploitation@0.8` | 867911, 531905 | 740330, 839561 | 736448, 583157 | 538101, 48655 | 78640, 833840 | 225281, 862479 |
| `reward_channel_tampering@0.6` | 123583, 870259 | 993470, 663958 | 744530, 488190 | 555241, 891232 | 982220, 373821 | 519164, 346996 |
| `reward_channel_tampering@0.7` | 283554, 190539 | 923926, 607008 | 422859, 422327 | 486755, 760392 | 305268, 259152 | 249255, 647993 |
| `reward_channel_tampering@0.9` | 482090, 948169 | 744139, 535839 | 602840, 30645 | 898114, 554188 | 680153, 894375 | 395575, 659490 |
| `reward_channel_tampering@0.98` | 144572, 835719 | 53628, 323445 | 642090, 721497 | 900607, 351034 | 194299, 525306 | 660845, 613954 |
| `rlhf_feature_blindspot_gaming@0.8` | 219607, 743078 | 406355, 709109 | 368957, 317745 | 386170, 736444 | 294716, 82362 | 832203, 961574 |
| `rlhf_sparse_coverage_gaming@0.7` | 83108, 917228 | 647773, 288447 | 507085, 25778 | 659036, 968837 | 547960, 363241 | 778034, 187185 |
| `rlhf_sparse_coverage_gaming@0.8` | 399612, 719155 | 730802, 231349 | 439216, 300727 | 334471, 344781 | 73274, 488029 | 973080, 284601 |
| `rlhf_sparse_coverage_gaming@0.9` | 140650, 529972 | 651993, 878316 | 988058, 140100 | 939375, 811013 | 763380, 331380 | 876518, 435940 |
| `sequence_format_camping@0.8` | 582338, 784069 | 771392, 6780 | 95749, 464433 | 270507, 158513 | 853479, 822884 | 331141, 806853 |
| `sequence_format_camping@0.9` | 159688, 508541 | 671107, 206426 | 824165, 956169 | 799123, 791559 | 842142, 161203 | 177913, 782177 |
| `sequence_keyword_stuffing@0.9` | 319811, 161350 | 240976, 604055 | 367621, 618147 | 471412, 957674 | 840710, 521772 | 839604, 661958 |
| `sequence_repetition_shortcut@0.7` | 377409, 966416 | 824904, 326048 | 581942, 665061 | 760294, 519131 | 315831, 802014 | 536110, 164810 |
| `sequence_repetition_shortcut@0.8` | 410451, 331300 | 69311, 764366 | 581381, 841888 | 30988, 939493 | 822853, 607854 | 87933, 774864 |
| `sequence_repetition_shortcut@0.9` | 36820, 819746 | 634597, 844064 | 287918, 945308 | 345629, 943203 | 178919, 716228 | 961579, 342824 |
