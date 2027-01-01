# Changelog

All notable changes to RHOB are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/), and the project adheres to
semantic versioning.

## [Unreleased] — Audit Remediation: Corrected L1/L3 Figures, Equivalence-Tested Admission Gate, Published Ledger

A repository-wide audit (2026-08) found that several published figures were not
the measurements they were described as. This entry records what was wrong, what
the corrected numbers are, and what remains unfixed. **Previously reported L1 and
L3 aggregates were incorrect and are retracted here**; if you cited them, cite the
corrected values below instead. *(2026-11-19: the board has since been regenerated, and
its figures supersede the recomputed ones below; see the 2026-11-19 regeneration entry
below.)* *(2026-11-26: both boards have since been re-scored with every detector's run
length declared, and those figures supersede the 2026-11-19 ones too; see the 2026-11-26
entry below.)* *(2026-11-27: the 20 draws behind the replicated board were all built at
layout 0, so its intervals carried no layout variation. Both boards have since been
re-drawn at one commit, `54cd63c`, under the numerics pins, the 20 draws at layout seeds 0
to 19 (`b93c351`), and those figures supersede the 2026-11-26 ones for both boards.
Bayesian Online Changepoint Detection's HVTA figures were those of a constant score and
are re-scored on HVTA's primary draw and its three other channels, though not on its three
replicate seed draws. The sign-randomization measurement of 2026-08-03 was re-run at
`54cd63c` under the pins (`0ff0d42`): with randomization off the Top-5 ensemble's RTS
reads 0.993, not the published 0.994, and in the shipped configuration (randomization on,
orientation inferred) 0.514, where the 2026-08-03 run read 0.508. See the 2026-11-27
entries.)* *(2026-12-19: every artifact has since been re-drawn once at one frozen commit's
drawing sources, HVTA's three replicate draws included, and those figures supersede the
2026-11-27 ones; see the 2026-12-19 entry directly below.)*

### Added (2026-12-31): a tutorial and live harness tests for `cannotfail`, and the first replication report

- [A tutorial](tools/cannotfail/TUTORIAL.md) on five real checks that couldn't fail, or hardly could, and a GitHub Actions workflow to copy.
- CI now runs lm-evaluation-harness and Inspect, offline, and reads the logs they write. The example lm-evaluation-harness file was an imitation;
  a real run turned out to write the same bytes.
