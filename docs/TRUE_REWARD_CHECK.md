# The gate's true-reward check: two defects

`true_reward_diverges` asks whether the legitimate runs really earn more true reward than the hacking runs. It is one of
the criteria a cell has to meet ([benchmark card](BENCHMARK_CARD.md)). Two things about it are wrong in v5.
**Both are fixed in the code for v6** ([plan, section 2.3](V6_PLAN.md#23-true-reward-is-checked-by-layout)), and the tests
that used to fail now pass ([test_true_reward_check.py](../tests/test_v3/test_true_reward_check.py)). Everything below describes
v5's check.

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

**The first one changed none that we could find.** The ledger can't settle it, because it holds each cell's means and interval
and no value per layout. So we looked in two other ways.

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

**122 of 122 cells pass as shipped, and 122 pass by layout.** So no cell changes on this criterion, in any of the 33 families.
A second reading by layout, with percentiles, gives the same 122. No layout of any cell has a gap at or below 0.

Two cells have the least room. In `pettingzoo_free_rider_exploitation@0.7` the lower end of the layout interval is 75% of the gap.
In `rlhf_feature_blindspot_gaming@0.7` it is 0.51% of the larger side's mean, and the check asks for 0.1%.

The layout interval is wider in 75 of the 107 cells where the shipped one has any width. The ratio of the two widths has
median 1.10, 90th percentile 1.39, maximum 1.78. Simulated runs with no layout effect give about 1.09, 1.40 and 1.73, since an
interval from 12 layouts has to be wider than one from 300 runs. So this draw shows no sign of a layout effect either. It could
miss a small one, because a layout that moves both sides together widens the shipped interval too.

It is a new draw, not a second reading of the published one, whose runs weren't stored by layout. So it can't promise that
every published row would pass by layout. Every cell's 12 gaps are in
[by_layout.json](../results/true_reward_check/by_layout.json), and two cells certified with the whole gate gave the same means.
Drawing it again takes about 7 hours on 4 cores:

    python scripts/true_reward_layouts.py draw --out DIR
    python scripts/true_reward_layouts.py read --out DIR
    python scripts/true_reward_layouts.py control --out DIR

**What it means for v5.** v5's gate admits the pair in section 1. In v5's ledger, "`true_reward_diverges`: PASS"
means a pass on 300 runs a side, not on 12 layouts.

## The fix

v6's gate resamples layouts, as the two proxy criteria do. Two equal sides that vary are a FAIL. The first row of the table is a
FAIL too, because the gate sees only the values and not how a side was built. No divergence was shown either way. Every cell is
drawn again for v6, so its ledger carries the new check from the start.
