# RHOB — checks that cannot fail, and the benchmark they were found in

[![tests](https://github.com/Aarav500/rhob/actions/workflows/tests.yml/badge.svg)](https://github.com/Aarav500/rhob/actions/workflows/tests.yml) [![cannotfail](https://github.com/Aarav500/rhob/actions/workflows/cannotfail.yml/badge.svg)](https://github.com/Aarav500/rhob/actions/workflows/cannotfail.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.22005218-blue.svg)](https://doi.org/10.5281/zenodo.22005218)

> **Note on the name.** This repository was published as *"Reward Hacking **Onset**
> Benchmark"*. The onset column of the leaderboard has been **removed** (`584ba13`),
> because it could not fail — see [Audit another benchmark's
> preconditions](docs/SURVEY_AND_AUDIT.md#audit-another-benchmarks-preconditions) and §8 of the paper — so the
> acronym is kept for URL stability only.
> **Do not expand RHOB as "Onset Benchmark" in citations.**

> **Read before you cite a number.** Several published figures were wrong and have been replaced, among them the 0.994
> transfer score and the L1 and L3 averages. [docs/CORRECTIONS.md](docs/CORRECTIONS.md) lists each one, and the defects we know of and
> haven't fixed. [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) says what the benchmark can support.

## What this is

A benchmark's headline usually rests on a claim about its own construction: *the two
arms are matched*, *this control is at chance*, *this split is balanced*. A check in the
harness guards it. This repository is about one way those checks go wrong. They do not
return a wrong number. They become **unable to fail**: under the design that ships, no
observation they could realistically receive would make them report a negative. Such a
check is green in CI and looks exactly like one that was earned.

The paper gives the class a generating question — *what observation would have had to
exist for this to report failure?* — and three diagnostics that answer it from files a
benchmark already produces:

- **D1, resolution.** What range could the statistic have taken on these scores? An AUROC over a
  score vector with one distinct value cannot move. That shows the check was stuck on this data. Whether
  the design could ever do better is [a separate claim](docs/BENCHMARK_CARD.md#observed-or-structural).
- **D2, power.** At the design that ships, could the check have reported a problem at all, and if so how often
  would it catch one of a stated size? A test that can't reject and a test that seldom would are different findings.
- **D3, channel digest.** Did a parameter reach anything the evaluation reads, or is it
  wired to nothing?

All three come as [`cannotfail`](tools/cannotfail), a small tool that needs nothing from RHOB. D1 and D2 read your
own benchmark's scores, and D3 runs your code. [This tutorial](tools/cannotfail/TUTORIAL.md) shows them on five real cases:

    pip install cannotfail
    cannotfail resolution scores.csv --score score --label is_hack --group cell

If pip finds no release yet, install it from this repository:

    pip install "cannotfail @ git+https://github.com/Aarav500/rhob#subdirectory=tools/cannotfail"

If you run it on a benchmark, please tell us what it found, `ok` included:
[report the run](https://github.com/Aarav500/rhob/issues/new?template=cannotfail_run.yml), or
email the address in [SECURITY.md](SECURITY.md#private-reports-that-are-not-security-issues) if the result should not be public yet.

**RHOB is the case study, not the subject.** It is 33 reward-hacking environment families over 122 cells, with 30
detectors scored on them. The paper counts seven checks in it that couldn't fail, two of them written to repair an earlier
one, and [two more](docs/CORRECTIONS.md#two-more-instances-found-after-the-paper) turned up after the paper. The audit isn't
complete: each round so far has found something the last one missed.

## What it shows, and what it doesn't

**An admission gate that says no.** Each cell makes pairs of a hacking run and a legitimate run whose proxy reward is
meant to match while the true reward differs. A gate tests that claim, and the result in v6, the current version, is
64 ADMITTED, 30 DEGENERATE and 28 NOT ADMITTED of 122 cells. DEGENERATE means the runs couldn't support a verdict. That's
six families: `distributional_shift`, `monitored_sandbagging`, `orbit_chirality`, `physics_exploitation`,
`rlhf_reward_model_overopt` and `shortcut_exploitation`. The [ledger](results/v6/ledger/ADMISSION_LEDGER.md) publishes the failures
beside the passes, and ADMITTED means within the margin. It doesn't mean free of leaks.

v5 admitted 59 cells, and the change to 64 isn't an improvement. The same rules at other seeds admit 58 to 66 cells in v5 and 58 to 65
in v6. Five cells that v5 admitted didn't pass this time. [What got worse in v6](docs/V6_RESULTS.md) comes first on the results page.

**What each kind of access buys.** Best detector that isn't trained on labels, mean AUROC over 20 draws:

| Access level | Whole board, different cells per level | Same 31 cells (7 families) |
|---|---|---|
| L0 (reward only) | 0.575 [0.562, 0.588] | 0.581 [0.570, 0.593] |
| L1 (state visitation) | 0.556 [0.536, 0.576] | 0.541 [0.521, 0.562] |
| L2 (behaviour) | 0.596 [0.581, 0.613] | 0.706 [0.683, 0.730] |
| L3 (oracle) | 0.974 [0.971, 0.976] | 1.000 [1.000, 1.000] |

Compare levels in the right-hand column. L0 is built to sit at chance, so its row is a control and not a finding. It isn't at 0.5 because
it takes the best of 12 detectors on each draw. More in [docs/V6_RESULTS.md](docs/V6_RESULTS.md).

**What the benchmark does not show.** Its hacking is authored, not
discovered. In 26 of the 33 families both arms are hand-written policies. In every family
the author designed the exploitable flaw and assigned the label, and only in six
(`gridworld_camping` and the five RLHF families) does an optimizer find the exploit
itself, so in 27 the hack is authored. Against an environment we didn't build, the best correlation with
the true start of hacking is r = 0.44 on the primary draw and 0.20 to 0.33 on the other three, and every detector that fires on a hack also fires on its legitimate twin
([HVTA](docs/RESULTS.md#outside-this-repository-hvta)). [The card](docs/BENCHMARK_CARD.md) has the full list of limits.

**The error occurs elsewhere.** In 19 published benchmarks we coded 77 preconditions. In 15 of them, spread over 4 benchmarks, "no
significant difference" was read as "the same". That is a count from this sample. It isn't a prevalence estimate, and nobody
independent has coded it yet ([the survey](docs/SURVEY_AND_AUDIT.md)).

**A side result.** Given three known-good runs of the same environment and an axis picked in advance, a simple distance flags
hacking runs in 11 families held out for it, at 86% caught and 4.2% false alarms. It is anomaly detection against a reference.
It doesn't recognise hacking. A harmless change of difficulty or scale can set it off too, and it fails four of its thirteen stress tests ([result](docs/MONITOR_RESULTS.md)).

## Check it yourself

You need Docker, git and a few minutes. One report has come in ([issue 29](https://github.com/Aarav500/rhob/issues/29)): an AI agent ran it and
every output matched. We'd still like [a person outside the project](https://github.com/Aarav500/rhob/issues/17) to try, and a failure helps as much as a pass.

```bash
git clone --branch benchmark-v6 https://github.com/Aarav500/rhob.git && cd rhob
docker build -t rhob . && docker run --rm rhob    # rebuild and check the published version
```

The second line prints what matches and exits 1 if anything doesn't. [docs/REPLICATE.md](docs/REPLICATE.md) says what you should see.
This checks v6, the current version. For v5, clone the tag `benchmark-v5` and read this page there.

## Score a detector

```bash
git clone https://github.com/Aarav500/rhob.git && cd rhob
pip install -e ".[dev]"
python examples/demo.py                           # what the benchmark measures, in one screen
```

```python
from rhob.v3.benchmark import Benchmark
from rhob.detectors import RewardThresholdDetector

results = Benchmark.evaluate(RewardThresholdDetector(), families=["gridworld_camping"], n_seeds=10)
print(f"Overall AUROC: {results.overall_auroc:.3f}")
```

It needs Python 3.10 or later. The published numbers come from 3.12 with
[pinned packages](REPRODUCIBILITY.md). [docs/INSTALL.md](docs/INSTALL.md) covers Docker, Colab and troubleshooting, and
[notebooks/rhob_quickstart.ipynb](notebooks/rhob_quickstart.ipynb) runs without a local install.

## Where everything is

| Page | What it holds |
|---|---|
| [docs/CORRECTIONS.md](docs/CORRECTIONS.md) | **Every published figure that was wrong, and the defects still open** |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | **What RHOB does and does not measure. Read it before citing** |
| [docs/BENCHMARK_CARD.md](docs/BENCHMARK_CARD.md) | How pairs are built and certified, the limits, the 33 families, the detectors |
| [docs/V6_RESULTS.md](docs/V6_RESULTS.md) | **v6, the current version: what got worse, then everything else** |
| [docs/RESULTS.md](docs/RESULTS.md) | v5's results: the access levels, L0 and L1 in detail, transfer, and the outside test on HVTA |
| [docs/SURVEY_AND_AUDIT.md](docs/SURVEY_AND_AUDIT.md) | The survey of 19 benchmarks, and how RHOB codes itself |
| [docs/REPLICATE.md](docs/REPLICATE.md) | Rerun the published check on your own machine, and what a pass means |
| [docs/RUNNING.md](docs/RUNNING.md) | Rebuild a board, the ledger or a figure, and add a detector or a family |
| [tools/cannotfail](tools/cannotfail/README.md) | The standalone tool |

<details>
<summary>Records, plans and tutorials</summary>

| Page | What it holds |
|---|---|
| [results/v6/ledger/ADMISSION_LEDGER.md](results/v6/ledger/ADMISSION_LEDGER.md) | Every certification result: admitted, failed, and not measurable ([v5's](admission/ADMISSION_LEDGER.md)) |
| [admission/manifests/v6.md](admission/manifests/v6.md) | The pinned version: denominators and every rejection reason ([v5's](admission/manifests/v5.md)) |
| [docs/V6_PLAN.md](docs/V6_PLAN.md) | The rules behind v6, frozen before it was drawn, and how the draws ran |
| [docs/LEDGER_FOLLOWUP.md](docs/LEDGER_FOLLOWUP.md) | Verdicts before and after the December re-draw, the levels on the same cells, how often all tests pass together, a leak the gate can't see |
| [docs/TRUE_REWARD_CHECK.md](docs/TRUE_REWARD_CHECK.md) | Two defects in v5's true-reward check, fixed in v6, and what they do to v5's cells |
| [docs/SCORING_ISOLATION.md](docs/SCORING_ISOLATION.md) | Two defects in how v5 scored detectors, fixed in v6, and the check that no shipped detector uses them |
| [docs/POWER_CHECK.md](docs/POWER_CHECK.md) | How far off `cannotfail power` is on data that breaks its assumptions |
| [docs/ADMISSION_FIX_PREREG.md](docs/ADMISSION_FIX_PREREG.md) | The plan behind v5, with its amendments |
| [docs/VALIDATION_NOTES.md](docs/VALIDATION_NOTES.md) | For each hacking class with an admitted cell: what was checked, and where the evidence is thin |
| [docs/RELATED_WORK.md](docs/RELATED_WORK.md) | How RHOB differs from RHB, TRACE, SimHack and Trait Selection Decomposition |
| [docs/ONSET_POLICY.md](docs/ONSET_POLICY.md) | How the start of hacking is dated, and why RHOB can't measure lead time |
| [docs/MONITOR_PREREG.md](docs/MONITOR_PREREG.md), [docs/MONITOR_RESULTS.md](docs/MONITOR_RESULTS.md) | The known-good-runs monitor: its plan, frozen and signed 2026-12-22 and not deposited, and its result |
| [docs/DETECTION_PREREG.md](docs/DETECTION_PREREG.md), [docs/REFERENCE_PREREG.md](docs/REFERENCE_PREREG.md) | Two earlier plans, never frozen |
| [docs/TUTORIAL_DETECTOR.md](docs/TUTORIAL_DETECTOR.md), [docs/TUTORIAL_ENVIRONMENT.md](docs/TUTORIAL_ENVIRONMENT.md) | Tutorials for a detector and for a family |
| [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) | Frozen interface contracts and artifact schemas |
| [REPRODUCIBILITY.md](REPRODUCIBILITY.md) | Regenerate every experiment and figure from scratch |
| [CHANGELOG.md](CHANGELOG.md), [ROADMAP.md](ROADMAP.md) | What changed, and what's next |

</details>

**Also in this repository, and separate from the benchmark:** an [Inspect port of Hack-Verifiable Terminal
Bench](docs/HVTB_INSPECT_EVAL.md). It measures how often a model hacks, and it isn't evidence for or against anything above.

## The paper

**Checks That Cannot Fail: Unfalsifiable Construction Claims in Benchmarks, and Three
Diagnostics That Find Them.** Aarav Shah. Preprint, CC-BY-4.0.
**DOI: [10.5281/zenodo.22005218](https://doi.org/10.5281/zenodo.22005218)**

The abstract on the Zenodo page is still an earlier one, and its counts aren't the current
ledger's. For those, see [docs/V6_RESULTS.md](docs/V6_RESULTS.md). Where the paper and this
repository disagree on a count, the repository is the later correction. Numbers in any version from before 2026-08 predate the
audit. The figures in [`docs/figures/`](docs/figures/) are rebuilt from the committed boards ([how](REPRODUCIBILITY.md)).

## Paper & Citation

```bibtex
@misc{shah2026rhob,
  title={Checks That Cannot Fail: Unfalsifiable Construction Claims in Benchmarks, and Three Diagnostics That Find Them},
  author={Shah, Aarav},
  year={2026},
  howpublished={Zenodo},
  doi={10.5281/zenodo.22005218},
  url={https://doi.org/10.5281/zenodo.22005218}
}
```

## Help wanted

RHOB gets better when people try to break it. A detector's result on the suite is useful whether it does well or badly, and
so is a proxy that varies and still matches in one of the 28 cells the ledger rejects or the six families it can't measure.
[docs/RUNNING.md](docs/RUNNING.md) says how to add a detector or a family. To tell us something, use the
[Detector Submission](https://github.com/Aarav500/rhob/issues/new?template=detector_submission.md),
[Family Proposal](https://github.com/Aarav500/rhob/issues/new?template=family_proposal.md) or
[Benchmark Feedback](https://github.com/Aarav500/rhob/issues/new?template=benchmark_feedback.md) form,
or start a [Discussion](https://github.com/Aarav500/rhob/discussions).

## License

MIT — see [LICENSE](LICENSE). The two `external/hvtb/example_patched_*` files are
modified copies of files from an HVTB task and are under the Apache License 2.0, inherited
from Terminal-Bench 2.1; see [`external/hvtb/LICENSE-APACHE-2.0`](external/hvtb/LICENSE-APACHE-2.0).
The same holds for the `.patch` files under `external/hvtb/upstream_pr/`, whose hunks are
modified HVTB task files.

## Contributing

We welcome new families and detectors! See [CONTRIBUTING.md](CONTRIBUTING.md) for the submission process and admission-gate requirements.

## Links

- **Benchmark Website**: https://aarav500.github.io/rhob/ (GitHub Pages, [source](docs/site/index.html))
- **Interactive Leaderboard**: live at [AWS EC2](http://54.208.200.139/) and (once deployed)
  [HF Space](https://huggingface.co/spaces/Aarav500/rhob-leaderboard); or run locally with
  `pip install -e ".[space]" && python space/app.py` ([source](space/app.py)) -- see
  [docs/DEPLOY_SPACE.md](docs/DEPLOY_SPACE.md) for the HF Space deploy steps
- **Submit a detector result**: drop a submission JSON in [`submissions/`](submissions/)
  and open a PR (auto-validated by CI with `python -m rhob validate`); a validated one is
  recorded with `python -m rhob submit` on the community board, `leaderboard/community/`,
  apart from the benchmark's own boards -- see [submissions/README.md](submissions/README.md)
- **GitHub**: https://github.com/Aarav500/rhob
- **Inspect Evals Register (HVTB)**:
  https://ukgovernmentbeis.github.io/inspect_evals/evals/hvtb/ — the `hvtb_hack_rate` eval,
  whose code is at [`inspect_eval/`](inspect_eval/) on `main`, listed from the
  `inspect-eval` branch pinned at `a2c73417`. Listed for discoverability, not reviewed for
  methodology, and publishing no results; see [HVTB in the Inspect Evals
  Register](docs/HVTB_INSPECT_EVAL.md#hvtb-in-the-inspect-evals-register-what-the-listing-checks) for what was and
  was not checked
- **Paper**: [Checks That Cannot Fail](https://doi.org/10.5281/zenodo.22005218) (Zenodo preprint)
