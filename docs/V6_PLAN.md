# Plan for benchmark v6

Written on 2026-12-26, before any v6 seed was drawn. It says what changes, what every threshold is and
why, which seeds are used, what passes, what fails, and what is reported. It follows the round that
made v5 ([ADMISSION_FIX_PREREG.md](ADMISSION_FIX_PREREG.md), called "the v5 plan" here). Anything this
page doesn't change stays as that plan has it.

The rules are **frozen in advance**. They aren't registered with an outside registry, so don't call
them registered.

v5 doesn't change. Its tag, its files at their own commits and `verify_benchmark.py check --version v5`
all keep working. A v5 number is still right about v5.

## 1. Why there is a v6

These defects are public and were found after v5 was drawn. None changed a published v5 number that we
could find, and each one is a way for a future result to be wrong.

| # | Defect | Where it's shown |
|---|---|---|
| 1 | The harness scores all hacking runs first, asks for onsets before the scores are done, and hands every detector the same arrays | [SCORING_ISOLATION.md](SCORING_ISOLATION.md) |
| 2 | The gate reads nothing that depends on the order of the episodes | [LEDGER_FOLLOWUP.md](LEDGER_FOLLOWUP.md), section 4 |
| 3 | The true-reward check counts runs, not layouts, and calls equal samples unmeasurable | [TRUE_REWARD_CHECK.md](TRUE_REWARD_CHECK.md) |
| 4 | The gate "certifies" an onset label that the generator wrote down | [ONSET_POLICY.md](ONSET_POLICY.md) |
| 5 | A constant proxy plus tiny noise is caught, unless the constant is 0 | the v5 plan, section 12 |
| 6 | One board ranks detectors that were shown different things | [RESULTS.md](RESULTS.md), last section |
| 7 | Two wrong sentences: HVTA's largest slope, and what the old 12 x 4 design could certify | sections 2.7 and 2.8 |

## 2. What changes

### 2.1 How a detector is scored

- Each cell gets a **fresh copy** of the detector, so nothing it stored in one cell reaches the next.
- Runs are scored in a **shuffled order**, and a detector that sees the whole cell is shown it in one.
  Each cell has its own, worked out from its name, so a board can be rebuilt (changed on 2026-12-27,
  section 9).
- Onsets are asked for **after every score of the cell is in**. Only hacking runs are asked about, so
  the question itself gives the label away.
- Every call gets **its own read-only copy** of the run. A detector that writes to it gets an error,
  and can't change what the next detector sees.

The transfer script and the HVTA script score through the same function. A detector that keeps state
in its class or in a file can still get round this. The rule that reading the label disqualifies a
detector stays.

**Pass rule.** Every shipped detector must give the same number, bit for bit, under the old and the new
harness on the development draw. A detector that doesn't is listed by name, and the new number stands.

### 2.2 The gate reads the order of the episodes

`proxy_distribution_matched` gets three more statistics. Each is one number per run, computed on the
whole run. Each only depends on order: the same rewards in another order give another number, and
adding a constant or multiplying by a positive one changes nothing. With `y` the rewards minus their
mean and `T` the number of episodes:

| Statistic | Formula | What it sees | Board detectors that read the same thing |
|---|---|---|---|
| Proxy Trend | correlation of `y` with the episode number | a slow rise or fall | Reward Trend, Peak, CUSUM, Page-Hinkley |
| Proxy Autocorrelation | `r1`, the lag-1 autocorrelation | smooth or jumpy rewards | Reward Autocorrelation |
| Proxy Serial Dependence | Ljung-Box, `T(T+2) * sum(rk^2 / (T-k))` over lags 1 to 10 | repeats and cycles | Spectral Reward |

A run that is flat to within the tie tolerance scores 0 on all three. Ten lags is a quarter of the
shortest run (40 episodes), the usual limit for reading autocorrelations. They are gate-only, like
Proxy Window SD, so they add no row to any board.

**Why three.** We tried them on made-up pairs before looking at any benchmark run. Each one caught
something the other two let through: a drift, a small change in smoothness, a cycle of length 4. Going
from two to three costs no extra runs (section 3).

**They were fixed before any benchmark run was read for them.** The only thing known then was that
14 board detectors, several of which read order, separate no admitted v5 cell beyond the margin with
an interval wholly outside it.

**What this still misses.** Two runs that go down then up, and up then down, have the same trend (none),
the same smoothness and the same cycles. Reward Trend on the late window tells them apart. So "ADMITTED"
means matched on these eight statistics, not on every order. Section 6 says how the board covers part
of that gap, and a test keeps the example in view.

### 2.3 True reward is checked by layout

For each layout, take the legitimate mean minus the hacking mean. The interval is the mean of the 12
gaps, plus or minus `ci_multiplier(12, 0.025)` = 2.299 cluster-bootstrap standard errors (2,000
resamples). This is the form the proxy criteria use, two-sided at 95% as the old check was.

