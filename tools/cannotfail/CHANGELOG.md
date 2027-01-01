# Changelog

All notable changes to `cannotfail` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). A release is the tag
`cannotfail-vX.Y.Z` in the RHOB repository; how one is cut is in
[docs/RELEASING_CANNOTFAIL.md](https://github.com/Aarav500/rhob/blob/main/docs/RELEASING_CANNOTFAIL.md).
The RHOB benchmark keeps its own changelog, at the
[repository root](https://github.com/Aarav500/rhob/blob/main/CHANGELOG.md).

## [0.1.0] - Unreleased

The first release on PyPI. It implements D1 (resolution), D2 (power) and D3 (channel digest) from *Checks That
Cannot Fail* (Shah, 2026, [doi:10.5281/zenodo.22005218](https://doi.org/10.5281/zenodo.22005218)).
D3 runs your code, because a score file can't say what a setting was wired to.
Before this release the package was installable only with `git+https` from the RHOB
repository, where it has lived in `tools/cannotfail` since 2026-10-31.

### Changed

- The package's licence is given as `license = "MIT"` with `license-files`, and building it needs setuptools 77 or
  later. setuptools stops supporting the old form after 2027-02-18. The licence itself hasn't changed.

### Corrected

- A cell with one class, or with no finite score in a class, was reported as `fixed`, whose stated meaning is an
  AUROC of 0.5. Such a cell has no AUROC at all, so it now has its own verdict, `undefined`. `--fail-on fixed`
  still stops on it, `--fail-on undefined` stops on it alone, and the pooling warning no longer counts it as a
  group that is fixed. The copy in the `benchmark-v5` release has the old wording.

- `n_single_valued` in the JSON summary and in `summarize()` also counted groups that have no AUROC, because no score
  at all counted as "at most one distinct value". The help called that the paper's class-B count, and it wasn't: the
  paper counts vectors with exactly one distinct value. Now the tool does too, `n_undefined` counts the groups with no
  AUROC, and `single_valued_rate` is taken over the groups that have one. The printed report had the right count. When
  a group has no AUROC, that line now says "one distinct value" and not "at most one". The paper's 0.54% was never computed with this function, so it doesn't change.

- `power equivalence` said a design whose half-width is at least the margin "cannot certify equivalence at any
  observed mean", and that a pass there "is not a test result". Both were too strong. That half-width is the one
  the design is expected to give, and the one in the data can be smaller: at 4 a side over 12 layouts, about 5% of
  perfect matches pass. The message, the README and the help now say "seldom". `can_certify`, the exit status and
  every number are as before.

- The power of an equivalence test was called a ceiling. It's an estimate. Heavy ties, or two sides that share
  their noise, take the real power above it. How far off both power figures get is simulated in
  [docs/POWER_CHECK.md](https://github.com/Aarav500/rhob/blob/main/docs/POWER_CHECK.md).

- "No data can make a two-sided Mann-Whitney test reject" now says an *exact* test. When scores tie, SciPy
  approximates, and three 1s against three 0s gives 0.047.

- The README and the docstring called `0.5 ± r/2` an identity with no slack. It's an outer limit. With 3 scores
  a side and 4 of the 9 pairs unequal the AUROC can only be 0.5, where the limit allows 0.278 to 0.722. The
  AUROC never leaves the printed range, so `fixed` and `pinned` stand. A stuck check can read `ok` when there
  are very few items a side.

- The README said a `fixed` AUROC is 0.5 "whatever happens". It's 0.5 for the scores you gave it. The README
  now keeps observed degeneracy apart from structural degeneracy, and a test that can't reject apart from
  one that seldom would. The verdicts themselves haven't changed.

### Added

- `cannotfail settings` and `channel_digest` (D3), NumPy only. You give it a function that runs your benchmark once. It moves
  each setting over its values on the same seeds, compares the output bit for bit, and says `reaches`, `partly`,
  `partner`, `dust`, `unread`, `silent` or `untestable`. It gives no verdict when two identical runs differ, when a
  channel it was told to read is missing or empty, or when a setting you know works doesn't reach. `silent` isn't
  proof that a setting is broken.
- `scoring_isolation`: does a score change with the order the items are scored in, and does the scorer write into its input?
- `joint_power_bounds`, and `--tests` on `cannotfail power equivalence`: the chance that several tests
  all pass, with a floor that holds however they depend on each other.
- `cannotfail resolution` (D1), NumPy only. It reads a CSV, a TSV, a `.json` list of
  objects or a `.jsonl` file, and with an extra a Parquet file or an Inspect log, one row
  per scored item, with an optional class label and optional cells. For each cell it
  reports the distinct values and, given labels, the resolution `r` (the fraction of
  cross-class pairs that are strictly ordered), the AUROC
  range `0.5 ± r/2` that `r` allows, and a verdict: `fixed`, `undefined`, `pinned`, `dust` or `ok`.
  `ok` means D1 found no reason the check cannot fail; it is not evidence that the check
  is sound.
- Nested fields by dotted path, in JSON, JSONL and Parquet: `--score scores.detector.value`,
  where an integer segment indexes a list (`output.probs.1`) and a key that itself contains a
  dot is matched whole first. A path that resolves in some records and not others is blank
  in the others; one that resolves in none exits 2, naming the path and the keys at the
  deepest level it reached. CSV and TSV columns stay literal header names.
- Several grouping columns: `--group` can be repeated (`--group task --group model`), and is
  never split on commas, because metric names such as `acc,none` contain them. A group's
  label is its values joined by ` | `; with `--json` each group also lists its values by
  column under `"group"`, and the columns are listed once under `"group_by"`. Where a value
  contains ` | ` and two labels would coincide, every label is written as a JSON list. A
  single `--group` over scalar values prints as it did before the flag could be repeated,
  except that in JSON and JSONL a dotted name now also reaches the nested field in a record
  that has no key of that literal name.
- A score, label or group field in JSON, JSONL or Parquet that holds a list or an object is
  now refused (exit 2) with the path to index it by. A group field used to be grouped by its
  Python repr; a score field already exited 2.
- The extension is matched in any letter case, and `.ndjson` and `.pq` are recognised.
  Before, only lower-case `.json`, `.jsonl`, `.tsv` and `.tab` were recognised, and every
  other file, `.parquet` and `.eval` included, was read as comma-separated CSV.
- `--format csv|tsv|json|jsonl|parquet|inspect`, which overrides the extension. An `.eval`
  file without `--format inspect` exits 2 and says to pass it.
- Parquet, through the `parquet` extra (pyarrow 16 or later). A struct column is read by the
  dotted path it would have in JSON, and only the top-level columns the paths start in are
  read, unless one of those names contains a dot. Without pyarrow, a `.parquet` file exits 2 with the install line.
- Inspect logs, through the `inspect` extra (inspect_ai 0.3.179 or later, pandas 2.2.2,
  pyarrow 16) and `--format inspect`: a log or a directory of them, read by
  `inspect_ai.analysis.samples_df`, with the task and model columns. A single local log is
  read whatever its name; a local directory holding a log that `samples_df` would skip,
  under any name, exits 2 and names it. A URL is passed to `samples_df` as it is. In the
  score column
  Inspect's letter grades become the numbers its metrics average (`C` 1, `I` 0, `P` 0.5,
  `N` 0); any other string that is not a number is refused rather than made 0. Tested
  against `examples/hack_probe.eval`, a real log written offline by inspect_ai 0.3.290 with
  its mock model, and on Python 3.10 against inspect_ai 0.3.179 and 0.3.280.
- Recipes in the README for an lm-evaluation-harness `--log_samples` file, a leaderboard
  predictions JSON, a Parquet file and an Inspect log, each run on a file in `examples/`.
  The leaderboard file is synthetic. Per-sample accuracy is 0 or
  1, so on such a file without a class label D1 can flag only `fixed`.
- `tests/test_real_harnesses.py` runs lm-evaluation-harness and Inspect offline, with fixed replies, and reads the
  logs they've just written. CI does this weekly with the newest release of each. `examples/toy_arith.py` is the
  lm-evaluation-harness run, and 0.4.13 writes `examples/samples_toy_arith.jsonl` byte for byte.
- [A tutorial](https://github.com/Aarav500/rhob/blob/main/tools/cannotfail/TUTORIAL.md) on five real checks that couldn't
  fail or hardly could, four of them RHOB's own, and `examples/github-actions.yml`, a workflow to copy that stops a build on the next one.
- Two resolutions per cell. The primary one counts ties by exact equality, which is what
  `sklearn.metrics.roc_auc_score` ranks. The other uses the tie tolerance of RHOB's
  admission gate, `|a − b| ≤ max(1e-12, 1e-9 · max(|a|, |b|))`. When only the tolerance
  would confine the AUROC, the verdict is `dust`, never `fixed`.
- A warning when pooling hides fixed groups: with `--group`, when all the scores together
  read `ok` but more than half of the groups are `fixed`. It also gives the range the mean
  of the groups' AUROCs is confined to. With `--json` it is `"pooling_hides_fixed_groups"`,
  present only when the warning is. From Python: `pooling_hides_fixed_groups` and
  `macro_auroc_range`.
- `--dispersion-scale` (`dispersion_scale=` and `dispersion(..., scale=)` from Python), which
  reads the dispersion floor against a size you give and not the scores' own mean size.
  Without it no floor can see noise centred on zero.
- Exact tie counting in `O((n + m) log m)`, plus one check per pair near the tolerance
  boundary, so score vectors too large for an `n × m` comparison can be checked.
- `cannotfail power equivalence` and `cannotfail power seeds` (D2): whether an equivalence
  test (TOST) on a mean AUROC over independent blocks can pass at a given design, how
  often, and how many items a side it needs. They assume no heterogeneity between blocks,
  so the power is a ceiling. They need SciPy, installed by the `power` extra.
- `cannotfail power difference` (D2), NumPy only: the power of a two-sided Mann-Whitney
  test to detect a given true AUROC, by normal approximation, and 0 where no data can make
  the exact test reject (3 against 3 at alpha 0.05). Any design size works. Where
  C(n + m, n) fits in a float, `min_two_sided_p`, the smallest p-value the exact test can
  return, is computed as before; past that, from 515 a side, it is the exact ratio rounded
  once, a subnormal float and 0.0 from 541 a side, which the logarithm settles without
  building the integer. Before 2026-11-16 it raised OverflowError there. At a true AUROC of
  exactly 0 or 1 the power is 1 wherever the exact test can reject at all; it used to
  follow the normal threshold, which at 1 vs N lies past 0.5 and gave 0.
- For CI: `--json` (strict JSON), `--fail-on fixed pinned dust` and
  `--fail-on-cannot-certify`. Exit status 0 on success, 1 when a named verdict occurred or
  the design cannot certify, 2 on bad input or a missing optional dependency, and 3 on an
  internal error.
- A Python API: `resolution`, `resolution_by_group`, `summarize`, `equivalence_power`,
  `required_seeds_per_layout`, `difference_power`, `min_two_sided_p` and the helpers they
  use.
- Packaging for PyPI: project URLs and classifiers, a README whose links are absolute, an
  sdist with the licence, README, changelog, tests and examples, and a wheel that holds the
  `cannotfail` package alone. The base install is NumPy alone, and the extras are imported
  only when used. The package has its own CI,
  [`cannotfail.yml`](https://github.com/Aarav500/rhob/blob/main/.github/workflows/cannotfail.yml),
  separate from the benchmark's, and is released by PyPI Trusted Publishing from
  [`cannotfail-release.yml`](https://github.com/Aarav500/rhob/blob/main/.github/workflows/cannotfail-release.yml).

D1's tolerance rule and the equivalence half of D2 are copies of RHOB's admission gate.
RHOB's
[`tests/test_cannotfail_parity.py`](https://github.com/Aarav500/rhob/blob/main/tests/test_cannotfail_parity.py)
holds them to it, with one documented exception: a finite pair whose difference overflows
float64 is tied in the gate and ordered here.

[0.1.0]: https://github.com/Aarav500/rhob/tree/cannotfail-v0.1.0/tools/cannotfail
