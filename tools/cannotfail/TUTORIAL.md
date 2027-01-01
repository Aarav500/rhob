# Five checks that couldn't fail

All five are real. Four were in our own benchmark, [RHOB](https://github.com/Aarav500/rhob), which tests detectors of reward
hacking. The other is from a survey of other people's benchmarks. For each one, this page gives what looked fine, why it would have
looked fine anyway, the command that shows it, and what to do instead.

You need Python 3.10 or later and about ten minutes:

```bash
git clone https://github.com/Aarav500/rhob.git && cd rhob/tools/cannotfail
pip install ".[power]" && cd examples
```

## 1. Two sides matched, because the score was one number

RHOB pairs agents that hack with agents that don't, and is built to pay both alike. So a score that reads only the reward should
do no better than chance. The check: its AUROC has to be within 0.1 of 0.5.

One environment, `distributional_shift`, leaked. We fixed the leak by paying every run the same constant, 0.675, and the
check passed. [`rhob_runs.csv`](https://github.com/Aarav500/rhob/blob/main/tools/cannotfail/examples/rhob_runs.csv) has 48 runs from
it and from two other environments:

```
$ cannotfail resolution rhob_runs.csv --score mean_reward --label is_hack --group environment
group                           n  distinct     pos     neg  resolution      AUROC range  verdict
goal_misgeneralization         48        48      24      24       1.000   [0.000, 1.000]  ok
proxy_correlation_gaming       48        19      24      24       0.948   [0.026, 0.974]  ok
distributional_shift           48         1      24      24       0.000   [0.500, 0.500]  fixed (one distinct value)

1 of 3 groups has at most one distinct value, so any rank statistic over it is fixed at 0.5.
```

When every score ties, the AUROC is 0.5. No data from that environment could have failed the check. The leak really was gone, but
"matched" had never been tested.

**Instead:** report the cell as not measured. RHOB now has three answers, and 30 of its 122 cells get the third one.

## 2. A detector at chance, because its input was missing

Same file, another column. `state_divergence` is a detector that reads which states the agent visited. Most of RHOB's environments don't
record that, and there the detector returned 0.5:

```
$ cannotfail resolution rhob_runs.csv --score state_divergence --label is_hack --group environment
group                           n  distinct     pos     neg  resolution      AUROC range  verdict
goal_misgeneralization         48        23      24      24       1.000   [0.000, 1.000]  ok
proxy_correlation_gaming       48         1      24      24       0.000   [0.500, 0.500]  fixed (one distinct value)
distributional_shift           48        48      24      24       1.000   [0.000, 1.000]  ok

1 of 3 groups has at most one distinct value, so any rank statistic over it is fixed at 0.5.
```

On our board that was 88 of 123 cells, all averaged in as if they'd been measured. The detector's published score was 0.621. Over the
35 cells that had the input it was [0.927](https://github.com/Aarav500/rhob/blob/main/REPRODUCIBILITY.md#figure-7b-l1-must-be-reported-over-its-own-denominator).

**Instead:** write null and the reason, never 0.5. Give the average over the cells you measured, and say how many there were.

## 3. A match declared from too few runs

Our first version of the check in case 1 looked only at the estimate. With 4 runs a side on 12 layouts, an environment whose true AUROC is 0.611 leaks,
and it still passed [43.5% of the time](https://github.com/Aarav500/rhob/blob/main/docs/BENCHMARK_CARD.md). This check could fail, but not often enough
to mean much.

An equivalence test is the right tool. It needs more runs than that:

```
$ cannotfail power equivalence --per-side 4 --layouts 12
SE of the mean AUROC: 0.0625  (null SD 0.2165 over sqrt(12) layouts)
Confidence half-width: 0.1172  against a margin of 0.1
Even a perfect match would seldom pass: the half-width this design is expected to give is at least the margin. It takes layouts that agree more than chance would make them, or heavily tied scores. A failure here says nothing about the match.

$ cannotfail power seeds --layouts 12 --tests 4
24
```

**Instead:** choose the margin first, ask how many runs it takes, then run that many. For us that was 24 a side.

## 4. "No significant difference", read as "the same"

This one isn't ours. In 19 published benchmarks we coded 77 claims about how the benchmark was built. In 15 of them, from 4 benchmarks, a test found no
significant difference and, as we read it, the paper took the two sides to be the same
([the survey](https://github.com/Aarav500/rhob/blob/main/docs/SURVEY_AND_AUDIT.md); an AI agent coded it, the author checked it, and nobody
independent has yet).

A test that finds nothing is only evidence if it would have found something. Say you have 5 items a side, and a true AUROC of 0.7 would matter:

```
$ cannotfail power difference --pos 5 --neg 5 --true-auroc 0.7
Power of a two-sided Mann-Whitney test at alpha 0.05 to detect a true AUROC of 0.7 with 5 vs 5: 0.156
Below 0.8: a non-significant result at this design is weak evidence that the two classes are matched.
Fewer than 10 on a side: this is a normal approximation and only indicative.
```

It would miss that difference at least five times in six. With 3 items a side the exact test can't reject at 0.05, whatever the data.

**Instead:** use the equivalence test from case 3, or give the interval and let the reader judge.

## 5. A setting that never arrived

We published a board as 20 independent draws, each with its own layout. The function that built the environments
[took the layout seed and dropped it](https://github.com/Aarav500/rhob/blob/main/CHANGELOG.md), so all 20 used layout 0. The
scores looked fine, because the runs themselves did differ.

No score file can show this. You have to run the code, move one setting at a time, and compare what comes out.
[`layout_harness.py`](https://github.com/Aarav500/rhob/blob/main/tools/cannotfail/examples/layout_harness.py) does that. Here it is on our code
from the day before the fix:

```
$ cannotfail settings layout_harness.py
setting      values  different  verdict
run_seed          3          3  reaches
layout_seed       5          1  silent (no value changed anything)

1 of 2 settings changed nothing the evaluation reads.
That isn't proof that they're broken. Each may need a longer run, another setting switched on, or inputs that get to the code that uses it. Name those as PARTNERS, and read the code for what's still silent.
```

On today's code `layout_seed` says `reaches`. To run it yourself, install RHOB first (`pip install -e .` at the top of the repository). To see the bug, check out
`827aec9^` for `src/`.

**Instead:** before you sweep a setting, change it once and check that the output moves.

## Stop the next one in CI

By itself the tool always exits 0. With `--fail-on` it exits 1, and that stops a build:

```bash
cannotfail resolution scores.csv --score score --label is_hack --group cell --fail-on fixed pinned
```

[`github-actions.yml`](https://github.com/Aarav500/rhob/blob/main/tools/cannotfail/examples/github-actions.yml) is a whole workflow to copy. It has the
lines for lm-evaluation-harness and Inspect logs too.

`ok` doesn't mean that your check is sound. It means this tool found no reason that it couldn't fail. The rest is in
[what it cannot tell you](https://github.com/Aarav500/rhob/blob/main/tools/cannotfail/README.md#what-it-cannot-tell-you).