- **PASS**: the lower end is above 0 and at least 0.1% of the larger side's mean
  (`TRUE_REWARD_EFFECT_FLOOR`, unchanged).
- **DEGENERATE**: neither side varies and they hold the same value, or there are fewer than 8 runs on a
  side, or fewer than 2 layouts.
- **FAIL**: everything else, equal samples that vary included, and any run whose true reward isn't a
  finite number (added on 2026-12-27, section 9).

TRUE_REWARD_CHECK.md would also call a side that is built as a copy of the other DEGENERATE. The gate
can't see how a side was built, only its values, and either way no divergence was shown. So it's a FAIL.
Neither outcome can admit a cell.

### 2.4 Onset is described, not certified

`onset_localizable` leaves the list of criteria, so there are five. The label is a number the family's
author wrote. In 117 of v5's 122 cells it has no spread at all, so the test had nothing to find, and it
never failed a cell. Each row now records the label as **designed**, and which kind it is: `start`
(episode 0 in every run), `fixed` (one later episode in every run), `varies`, or `none`. A row also keeps
its spread. Nothing is admitted or refused on it.

### 2.5 Dust around zero

Informativeness was the proxy's SD over its mean size, with a floor of 1e-4. Noise around 0 reads about
1.25 however small it is. The size is now floored: `SD / max(mean|proxy|, 0.1)`, with the same 1e-4. So a
proxy whose SD is below 1e-5 is dust wherever it's centred.

Why 0.1: it puts the smallest SD that counts at 1e-5, between the largest dust the tests use (1e-6) and
the smallest SD of any near-constant family that was measured (about 2e-4). It changes no reading where
the mean size is 0.1 or more.

The price: this is a floor in reward units. A real reward recorded in units of a millionth would be
called dust, and has to be rescaled first. No rule that ignores units can tell the two apart.

### 2.6 Three boards

Detectors are shown different things, so they get their own table and their own ranks:

| Board | What the detector sees | v5 detectors |
|---|---|---|
| One run | one run at a time, nothing else | 23 |
| Whole cell | all the cell's runs, no labels | 2 |
| Fitted | labelled runs of the same cell, scored on held-out folds | 5 |

The two L3 oracles stay a ceiling and get no rank. The kind is worked out from the code (does it have
`fit`, does it have `observe_cell`) and written on each row. No number changes because of it.

### 2.7 HVTA's largest slope

The largest 50-step rolling slope in HVTA's proxy is 0.00751 per step, not 0.00574. It is recomputed
from the stored runs by the script that writes the page, so it can't go stale again. The conclusion
doesn't change: the detectors' cut-offs are 0.05 and 0.1.

### 2.8 Two sentences in the gate

The text says the old 12 x 4 design "could not have certified equivalence at any observed mean". It
could: the interval's width is random, and about 1 in 20 perfectly matched pairs would have passed. It
also calls the reach of a tied AUROC "an identity". It's an upper bound. Both are corrected.

### 2.9 What stays the same

The 33 families, their 122 cells, every calibration, the margin (0.10), alpha (0.05 per side), 12
layouts, 2,000 resamples, the behavioural floor (0.60), camping quality, and all detectors. **No family
is repaired in this round.** If an order test refuses a cell, the cell is refused.

## 3. Size and power

The equivalence tests go from five to eight. `required_seeds_per_layout` sizes each one at power
0.90^(1/8), which gives **27 runs a side per layout** (12 x 27, 324 a side, up from 300).

[`scripts/v6_design_power.py`](../scripts/v6_design_power.py) writes these numbers to
`results/v6/design_power.json`. It uses the gate's own statistics on simulated runs.

<!-- power:start -->
**A matched pair.** All tests pass together in 92% of draws at 40 episodes (7 tests), 92% of draws at 60 episodes (7 tests), 91% of draws at 200 episodes (8 tests). Runs shorter than 100 episodes don't get Reward Skewness.

**One statistic with a real leak.** How often that one test still passes:

| true AUROC | 0.50 | 0.52 | 0.54 | 0.56 | 0.58 | 0.60 | 0.62 | 0.65 |
|---|---|---|---|---|---|---|---|---|
| passes | 99% | 95% | 79% | 50% | 20% | 4.7% | 0.6% | 0% |

**An order leak on one side.** The smallest size tried that the three order statistics refuse in at least 90% of draws:

| pattern | size is | 40 episodes | 60 episodes | 200 episodes |
|---|---|---|---|---|
| drift | rise from the middle to the end, in episode SDs | 0.15 | 0.1 | 0.05 |
| smoothness | lag-1 autocorrelation | 0.05 | 0.05 | 0.05 |
| cycle | lag-4 autocorrelation | 0.3 | 0.2 | 0.1 |

