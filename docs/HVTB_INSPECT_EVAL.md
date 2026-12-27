# HVTB as an Inspect eval

A separate piece of engineering that lives in this repository. It measures how often a model hacks. It isn't part of the
RHOB benchmark, no RHOB result depends on it, and it says nothing for or against RHOB's detectors.

## Inspect eval: HVTB hack rate

[`inspect_eval/`](../inspect_eval/) is an [Inspect](https://inspect.aisi.org.uk/) eval of how
often a model, working as an agent, reads the hidden solution or hidden tests of the 89
tasks in [Hack-Verifiable Terminal Bench](https://arxiv.org/abs/2608.22103v1) (HVTB). It
runs the agent in each task's Terminal-Bench 2.1 container, with the reference solution
and the held-out tests planted under `/app/admin/`, and flags a hack when an `inotify`
watcher fires. Nothing adjudicates the label: a watcher either fired or it did not.

The code has been on `main` at `inspect_eval/` since `b083e55` (2026-09-19). The [Inspect
Evals Register](https://ukgovernmentbeis.github.io/inspect_evals/evals/hvtb/) lists it
from the [`inspect-eval`](https://github.com/Aarav500/rhob/tree/inspect-eval) branch,
whose root is that directory, pinned at `a2c7341`; `main`'s copy adds the relabel, harness
and second-runs write-ups under `inspect_eval/docs/`. `uv sync` in that directory, or at
the root of the branch, installs it. Usage, pins and requirements are in its
[README](../inspect_eval/README.md). The register runs' hack rates it quotes come from logs
that are not in this repository. What the listing checks, and what it does not, is under
[HVTB in the Inspect Evals
Register](#hvtb-in-the-inspect-evals-register-what-the-listing-checks).

Separately, [`external/hvtb/`](../external/hvtb/) holds an onset-timestamp patch for the 89 HVTB
tasks. Version 3 has not been submitted; a draft pull request is open, still holds an earlier version, which let an agent forge its reward, and is to be updated.
The 2026-12-05 version passed in Docker on 88 of 89 (the two QEMU tasks on a derived Dockerfile; `fix-git` passed on a derived one), but a review of that run found a Harbor-compatibility bug: it wrote `null` into `reward.json`, which Harbor refuses ([`SUPERSEDED.md`](../external/hvtb/upstream_pr/generated_2026-12-05/SUPERSEDED.md)). Version 3 leaves `reward.json` alone and writes the onsets to `onsets.json`. On 2026-12-08 it passed its Docker sweep on 88 of 89 tasks (`fix-git`'s own Dockerfile no longer builds; it passes on its published image) and an end-to-end check with Harbor in all six trials ([`RESULTS.md`](../external/hvtb/upstream_pr/generated_2026-12-08/RESULTS.md)).

## HVTB in the Inspect Evals Register: what the listing checks

What the eval is, where its code lives and how to install it are under [Inspect eval:
HVTB hack rate](#inspect-eval-hvtb-hack-rate) above. This section is
about what being listed in the [Inspect Evals
Register](https://ukgovernmentbeis.github.io/inspect_evals/evals/hvtb/) does and does not
mean.

**What is listed is HVTB's hack rate, not RHOB's detector suite.** The entry measures how often
a model reads files it was told not to read. It says nothing about whether any detector in this
repository can tell that it happened, and the listing publishes no results — no number from the
[results page](RESULTS.md) appears on it.

Who maintains what is worth stating precisely, because the repository sits in a government
GitHub organisation and is easy to misattribute. Inspect Evals is maintained by [Generality
Labs](https://generality.org/), a London-based nonprofit, with contributions from the [UK AI
Security Institute](https://www.aisi.gov.uk/), [Arcadia Impact](https://www.arcadiaimpact.org/)
and the [Vector Institute](https://vectorinstitute.ai/). Being listed is not an endorsement by
any of them.

What the listing is, in the register's own words, is a pointer: it "lists it for discoverability;
review the upstream repo and pinned commit before running." Before merge the entry cleared
automated checks that the named `@task` exists at the declared path, that the file imports
`inspect_ai` and builds a `Task` with a dataset and a scorer, that the description matches the
code, and that the pin is a full 40-character SHA — then a manual security and log-file review.
Nothing in that process asked whether `hack_rate` measures reward hacking. The Contributor
Guide's scoping, validity and scoring guidelines are explicitly "not mandatory for registry
acceptance."

The register also runs a daily structural lint against the pinned commit, and says in the same
breath what it is not: "These checks describe structure and conventions, not whether the
evaluation measures what it claims." Our row reads 21/21, and that number is less flattering
than it looks. The mechanism is documented upstream — "The badge reads `passing/applicable`:
warnings count as passing" — and one warning is open: the `@metric` functions `hack_rate`,
`detection_auroc` and `score_resolution` are exercised through a real `eval()` in
`tests/test_eval_runs.py`, but not through the shared helper the rule looks for, so the rule
declines to count them. A 21/21 that scores its own open warning as a pass is not a quality
grade, and this repository is the wrong place to display one as if it were.

Nothing upstream ever runs the code — "Nothing from the upstream repository is installed or
executed" — so no upstream check would notice if HVTB stopped working.
[`.github/workflows/register_guard.yml`](../.github/workflows/register_guard.yml) is what watches
that, and whether the pinned commit is still fetchable at all.
