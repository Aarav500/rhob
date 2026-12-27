# The outside survey, and RHOB's audit of itself

## Does the class occur elsewhere?

A survey of 19 published benchmarks (paper §5 and App. F) split the answer. Its protocol was
committed before any outside score was read, but no third party dated it.
Sub-class B, a score vector with a single distinct value, **did not generalise** and is
withdrawn as a prevalence claim: pooled 0.54%, CI [0.00%, 1.32%]. (The paper sets this beside
58.3% for RHOB itself. No file in this repository computes that figure, so we don't use it.) Sub-class
A, an equivalence asserted from a non-significant difference test, **did**, as coded: 15 of the 77
enumerated preconditions (19.5%), in 4 of 15 benchmarks (26.7%).

**That is a count from this sample and not a prevalence estimate.** The 19 benchmarks were picked by
fixed rules from a few venues. Three of them weren't audited and one had nothing to code. An AI agent did the coding, and
the search terms lean one way (below). It shows the error occurs in published work. It doesn't say how common it is.

**No independent person has coded these.** An AI agent labelled all 77, and the author then checked
its labels with them in view. Reading a non-significant test as "the same" is only an error where a
paper claims sameness, so a second reader could lower the 15. A blind check of all 15 and 16 others
is fixed in advance ([plan, §9.1](SURVEY_AXIS_A_PREREG.md)) and hasn't been done. If its count is
lower, that becomes the figure.

The figure that tends to get repeated, *0 of 77 preconditions are supported by an
equivalence test*, is true and is not the finding. 62 of those 77 rest on no test at all,
and the paper says that pooled number must never be quoted alone. The precondition counts
(15, 62 and 0 of 77) also inherit a bias of the enumeration: its search patterns select
against equivalence-test vocabulary. The planned axis-A remediation (revised patterns, the three unaudited
members, the power re-run; [ROADMAP.md](../ROADMAP.md)) addresses it and hasn't been run. The per-benchmark frame
is transcribed in [`audit/survey_s1_frame.json`](../audit/survey_s1_frame.json).

## Audit another benchmark's preconditions

[`rhob.audit`](../src/rhob/audit/) codes each precondition of a benchmark — what it asserts,
what test backs it, whether a failure was ever shown — and returns a verdict per row:
`degenerate` (D1, measured: the criterion's statistic took one value in every cell that was
drawn, which is observed degeneracy, see [the card](BENCHMARK_CARD.md#observed-or-structural)), `inverted` (an equivalence claim backed by a difference test, or by nothing),
`degeneracy_unguarded`, `undemonstrated`, or `sound`. The rate it reports is inverted over
*equivalence-shaped* preconditions only. It deliberately offers no "supported by an
equivalence test, over all preconditions" rate, for the reason in the paragraph above.

    python scripts/audit_table.py audit/rhob_self_coding.json
    python scripts/coding_worksheet.py emit path/to/skeleton.csv --coders a,b

RHOB codes itself as the calibration. Before the audit, both of its equivalence-shaped
admission criteria come back `inverted`; after it, neither does, and every other criterion
is shown to fail by a probe family built for it
([`tests/test_v3/test_criteria_discriminate.py`](../tests/test_v3/test_criteria_discriminate.py)).
Measured on the 50-cell ledger of the time, the coding left one finding:
`onset_localizable` was `degenerate` (`e9a1ace`). A probe with diffuse onsets does fail it,
but its statistic, `onset_std`, was exactly 0.0 in all 50 of those cells, because in each
of those ten families the onset label is the configured schedule, so it passed every one
by construction. The same fact is why `584ba13` removed the internal onset column from the
leaderboard: it could not fail either, `CellResult` no longer carries it, and it is still
computed only for [`external/hvta/`](../external/hvta/), where the label was not written here.

On the full ledger, first drawn on 2026-11-19, no finding is left
([`audit/SELF_CODING.md`](../audit/SELF_CODING.md)). The protocol codes a criterion
`degenerate` only when its statistic took one value across the whole shipped design, and
over all 122 cells `onset_std` takes 6 distinct values (`cannotfail resolution`: `ok`), so
`onset_localizable` now codes `not_applicable`. The ledger's coverage changed, not the criterion:
`onset_std` is still exactly 0.0 in the 117 cells of the 31 families whose onset label is
the configured schedule, and passes them by construction. It varies only in the five cells
of `continuous_camping` and `gridworld_camping`. The config places their onsets too, but
the label is read off what a trained agent does after the activation episode: a
pre-trained DQN camper in the first, a tabular Q-learner trained on each run in the second.
It passes there as well, at SD 0.59–0.93 episodes against a ceiling of 4.0 and 11.5
against 50, so it fails no ledger cell.
[`results/emergent_pilot/`](../results/emergent_pilot/README.md) (`c6bb6f6`) shows that
authoring is what pins it. With the schedule removed from Pair 01, the code
`gridworld_camping` wraps, its Q-learner still finds the exploit on 40 of 40 seeds, but the
onset label dissolves: the mechanistic onset spreads over episodes 1–246 in two modes, SD
76.5, and fires on 40 of 40 legitimate twins as well.

An earlier coding got this wrong twice: it called three probe-backed criteria
undemonstrated, and it called `onset_localizable` merely undemonstrated, because a
threshold claim was never offered to the degeneracy check. The two instances found after
the paper (`584ba13`, [recorded here](CORRECTIONS.md#two-more-instances-found-after-the-paper)) change no verdict on the 50 cells the ledger
covered when they were found, or in this coding; the `true_reward_diverges` row records the
tie guard. In the full ledger the tie guard fires on no cell, and on the 59 cells whose
horizon is under 100 episodes `proxy_distribution_matched` is computed without Reward
Skewness. The protocol a survey has to follow, fixed before any coding, is
[docs/SURVEY_PROTOCOL.md](SURVEY_PROTOCOL.md).

## The standalone tool, and how it is held to the gate

[`cannotfail`](../tools/cannotfail) packages D1 and D2. It is lifted from the admission gate and held to it by
[`tests/test_cannotfail_parity.py`](../tests/test_cannotfail_parity.py). Its tolerance
resolution is bit-identical to the gate's on adversarial inputs, except that a finite pair
whose difference overflows float64 is ordered rather than tied. Its verdict cuts agree with
the gate's at both boundaries. And fed the gate's measured resolution and informativeness,
it marks the same 30 of the 122 ledger cells degenerate. Its primary resolution counts ties
by exact equality, as a standard AUROC does, so the AUROC range it reports holds for the
number a maintainer actually computes. The same test re-certifies the six DEGENERATE families at the ledger's design and has the tool recompute every resolution and dispersion from the score vectors and proxy streams the gate measured: they must match the gate, re-run on the same machine, bit for bit per layout, the per-cell means must match the ledger (within 1e-12 for resolution, 1e-6 relative or 1e-15 absolute for informativeness), and the tool must call each of those cells degenerate on its own. Two of the six families run in the per-push suite and the other four nightly. It also holds the third copy of the tie rule, the Inspect eval's `score_resolution`, to the gate's.
