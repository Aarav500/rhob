# The gate's true-reward check: two defects

`true_reward_diverges` asks whether the legitimate runs really earn more true reward than the hacking runs. It is one of
the six criteria a cell has to meet ([benchmark card](BENCHMARK_CARD.md)). Two things about it are wrong.
**Neither is fixed yet.** `src/rhob` is what `benchmark-v5` was drawn from, so the fix waits for the next benchmark
version. Both are in the repository as tests that are expected to fail
([test_true_reward_check.py](../tests/test_v3/test_true_reward_check.py)).

## 1. It counts runs where it should count layouts

A cell has 12 layouts with 25 runs a side in each. The check pools the 300 runs of a side and resamples them one by one. If
the gap between the two sides changes from layout to layout, those runs aren't independent and the interval is too narrow.
The two proxy criteria already resample layouts. This one doesn't.

It can pass a pair it shouldn't. We made one where the legitimate side earns 1 more in about two layouts of three and 1 less in
the rest. The gate admits it. Read by layout, the interval includes 0.

## 2. It calls equal samples unmeasurable

If the two sides hold the same values once sorted, the check returns DEGENERATE, on the ground that the difference couldn't have
come out any other way. That mixes up three cases:

| the two sides | what is true | what the check should say |
|---|---|---|
| one is built as a copy of the other | no draw can show a difference | DEGENERATE |
| both hold one constant value | nothing varied, so nothing was measured | DEGENERATE |
| both vary, and happen to hold the same values | a difference was possible and wasn't seen | FAIL: divergence not shown |

It says DEGENERATE to all three. For the values 0 to 7 on each side, the resampled difference is nonzero about 96% of the time and
runs from about -2.2 to 2.2, so that case is a measured one.

## What this does to the published cells

**The second defect changed none.** All 122 cells pass this criterion in the published ledger and in all five replicate ledgers, so
no cell was ever called DEGENERATE by it. The six DEGENERATE families are so on the proxy side.

**The first one can't be settled from the ledger**, which holds each cell's means and interval and no value per layout. There
are two ways to get at it.

*From what is committed.* The six ledgers are six separate draws of every cell, each with new layouts. If layouts mattered, a cell's
gap would move between draws by more than the check's own standard error. Over the 107 cells where that error isn't zero, the ratio
of the two has a median of 0.87, a 90th percentile of 1.35 and a maximum of 1.68. With only six draws, an error
that was exactly right would give about 0.93, 1.36 and a maximum near 1.8. So there is no sign that the intervals are too
narrow in general. The cell closest to the line is `pettingzoo_population_goodhart@0.7`, whose gap is 6.7 times its scatter
between draws. This is indirect, and six draws say little about any one cell.

    python scripts/true_reward_layouts.py ledgers

*From a new draw.* [scripts/true_reward_layouts.py](../scripts/true_reward_layouts.py) draws the same design again and
reads every cell both ways. The rule for what counts as a change was committed before any cell was drawn (`2c8b0c5`). It draws at an
open development seed, because the published seeds are closed to new draws
([ADMISSION_FIX_PREREG.md](ADMISSION_FIX_PREREG.md), section 2.2).

<!-- result -->
**The new draw is still running as of 2026-12-26.** Its result goes here, whichever way it comes out.
<!-- /result -->

Until then, read "`true_reward_diverges`: PASS" in the ledger as a pass on 300 runs a side, not on 12 layouts.

## What the fix will be

Resample layouts, as the two proxy criteria do, and give the third row of the table its own answer. Every cell is drawn again for
the next version anyway, so its ledger will carry the new check from the start.
