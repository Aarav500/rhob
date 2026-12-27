# How far off `cannotfail power` is when its assumptions are wrong

`cannotfail power` answers from formulas. They assume independent items, no tied scores, and layouts that don't differ. We
simulated the tests themselves on data that breaks those assumptions one at a time
([the script](../scripts/power_under_other_data.py), [every number](../results/power_under_other_data/power.json)). Each figure
below is a share of 10,000 repetitions, so it is good to about 0.01. No RHOB run is used.

**In short:** the figures are good to about 0.05 for untied, independent data. They are wrong, sometimes badly, when items cluster
or when most scores are the same.

## The difference test

How often a two-sided Mann-Whitney test at 0.05 rejects, with 50 items a side:

| Data | True AUROC 0.5 (false alarms) | 0.6 | 0.7 |
|---|---:|---:|---:|
| **what the tool says** | 0.050 | 0.404 | 0.951 |
| independent normal | 0.049 | 0.409 | 0.950 |
| heavy tails | 0.047 | 0.407 | 0.945 |
| a few stand out | 0.047 | 0.414 | 0.942 |
| three times the spread | 0.070 | 0.419 | 0.930 |
| five levels | 0.048 | 0.441 | 0.964 |
| nine in ten tied | 0.050 | 0.722 | 0.997 |
| clustered items | 0.182 | 0.453 | 0.868 |

- **Clustered items break the test, not only the figure.** With 5 items to a cluster and a correlation of 0.3 inside it, 18% of
  matched comparisons are called different, at every size we tried. More items don't help. Test one number per cluster instead.
- **Heavy ties make the test stronger than the tool says.** With nine scores in ten the same, 50 a side finds an AUROC of 0.6 in 72% of
  tries, not 40%. An AUROC of 0.6 is a large gap when most scores can't differ.

## The equivalence test

How often the test certifies a match within 0.10, over 12 layouts:

| Data | 4 a side, true AUROC 0.5 | 10 a side, 0.5 | 24 a side, 0.5 | 24 a side, 0.6 (the edge) |
|---|---:|---:|---:|---:|
| **what the tool says** | 0.000 | 0.542 | 0.975 | 0.030 |
| independent normal | 0.051 | 0.570 | 0.971 | 0.044 |
| heavy tails | 0.053 | 0.578 | 0.970 | 0.049 |
| a few stand out | 0.051 | 0.575 | 0.974 | 0.050 |
| three times the spread | 0.035 | 0.498 | 0.949 | 0.048 |
| five levels | 0.098 | 0.659 | 0.988 | 0.049 |
| nine in ten tied | 0.846 | 0.998 | 1.000 | 0.047 |
| clustered items | 0.001 | 0.107 | 0.686 | 0.050 |
| sides share their noise | 0.547 | 0.996 | 1.000 | 0.023 |
| layouts vary by 0.05 | 0.044 | 0.495 | 0.906 | 0.042 |
| layouts vary by 0.10 | 0.023 | 0.286 | 0.618 | 0.046 |

- **The error rate holds.** At the edge of the margin, where at most 5% should pass, no kind of data passes more than 5.3% at any size.
- **The power doesn't.** It falls when layouts differ or items cluster, and it rises when scores tie or the two sides share their
  noise. The tool and its README called it a ceiling. That was wrong, and they now call it an estimate.

## A claim this corrects

We said the gate's first design, 4 runs a side over 12 layouts, could not have certified a match at any observed mean. **That's too
strong.** The half-width that design is expected to give, 0.117, is wider than the margin of 0.10. But the test uses the half-width in
the data, and that one is sometimes smaller. About 5% of perfect matches pass, and the gate's own code does it
([test_power_under_other_data.py](../tests/test_power_under_other_data.py)).

The conclusion it was used for stands. That design would have turned away about 19 perfect matches in 20, so it was far too small for
an equivalence test. The old sentence is still in the docstrings of `src/rhob/v3/admission_gate.py` and
`tools/cannotfail/src/cannotfail/power.py`. Both files are frozen, the first until the next benchmark version and the second because a
survey plan pins it. **No published number changes.** Every published ledger with this test used 24 or 25 runs a
side, and the gate measures its half-width from the data.