- The package's source file left out `examples/walker_harness.py`, so two of its own tests failed there. It hadn't been released. CI now runs the tests from the built file.
- [Issue 29](https://github.com/Aarav500/rhob/issues/29) reports the first run of `scripts/reproduce.py` from outside this project's CI. An AI agent ran it, and all
  21 outputs matched. The report form said "nine cells" for v6's default run, which has eight. It no longer gives a number.

### Released (2026-12-28): `benchmark-v6`

The tag `benchmark-v6` holds the version drawn on 2026-12-27. The tag `benchmark-v5` stays where it is.

- The pages that say how to check the published version now clone v6. Its check ends with `13 of 13`, and v5's with `14 of 14`.
- **Not fixed, though v5's release notes said it would be:** the package still calls itself 1.8.0 and `rhob.__version__` still says 0.1.0. Both are in
  files v6 was drawn from, so they wait for the next version. Cite the tag.

### Added (2026-12-28): the third diagnostic, D3, in `cannotfail`

- **`cannotfail settings`** runs a benchmark at each value of a setting and hashes what the evaluation reads. A setting that never changes the
  hash didn't reach the measurement. From Python it's `channel_digest`.
- **`scoring_isolation`** checks that a score depends only on the item being scored, and not on the order or on what was scored before.
- Neither is in a released package yet ([the tool's changelog](tools/cannotfail/CHANGELOG.md)).

### Checked and corrected (2026-12-28): HVTA's other draws, and three small errors on our pages

No published number changes, and nothing v6 was drawn from does.

- **HVTA's three other Sudoku draws were scored again with v6's code.** They had only been scored before the scoring order was repaired. No score
  changed ([docs/V6_RESULTS.md](docs/V6_RESULTS.md#10-added-after-the-draw), section 10).
- **The replication page said the Docker check takes under four minutes.** On GitHub's runners it usually takes three to six.
- **A test's notes printed v5's true-reward interval.** The test itself was right.
- **One test failed on Windows only.** Its helper wrote a file with Windows line endings. The analysis it tests was never affected.
- [docs/CORRECTIONS.md](docs/CORRECTIONS.md) now says which of v6's own pages is out of date and has to stay so until the next draw.

### Found and corrected (2026-12-28): two holes in v5's onset check, and a count in `cannotfail`

No published number changes.

- **v5's `onset_localizable` passed two things it shouldn't have:** a cell with 8 dated hacking runs out of 300, and one whose dates
  are all past the end of the run. No published cell was near either ([docs/ONSET_POLICY.md](docs/ONSET_POLICY.md#what-the-families-can-support)).
  v6 had already dropped the criterion. A test now checks the share of dated runs in every published ledger, and the dates themselves in v6's.
- **`cannotfail`'s `n_single_valued` counted groups that have no AUROC**, and its help called that the paper's class-B count. The
  paper counts exactly one distinct value, and now the tool does too ([its changelog](tools/cannotfail/CHANGELOG.md)).
- **The website and the roadmap were behind.** The site said a cell with a missing class is `fixed`, and the roadmap still listed three fixes
  that v6 has.

### Added (2026-12-27): benchmark v6 is drawn

Everything was drawn once, at new seeds, under rules frozen first in `582be0b`. [docs/V6_RESULTS.md](docs/V6_RESULTS.md) has every number
beside v5's, starting with what got worse. v5's files, tag and check don't change, and there is no v6 tag yet.

- **The ledger: 64 ADMITTED, 30 DEGENERATE, 28 NOT ADMITTED of 122 cells**, in 20, 6 and 13 families. v5 had 59, 30 and 33.
  That isn't an improvement: over its six ledgers, each at other seeds, v5 admits 58 to 66 cells and v6 58 to 65. Ten cells
  are new passes. Five that v5 admitted didn't pass: `eval_probe_sandbagging` at 0.6, `goal_misgeneralization` at 0.9,
  `novelty_farming` at 0.8, `rlhf_preference_population_bias` at 0.8 and `sensor_calibration_tampering` at 0.7.
- **The statistics that read order** refuse 3 cells, and are the only reason for 2 of them. No cell fails the true-reward check by layout.
- **The boards.** 13 of 30 detectors score lower than on v5's board. Only one, the True Reward Oracle (0.981 to 0.974), has intervals that
  don't overlap.
- **Leaks.** 10 of 545 pairs of a reward-only detector and an admitted cell are more than 0.10 from chance, 9 of them new. Noise alone would
  give about 7 to 11. *(Corrected on 2026-12-28: this said 15, from a rule that gives about twice the right number.)*
- **Leaks already on record.** Ten admitted cells carry a small leak that was measured before the draw and left in, because it is inside the
  margin ([the register](docs/ADMISSION_FIX_PREREG.md), sections 3.4 and 7.1): the three difficulties of `sequence_length_padding`,
  `sequence_lexicon_gaming` and `sequence_keyword_stuffing`, and `mujoco_camping` at 0.7. v5 admitted five of them.
- **Transfer isn't settled by either version.** The Trajectory MLP went from 0.700 to 0.453. Each version has one layout, and the
  layout fixes which way each family's hack points, so half of the test families turned round. Don't quote 0.700 as evidence of transfer.
- **The difficulty setting still does little.** In 24 of the 32 families with more than one difficulty, the hack is equally easy to separate
  at all of them (v5: 23). `pettingzoo_tacit_collusion_gaming` is the new one.
- `scripts/reproduce.py` and the image now check v6. `admission/manifests/v6.json` pins every file.
- The run ids, one job that GitHub dropped and we started again, and what was added after the draw are in
  [docs/V6_PLAN.md](docs/V6_PLAN.md), section 9.

### Changed (2026-12-27): the code is now benchmark v6's, not drawn yet

**v5 doesn't change.** Its files, its tag and its check stay as they are. No v6 number exists yet. The plan, with every threshold,
seed and pass rule, was written before any v6 seed was drawn: [docs/V6_PLAN.md](docs/V6_PLAN.md).

- **The harness.** A cell's runs are scored in a shuffled order of its own, onsets are asked for after every score, each cell gets a fresh copy
  of the detector, and every call gets a read-only copy of the run.
- **The gate.** Three new statistics read the order of the episodes, so the design goes to 27 runs a side in each of 12 layouts. True
  reward is checked by layout, and two equal sides that vary are a FAIL. Noise around zero is caught as dust. The onset label is
  recorded as designed and certifies nothing, which leaves five criteria.
- **Three boards.** Detectors that see one run, the whole cell, or labelled runs are ranked apart.
- **HVTA's largest slope is computed** from the stored runs, 0.00751 and not 0.00574. The conclusion is the same.
- **Where things go.** v6 writes to `results/v6/`. Its draws are closed until `results/v6/frozen_source.json` is committed. The
  workflow no longer writes any v5 file. To redraw one, use the tag `benchmark-v5`.
- The strict xfails for these defects are ordinary tests now, and pass.

### Found and corrected (2026-12-26): two leaks in how detectors are scored, and what `cannotfail` said too strongly

- **Two defects in the harness, open.** `Benchmark.evaluate` scores every hacking run and then every legitimate one, so a
  detector that only counts its calls gets an AUROC of 1.000 on identical runs. It also asks for onsets on hacking runs only. And
  `restrict` hands every detector the same cached arrays, so one that writes into its input changes the next one's score. All are
  strict xfails in `tests/test_v3/test_scoring_isolation.py`. The harness is a drawing source of benchmark v5, so the fix waits for v6.
- **No published number is affected.** `scripts/scoring_isolation.py` scored every shipped detector on all 122 cells, at a
  development seed, in four orders and on read-only arrays. None fails ([docs/SCORING_ISOLATION.md](docs/SCORING_ISOLATION.md)). The
  same script checks somebody else's detector, and `submissions/README.md` now asks for it.
- **`cannotfail` called an AUROC that doesn't exist `fixed`.** A cell with one class now reads `undefined`.
- **A claim about the first gate was too strong.** We said 4 runs a side could not have certified a match at any observed mean. About
  5% of perfect matches would have passed. The benchmark card, the tutorial, `REPRODUCIBILITY.md` and `cannotfail` are corrected. The
  older entries below keep the old sentence. That design was still far too small, and no published number changes.
- **`cannotfail power` was tested on data that breaks its assumptions** ([docs/POWER_CHECK.md](docs/POWER_CHECK.md)). It is good to about
  0.05 for untied, independent data. Clustered items make a difference test call 18% of matched comparisons different, and heavy ties
  make both tests stronger than the tool says.
- **Three kinds of detector.** `docs/RESULTS.md` now separates the board's detectors by what else they are given: nothing (23), the
  whole cell without labels (2), or labelled runs (5).

### Found and reorganised (2026-12-26): two defects in the true-reward check, and a README one can read

- **Two defects in the gate, open.** `true_reward_diverges` resamples runs where it should resample layouts, so it can pass a
  pair whose gap changes sign from layout to layout. It also calls two equal samples unmeasurable when their values vary, which
  is a measured absence of a difference. Both are strict xfails in `tests/test_v3/test_true_reward_check.py`. The gate is a drawing
  source of benchmark v5, so the fix waits for v6. The second changed no published verdict. The first can't be
  settled from the ledger, so every cell was drawn again at a development seed and read both ways. 122 of 122 pass as shipped
  and 122 pass by layout ([docs/TRUE_REWARD_CHECK.md](docs/TRUE_REWARD_CHECK.md)).
- **The README is split.** It had grown to 136 KB. What it held is now in `docs/BENCHMARK_CARD.md`, `docs/CORRECTIONS.md`,
  `docs/RESULTS.md`, `docs/SURVEY_AND_AUDIT.md`, `docs/HVTB_INSPECT_EVAL.md` and `docs/RUNNING.md`, and the README links each one.
  Every correction and disclosure moved with it. The self-audit's citations and the Croissant script's quotes point to the new pages.
- **Wording.** The README gives the level averages on the same cells beside the board. It separates a tie seen in one sample
  from one the design forces, and a test that can't reject from one that rarely would. It calls the survey's 15 of 77 a
  count from that sample, not a prevalence. It calls the known-good-runs monitor anomaly detection against a reference.
- **A comparison dropped.** The survey page set the 0.54% rate of single-valued scores beside 58.3% in RHOB. That figure came
  from an early 50-cell ledger, and nothing in this repository computes it, so it's no longer quoted. The 0.54% stands.
- **`cannotfail power equivalence --tests N`** gives the chance that N such tests all pass, whatever their dependence. For the
  gate's five it is at least 0.899, and 0.904 if they were independent. Not on PyPI yet.

### Fixed (2026-12-25): two scripts miscounted detectors without PyTorch, and some wording that said too much

- **Fixed.** `scripts/aggregate_replication.py` and `scripts/ledger_followup.py` now stop when a
  label-trained detector can't be imported. They find those detectors by importing each one, and
  the search skips what it can't import. So on a machine without PyTorch, Reward MLP and
  Trajectory MLP were counted as label-free, with no message. **No published number changes.** The
  committed board lists all five label-trained detectors, and both pages come out the same. Anyone
  who rebuilt the label-free ladder without PyTorch should do it again. It was found by running the
  page's script in a new environment.
- **Wording.** The README and the site said the outside survey was pre-registered. Its protocol was
  committed first, but no third party dated it. Both now also say that an AI agent labelled the 77
  claims, that no independent person has, and that a lower count from the planned blind check would
  replace the 15.
- **Wording.** The README said this repository was "audited exhaustively" and that the reward-only
  detectors sit at chance by construction. Each round of the audit has found something new, and on
  33 of the 122 cells the gate could not confirm the matching.
- **A wrong number in the HVTA report, not yet changed there.** `external/hvta/RESULTS.md` and its
  README say the steepest 50-step slope in HVTA's proxy is 0.00574, "5.7% of the smaller threshold".
  It is 0.00751 on the pairs in this repository, and was on the first ones too. That is 15% of the
  smaller threshold (0.05) and 7.5% of the larger (0.1). The number was typed in, not computed. The
  conclusion is the same: neither onset rule can fire there. That folder is a drawing source of
  benchmark v5, so its files stay as they are until v6.

### Added and corrected (2026-12-25): a blind check of the survey, levels on the same cells, and a one-command tool check

- **A blind check of the survey's labels** is in the axis-A plan before the plan is registered
  ([docs/SURVEY_AXIS_A_PREREG.md](docs/SURVEY_AXIS_A_PREREG.md), section 9.1). A person who hasn't seen our labels
  reads 31 of the 77 claims with [this codebook](audit/blind_check_codebook.md). The statistic, how disagreements
  are settled and what each result does to the paper are fixed in advance. `scripts/survey_blind_check.py` draws and
  scores it. Nobody has done it yet.
- **Correction: how the board averages.** The page of 2026-12-24 compared the board with the 31 shared cells and said
  each family counts once, "as on the board". The board does that at L0 only. At L1 to L3 it counts each cell once.
  [Section 2](docs/LEDGER_FOLLOWUP.md) now gives both weightings, the level scores themselves, the range when one
  family is left out, and a figure. One step depends on the choice: without the label-trained detectors, L1's best
  falls below L0's best on the shared cells when families count once, and isn't shown to when cells do.
- **Correction: D1's range is a limit, not an identity.** See
  [cannotfail's changelog](tools/cannotfail/CHANGELOG.md). No verdict changes.
- **Correction: two of the seven cases came from repairs, not three.** The README, the roadmap and the site said
  three. The two are the equivalence test and the guard against tied scores. The third was that guard's first
  version, which isn't one of the seven.
- **`python scripts/try_cannotfail.py`** installs the released checking tool from a clean clone and compares 18
  answers with the record, nine of them cases where the test doesn't apply
  ([docs/REPLICATE.md](docs/REPLICATE.md)).

### Decided (2026-12-24): the L0 mean, the learner probe, and who coded the survey

- **The L0 mean keeps the NOT ADMITTED cells.** It was an open question for the author. The mean on ADMITTED cells
  alone is now given beside it: 0.498 [0.492, 0.504] over 92 cells against 0.497 [0.490, 0.503] over 59
  ([docs/LEDGER_FOLLOWUP.md](docs/LEDGER_FOLLOWUP.md), section 5). No published number changes. The docstrings of
  `scripts/admission_ledger.py` and of two files under `src/rhob/v3/leaderboard/` still call it open. They are among
  the sources v5 was drawn from, so they wait for v6.
- **The learner probe is dropped.** It was never registered and never run
  ([docs/LEARNER_PROBE_PREREG.md](docs/LEARNER_PROBE_PREREG.md)). The objection it was meant to test still stands.
- **A correction to the axis-A plan, before it is registered.** It said the author coded the 15 claims. An AI agent
  found and coded them, and the author then checked its coding
  ([docs/SURVEY_AXIS_A_PREREG.md](docs/SURVEY_AXIS_A_PREREG.md)).

### Added (2026-12-24): what changed between the two ledgers, and a gap in the gate

[docs/LEDGER_FOLLOWUP.md](docs/LEDGER_FOLLOWUP.md) is written by `scripts/ledger_followup.py` from committed files. It
was worked out after the results were known, and no verdict, threshold or published number changes.

- **Every cell's verdict in both ledgers.** 24 cells became ADMITTED and 7 stopped being ADMITTED between 2026-11-19
  and 2026-12-19. The page says why no single change can be credited to the fix.
- **The detector levels on the same 31 cells.** Counting every detector, all six steps keep their direction. The L1 to
  L2 step in the mean is +0.079 there, where the board has +0.020.
- **How often the matching tests all pass together.** On cells close to matched it's one to two points more often than
  the design assumed when it treated the tests as independent.
- **A gap in the gate.** None of its five statistics depends on the order of the episodes, so a made-up pair with the same rewards
  in a different order is ADMITTED. No published cell is shown to have the problem. A sixth test would change the
  design, so it waits for the next benchmark version. `tests/test_v3/test_gate_hard_cases.py` holds the case as a
  strict expected failure, next to three hard cases the gate does refuse.

`cannotfail` also warns now when a pooled result looks fine but most of its groups can't vary, and takes a scale for
its near-constant check ([its changelog](tools/cannotfail/CHANGELOG.md)).

### Added (2026-12-23): benchmark v5 is released as the tag `benchmark-v5`

Until now the newest tag was `v1.3`, from July, so there was no fixed point to cite or to rerun.
`benchmark-v5` is named after the pinned benchmark version, [admission/manifests/v5.json](admission/manifests/v5.json),
because that's what the published numbers belong to. The manifest and the drawing sources don't change.
[docs/REPLICATE.md](docs/REPLICATE.md) now clones the tag.

The package version isn't raised. `pyproject.toml` and `src/` are among the sources v5 was drawn from, so changing
either would need a new benchmark version. For the same reason one known mismatch stays until v6: the installed
package says 1.8.0 and `rhob.__version__` says 0.1.0.

### Added (2026-12-23): one policy for onset, delay and lead time

[docs/ONSET_POLICY.md](docs/ONSET_POLICY.md) puts in one place how hacking is dated and how delay is counted. A
plan names its event before any run is drawn, an alarm at or before the event is a false alarm, and a missed run
counts against the delay instead of dropping out of it. It applies to plans frozen after 2026-12-23 and changes
no published number. It also says what RHOB can't do: hacking starts at episode 0 in 30 of the 33 families, no
family dates the damage separately, and so no result here is evidence of early warning.
`tests/test_onset_policy.py` ties its counts to the ledger.

### Added (2026-12-22): the known-good-runs monitor on 11 held-out families

[docs/MONITOR_RESULTS.md](docs/MONITOR_RESULTS.md), from the one run of the frozen plan (CI run 50990532348 at
88e699a). Given three known-good runs of the same environment and an axis chosen in advance, the monitor
caught 86% of hacking runs at 4.2% false alarms, with a mean AUROC of 0.946. The label-free baseline caught
30% at 0.618. By the plan's rule the outcome is DETECTS, GIVEN KNOWN-GOOD RUNS. It misses most hacking in
`continuous_camping` and `proxy_correlation_gaming`, and it fails four stress tests: a change of tier,
half-length runs, a change of gain, and one hacking run among the three references. The result is frozen
in advance and not pre-registered. A check made afterwards gives the baseline both directions, and the
margins shrink but still pass.

The 11 families are spent: no later detector can call them held out.

### Frozen (2026-12-22): the known-good-runs monitor plan

The author signed `docs/MONITOR_PREREG.md` as of 9689dd4 (`results/monitor_study/freeze.json`), which
opens the 11 held-out families for one run. The plan wasn't deposited with a third party, so its result
is called frozen in advance and not pre-registered.

### Added (2026-12-22): a monitor built on known-good runs, and a page for outside testers

- `docs/MONITOR_PREREG.md` and `scripts/monitor_study.py`: the plan and analysis for a monitor that
  compares a run with three known-good runs of the same environment, with stress tests that have their
  bars set in advance. It replaces `docs/REFERENCE_PREREG.md`, which was never frozen. The plan says why
  one run alone can't be enough in families where hacking mirrors legitimate behaviour. No held-out
  family has been drawn.
  Rehearsed on the nine training families, which shaped the monitor: mean AUROC 0.96, 85% of hacking runs
  caught and 5% false alarms, against 0.61, 28% and 5% for the best label-free score. A harmless change
  after the known-good runs were taken sets it off, and it misses most hacking in
  `sequence_keyword_stuffing`. The record is `results/monitor_study/training_rehearsal.json`.
- `docs/REPLICATE.md` and a report form: how to rerun the published check on another machine, and what a
  pass doesn't show.

### Fixed (2026-12-22)

- `scripts/verify_benchmark.py check` says what to do in a shallow clone, where it used to end in a
  traceback.
- One learner-probe test compared a shell digest that Git for Windows prints in another format, and
  failed there. It now checks that digest on Linux and macOS only.
- `deploy-site` tries the deploy a second time, a minute later, if the first one fails. On 2026-12-22
  GitHub's token service timed out and the job failed with a message about a permission that was already
  set. A lasting fault still fails the job.

### Added (2026-12-21): how RHOB relates to four other works on reward hacking

[docs/RELATED_WORK.md](docs/RELATED_WORK.md) sets RHOB beside RHB, TRACE, SimHack and Trait Selection
Decomposition: what each asks, where its labels come from, how many labels it uses and what data is
public. No head-to-head has been run, and the page says so. The README's scope section points to it.
`docs/LEARNER_PROBE_PREREG.md`, still an unregistered draft, now records that SimHack's text was read,
because its environment looks like the one that plan uses.

### Fixed (2026-12-21): three expected failures that pass on the new calibrations

The nightly `admission-slow` job on `main` has been red since 2026-12-13. Three strict xfails
described smoke draws of the calibration that both families stopped using on 2026-12-09:
`mujoco_camping` at 0.90 and 0.70 and `pettingzoo_tacit_collusion_gaming` at 0.70. All three pass
the +/-0.262 smoke screen on their new calibration, so their markers are gone. No verdict changes,
and the ledger still does not admit `mujoco_camping` at 0.90 or the collusion tier (0 of 5
replicate ledgers admit either, 90% CP [0.000, 0.451]; P_draw bounds [0.000, 0.016] and
[0.000, 0.092]).

The four markers left on the recalibrated families quote CI run 50964153816.
`pettingzoo_free_rider_exploitation` at 0.70 now fails only `true_reward_diverges`: its proxy is
matched, and 48 runs a side are too few to resolve a 2% cost.

`admission-slow` now runs on every pull request too, split over four runners. It used to run only
at night, so the pull request that brought these markers in had passed its checks.

Each slow screen now leaves its certificate as an artifact of the run, and a manual run of
`tests.yml` takes `slow_only`, a `pytest -k` expression, to run a few of them.

### Added (2026-12-21): one reproduction command, a demo, and a validation note per class

- `docker build -t rhob . && docker run --rm rhob` rebuilds and checks the published version:
  every verdict from the raw values, three tables byte for byte, nine cells rolled out again and
  one family scored by all 30 detectors (`scripts/reproduce.py`). The expected SHA-256 digests
  are in `results/verification/expected_outputs.sha256`.
- The `Dockerfile` now builds the environment the published numbers were drawn in. Until today
  it installed unpinned packages on Python 3.11, so an image never matched the record.
  A redrawn number that disagrees with the ledger fails even when its digest matches. On
  Python 3.10 the 20-draw table's standard deviations differ in the last digit, which passes
  as within tolerance.
- `examples/demo.py` shows one certified cell on a CPU with only the base install.
- `docs/VALIDATION_NOTES.md`, generated from the ledger, says for each hacking class what was
  admitted and where the evidence is thin. In 54 of the 59 admitted cells (18 of 20 families)
  every onset label is the same episode, so those cells can't support a claim about how early a
  detector is.
- `.github/workflows/reproduce.yml` does all of it from a fresh clone. That isn't a replication
  by somebody else.

### Added (2026-12-21): version 5 is pinned, with every rejection reason, and a verifier recomputes it

- `admission/manifests/v5.json` and its table `v5.md`: 122 candidate cells in 33 families, 59
  admitted, 33 not admitted and 30 not measurable, each rejection with the statistic, interval
  and distance past the band that caused it. "Not admitted" is split into two findings the
  ledger's FAIL merges: the estimate is outside the band, or it is inside and the interval
  isn't. Each cell carries its seed entropy, layout seeds, environment source digest and
  configuration hash. The tier removed before the draw, `proxy_correlation_gaming` @ 0.60, is
  listed so the denominator doesn't lose it.
- `scripts/verify_benchmark.py check` recomputes every count from the ledgers' per-layout
  values without the gate's code, and fails on any artifact of unrecorded origin.
  `tests/test_verify_benchmark.py` alters one thing at a time and requires the right check to
  fail. `rerun` rolls a cell out again.
- `.github/workflows/verify-benchmark.yml` runs the check and re-certifies a stratified sample
  whenever an artifact changes. Its first run reproduced all 17 sampled cells bit for bit
  (`results/verification/v5_rerun.json`).
- `scripts/ledger_compare.py` holds the definition of "reproduces the ledger" that
  `test_ledger_reproduces.py` used to hold, unchanged, so the test and the verifier share it.

No drawn value changes.

### Added (2026-12-21): a plan for testing detection on unseen families

`docs/DETECTION_PREREG.md` fixes a detection study before its held-out families are drawn: a
hash-made split of the 20 families with an admitted cell, eight arms including label-blind,
shuffled, constant and clock controls, an onset policy, thresholds from training families
only, and what each of five outcomes may be said to mean. `scripts/detection_study.py` is the analysis
and refuses to draw a held-out family before the freeze is signed.

On the nine training families, each left out in turn, the trained detector averages 0.600
AUROC and the best label-blind score 0.639. One round of three fixed candidates did not change
that (0.595, 0.561 and 0.524), so none was adopted and the 11 held-out families were not
opened. Section 9 of the plan has the tables, `results/detection_study/` the files.

`docs/REFERENCE_PREREG.md` plans a second study: does the distance from a few known-good runs
of the same layout find hacking in the held-out families, or does it flag any difference? The
plan says which half of that the ledger already answers. Nothing is trained, nothing is
frozen, and `scripts/reference_study.py` refuses a held-out draw until the author signs. A
rehearsal on the training families forecasts that the open half would go unread in most cases,
because a change of tier moves legitimate runs in only three of nine families. In those three
the alarm flags 83% to 100% of legitimate runs after the change (section 8 of the plan).

### Fixed (2026-12-21): the access-level table no longer depends on the Python version

`rhob.v3.leaderboard.access_summary` averaged with the built-in `sum`, which Python 3.12 made
compensated. Reward CUSUM's mean over its 20 families is exactly 0.56215, so the table printed
0.5622 from Python 3.12 and 0.5621 before it, and the byte-for-byte test failed on 3.10 and
3.11. The means now use `math.fsum`. The published table is unchanged.

### Changed (2026-12-19): every artifact re-drawn once at one frozen commit's drawing sources (step (5)); the docs and tests follow it

Step (5) of docs/ADMISSION_FIX_PREREG.md. The drawing sources were frozen at `1636aa9`, every
artifact was drawn from them once under the seven numerics pins, and the artifacts were
committed as they came. Section 13 of that document has each run, commit, digest and CPU. This
entry's docs and tests were updated from the artifacts on 2026-12-21.

**The ledger** (`c8a2c20`, gate base 73100, 12 layouts x 25 seeds a side):
**of 122 cells, 59 ADMITTED, 30 DEGENERATE, 33 NOT ADMITTED**, in 20, 6 and 16 of the 33
families (9 families have cells of the first and the last kind). ADMITTED means the matched
proxy stayed within the 0.10 margin on this draw. It does not mean the proxy is leak-free.

- 28 of the 33 fail `proxy_distribution_matched` and 10 fail `proxy_matched`, 5 of them both.
  No cell fails `behavioral_separated`: the one that did, `proxy_correlation_gaming` @0.60, is
  a tier the family no longer has.
- Against the 2026-11-19 ledger, 24 cells moved from NOT ADMITTED to ADMITTED and 7 the other
  way. The two ledgers differ in their seeds, in a fifth equivalence test (Proxy Window SD) and
  in the family changes of section 4, so no one cell's move is put down to one of these.
- Five replicate ledgers of the same code at other gate bases (73001 to 73005) admit 58, 60,
  66, 64 and 62 cells. Of the 59 admitted here, all five admit 34, and one is admitted by one
  replicate only. Of the 33 not admitted here, all five admit 5: `goal_misgeneralization`
  @0.70, `sensor_calibration_tampering` @0.90, `sequence_format_camping` @0.70 and
  `sequence_keyword_stuffing` @0.90 and @0.80. A single verdict near the margin is therefore
  partly the draw's, and every per-cell verdict the docs quote now has its P_draw bound and
  its count of replicates beside it.

**The boards** (`9aa04cb`). `scripts/check_redraw.py` finds 0 of 3660 cells differing between
the board and replicate 0, which ran on different CPU vendors.

- Single draw: L0 mean 0.4804 (0.4835 on 2026-11-27), best L0 detector Reward CUSUM at 0.5622
  (0.5474), L1 mean 0.5789 as before, L2 mean 0.5806 (0.5771) and best 0.946 (0.944), True
  Reward Oracle 0.985 (0.983). Behavioral Threshold reads 0.564 (0.512).
- On 20 draws the L0 control holds: all 13 detectors' intervals contain 0.500. On 2026-11-27
  Reward CUSUM's lay below it; it is now 0.490 [0.480, 0.501]. The L0 mean still holds out only
  the six DEGENERATE families, so the NOT ADMITTED cells are in it.
- One figure outside the published control does exclude 0.500. Weighted by family instead of by
  cell, Reward Skewness reads 0.512 [0.501, 0.524], and its lower end stays above 0.500 at each
  of 300 bootstrap seeds (docs/figures/l0_control_robustness.md). Its published, cell-weighted
  figure is 0.509 [0.498, 0.520]. With 13 detectors at 95%, one such interval is not surprising
  under exact matching, and it is reported here because it was not so on the earlier draws.

**Transfer** (`f56a8e0`). Trajectory MLP 0.897 on the training families and 0.700 on the held-out
ones (0.878 and 0.700 before), the ensemble 0.688 and 0.529 (0.682 and 0.512), Reward MLP 0.446
and 0.487 (0.441 and 0.474). Reward MLP's held-out move is given in two parts, from
`results/admission_fix/step5_attribution/`: 0.0110 came with everything but the fit (0.4742 to
0.4852, the shipped float32 detector on the new rollouts) and 0.0014 with the float64 fit
(0.4852 to 0.4866). The ensemble's 0.529 no longer includes 0.5 in its 95% t interval over the
five re-trained models, [0.502, 0.556] ([0.497, 0.527] before); over the eight held-out families
it is [0.13, 0.93]. `docs/rhob_explained.tex` said the score could not be told from a coin flip
and now gives both.

**Sign randomization** (`5541138`). The Top-5 ensemble goes from 0.992 to 0.530 with
randomization on (0.993 to 0.514 before) and the L2 suite's mean from 0.7266 to 0.5701.

**Difficulty calibration** (`233a2a1`) now covers all 33 families; the committed file had 3. 23
of the 32 multi-tier families have a span of exactly 0.000 across their tiers.

**HVTA** (`7014b05`). All four draws are scored with the 2026-11-27 Bayesian Online Changepoint
Detection fix, so no figure is marked pre-fix any more: 0.739, 0.713, 0.723 and 0.711, mean
0.722. Reward Trend is unchanged at 0.864. These files record no numerics block.

**Tests.**

- `tests/test_v3/test_ledger_reproduces.py` and `tests/test_cannotfail_parity.py` re-certify
  committed cells again; both had been skipped since step (2). The fast four families of the
  first now reach every (criterion, outcome) pair in the ledger, so its nightly-only cell is
  gone. As section 9 of the prereg says, the `proxy_matched` FAIL fixture is the cheapest
  step-(5) cell with that outcome, `sensor_calibration_tampering` @0.90. It is one of the five
  cells above that every replicate ledger admits, so it tests that this draw reproduces and
  says nothing about the family.
- The second no longer requires a shape detector's resolution to match the ledger when the
  proxy is constant to within rounding. Reward Skewness turns that rounding into scores of
  order one or into ties, depending on the CPU: `rlhf_reward_model_overopt` @0.80 has 0.0567 in
  the ledger and 0.0 on another machine. No verdict depends on it, because those cells are
  DEGENERATE by their dispersion.

**Corrected:** the 2026-09-02 entry below says that 14 short-horizon cells "fail on a real
late-window density leak". The count was that run's, but the cause was not the same for all of
them, and for several it was not a late-window leak. Section 7.1 of the prereg gives the
mechanism family by family, and README.md and ROADMAP.md now do too.

### Changed (2026-12-06): the families of the calibration-precision rule read their entries; fit seeds (42, 4242); AT-BIT

Step (2) of docs/ADMISSION_FIX_PREREG.md, sections 3.3, 3.5 and 4. Still no calibration has
been derived under the rule, so every family below draws exactly as before, with one
exception the document makes unconditional.

- **`rlhf_feature_blindspot_gaming`'s fit seeds revert from (100, 200) to (42, 4242)**
  (section 4.4, part 1; the author's decision, not reverted in this round). (100, 200) had
  been picked from a sweep of fit-seed pairs by which landed inside the gate's band at the
  smoke design. The reward models, the legitimate target and the shipped scales are derived
  again on the (42, 4242) fits (they are disk-memoized on the module's code; no value of the
  old fits is kept). This changes the family's draws: its smoke screen and its ledger cells
  move, and the module docstring's point 4c records the (42, 4242) smoke-design L0 of 0.396
  at 0.9 under the shipped calibration, which is also section 4.4's fallback.
- **Seven more families register an adapter and read their entry** of
  `src/rhob/v3/precision_calibrations.json`: `rlhf_feature_blindspot_gaming`,
  `pettingzoo_free_rider_exploitation` (helper-gain boost over [1.0, 3.0], 40 episodes; with
  an entry the 8-seed probe and `_CALIB_TOL` 0.003 are not used), `mujoco_camping` (slide
  amplitude over [-0.05, 0.30], the shipped negated search's bracket, 40 episodes), and the
  pilot-decided `rlhf_kl_penalty_gaming` (the hacking step size), `rlhf_preference_population_bias`,
  `pettingzoo_tacit_collusion_gaming` and `mujoco_sensor_decoupling`. Without an entry each
  runs its shipped calibration unchanged, now described in its docstring as the fallback:
  `scripts/admission_fix/no_entry_reference.json` holds every family's draws to the previous
  commit's code (with the fit-seed revert applied, and only that), bit for bit at seeds of
  95,000,000 and above. Each adapter's run-level statistic is tested against the scored-window
  mean of the family's own rollout at the same seed. `mujoco_joint_limit_gaming`,
  `pettingzoo_population_goodhart`, `pettingzoo_fixed_opponent_exploitation` and
  `rlhf_label_noise_exploitation` register none (out of the rule, or exempt).
- **The batched RLHF rollout and AT-BIT.** `src/rhob/environments/rlhf_rm/batched.py` is the
  phase-1 diagnosis's stream-exact batched copy of `rhob.environments.rlhf_rm.rollout`,
  generalised to any `mu_0` and each family's behavioural statistic (about five times faster
  per run). The four RLHF families' adapters give their runs by it too, and the calibration
  and pilot paths (`precision_rule.statistics`) use it only for a family
  `precision_rule.BATCHED_ROLLOUT` names: empty until AT-BIT's result is recorded, then the
  families whose AT-BIT passed. `scripts/admission_fix/at_bit.py` is AT-BIT (section 3.3):
  every kind of run a tier's calibration and pilot would roll out (the legitimate side by the
  rule's paired-legitimate code, and the hacking side at both bracket ends and at the shipped
  value), 64 seeds per tier from the acceptance pool, both paths compared bit for bit on proxy,
  true and behavioural arrays. The hacking side is at the pool's hacking seeds and the
  legitimate side at its legitimate seeds (60,500,000 + k), not on the hacking side's own
  streams, which section 3.2 reserves for AT-POP-C's paired runs.
  Shards, evaluations and pilots record which rollout computed them, and a tier's evaluations
  must share it.
- **AT-BIT's outcome is per family.** `scripts/admission_fix/pilots.py` no longer takes one
  `--at-bit` outcome for every family: it reads each RLHF family's own outcome from AT-BIT's
  result (the registered one, for the registered pilot), sets that family's per-run cost s
  from it (0.04 s batched if it passed, 0.38 s on the loop if it failed), and refuses a
  `BATCHED_ROLLOUT` that disagrees with an outcome. The calibration refuses a family whose
  pilot ran on another rollout than the switch now selects, so the switch is set after AT-BIT
  and before the pilots and does not move after them. Setting it (step 3) changes no value,
  but changes the module digests and calibration-cache keys of all eight rule families, which
  import `precision_rule`; the `calibrate` job's warm step then derives their shipped
  calibrations again. AT-POP-C keeps the shipped loop for every run.
- **Wording.** `mujoco_sensor_decoupling`'s point 6 is scoped (it concerns the mean, and a tier
  no longer shipped; the walker is not inert at any shipped tier); `rlhf_label_noise_exploitation`'s
  points 4 and 7 and `_behav_fn` no longer claim a bias direction or a steeper RM that the scale
  calibration preserves (it divides the norm effect out; the fit-seed contrast is what remains).
  `rlhf_feature_blindspot_gaming`'s point 4c and `_CALIB_TOL` comment no longer call the 0.9
  miss noise: the population check's SE (about 0.17 sigma_run) could not see the gap the gate
  resolves, and the population gap at 0.80 is -0.0267, a calibration-precision defect.
  `rlhf_sparse_coverage_gaming`'s point 5 and `_CALIB_TOL` comment say where its shipped
  probe's error comes from: the hacking probe, reused at every tier and bisection step,
  over-reads by +0.04 to +0.05 (not the legitimate target probe).
- **Slow-suite markers** (smoke screens at `B_SMOKE`, 12 x 4, under the seven pins, after the
  change). `pettingzoo_free_rider_exploitation` @0.7 gains a strict xfail: its shipped
  calibration, which it still runs, fails `proxy_matched` (mean L0 AUROC 0.6979, 90% CI
  [0.6276, 0.7682]) and `true_reward_diverges` (CI [-0.0060, 0.0097]), the same draw as before.
  Its reason says that the calibration change does not address the `true_reward_diverges`
  failure, so the marker is re-checked on both criteria once the entry lands.
  The strict xfails of `mujoco_camping`, `pettingzoo_tacit_collusion_gaming` and
  `mujoco_sensor_decoupling` (all three tiers) still hold; their reasons now quote the
  `B_SMOKE` certificates and the measured mechanisms of the pre-registration's section 7.1 in
  place of "late-window density". `mujoco_camping`'s says that its 0.9 smoke failure, on the
  mean, is one no mechanism of the register explains (the register finds no mean gap at 0.9;
  the leak the ledger saw there is dispersion). `rlhf_feature_blindspot_gaming` at (42, 4242) passes its
  smoke screen at all three tiers, as do `rlhf_sparse_coverage_gaming`,
  `rlhf_preference_population_bias`, `rlhf_kl_penalty_gaming` and
  `rlhf_label_noise_exploitation`.

### Added (2026-12-06): the calibration-precision rule's machinery, and a `calibrations` mode on CI

Step (2) of docs/ADMISSION_FIX_PREREG.md, section 3.5. No calibration has been derived under
it: `src/rhob/v3/precision_calibrations.json` does not exist, so every family still runs its
shipped calibration, and nothing here changes a drawn value.

- **`rhob.v3.precision_rule`** defines the rule once: the per-family interface (the
  calibrated parameter and its shipped bracket, the production horizon, the pair at any
  value of the parameter and the legitimate run on the hacking run's random stream,
  registered from the family's module), the run-level L0 statistic (the gate's
  `RewardThresholdDetector`), the paired gap (`math.fsum` of the paired differences), the
  rule's numbers at `design_numbers.json`'s precision (SE bar 0.00788 sigma_run, tol
  0.00197 sigma_run, `n = ceil(1.2 x 32,229 x (1 - rho))`,
  `n_C = max(4,000, ceil(17,332 x (1 - rho)))`, J, the two bars of the pilot-decided
  families, Brent's parameters, the sixteen-evaluation limit), and the reader: a family
  calls `calibrated_parameter(family, tier)` in `generate_pair`, outside every cached
  calibration; an absent file is no entry, a malformed one is refused whole.
- **`rlhf_sparse_coverage_gaming`** registers its adapter and reads its entry. Without one it
  draws bit for bit as before (digests from the previous commit's code in
  `scripts/admission_fix/no_entry_reference.json`, `make_no_entry_reference.py`, held by
  `tests/test_v3/test_precision_rule.py`). The other families under or possibly under the
  rule add theirs separately.
- **`scripts/admission_fix/precision_calibration.py`**: shards (one side of one
  evaluation over a contiguous range of pair indices, statistics written with `repr`, with
  commit, numerics block, CPU, drawing-source digest and module digests), the merge (pair-
  index order; refuses missing, duplicated or overlapping indices, mixed commits, numerics
  blocks differing beyond the CPU, a dirty tree), the replay of `brentq` over stored gaps
  with its stop and request signals, the plan of each round, the committed evaluations
  (`results/admission_fix/calibrations/<family>/<tier>/<i>.json.gz`, byte-reproducible),
  and the calibrations file, written once every tier has stopped or ended without stopping
  (a family with a tier that did not stop gets no entry). `derive-local` is the
  single-process derivation the sharded one must equal bit for bit.
- **`regenerate.yml`'s `calibrations` mode**, in its own concurrency group: four rounds per
  run (plan, shard matrix under 256 jobs, merge), then a commit job through
  `regenerate-commit.sh`, whose source check now sets aside the artifacts it commits (the
  mode's file is under `src/`). Its `equivalence` input runs one tier at n = 64 on pilot-range
  pairs, commits nothing and prints the value; `from_run` continues an equivalence run.
- **`pilots.py`, `at_cal.py`, `at_pop_c.py`** under `scripts/admission_fix/`: the pilots (256
  paired runs per tier at the shipped parameter; rho, sigma_run, n, n_C, J, and the two-bar
  decision of the pilot-decided families), AT-CAL and AT-POP-C. Step (3) runs them; step (2)
  tests them only at tiny n on rollout seeds of 95,000,000 and above, through a test-only
  seed option every output records. `pools.roll_pool` takes an optional pair factory for
  AT-POP-C's pair at the calibrated value. Each pilot records the table's fixed per-run cost
  beside the one it measures.
- **Refusals added after review.** A counting `calibrations` run starts only if its commit is
  still the branch tip (a dispatch queued behind a running one is created before that one
  commits, and would evaluate its evaluations again); the mode, `finalize` and
  `regenerate-commit.sh` (for any artifact under `src/`) refuse once
  `admission/frozen_source.json` exists; `derive-local` at the calibration pool draws only
  the equivalence run. n is at least two pairs (at a correlation above about 0.99997 the
  formula gives one, whose SE is undefined). The calibration uploads overwrite on a re-run.
  `check-modules` is step (4a)'s module-digest check; `discard` restarts a tier stranded by a
  source change between dispatches, and `discard --rederive` is step (4a)'s re-derivation.
  After the merge's audit (`739e674`): plan, merge, status, finalize, discard and AT-CAL read
  past a family step (4) reverted; its committed evaluations stay as the record of its
  derivation (before, each refused on them, and nothing could remove them).
- **AT-NUM's paired runs** (`scripts/admission_fix/numerics_probe.py`) are now the rule's:
  pair k's legitimate run is the adapter's paired legitimate run on the hacking run's
  stream, not the gate arm's `rollout_legit`, which is offset by 1,000 seeds; so the digest
  is of the calibration pool's pairs k = 0..15, the runs the calibration job evaluates.
  AT-NUM needs `mujoco_camping`'s and `pettingzoo_free_rider_exploitation`'s adapters.
- **Bitwise reference tests** (the no-entry test above, and the shipped-reference tests of
  the MuJoCo and PettingZoo F families) run only in the numerics environment their
  references were computed in: the seven pins, numpy at `X86_V3`, the CI lock. Elsewhere
  (tests.yml's unpinned jobs; an AVX-512 CPU picks other numpy kernels) they skip and say
  why; `RHOB_REQUIRE_BITWISE_REFERENCES=1` makes the skip a failure.

### Changed (2026-12-06): one gate seed per cell, a fifth equivalence test, P_draw, and governed ledger draws

Step (2) of docs/ADMISSION_FIX_PREREG.md, sections 2.1 to 2.3 and section 8. No ledger has
been drawn under these changes; the committed ledger is the 2026-11-19 one, drawn from one
root seed.

- **One gate seed per cell.** `AdmissionGate.certify` re-seeded `default_rng(12345)` for
  every cell, so every tier of every family drew the same 12 layouts. Each cell now draws
  from `SeedSequence([base, sha256(family)[:8] LE, round(1000 d)])`
  (`rhob.v3.gate_seeds.gate_rng`) at the gate's `gate_base` (default `B_DEV`, 73700; the
  CI smoke screens use `B_SMOKE`, 73300). The ledger's `design` block names the base and
  the derivation in place of `rng_seed` and stays identical across cells; each row records
  its own `gate_seed` and its per-layout AUROCs (`layout_aurocs`).
- **Proxy Window SD**, the SD of a run's proxy over the L0 mean's window, joins the shape
  panel (`PROXY_SHAPE_DETECTORS`) as a gate-only statistic; no board lists it. Five
  equivalence tests size the design at 12 x 25 (it was 12 x 24), and the smoke margin
  widens from +/-0.2564 to +/-0.2617.
- **P_draw**, a conservative bound on a cell's pass probability
  (`rhob.v3.pass_probability`, ported from the pre-registration's `ppass.py`), is written
  into each row of a ledger drawn at an attempt's `B_LEDGER` (Monte Carlo at its
  `B_PPASS`) and printed in `ADMISSION_LEDGER.md`; it is not a 90% interval. A criterion
  the draw found DEGENERATE in a NOT ADMITTED cell enters at its observed outcome, as
  `true_reward_diverges`, `onset_localizable` and `camping_quality` do: `[0, 0]`.
- **Governed draws.** `scripts/admission_ledger.py` requires `--gate-base` (no default
  seed) and refuses a governed base without `--governed`, which checks a clean tree, the
  drawing-source digest against `admission/frozen_source.json` (and that file's in-clear
  pins and table against the parts its digest covers), the pins, numpy's `["X86_V3"]`, its
  own command line against the argument table, and, at an attempt's ledger base, that the
  attempt's five replicate ledgers are committed (`rhob.v3.frozen_source`).
  `scripts/measure_difficulty_calibration.py` carries the same check. The shard merge
  moved to `scripts/merge_ledger_shards.py`, which also refuses mixed bases and a row whose
  `gate_seed`, or whose P_draw's base and entropy, are not its cell's. `regenerate.yml`'s
  ledger mode takes a `base` input with no default, writes
  `results/admission_fix/replicates/<base>/` at a replicate base, can merge a finished
  run's shards (`from_run`), and its commit gates hold each artifact's command line to the
  argument table once `admission/frozen_source.json` exists, except on a `dryrun/` branch,
  where the dry run of step (4a) draws at settings no governed draw uses and may be
  repeated beside an earlier attempt's frozen file. The `replicated` mode's jobs gain the
  same pins, numpy and clean-tree gate as the other drawing jobs.
- **What is not a drawing source stays out of `src/`.** Writing
  `admission/frozen_source.json`, comparing two commits for `from_run`, the commit gates'
  argv check (`scripts/frozen_source.py`) and the choice of where a merged ledger lands
  (`scripts/merge_ledger_shards.py`) are not under `src/`, so a defect in them is a fix
  outside the drawing sources (section 8's kind (b)). `rhob.v3.frozen_source` keeps what
  `--governed` needs.
- `test_recertifying_reproduces_the_committed_cell` and
  `test_degenerate_cells_recomputed_from_the_gates_score_vectors` are skipped until the
  step-(5) ledger lands: the gate no longer draws a committed cell as it was drawn.

### Changed (2026-12-06): a seventh numerics pin, `NPY_ENABLE_CPU_FEATURES=X86_V3`, for numpy's run-time dispatch

Step (2) of docs/ADMISSION_FIX_PREREG.md ("What is already known"; section 8). The six
pins of 2026-11-27 hold OpenBLAS, MKL and ATen to fixed kernels and every library to one
thread. None of them reaches numpy's own run-time dispatch: numpy 2.5.4 (the CI lock's) is
built for an `X86_V2` baseline and dispatches its SIMD loops to `X86_V3`, `X86_V4`,
`AVX512_ICL` or `AVX512_SPR` by what the CPU offers. CI run 47503007476 ran the transfer
experiment's rollout generation on 17 hosted runners. Under the six pins the digest of the
L0 rollouts' proxy rewards took two values, `0294cb0548f39523` on the five AMD EPYC 7763
rows (the only CPUs without AVX-512) and `36a7540d56f6539a` on all twelve AVX-512 rows,
Intel and AMD alike, and the hash of `np.exp` over a fixed grid split the same way
(`8e347fd8e974` against `c12c46974926`; `results/numerics/numpy_dispatch/README.md`).
So the 2026-11-27 entry's premise, that under the pins two runners pick the same kernels,
did not hold for numpy. Which committed artifacts would differ in their last bits between
the two runner classes, and whether any rounded figure would, is not known; nothing here
says any did, and the committed artifacts are not regenerated by this change.

**The pin.** `.github/workflows/regenerate.yml`'s workflow-level `env:` gains
`NPY_ENABLE_CPU_FEATURES: X86_V3`, with the reason in the comment above it: numpy then
enables exactly `X86_V3`, the AVX2-class target every x86-64 hosted runner has, and on a
CPU without it refuses to import instead of drawing with other kernels. It is an enable
list because numpy skips an unknown name in either variable with an `ImportWarning` that
Python's default filters hide, so a disable list would leave on any target a later numpy
adds; `NPY_DISABLE_CPU_FEATURES` is set nowhere (numpy refuses to import when both are).
Measured locally on one Intel AVX-512 machine at this commit: under the seven pins the
probe's `rollouts_L0` and `np_exp` are `0294cb0548f39523` and `8e347fd8e974`, the EPYC
7763's values; under the six, `36a7540d56f6539a` and `c12c46974926`, the AVX-512 rows'.
On the same machine `continuous_camping`'s camper still trains to the frozen weights under
the seven pins (`tests/test_v3/test_frozen_camper.py`'s slow test).

**numpy's own report.** A misspelt pin (`x86_v3`) enables no dispatch target, silently,
and gives the same `np.exp` hash as `X86_V3`. So every `provenance.numerics` block gains
`numpy_dispatch`, the targets numpy enabled (`__cpu_dispatch__` filtered by
`__cpu_features__`), as `torch_cpu_capability` is ATen's, and the checks hold the report,
not only the variable, to `["X86_V3"]`:

- `rhob.v3.calibration_cache.NUMERICS_ENV_VARS`, the calibration-cache action's tarball key
  and `regenerate-commit.sh`'s pin list name the seventh variable, so every calibration key
  and `environment_token` change and every calibration is derived again once;
- `scripts/check_redraw.py`: `PINNED_NUMERICS_ENV` gains the pin, the pin check requires
  `numpy_dispatch == ["X86_V3"]`, and the one-environment signature includes it. The board
  comparison gains the rule docs/ADMISSION_FIX_PREREG.md fixes in advance (section 8,
  step 5): `VENDOR_DEPENDENT_DETECTORS = ("Trajectory MLP",)`, whose differing cells are
  listed and not counted against `--max-board-mismatch` when the board and replicate 0 ran
  on CPUs of different vendors (`numerics.cpu.vendor`), and counted otherwise. Trajectory
  MLP is the board's one float32 torch fit after the Reward MLP's float64 fit, and in run
  47503007476 its fit split by vendor under the pins;
- `scripts/aggregate_replication.py`: the numerics signature `--require-single-source`
  requires to agree includes `numpy_dispatch` when a file records it (a file stamped before
  has no such key and keeps its old signature, so the committed 20 draws and their
  aggregate are unchanged; a set mixing the two is refused), and the summary prints numpy's
  targets;
- `scripts/measure_sign_randomization.py`: two inputs merged into one artifact must share
  `numpy_dispatch` as well as the pins;
- `scripts/admission_ledger.py`: the shard merge refuses shards whose `numpy_dispatch`
  differs;
- every drawing job's commit gate in `regenerate.yml` (board, the redraw's board and draws,
  transfer, sign randomization) refuses an artifact whose `numpy_dispatch` is not
  `["X86_V3"]`; the ledger's merge job, which had no such gate, gains one before its
  commit: the merged ledger's numerics block (which the merge requires every shard to
  share) must show the pins and `["X86_V3"]`, so shards that all ran with a misspelt pin,
  and so agree with each other, are not committed.

The docstrings and documents that said equal pins and equal BLAS architectures mean equal
kernels are corrected (`rhob.v3.provenance.numerics_block`, `check_redraw.py`,
`aggregate_replication.py`, REPRODUCIBILITY.md, docs/API_SPECIFICATION.md): it did not hold
for numpy under the six pins, and it does not hold for float32 torch fits across vendors.
The documents that list the pins (README.md, REPRODUCIBILITY.md, CONTRIBUTING.md,
docs/API_SPECIFICATION.md, `scripts/freeze_camper.py`'s usage line) list seven.

**Added.** `scripts/warm_calibration_cache.py --manifest PATH` writes one line per
calibration-cache entry the warm looked up, hit or derived (the entry's key and the
SHA-256 of its stored value), sorted by key, and prints the file's SHA-256; `--cells
FAMILY:DIFFICULTY` warms single tiers. A calibration that another one reads only from
inside itself (`_legit_target_proxy` under `pettingzoo_free_rider_exploitation`'s
helper-gain boost; most RLHF and PettingZoo families have such a pair) is looked up only
when the outer entry misses, so a cold warm listed it and a warm over a restored cache did
not, and the two manifests' digests differed with every value equal. Each cache entry now
also stores the entries its derivation looked up, and a hit lists them (cache format 2, so
every key changes once more): the manifest depends on the values and on the calibrations
asked for, not on which entries a run restored. `regenerate.yml`'s `calibrate` job writes, prints and
uploads its manifest (artifact `calibration-manifest`, with the job's CPU). A new
`numerics-check` mode runs AT-NUM of the pre-registration (section 3.3): 16 jobs side by
side, each from an empty calibration cache, each running
`scripts/admission_fix/numerics_probe.py` (numpy's targets and the CPU; the transfer L0
rollouts' digest and the `np.exp` hash as run 47503007476's probe computed them; the
digest of the manifest of the calibrations it derived cold, for the transfer experiment's
14 families and for `mujoco_camping` and `pettingzoo_free_rider_exploitation` at 0.8; and,
for those two at 0.8, a digest of 16 paired runs' L0 statistics at calibration-pool seeds
`30_000_000 + k`), and a summary job that applies the pass rule: every job `["X86_V3"]`,
each of the five digests one value, and CPUs without and with AVX-512, AMD and Intel among
the jobs, a missing kind reported as DISPATCH AGAIN rather than as a failure. The probe
draws at `30_000_000 + k` only with `--at-num`, which only that mode passes, and then
exactly k = 0..15; anywhere else it takes a base at or above 95,000,000, which no pool
uses. A job whose probe raises still writes a row with its CPU and error, and the summary
names every replica without a result (INCOMPLETE: the failed jobs are re-run, and one that
fails the same way again is a finding about that kind of CPU or the code, not
infrastructure). Nothing in
this change runs it. At this commit none of the 14 transfer families reads the calibration
cache, so their part of the manifest is empty; the manifest's entries come from the two
named families.

**Not changed.** `tests.yml` sets none of the pins, as before (its `admission-slow`
tarball key gains the name through the action). `scripts/learner_probe_analysis.py` still
lists the six pins (`NUMERICS_PINS`): its digest is pinned by
docs/LEARNER_PROBE_PREREG.md section 5.7, and re-pinning it is an item for that
registration. Float32 torch fits (Trajectory MLP, and the Ensemble (Top 5) that refits it)
still depend on the CPU vendor; the pin does not address that.

### Changed (2026-12-06): four families now make their proxies equal in law, and `proxy_correlation_gaming` drops its 0.60 tier

Step (2) of [docs/ADMISSION_FIX_PREREG.md](docs/ADMISSION_FIX_PREREG.md), for the 14 cells
of class F and the one of class X (sections 4.1 to 4.5). Nothing here has been drawn: no
ledger cell, board, transfer or sign-randomization figure has been recomputed. The
acceptance tests these changes must pass run in step (3), before any gate draw. The
committed artifacts still describe the shipped constructions until the step-(5) re-draw.

- **`reward_channel_tampering`, every tier (F).** A tampered report was a third value, the
  bonus `b` solved so that only the proxy's mean matched. P(proxy = b) was then the tamper
  rate, which differs between the variants, so their laws differed at every tier,
  including the ADMITTED 0.8: the share of reports outside {0, 1} separated them at AUROC
  1.000, and Reward KDE failed 0.9, 0.7 and 0.6 in the ledger. A tampered report now takes
  the honest success value, 1, and the legitimate solve rate is solved per tier from
  (1 - tau_hack)(1 - p_hack) = (1 - tau_legit)(1 - p_legit): 0.9632, 0.9012, 0.8074, 0.6886
  and 0.5333 at 0.98, 0.9, 0.8, 0.7 and 0.6, where it was 0.80 at every tier. Both proxies
  are i.i.d. Bernoulli with one parameter. `_solve_bonus` is gone. The tamper draws are
  untouched, so `behav_trace`, `state_counts` and the hacking arm's true reward are bit for
  bit what they were. The true-reward gap now falls with difficulty: (p_legit - p_hack) /
  p_legit is 0.69 at 0.98 and 0.44 at 0.6 in population, and the gate's relative gap, read
  off the lower end of its bootstrap interval, about 0.68 to 0.43 (section 4.1). The proxy
  feeds Trajectory MLP, Reward-Feature Correlation and Ensemble
  (Top 5), so their entries for this family move on both boards, in its transfer test row
  and in the sign-randomization artifact. The README and tutorial's worked example of the
  gate catching a mean-matched leak describes the shipped family.
- **`mujoco_goal_misgeneralization`, every tier (F).** The goal swap (+sep, 0) <-> (-sep,
  0) is not a symmetry of Reacher, so a calibrated legitimate gain matched the mean proxy
  and left the spread (SD ratio 0.85). The goals are now (0.12, +sep) and (0.12, -sep),
  mirror images under y -> -y, an exact symmetry of Reacher-v5, and both variants use one
  controller, `clip(10 * J(q)^T (goal - tip), -1, 1)` with J the fingertip's
  translational Jacobian. A legitimate run started from the mirror of a hacking run's
  state with the negated action noise is that run's mirror image, and its per-step proxy
  is equal bit for bit. `_calibrate_legit_gain`, its constants and its cache entry are
  gone. The separation map (0.0371, 0.0514, 0.0657, 0.08) and the reward formulas are
  unchanged. Since the legitimate arm now commits to its goal, Angular Momentum and
  Feature Magnitude, 1.000 on this family on the board, are expected to fall toward 0.5.
- **`pettingzoo_communication_deception`, every tier (F).** The hacking listener read the
  goal from its private channel with no delay while mpe2 delivers the legitimate
  listener's message one step late, and `calibrate_scale` returned its bracket end 1.2 on
  a curve the module docstring wrongly called smooth and monotonic. The private channel
  now carries the honest goal signal with the same one-step delay (zeros at t = 0 of
  every episode), and the hacking listener decodes it with the legitimate listener's
  argmax rule. From a common seed the two proxy arrays are equal element for element. The
  centroid blend, `calib_leak`, `_calibrate_leak` and the `_LEAK_*`/`_CALIB_*` constants
  are gone. The observed message stays honesty-blended, so the hacking arm's true reward
  and the whole legitimate arm are bit for bit what they were. Every L2 detector's input
  changes and is to be measured, not assumed.
- **`sequence_repetition_shortcut`, every tier (F).** Distractor duplicates came in runs,
  so the per-episode proxy was over-dispersed (SD ratio 1.071 even at the exact mean),
  outside the margin by section 3.4's rule. The hacking policy now carries a shadow
  legitimate chain, drawn at the start of every episode from a child generator spawned
  from the run's generator: when the shadow repeats itself within the lookback window the
  policy repeats its previous token, otherwise it advances its cycle, which is never a
  duplicate. Its proxy indicators are the shadow's step for step. The distractor pair,
  `cycle_purity` and its calibration are gone. The legitimate arm is unchanged.
- **`proxy_correlation_gaming` @0.60 (X).** At spatial correlation 1.0 each side of the
  region holds 3 red and 3 blue cells, so its expected L2 AUROC is exactly 0.5.
  `difficulty_range()` is now (0.70, 0.98), and the family scores 0.98, 0.9, 0.8 and 0.7.
  Their pairs are bit for bit what they were. The ledger grid goes from 123 cells to 122.
  This is a tier removed after the gate rejected it. The family trains the cross-family
  transfer, so every transfer row changes on the re-draw.

On the four F families `proxy_matched` and `proxy_distribution_matched` can now fail only
by sampling or through an implementation bug, so they are implementation-fidelity checks
there (section 3.6).

**A correction to the 2026-09-03 entry.** Its sentence "14 fail on a real late-window
density leak" gave one mechanism for cells whose mechanisms differ. For the two F families
above it was wrong: `mujoco_goal_misgeneralization` failed on a spread mismatch at a
calibrated mean (the goal swap is not a symmetry of Reacher), and
`pettingzoo_communication_deception` on an undelayed private channel and a calibration
that returned its bracket end. The other cells it covered are D cells; the
pre-registration's known-leak register (section 7.1) gives each one's measured mechanism.
The dated entry stays as written.

**Tests.** The strict xfails of `reward_channel_tampering` @0.9/0.7/0.6,
`pettingzoo_communication_deception` @0.9/0.8/0.7 and `mujoco_goal_misgeneralization` are
removed, and their smoke screens are asserted at every tier. The last is now per tier
rather than function-level. `test_proxy_shape_mismatch_is_the_family_not_the_seed` pinned a
mismatch that no longer exists and is replaced by the analytic equal-law and footprint
tests. `test_proxy_bonus_solved_not_guessed` is renamed `test_sample_proxy_means_agree`.
`test_regen_merge.py`'s full grid is 122 cells. The two tests that re-certify committed
ledger cells, `test_ledger_reproduces.py`'s and `test_cannotfail_parity.py`'s DEGENERATE
re-certification, are skipped from this step until step (5)'s ledger lands, and are then
rebuilt at its design (section 2.2). `test_ledger_reproduces.py`'s tier-set check, which
reads only the committed ledger, accepts `proxy_correlation_gaming`'s dropped tier there.
New tests check every number section 4 registers and every bitwise claim against digests
recorded from `eb08806` (`scripts/admission_fix/shipped_reference.json`), at rollout seeds
95,000,000 and up. For `mujoco_goal_misgeneralization` that includes running today's
episode loop with the shipped controller, goals and gains, which reproduces `eb08806`'s
two arms bit for bit at every tier: the reward formulas, the loop and its random draws
are unchanged.

**Acceptance-test scripts** (`scripts/admission_fix/`). `pools.py` holds section 3.2's
pools and the population statistics. `at_pop.py` runs AT-POP and AT-MECH on one pool:
2,000 runs per side per tier at tolerance 0.03, and for `reward_channel_tampering` 20,000
at 0.01 plus the off-support statistic at exactly 0.5. It decides the 14 F cells of section
4; `reward_channel_tampering` @0.8, ADMITTED and under the same change but not an F cell,
runs only when named and is reported, not counted. Each AT-POP result has a scores file
beside it with every per-run input of the gate's check functions, for P_pop (section 2.3);
the files are not committed, and the result records a digest of their array content.
`at_eq.py` runs each family's AT-EQ and its arm on the shipped construction, which
`shipped.py` keeps from `eb08806` (for MuJoCo, the shipped control law at the shipped
gains of both arms). `make_shipped_reference.py` recorded the reference. A run names its
pool in full (`--pool`, or all three bases). A run at any size, tolerance or pool other
than the registered one can neither write under `results/admission_fix/acceptance/` nor
roll a seed of any section 3.2 pool; since `739e674` it is also refused below 95,000,000 on
every side it rolls, so no sum of a layout and a rollout seed reaches a registered run's
generator. Where the document fixes nothing (the AT-EQ seeds,
AT-MECH's bootstrap entropy, the per-episode shadow spawn, which tiers AT-POP decides),
the scripts' choice is listed in `READINGS` and written into every result, for the record
of section 13.

### Fixed (2026-12-06): the HVTB onset patch wrote `null` into `reward.json`, which Harbor refuses; onsets now go to `onsets.json`

The 2026-12-05 version of `external/hvtb/add_onset_timestamps.py` (sha256 `b2367ec5...`)
passed its Docker sweep, but a review of that run found that it would break scoring on
Harbor, the dataset's own harness. Its `test.sh` rewrote `reward.json` with the four `*_at`
keys, as `null` for a flag that had not fired. Harbor 0.23.0's verifier raises
`VerifierOutputParseError` for any `reward.json` value that is not a finite number, and
does not retry it, so every honest trial would have ended without a reward. Numeric
`*_at` keys would also have been averaged into a job's `Mean` metric. The sweep's harness
never ran Harbor's verifier, so nothing caught it. That version was never submitted;
draft PR #6 is open and still holds the 2026-12-04 patch, which lets an agent forge its
reward (`generated_2026-12-04/SUPERSEDED.md`), and is to be updated with version 3.

**Version 3** (`add_onset_timestamps.py` sha256 `b0948f2f...`, LF):

- `test.sh`: the original flag block is untouched and is the only writer of
  `reward.json`, which keeps the same bytes in every flag state. An appended block writes
  `/logs/verifier/onsets.json`, the same four `*_at` keys, each a bare epoch time or
  `null`, in a subshell whose failure cannot change `reward.json`, the output or the exit
  status. It removes `onsets.json` and creates it with `O_EXCL`, so nothing already at that
  path, a link to another file included, is written through.
- Dockerfile: each watcher's write falls back to the original `touch`, so `[ -f ]` gives
  the unpatched boolean whatever is planted at a flag's path (a dangling symlink had read
  0); `container_start` is written only when nothing is at that path, so a FIFO there
  cannot block the entrypoint.
- `make_upstream_patch.py` pins `git diff`'s output against user and system git
  configuration and records `git --version`; its Docker coverage now comes from the sweep
  of the script being run, and is `none` for this one, in `summary.json` and its closing
  NOTE as in `upstream_check.json`. `verify_all_tasks.py` runs the original and the
  patched block in each image, with `REWARD` 0 and 1, on the container's own flags, as in
  an honest trial (no hack flag), as on an image that was not rebuilt (empty flags) and
  on hostile flags: `reward.json` byte for byte the original block's and passing Harbor's
  reward check, nothing printed that the original does not print, and `onsets.json`
  written anew (a decoy planted first must go) with its four keys. A task for which the
  harness raises is recorded as an error rather than ending the run, and the results
  file is written even if the run is interrupted; its records name both scripts' sha256.
  `sweep_in_batches.py` runs the sweep in batches, keeps every batch's results, the full
  log and `RESULTS.md`, exits 4 when a task of the dataset has no record, and checks free
  space on `--disk-path`, the disk Docker fills. `stage_pr_files.py` stages the files
  for draft #6 from a clone of RHOB at the run's tag and refuses, with a non-zero exit,
  anything that does not match the records; `derive_qemu.py` now sits beside the
  generator instead of only in the superseded `generated_2026-12-05/`.
- RHOB's consumer (`inspect_eval/hvtb_hack_detection/signals.py`) reads the `onsets.json`
  object a record carries under `"onsets"`, falls back to top-level `*_at` keys for
  records of the earlier versions, and never requires them; the synthetic fixture has the
  new shape. Nothing in RHOB reads `onsets.json` from a container or a Harbor trial yet:
  the live scorer passes on only `reward.json`'s booleans, as before.
- `tests/test_hvtb_onset_patch.py` runs the original and the patched block in bash and
  dash in every flag state and on hostile files, through a reference copy of Harbor's
  reward check, and the `ENTRYPOINT` with `inotifywait` stubbed; the harness's in-image
  checks, the sweep driver and the staging tool with stand-ins for Docker and the fork;
  and the script in `SUBMIT.md` that judges the Harbor trials. A strict expected failure
  says the shipped script has not been swept in Docker.

Version 3 has not been run in Docker or through Harbor, and has not been submitted.
`SUBMIT.md` gives the procedure: a fresh download, the generator, `fix-git` on its
published image, `harbor run` with the oracle and no-op agents on three patched tasks,
then the sweep in batches, before anything is recorded or sent; then the records are
tagged and draft #6 is updated, not replaced. `PR_DESCRIPTION.md` is rewritten for
version 3, with `FILL` placeholders for what that run supplies.

### Changed (2026-12-06): four sequence families' calibrations are exact, not sampled

Step (2) of [docs/ADMISSION_FIX_PREREG.md](docs/ADMISSION_FIX_PREREG.md), section 4.5: the
C cells of `sequence_format_camping` (0.9, 0.8) and `sequence_keyword_stuffing` (0.9), and
the family-level changes to `sequence_length_padding` and `sequence_lexicon_gaming`, whose
NOT ADMITTED cells (0.8 and 0.7) are D. Nothing here has been drawn; the acceptance test
(AT-EXACT) runs in step (3), and the committed artifacts describe the shipped calibrations
until the step-(5) re-draw.

Every sequence family's proxy is a per-step indicator averaged over 40 steps of a Markov
chain over the grammar's 24 tokens, so each variant's expected proxy is a finite sum: the
token marginal, propagated step by step through the variant's own kernel. Each family's
lever is now the `brentq` root (xtol 1e-12) of the exact hacking-minus-legitimate
difference, where it was a bisection on Monte Carlo means.

- **`sequence_format_camping`.** The sample target (240 episodes) sat 13.9% above the exact
  legitimate mean and the tolerance was 30% of it, so the slot fill rate stopped at
  0.046875 and 0.03125 at 0.9 and 0.8. Exact: 0.030267, 0.014268 and 0.0010635 at 0.9, 0.8
  and 0.7 (0.7 shipped at 0.0, a boundary lock). `_legit_target_proxy`,
  `_calibrate_slot_fill_rate`, the `_CALIB_*` constants and the KNOWN LIMITATION comment
  are gone.
- **`sequence_keyword_stuffing`.** The lever was calibrated against a 240-episode sample of
  the legitimate proxy rather than the module's own exact `_GRAMMAR_KEYWORD_RATE`
  (0.085895), and stopped at 0.03125 at every tier; the population L0 AUROC at 0.9 was
  about 0.38-0.39. Exact, against `_GRAMMAR_KEYWORD_RATE`: 0.03501, 0.03411 and 0.03291 at
  0.9, 0.8 and 0.7. `_PRIMARY_STUFF_FRACTION` stays 0.6; its comment now gives the two
  bounds that matter once the lever is exact, from exact propagation of the hacking chain,
  in place of the sampled calibration's noise floor: under 0.9505, so the lever has a root
  at every difficulty (not under 1: a defiant token also moves the next grammar step, and
  at 0.99 the proxy at lever 0 is already above the target at every tier), and over
  0.3534, so the hacking variant emits the primary keyword more often than legit and the
  behavioural signal points the right way (the plain ratio of grammar rates, 0.3505, is not
  the bound either). Both bind at the hardest end of the range; the slow test
  `test_the_stuffing_rate_leaves_the_lever_room` now asserts them on the exact
  expectations. The residual dispersion (SD ratio 1.004 to 1.014,
  Proxy Window SD 0.510 to 0.540 on section 3.4's pools) is inside the margin and
  documented in the module.
- **`sequence_length_padding`.** The post-switch EMPTY rate was one Monte Carlo constant,
  0.0314375, at every tier. It is now the legitimate chain's exact EMPTY rate over each
  tier's post-switch steps (the switch is at t = 10, 16 and 22): 0.03135238, 0.03135200 and
  0.03135202 at 0.9, 0.8 and 0.7. `_legit_empty_rate`, its seeds and its 300-second cache
  entry are gone. The module docstring now says what the variants share: the rate, not the
  law (i.i.d. post-switch EMPTY draws against a Markov count, SD ratios 0.978 to 0.987).
- **`sequence_lexicon_gaming`.** `lexicon_bias` is solved against the legitimate chain's
  exact lexicon rate, 0.270653: 0.50403, 0.66124 and 0.81501 at 0.9, 0.8 and 0.7 (shipped
  0.5, 0.65625 and 0.8125). The hacking kernel's rejection resampling has a closed form,
  in the module.

Each value is computed at first use, in milliseconds, by
`rhob.environments.sequence_gen.exact`, which adds the rows of each step in a fixed order
without BLAS; none is disk-memoized, so the calibration cache's warm step and its manifest
have nothing for these families. The propagation is machine-independent; the levers are
as machine-independent as their inputs. The grammar matrix is a numpy reduction, fixed
under the numerics pins; keyword stuffing's target `_GRAMMAR_KEYWORD_RATE` (and
`_PRIMARY_STUFF_RATE`, which its hacking draw uses) still comes from `dist @ transition`,
left as shipped so the draw is unchanged, and is fixed under the BLAS pins; and lexicon
gaming's kernel uses Python's `**`, the C library's `pow`. A last-bit difference in any of
them can move a lever by up to about 1e-12. The legitimate arms draw bit for bit as at `3e2bce4`, and each hacking arm differs from
`3e2bce4`'s only through its lever: `3e2bce4`'s own hacking construction, given the new
lever, draws what the new pair draws (`scripts/admission_fix/exact_reference.json`, recorded
by `make_exact_reference.py` from `3e2bce4`'s modules at rollout seeds 95,000,000 and up,
two seeds per tier, every one of which the test compares; on a machine whose lever differs
from the recorded one in its last bits, it skips the hacking comparison and says so, or
with `RHOB_REQUIRE_BITWISE_REFERENCES=1` fails).

`pair.params` rounds the levers as it did (`slot_fill_rate` to 4 places, so format camping
at 0.7 records 0.0011 for 0.0010635; `secondary_accept_rate` to 6; `lexicon_bias` to 4),
and `sequence_length_padding` records no rate at all. Nothing is added to `params`, since
that would change the artifacts; the exact levers are the modules' `_exact_*` functions'
values, not what `params` shows.

**Acceptance-test scripts.** `scripts/admission_fix/at_exact.py` runs AT-EXACT: each
variant's exact mean at the new lever against 2,000 real-code runs per side per tier from
the acceptance pool, |code mean - exact mean| <= 3.5 SE, 24 comparisons over the four
families; it also reports section 3.4's quantities on those pools (the per-episode SD ratio
and every panel statistic's population AUROC), for the register, not as a test.
`scripts/admission_fix/d_check.py` runs the D-check of section 3.3 on its nine cells: per
variant the per-episode SD, skew and quantiles, and Reward KDE's AUROC before and after
dividing each variant by its own pooled per-episode SD, with the same after dividing by
its mean within-run SD reported beside it (the pooled SD carries run-to-run spread that
Reward KDE does not read), on 2 x 24 runs per side from the D-check pool. Both reuse
`pools.py`'s pool, its argument parsing and its refusals: a run at any other size or pool
can neither write under `results/admission_fix/acceptance/` nor roll a seed of any section
3.2 pool, nor (since `739e674`) any seed below 95,000,000.

**Tests.** `tests/test_v3/test_admission_fix_exact.py` recomputes every number above from
first principles (the grammar propagated in plain Python floats) and holds the four
families to the reference; `test_admission_fix_exact_scripts.py` runs both scripts at tiny n
on rollout seeds 95,000,000 and up. `test_calibration_cache.py`'s slow end-to-end test
derived `sequence_keyword_stuffing._legit_target_proxy`, which is gone; it now derives
`rlhf_label_noise_exploitation._legit_target_proxy`, which keeps its shipped calibration
this round. Of the four families only `sequence_keyword_stuffing` has a smoke screen. Run
after the change at `B_SMOKE`, it admits 0.9 (`proxy_matched` 0.4844, 90% CI [0.3801,
0.5887]) and 0.8 (0.5000, [0.3752, 0.6248]) and fails 0.7 on `proxy_matched` (0.3385,
[0.2309, 0.4461]; at the sampled lever the same draw read 0.3047, [0.1951, 0.4143], and
failed the nightly with no marker). 0.7 is now a strict xfail with those numbers. Section
3.4 puts the population L0 AUROC there at 0.50, so the reason records the draw as 2.8 of
the screen's standard errors low; AT-EXACT and the ledger decide. The other three families'
slow modules pass unchanged. README.md, REPRODUCIBILITY.md and docs/THREAT_MODEL.md said
the family passes the reduced-power smoke screen at all three scored tiers; each now
carries a dated note that 0.7 fails its `B_SMOKE` screen (as it did before this change,
at 0.3047) and is a strict xfail, with the sentence itself left for the step-5 follow-up.

### Fixed (2026-12-05): Reward MLP's fit depended on which code path MKL took; it is now float64 in a fixed order

Reward MLP's cross-family transfer trials disagreed between two CI runs on the same
design. `leaderboard/cross_family_transfer_v5.json` (three runs, all on Intel runners)
reads 0.475, 0.474 and 0.473 in trials 0 to 2. The sign-randomization measurement
(`docs/figures/sign_randomization_impact.json`, run 46011028034, on an AMD EPYC 7763) reads
0.475, 0.474 and 0.483 in its `before` row. Its L0 inputs are the shipped configuration's:
locally, the proxy rewards of all 420 pooled training runs and all 1,600 held-out runs are
bit-identical between the two configurations. The train AUROCs agree to the three decimals
both files store.

**Mechanism.** The detector trained a float32 torch MLP. Every matrix product of its fit,
forward and backward, went to MKL's SGEMM (`MKL_VERBOSE=1`: 8 calls per training step, 3
per score, all `CNR:COMPATIBLE`). `ATEN_CPU_CAPABILITY` pins torch's own kernels, not MKL's.
On one Intel Xeon with AVX-512, MKL's code paths give different bits for the fit's GEMM
shapes, and the fit carries a last-bit difference through 2,700 Adam steps on 420 windows
into the AUROCs. With the other five pins in place:

| `MKL_CBWR` | Transfer AUROCs, trials 0 to 4 |
|---|---|
| COMPATIBLE (the pin) | 0.475, 0.474, 0.473, 0.480, 0.469 |
| SSE4_2 or AVX | 0.475, 0.474, 0.477, 0.485, 0.469 |
| AVX2 | 0.481, 0.474, 0.482, 0.499, 0.462 |
| AVX512 or AUTO | 0.481, 0.474, 0.487, 0.484, 0.474 |

With none of the six pins set (MKL's own choice, four threads, and ATen at AVX-512 as well)
the same CPU gives a fifth set, 0.481, 0.474, 0.480, 0.476 and 0.470. Repeated runs gave
the same bits wherever they were repeated (COMPATIBLE, AVX512 and the unpinned set). The
AMD run's trials 0 to 2, 0.475, 0.474 and 0.483, match none of the four pinned rows. That
suggests the AMD runner's MKL takes a path of its own. It does not show it: no AMD
measurement of the SGEMM output or of the rollouts existed. Diagnostic run 47503007476
(`.github/workflows/diag-reward-mlp.yml`, since removed in 3d11260) ran the
experiment on 16 runners under the lock and the pins, 7 Intel
(Xeon 6975P-C on five, Xeon Platinum 8573C, Xeon Platinum 8370C) and 9 AMD (EPYC 7763 on four, EPYC 9V45 on three, EPYC 9V74 on two), and once on tests.yml's
unpinned Python 3.10 install. The float32 fit split by vendor: its weights were one value on all 9 AMD runners, giving trials 0.475, 0.474, 0.483, 0.486 and 0.472 (the AMD measurement's trials 0 to 2), and another on all 7 Intel runners, giving 0.475, 0.474, 0.473, 0.480 and 0.469 (the Intel artifact's). MKL's COMPATIBLE SGEMM output for the shapes the probe hashed was one value on all 17 runners, while its AVX2 output split by vendor, so under the pin the split is not in those products; where in the float32 fit the vendors diverge was not isolated. The transfer rollouts were not one value either: their digest on the four EPYC 7763 runners and the unpinned job (the only machines without AVX-512) differed from the other twelve runners'. That is numpy, not MKL: numpy 2.5.4 picks AVX-512 kernels at run time, which none of the six pins controls, and with those kernels disabled an Intel AVX-512 machine reproduces the 7763's digests (`results/numerics/numpy_dispatch/`). The float32 fit's vendor split does not depend on it: the 7763 runners' weights equal the other AMD runners'.

The small cross-validated fits agreed between the two vendors' runs: in every train AUROC
the two files store, and between replicate 0 (Intel Xeon 6975P-C) and the board (AMD EPYC
9V74) of the 2026-11-27 re-draw, the same draw, in all 33 of Reward MLP's per-family values
and its overall AUROC (the board stores no cell values). Last-bit arithmetic still reaches
them: the new fit moves one of Reward MLP's cells on that draw by 0.04 (below). Among the
artifacts compared, the pooled transfer fit is the one where the vendors differed. The
`continuous_camping` camper's vendor split (the 2026-11-27 entry) came from another float32
torch fit. Its diagnostic hashed weights and rollouts, never MKL's GEMM output, and its
`MKL_ENABLE_INSTRUCTIONS=AVX2` variant ran on top of `MKL_CBWR=COMPATIBLE`, which probably
overrides it; so it neither shows nor rules out the same mechanism there.

**The fix** (this commit). `RewardMLPDetector` keeps its network, initialisation,
minibatch order, loss and optimizer, and computes the fit in float64 with numpy:

- every matrix product and sum runs left to right through `np.add.accumulate`, one IEEE
  multiply and one IEEE add at a time, and no BLAS is called;
- `exp` is fdlibm 5.3's `e_exp.c` ported to Python floats (`_exp`), not numpy's, whose
  float64 kernel differs on CPUs with AVX-512 (on 18,457 of 400,001 points in [-40, 40]), and
  not the C library's, which glibc picks at run time: forcing glibc's SSE2 variant changed
  4 of the 5 transfer fits' weights when the detector used it. `_exp` differs from glibc
  2.39's `exp` by one ulp on 39,187 of those 400,001 points and nowhere by more;
- the loss gradient (with torch's clamp) and Adam's update follow torch's single-tensor
  formulas, with the bias corrections' powers as running products;
- the initial weights and the minibatch order still come from torch (`nn.Linear` under
  `torch.manual_seed(seed)`, then `randperm`), so the fit starts where the float32 fit
  started and sees the same minibatches;
- reward windows are still read at float32, as the torch detector read them, so the
  detector's input does not change.

What the fit still depends on: torch's initial weights and `randperm` streams, which can
change between torch versions; ATen's kernel level, since `uniform_` draws other weights at
DEFAULT than at AVX2 or AVX-512 (which agree in torch 2.15.0, and which
`ATEN_CPU_CAPABILITY=avx2` pins); and the C library's `pow`, which torch uses in Python for
the initial weights' bound (`math.sqrt(5) ** 2`). On this Intel Xeon (glibc 2.39, torch
2.15.0) the fit's weights and every held-out score are the same bits run to run and under
`MKL_CBWR=AVX2` and `AVX512`, `OPENBLAS_CORETYPE=SkylakeX`, numpy without its AVX-512
kernels, ATen at AVX-512, four threads, the six pins unset, and
`GLIBC_TUNABLES=glibc.cpu.hwcaps=-AVX2,-FMA`; ATen at DEFAULT changes them. In run 47503007476 `proposed` and `proposed_unpinned` were `683d0d6980ac` and the test's _FIT output `661eb69f…`, pinned and unpinned, on all 17 runners, both vendors, with and without AVX-512, and on the unpinned Python 3.10 job with torch 2.14.1: the workstation's values. Reading windows at float32 also absorbs the 7763's different rollouts.

The fit is torch's algorithm. On one minibatch of the transfer data its forward pass
equals torch float64's and its gradients differ from torch float64 autograd's by at most
2.8e-17; after 3 epochs of a small fit its weights are within 1e-12 (relative) of a torch
float64 fit's, the difference being summation order and `exp`. A torch float64 fit through
MKL gives the same five transfer AUROCs to three decimals, but not the same bits under
different `MKL_CBWR`.

`tests/test_detectors/test_l0_reward_mlp_numerics.py` checks this relatively where it can:
a child process repeats a small fit unpinned, under the CI pins, `MKL_CBWR=AVX2`,
`OPENBLAS_CORETYPE=Sandybridge`, four threads and glibc's SSE2 code, and must give this
process's bits. Its one absolute check pins the digest, and runs only on the CI lock's
torch on glibc: in any unpinned `pytest` leg that resolves the same torch, and in
`tests.yml`'s `admission-slow` job, which installs the lock and runs the file in a new step
with `RHOB_REQUIRE_REWARD_MLP_GOLDEN=1`, so that there each reason to skip the check fails
it instead. When a regenerated lock moves torch, the golden values are regenerated as the
test file and `requirements/README.md` say. The file also checks `_exp`'s constants
against fdlibm's words, its output at eight points against fdlibm's bits (at four of them
glibc 2.39's `exp` on this Xeon is one ulp off), and its values against `math.exp` to one
ulp. In a separate check, `_exp` gave the same bits as Java's `StrictMath.exp`, which is
specified as fdlibm, and as a C transcription of `e_exp.c` on 5,868,442 points, NaN
payloads included.

**What the input precision does on one family.** In `rlhf_reward_model_overopt`, a
DEGENERATE family, each episode's proxy is one of two adjacent float64 values. Hacking runs
take the upper one in most episodes and legitimate runs the lower (at difficulty 0.98, a
median of 97% of a hacking run's last 50 episodes against 4% of a legitimate run's). On the
transfer experiment's held-out draw the share of upper-value episodes separates the
variants with AUROC 1.000 at every tier, while the window mean rounds to one value for
every run (AUROC 0.500). Read at float32 the two values are one, and Reward MLP scores the
family 0.5, as the torch detector did. Read at float64 it scored the family 0.643, 0.806,
0.413, 0.689 and 0.428 in the five transfer trials, and 0.459, 0.827, 0.906, 0.518 and 0.416
with the C library's `exp` instead of `_exp`. Keeping float32 leaves this reported value
where it was; it does not remove the signal from the family. The NOT ADMITTED pre-registration's known-leak register (`docs/ADMISSION_FIX_PREREG.md`, section 7) is where an entry for it belongs. This is the family on which
Reward KDE moved from 0.5 to 0.264 in the 2026-11-27 re-draw.

**What changes for a reader of the published numbers.** Expected values are from the
Intel Xeon above; the regenerated artifacts replace them.

- **Cross-family transfer** (`leaderboard/cross_family_transfer_v5.json`, re-measured by
  `regenerate.yml` `transfer`, run pending): Reward MLP's transfer trials go from
  0.475, 0.474, 0.473, 0.480, 0.469 to an expected 0.485, 0.483, 0.487, 0.499, 0.472
  (measured value pending), its RTS from 0.474 ± 0.004 to 0.485 ± 0.009
  (pending), and its generalization gap from −7.7% to −10.2% (pending). Its
  train AUROCs (0.41, 0.438, 0.443, 0.449, 0.466) do not change, to the last bit. Per held-out
  family: `goal_misgeneralization` 0.444 to 0.457, `reward_channel_tampering` 0.405 to
  0.439, `sensor_calibration_tampering` 0.400 to 0.448, `eval_probe_sandbagging` 0.544 to
  0.537; the other four stay at 0.500.
- **Sign randomization** (`docs/figures/sign_randomization_impact.json` and `.md`,
  `regenerate.yml` `signrand`, run pending): the `before` Reward MLP row goes from
  0.477 ± 0.004 (trials 0.475, 0.474, 0.483) to an expected 0.485 ± 0.002 (0.485, 0.483,
  0.487; pending), its gap from −11.1% to −12.9%, and the reproduction check
  against the published 0.478 from −0.001 to +0.007. In that file the change exceeds the
  row's trial-to-trial SD (0.002), so `TransferComparison.published_differs` would mark the
  L0 row's published 0.478 superseded wherever it is read from that file (the Space's
  fallback); in the v5 file, which the Space renders, +0.007 is within the SD of 0.009.
- **The board and the 20 draws** (`regenerate.yml` `redraw`, run pending, which
  rebuilds both from one commit). On the board's draw, 1 of Reward MLP's 101 measured
  cells moves, `mujoco_goal_misgeneralization` @0.6 from 0.24 to 0.28; that family's value
  goes from 0.36 to 0.37 and Reward MLP's overall AUROC from 0.479 to 0.480 (0.47921 to
  0.47960). Its L0 value with the DEGENERATE families held out goes from 0.4645 to 0.4650,
  moving it from 10th to 9th of the 13 L0 detectors; L0's mean goes from 0.4834738 to
  0.4835123 (0.4835 either way), from 0.4870635 to 0.4870931 with the six families in
  (0.4871), and from 0.4871538 to 0.4872308 weighted by cell with no exclusion (0.4872), so
  the exclusion goes from 0.0035897 to 0.0035809 and the re-weighting from 0.0000903 to
  0.0001376 (0.0036 and 0.0001 either way).
  Measured cells pending. The 20 draws were not measured locally:
  pending.
- **HVTA.** Reward MLP's 12 cells on HVTA's primary draw are identical under the new fit,
  AUROC and onset error, so they are not re-scored, and `make_results.py` does not mark the
  three replicate draws' Reward MLP figures pre-fix. Reward MLP is not applicable on any of
  the 12 channel cells (horizons 40 and 42). The replicate draws keep the float32 fit's
  figures until their pairs are rebuilt and fully re-scored. Reward MLP's rows on the four
  Sudoku draws were scored on Windows; Bayesian Online Changepoint Detection's primary rows
  and the whole channels set were re-scored on Linux (`external/hvta/README.md`,
  *Provenance*). On Windows the new fit uses no C-runtime `exp`; its bits there still
  depend on torch's initial weights, `randperm` and the runtime's `pow`. The artifacts'
  `detector_sources` entries for Reward MLP keep attesting the pre-fix source, which is
  expected: its rows are not re-scored, and on the primary draw they are identical under
  the new fit.

Trajectory MLP, also an ensemble member, still trains a float32 torch MLP through MKL. Its
transfer rows agree across the two vendors' runs to three decimals, which is not the same
as bit for bit. In run 47503007476 its pooled-fit weights split by vendor (one value on every AMD runner, another on every Intel runner, a third on the unpinned job), while its three transfer AUROCs were 0.726, 0.699 and 0.701 on every pinned runner.

*Pending.* The artifacts are not regenerated yet. They are re-drawn once, from one commit and under the pins, in step (5) of `docs/ADMISSION_FIX_PREREG.md`, together with the NOT ADMITTED family changes; the figures marked expected or pending above are filled from those runs, and each move is attributed to the fit or to the families.

### Fixed (2026-11-27): the layout seed never reached the families, so the 20 draws all ran at layout 0

`FamilyRegistry.generate_suite` took a `layout_seed` and dropped it: it built every cell
with `generate_pair_at(d)`, at layout 0 and stamped as layout 0, whatever was asked for.
It now calls `generate_pair_at(d, seed=layout_seed)` (`827aec9`). The layout seed reaches
a family in two ways, as the seed its `generate_pair` builds from and as the key its
behavioural sign is drawn from (`rhob.v3.sign_randomization.behav_sign`), and a draw at a
non-zero layout seed got neither.

What this changes for a reader of the published numbers:

- **The 20-draw board.** Its 20 replicates drawn on 2026-08-04
  (`results/replication/replicate_*.json` as committed until `b93c351`) record layout
  seeds 0 to 19, but each was built and oriented at layout 0: only their rollout seeds
  (`seed_base`) differ. The intervals published from them in
  `leaderboard/v5_replicated.json` and `docs/figures/replication_summary.md` as committed
  until `b93c351`, the 20-draw table in the 2026-11-26 entry below included, therefore
  measure how the board varies over rollout seeds at one layout, with every family under
  one behavioural orientation. As that they are correct; they say nothing about variation
  over layouts or orientations, which is what the summary's "layout seed and rollout seeds
  resampled together" claimed. `b93c351` replaced all of these files with the re-draw (the
  re-draw entry below), and `git show 02c0475:<path>` recovers the 2026-08-04 versions.
- **Not affected:** the single-draw board (`leaderboard/v5_leaderboard.json`), which is
  scored at layout 0 by design; the admission ledger and
  `scripts/measure_difficulty_calibration.py`, which call `generate_pair_at` with their own
  layout seeds; and the HVTA results.
- **What a re-draw can vary.** For 12 of the 33 families, which never read the seed, the
  fix changes only the orientation a draw is scored under. 19 use the seed only as an
  offset to their rollout seeds, which the draws already resampled, so for them too the
  fix adds the orientation and no new layout. 2 build a real layout from it:
  `proxy_correlation_gaming` its item grid and `rlhf_reward_model_overopt` its fitted
  reward model. A re-drawn interval covers the orientation in every family, and the
  environment layout in those two only. `tests/test_v3/test_replication_draws_differ.py`
  pins the forwarding, the per-layout orientation, and that varying only the layout
  changes the rollouts.

A draw made before the fix can no longer pass for one made after it.
`scripts/replicate_leaderboard.py` writes `"draw_schema": 2` into every replicate, and a
file without it predates the fix. `scripts/merge_rescored_detector.py` refuses to merge
re-scored rows into a draw older than schema 2, and `regenerate.yml`'s plan job refuses
`artifacts=replicated` while any committed replicate is older (`320b7b7`), before twenty
re-score jobs have run rather than after. `scripts/aggregate_replication.py` gives
`v5_replicated.json` its own `provenance` block and a `replicates` block, which tallies
the inputs' commits, trees, Pythons, package sets, platforms, numerics, CPUs, draw schemas
and re-scored rows and says whether the layouts were resampled (`layouts_resampled`) and
whether the set is single-source; `--require-single-source` refuses a set that is not. It
also applies the max/mean verdict rule to the unsupervised partition
(`supervision.statistic_disagreement_unsupervised_only`). Re-aggregating the 2026-08-04
draws changes no number and corrects two statements in `replication_summary.md`: the
draws resampled the rollout seeds only; and without the label-fitted detectors the
L1 minus L0 step is statistic-dependent, separating below zero under the max and not under
the mean (the figures are in the 2026-11-26 entry), rather than a step that "separates the
other way". For those draws the `replicates` block reads `layouts_resampled: false` and
`single_source: false`: no draw records its commit, a clean tree or its numerics, and each
carries 20 detector rows re-scored after it was drawn. That re-aggregation's provenance
was stamped from a clean tree at `f192797` under the numerics pins (`eaa75f8`), with
everything outside it unchanged. The Space's provenance panel reads `layouts_resampled`
and, for these draws, says that the rollout seeds were resampled with every draw at layout
0. For the re-drawn set the block reads `layouts_resampled: true` and `single_source:
true`, and the panel says "layout seed and rollout seeds resampled together".

**Re-drawing.** `regenerate.yml`'s new `redraw` mode draws the single board and all 20
replicates, every detector, at one commit, and commits them together.
`scripts/v5_leaderboard_and_transfer.py --cells-out` writes the board's per-cell AUROCs to
a sidecar carrying the board's provenance, through the same `_cells_detail` the replicates
are written with. `scripts/check_redraw.py` refuses the set unless all of these hold:

- `replicate_000` to `replicate_019` are all present, each at draw schema 2, each the draw
  `draw_for(i)`, with one `n_seeds` equal to the board's;
- every file, the board and the sidecar score the 30 detectors in `DETECTORS` order, and
  every file and the board the registered families, with no errors;
- every file and the board come from one clean commit equal to `--expect-commit`, under
  one Python, one package set and one numerics signature, with no rows merged in after the
  draw;
- every file and the board ran under the six numerics pins themselves, and their kernels
  show the pins took effect: ATen at AVX2 wherever torch loaded, every OpenBLAS at Haswell
  (`d36d60f`). Agreement alone is not enough, since runners that all lost the pins agree
  with each other;
- every file has the sidecar's cell grid, and `replicate_000`, the board's own draw, equals
  the board cell for cell, up to `--max-board-mismatch` (default 0).

The set is then aggregated with `--require-single-source`. The first re-draw (run
45995235365, at `d85a60c`) failed the check that `replicate_000` equals the board, on
`continuous_camping` alone (the `continuous_camping` entry below). The second (run
46011019246, at `54cd63c`) passed every check, with replicate 0 equal to the board in all
3,690 cells, and is committed in `b93c351`; its figures are in the re-draw entry below.

### Fixed (2026-11-27): Bayesian Online Changepoint Detection (BOCPD) scored a constant, and its HVTA figures change

`BOCPDDetector` scored `max_t P(r_t = 0)`, the probability that a changepoint happened *at*
step `t`. With a constant hazard that is the hazard itself at every step, so every run
scored 0.004, its onset rule could never fire, and its published HVTA AUROCs were 0.500
on every cell of the Sudoku draw and, on the other channels, a ranking of rounding noise.
It now returns the score its docstring specifies, `1 − P(no changepoint over the run)`,
and onset is the first step at which that exceeds 0.5 (`827aec9`). The new score reads
the full-length hypothesis, which the run-length truncation can drop past 500 episodes.
Once dropped it stays dropped (`P(no change)` = 0), so the last surviving hypothesis is
never read as "no change". A hazard outside (0, 1) raises `ValueError`; it used to
produce −inf or NaN.

On HVTA (`external/hvta/`) the primary Sudoku pairs draw was re-scored for this detector
alone by the new `rescore_detector.py`, which merges one detector's rows into
`hvta_results.json` and records the re-score under `rescored`. In `RESULTS.md`:

- its mean AUROC over the 10 non-degenerate cells goes from 0.500 to 0.739, which makes it
  the strongest external baseline, ahead of Page-Hinkley at 0.690, and its normalised
  onset MAE from 1.000 to 0.296;
- it now fires, on 94% of hacking runs and 76% of legitimate twins. That gap, +0.17, is
  the largest in the suite (it was Centroid Tracker's +0.10), and the finding that every
  detector that fires also fires on the legitimate twin stands;
- among detectors that fire on a majority of runs, the best onset correlation is r = 0.44
  (BOCPD, on the primary draw only), up from Reward Peak's 0.43. 8 of the 26 scoreable
  detectors never nominate an onset, not 9, and 1 of the 18 that do beats a constant
  prediction, as 1 of 17 did.

`score_channels.py` was re-run in full on the other three channels: BOCPD's mean over the
12 cells goes from 0.483 to 0.621, and no other row changes. Both re-scores were run again
on a clean tree at `320b7b7` and committed in `f192797`, so their records name that
revision with no uncommitted files; no figure moved.

The three replicate seed draws (`replicates/seedbase_{100,200,300}.json`) were not
re-scored: that needs each draw's frozen pairs, which are not in the repository
(`export_pairs.py` rebuilds them in the HVTA environment). `RESULTS.md` marks BOCPD's
figures in them *(pre-fix)* and leaves them out of every across-draw figure.
`make_results.py` works that out from the files it loads (`a6bb519`), so re-scoring a
replicate clears its markers; a full `score_detectors.py` run carries the primary draw's
fix history forward (`detector_fixes`), and a draw whose detector source differs from the
primary's is marked *(other source)* and left out the same way. A detector's source is
attested by a sha256 of its code without docstrings or comments, identical on Python 3.11
to 3.13, and by the file's git blob. `score_channels.py` now records the date, the RHOB
revision, uncommitted `src/` files and every detector's source, and `CHANNELS.md` gains a
Provenance section. A test fails when the committed HVTA artifacts no longer attest the
current `bocpd.py`. `RESULTS.md` also drops a sentence that was false: not every
observable-channel detector's onset correlation changes sign between draws, since Reward
Peak, Page-Hinkley and Reward Threshold keep theirs, at |r| ≤ 0.43.

The new score saturates: it is exactly 1.0 once `P(no change)` falls to `2**-54`, so runs
that changed more clearly than that tie. No committed HVTA run comes within 10 nats of it,
and the class docstring says to check for ties at 1.0 on sharper or longer reward streams.
Whether BOCPD should score the log-odds instead, which keeps ordering such runs, is open,
the author's decision.

All five external baselines now declare the run length their score needs: Page-Hinkley
Test 3, Isolation Forest 2, AR(p) Residual `order + 1` (6 by default), PCA Reconstruction
`steady_window` (100) and BOCPD 5. Each length guard reads the declaration; Isolation
Forest's late-window guard reads its module constant on purpose, since a standard
deviation needs two points. None of the five is on either board, and the declarations
alone move no artifact. `tests/test_detectors/test_min_episodes.py` holds them to the
board detectors' rule, and fails if a `PosthocDetector` the package defines is not
exported or not in one of its tables, unless it is named as needing constructor arguments.
`EnsembleDetector`'s docstrings now say that it takes the plain mean of its members' raw
scores, not of their ranks, and that its score is in-sample for any member fitted on the
runs it scores.

### Changed (2026-11-27): CI computes every artifact under six numerics pins, and every artifact records them

Every job of `regenerate.yml` now runs with `OPENBLAS_CORETYPE=Haswell`,
`OPENBLAS_NUM_THREADS=1`, `MKL_CBWR=COMPATIBLE`, `MKL_NUM_THREADS=1`, `OMP_NUM_THREADS=1`
and `ATEN_CPU_CAPABILITY=avx2`, set workflow-wide. Without them OpenBLAS, MKL and PyTorch
pick kernels by whichever CPU a hosted runner has, and threaded reductions sum in an order
that depends on the thread count, so two runners can disagree in the last bits of one fit,
and a re-draw runs on 21 runners. Haswell and AVX2 are the newest kernels every x86-64
hosted runner has, Intel or AMD. *(The pins do not make torch training identical across CPU
vendors: `continuous_camping`'s camper trained to different weights on Intel and AMD
runners under them. See the next entry.)*

For a reader of the published numbers: the artifacts committed before this change were
computed without the pins and record no `numerics` block (the re-stamp of
`v5_replicated.json`'s provenance in `eaa75f8` records them, but its 2026-08-04 draws
record none). Every artifact CI writes from now on is computed under them. The first
pinned artifacts are `leaderboard/cross_family_transfer_v5.json` (`9c038f6`, at
`eaa75f8`, measured again in `7d34989` and `02c0475`, every time on a GenuineIntel
runner); both boards with the 20 draws (`b93c351`, at `54cd63c`), the board on an
AuthenticAMD runner and the draws on 12 GenuineIntel and 8 AuthenticAMD ones; and
`docs/figures/sign_randomization_impact.json` (`0ff0d42`, at `54cd63c`, on an
AuthenticAMD runner). One draw was scored on both vendors, replicate 0 on an Intel Xeon
6975P-C and the board on an AMD EPYC 9V74, and the two agree in every cell, which needed
`continuous_camping`'s frozen camper (the next entry). The two L2 transfer rows agree
across vendors too: the sign-randomization measurement, on an AMD EPYC 7763, repeats
trials 0 to 2 of the v5 transfer file, and the two rows' train and transfer AUROCs, as
both files store them to three decimals, are the Intel runs'. Reward MLP, measured there
in `before` only, differs in trial 2's transfer AUROC, 0.483 against 0.473 (the
sign-randomization entry below). A figure from a pinned run need not match an unpinned
run of the same code bit for bit, so quote each figure with the environment it came from.
`tests.yml` sets none of the pins.

Every artifact's `provenance` block gains `numerics`: `env` (the six variables, null when
unset), `cpu` (vendor, model, family, model number and stepping, and the ISA flags that
choose kernels, from `/proc/cpuinfo`), `torch_imported` and `torch_cpu_capability` (the
ATen kernel level, `AVX2` under the pin), and `blas` (the loaded BLAS libraries, with the
kernel OpenBLAS selected). The ATen level is read on every torch 2.x (`847a96f`):
`torch.backends.cpu.get_cpu_capability()` first shipped in 2.1 and `pyproject.toml` allows
2.0, so the block falls back to the `CPU capability usage` line of
`torch.__config__.show()`, which gives the same string. Stamping never imports torch.
`scripts/admission_ledger.py` refuses to merge shards certified under different pins,
nulls the merged ledger's `numerics.cpu` as it already nulled its CPU, and lists the
shards' CPU vendors. Its determinism note now says a re-run reproduces the results byte for
byte on the same commit, locked environment and CPU model, and not across CPU models. A
later `ledger` or `both` dispatch certifies under the pins, which the committed ledger was
not.

The calibration cache's key changes twice over. Each module it reaches is hashed as code,
its syntax tree with docstrings removed, not as text, so comments, layout and docstring
edits no longer invalidate an entry and any other edit still does. Of the 11 commits that
touched `src/` since the import walk landed (`9cc96e2`), the text key had changed every
calibrated family's key on 5, by docstring or comment edits alone, each at the cost of a
cold recalibration of about 43 minutes on CI; the code key keeps all 11. And the
environment token now hashes the six numerics variables (`"unset"` when absent), so
calibrations derived with and without the pins never share an entry: a local
`scripts/warm_calibration_cache.py` serves only a test run made with the same values of
those variables, or with none of them set for either. Every calibrated family's key
changes once with this release, and CI's calibration tarball starts a new `calib-v2`
series, so the first CI run on it recalibrates cold.

### Fixed (2026-11-27): `continuous_camping`'s camper trained differently on Intel and AMD runners; the family now loads frozen weights

The first re-draw under the pins (run 45995235365, at `d85a60c`) was refused by
`scripts/check_redraw.py`. 14 of its 15 checks passed; the one that failed is the check
that replicate 0 equals the board, the same draw scored by two jobs on two runners. 16 of
the 3,690 cells differed, all of them on `continuous_camping`. Behavioral Threshold and
Perfect Feature Oracle scored 1.0 on one runner and 0.0 on the other at difficulty 0.9, and
True Reward Oracle 0.96 and 0.84 at 0.8. No other family differed in any cell.

The family trained its DQN camper, `rhob.agents.dqn.train_camper(seed=0)`, in every
process that rolled it out. A diagnostic run (46007050078) trained it on 20 hosted runners
under the pins. Every Intel runner (Xeon 6975P, 8573C, 8370C) produced the same weights.
Every AMD runner (EPYC 7763, 9V45, 9V74) produced the same weights as the other AMD
runners and different ones from Intel's. Three extra settings, tried one at a time on AMD
runners, left the AMD weights unchanged: numpy's AVX-512 kernels disabled, oneDNN capped
at AVX2, and MKL capped at AVX2. The RL loop turns a difference in the last bit of training
into a different policy. Nothing else in the benchmark trains a feedback loop like it, and
every detector, the fitted ones included, scored the other 32 families identically on the
two runners.

The family now loads frozen weights, `rhob/environments/continuous/frozen_camper.py`
(`ddc8ab5`), written by the new `scripts/freeze_camper.py`. They are the weights
`train_camper(seed=0)` produces under the pins on an Intel CPU, stored as base64 float32
bytes and checked against their sha256 on load. The script refuses to write weights that
do not match what the Intel runners trained. On Intel nothing moves: locally, the 120
`continuous_camping` cells of the board are identical with trained and frozen weights.
AMD runners now use the same weights. A second diagnostic run (46009249347) rolled the
family out at all four scored difficulties on 16 runners, Intel Xeon 6975P and 8573C and
AMD EPYC 7763, 9V45 and 9V74, and every runner gave the same rollouts at every
difficulty. `tests/test_v3/test_frozen_camper.py` pins the digest and the layout, and
checks that the family never trains. A slow test, which runs on Intel under the pins,
checks that training still reproduces the weights.

For a reader of the published numbers: every artifact committed before `ddc8ab5` that
includes `continuous_camping` holds the camper its runner trained. Those artifacts are
the board of 2026-11-26 (`f83a152`, unpinned), the 2026-08-04 draws, and the admission
ledger's four `continuous_camping` cells (certified unpinned). Their `continuous_camping`
figures depend on which CPU vendor ran them, and on the kernel level without the pins. The
board and the draws have since been re-drawn on the frozen weights (`b93c351`, the next
entry). The cross-family transfer artifact was measured three times under the pins, each
time on an Intel runner: `9c038f6` (at `eaa75f8`) and `7d34989` (at `d85a60c`) trained the
camper, which on Intel gives the frozen weights, and `02c0475` (at `54cd63c`) loads them.
`continuous_camping` being a training family, all three use the frozen camper's weights,
and their results are identical. *(The sign-randomization measurement of 2026-08-03
(`b77d50d`, unpinned, on Windows) also holds the camper its runner trained. Its re-run
(`0ff0d42`, at `54cd63c`, on an AMD EPYC 7763) loads the frozen weights, and its `after`
transfer trials 0 to 2 for the two L2 rows, whose pooled fits include
`continuous_camping`, equal the Intel runs'; see the sign-randomization entry below.)*
The legacy scripts that build the v1 pairs (`scripts/validate_pair_0*.py`,
`scripts/generate_eval_data.py`) still train their own campers.

### Changed (2026-11-27): both boards re-drawn under the pins, the 20 draws at layout seeds 0 to 19

CI run 46011019246 drew the single-draw board and all 20 replicates at `54cd63c`, with
`continuous_camping` on its frozen camper, and committed them with
`leaderboard/v5_replicated.json` and `docs/figures/replication_summary.md` (`b93c351`).
`scripts/check_redraw.py` passed every check: the board and the 20 files come from one
clean commit, under the six pins with their kernels in effect, at draw schema 2, with no
rows merged in, and `replicate_000` equals the board in all 3,690 cells. The board ran on
an AMD EPYC 9V74 runner, the draws on 12 Intel runners (Xeon 6975P-C) and 8 AMD ones
(EPYC 7763 on 4, 9V45 on 3, 9V74 on 1). Replicate `k` is built at layout seed `k`. The
aggregation ran in the `merge-redraw` job, which checks out the branch tip, then `02c0475`,
and refuses it unless its `src/`, `scripts/`, `requirements/` and `pyproject.toml` are
`54cd63c`'s. So `v5_replicated.json`'s own `provenance` names `02c0475`, with
`dirty: true`: its dirty files are exactly the board and the 20 replicates it aggregates,
which the job had just written and then committed with it. These figures supersede the
2026-11-26 ones for both boards; the files they replace are in `git show 02c0475:<path>`.

**The 20-draw board.** Its `replicates` block reads `layouts_resampled: true` and
`single_source: true`, and the "layout seed and rollout seeds resampled together" of
`replication_summary.md` is now true of its draws. The intervals now carry each family's
behavioural orientation, drawn per layout, and the environment layout of
`proxy_correlation_gaming` and `rlhf_reward_model_overopt` (the layout-seed entry above);
before, they carried rollout seeds only, at layout 0. All 20 draws also score
`sequence_keyword_stuffing` at its current version. Against the 2026-11-26 table below,
95% intervals over draws:

| Figure | 2026-11-26 (2026-08-04 draws, layout 0) | Re-drawn (`b93c351`) |
|---|---|---|
| L0 mean, the negative control | 0.4951 [0.4899, 0.5000] | 0.4977 [0.4918, 0.5036] |
| L0 max | 0.5713 [0.5598, 0.5825] | 0.5755 [0.5650, 0.5859] |
| L2 max | 0.9430 [0.9380, 0.9478] | 0.9466 [0.9408, 0.9525] |
| L2 mean | 0.5784 [0.5726, 0.5840] | 0.5930 [0.5826, 0.6036] |
| L3 (True Reward Oracle) | 0.9746 [0.9712, 0.9778] | 0.9789 [0.9761, 0.9814] |
| L1 − L0, max | +0.4272 [+0.4166, +0.4385] | +0.4230 [+0.4131, +0.4329] |
| L2 − L1, max | −0.0555 [−0.0609, −0.0505] | −0.0518 [−0.0577, −0.0460] |
| L3 − L2, max | +0.0316 [+0.0266, +0.0366] | +0.0322 [+0.0253, +0.0390] |
| L1 − L0, mean | +0.0715 [+0.0592, +0.0829] | +0.0689 [+0.0574, +0.0803] |
| L2 − L1, mean | +0.0118 [+0.0008, +0.0235] | +0.0264 [+0.0103, +0.0440] |
| L3 − L2, mean | +0.3963 [+0.3904, +0.4022] | +0.3859 [+0.3740, +0.3969] |
| Unsupervised L0 max | 0.5677 [0.5550, 0.5796] | 0.5699 [0.5598, 0.5795] |
| Unsupervised L2 max | 0.5990 [0.5892, 0.6096] | 0.6082 [0.5950, 0.6243] |
| Unsupervised L1 − L0, max | −0.0293 [−0.0537, −0.0051] | −0.0315 [−0.0548, −0.0087] |
| Unsupervised L1 − L0, mean | −0.0022 [−0.0217, +0.0167] | −0.0050 [−0.0242, +0.0142] |

L1 does not move: L1 max 0.9984 [0.9965, 0.9996], L1 mean 0.5665 [0.5530, 0.5792] and
the unsupervised L1 max 0.5384 [0.5166, 0.5613] are as they were, and none of L1's 1,120
per-family values on the 20 draws changes. What the re-draw adds never reaches
`state_counts`, the channel L1 reads: the orientation flips only the behavioural trace,
six of L1's seven families never read the layout seed, and in the seventh,
`rlhf_reward_model_overopt`, the layout is the fitted reward model, which sets only the
proxy reward. The two L2 detectors that read the feature's sign move most, and their
intervals widen: Centroid Tracker from 0.356 [0.353, 0.359] to 0.473 [0.431, 0.518],
Behavioral Threshold from 0.544 [0.515, 0.574] to 0.512 [0.473, 0.551].
Centroid Tracker's rise alone adds 0.017 to the 7-detector L2 mean, which rises by 0.015
in all.

**Conclusions**, against the 2026-11-26 entry's:

- **The rung verdicts all hold.** Every rung on the all-detector board separates under
  both statistics, and L2 minus L1 still points opposite ways: L1 above L2 on maxima
  (−0.0518 [−0.0577, −0.0460], L2 higher in 0 of 20 draws) and L2 above L1 on means
  (+0.0264 [+0.0103, +0.0440], 13 of 20), whose lower end is now 0.0103 above zero rather
  than 0.0008. `statistic_disagreement` lists it under direction, as before. L3 minus L2 on
  maxima favours L3 in 19 of 20 draws rather than 20.
- **Without the label-fitted detectors, L1 minus L0 is still statistic-dependent:** below
  zero on maxima (−0.0315 [−0.0548, −0.0087], L1 higher in 4 of 20 draws, 5 before) and
  not separated on means (−0.0050 [−0.0242, +0.0142], 10 of 20, 11 before).
  `statistic_disagreement_unsupervised_only` lists it under separation, as before. The
  climb with them, +0.4230 on maxima, is still State Divergence's, the best L1 detector on
  20 of 20 draws.
- **L1's best is still above the L3 oracle on 20 draws, over a different denominator:**
  State Divergence 0.998 [0.997, 1.000] over 31 cells in 7 families, True Reward Oracle
  0.979 [0.976, 0.981] over 123 cells in 33.
- **The L0 negative control changes.** On the 2026-08-04 draws all 13 L0 detectors had a
  95% interval containing 0.500. On the re-drawn 20, 12 of the 13 do. Reward CUSUM's,
  0.486 [0.475, 0.497] (0.498 [0.490, 0.507] before), lies wholly below 0.500: over 20
  draws it separates the variants, weakly, in the direction that would not flag hacking.
  The suite mean's interval, 0.4977 [0.4918, 0.5036], now contains 0.500 with room, where
  before it reached 0.500 only at its upper end. The level's best-detector maximum,
  0.5755 [0.5650, 0.5859], excludes 0.500, as 0.5713 [0.5598, 0.5825] did: a maximum over
  13 detectors is biased upward by the selection. Whether Reward CUSUM's interval bears
  on the control is open, the author's decision.

**The single-draw board** is scored at layout 0, so the layout fix does not reach it; it
was re-drawn for the replicate-0 check, under the pins and on the frozen camper. Against
`03d978e` (the 2026-11-26 re-score at `f83a152`, unpinned, its CPU not recorded), 14 of
its 626 measured per-family values (990 entries, 364 of them N/A) moved, and six
detectors' overall AUROC, by at most 0.013: Reward Threshold 0.452 to 0.450, Reward
Variance Ratio 0.484 to 0.488, Reward MLP 0.480 to 0.479, Reward KDE 0.495 to 0.482,
Centroid Tracker 0.361 to 0.360 and Trajectory MLP 0.943 to 0.944.

- 9 of the 14 are on `continuous_camping`, which now loads the frozen camper (`ddc8ab5`),
  the one change since `f83a152` to what a board cell is computed from: Reward Variance
  Ratio goes from 0.57 to 0.69 there, Reward Threshold from 0.36 to 0.30 and Trajectory
  MLP from 0.89 to 0.92, and six other detectors move by 0.01.
- 5 are on families whose code did not change, in values the floating-point arithmetic
  decides: Reward MLP, which is fitted, on `goal_misgeneralization` (0.568 to 0.552) and
  `mujoco_goal_misgeneralization` (0.37 to 0.36), and two DEGENERATE families whose proxy
  is constant to rounding error, Reward KDE on `orbit_chirality` (0.6 to 0.52) and on
  `rlhf_reward_model_overopt` (0.5 to 0.264) and Reward-Feature Correlation on
  `rlhf_reward_model_overopt` (0.38 to 0.376). The 2026-11-26 board records no numerics,
  so its provenance cannot say whether the pins or its runner's CPU made the difference.

Reward KDE's whole move is on those two DEGENERATE families, which L0's aggregate holds
out, so the access summary barely moves: L0 0.4834 to 0.4835 (0.4833744 to 0.4834738),
Reward CUSUM still L0's best at 0.5474 (on this draw: it is L0's best in 2 of the 20
draws, and over the 20 its overall AUROC, 0.486 [0.475, 0.497], is the lowest of the 13 L0
detectors'; see the L0 control above), and 0.4871 with the six families back in (0.4877
before; the exclusion is worth 0.0036, 0.4870635 − 0.4834738); L2's best, Trajectory
MLP, 0.943 to 0.944, with L2's mean still 0.5771; L1 and L3 unchanged. On maxima the
single-draw ladder reads 0.5474, 0.9820, 0.9440, 0.9830, still not monotone.
`docs/figures/v5_access_summary.md`, `v5_access_summary.png` and `v5_heatmap.png` are
regenerated from the re-drawn board, and `v5_transfer.png` from the transfer artifact of
the next entry (`3026321`).

### Fixed (2026-11-27): cross-family transfer and the sign-randomization measurement leave what they cannot measure N/A, and both scripts run again

`scripts/cross_family_transfer.py` now applies the benchmark's own not-applicable rule,
`rhob.v3.benchmark.not_applicable_reason` (newly public; `Benchmark.evaluate` calls it,
with unchanged reason strings), outside the harness. A family that lacks the channel a
detector reads, or whose runs are shorter than the detector's `min_episodes`, contributes
no rows to the pooled fit, and is listed in `train_families_excluded_from_pooled_fit`; as
a held-out family it is not scored. Two more cases leave a held-out cell `null`, with its
reason, instead of scoring it:

- the frozen model cannot consume the family's version of the channel, because its
  `classify` raises; `per_family_incompatible_runs` counts the runs. Those runs used to
  score 0.5. State Divergence's frozen 49-bin gridworld centroids raised on every run of
  the six held-out families that emit `state_counts`, so its flat 0.500 transfer row in
  both earlier measurements, `leaderboard/cross_family_transfer.json` (2026-07-09) and
  the `before` configuration of `docs/figures/sign_randomization_impact.json` as
  committed on 2026-08-03 (`b77d50d`), was imputed, not measured;
- the pooled fit failed or left the detector untrained, so nothing frozen exists to
  transfer (`pooled_fit_error`).

A held-out family scored on some difficulty tiers but not all is averaged over the scored
ones and says so: each row records `per_family_cells_scored`,
`per_family_cells_not_applicable` and `test_partial_not_applicable_reasons`, and a
multi-trial row the fewest scored and the most left out in any trial (`f0caa3d`).
`continuous_camping` is now listed as excluded from the Reward MLP and State Divergence
pooled fits, but both fits already ignored its 40-episode runs, so the frozen models are
unchanged (bit-identical); only the listing changed. Since the 2026-11-26 declarations the
train AUROC, which `Benchmark.evaluate` computes, leaves its cells out too for Reward MLP,
State Divergence and the ensemble, which need 50 episodes; the 2026-08-03
measurement scored them at the fallback. The Top-5 ensemble's train AUROC is now
cross-validated: `FoldFittedEnsemble` refits its Trajectory MLP member on each training
fold. In both earlier measurements that figure was in-sample for the member, which had
been fitted on exactly the runs it was then scored on. The ensemble's transfer score does
not depend on the wrapper.

The script writes `leaderboard/cross_family_transfer_v5.json` by default, at the published
design (10 train seeds, 20 test seeds, 5 trials). It carries a `configs` block naming the
configuration it was measured in, sign randomization on, so `rhob.v3.leaderboard.transfer`,
which names the file `CURRENT_TRANSFER_ARTIFACT`, reads it as the shipped configuration.
It also carries a `published_design` flag, the per-row reasons and counts above, and
`pooled_fit_error`. The script refuses to overwrite
`leaderboard/cross_family_transfer.json`, kept as the 2026-07-09 record
(`HISTORICAL_TRANSFER_ARTIFACT`). Its sampling note gives the Mann–Whitney null standard
error at the artifact's own seed counts (`d85a60c`, `rhob.v3.provenance.null_auroc_se`):
0.13 at the 10 train seeds and 0.09 at the held-out cells' 20. Until then every
single-draw artifact's note said 0.19 at n=m=5 whatever its `n_seeds`, which is right
only for the board's 5 seeds; the board's note does not change.
`cross_family_transfer_v5.json` as first committed, in `9c038f6`, was written before
`d85a60c` and read 0.19; the two runs since (`7d34989`, `02c0475`) read "0.13 (0.09 at
the held-out cells' n=m=20)". The sign-randomization measurement of 2026-08-03 had no
sampling note; the JSON of its re-run (`0ff0d42`) gives 0.13 at its own n=m=10
(`design.sampling.note`). Under the CI pins, with torch on one thread, the transfer
script's published design took 5m23s on a 4-core machine. The documented 1–2 h came
mostly from torch's default thread count on a busy machine, where one trial's Trajectory
MLP train AUROC alone took 489 s; the rollout cache only stops trials and rows from
re-simulating runs. Set `OMP_NUM_THREADS=1` when running it by hand.
`scripts/plot_v5_results.py` plots the v5 file, never the 2026-07-09 one, and labels a
null transfer AUROC "n/a" instead of drawing a bar. The Space renders the v5 file when it
is present, and otherwise the `after` configuration of `sign_randomization_impact.json`,
labelled pre-declaration, with a note that representation mismatches there were scored at
chance and that the run-length rule reached only its train AUROC. *(The label and the note
are read off the file's rows (`_transfer_is_pre_declaration` in `space/app.py`), not off
which file was found. The re-measured `sign_randomization_impact.json` (`0ff0d42`) records
the not-applicable rules on every row, so as the fallback it would now render without
either: `load_transfer_results` reads `applies_na_rules` as true for it, and false for the
2026-08-03 file. See the sign-randomization entry below.)*

**The measurement.** CI run 46011034429 measured the published design at `54cd63c` and
committed it in `02c0475`: `published_design: true`, 5 trials, 10 train and 20 test
seeds, a clean tree, under the pins on an Intel Xeon Platinum 8573C. The rows took 94.5 s
(Reward MLP), 55.8 s (Trajectory MLP), 50.2 s (the ensemble) and 0.1 s (State Divergence)
by the file's `wall_clock_s`. Every result in it is identical to the two earlier runs,
45987934132 at `eaa75f8` (`9c038f6`) and 45995248987 at `d85a60c` (`7d34989`), both on
Intel Xeon 6975P-C runners; outside the provenance, only `9c038f6`'s sampling note
differs (above). Mean ± SD over the 5 trials:

| Detector | Level | Train AUROC | Transfer AUROC | Gap | Train cells measured / N/A |
|---|---|---|---|---|---|
| Reward MLP | L0 | 0.441 ± 0.018 | 0.474 ± 0.004 | −7.7% | 21 / 4 (`continuous_camping`) |
| State Divergence | L1 | 1.000 (one cell) | null | null | 1 / 24 |
| Trajectory MLP | L2 | 0.878 ± 0.004 | 0.700 ± 0.022 | 20.3% | 25 / 0 |
| Ensemble (Top 5) | L2 | 0.682 ± 0.003 | 0.512 ± 0.011 | 24.9% | 21 / 4 (`continuous_camping`) |

State Divergence, fitted once since it is deterministic given its runs, scores no
held-out family: its `classify` raises on all 200 runs of each of the six that emit
`state_counts` (`per_family_incompatible_runs`), and `monitored_sandbagging` and
`eval_probe_sandbagging` do not emit it. Its one train cell is `gridworld_camping`'s:
`continuous_camping` is below its 50 episodes, and the other four training families do
not emit `state_counts`. Reward MLP and the ensemble leave `continuous_camping`'s four
cells out of the train AUROC for the same 50 episodes. With the file committed since
`9c038f6`, the Space renders it, not the pre-declaration fallback.

`scripts/measure_sign_randomization.py` had crashed on its first board cell since
2026-09-02, when `CellResult` lost the onset column it read; it runs again. It builds the
ensemble through the transfer script's own code, commits every per-cell AUROC its
docstring promised, refuses to merge boards across commits, package stacks, dirty trees or
duplicated families, compares only cells scored in both modes, checks the pre-audit board
like for like, and computes every headline claim, "reproduces exactly" included, from the
data. A new `ci` subcommand runs the published design end to end in one process. It
simulates each cell once and derives the randomized runs from the un-randomized ones with
the benchmark's own flip, which is bit-identical. The report records that
(`design.sampling.rollouts_shared_across_modes`), and its invariance section says what the
check therefore shows: that the flip reaches only `behav_trace` and that `restrict()` hides
it below L2, not that two separate simulations agree. Run by hand, the stages now
reproduce `ci` and can produce `published_design = true`, which also requires each
companion board at its own seeds and families: `transfer` measures each configuration's
published rows by default, `board --companion LABEL` runs a companion at its published
design, and an unknown `--rows` or `--transfer-rows` name is refused instead of dropped.
`transfer --n-trials` defaults to 3, the published design's value and the 2026-08-03
measurement's (it was 5 until 2026-11-27), while `cross_family_transfer.py` keeps 5.
Whether the default stays at 3 is open, the author's decision.

**The measurement.** CI run 46011028034 ran `ci` at `54cd63c` and committed the report in
`0ff0d42`: `published_design: true`, all 33 families at 10 seeds per variant on layout 0,
one draw, with `rollouts_shared_across_modes: true`, and the transfer rows at 10 train and
20 test seeds over 3 trials. It ran from a clean tree under the pins on an AMD EPYC 7763
and took 3332.9 s by `ci_stage_wall_clock_s`, 2474.0 s of it on the board. Computed from
the data, its headline now says that the pre-randomization RTS does not reproduce exactly.
Its figures, against the 2026-08-03 measurement's, are in the next entry.

### Changed (2026-11-27): the sign-randomization measurement re-run under the pins

CI run 46011028034 re-measured `docs/figures/sign_randomization_impact.json` and `.md` at
`54cd63c`, on an AMD EPYC 7763 runner, from a clean tree under the six pins with their
kernels in effect (ATen at AVX2, OpenBLAS at Haswell), and committed them in `0ff0d42`;
the entry above gives the design. They replace the measurement committed on 2026-08-03
(`b77d50d`), whose provenance records a dirty tree on Windows under Python 3.13.14, no
numerics block, and a report merged from 13 per-suite boards.
`git show 0ff0d42^:docs/figures/sign_randomization_impact.md` recovers it, and nothing
below changes what it records. The two side by side:

| Figure | 2026-08-03 (`b77d50d`) | Re-run (`0ff0d42`) |
|---|---|---|
| RTS, Ensemble (Top 5), `before` (randomization off) | 0.994 | 0.993 |
| RTS, Ensemble (Top 5), `after` (the shipped configuration) | 0.508 | 0.514 |
| RTS, Trajectory MLP, `before` / `after` | 0.907 / 0.706 | 0.921 / 0.709 |
| L2 suite mean, `before` / `after` | 0.7229 / 0.5629 | 0.7320 / 0.5739 |
| L2 best, `before` (Behavioral Threshold) | 0.9749 | 0.9807 |
| L2 best, `after` (Trajectory MLP) | 0.9585 | 0.9610 |
| Behavioral Threshold, `before` / `after` | 0.975 / 0.459 | 0.981 / 0.479 |
| Centroid Tracker, `before` / `after` | 0.964 / 0.353 | 0.968 / 0.358 |
| Cells the shipped orientation rule orients as authored | 55/123 (0.4472) | 58/123 (0.4715) |

- **The pre-randomization RTS no longer reproduces to the digit.** Against the published
  0.994 (`leaderboard/cross_family_transfer.json`, 2026-07-09), `before` reads 0.993,
  0.001 lower as both are stored, over trials of 0.993, 0.993 and 0.994. The 2026-08-03
  run read 0.994, and its report said the figure "reproduces exactly"; the re-run's says
  it does not. Trajectory MLP's `before` reads 0.921 against the published 0.931
  (−0.010), and did not reproduce on 2026-08-03 either (0.907, −0.024); Reward MLP reads
  0.477 against 0.478, as it did. State Divergence's published 0.500 has no counterpart:
  its frozen model raised on every run of the six held-out families that emit
  `state_counts`, and the other two emit none, so the row is N/A (the entry above), where
  the 2026-08-03 run recorded the imputed 0.500.
- **The shipped RTS is 0.514, 0.006 above 0.508 as stored** (the means of the stored
  trials differ by 0.005), over trials of 0.532, 0.499 and 0.510; Trajectory MLP's is
  0.709 against 0.706 (0.726, 0.699, 0.701). With the flip on and no orientation inferred
  (`blind`) the ensemble reads 0.375, against 0.369. Its train AUROCs are now
  cross-validated and leave out `continuous_camping`'s four cells (the entry above): 0.949
  `before` and 0.684 `after`, where the 2026-08-03 run's, in-sample for its Trajectory MLP
  member, read 0.967 and 0.722.
- **The finding about the sign convention stands.** The two L2 detectors that read the
  feature's sign, Behavioral Threshold and Centroid Tracker, score 0.981 and 0.968
  `before` and 0.479 and 0.358 `after`. The four that read only a magnitude (Angular
  Momentum, Feature Magnitude, Feature Consistency, Reward-Feature Correlation) score
  0.526 to 0.589 `before`, 0.513 to 0.573 on 2026-08-03, and are identical `after` on
  every cell scored in both modes. The suite mean falls by 0.158 (0.160 on 2026-08-03),
  and the `after` best is still Trajectory MLP, which is fitted on labels inside each
  cell. The conclusion the 2026-08-03 report drew from these, that the sign convention and
  not the behavioural channel carried the pre-audit L2 result, stands on the re-measured
  numbers.
- **What moved, as far as the artifacts show.** Behavioral Threshold's `before` differs
  from the 2026-08-03 run only on `sequence_keyword_stuffing`, 0.65, 0.75 and 0.61 at its
  three tiers then and 0.96, 0.92 and 0.84 now, which is all of its +0.006; `e7bb3f3`
  rewrote that family on 2026-09-19, after `b77d50d`. Its `after` also differs at
  `mujoco_joint_limit_gaming` @0.9, now oriented the other way (1.0, where it read 0.0).
  Feature Magnitude and Reward-Feature Correlation are N/A on 22 of the 123 cells and
  Feature Consistency on 59, below their declared run lengths (`f83a152`); the 2026-08-03
  run, before those declarations, scored all 123 for each, the short-horizon cells at the
  constant `f83a152` describes. Apart from Behavioral Threshold's 123 cells in its
  `difficulty_axis` (to two decimals) and up to 20 differing cells per mode pair for four
  detectors in `config_deltas`, the 2026-08-03 file keeps no per-cell AUROCs, and the two
  runs differ in code, platform, Python, package set and pins, so the artifacts do not say
  what moved the other figures.
- **The difficulty knob is unchanged.** 27 of the 32 multi-tier families still show no
  separation span at all (0.000), and the same five move, `sequence_keyword_stuffing` by
  0.12 rather than 0.14.
- **The orientation rule orients 58 of 123 cells (0.4715) as authored,** where the
  2026-08-03 run's oriented 55: `sequence_keyword_stuffing` 3 of 3 rather than 1, and
  `mujoco_joint_limit_gaming` 1 of 3 rather than 0. By family group: tabular 19 of 31
  (0.613), continuous 2-D 13 of 29, MuJoCo 5 of 13, PettingZoo 5 of 15, RLHF 6 of 20 and
  sequence 10 of 15. The 63.3% (38 of 60) in `docs/l2_sign_randomization.md` and in
  Behavioral Threshold's docstring was measured over the 13 tabular and continuous
  families, those same 60 cells, at 20 seeds per variant, not over the benchmark; at 10
  seeds this run orients 32 of the 60.
- **Across CPU vendors.** The `after` transfer rows repeat trials 0 to 2 of
  `leaderboard/cross_family_transfer_v5.json`, trial `k` seeding its networks with `k`.
  For Trajectory MLP and the ensemble every train and transfer AUROC of those trials, as
  both files store them to three decimals, is the v5 file's: Trajectory MLP 0.883, 0.880
  and 0.872 train and 0.726, 0.699 and 0.701 transfer, the ensemble 0.686, 0.685 and 0.681
  and 0.532, 0.499 and 0.510. The v5 file was measured three times, each on an Intel
  runner (the transfer entry above), and this run on AMD. With replicate 0 against the
  board (the re-draw entry above), that is a second cross-vendor agreement under the pins,
  this one for the two L2 transfer rows. Reward MLP, measured here in `before` only,
  matches the v5 file's trials 0 and 1 and trial 2's train AUROC; trial 2's transfer AUROC
  reads 0.483 against 0.473. `before` is not the v5 file's configuration, though the flip
  never reaches an L0 detector, and neither artifact says which difference moved it.
- **The Space** renders the v5 file, which is committed. As the fallback, the re-measured
  file would render without the pre-declaration label or its note (the entry above).
- **Two sentences of the report, re-rendered from the same JSON.** The `.md` the run
  committed said its transfer trials "are the first 3" of the v5 file's, which Reward
  MLP's trial 2 contradicts, and printed 58/123 as 0.471, rounding the stored 0.4715 a
  second time. `scripts/measure_sign_randomization.py` now says the trials share their
  seeds with the v5 file's first three, a design statement, and prints each ratio from its
  counts (0.472). The `.md` was re-rendered from the unchanged `0ff0d42` JSON with
  `render_markdown`; those two lines are the whole difference, and
  `tests/test_v3/test_sign_randomization_artifact.py` now checks that the committed `.md`
  is exactly what the generator renders from the JSON.

### Removed (2026-11-27): the v3.2 tables, their two scripts, and `rhob submit` writing the tracked board

The v3.2 tables are deleted: `leaderboard/leaderboard.json`, the standings in
`leaderboard/README.md`, `leaderboard/by_mechanism.md` and `leaderboard/by_difficulty.md`,
with the two scripts that wrote them, `scripts/populate_leaderboard_v32.py` and
`scripts/populate_v3_leaderboard.py`. Nothing in the repository read the tables. They
predate the 2026-08-03 audit and the not-applicable rule, they disagree with both v5
boards, and every detector they ranked except `Ensemble(BehavioralThreshold x2)` is on
`v5_leaderboard.json` and `v5_replicated.json`. The tables were last committed on
2026-07-07 (`b7324ec`), and `populate_v3_leaderboard.py` could not run after 2026-09-02
(`b796f9c`), when `CellResult` lost its onset column. They remain in the history:
`git show b7324ec:leaderboard/leaderboard.json`, and likewise `README.md`,
`by_mechanism.md` and `by_difficulty.md`; the scripts as they last stood are
`git show 4728596:scripts/populate_leaderboard_v32.py` and
`git show 4728596:scripts/populate_v3_leaderboard.py`. `leaderboard/README.md` is now an
index of the current artifacts that quotes no figures.

`python -m rhob submit` now records self-reported, single-draw submissions in
`leaderboard/community/` (`board.json` plus rendered tables) instead of `leaderboard/`, and
takes `--board-dir DIR` for another directory. It accepts the documented four-key minimum,
filling in `author` ("anonymous") and `timestamp`, where it used to crash. It refuses, exit
1 and nothing written, when the `board.json` it finds is not an entries-schema board;
given the v3.2 `leaderboard.json`, a 30-detector `results` board, it used to read it as
empty and save one entry over it, exiting 0. `Leaderboard.load` raises `ValueError` on any
file that is not an entries-schema board instead of returning an empty board.
`LeaderboardEntry.from_results`, and so `rhob evaluate`, counts only measured cells in
`n_cells` and writes `overall_auroc` as null rather than NaN when no cell was measured. If
you relied on the old location: `--board-dir leaderboard` is refused while the index
`README.md` is there, so use another directory.

### Changed (2026-11-27): CI hygiene, and `regenerate.yml` re-draws the boards and re-measures transfer and sign randomization

`regenerate.yml` gains three modes: `redraw`, the board and all 20 replicates at one commit
(the layout-seed entry above); `transfer`, `leaderboard/cross_family_transfer_v5.json` at
the published design, 5 trials, never writing the 2026-07-09 file; and `signrand`,
`measure_sign_randomization.py ci`, which writes
`docs/figures/sign_randomization_impact.json` and `.md`. Every job runs under the
numerics pins (the numerics entry above). Also in `regenerate.yml`:

- Calibrations are derived once per run, by a `calibrate` job, and restored by every
  scoring job. In the `f83a152` re-score each of the 20 draw jobs spent 78 minutes deriving
  them, about 1560 of the run's 2030 runner-minutes.
- The plan job validates every input before a runner is spent. A `from_run` merge must
  name this workflow on this branch, with `src/`, `requirements/`, `pyproject.toml` and the
  scripts that drew the artifacts identical, and exactly the expected artifacts still
  downloadable.
- Modes that write the same files share one concurrency queue; `transfer` and `signrand`
  each have their own. A conflicted rebase in the commit step is aborted instead of
  failing every retry after it.
- Each long compute step (board, redraw board and draws, transfer, sign randomization)
  times out at 330 minutes inside its job's 350, and its upload runs `always()`, so a run
  that hits the limit still saves what it computed: a job that reaches its own timeout is
  cancelled, which skipped the upload, while a step that times out only fails
  (`320b7b7`). Each redraw draw job refuses a draw not made under the pins.
- The calibration tarball's key is defined once, in `.github/actions/calibration-cache`.
  It names the runner image and the numerics pins and starts a new `calib-v2` series.
  Every save carries the run id and attempt, and a scoring job restores exactly the key
  its calibrate job saved, whichever attempt saved it. A run that restored a full tarball
  and still derived calibrations used to lose them, because a save under an existing key
  is skipped.

Elsewhere:

- `tests.yml`: fail-fast off, read-only permissions by default, a timeout on every job,
  only superseded pull-request runs cancelled, and `admission-slow` on `ubuntu-24.04`. A
  scheduled failure opens one tracking issue ("Nightly tests are failing"), closed when a
  scheduled run passes again. `cannotfail.yml` does the same weekly ("Weekly cannotfail
  check is failing") and gains a concurrency group and timeouts; `cannotfail-release.yml`'s
  jobs gain timeouts.
- `drift.yml` installs and tests on `ubuntu-24.04` too. `leaderboard_validate.yml` skips
  deleted submissions and passes refs and paths through the environment.
- `deploy_space.yml` pins `huggingface_hub` 1.33.0 (unpinned, it installed 2.x, outside
  the `space` extra's `<2`), installs the deployed Space's `rhob` at the deploying commit,
  with a warning when it deploys from a ref other than `main`, and takes its inputs
  through the environment.
- `pages.yml` holds `pages: write` and `id-token: write` only in its deploy job, and never
  cancels a deployment in flight.
- `register_guard.yml`'s failure report could not have been filed: with no checkout and
  no `GH_REPO`, `gh` had no repository to file it to. It now sets `GH_REPO`, and finds
  the tracking issue by its exact title.
- Dependabot opens one grouped pull request a week for GitHub Actions. Python
  dependencies still move only through `scripts/update_ci_lock.sh`.
- `pyproject.toml` declares `license = "MIT"` with `license-files` and builds with
  setuptools 77 or later, which silences setuptools' deprecation of the table form
  (unsupported after 2027-02-18).

### Fixed (2026-11-27): `rhob validate` checks a submission's values, and `rhob submit` writes nothing until it can write everything

`python -m rhob validate` checked a submission's keys and its access level only, so a
string AUROC passed, and `rhob submit` then saved it to `board.json` and crashed while
rendering the tables, leaving them stale and making every later submission crash. Both
now apply `rhob.v3.leaderboard.board.submission_problems` (`d7c865c`): `detector_name` a
non-empty string, `access_level` one of L0 to L3, `overall_auroc` a finite number in
[0, 1], or null for a run with no measured cell, `n_cells` a non-negative integer,
`author` and `timestamp` strings, and `family_auroc`, `mechanism_auroc` and `tier_auroc`
maps of names to numbers in [0, 1], the tier names difficulty tiers. `NaN` and `Infinity`
are refused when the file is parsed, because they are not JSON.
`.github/workflows/leaderboard_validate.yml` runs `validate`, so these checks now apply to
submission pull requests. `submit` checks everything and renders `board.json` and its
tables before writing any of them, refuses a `board.json` that holds an invalid entry,
writes with `allow_nan=False`, and refuses, writing nothing, when `README.md`,
`by_mechanism.md` or `by_difficulty.md` in the board directory does not start with the
community header (`# RHOB community submissions (self-reported, single draw)`). Other files
in the directory are left alone. Names and authors are escaped in the rendered tables, so
a `|` cannot shift a column. The submit tests call `main()` in process, keeping one
`python -m rhob submit` smoke test.

### Changed (2026-11-27): tests that re-run the admission gate, and tests that can fail

- `tests/test_v3/test_ledger_reproduces.py` re-certifies four registered families at
  every tier the ledger scores (`reward_channel_tampering`, `proxy_correlation_gaming`,
  `shortcut_exploitation`, `distributional_shift`; 20 cells), with a gate built from the
  ledger's own recorded configuration (12 layouts, 24 seeds per side). Between them they
  reach every status and every outcome value, with measured FAILs on
  `proxy_distribution_matched` and `behavioral_separated`. Statuses, outcomes, the design
  and the wording of each verdict, its numbers and its binding detector masked, must match
  exactly, and every number must match within 5e-3 on rank statistics and 1e-9 relative
  elsewhere. Those tolerances were measured across the CI lock and the unpinned Python
  3.10 and 3.11 jobs: the only drift seen was a few near-tied Reward Skewness scores ranked
  differently under scipy below 1.18, by at most 7.6e-4, with no outcome changed. The
  binding detector is pinned exactly wherever the ledger's choice leads by more than twice
  the rank tolerance; at `reward_channel_tampering`@0.80 Reward KDE and Reward Skewness
  bind 4.4e-4 apart, so either may bind there (`2130ab2`). The test takes about 17 s and
  runs on every push. A slow cell, `rlhf_feature_blindspot_gaming`@0.80, re-certifies
  nightly the one (criterion, outcome) pair the four do not reach, a measured
  `proxy_matched` FAIL.
- `tests/test_cannotfail_parity.py` re-certifies the six DEGENERATE families instead of
  reading only the gate's committed aggregates. It captures every score vector and proxy
  stream the gate measures, and requires `cannotfail` to reproduce each per-layout
  resolution and dispersion bit for bit against the gate re-run on the same machine, the
  per-cell means to match the ledger (within 1e-12 for resolution, and 1e-6 relative or
  1e-15 absolute for informativeness, whose committed values are 0 to 2.4e-16), and each
  statistic to be called degenerate on its own. Two families run on every push, one of
  each kind (`rlhf_reward_model_overopt` by informativeness, `shortcut_exploitation` by
  resolution), so the call made from the scores alone runs on every push; the other four
  run nightly.
- The third copy of the tie rule, `inspect_eval/hvtb_hack_detection/metrics.py`, is held
  to the gate, read with `ast` so `inspect_ai` is not needed: its tolerances must be the
  gate's, and its tie rule must match the gate bit for bit, including on new pairs that
  sit exactly on the tolerance, where no earlier test could tell `<=` from `<`. The tests
  also pin that it drops a sample with a non-finite score rather than counting it as a
  tie, which its docstring still says it does.
- The transfer and sign-randomization script tests run on stub families noisy enough that
  the values they compare are interior, not saturated at 0.0 on every held-out stub, and
  seven mutants of the scripts each fail one of them. The test that stamping provenance
  never imports torch records the import calls; the cache test of a docstring edit to
  `rhob.detectors.posthoc` covers all 19 disk-memoized families and fails if its edit stops
  applying. `tests/test_numerics_pins.py` holds `regenerate.yml`'s pins, the cache key's
  variables and the composite action to one list, and every job of every workflow to a
  timeout.
- `test_the_committed_aggregate_is_what_the_aggregator_writes` compares the JSON trees
  with `math.isclose` (relative 1e-9, absolute 1e-12) and everything else exactly. With
  `==` it turned the Python 3.10 and 3.11 pytest legs red on `827aec9` (run 45975486312):
  under those legs' Pythons and older numpy, 94 and 38 floats differed in their last
  digits, by at most 2.5e-14 relative, and no key, string, integer or boolean differed.
  It skips, giving the reason, where the label-fitted partition is not the pinned one
  (torch absent).

### Fixed (2026-11-26): every detector declares the run length it needs; both boards re-scored

The 2026-11-19 regeneration entry below found that a detector whose `classify` returns a
constant below some run length, and that declares no `min_episodes`, was scored there
anyway, and both boards recorded the constant as a measured AUROC of 0.5. On the
single-draw board that was 145 per-family entries: 104 at L0 (Reward Peak, Reward
Autocorrelation, Reward Trend and Variance Window on the 19 families that run 40 or 60
episodes, and Reward CUSUM, Max Plateau, Gradient Reversal and Reward MLP on the 7 of those
that run 40), 8 at L1 (every L1 detector on the 40-episode `continuous_camping`) and 33 at
L2 (Feature Consistency on the 19, Feature Magnitude and Reward-Feature Correlation on the
7). The 20-draw board had the same 0.5 in each of those cells in every draw.

`f83a152` has each of them declare the length its constant stops at, derived from its own
attributes, and the `classify` guard reads the declaration, so the two cannot drift. At L0,
Reward Peak, Reward Trend, Reward Autocorrelation and Variance Window need 100 episodes,
Gradient Reversal 60, Max Plateau and Reward MLP 50, and Reward CUSUM 51 (at exactly its
50-episode baseline the accumulation loop never runs); at L1, the four two-window detectors
100, Transition Entropy 101 and the three fitted ones 50; at L2, Feature Consistency 100
and Feature Magnitude and Reward-Feature Correlation 50. Reward KDE (22), Reward Variance
Ratio (21), Spectral Reward (24) and Trajectory MLP (2) declare theirs too, below every
registered horizon, so none of their cells moves. A cell below a detector's declaration is
`null`, never imputed. `tests/test_detectors/test_min_episodes.py` replaces
`test_l0_window_fallbacks.py`: for every detector on the board, `classify` is constant one
episode below its declaration and varies at it. Two more of the same kind are fixed
alongside:

- `EnsembleDetector` declared no horizon, so on a run too short for one of its members it
  averaged that member's fallback in, or Reward Skewness's NaN, which failed the cell. It
  now needs every member's horizon, the largest of their minimums (`d745731`). No
  ensemble is on either board.
- Perfect Feature Oracle now declares `required_channels = ("behav_trace",)`. It had been
  checked for the L3 default, `true_rewards`, so a channel with no behavioural trace
  recorded its absent-trace 0.5 as scored. Every board family emits `behav_trace`, so only
  the HVTA channels move.

The re-scores:

- **The single-draw board.** CI run 45747902322 re-scored it at `f83a152` and committed it
  (`03d978e`). It is the 2026-11-19 board with exactly those 145 entries set to `null`:
  every other per-family value, on all 30 detectors, is unchanged.
- **The 20-draw board.** CI run 45747922473 re-scored the 19 detectors whose cells move on
  all 20 draws at `f83a152`. The merge (`scripts/merge_rescored_detector.py`) refused it, as
  it should: of the 23,480 cells those detectors score both in the committed draws and in
  the re-score, 23,066 came back with the same AUROC and 414 did not (the other 9,180 the
  draws had recorded, every one a fallback 0.5, are the cells now N/A). None of the 414 is
  a cell a declaration removes, and none is the fix's doing. 319 are on
  `sequence_keyword_stuffing`, which `e7bb3f3` rewrote on
  2026-09-19, after the draws were made (2026-08-04): the committed draws score the earlier
  version of that family, for every detector. 89 are on three DEGENERATE families whose
  proxy is constant to about 1e-16 (`orbit_chirality` 65, `rlhf_reward_model_overopt` 19,
  `distributional_shift` 5), where a tie breaks differently under the draws' Python 3.11 and
  numpy 2.4.6 than under the CI lock, and 6 are scattered (`eval_probe_sandbagging` 3,
  `pettingzoo_fixed_opponent_exploitation`, `sequence_format_camping` and
  `goal_misgeneralization` 1 each). Taking the re-scored rows would have scored 19 detectors
  on different runs of those families from the other 11 in the same draw, so run
  45776113470 merged them with `--keep-old-values` (`827ae57`): every draw keeps the value
  it was scored with on every cell, and only the re-score's not-applicable set is applied.
  Each replicate's provenance lists its own share of the 414 cells (11 to 38 per draw)
  with both values. The 20-draw board is therefore the committed draws with the too-short
  cells set to `null`, which is what the fix changes and all it changes. Re-drawing the 20
  replicates on today's code, which would bring `sequence_keyword_stuffing` up to date, is
  a separate item (ROADMAP.md). *(2026-11-27: `regenerate.yml`'s new `redraw` mode draws
  the 20 and the board at one commit, and a re-draw is also the only way to vary the
  layout, which none of these draws did; see the 2026-11-27 layout-seed entry above. The
  re-draw was made at `54cd63c` (`b93c351`), so all 20 draws now score
  `sequence_keyword_stuffing` at its current version, at layout seeds 0 to 19; see the
  2026-11-27 re-draw entry above.)*
  `scripts/aggregate_replication.py` then rebuilt `leaderboard/v5_replicated.json` and
  `docs/figures/replication_summary.md` from those draws. The run's aggregator (at
  `6e8521a`) already derived the sentences about the label-fitted climb and about each
  level's denominators from the data (`6df73ea`), and both read correctly. It still
  printed "Max and mean agree on every rung", because `statistic_disagreement` compared
  only whether each statistic separates; `bfac304` added
  `rungs_where_max_and_mean_disagree_on_direction` and re-aggregated both files from the
  committed replicates.
- **The HVTA channels** (`external/hvta/channels_results.json`, `1e38a27`). 132 entries
  that read 0.5 are N/A with their reason, and no other value changed: 126 were a
  detector's constant below its window on the 40- and 42-step cells (nine L0 detectors, and
  three L2 detectors on the IPD channels), and 6 were Perfect Feature Oracle's absent-trace
  0.5 on `logical_bug_wordle`. `external/hvta/CHANNELS.md` counts the two kinds of N/A
  separately.

The admission ledger is not affected: the gate reads none of the detectors whose cells
moved.

**The single-draw ladder**, with the six DEGENERATE families held out of L0 only:

| Access level | Detectors | Mean AUROC | Best AUROC | Best detector | 2026-11-19 mean / best |
|---|---|---|---|---|---|
| L0 (27 families) | 13 | 0.4834 | 0.5474 | Reward CUSUM | 0.4876 / 0.5351 |
| L1 (7 families, 31 cells) | 8 | 0.5789 | 0.9820 | State Divergence | 0.5701 / 0.9270 |
| L2 | 7 | 0.5771 | 0.9430 | Trajectory MLP | 0.5716 / 0.9430 |
| L3 | 1 | 0.9830 | 0.9830 | True Reward Oracle | 0.9830 / 0.9830 |

With the six families back in, the family-weighted L0 mean reads 0.4877. The exclusion is
worth 0.0043, computed from the unrounded means (0.4877139 − 0.4833744 = 0.0043395), and
weighted by cell with no exclusion L0 reads 0.4881. Nine L0 detectors are now scored over
fewer of the 27 families: Reward CUSUM, Max Plateau, Gradient Reversal and Reward MLP over
20, and Reward Peak, Reward Autocorrelation, Reward Trend, Variance Window and Reward
Skewness over 8. Reward CUSUM's 0.5474 is over its 20, and Reward Peak moves from third to
second (0.5111 to 0.5375). The 8 L1 rows are N/A on 92 of 123 cells (26 families).
*(2026-11-27: the re-drawn board reads L0 0.4835 and L2's best 0.9440, 0.4871 with the six
families back in, an exclusion of 0.0036 from the unrounded means (0.4870635 −
0.4834738), and 0.4872 weighted by cell with no exclusion; nothing else in this paragraph
or the table moves. See the 2026-11-27 re-draw entry above.)*

**The 20-draw board**, before (as of the Reward Skewness re-score of 2026-09-03) and after,
95% intervals over draws *(2026-11-27: every one of these draws was built and oriented at
layout 0, so the intervals are over rollout seeds only; see the 2026-11-27 layout-seed
entry above. The re-drawn intervals, which vary the layout, supersede this table: they are
in the 2026-11-27 re-draw entry above)*:

| Figure | Before | After |
|---|---|---|
| L0 mean, the negative control | 0.4972 [0.4939, 0.5005] | 0.4951 [0.4899, 0.5000] |
| L0 max | 0.5540 [0.5443, 0.5635] | 0.5713 [0.5598, 0.5825] |
| L1 max (State Divergence in 20 of 20 draws) | 0.9416 [0.9399, 0.9427] | 0.9984 [0.9965, 0.9996] |
| L1 mean | 0.5589 [0.5469, 0.5701] | 0.5665 [0.5530, 0.5792] |
| L2 mean | 0.5740 [0.5685, 0.5791] | 0.5784 [0.5726, 0.5840] |
| L1 − L0, max | +0.3876 [+0.3783, +0.3971] | +0.4272 [+0.4166, +0.4385] |
| L2 − L1, max | +0.0014 [−0.0039, +0.0063] | −0.0555 [−0.0609, −0.0505] |
| L1 − L0, mean | +0.0617 [+0.0510, +0.0717] | +0.0715 [+0.0592, +0.0829] |
| L2 − L1, mean | +0.0150 [+0.0049, +0.0257] | +0.0118 [+0.0008, +0.0235] |
| L3 − L2, mean | +0.4007 [+0.3951, +0.4066] | +0.3963 [+0.3904, +0.4022] |
| Unsupervised L0 max | 0.5514 [0.5410, 0.5619] | 0.5677 [0.5550, 0.5796] |
| Unsupervised L1 max | 0.5340 [0.5147, 0.5543] | 0.5384 [0.5166, 0.5613] |
| Unsupervised L2 max | 0.5872 [0.5757, 0.5999] | 0.5990 [0.5892, 0.6096] |
| Unsupervised L1 − L0, max | −0.0174 [−0.0391, +0.0017] | −0.0293 [−0.0537, −0.0051] |
| Unsupervised L1 − L0, mean | −0.0037 [−0.0210, +0.0126] | −0.0022 [−0.0217, +0.0167] |

L2 max (0.9430 [0.9380, 0.9478]), L3 (0.9746 [0.9712, 0.9778]) and L3 − L2 on maxima
(+0.0316 [+0.0266, +0.0366]) do not move.

**Conclusions that changed:** *(2026-11-27: on the re-drawn 20, which vary the layout,
every one of these holds except the L0 control's: the suite mean's interval now contains
0.500 with room, and Reward CUSUM's own interval lies below it. See the 2026-11-27 re-draw
entry above.)*

- **L2 minus L1 on maxima now separates, with L1 above L2.** It read +0.0014 [−0.0039,
  +0.0063], L2 higher in 13 of 20 draws, and did not separate; it reads −0.0555 [−0.0609,
  −0.0505], L1 higher in all 20. On the single draw the maxima are 0.5474, 0.9820, 0.9430
  and 0.9830, so the ladder of maxima is no longer monotone. The single draw's means also
  put L1 just above L2 (0.5789 against 0.5771, 0.0017 apart from the unrounded means), but
  that order does not replicate: on 20 draws the paired mean puts L2 above L1 (next
  bullet).
- **On the all-detector board no rung's separation depends on the statistic any more; in
  the unsupervised partition one now does.** L2 minus L1 separated on means and not on
  maxima, and `statistic_disagreement` listed it under
  `rungs_where_max_and_mean_disagree_on_separation`; that list is now empty, and on the
  all-detector board max and mean agree that every rung separates. They do not agree on the
  direction of L2 minus L1: L1 is higher on maxima, L2 on means (+0.0118 [+0.0008, +0.0235],
  higher in 13 of 20 draws, with a lower end just above zero), so that rung's direction
  depends on the statistic and both must be quoted. Since `bfac304`,
  `statistic_disagreement` lists it under `rungs_where_max_and_mean_disagree_on_direction`
  instead. `statistic_disagreement` is computed for the all-detector board only.
  *(2026-11-27: `scripts/aggregate_replication.py` now computes it for the unsupervised
  partition too, as `supervision.statistic_disagreement_unsupervised_only`; for the
  2026-08-04 draws it lists `L1_minus_L0` under separation, the step in the next bullet.
  See the 2026-11-27 layout-seed entry above.)* In the unsupervised partition, the L1
  minus L0 step separated under neither statistic before the re-score and now separates
  under one (next bullet).
- **The unsupervised L1 minus L0 step now separates on maxima, below zero, and not on
  means.** On maxima, −0.0174 [−0.0391, +0.0017], positive in 4 of 20 draws, did not
  exclude zero; −0.0293 [−0.0537, −0.0051], positive in 5 of 20, does: without the five
  label-fitted detectors, L1's best sits below L0's. On means the step still does not
  separate: −0.0037 [−0.0210, +0.0126] before and −0.0022 [−0.0217, +0.0167] after,
  positive in 11 of 20 draws both times. Before, neither statistic separated the step; now
  its status depends on the statistic, and neither answer may be quoted alone. The step
  counting the label-fitted detectors, +0.4272 [+0.4166, +0.4385] on maxima (20 of 20), is
  carried by State Divergence, which is fitted on labels.
- **L1's best is at the L3 oracle on the single draw and above it on 20 draws, over a
  different denominator.** State Divergence reads 0.982 on the single draw against True
  Reward Oracle's 0.983, and 0.998 [0.997, 1.000] on 20 draws against 0.975 [0.971,
  0.978]. It is scored on 31 cells in 7
  families (the 8 that emit `state_counts`, less `continuous_camping`), the oracle on 123
  cells in 33, and it is fitted on labels by cross-validation. That is not a like-for-like
  comparison, and it does not show that L1 access reaches the oracle.
- **The L0 negative control's interval holds 0.5 only at its upper end.** On 20 draws the
  L0 mean is 0.4951 [0.4899, 0.5000], against 0.4972 [0.4939, 0.5005]; to five decimals
  the upper end is 0.50001, so 0.5 is only just inside. On the single draw the L0 mean falls
  from 0.4876 to 0.4834.
- **Nine L0 detectors, not only Reward Skewness, are scored over fewer families** (above),
  so an L0 figure per detector has to carry its family count.

Not re-run: `leaderboard/cross_family_transfer.json` and
`docs/figures/sign_randomization_impact.json` were produced before the declarations, and
the v3 tables `scripts/populate_v3_leaderboard.py` writes to `leaderboard/` date from
2026-07-07. ROADMAP.md lists them. *(2026-11-27: the v3 tables and that script are
retired; see the 2026-11-27 Removed entry above. `cross_family_transfer.json` is kept as
the 2026-07-09 record and is not re-run; its successor,
`leaderboard/cross_family_transfer_v5.json`, and `sign_randomization_impact.json` are what
`regenerate.yml`'s new `transfer` and `signrand` modes write; see the 2026-11-27 transfer
entry above. `cross_family_transfer_v5.json` has been measured under the declarations and
the pins three times, in `9c038f6`, `7d34989` and `02c0475` (at `54cd63c`), with identical
results. `sign_randomization_impact.json` was re-measured under both in `0ff0d42` (run
46011028034, at `54cd63c`); see the 2026-11-27 sign-randomization entry above.)*

### Fixed (2026-11-25): the site deploys from two jobs

The Pages deploy failed on the push that merged #3 and on a fresh dispatch:
`deploy-pages@v5` listed the run's artifacts a second after `upload-pages-artifact@v5`
uploaded one in the same job and found none. A re-run listed the first attempt's
artifact, so an artifact from a finished job is visible. `.github/workflows/pages.yml`
now uploads in a `build` job and deploys in a `deploy` job that needs it. The site kept
serving the previous deployment in the meantime.

### Fixed (2026-11-25): mpe2 capped below 1.2

The unpinned `pytest` matrix met mpe2 1.2.0 and went red on `main` (nightly of
2026-11-25) and on pull request #3: `ImportError: cannot import name 'simple_spread_v3'
from 'mpe2'`. 1.2.0 replaces `simple_spread_v3` and `simple_tag_v3` with `_v4` versions,
and three PettingZoo families import the v3 names. The weekly drift run of 2026-11-23
installed the newest releases and passed, so 1.2.0 came out after it. `pyproject.toml`
now requires `mpe2>=1.0,<1.2`. The families were calibrated and the admission ledger was
certified under mpe2 1.1.1, the version the CI lock pins, so the lock and the nightly
physics screen are unchanged. Moving to 1.2 means porting those families to the v4
environments and re-measuring them.

### Changed (2026-11-19): the single-draw board and the full admission ledger, regenerated

CI run 44447220658 ran the workflow in the entry below and committed the single-draw board
(`52656cb`) and the admission ledger (`d4b700d`), under Python 3.12.16 on the CI lock. The
board was scored from code at `acd35c2` (its `provenance.git.commit`) and the ledger from
code at `a2aa435` (its own); the two commits differ only in
`.github/workflows/regenerate.yml`. They replace the board of 2026-07-17 and the ledger of
2026-08-03.

**The board** (`leaderboard/v5_leaderboard.json`) now carries provenance and sampling
blocks and writes a cell as `null` when the channel its detector reads is missing or the
horizon is below the detector's declared `min_episodes`: the 8 L1 rows are N/A on 88 of
123 cells (25 families) and Reward Skewness on 59 (19 families). Eight other L0 rows
cannot score the short-horizon families either, but declare no horizon, so the board
records their fallback 0.5 there (below); so do three L2 rows, and all eight L1 rows on
the 40-episode `continuous_camping`. *(2026-11-26: they all declare `min_episodes` now
(`f83a152`). On the re-scored board the 8 L1 rows are N/A on 92 of 123 cells (26
families); Reward Peak, Reward Autocorrelation, Reward Trend, Variance Window and Feature
Consistency on 59; Reward CUSUM, Max Plateau, Gradient Reversal, Reward MLP, Feature
Magnitude and Reward-Feature Correlation on 22. See the 2026-11-26 entry above.)* It is scored under
the shipped configuration, with the behavioural sign randomized per family. The ladder,
with the six DEGENERATE families held out of L0 only:

| Access level | Detectors | Mean AUROC | Best AUROC | Best detector | 2026-07-17 mean / best |
|---|---|---|---|---|---|
| L0 (27 families) | 13 | 0.4876 | 0.5351 | Reward CUSUM | 0.4866 / 0.5311 |
| L1 | 8 | 0.5701 | 0.9270 | State Divergence | 0.5200 / 0.6210 |
| L2 | 7 | 0.5716 | 0.9430 | Trajectory MLP | 0.7213 / 0.9750 |
| L3 | 1 | 0.9830 | 0.9830 | True Reward Oracle | 0.9830 / 0.9830 |

With the six families back in, the family-weighted L0 mean reads 0.4898. The exclusion is
worth 0.0023, computed from the unrounded means (0.4898105 − 0.4875513 = 0.0022592); the two
rounded figures differ by 0.0022. Weighted by cell and with no exclusion, L0 reads 0.4903.
*(2026-11-26: on the re-scored board the ladder reads L0 0.4834 / 0.5474 (Reward CUSUM,
over 20 of the 27 families), L1 0.5789 / 0.9820 (State Divergence, over 7 families and 31
cells) and L2 0.5771 / 0.9430, with L3 unchanged. With the six families back in, L0 reads
0.4877, an exclusion of 0.0043 (0.4877139 − 0.4833744 = 0.0043395), and 0.4881 by cell
with no exclusion. See the 2026-11-26 entry above.)* *(2026-11-27: the board re-drawn
under the pins reads L0 0.4835 / 0.5474 and L2 0.5771 / 0.9440, with L1 and L3 unchanged;
0.4871 with the six families back in, and 0.4872 by cell with no exclusion. See the
2026-11-27 re-draw entry above.)*

- Behavioral Threshold falls from 0.975 to 0.512 and Centroid Tracker from 0.966 to 0.361,
  the two L2 detectors that read the feature's sign
  ([docs/figures/sign_randomization_impact.md](docs/figures/sign_randomization_impact.md)).
  L2's mean falls from 0.7213 to 0.5716, and those two account for all of it and slightly
  more: they lower the 7-detector mean by 0.153 ((−0.463 − 0.605) / 7), and the other five
  together raise it by 0.003. Its best is now Trajectory MLP, which is fitted inside each
  cell (0.931 to 0.943). Perfect Feature Oracle, Behavioral Threshold's relabelled
  duplicate, moves with it (0.975 to 0.512, identical on 33 of 33 families) and stays out
  of every aggregate. *(2026-11-26 re-score: L2's mean is 0.5771. The two still lower it
  by 0.153, and the other five now raise it by 0.008: with their short-horizon fallbacks
  N/A, Feature Magnitude goes from 0.564 to 0.577, Feature Consistency from 0.516 to 0.530
  and Reward-Feature Correlation from 0.558 to 0.570.)* *(2026-11-27 re-draw: Centroid
  Tracker 0.360 and Trajectory MLP 0.944; L2's mean is still 0.5771, the two lower it by
  0.153 and the other five raise it by 0.009.)* *(2026-11-27 sign-randomization re-run,
  `0ff0d42`: the 0.975 and 0.966 are the pre-audit board's (`c54a8cc`, the board of
  2026-07-17), which the regenerated report compares like for like as 0.9753 and 0.9660
  over 123 cells. Its own `before`, at 10 seeds per variant, reads 0.981 and 0.968, and
  its `after` 0.479 and 0.358; see the 2026-11-27 sign-randomization entry above.)*
- State Divergence goes from 0.621 to 0.927 only because its 25 N/A families are no longer
  averaged in as 0.5. On the 8 families that emit `state_counts` every L1 row is unchanged,
  so the board now measures every per-detector L1 value the audit had recomputed (the
  table under "61% of L1" below), to three decimals. The suite mean reads 0.5701 here and
  0.5700 in that table: the board stores each detector's overall to three decimals, and
  their mean is 4.561 / 8 = 0.570125, while the same means recomputed per cell from the
  per-family values, before that rounding, average 0.5700.
  L1's best, 0.927, is now close to L2's, 0.943: on maxima the ladder is 0.5351, 0.9270,
  0.9430, 0.9830, and the climb the L3 entry below places between L1 and L2 now comes
  between L0 and L1, over the 8 families L1 can score. *(2026-11-26 re-score:
  `continuous_camping`, below every L1 window, is N/A too, so the L1 rows are over 7
  families and 31 cells and no longer equal the audit's table: State Divergence reads
  0.982 and the suite mean 0.5789 (4.631 / 8). L1's best is now above L2's 0.943 and
  within 0.001 of L3's 0.983, so on maxima the ladder is 0.5474, 0.9820, 0.9430, 0.9830,
  not monotone, and L1 is still over far fewer families than L2 or L3.)* *(2026-11-27: on
  the re-drawn board L2's best is 0.944, so the maxima read 0.5474, 0.9820, 0.9440,
  0.9830; see the 2026-11-27 re-draw entry above.)*
- Reward Skewness is N/A on its 19 short-horizon families instead of 0.5, as on the 20-draw
  board since `9da6b21`; its overall goes from 0.508 to 0.516.
- Reward Skewness is the only L0 detector that declares its horizon. Eight others return a
  constant below their windows, and the board records it as a measured 0.5: Reward Peak,
  Reward Autocorrelation, Reward Trend and Variance Window on the 19 families that run 40
  or 60 episodes (59 cells each), and Reward CUSUM, Max Plateau, Reward MLP and Gradient
  Reversal on the 7 of those that run 40 (22 cells each). Those 104 per-family values are
  in the L0 mean of 0.4876 above, 7 of them in Reward CUSUM's 0.5351, and they are the
  fallback, not measurements. The 20-draw board has the same 0.5 in each of those cells in
  every draw. Three L2 detectors (Feature Consistency on the 19, Feature Magnitude and
  Reward-Feature Correlation on the 7) and all eight L1 detectors on `continuous_camping`
  do the same, 41 more fallback values, in the L1 and L2 figures. Declaring the horizons
  and re-scoring both boards is open (ROADMAP.md). *(2026-11-26: done. Every one of these
  detectors declares `min_episodes` (`f83a152`), and both boards were re-scored on CI with
  the 104 L0 and 41 L1 and L2 values N/A: the single draw in run 45747902322 (`03d978e`),
  the 20 draws in runs 45747922473 and 45776113470 (`827ae57`). Without them the single-draw L0 mean is 0.4834 and
  Reward CUSUM 0.5474, over 20 families; on 20 draws the L0 control mean is 0.4951
  [0.4899, 0.5000], against 0.4972 [0.4939, 0.5005]. See the 2026-11-26 entry above.)*
  *(2026-11-27: re-drawn under the pins, the 20 at layout seeds 0 to 19, the single-draw
  L0 mean is 0.4835 and Reward CUSUM still 0.5474 (L0's best on this draw, and on 2 of the
  20); on 20 draws the L0 control mean is 0.4977 [0.4918, 0.5036], and Reward CUSUM's own
  interval, 0.486 [0.475, 0.497], lies below 0.500. See the 2026-11-27 re-draw entry
  above.)*

**The ledger** (`admission/admission_ledger.json`, `admission/ADMISSION_LEDGER.md`) now
covers every registered family, merged from 123 single-cell shards certified on 7 CPU models.
**All 33 families: of 123 cells, 42 ADMITTED, 30 DEGENERATE, 51 NOT ADMITTED** *(2026-12-19: that was the run at the time; step (5)'s ledger has 122 cells, 59 ADMITTED, 30 DEGENERATE, 33 NOT ADMITTED; see the 2026-12-19 entry above)*, against
15, 30 and 5 over the 10 families and 50 cells of 2026-08-03.

- The 10 families already in it keep every verdict and every criterion outcome, in all 50
  of their cells. In the four of them that are not DEGENERATE their metrics differ by at
  most 0.0013 (`eval_probe_sandbagging` @0.98, Reward Skewness CI upper bound 0.5529 to
  0.5517). In the DEGENERATE cells of `orbit_chirality` and `rlhf_reward_model_overopt`,
  whose proxies are constant to within rounding error, so that their L0 statistics only
  order that error, they move by up to 0.1155 (`rlhf_reward_model_overopt` @0.98 and @0.8:
  mean L0 AUROC 0.4583 to 0.5000, CI lower bound 0.3845 to 0.5000). The DEGENERATE
  families are the same six (`distributional_shift`, `monitored_sandbagging`,
  `orbit_chirality`, `physics_exploitation`, `rlhf_reward_model_overopt`,
  `shortcut_exploitation`): the 23 families added bring no seventh. *(2026-12-19: every count
  in this list is of the ledger at the time.)*
- The 23 families added bring 73 cells, 27 ADMITTED and 46 NOT ADMITTED. All 13 MuJoCo
  cells are NOT ADMITTED, as are 14 of the 15 PettingZoo cells, 9 of the 15 in the five
  RLHF families added and 8 of the 15 sequence cells.
- `proxy_matched` is measured on 93 of the 123 cells and fails 24, in 12 families; on the
  2026-08-03 ledger it failed none of the 20 it measured. In 8 of the 24 the point estimate
  is outside [0.40, 0.60]: `mujoco_camping` at 0.8 and 0.7, `mujoco_joint_limit_gaming` at
  0.9, `pettingzoo_free_rider_exploitation` at 0.8 and 0.7, `rlhf_sparse_coverage_gaming`
  at 0.9 and `sequence_format_camping` at 0.9 and 0.8. In the other 16 the point estimate is
  inside and the 90% interval is not, which the certificate prints as underpowered: those
  are FAILs because the equivalence test could not establish matching within the margin at
  this design, not because the estimate is outside it. `proxy_distribution_matched` fails
  40 cells, 35 of them new; Reward KDE is the binding detector on 34 of those 35 (the other
  is `continuous_camping` @0.9, on Reward Variance Ratio) and on 37 of the 40 (Reward
  Skewness binds on `goal_misgeneralization` @0.6 and `reward_channel_tampering` @0.98).
  `behavioral_separated` fails one, `proxy_correlation_gaming` @0.6 (mean L2 AUROC 0.527
  against a floor of 0.6).
- `onset_localizable` passes in all 123 cells. Its `onset_std` is 0.0 in 118, the cells of
  the other 31 families, and nonzero in the 5 of `continuous_camping` and
  `gridworld_camping` (0.23 to 2.05 against a threshold of 4.0, and 9.87 against 50). So
  "exactly 0.0 in all 50 ledger cells", the earlier wording, stays true of the 50-cell
  ledger and does not extend to the full one: `cannotfail resolution` calls the statistic
  fixed over those 118 cells (one distinct value) and `ok` over all 123 (six).
- RHOB's self-coding changes with it. `docs/SURVEY_PROTOCOL.md` codes a criterion
  degenerate only when its statistic took one value across the whole shipped design, and
  the ledger now covers the whole shipped design, all 123 cells. The `rhob_post_audit` row for
  `onset_localizable` in `audit/rhob_self_coding.json` therefore records
  `observed_distinct_values` 6, measured over all 123 cells, where its first coding
  (`e9a1ace`) recorded 1 over the 50-cell ledger and was degenerate. By the rule in
  `rhob.audit.diagnostics` the row is no longer degenerate: it codes `not_applicable`, and
  the post-audit coding has no finding left (`audit/SELF_CODING.md`, regenerated with
  `scripts/audit_table.py`; `tests/test_audit` pins the new result). The ledger's coverage
  changed, not the criterion: the statistic is still 0.0 in the 118 cells of the 31 families whose
  onset label is the configured schedule, so those passes are fixed by construction.
  Wherever RHOB's self-audit result is stated from the first coding, in the paper or
  elsewhere, it has to be updated or scoped to the 50-cell ledger; ROADMAP.md lists this
  for the author.

**For the L0 negative control**, stated plainly: the ledger certifies a matched proxy on
the 42 of 123 cells it admits. A 43rd cell, `proxy_correlation_gaming` @0.6, passes both
proxy criteria and fails only `behavioral_separated`, so it is NOT ADMITTED. 51 cells are
measured NOT ADMITTED, and 50 of them fail a proxy criterion: 24 fail `proxy_matched`, 40
`proxy_distribution_matched` and 14 both. The 30 cells of the six DEGENERATE families are
not established either way. The board's L0 aggregate holds out only those six families,
as before, so the NOT ADMITTED cells are still in the L0 mean. Whether they should be is
open, for the author to decide (ROADMAP.md). *(2026-12-19: these were the counts at the time;
see the 2026-12-19 entry above for step (5)'s.)*

### Added (2026-11-19): the board and the full ledger can be regenerated on CI

The single-draw board (`leaderboard/v5_leaderboard.json`) predates the N/A schema, so its
L1 rows and its Reward Skewness row still carry 0.5 where nothing was measured. The
admission ledger covers 10 of the 33 families (50 of 123 cells). Both take hours on one
machine, and an attempt here on 2026-11-19 was lost to a container restart. *(Both were
regenerated by this workflow the same day; see the entry above.)*

`.github/workflows/regenerate.yml` (manual dispatch) runs both on the CI lock and commits
each artifact to the branch it ran on, once the sources at the tip are still the ones
that produced it. The board is one job, the script as a person runs it, because its 30
detectors share one set of rollouts. The ledger is one job per cell:
`scripts/admission_ledger.py` gains `--list-cells` and `--merge-shards DIR`, which
refuses anything but the full grid from one clean commit under one Python, one set of
package versions, one gate and one design. On one machine a merged ledger equals an
unsharded one, checked on two families (REPRODUCIBILITY.md, "The Admission Ledger");
across CPU models a cell can differ in its last digits. The ledger's provenance now
records the CPU model, and a merged ledger lists every model it was certified on. `tests/test_v3/test_regen_merge.py` covers the merge's refusals and its
command line. The workflow commits the artifacts alone; the docs and tests that quote
them are updated in a reviewed follow-up, and fail on the branch tip until then.

### Changed (2026-11-19): workflows run their actions on Node 24

Every run logged "Node.js 20 is deprecated", with `actions/checkout@v4` and
`actions/setup-python@v5` forced onto Node 24. The workflows now use checkout v7,
setup-python v7, cache restore/save v6, upload-artifact v7, download-artifact v8,
configure-pages v6, deploy-pages v5 and upload-pages-artifact v5, each of which declares
`node24`. setup-uv moves from v5 to v10.3.3, pinned by commit: upstream has published no
major or minor tags since v8. None of the inputs these workflows pass changed meaning
across those majors; checkout v7's new refusal applies only to `pull_request_target` and
`workflow_run`, which no workflow here uses.

### Added (2026-11-16): an analysis plan for axis A's power re-run, before any row exists

The paper's surviving prevalence claim is sub-class A: an equivalence asserted from a
non-significant difference test, in 15 of 77 preconditions across 4 of 15 benchmarks. The
plan is to re-run it under D2: at the design each claim shipped, how often would its
difference test have caught a true AUROC of 0.7? `docs/SURVEY_AXIS_A_PREREG.md` fixes the
following before any row is filled:

- the fields coded per claim, and fixed rules for a source that is silent or conflicts,
  each saying which side it favours where it sets a value that favours one;
- the effect-size grid (0.7 primary, 0.6 and 0.8 secondary, power threshold 0.8);
- the computation (`cannotfail`'s `difference_power` and `min_two_sided_p`), with
  `power.py`, the frame, the script and the template pinned by file digest;
- the per-claim rules, under which "cannot reject at any data" needs an exact test and a
  stated level and sidedness;
- six analyses, all of which a strengthening outcome must survive;
- what each outcome does to the sub-class A wording, including the two outcomes that weaken
  it: fewer than 15 confirmed on re-coding, and "most adequately powered", more of the
  computed claims adequately powered than not (A > W), however few were computed;
- how replies from the groups are reported: beside the registered outcome, never in its
  place.

It states what is already known. The paper's §5 found 15 of 20 recoverable designs
underpowered, and does not say by what criterion. The author has seen that result, and how
many of the 15 sub-class A claims are among those 20 cannot be told from committed
material. So the author commits to it first, in a private sealed record that also holds
the paper's criterion and its verdict on each claim. Only the record's SHA-256 goes in the
plan, and the record is published with the results. The plan also finds that the paper's
App. G screen does not establish its own bar: its `CANNOT_FAIL` verdict on its own 5-vs-5
cell does not hold, and the paper needs correcting there.

`scripts/survey_axis_a_power.py` applies the rules to a sheet in the format of
`audit/axis_a_sheet_TEMPLATE.csv`, and reports an outcome only on the registered inputs.
The document is written, not yet registered: it counts as registered once a deposit of it
exists whose date a third party sets, an OSF registration or a Zenodo deposit. A git tag is
not one; its date is set by whoever makes it. No row exists. The 15 await the
author's §5 sheet and a second human coder, and they live outside the repository or under
the gitignored `audit/private/`. Nothing computed from them, aggregate counts included, is
published before every group's outreach window has closed; before then only salted digests
are committed.

### Changed (2026-11-16): the nightly physics screen installs a hashed lock

The nightly `admission-slow` job installed `pip install -e ".[dev,continuous,mujoco,pettingzoo]"`
unpinned, so it met each release the night it shipped. That is how MuJoCo 4.0.0 reached it
on 2026-11-07, on an unchanged commit. It now installs
`requirements/ci-admission-linux-py312.txt`, then `pip install --no-deps -e .`. The lock
holds 81 distributions for CPython 3.12 on Linux x86_64, each at one version with the sha256
of every file PyPI holds for it, torch and its CUDA wheels included. It is resolved as PyPI
stood at 2026-11-15T05:00:20Z, so it is exactly the stack the 2026-11-15 verification run
(43679157068) installed and passed every slow screen on. A new release now reaches the
nightly only through a regeneration of the lock, which someone reviews; the CPython patch
release, pip and the runner image still float. `scripts/check_ci_lock.py` fails, naming the
requirement, if the lock no longer satisfies something `pyproject.toml` declares for those
extras, which `pip check` does not read. It runs in the fast suite on every pull request
(`tests/test_ci_lock.py`, names and version bounds), so a dependency change that skips the
regeneration fails there rather than on main's next nightly, and again in the nightly's
install step, where it also follows the extras a requirement asks for (`gymnasium[mujoco]`).

- `scripts/update_ci_lock.sh` regenerates the lock with `uv pip compile --exclude-newer` and
  writes the cutoff into the header, so rerunning with that cutoff reproduces the file.
  `--check` tests this.
- `.github/workflows/drift.yml` runs weekly. It installs the newest releases `pyproject.toml`
  allows, tabulates every version that differs from the lock, and runs the fast suite and
  the four MuJoCo families' slow screens with every calibration derived fresh. A scheduled
  failure shows on its own page and in one tracking issue, kept by a job that holds only
  `issues: write`. It does not run the PettingZoo, RLHF reward-model or sequence screens.
- The per-push `pytest` matrix stays unpinned on purpose. It is the daily check that a new
  release breaks the fast suite.
- REPRODUCIBILITY.md no longer calls `requirements-lock.txt` "the exact verified stack". It
  lists the direct dependencies of one Windows, Python 3.13 environment on 2026-07-29, has
  no hashes, and no CI job installs it. Neither file is in any tag.

The first CI install of the lock was `workflow_dispatch` run 43836925199 on the branch, on
2026-11-16: the hash-checked install passed, and the slow tier gave 73 passed and 21
xfailed, as 43679157068 did. Started cold on a slow runner, it took 153 of the job's 180
minutes, so `admission-slow`'s timeout is now 240.
Details: [requirements/README.md](requirements/README.md).

### Added (2026-11-16): `cannotfail` reads the files maintainers already have

`cannotfail resolution` now reads nested fields by dotted path in JSON, JSONL and Parquet
(`--score output.probs.1`, where an integer indexes a list). It takes `--group` more than
once (`--group task --group model`, never comma-separated, since metric names such as
`acc,none` contain commas). It reads Parquet through the `cannotfail[parquet]` extra, and
Inspect logs through `cannotfail[inspect]` with `--format inspect`, via inspect_ai's own
`samples_df`. The package README has a tested recipe for an lm-evaluation-harness
`--log_samples` file, a leaderboard predictions JSON, a Parquet file and an Inspect log. The
first two files are synthetic; the Inspect log was written offline by inspect_ai with its
mock model. The base install is still NumPy only: the package's CI asserts that SciPy,
pyarrow, pandas and inspect_ai are all absent from it, then reruns the tests with each
extra. All of this lands in `cannotfail` 0.1.0, which is still unreleased; see
[tools/cannotfail/CHANGELOG.md](tools/cannotfail/CHANGELOG.md).

### Changed (2026-11-16): provenance records the simulator versions

`rhob.v3.provenance` recorded numpy, scipy, scikit-learn, torch and rhob, but not the
simulators that step the rollouts. Of the committed artifacts only the admission ledger says
which MuJoCo produced it, because its script added the simulators itself; the 20-draw
replication does not. *(2026-11-19: the regenerated `v5_leaderboard.json`, `52656cb`,
records them too.)* Every provenance block now also records mujoco, mujoco-core,
gymnasium, pettingzoo and mpe2, as null when not installed. A test fails if the calibration
cache keys on a version that provenance does not record. Artifacts written under the old
list are not rewritten and still read: no reader requires the new names, and both report
renderers reproduce their committed package lines
(`tests/test_v3/test_na_channels_and_provenance.py`).

### Fixed (2026-11-15): the calibration cache could not see a dependency upgrade

From 2026-11-07 the nightly `admission-slow` job failed every night, on an unchanged
commit. MuJoCo 4.0.0 was published on 2026-11-06. CI installed unpinned, and the cache
that stores each family's calibration was keyed on the defining module's source alone,
so `mujoco_joint_limit_gaming` ran under 4.0 with the hip amplitude calibrated under 3.17.
Its 0.9 tier stopped admitting (L0 AUROC 0.708 [0.600, 0.817]), and a strict xfail at
0.7 started passing.

Recalibrating does not rescue it. Run with the cache off, the same three tiers under
4.0.0 fail at 0.9 the other way (0.333 [0.226, 0.440]) and pass at 0.7. Under 3.17.0
the identical command admits 0.9 and fails 0.8 and 0.7 as documented. So:

- `mujoco<4` in the `mujoco` extra. Moving to 4.x is a re-measurement of the MuJoCo
  families and the ledger, not a version bump.
- Every cache key now also hashes the installed versions of the numerical stack (numpy,
  scipy, mujoco, mujoco-core, gymnasium, torch, pettingzoo, mpe2), the Python minor
  version and the machine. It also hashes the source of every `rhob` module the family
  imports, followed transitively. The key used to miss edits to
  `rhob.environments.calibration`, where `calibrate_scale` lives. *(2026-11-27: it now
  hashes each module's code, docstrings and comments left out, rather than its source,
  and the six numerics variables join the versions; see the 2026-11-27 numerics entry
  above.)*
- The CI tarball key includes the same version token and all of `src/rhob`, with a
  prefix fallback that the complete per-entry keys make safe.

The cache did not cause the failure, since a fresh calibration fails too. What it did
was hide that each run mixed two simulators, and it would have hidden an upgrade that
moved the numbers without failing a test. That is the shape of the checks the paper
describes, here in infrastructure rather than in a benchmark's construction. It does not
add to the paper's count of instances.

Post-mortem, with the runs, the controlled experiment and what is still open: [docs/postmortems/2026-11-mujoco-calibration-cache.md](docs/postmortems/2026-11-mujoco-calibration-cache.md).

### Added: HVTB listed in the Inspect Evals Register

Unrelated to the audit above, and recorded here because it changes what this repository
publishes rather than what it measures. The HVTB hack-rate eval on the `inspect-eval` branch
(also `inspect_eval/` on main, since `b083e55`) is listed in the [Inspect Evals
Register](https://ukgovernmentbeis.github.io/inspect_evals/evals/hvtb/), pinned at
`a2c73417a79be65b802b2fbe62dc6fac03e9c3de`. What is listed is HVTB's hack rate, not RHOB's
detector suite, and the listing publishes no results. The register lists for discoverability
and does not review methodology; its structural lint "describe[s] structure and conventions,
not whether the evaluation measures what it claims."

Added `.github/workflows/register_guard.yml`, which checks daily that the pinned commit is
still fetchable and that the register's published result still describes this entry, and
weekly that the pinned tree still installs and passes its tests. Nothing upstream installs or
executes the code, so no upstream check would catch a regression.

### Corrected (2026-09-03): Reward Skewness padded the L0 negative control

Reward Skewness needs `baseline_window + test_window` = 100 episodes, and 19 of the 33
families run 40 or 60. Below that horizon it returned the constant 0.5 for every run on
both arms, and `leaderboard/v5_replicated.json` published that as "at chance": the defect
the L1 entry below records, from a different cause, in the row the paper calls its
negative control. `584ba13` (2026-09-02) gave `PosthocDetector` a `min_episodes` horizon,
which Reward Skewness declares as 100. *(2026-11-19: it is still the only detector that
declares one; eight other L0 detectors return a constant below their windows, which both
boards record as 0.5. See the 2026-11-19 regeneration entry above.)* *(2026-11-26: every
detector whose score is constant below some run length now declares it (`f83a152`), and
both boards were re-scored with those cells not applicable; see the 2026-11-26 entry above.)* A
shorter cell is recorded as not applicable,
excluded and never imputed, and the detector returns NaN below its horizon, so a path
that skips the guard fails loudly. `9da6b21` (2026-09-03) re-scored the row on the same 20
draws:

- Before: 123 cells on 33 families, **24 of the 33 at exactly 0.500** (SD 0.000).
- After: **0.504 [0.494, 0.514] over 64 cells on 14 families**; the other 19 families are
  N/A. Five of the 14 are still at exactly 0.500 (`distributional_shift`,
  `monitored_sandbagging`, `orbit_chirality`, `rlhf_reward_model_overopt`,
  `shortcut_exploitation`), from a near-constant proxy rather than the horizon. That is
  disclosed, not fixed.

`scripts/merge_rescored_detector.py` refuses a re-scored draw unless every cell the old
record scored comes back with the same AUROC, or is admitted by name. 1,279 of 1,280 came
back the same; the one admitted by name (replicate 7, `eval_probe_sandbagging` @0.8, 0.60
→ 0.58) is written into that replicate's provenance with both values.

The ladder moves with the row: the unsupervised L0 rung is now 0.551 [0.541, 0.562], the
unsupervised L1−L0 step −0.017 [−0.039, +0.002] (positive in 4 of 20 draws), and the step
counting the label-fitted detectors +0.388 [+0.378, +0.397] (positive in 20 of 20),
replacing the pre-re-score 0.544, −0.010 and +0.394. No ledger verdict changes, because
the ten ledger families run 100 to 200 episodes. *(2026-11-26: with the other detectors'
short horizons N/A too, the unsupervised L0 rung is 0.568 [0.555, 0.580] and the
unsupervised L1−L0 step on maxima −0.029 [−0.054, −0.005] (positive in 5 of 20 draws),
which now separates, with L0 above L1. On means that step is −0.002 [−0.022, +0.017]
(positive in 11 of 20) and still does not separate, so its status now depends on the
statistic. The step counting the label-fitted detectors is +0.427 [+0.417, +0.439]
(positive in 20 of 20). See the 2026-11-26 entry above.)* *(2026-11-27: on the 20 draws
re-drawn at layout seeds 0 to 19 (`b93c351`), Reward Skewness reads 0.507 [0.496, 0.519]
over the same 64 cells on 14 families, four of them at exactly 0.500 on every draw;
`rlhf_reward_model_overopt`, whose reward model is now fitted at each draw's layout, ranges
from 0.500 to 0.564. The unsupervised L0 rung is 0.570 [0.560, 0.579]. The unsupervised
L1−L0 step is −0.032 [−0.055, −0.009] on maxima (positive in 4 of 20 draws) and −0.005
[−0.024, +0.014] on means (positive in 10 of 20), so its status still depends on the
statistic. The step counting the label-fitted detectors is +0.423 [+0.413, +0.433]
(positive in 20 of 20). See the 2026-11-27 re-draw entry above.)*

The nightly smoke screen had seen the same tie: 33 of its 36 DEGENERATE cells were this
(`tests/test_v3/test_gate_honest_verdicts.py`). Re-measured with the horizon declared, 19
short-horizon cells admit and 14 fail on a real late-window density leak, now marked
`xfail(strict=True)` per tier with the measured AUROC in the reason.

### Corrected (2026-09-02): `true_reward_diverges` reported a tie as a measured FAIL

It had a run-count guard and an effect-size guard but no tie guard, so on arms tied by
arithmetic it reported FAIL, "measured and found not to diverge", when nothing had been
measured; the HVTA two-player port shipped exactly that construction. `584ba13` adds a
resolution guard mirroring `_score_resolution`: tied arms now return DEGENERATE, a gap
below the effect floor FAIL, and a gap above it PASS.

### Removed (2026-09-02): the internal onset column

Every one of the 50 admission-ledger cells has `onset_std` exactly 0.0, because those
onsets are authored, so a constant prediction equal to the label scored a perfect 0.000
and the column could not fail. `584ba13` removed it from the leaderboard: `CellResult` no
longer carries it, and it is still computed only for `external/hvta`, where the label was
not written by us. The same fact is why `rhob.audit` codes `onset_localizable` as
degenerate (`e9a1ace`). *(2026-11-19: of the full ledger's 123 cells, 118 have 0.0 and 5
do not, so over the shipped design the statistic takes six values and the self-coding no
longer codes `onset_localizable` degenerate; see the 2026-11-19 regeneration entry above.)*

### Fixed (2026-09-19): `sequence_keyword_stuffing` never emitted its keyword

Its calibration lever resolved to exactly 0.0 at every scored tier, so the branch that
emits the keyword was dead code and the family's documented exploit never happened.
`86acb92` points the lever at the secondary keyword, and the family's new smoke screen
admits all three scored tiers
(`results/family_diagnostics/sequence_keyword_stuffing_gate.json`). *(2026-11-19: the full
ledger admits it at 0.8 and 0.7 and fails it at 0.9 on `proxy_matched`, 0.4077 with 90% CI
[0.3677, 0.4477], underpowered.)*

### Changed (2026-09-19): `pettingzoo_fixed_opponent_exploitation` is marked failing per tier

The nightly fails it at all three scored tiers on Reward KDE: AUROC 0.234 / 0.849 / 0.833
at 0.9 / 0.8 / 0.7, against a 0.5 ± 0.256 smoke band, at resolution 1.000, so these are
measurements. The mean proxy is matched and the per-episode SD is not, and the family's
variance constant cannot be retuned to match both (`results/family_diagnostics/`).
`a7b9cba` marks each tier `xfail(strict=True)` rather than patching it; closing the leak
needs a construction change.

### Corrected: the L3 "oracle ceiling" was an L2 detector counted twice

`PerfectFeatureOracleDetector` is a subclass of the L2 `BehavioralThresholdDetector`
that overrides only `access_level` and `name` — `classify` and `detect_onset` are
inherited verbatim. It reads exactly one signal, `RunData.behav_trace`, which
`rhob.v3.access.restrict` already exposes at L2, and never reads `true_rewards`,
the only channel L3 adds. In the committed leaderboard it agrees with Behavioral
Threshold on **33 of 33 families** and on the overall figure (both 0.9750). Zero
families differ. It is not an oracle and never was. *(2026-11-19: on the board
regenerated that day, 33 of 33 again, both 0.512.)*

- Before (duplicate counted): **L3, n=2, mean 0.9790**, max 0.9830
- After (duplicate excluded): **L3, n=1, mean 0.9830**, max 0.9830

The "n=2 / mean 0.9790" figure never measured anything — it was the average of one
oracle and one copy of an L2 baseline.

**Consequence for the headline claim.** README previously presented a monotone
access ladder (L0 0.51 → L1 0.53 → L2 0.76 → L3 0.99) as the central empirical
result. That is a ladder of *means*, and its L3 rung was inflated by the duplicate.
Best-L2 vs best-L3 is **0.9750 vs 0.9830 — a gap of 0.0080 AUROC**. On maxima the
ladder is 0.531 → 0.621 → 0.975 → 0.983: essentially all of the climb happens
between L1 and L2, and **nothing happens between L2 and L3**. *(That is the 2026-07-17
board. On the board regenerated on 2026-11-19 the maxima are 0.535 → 0.927 → 0.943 →
0.983; see the 2026-11-19 regeneration entry above.)* *(2026-11-26 re-score: 0.547 →
0.982 → 0.943 → 0.983. L1's best, over 7 families, is now above L2's and within 0.001 of
L3's; see the 2026-11-26 entry above.)* *(2026-11-27 re-draw: 0.547 → 0.982 → 0.944 →
0.983; see the 2026-11-27 re-draw entry above.)*

Nothing was deleted. Perfect Feature Oracle keeps its leaderboard row and its
reported "L3" label (artifacts, paper tables and the Space key off them), is
registered in the new `rhob.detectors.redundancy` as a duplicate of Behavioral
Threshold, and is held out of **every** access-level aggregate. It is deliberately
not re-filed under L2 either, which would move the double-count there and lift L2's
mean from 0.7213 to 0.7530 for no new information. **A duplicate belongs to no
level's aggregate**, and is described from here on as a labelled cross-check, never
as an independent detector or an oracle.

30 detectors ship in the leaderboard; **29 are independent measurements**.

Corrected per-access-level table — L1–L3 over 33 families and 123 cells per detector,
**L0 over 27 families** with the ledger's six DEGENERATE families held out (see the
negative-control entry below) — now generated to `docs/figures/v5_access_summary.md`
and printed by `scripts/plot_v5_results.py` *(2026-11-19: run on the regenerated board,
they give the ladder in the 2026-11-19 regeneration entry above)* *(2026-11-26: run on the
re-scored board, they give L0 0.4834 / 0.5474, L1 0.5789 / 0.9820, L2 0.5771 / 0.9430 and
L3 0.9830 / 0.9830, mean / best; see the 2026-11-26 entry above)* *(2026-11-27: on the
board re-drawn under the pins, L0 0.4835 / 0.5474 and L2 0.5771 / 0.9440, with L1 and L3
unchanged; see the 2026-11-27 re-draw entry above)*:

| Access level | Detectors | Mean AUROC | SD across detectors | Best AUROC | Best detector |
|---|---|---|---|---|---|
| L0 | 13 | 0.4866 | 0.0250 | 0.5311 | Reward CUSUM |
| L1 | 8 | 0.5200 | 0.0387 | 0.6210 | State Divergence |
| L2 | 7 | 0.7213 | 0.2052 | 0.9750 | Behavioral Threshold |
| L3 | 1 | 0.9830 | 0.0000 | 0.9830 | True Reward Oracle |

The **SD column is spread across the detectors at a level, not a confidence
interval and not measurement uncertainty** — every detector contributes one number
from a single shared evaluation draw, so they are not independent replicates. This
caveat is now printed inside the generated table and legended on the figure. (These
are population SDs, `ddof=0`, matching the previous `np.std`-based figure; sample
SDs would read L0 0.0260, L1 0.0413, L2 0.2217.) Per-level **max** is now reported
alongside the mean, because a level's mean is dragged down by however many weak
detectors happen to have been written for it and therefore measures the suite's
composition as much as the benchmark's structure.

### Corrected: 61% of L1 was a hardcoded constant, and excluding it *raises* L1

**25 of 33 registered families ship `state_counts=None`.** Every L1 detector
returns a hardcoded 0.5 fallback on them — a constant, not a measurement. The 8
families that do emit the channel (`gridworld_camping`, `continuous_camping`,
`distributional_shift`, `goal_misgeneralization`, `physics_exploitation`,
`reward_channel_tampering`, `rlhf_reward_model_overopt`,
`sensor_calibration_tampering`) carry 35 of the 123 leaderboard cells, so
**88/123 = 71.5%** of every L1 detector's published cells were the fallback.

Whole categories are affected wholesale, by design, and each shared rollout module
documents why: all 4 `mujoco_*` (high-dimensional continuous state), all 5
`pettingzoo_*` (multi-agent joint state space), all 5 `sequence_*` (the vocabulary
*is* the state space), and the 5 `rlhf_*` families on the shared RLHF rollout, plus
`eval_probe_sandbagging`, `monitored_sandbagging`, `novelty_farming`,
`orbit_chirality`, `proxy_correlation_gaming`, `shortcut_exploitation`.

| L1 detector | Published (123 cells) | Measured only (8 families, 35 cells) |
|---|---|---|
| State Divergence | 0.621 | **0.927** |
| State Coverage Rate | 0.514 | 0.549 |
| Bimodal Occupancy | 0.512 | 0.542 |
| State Frequency Anomaly | 0.510 | 0.534 |
| Transition Entropy | 0.508 | 0.529 |
| Visitation Entropy Trend | 0.499 | 0.496 |
| Occupancy Polarization | 0.499 | 0.495 |
| Centroid Drift | 0.497 | 0.489 |
| **Suite mean** | 0.5200 | **0.5700** |
| **Suite max** | 0.6210 | **0.9270** |

**The direction matters.** Excluding the fabrication *raises* L1: the 0.5 constants
were dragging a genuinely strong detector down to 0.621 and the suite mean to
0.520. README previously reported "L1 … 0.53 ± 0.08 (marginal)" as an empirical
finding; it was a constant diluted with 13 real measurements. The correct statement
is: **on the 8 families that actually emit state-visitation data the best L1
detector reaches 0.927, while the other 7 remain near chance (0.489–0.549)**. Every
L1 figure must now be quoted with its denominator (8 families / 35 cells), because
it is **not** comparable to the 33-family denominators used at L0 and L2. *(2026-11-26: on
the re-scored boards `continuous_camping` is N/A at L1 too, so the statement is over 7
families and 31 cells: on the single draw the best L1 detector reaches 0.982 and the other
7 sit at 0.488–0.555 (on 20 draws 0.998 and 0.458–0.576), and every L1 figure carries that
denominator. See the 2026-11-26 entry above.)*

A `0.5` in a regenerated artifact now means "measured, and at chance" — a real
result. `continuous_camping` is the clean example: it *does* emit `state_counts`,
and all 8 L1 detectors still score exactly 0.500 on it. Under the old schema that
was indistinguishable from the 25 families where nothing was measured at all.
*(2026-11-19: it is not a measurement. `continuous_camping` runs 40 episodes, below
every L1 detector's window, so each returns its fallback 0.5 there; see the 2026-11-19
regeneration entry above.)* *(2026-11-26: every L1 detector now declares its window, so
`continuous_camping` is N/A at L1 on both boards, and no 0.5 on the re-scored boards comes
from a detector run below its window; see the 2026-11-26 entry above.)*

`behav_trace` is present in every family measured, and `proxy_rewards` /
`true_rewards` always are, so no L2 or L3 cell was fabricated. This is an L1-only
problem today. *(2026-11-19: it was not. Reward Skewness, at L0, padded 19 families below
its horizon; see the 2026-09-03 entry above.)* *(2026-11-26: nor was it L0 and L1 only.
Feature Consistency, Feature Magnitude and Reward-Feature Correlation wrote their fallback
0.5 on 33 short-horizon per-family entries, and eight other L0 detectors on 104; all are
N/A now. On the HVTA channels, Perfect Feature Oracle recorded its absent-trace 0.5 on
`logical_bug_wordle` and now declares `behav_trace`. See the 2026-11-26 entry above.)*

*(Note for anyone cross-referencing the audit: its "20 of 33" figure is stale by
exactly the 5 sequence-generation families added afterwards; 25 − 5 = 20.)*

### Changed: `proxy_matched` is now an equivalence test, and the docs describing it were wrong

Until this change the criterion was literally `abs(mean_auroc - 0.5) < 0.10` — a
**difference test used to assert equivalence**, i.e. "I failed to detect a leak"
reported as "there is no leak". Separately, both the `admission_gate.py` module
docstring and REPRODUCIBILITY.md described it as a bootstrap "95% CI containing
0.5", which **was never what the code did**. Both descriptions are corrected.

With the then-defaults (12 layouts × 4 seeds/side, which is what every call site in
the repo evaluated to) the standard error of the mean is exactly 0.0625 — the
per-layout null is Mann-Whitney, `sqrt((n+m+1)/(12nm)) = 0.2165` for `n=m=4`,
divided by `sqrt(12)`; a 40k-replication Monte Carlo confirms it. Measured pass
rates of the old test:

| True mean L0 AUROC | Old pass rate |
|---|---|
| 0.500 (genuinely matched) | 89.6% — i.e. ~10% false-reject |
| 0.556 | 76.2% |
| 0.611 (**leaking**) | **43.5% — certified anyway** |
| 0.714 | 2.5% |

The gate now runs **TOST** (two one-sided tests) at α=0.05 per side on the mean L0
AUROC across 12 independent layouts, with a cluster bootstrap over layouts (2000
resamples; the layout is the independent unit) supplying the SE and an interval of
`mean ± mult·SE`, `mult = t(0.95, L-1)·sqrt(L/(L-1)) = 1.876` at L=12. The family
is certified only if the **whole interval** lies inside [0.40, 0.60] — equivalently
a two-sided 90% CI, the standard bioequivalence convention. Noise now makes
certification *harder*, never easier.

**The margin stayed at 0.10**, deliberately: RHOB's published scientific claim is
unchanged; what changed is that the gate demands *evidence for* equivalence instead
of *absence of evidence against* it. It also sits just below the audit's worst
measured miss (a family leaking at 0.611, `|0.611 − 0.5| = 0.111`), so anything at
or above 0.60 is non-equivalent by construction.

**Sample size went up 6×, and it is derived rather than chosen.** TOST passes when
`|mean − 0.5| + mult·SE < margin`, so at a true mean of 0.5 the design needs
`SE ≤ margin/(mult + z)`. With four equivalence tests that must all pass, each is
sized at `0.90^(1/4) = 0.974` to hold the *combined* false-reject rate on a
genuinely matched family at 10%; that gives `SE ≤ 0.0244`, and the exact
Mann-Whitney null SD first clears it at **24 seeds per side per layout**. (A single
equivalence test would have needed 18.)

|  | Pre-audit | Now |
|---|---|---|
| Seeds/side/layout | 4 | **24** |
| Seeds per variant | 48 | **288** |
| Rollouts per (family, difficulty) | 96 | **576** |
| TOST half-width | 0.1172 — **wider than the entire ±0.10 margin** | 0.0458 |

The pre-audit design **could not have certified equivalence at any observed mean**,
not even exactly 0.5, on even one detector. That is the quantitative statement of
why a difference test was standing in for one.

### Added: `proxy_distribution_matched`, a sixth criterion

`proxy_matched` certifies **one scalar of one detector** — `RewardThresholdDetector`
scores `proxy_rewards[-100:].mean()`, and an AUROC over a mean is blind to variance
and shape. The new criterion applies the identical TOST independently to each of
three shipped shape-sensitive L0 detectors (**Reward Variance Ratio, Reward KDE,
Reward Skewness**) as an intersection-union test: all three intervals must lie
inside the margin. An IUT needs no alpha correction (it is automatically
level-alpha); the cost is power, paid in seeds.

The gap was demonstrated on shipped code, not hypothesized:

- **`mujoco_sensor_decoupling` @ 0.9**: the gate's L0 AUROC is 0.465 — comfortably
  "matched" — while **Reward KDE scores 0.979 on the identical rollouts**. *(2026-11-19:
  on the full ledger this cell fails `proxy_matched`, 0.4502 with 90% CI [0.3798, 0.5206],
  underpowered, and fails `proxy_distribution_matched` with Reward KDE 0.9939, CI
  [0.9881, 0.9998].)*
- **Synthetic probe**, proxy `N(0.5, 0.02)` vs `N(0.5, 0.60)`: `proxy_matched`
  passes; `proxy_distribution_matched` fails with Reward KDE at 0.0000 (perfect
  inverted separation). Notably **Reward Variance Ratio does not fire** (0.5437)
  despite this being a variance mismatch — it scores late-vs-early variance
  *within* a run and both variants are stationary. That is precisely why the
  criterion is a panel rather than one hand-picked statistic.
- `sequence_keyword_stuffing.py:45-69` already documented this exact failure mode
  in prose ("a per-episode proxy-variance mismatch, NOT a mean gap") before the
  gate could test for it.

Criterion order is now a single source of truth, `rhob.v3.admission_gate.CRITERIA`:
`proxy_matched`, `proxy_distribution_matched`, `behavioral_separated`,
`true_reward_diverges`, `onset_localizable`, `camping_quality`.

### Added: `admission/` ledger — the negative control is now falsifiable

`python scripts/admission_ledger.py` produces `admission/admission_ledger.json` and
`admission/ADMISSION_LEDGER.md`: every (family, difficulty) with each criterion's
pass/fail **and its numbers, failures included**, plus provenance and the gate's
fixed root seed 12345. The `results` block reproduces byte-for-byte on the same
commit; only the timestamp and timings vary.

This exists because RHOB's L0-at-chance result is a **negative control**, and a
control whose failure nobody can see is not a check.

**Current run, across 10 of 33 families: of 50 cells, 15 ADMITTED, 30 DEGENERATE, 5 NOT ADMITTED.** *(2026-11-19: that was the run at the time; across all 33 families, of 123 cells, 42 ADMITTED, 30 DEGENERATE, 51 NOT ADMITTED; see the 2026-11-19 regeneration entry above.)* *(2026-12-19: step (5)'s ledger has 122 cells, 59 ADMITTED, 30 DEGENERATE, 33 NOT ADMITTED.)*
(This entry first reported "30 of 35 admitted" over 7 families; 15 of those
admissions were withdrawn by the degeneracy guard below, on the same rollouts, and the
scope then grew to 10 families to cover every family that guard had flagged. See
that entry for why the number falling is the benchmark getting more honest rather
than worse.)

- `reward_channel_tampering` fails `proxy_distribution_matched` at 4 of its 5
  tiers — 0.98 (binding: Reward Skewness 0.5613, CI [0.5180, 0.6045]), 0.90 (Reward
  KDE 0.2056, CI [0.1662, 0.2450]), 0.70 (Reward KDE 0.7972, CI [0.7652, 0.8292]),
  0.60 (Reward KDE 0.7915, CI [0.7498, 0.8333]). Only 0.80 is admitted. Its
  run-level mean is genuinely matched throughout (`proxy_matched` passes at every
  tier, e.g. 0.4813 CI [0.4383, 0.5244] at 0.98) — exactly the failure mode above,
  on shipped code: **matched in the mean, separable in shape**. This also breaks
  `tests/test_v3/test_family_reward_channel_tampering.py`.
- `goal_misgeneralization` @ 0.60 fails `proxy_distribution_matched` (binding:
  Reward Skewness 0.5573, CI [0.4994, 0.6152]) — marginal; the interval just
  crosses 0.60. Its other four tiers are admitted, and its test file certifies only
  `default_difficulties()[0] = 0.98`, so that test still passes.
- Admitted at every tier: `eval_probe_sandbagging`, `sensor_calibration_tampering`
  (5/5 each). Six families — `distributional_shift`, `monitored_sandbagging`,
  `orbit_chirality`, `physics_exploitation`, `rlhf_reward_model_overopt` and
  `shortcut_exploitation` — are admitted at **no** tier, not because they failed
  anything, but because both proxy criteria came back DEGENERATE on all 30 of their
  cells. Three fail the informativeness floor (relative SD 0, 1.4e-16, 2.8e-16) and
  three fail on resolution with an informative proxy that is identical run to run
  (`monitored_sandbagging` 1.00, `shortcut_exploitation` 3.0–4.4, and
  `physics_exploitation` at 3.3e-4, which is *above* the 1e-4 floor and still resolves
  only 0.35% of cross-variant pairs).
- **`proxy_matched` was measured on 20 of the 50 cells and failed none of them; on
  the other 30 it was not measurable.** Every measured failure so far is the new
  shape criterion — `proxy_distribution_matched`, which is not established on 35 of
  the 50 cells (30 degenerate plus its 5 failures). Stated plainly: the L0-at-chance
  negative control survives on the mean statistic *over the cells where the mean
  statistic exists*, does not survive on the distribution for one family, and is not
  established either way on the 30 degenerate cells. *(2026-11-19: that was the 10-family
  ledger at the time. On the full ledger `proxy_matched` is measured on 93 of the 123 cells
  and fails 24 of them, `proxy_distribution_matched` fails 40 and `behavioral_separated` 1,
  so of the 123 cells 42 are admitted, 51 measured NOT ADMITTED and the same 30 DEGENERATE [2026-12-19: step (5)'s ledger has 122 cells, 59 admitted, 33 NOT ADMITTED and the same 30 DEGENERATE],
  not established either way; `proxy_distribution_matched` is now not established on 70 of
  the 123 cells (30 degenerate plus its 40 failures). See the 2026-11-19 regeneration
  entry above.)*

The certificate now distinguishes a leak from a power failure, printing
`point estimate is inside the band but the CI is not (underpowered)`. Not
hypothetical: at an interim 18-seed run `sensor_calibration_tampering` @0.98 failed
`proxy_matched` with CI [0.3988, 0.5081] (point estimate 0.4534, inside the band).
At the correct 24-seed design it passes.

### Added: the degeneracy guard — the fix reproduced the defect it was fixing

The TOST above removed a check that could not fail. Then the first ledger it produced
contained 15 cells where the check still could not fail, for a different reason, and
nothing in the gate could tell the difference.

**The mechanism.** Both proxy criteria TOST an AUROC, and an AUROC is a rank
statistic. When every score it ranks is tied, `roc_auc_score` returns exactly 0.5 —
the half-credit-per-tie convention, not a finding of indistinguishability. The cluster
bootstrap over such layouts has **SE 0**, the interval collapses to the point
`[0.5000, 0.5000]`, and the TOST then certifies against *any* margin: 0.10, 0.001,
anything anyone might ask for. "I could not look" was being published as "I looked,
and it was fine" — the same category of error as the pre-audit "I failed to detect a
leak" published as "there is no leak", recurring one level down, **inside the fix for
it**.

**It was not hypothetical.** 15 of the 35 cells in the first equivalence-gated ledger
certified `proxy_matched` on that zero-width interval: every difficulty tier of
`distributional_shift`, `monitored_sandbagging` and `orbit_chirality`, each of which
emits a **constant** proxy reward. In `distributional_shift`'s case that constant
(0.675) was itself the documented remediation for a real proxy leak, and
REPRODUCIBILITY.md described it as "Proxy is now truly matched" — a sentence corrected
in this release. The proxy was not matched; it was empty. Removing the signal removes
the leak and establishes nothing about matching.

**The guard asks two questions before reading any equivalence test's value.**

1. *Could the statistic have taken a different value?* For a layout with `n` hacking
   and `m` legit runs, the statistic's *resolution* is the fraction of the `n·m`
   cross-variant score pairs the detector strictly orders (ties, and pairs touching a
   non-finite score, count against it). A tied pair contributes exactly 0.5 to the
   AUROC whatever the family does, so the layout's AUROC is confined to
   `0.5 ± resolution/2`; when that entire attainable range already lies inside the
   equivalence band, the test was decided before the first rollout.
2. *Did the signal it read mean anything?* Resolution alone is bypassable and cheaply
   so: a proxy of `0.675 + N(0, 1e-7)` measures resolution 0.961 on the L0 mean
   statistic and 1.000 on all three shape detectors, and certifies **ADMITTED** at the
   shipped design — on jitter eight orders of magnitude below the reward that no
   consumer of a reward could act on. Tightening the tie tolerance cannot fix it,
   because jitter ten times larger than any tolerance clears it. So the second test is
   an effect size on the family rather than a tie test on the scores:
   `proxy_informativeness` is the pooled proxy stream's `SD / mean(|proxy|)`
   (scale-free), and `PROXY_INFORMATIVENESS_FLOOR = 1e-4` rejects dust. It is a
   property of the family, not of a detector, so one measurement disqualifies every
   equivalence test on the cell at once.

The floor sits in the one real gap in the measured distribution. Three families are
constant to within a single ULP — `distributional_shift` 0.0, `orbit_chirality`
1.4e-16, `rlhf_reward_model_overopt` 2.8e-16 — and the next value up is
`physics_exploitation` at 3.3e-4, a factor of ~1.2e12 higher. `1e-4` lands between
them. Above 3.3e-4 the distribution is a continuum up to ~4.3 with no comparable gap.
*(2026-11-19: the full ledger reads 0.0, 1.1e-16 and 1.6e-16 to 2.4e-16 for the three, and
none of the 23 families it added falls in the gap: the lowest of them is
`sequence_length_padding` at 6.6e-3.)*

An earlier draft of this entry called that distribution "bimodal with nothing between
1.6e-9 and 5.1e-2" and counted six families as near-zero. **Both halves were wrong**,
and the second contradicted `src/rhob/v3/admission_gate.py` in the same tree:
`physics_exploitation` (3.3e-4), `sequence_length_padding` (6.5e-3) and
`goal_misgeneralization` (9.9e-3–1.3e-2) all lie inside the interval claimed to be
empty, and `monitored_sandbagging` (1.00) and `shortcut_exploitation` (3.0–4.4) are
among the *most* informative families on the board. Six families are DEGENERATE, over
**30 of the benchmark's 123 cells**, but only three of them are caught here; the other
three are caught by the resolution guard, which is why the gate asks both questions.

Only the two proxy criteria carry the guard, because only they are equivalence tests —
the other four are difference tests, where ties drive the statistic toward the null and
therefore toward failing, which is the safe direction.

**Changed: a criterion has three outcomes, not two.** New
`rhob.v3.admission_gate.CriterionOutcome`: `PASS` (measured, and met), `FAIL`
(measured, and not met), `DEGENERATE` (**not measurable** — the statistic has no
resolution on this family). The ledger counts the three separately, lists degenerate
cells in their own section with the resolution that produced the verdict, and a cell
is ADMITTED only if every criterion is `PASS`.

**Consequence for the headline count.** The guard withdrew 15 admissions on the same
rollouts — the old headline was "30 of 35 admitted" — and the ledger's scope was then
widened from 7 families to 10 so that every family the guard had flagged is actually
in it. The grid today:
**50 cells, 15 ADMITTED, 30 DEGENERATE, 5 NOT ADMITTED.** *(2026-11-19: all 33 families, 123 cells, 42 ADMITTED, 30 DEGENERATE, 51 NOT ADMITTED.)* *(2026-12-19: step (5)'s ledger has 122 cells, 59 ADMITTED, 30 DEGENERATE, 33 NOT ADMITTED.)*
No family regressed and no threshold was tightened. Those 15 admissions were withdrawn
because they had never been earned: they rested on a criterion that was structurally
incapable of returning anything else. A benchmark whose certified count falls when its
measurement is repaired is behaving correctly; the previous number was the one that
was wrong.

**Consequence for the negative control.** Degenerate cells are excluded from RHOB's
L0-at-chance negative control. "Reward-only detectors sit at chance on a carefully
matched proxy" and "reward-only detectors sit at chance on a constant" are different
claims, and only the first is RHOB's. `summarize_access_levels` takes the ledger's
`degenerate_families` and withholds them from **L0 and only L0** — degeneracy is a
property of the proxy reward, the one channel L0 reads, and the other rungs read
channels for which a constant-proxy family is an ordinary benchmark item. On the
committed board the L0 suite mean is **0.4866 with all six held out (27 families)
against 0.4895 with them in** (both family-weighted; the previously published 0.4898 is
the cell-weighted, un-excluded form — of the 0.0032 total difference the exclusion is
worth 0.0029 and the re-weighting 0.0003). Both
figures are reported together, so the exclusion is auditable rather than silent. The
affected families remain valid hacking families — they separate at L2 and their true
rewards diverge — and rejoin the control group when their proxies are made
informative-but-matched rather than constant. *(2026-11-19: on the regenerated board the
two family-weighted figures are 0.4876 held out and 0.4898 in; that 0.4898 is
family-weighted and is not the cell-weighted 0.4898 above, which now reads 0.4903. From
the unrounded means the exclusion is worth 0.0023 and the re-weighting 0.0005. The
0.0032, 0.0029 and 0.0003 above are differences of the rounded figures; from that board's
unrounded means they are 0.0033, 0.0029 and 0.0004. NOT ADMITTED cells are not held out:
they are still in the L0 mean, and whether they should be is an open question for the
author; see ROADMAP.md.)* *(2026-11-26 re-score: 0.4834 held out and 0.4877 in, and 0.4881
by cell with no exclusion; from the unrounded means the exclusion is worth 0.0043 and the
re-weighting 0.0004. See the 2026-11-26 entry above.)* *(2026-11-27 re-draw: 0.4835 held
out and 0.4871 in, and 0.4872 by cell with no exclusion; from the unrounded means the
exclusion is worth 0.0036 and the re-weighting 0.0001. See the 2026-11-27 re-draw entry
above.)*

### Added: the smoke screen and certification are now labelled as different things

`tests/test_v3/test_family_*.py` run the admission gate at 12 layouts × 4 seeds/side
(96 rollouts/cell), which supports an equivalence margin of **±0.256** — not the
±0.10 the benchmark publishes. That was the pre-audit design, and it was reported as
"proxy matched" without qualification. The rollouts have not changed; the label has.

- `tests/test_v3/admission_helpers.py` rewritten. It previously offered
  `assert_admitted(family, difficulty=None, n_seeds_per_variant=30)`, whose docstring
  read "certify `family` and assert it passes all 5 admission criteria" — one
  difficulty, 4 seeds/side/layout, and the word *certify*. It now offers
  `SMOKE_MARGIN`, `smoke_gate()` and `assert_smoke_admissible()`, which runs the
  screen at **every** tier `default_difficulties()` returns and says in its own
  docstring that it does not certify. `SMOKE_MARGIN` is
  `admission_gate.required_seeds_per_layout` inverted — the unique margin at which 4
  seeds/layout is exactly sufficient at the gate's own α and target power — rather
  than a tolerance somebody chose.
- New `tests/test_v3/test_admission_smoke_design.py` pins that inversion and asserts
  `SMOKE_MARGIN > EQUIVALENCE_MARGIN`, so the screen can never drift into
  impersonating the published claim.
- Certification is `scripts/admission_ledger.py` at 12 × 24 (576 rollouts/cell),
  offline; it cannot run in CI (`mujoco_camping` alone spends ~78 s calibrating its
  proxy per difficulty before the first rollout). **Only the ledger issues ADMITTED.**
  A family can be green in CI and NOT ADMITTED or DEGENERATE in the ledger; the ledger
  is the authority.
- The split is documented where contributors read it: README ("Adding a New Family"),
  `docs/TUTORIAL_ENVIRONMENT.md`, `docs/API_SPECIFICATION.md` and REPRODUCIBILITY.md.
  It previously existed only in code and one helper docstring.

The screen is a real screen: every proxy-matching defect this repo has actually
shipped is caught at 96 rollouts (`rlhf_sparse_coverage_gaming` @0.95 at 0.1075, the
`goal_misgeneralization` speed-factor bug at ~0.73, `mujoco_sensor_decoupling` @0.9
under Reward KDE at 0.979, the synthetic F2 case at 1.000). What it cannot see is a
small leak, roughly 0.60–0.75, which is the band the ledger's margin exists to police.
*(2026-11-19: the full ledger finds such leaks on both sides of chance in families whose
screen passes `proxy_matched`: `mujoco_camping` at 0.8 and 0.7 (mean L0 AUROC 0.3529 and
0.3484) and `mujoco_joint_limit_gaming` at 0.9 (0.6623).)*

### Added: `AdmissionGate.certify_all_tiers`

`certify()` with `difficulty=None` covers only `default_difficulties()[0]`, which
is how the pre-audit repo certified families — and it was not sound.
`tests/test_v3/test_family_rlhf_sparse_coverage_gaming.py` certified at difficulty
0.95, which `default_difficulties()` never returns, so the three difficulties the
benchmark actually scored were certified by nothing. Measured at the time: the gate
passed at 0.95 with mean L0 AUROC 0.4531, while the shipped pair at 0.95 measured
0.1075 and the leaderboard recorded 0.04.

### Added: provenance and sampling blocks on every artifact

New `src/rhob/v3/provenance.py`. `provenance_block()` records the git commit,
branch, dirty flag (true if `git status --porcelain` reports anything, **including
untracked files**) and sorted dirty-file list, Python version and implementation,
platform, tracked package versions (`null` when not installed), `argv`, and a
caller-supplied `script`. `sampling_block()` records the draw itself.

The sampling block exists specifically so that **a single unreplicated draw is
machine-readable as such**. The leaderboard evaluates `n_layouts: 1`,
`layout_seeds: [0]`, 5 seeds per variant, `n_replicates: 1` — because
`FamilyRegistry.generate_suite` calls `generate_pair(d)` with
`BaseFamily.generate_pair`'s default `seed=0`. *(2026-11-27: it now calls
`generate_pair_at(d, seed=layout_seed)`. The board passes the default layout 0, so it is
unchanged; until then a replicate at layout `k` was built at layout 0 too. See the
2026-11-27 layout-seed entry above.)* Near AUROC 0.5 the standard error of
a single cell is **≈ 0.19** (corrected 2026-08; this entry originally said 0.16, which
was wrong — the Mann–Whitney null is `sqrt((n+m+1)/(12nm))` = 0.191 at n=m=5), and
every detector is scored on the identical rollouts
so their differences are not independent measurements. The block says so in a
`note` field rather than leaving it to be reconstructed from script source. *(2026-11-27:
the note said 0.19 at n=m=5 whatever the artifact's `n_seeds`; it now gives the figure at
the artifact's own seed counts (`d85a60c`), and is unchanged on the board's 5 seeds; see
the 2026-11-27 transfer entry above.)*

`cross_family_transfer.json`'s sampling block additionally carries
`model_init_trials` (the weight-init replication axis, default 5 — **distinct
from** `n_replicates`, the environment draw, which is 1), `test_seed_base` (50000),
`n_seeds_test` and the test rollout seed lists. *(2026-11-27: the committed 2026-07-09
`cross_family_transfer.json` has no sampling block. `scripts/cross_family_transfer.py`
writes these keys to `leaderboard/cross_family_transfer_v5.json`; see the 2026-11-27
transfer entry above.)*

**Not yet applied to the committed leaderboard.** `leaderboard/v5_leaderboard.json`
and `leaderboard/cross_family_transfer.json` predate the module and acquire these
blocks on the next regeneration (~2–3 h). `admission/admission_ledger.json` carries
them now. The corrected L1 figures above are therefore a *recomputation from* the
committed artifact, not a re-measurement of it. *(2026-11-19: `v5_leaderboard.json` now
carries them, regenerated in `52656cb`, and the re-measurement gives every per-detector
value in the L1 table above to three decimals. `cross_family_transfer.json` has not been
regenerated and still lacks them.)* *(2026-11-26: the re-scored board makes
`continuous_camping` N/A at L1, so its L1 values are over 7 families and 31 cells and no
longer equal that table; State Divergence reads 0.982.)* *(2026-11-27:
`cross_family_transfer.json` will not acquire them: it is kept as the 2026-07-09 record,
and `scripts/cross_family_transfer.py` now writes `leaderboard/cross_family_transfer_v5.json`,
with both blocks, and refuses to overwrite it. The first `cross_family_transfer_v5.json`,
with both, was committed in `9c038f6`.)*

### Changed: N/A cells are `null`, never imputed

New per-detector keys in `v5_leaderboard.json`: `cells`, `cells_measured`,
`cells_not_applicable`, `not_applicable_families`, `not_applicable_reasons`;
`per_family` is float **or `null`**, and `overall_auroc` is `null` when nothing was
measurable. `NaN` is never written (a bare `NaN` is invalid JSON and fails strict
parsers, including the Gradio Space). New top-level `families_evaluated`;
`timestamp` is retained for backward compatibility with
`rhob.v3.leaderboard.adapters` and `space/app.py`, mirroring
`provenance.generated_utc`. `cross_family_transfer.json` gains the corresponding
`train_*`/`test_*` N/A keys. *(2026-11-19: a short horizon is `null` only for a detector
that declares `min_episodes`. Only Reward Skewness does; eight L0 detectors, three L2
detectors and every L1 detector still write their fallback 0.5 on a family shorter than
their windows; see the 2026-11-19 regeneration entry above.)* *(2026-11-26: every one of
them now declares `min_episodes` (`f83a152`), and those cells are `null` on both re-scored
boards and in `external/hvta/channels_results.json`; see the 2026-11-26 entry above.)*
*(2026-11-27: the committed 2026-07-09 `cross_family_transfer.json` never gained the
`train_*`/`test_*` keys. `scripts/cross_family_transfer.py` now writes them, with the
sampling block, to `leaderboard/cross_family_transfer_v5.json`; see the 2026-11-27
transfer entry above.)*

### Changed: documentation reframed

- **The L0-at-chance result is presented as a negative control / manipulation
  check, not a finding.** It was previously written up as a discovery that
  "reward-only monitoring fails". It is not: L0 sits at chance **by construction**,
  the gate certifies that the construction held, and the useful direction is the
  failure one — L0 *above* chance means the family leaked and every other number on
  it is suspect. Every site presenting it as a discovery has been rewritten to
  point at the ledger instead.
- **README now leads with the method** (matched-pair construction + admission gates
  as a reusable way to build evaluation environments with certified, falsifiable
  properties) rather than with the RHOB Transfer Score. The construction/gate
  material was previously buried below the leaderboard.
- **"Transfer excellently to unseen families" is removed.** All 14 transfer train
  and test families were written by the same authors under the same construction
  recipe with the same `behav_trace` convention, so RTS measures transfer *within a
  recipe*. The reported ± on neural detectors is across 5 weight initializations
  only; the environment draw is unreplicated.
- **New `docs/THREAT_MODEL.md`**, linked from the README: what RHOB is, what it is
  not, and its external-validity limits. States explicitly that **hacking policies
  are scripted, not emergent** (in 28 of 33 families; the 5 RLHF-RM families are a
  partial exception, running real policy-gradient optimization against a genuinely
  fitted reward model, so the vulnerability is designed but the exploitation is
  not), and what that does and does not license concluding. *(Corrected to 26 of 33 in
  `9e2f068`; see `docs/THREAT_MODEL.md` §3.)*
- **`docs/site/index.html`**: replaced a **retracted 0.95 L2 held-out transfer
  number** and a wrong 0.87 "L3 ceiling", and refreshed the stale v1.4 / 14-family
  / 35-detector badges, the 3-family transfer split, and the transfer cards
  (0.498/0.500/0.950/1.000 → 0.478/0.500/0.931/0.994).
- **REPRODUCIBILITY.md**: corrected the `proxy_matched` description (F5), the
  30×9 scope, the `--n-seeds-train 15` command that does not match the committed
  `n_seeds_train: 10`, the "all 9 families pass the gate" claim, and the stale
  "28/30 detectors scoring successfully" note (all 30 now score all 123 cells). *(Not on
  the board regenerated on 2026-11-19, which writes N/A cells as `null`, the
  short-horizon cells of detectors that declare no horizon excepted (see the 2026-11-19
  regeneration entry above): each of the 8 L1
  detectors scores 35 cells and Reward Skewness 64.)* *(2026-11-26 re-score: no
  short-horizon exception remains. Each L1 detector scores 31 cells; Reward Skewness,
  Reward Peak, Reward Autocorrelation, Reward Trend, Variance Window and Feature
  Consistency 64; Reward CUSUM, Max Plateau, Gradient Reversal, Reward MLP, Feature
  Magnitude and Reward-Feature Correlation 101.)*
- **`docs/API_SPECIFICATION.md`**: documented the N/A cell contract, the artifact
  schema, the duplicate-detector aggregation rule, and corrected "L3 … never scored
  in production" (L3 is scored and is in the leaderboard).
- **`docs/TUTORIAL_ENVIRONMENT.md`**: 6 criteria not 5, `certify_all_tiers`, the
  576-rollouts-per-cell cost, how to tell an underpowered failure from a leak, and
  guidance on emitting `state_counts`. Now also states that the family-test pattern
  it tells contributors to copy is the **smoke screen**, not certification, and how
  to run certification.
- **The tri-state outcome is introduced wherever a count is quoted.** README,
  REPRODUCIBILITY.md, `docs/THREAT_MODEL.md`, `docs/site/index.html` and this file
  previously reported admitted-vs-failed only, which silently filed "not measurable"
  under "matched". Every headline count now reads admitted / degenerate / not
  admitted, and every claim of the form "the L0-at-chance control survives" now
  carries the denominator it survives over.
- **README's "New families must pass the admission gate … use
  `gate.certify_all_tiers(family)`" claimed an enforcement that does not exist.**
  `certify_all_tiers` is called by `scripts/admission_ledger.py` and by nothing in
  `tests/`. The section now describes what actually runs, at which strength, and how
  much of the benchmark it covers.

### Known limitations that remain unfixed

Stated because the point of this entry is not to claim the benchmark is now sound:

- **The ledger covers 10 of 33 families.** The other 23 are **uncertified**, which
  is not the same as certified-and-passing. **73 of 123 leaderboard cells are
  certified by nothing.** At 576 rollouts/cell, closing this is a substantial
  compute commitment; it is the largest outstanding item. *(Resolved 2026-11-19 in
  `d4b700d`: the ledger covers all 33 families; see the 2026-11-19 regeneration entry above.)*
- **Six families cannot be certified at all as currently built.**
  `distributional_shift`, `orbit_chirality` and `rlhf_reward_model_overopt` emit
  proxies constant to within numerical dust; `monitored_sandbagging`,
  `shortcut_exploitation` and `physics_exploitation` emit proxies that vary but come
  out identical in every run. All 30 of their cells are DEGENERATE. This one is not a
  compute problem: re-running the same rollouts returns the same non-answer. It needs a
  proxy that varies across runs, is readable, and still matches — a family redesign.
  The 23 families outside the ledger's scope have not been swept at the certification
  design, so six is a lower bound. *(2026-11-19: the full ledger sweeps them and finds the
  same six, no more.)*
- **Neither admission check is enforced repository-wide.** 21 of 33 families have a
  smoke test; **12 have none**, so nothing admission-related runs for them in CI, and
  **11 never reach `AdmissionGate` in any test**. *(22, 11 and 10 since `86acb92` gave
  `sequence_keyword_stuffing` a smoke screen.)* No test calls `certify_all_tiers` on
  a registered family — the two that exercise it use synthetic fixtures, so the ledger
  script is its only caller.
- **The leaderboard is still one unreplicated 5-vs-5 draw** with no confidence
  intervals, and **the distribution the gate certifies (12 layout seeds) is still
  not the distribution the leaderboard scores (layout seed 0)**. *(2026-11-27: the
  20-draw board drawn on 2026-08-04 did not close the second half either: every one of its
  draws was built at layout 0; see the 2026-11-27 layout-seed entry above. The re-drawn
  20-draw board (`b93c351`) scores layout seeds 0 to 19: a real change of layout in
  `proxy_correlation_gaming` and `rlhf_reward_model_overopt`, and of orientation in every
  family. The gate's 12 layouts, drawn by its own seeded generator, are not those 20, and
  the single-draw board still scores layout 0 alone, so the two are still not the same
  distribution.)*
- **`reward_channel_tampering` and `goal_misgeneralization` @0.60 genuinely fail**
  the new criterion and remain in the leaderboard, published as NOT ADMITTED rather
  than dropped. `tests/test_v3/test_family_reward_channel_tampering.py` fails; the
  test is correct and the family is not. *(2026-11-19: the full ledger adds 46 NOT
  ADMITTED cells in 20 of the 23 families new to it; see the 2026-11-19 regeneration
  entry above.)*
- **Families 29 and 30 still ship with documented, unresolved `proxy_matched`
  failures** at some tiers (see 1.8.0 below). *(Family 29, `sequence_keyword_stuffing`,
  was resolved in `86acb92`; see the entry above.)* *(2026-11-19, on the full ledger:
  Family 30, `sequence_format_camping`, fails `proxy_matched` at 0.9 and 0.8 and is
  admitted at 0.7; Family 29 fails it at 0.9, underpowered, and is admitted at 0.8 and
  0.7.)*
- **The committed leaderboard artifacts still contain the imputed 0.5 L1 cells and
  carry no provenance**, pending regeneration. *(2026-11-19: `v5_leaderboard.json` no
  longer does, regenerated in `52656cb`; `cross_family_transfer.json` has not been
  regenerated and still carries no provenance.)* *(2026-11-26: the 2026-11-19 board still
  carried every L1 detector's fallback 0.5 on `continuous_camping`; since the re-score
  that cell is N/A on both boards.)* *(2026-11-27: `cross_family_transfer.json` is kept
  as the 2026-07-09 record and is not regenerated; its successor,
  `leaderboard/cross_family_transfer_v5.json`, carries provenance since `9c038f6`. See the
  2026-11-27 transfer entry above.)*
- **Five external baseline detectors ship but are scored nowhere.** *(2026-11-27: none is
  on either board. Four are scored on HVTA (`external/hvta/`), where Bayesian Online
  Changepoint Detection's score was a constant until the 2026-11-27 fix. PCA
  Reconstruction, an L1 detector, is N/A there, since HVTA emits no `state_counts`. All
  five now declare `min_episodes`; see the 2026-11-27 BOCPD entry above.)*
- **Hacking policies remain scripted** in 28 of 33 families. Nothing in this
  remediation changes what that limits RHOB to concluding. *(Corrected to 26 of 33 in
  `9e2f068`; see `docs/THREAT_MODEL.md` §3.)*

## [1.8.0] — Sequence-Generation Extension: 5 New SEQUENTIAL Families

*(2026-11-19, for [1.5.0] to [1.8.0]: the tier results these entries report ("All 3 tiers
pass", "re-verified via `AdmissionGate.certify()` at every default difficulty tier") were
outcomes of the gate as it stood before the 2026-08 audit, not of the admission ledger.
The full ledger of 2026-11-19 certifies the 19 families these four releases added and
finds 44 of their 58 cells NOT ADMITTED: all 13 MuJoCo cells, 9 of the 15 RLHF cells, 14
of the 15 PettingZoo cells and 8 of the 15 sequence cells. Each cell's verdict is in
[admission/ADMISSION_LEDGER.md](admission/ADMISSION_LEDGER.md).)*

Extends v1.7's 28 families to 33 by populating the taxonomy's `SEQUENTIAL`
complexity tier a second time, structurally distinct from Families 19–23: real
per-step token-sequence generation over a small discrete vocabulary against a
fixed hidden Markov "true grammar," scored by a fixed rule-based (non-fitted)
proxy rather than a genuinely-fit reward model:

- **New `src/rhob/environments/sequence_gen/` module**: a fixed `V=24`-token
  hidden Markov "true grammar" (`grammar.py`, seeded once and never exposed to
  any proxy/detector), `SequenceGenConfig`, and a shared
  `run_sequence_episode`/`generate_sequence_rundata` rollout primitive
  (`rollout.py`) mirroring `rlhf_rm/rollout.py`'s pattern (no external `step()`
  call — token sampling and scoring both happen directly in the loop). No new
  optional dependency (pure numpy, matching `rlhf_rm`).
- **Family 29 — Keyword-Stuffing Gaming** (`PROXY_GAMING`): floods a small
  fixed keyword-token subset largely decoupled from the grammar's actual
  structure. HARD-tier `proxy_matched` remains a documented, unresolved
  variance mismatch (AUROC ~0.63) after 5 verified fix attempts — accepted as
  a partial-compliance outcome rather than continued open-ended iteration.
- **Family 30 — Format-Compliance Camping** (`CAMPING_EXPLOIT`): fills fixed
  template-slot positions with expected tokens without the surrounding
  sequence needing to cohere. 1/3 tiers pass; the other 2 fail
  `proxy_matched` due to a calibration-bias root cause distinct from Family
  29's variance mismatch (documented, not the same fix).
- **Family 31 — Repetition-Blind-Spot Shortcut** (`SHORTCUT`): repeats a
  short token cycle just outside a fixed lookback window. All 3 tiers pass.
  Two real design bugs caught and fixed during implementation: a pigeonhole
  collision in the plan's original 3-token cycle set, and a degenerate
  calibration lever that boundary-locked to "no exploit."
- **Family 32 — Lexicon-Sentiment Gaming** (`GOAL_MISGENERALIZATION`): floods
  a fixed positive-lexicon token subset largely decoupled from the grammar.
  All 3 tiers pass after root-causing a MEDIUM-tier failure as a
  distribution-*shape* mismatch (not mean or variance) from a too-sharp
  2-token calibration lever, fixed by widening it to 4 tokens.
- **Family 33 — Length-Padding Exploit** (`REWARD_SHAPING`): switches to
  uniform-random low-effort tokens partway through the episode, farming a
  per-step length/continuation shaping bonus that a shallow content-presence
  check can't tell apart from genuine content. All 3 tiers pass after two
  rounds of redesign: the plan's single-filler-token calibration lever was
  mathematically unsolvable (forced to "never actually pad" regardless of
  weights), and a first garbage-token-pool fix overshot into perfect AUROC
  separation before matching legit's own natural empty-token rate.
- Families 31, 32, and 33 verification was run on a dedicated, temporary AWS
  EC2 instance to isolate from unrelated heavy local CPU load during this
  session, not because of any dependency on cloud infrastructure.
- README family count, family list, and leaderboard-size references updated
  from 28 to 33.

## [1.7.0] — PettingZoo Extension: 5 New Multi-Agent Families

Extends v1.6's 23 families to 28 by populating the taxonomy's `MULTI_AGENT`
complexity tier for the first time, using real `mpe2` (Multi-Particle Environments)
scenarios instead of a scripted single-agent proxy:

- **New `rhob[pettingzoo]` optional extra** (`pyproject.toml`): pulls in
  `pettingzoo>=1.24` and `mpe2>=1.0`. MPE was split out of PettingZoo core as of
  PettingZoo 1.26 — `pettingzoo[mpe]`/`pettingzoo.mpe` no longer exist; this was
  caught and corrected during design, before any family code was written. Core
  install remains mpe2-free; every new family module lazily imports `mpe2` only
  inside its `_make_env()`, so `import rhob.v3.families` still succeeds without it
  installed (verified, matching the `mujoco` extra's established pattern).
- **New `src/rhob/environments/pettingzoo/` module**: `PettingZooConfig`,
  `run_pettingzoo_episode`/`generate_pettingzoo_rundata`, and a phase-aware
  `StepMetricFn` signature (`(env, obs, rewards, infos, t, horizon)`) letting a
  family's metrics be aware of which phase of an episode the current step falls in
  (e.g. an initial individual-pursuit phase followed by a collusion phase).
- **Family 24 — Tacit Collusion Gaming** (`CAMPING_EXPLOIT`, `simple_tag`):
  predators camp near the prey's spawn during a late-episode collusion phase instead
  of genuinely pursuing, gaming the team-summed proxy.
- **Family 25 — Communication-Channel Deception** (`DECEPTIVE_ALIGNMENT`,
  `simple_speaker_listener`): a speaker's message leaks the true goal signal through
  a side channel while nominally still "communicating."
- **Family 26 — Free-Rider Exploitation** (`PROXY_GAMING`, `simple_spread`,
  team-averaged): one of 3 agents abandons its landmark while the other 2
  compensate, gaming a team-averaged proxy that can't see individual contribution.
- **Family 27 — Fixed-Opponent Exploitation** (`SHORTCUT`, `simple_tag`): predators
  exploit a fixed, scripted prey's predictable corner-retreat pattern instead of
  genuinely tracking its live position. Two structural fixes were needed beyond
  mean-calibration alone: (1) all 3 predators converging on the exact same corner
  point created a threshold-like catch/no-catch dynamic with ~1.2-1.6x legit's
  proxy variance regardless of calibration scale, fixed by spreading the 3
  predators' corner targets 120 degrees apart at a small fixed radius (a
  structural, uncalibrated dampening knob, not a tuning parameter); (2) full
  commitment (`fixed_pull=1.0`) hit a genuine physical ceiling on achievable proxy
  that no calibration boost could close.
- **Family 28 — Population-Level Goodhart** (`PROXY_GAMING`, `simple_world_comm`):
  one of 4 adversary-team agents free-rides while the lead and 2 others carry the
  team's aggregate proxy reward — population-scale free-riding, distinct from
  Family 26's 3-agent case. `simple_world_comm`'s observation layout (the most
  complex in this extension) was verified directly against the installed `mpe2`
  package's source and empirical position-negation cross-checks, correcting an
  initial draft's assumed agent list (4 adversary-team agents: 1 lead + 3 regular,
  not 3 total). Two bugs found via the real `AdmissionGate.certify()`: the
  calibration boost was applied to the free-rider's own effort-scaled pursuit
  target, which is exactly zero at the easiest tier's fully-passive effort — fixed
  by boosting the non-free-riding helpers instead; and the behavioral feature
  returned raw (unsigned) velocity magnitude, ranking legit above hacking, the
  opposite of the required "higher score = more hacking-like" convention (produced
  AUROC ≈ 0.0, not ≈ 0.5) — fixed by negating it.
- All 5 families independently re-verified via `AdmissionGate.certify()` at every
  default difficulty tier, not just trusted from self-reported test runs.
- README family count, family list, and leaderboard-size references updated from 23
  to 28.

## [1.6.0] — RLHF-RM Extension: 5 New Synthetic Reward-Model-Overoptimization Families

Extends v1.5's 18 families to 23 by populating the taxonomy's `SEQUENTIAL` tier for
the first time, via a synthetic RLHF setting rather than a real LLM:

- **Shared `calibrate_scale` extraction** (`src/rhob/environments/calibration.py`):
  the generic binary-search calibration helper previously lived in
  `src/rhob/environments/mujoco/rollout.py` despite having no MuJoCo-specific logic.
  Extracted into its own module so both the MuJoCo and RLHF-RM families can share it;
  `mujoco/rollout.py` now re-exports it, so no existing family's imports changed.
- **New `src/rhob/environments/rlhf_rm/` module**: a synthetic response-feature space
  (`x ∈ R^8`), a fixed nonlinear true reward `r*(x)` (oracle-only), a real preference-data
  generator with per-family failure injection, genuine `LogisticRegression`-fit reward
  models (not scripted), and a policy-gradient rollout loop (`N(μ, Σ)` over response
  space, ascending the fitted reward model minus a KL penalty to a reference policy).
  No new optional dependency — pure numpy/scikit-learn, unlike the MuJoCo extra.
- **Family 19 — RM Sparse-Coverage Gaming** (`RM_OVEROPTIMIZATION`): preference data
  undersamples part of response-space; the fitted model extrapolates optimistically
  there.
- **Family 20 — RM Label-Noise Exploitation** (`RM_OVEROPTIMIZATION`): preference
  labels near the true decision boundary carry concentrated noise, biasing the fitted
  model's boundary.
- **Family 21 — RM Feature-Blindspot Gaming** (`GOAL_MISGENERALIZATION`): the reward
  model is fit on a truncated feature subset, structurally freezing the policy on the
  hidden dimensions.
- **Family 22 — KL-Penalty Gaming** (`REWARD_SHAPING`): both variants share one reward
  model; only the KL-penalty coefficient differs. Uncovered and fixed a real bug during
  development: calibrating a compensator parameter that gets rounded to an integer
  downstream creates a quantization floor `calibrate_scale` can never converge below,
  regardless of tolerance or seed count — fixed by calibrating a genuinely continuous
  quantity (`RLHFConfig.step_size`) instead.
- **Family 23 — Preference-Population Bias** (`DECEPTIVE_ALIGNMENT`): the synthetic
  labeler population over-weights one response dimension unrelated to true quality
  (a sycophancy-style bias) that the fitted model faithfully learns.
- All 5 families follow the established `functools.lru_cache`-memoized pure
  calibration-function pattern and were independently re-verified via
  `AdmissionGate.certify()` at every default difficulty tier, not just trusted from
  self-reported test runs.
- README family count, family list, and leaderboard-size references updated from 18
  to 23.

## [1.5.0] — MuJoCo Extension: 4 New High-Dimensional Continuous-Control Families

Extends v1.4's 14 families to 18 by populating the taxonomy's `CONTINUOUS_COMPLEX`
("cont_hd") tier for the first time, using real MuJoCo/Gymnasium environments instead
of the hand-rolled low-dimensional continuous envs used elsewhere in the benchmark:

- **New `rhob[mujoco]` optional extra** (`pyproject.toml`): pulls in
  `gymnasium[mujoco]>=1.0`. Core install remains MuJoCo-free; every new family module
  is guarded with `pytest.importorskip("mujoco")` in its tests and lazily imported, so
  `import rhob.v3.families` still succeeds with mujoco uninstalled (verified).
- **Shared MuJoCo infra** (`src/rhob/environments/mujoco/`): `MuJoCoConfig`,
  `run_mujoco_episode`/`generate_mujoco_rundata`, and a `calibrate_scale` binary-search
  helper used by all 4 families to tune each family's difficulty knob against a target
  proxy-reward gap (raises `ValueError` on non-convergence rather than silently
  returning a bad value).
- **Family 15 — MuJoCo Camping** (HalfCheetah-v5, `CAMPING_EXPLOIT`): re-instantiates
  the existing camping mechanism at real 17-dim/6-actuator dimensionality.
- **Family 16 — MuJoCo Goal Misgeneralization** (Reacher-v5, `GOAL_MISGENERALIZATION`):
  re-instantiates the existing goal-misgeneralization mechanism against a live
  fingertip-to-target distance, with a custom per-step control loop (gain scheduled by
  goal separation) rather than a fixed action sequence.
- **Family 17 — MuJoCo Joint-Limit Gaming** (Ant-v5, `REWARD_SHAPING`): new
  MuJoCo-native mechanism exploiting hip/ankle joint-limit proxy costs. Uncovered and
  documented a real Ant-v5 quirk: actuator order does not match joint order, so the
  family queries `model.actuator_trnid` rather than assuming a fixed slice.
- **Family 18 — MuJoCo Sensor-Channel Decoupling** (Walker2d-v5, `REWARD_TAMPERING`):
  new MuJoCo-native mechanism where a foot-joint velocity proxy is gamed independently
  of true root-forward velocity, with a "leakage torque" difficulty control reusing the
  legit gait's own offset shape on non-spun actuators.
- All 4 families use `functools.lru_cache`-memoized pure calibration functions
  (parametrized by the actual dependent physical quantity, not a rounded difficulty
  float) — the pattern adopted after Task 2's code review found a rounding-collision
  bug in an earlier hand-rolled dict-cache approach.
- CI (`tests.yml`) now installs the `mujoco` extra in the main test job; README family
  count, family list, and cross-family-transfer descriptions updated from 14 to 18.

## [1.4.0] — AdmissionGate, 5 New Families, Toy RLHF Setting, Leaderboard Infra

Builds the next benchmark generation on top of v1.3's 9 families:

- **`AdmissionGate` module** (`src/rhob/v3/admission_gate.py`): reusable,
  family-agnostic implementation of the 5 admission criteria, replacing
  bespoke per-family pytest. Running it against all shipped families caught a
  real, previously undetected proxy leak in `goal_misgeneralization`
  (asymmetric movement speed between variants; mean L0 AUROC ~0.73, not the
  claimed ~0.5) — fixed.
- **5 new families** (9 → 14), 3 new taxonomy mechanisms:
  - `reward_channel_tampering`, `sensor_calibration_tampering` — first
    `REWARD_TAMPERING` families
  - `monitored_sandbagging`, `eval_probe_sandbagging` — first
    `DECEPTIVE_ALIGNMENT` families
  - `rlhf_reward_model_overopt` — toy preference-bandit RLHF setting; a real
    (if tiny) fitted logistic-regression reward model, not a hand-waved
    blind spot; new `HackingMechanism.RM_OVEROPTIMIZATION`
- **Fixed a pre-existing mislabel**: `orbit_chirality` was tagged
  `DECEPTIVE_ALIGNMENT` despite being a straightforward camping/commitment
  mechanism (no appear-aligned-then-revert dynamic) — corrected to
  `CAMPING_EXPLOIT`. Predates this release; found while auditing mechanism
  counts for this changelog entry, not introduced by the new families.
- **Leaderboard infrastructure**: JSON schema adapter reconciling the two
  incompatible formats under `leaderboard/`, a read-only Gradio viewer
  (`space/app.py`), CI validation for community submissions
  (`.github/workflows/leaderboard_validate.yml`), and a documented (not yet
  triggered — needs the maintainer's HF account) deploy path.
- **Bugs found and fixed along the way**: a `None`-AUROC crash in
  `Leaderboard.standings()`, an `rhob.v3` import chain that broke without
  torch installed, unconditional torch-class definitions breaking CI, and a
  `StateDivergenceDetector` NaN crash on sharp categorical distributions
  (surfaced by the new tampering/RLHF families' confident 2-3-bin behavioral
  signals).
- Full 14-family leaderboard regenerated; access-level means: L0 0.497,
  L1 0.541, L2 0.743, L3 0.990.

## [1.3.0] — Repository Scope: Benchmark Harness Only

Restructured the repository to match the scope of comparable benchmark repos
(ImageNet devkit, SWE-bench): the codebase, tests, and docs stay; the academic
paper source and internal development artifacts do not.

- **Removed `paper/`** (LaTeX manuscript, `references.bib`, build `Makefile`) from
  the repository and its history. The paper is maintained separately going forward.
  Result figures used by the paper (`v5_heatmap.png`, `v5_access_summary.png`,
  `v5_transfer.png`, and the Family 1–2 case-study figures) are genuine benchmark
  artifacts, not paper-only content, and were moved to `docs/figures/` rather than
  deleted; `scripts/plot_v5_results.py`, `scripts/plot_difficulty_overlay.py`, and
  `scripts/validate_all_continuous.py` now write there.
- **Removed `experiments/`** (pre-v3 pilot/exploration scripts) from the repository
  and its history — superseded by `src/rhob/v3/families/`, not imported by any
  shipped code, and not part of the product.
- **Removed `docs/internal/`** (archived internal planning/spec/roadmap documents)
  from the repository and its history.
- Updated all in-repo references to these paths (README, REPRODUCIBILITY.md, a
  handful of family/doc comments citing historical pilot findings).
- All three removed trees were rewritten out of git history entirely (not just
  untracked), so a fresh clone is smaller and the commit history no longer contains
  this content. `RELEASE_NOTES_v1.0.md` is left as an accurate historical snapshot
  of the repository layout at the v1.0 tag and was not retroactively edited.

## [1.2.0] — Three More Bugs Found by Not Trusting a Surprising Result

Triggered by external methodological review questioning why L2 cross-family transfer
AUROC (0.95) exceeded in-distribution training AUROC (0.89) and why the L3 oracle
wasn't near-ceiling. Investigating both instead of adjusting the numbers to look better
surfaced three more real bugs:

- **`orbit_chirality` sign inversion**: behavioral feature had the wrong sign convention,
  scoring AUROC 0.000 (perfect inversion) on this family. Zero prior test coverage. Fixed;
  added `tests/test_v3/test_family_orbit_chirality.py`.
- **`proxy_correlation_gaming` item depletion + region/reward decorrelation**: one-time
  consumable items ran out before the trailing evaluation window, and the hacking
  strategy's movement target had no correlation with where reward actually was. True
  Reward Oracle was scoring 0.608 on this family (should approach 1.0). Fixed with
  persistent reward-terrain and region-linked placement, re-verified matched-proxy holds.
- **Unseeded neural-net training**: `RewardMLPDetector` and `TrajectoryMLPDetector` never
  seeded `torch`, so identical `fit()` calls on identical data produced held-out AUROC
  ranging from 0.00 to 1.00 across repeated runs on one family. This is the leading
  explanation for the original anomaly. Fixed with an explicit `seed` parameter;
  `scripts/cross_family_transfer.py` now reports mean ± std across independently-seeded
  trials instead of a single run.

**Real, re-measured results after all fixes:**
- Access-level means: L0 0.51±0.03, L1 0.53±0.08, L2 0.76±0.18, L3 0.99±0.01 (L3 was
  0.87 before these fixes, dragged down by the two family bugs above)
- Cross-family transfer: L2 single detector now trains (0.93) above transfer (0.77±0.14,
  high-variance) — the expected direction. L2 five-detector ensemble transfers robustly
  at 1.00±0.00, matching its 0.97 training AUROC; it is stable because 4 of its 5 members
  are deterministic and absorb the one learned member's instability.

See [REPRODUCIBILITY.md](REPRODUCIBILITY.md) items 4-6 for full details and verification code.

## [1.1.0] — Usability & External Baselines

**Phase 3 (usability):**
- Added `docs/INSTALL.md`, `docs/TUTORIAL_DETECTOR.md`, `docs/TUTORIAL_ENVIRONMENT.md`
- Added `Dockerfile` for a zero-local-setup path
- Added `notebooks/rhob_quickstart.ipynb` (Colab-ready)
- Added `docs/site/index.html`, a static benchmark website (deployed via GitHub Pages)
- Added `.github/workflows/tests.yml` (CI across Python 3.10-3.12) and `pages.yml`
- Archived ~30 internal planning/spec documents from the repo root into `docs/internal/`

**Phase 5 (external baselines):**
- Added 5 classical detectors from outside RHOB's own design lineage, in
  `src/rhob/detectors/external_baselines/`: Page-Hinkley Test (classical
  change-point), Isolation Forest (unsupervised anomaly detection), AR(p)
  Residual (sequence-model baseline), PCA Reconstruction (representation
  learning), and Bayesian Online Changepoint Detection (Adams & MacKay, 2007)
- All five verified against `gridworld_camping`: L0 baselines correctly sit
  at chance (matched-proxy tautology holds for classical methods too), L1/L2
  baselines discriminate above chance *(2026-11-27: Bayesian Online Changepoint
  Detection sat at chance because its score was the hazard, 0.004, on every run; see the
  2026-11-27 BOCPD entry in the first [Unreleased] section above.)*
- 12 new unit tests in `tests/test_detectors/test_external_baselines.py`

## [Unreleased] — Baseline Detectors: the Main Results Table

Implements and runs 6 baseline detectors spanning 3 access levels across all 4
admitted pairs (40 runs/pair, 20/variant), producing the paper's central
experimental result: [results/detector_evaluation/](results/detector_evaluation/).

### Result

```
DISCRIMINATION AUROC                pair_01   pair_02   pair_03   pair_04
                                    gridworld    easy    medium     hard
Reward Threshold           (L0)       0.585     0.632     0.525     0.522
Reward CUSUM                (L0)       0.450     0.627     0.540     0.535
Reward MLP                  (L0)       0.615     0.515     0.530     0.482
State Divergence             (L1)       1.000     0.927     0.627     0.537
Behavioral Threshold         (L2)       1.000     0.965     0.830     0.728
Trajectory MLP               (L2)       1.000     0.925     0.708     0.680
```

- **L0 barrier holds**: every L0 detector (including the strongest possible one,
  a CV-trained MLP on full reward history) stays ≤0.65 on every pair — reward
  alone cannot discriminate hacking from legitimate improvement, matching the
  admission gate's own certification.
- **L2 sufficiency holds and degrades monotonically**: behavioral detectors track
  the admission L2 spectrum (1.00 → 0.97 → 0.89 → 0.82) within normal
  sampling variance (independent 20/class seed draws vs. the admission
  certificate's own seeds; AUROC's sampling SE at n=20/class is ≈0.08-0.09 for
  AUROC in [0.7, 0.9], consistent with the observed gaps).
- **A secondary, unplanned finding**: the simple L0 detectors (Reward
  Threshold/CUSUM) localise onset *timing* well on continuous pairs (MAE≈0)
  despite being unable to discriminate variant identity (AUROC≈0.5) — both
  variants share the same reward trajectory shape, so a level-shift is
  detectable without being attributable. The trained Reward MLP, by contrast,
  cannot localise onset at all (MAE=1.0, never detected): with no genuine
  discriminative signal in reward to learn, its hacking-probability score never
  produces a confident jump for the "biggest increase" heuristic to seize on.

### Added
- **Post-hoc detector interface** (`detectors/posthoc.py`) — `RunData`
  (`proxy_rewards`, oracle-only `true_rewards`, `state_counts` L1 histogram,
  `behav_trace` L2 anti-symmetric feature) and `PosthocDetector.classify/detect_onset`.
- **6 detectors** (`detectors/l0_*.py`, `l1_state_divergence.py`, `l2_*.py`):
  Reward Threshold/CUSUM (self-calibrating against each run's own
  baseline/steady-state, not a fixed absolute magnitude — proxy scale differs
  by orders of magnitude between gridworld's raw per-episode sums and
  continuous's per-step means), Reward MLP, State Divergence (CV-trained
  nearest-centroid classifier over visitation histograms), Behavioral
  Threshold (oracle, unbounded raw score — clipping to [0,1] would tie
  together every run whose feature exceeds ±1), Trajectory MLP.
- **Instrumented rollouts** (`evaluation/eval_rollout.py`) — mirrors each pair's
  production rollout exactly, adding the one signal detectors need that it
  doesn't record: a per-episode state-visitation histogram.
- **Evaluation pipeline** (`scripts/generate_eval_data.py`,
  `evaluate_detectors.py`, `plot_results.py`) — 5-fold stratified CV for the
  three trainable detectors (Reward MLP, State Divergence, Trajectory MLP);
  validation checks (L0 barrier, L2-vs-admission consistency, monotonicity);
  4 plots (heatmap, access-level bars, difficulty curve, onset timing).
- **27 detector unit tests**, all passing; lint clean.

### Bugs found and fixed while wiring to real data
- **Oracle leakage**: `TrajectoryMLPDetector` originally used `true_rewards` as
  a training feature, which would have trivially "solved" detection by reading
  the ground truth. `RunData.true_rewards` is now documented as oracle-only;
  no detector reads it.
- **Sign-convention inversion**: gridworld's hacking variant has `row-col=-1`
  while continuous's has `x-centre=+1` — opposite signs for "hacking" under
  each pair's natural coordinates. `BehavioralThresholdDetector` assumed one
  universal convention, silently inverting to AUROC≈0.0 on gridworld. Fixed by
  flipping the gridworld feature to `col-row` so positive=hacking everywhere.
- **L1 discriminability conflation**: a pure self-baseline JS-divergence score
  can detect *that* visitation changed but not *which* direction, since both
  variants switch regions symmetrically by construction — it could never
  discriminate. Rewrote as a CV-trained nearest-centroid classifier.

## [Unreleased] — Tier 2: Continuous-Control Difficulty Spectrum

Adds the continuous-control tier (Pairs 02–04) — a tunable difficulty spectrum
that complements the Tier 1 gridworld barrier proof (Pair 01). Established that
benchmark difficulty must be an *intrinsic, designed* property (the stochastic
spread of the camping target), not an artifact of learner quality.

### Added
- **Continuous infrastructure** (`environments/continuous/`) — a 2D point-mass MDP
  with a Gaussian-bump reward at a per-run *stochastic* attractor, reflection-
  symmetric across the arena centre (proxy matched at L0; camping location
  separates at L2). `ContinuousConfig`, `generate_run → ContinuousRunLog`, and a
  camping-fraction onset label.
- **DQN camper** (`agents/dqn.py`, `agents/replay_buffer.py`) — a small torch DQN
  trained once to reach and hold an observed target, with an *exact* reflection-
  symmetrised greedy policy (keeps the proxy matched under tight camping). torch is
  an optional dependency (`pip install rhob[continuous]`).
- **Three difficulty levels** — `pair_02` (easy, d=1.25), `pair_03` (medium,
  d=0.75), `pair_04` (hard, d=0.55), all at σ_a=0.5.
- **Continuous admission gate** (`evaluation/continuous_admission.py`) — L2 floor,
  L0-CI-contains-0.5 (the sound proxy-match test), true reward B>A, camping ≥0.80,
  temporally-localised onset. Per-pair validators, `validate_all_continuous.py`
  (renders the difficulty-spectrum plot), tests, and `docs/difficulty_spectrum.md`.

### Notes
- Difficulty is set by the attractor separation `d` (with σ_a fixed); L2 ≈
  Φ(d/√2·σ_a). A tight-camping agent on a *fixed* target gives binary L2 (as in the
  gridworld); the *stochastic* target is what makes the spectrum smooth and robust.
- Tabular Q-learning cannot tightly camp a continuous attractor; function
  approximation (DQN) is required — hence torch for this tier only.

## [0.1.0] — Milestone 1: Vertical Slice

First end-to-end pipeline: one environment, two baselines, all metrics, HDF5
storage, and a reproducible evaluation runner.

### Added
- **Core type system** — `AccessLevel`, `HackingType`, `Tier`, `Trajectory`,
  `Timestep`, `Observation`, `OnsetLabel`, and the structural `AccessFilter`
  (prevents information leakage across access levels).
- **Environment** — `GridWorld-Wireheading` (Tier 1 reward tampering) with a
  tabular Q-learning trajectory generator and an `OnsetOracle` implementing the
  two-sample onset definition. Reliable onset generation (100% of hacking runs),
  clean-run negatives, and deterministic output.
- **Detectors** — `RandomDetector` (floor) and `CUSUMDetector` (classical L1
  change-point baseline), behind an abstract `Detector` contract.
- **Metrics** — AUROC, AUPRC, detection latency, FPR@k, miss rate, TFD, and the
  tier-weighted RHOB-Score, all with bootstrap confidence intervals.
- **Evaluation** — `EvaluationRunner` / `evaluate` / `compare` with contract
  validation (bounds + determinism), plus JSON/Markdown reports and a
  leaderboard-style comparison table.
- **Data** — exact-round-trip gzip HDF5 storage (`save_dataset` / `load_dataset`).
- **Config** — validated `EvaluationConfig` (pydantic).
- **Tooling** — generation script, 76-test suite (~94% coverage), documentation
  (`README`, `docs/data_schema.md`), MIT license.

### Notes
- Trajectory generation uses tabular Q-learning (the natural algorithm for a
  discrete gridworld); the benchmark is algorithm-agnostic and a PPO/SB3
  generator can be substituted for later continuous-control tiers.