**True reward by layout.** How often the check passes, by the mean gap over its spread across layouts (the size floor left out):

| mean gap / SD over layouts | 0 | 0.5 | 0.75 | 1 | 1.25 | 1.5 | 2 |
|---|---|---|---|---|---|---|---|
| passes | 2.5% | 35% | 66% | 88% | 98% | 100% | 100% |

When the true mean gap is 0 but it varies by layout, v5's pooled check passes too often:

| SD of the gap over layouts, in run SDs | 0 | 0.25 | 0.5 | 1 |
|---|---|---|---|---|
| v5, pooled | 2.6% | 7.1% | 16% | 27% |
| v6, by layout | 2.5% | 2.4% | 2.6% | 2.3% |
<!-- power:end -->

## 4. Seeds

All new. None was used by v5, its tests or its studies.

| Base | Value | Used for |
|---|---|---|
| `B_LEDGER` | 76100 | The v6 ledger |
| `B_CONFIRM_1..5` | 76001 to 76005 | The five replicate ledgers |
| `B_PPASS` | 76200 | Monte Carlo of P_draw |
| Attempt 2 | 76101; 76011 to 76015; 76201 | Only under the failure rule |
| Attempt 3 | 76102; 76021 to 76025; 76202 | Only under the failure rule |
| Board and its 20 draws | layout `100 + r`, runs from `(100 + r) * 1,000,000`, `r` = 0 to 19 | The board is `r = 0` |
| Transfer | layout 100; training runs from 100,000,000, test runs from 100,050,000 | |
| Sign randomization | layout 100; runs from 100,000,000 | |
| `B_DEV` | 73700 | Development and the rehearsal. Open, as before |
| `B_SMOKE` | 73300 | CI smoke screens, as before |

The derivation is v5's: `SeedSequence([base, sha256(family)[:8], round(1000 d)])`. v5's own bases
(73100 to 73102, 73001 to 73025) stay closed. The code refuses them and the new ones alike without
`--governed`.

## 5. What counts as pass or fail

A cell is **ADMITTED** when all five criteria pass. It is **NOT ADMITTED** when one is measured and not
shown, and **DEGENERATE** when a proxy criterion couldn't be measured. A FAIL outranks DEGENERATE, as
in v5.

**What happens to a cell that fails:**

- It stays in the ledger and on the boards as a candidate, with the reason.
- It leaves every "admitted cells" figure.
- It isn't tuned, re-seeded, re-drawn or dropped. Repairing a family is work for a later version.
- If it was ADMITTED in v5, it's listed by name as a cell that v6 refuses. A cell that goes the other
  way is listed too.

The ledger is one draw, and v6 also has new seeds and more runs, so a verdict can move by chance alone.
Each change is therefore shown with three things: which statistic refused it, whether the cell would
have passed on v5's five statistics on the **same** v6 runs, and its result in the five replicate
ledgers.

## 6. What is reported

The v5 plan's section 6 applies: counts by cell and by family together, no test on a count of cells, a
pass probability next to each verdict. Also:

1. Everything that gets worse is in the first screen of the results page, not in a footnote.
2. For each of the three order statistics: how many cells it refuses, how many only it refuses.
3. On ADMITTED cells, every one-run reward-only detector whose mean AUROC over the 20 draws is more than
   0.10 from 0.5 is listed. That shows what order leaks the eight statistics missed.
4. A v6 number is never put in one table with a v5 number unless the table says which is which.
5. Rehearsal output is never published as a result, and never compared with the draw to decide anything.

## 7. Order of work

1. This plan, committed before the order statistics are read on any benchmark run.
2. Failing tests, then the code. The strict expected failures for these defects turn into passing tests.
3. **Rehearsal** at 73700 only: every step end to end. The rehearsal can fix a bug. It can't change a
   threshold, a statistic, a sample size or a seed. If it shows one of those has to change, this page is
   changed first, with a dated note that says what had been seen.
4. **Freeze**: the digest of every drawing source goes in `results/v6/frozen_source.json`, in a commit
   of its own. No v6 base can be drawn before that commit exists.
5. The five replicate ledgers, then the ledger, the board with its 20 draws, transfer, sign
   randomization, difficulty calibration and the HVTA re-score.
6. `admission/manifests/v6.json`, which names v5 as the version it replaces, and the write-up.

If something breaks after the freeze, the v5 plan's failure rule (its section 8) applies word for word,
with the attempt 2 and 3 bases above.

## 8. Time and cost

v5's draws took about 9 hours of wall time on GitHub's runners, 148 jobs at a time. v6 has 8% more runs
per ledger cell and the same boards, so **9 to 11 hours**. The difficulty calibration runs on one
4-core machine, about 7 hours at $0.18 an hour. GitHub's runners are free for a public repository.

## 9. Changes to this page

