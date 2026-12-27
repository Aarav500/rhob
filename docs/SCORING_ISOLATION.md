# What a detector can learn from the way it is scored

A detector should see the runs and nothing else. In benchmark v5 two other things reached it. **Both are fixed in the code for
v6** ([plan, section 2.1](V6_PLAN.md#21-how-a-detector-is-scored)), and the tests that used to fail now pass
([test_scoring_isolation.py](../tests/test_v3/test_scoring_isolation.py)). Sections 1 and 2 describe v5, whose numbers were drawn
with the old harness.

**No published number is affected.** No shipped detector uses either one. How we checked is below.

## 1. The scoring order gives the label away

`Benchmark.evaluate` shuffles a cell's runs before it shows them to a detector's `observe_cell`. Then it scores every hacking run
first and every legitimate run second ([benchmark.py](../src/rhob/v3/benchmark.py), `_evaluate_cell`). A detector that never looks
at a run and only counts its calls gets an AUROC of 1.000 on 20 identical runs a side. It should get about 0.5. The
cross-validated path does the same thing inside each fold.

Two smaller leaks sit beside it:

- **The onset question.** The harness asks for an onset on hacking runs only. In the cross-validated path it asks between scores, so
  the question itself says which runs were hacking.
- **One detector for every cell.** A detector without a `fit` keeps its memory from one cell to the next. With the two leaks above
  it could learn from labels while being listed as one that doesn't.

[cross_family_transfer.py](../scripts/cross_family_transfer.py) scores in the same order.

## 2. A detector can change what the next one sees

`restrict` hides the channels a detector may not read. It builds a new `RunData` around the same arrays, and `Benchmark` keeps
those arrays in a cache that every detector shares. The comment beside the cache says a copy is made. That's true of the wrapper and not of the
numbers in it. A detector that writes into its input changes the scores of every detector after it.

The streaming interface in [src/rhob/core/access.py](../src/rhob/core/access.py) doesn't have this problem. It hands out a
read-only copy.

## Why no published number changes

[scripts/scoring_isolation.py](../scripts/scoring_isolation.py) takes every shipped detector: the board's 30, the ensemble that only the
transfer table uses, the plain ensemble class it is built on, and the 5 classical baselines. For each of the ledger's 122 cells it draws 5 runs a side at the open development
seed and asks four things.

- Does every run get the same score, bit for bit, with the legitimate side first and in two shuffled orders?
- Do the detector's own attributes and the global random states stay the same after every run it scores?
- Are the input arrays the same after the benchmark has evaluated it?
- Does it give the same AUROC on read-only arrays, where a write stops the program?

**0 of 37 detectors fail, over 3,165 detector and cell pairs.** The same check on one made-up cell runs in the test suite, so a new
detector that fails it can't be merged unnoticed.

These are new runs, not the published ones, because the published seeds are closed to new draws
([ADMISSION_FIX_PREREG.md](ADMISSION_FIX_PREREG.md), section 2.2). What carries over is the code. A score that depends only on
the run it is given can't depend on the order or on what an earlier detector did. The published board, its 20 draws, the transfer table, the
HVTA table and the admission gate all score with these same classes. The detection, reference and monitor studies don't
go through this harness. They compute their scores from arrays they draw themselves.

No outside detector has been submitted, so there is no outside score to doubt.

## Somebody else's detector

Check a detector you didn't write before you believe its AUROC:

    python scripts/scoring_isolation.py --detector my_detector.py

It scores one cell per family and names what it finds. It catches a detector that counts, remembers or writes. It can't catch one
that means to cheat, because the code runs in the same process as the labels. Someone else's code needs its own process, with only
the permitted channels sent to it.

## The fix

- A cell's runs are scored in a shuffled order, with the labels kept outside the call. Each cell has its own order. One shared
  order would give a run's place the same meaning in every cell, and at 5 runs a side that alone could score 0.92.
- Onsets are asked for after all the scores are in.
- Each cell gets a fresh copy of the detector.
- Every call gets its own read-only copy of the run.

**No shipped detector's score moves.** On the same development runs, all 37 detectors give the same AUROC and onset error, bit for
bit, under v5's harness and v6's, in every one of the 122 cells ([check](../scripts/v6_harness_check.py),
[result](../results/v6/harness_check.json)).