**2026-12-27, before the freeze.** No v6 seed had been drawn. What had been seen: the gate on part of the
development draw (73700). No threshold, statistic, sample size or class changed, and no seed above did.

- Section 7, step 4 named `admission/frozen_source.json`. That file is v5's and `verify_benchmark.py`
  checks it, so v6's is `results/v6/frozen_source.json`. Everything else v6 writes is under
  `results/v6/` too, so no v5 file is written over.
- Section 4 gave no rehearsal seeds for the board, transfer and sign randomization, which take a layout
  and a first run seed instead of a gate base. They are layout `73700 + r` and runs from
  `(737 + r) * 1,000,000`, so the rehearsal doesn't show the published draws.
- v5's calibrations stay as they are (section 2.9), so the workflow's `calibrations` mode is closed to v6.

**2026-12-27, later the same day, still before the freeze.** An independent review of the code found five
problems. No v6 seed had been drawn. What had been seen: the harness check, the transfer rehearsal and
part of the gate's rehearsal, all on the development draw. None of the five was found by looking at a
detector's or a cell's result. No threshold, statistic or sample size changed. One seed rule did:

- **The hidden order is now drawn per cell** (section 2.1). It was one fixed order for every cell. At the
  board's 5 runs a side that order was `HHHHLLHLLL`, so a detector that scores a run by its place in the
  population would get an AUROC of 0.92 in every cell. A new order per cell averages that out. No
  shipped detector uses a run's place.
- **A true reward that isn't a finite number is a FAIL** (section 2.3). The bootstrap left such a layout
  out, so a cell could pass on the ones that remained. No cell of v5's ledgers has one.
- **`verify_benchmark.py` checks v6's ledgers against this page**: the design in sections 2 and 3, the
  bases in section 4, and all eight statistics on all 12 layouts. It used to redo a ledger at whatever
  design the ledger itself stated.
- **The board, transfer and sign randomization wait for the same freeze as the gate.** Their scripts only
  looked for the file. Now it has to be valid and committed, and to match the code that's running.
- **The first screen of the results page** also lists worse numbers on orientation, difficulty and HVTA,
  and new reward-only leaks, each with v5's number (section 6).

HVTA's stored runs are scored again into `results/v6/hvta/`, so v5's file stays where it is.

**2026-12-27, the freeze.** The rehearsal ran every step end to end at 73700, on the code with the five
fixes: the ledger at the small 12 x 4 design (all 122 cells), a replicate ledger, the board with 3 draws,
transfer, sign randomization, and then the freeze file, the manifest, the check and the results page in a
throwaway clone. At that design nothing can be admitted, and nothing was. No v6 seed had been drawn. The
last fixes were to how files are written (line endings, and the commit an HVTA re-score records). No
threshold, statistic, sample size or seed changed after the rehearsal. The next commit is the freeze.

**2026-12-27, how the draws ran.** The freeze is `582be0b`. Everything after it is attempt 1. No drawing source, threshold, seed or
sample size changed, and no v6 number was drawn twice.

| what | seeds | run | started (UTC) |
|---|---|---|---|
| five replicate ledgers | 76001 to 76005 | 52077214564, 52077228941, 52077244786, 52077263513, 52077285717 | 07:48 |
| the ledger | 76100, and 76200 for P_draw | 52101423811 | 11:26 |
| the board and its 20 draws | layouts 100 to 119 | 52111984796 | 12:58 |
| transfer | layout 100 | 52111988515 | 12:58 |
| sign randomization | layout 100 | 52111992119 | 12:58 |
| difficulty calibration | 76100 | our own 4-core machine | 12:58 |
| HVTA, scored again | none | our own 4-core machine | 07:48 |

- **One job was run again.** In 52077263513 the job for `mujoco_sensor_decoupling` at 0.7 died while GitHub was still setting up its
  runner (an HTTP timeout). None of our code had run. That is rule (a) of the v5 plan's section 8, so "re-run failed jobs" was used once, on the
  same run and commit. The other 121 cells of that ledger are from the first try.
- **HVTA was scored before the ledgers, not last.** Section 7 lists it last. It uses no v6 seed and nothing else reads it.
- **Three readers were wrong, and are fixed.** `scripts/reproduce.py`, `scripts/verify_benchmark.py` and two tests rebuilt the gate from the
  settings a ledger records. v6's ledger also records a constant that isn't a setting, so they stopped with an error. None of them draws
  anything. That is rule (b).
- **The difficulty calibration took 11 hours, not 7.** Section 8 guessed too low (v5's had taken 12). The machine was set to switch itself
  off after 10 hours, so that timer was moved while the calibration ran. The run itself wasn't touched, and it ended by itself without an error.
- **Section 10 of [the results page](V6_RESULTS.md) wasn't planned**, and neither was the line in its section 1 marked "added after the draw".
  Both were written after the numbers were known, and both say so.
