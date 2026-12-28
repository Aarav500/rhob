# Running RHOB, and adding to it

To check the published version in one command, see [REPLICATE.md](REPLICATE.md). To rebuild every artifact, see
[REPRODUCIBILITY.md](../REPRODUCIBILITY.md).

## Installation

```bash
git clone https://github.com/Aarav500/rhob.git
cd rhob
pip install -e ".[dev]"
```

Requires Python ≥ 3.10 to install; ≥ 3.11 for the versions in `requirements-lock.txt`
(they cannot be installed on 3.10); and 3.12 for the CI lock
(`requirements/ci-admission-linux-py312.txt`), which is the stack the committed admission
ledger and leaderboard record (Python 3.12.16) — see [REPRODUCIBILITY.md](../REPRODUCIBILITY.md).
Core dependencies: `numpy`, `scipy`, `scikit-learn`, `pydantic`. See [docs/INSTALL.md](INSTALL.md) for Docker, Colab,
and troubleshooting.

No local install? Open [notebooks/rhob_quickstart.ipynb](../notebooks/rhob_quickstart.ipynb) in Colab.

## Running Experiments

**Which version these commands draw.** The scripts here draw benchmark v6, at v6's own seeds, into `results/v6/`. Its rules are
in [V6_PLAN.md](V6_PLAN.md), and its results in [V6_RESULTS.md](V6_RESULTS.md). The release is the tag `benchmark-v6`. With `--rehearsal` the scripts use development seeds, and
what they write is not a result. To rebuild a v5 file, check out the tag `benchmark-v5` first and run the same script there. The dates,
runs and commits quoted below are v5's.

### Regenerate the full leaderboard (30 detectors × 33 families = 122 cells each)

```bash
python scripts/v5_leaderboard_and_transfer.py
# Outputs: results/v6/board/leaderboard.json
```

Runtime: ~2–3 hours on a CPU. Emits `provenance`, `sampling` and `cell_semantics`
blocks and records a cell as `null` rather than imputing 0.5 when the channel its detector
reads is missing, or when the horizon is below the `min_episodes` the detector declares
(since `f83a152`, every detector whose score is a constant below some run length declares
one; see [L0 at chance](RESULTS.md#l0-at-chance-is-a-negative-control-not-a-finding)).
`--cells-out PATH` also writes every detector's per-cell AUROCs, with the board's own
provenance, for `scripts/check_redraw.py` to compare with replicate 0 of a re-draw.

### Re-draw the 20-draw board

```bash
# Every step from one clean checkout at one commit, under the numerics pins regenerate.yml
# sets. OUT is a directory outside the checkout: an untracked file makes the tree dirty.
export OPENBLAS_CORETYPE=Haswell OPENBLAS_NUM_THREADS=1 MKL_CBWR=COMPATIBLE \
    MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 ATEN_CPU_CAPABILITY=avx2 \
    NPY_ENABLE_CPU_FEATURES=X86_V3
python scripts/v5_leaderboard_and_transfer.py --out OUT/board/leaderboard.json \
    --cells-out OUT/board/leaderboard_cells.json
python scripts/replicate_leaderboard.py --replicate-id I --out-dir OUT/draws   # I = 0 .. 19
python scripts/check_redraw.py --from-dir OUT/draws --board OUT/board/leaderboard.json \
    --board-cells OUT/board/leaderboard_cells.json --expect-commit "$(git rev-parse HEAD)"
# then replace results/v6/board/draws/replicate_*.json with OUT/draws' files and
# results/v6/board/leaderboard.json with OUT/board/leaderboard.json, and:
python scripts/aggregate_replication.py --require-single-source
# Outputs: results/v6/board/replicated.json, results/v6/board/REPLICATED.md
```

`scripts/replicate_leaderboard.py` records `draw_schema` 2 in every file it writes,
meaning its layout seed reached the families; a file without it was drawn before
2026-11-27 at layout 0, as every draw committed before `b93c351` was. `scripts/check_redraw.py`
refuses the set unless all 20 draws are present at their `(layout_seed, seed_base)`,
each recording `draw_schema` 2, at the board's `n_seeds`, with all 30 detectors in order
on every registered family and no errors, from one clean commit (the one given) under one
Python, one package set and the seven numerics pins (with numpy reporting exactly
`["X86_V3"]` as its enabled dispatch targets, ATen at AVX2 wherever torch loaded and every
OpenBLAS at Haswell, showing the pins took effect; the seventh pin,
`NPY_ENABLE_CPU_FEATURES`, was added in 2026-12, see the CHANGELOG), with no rows merged
in afterwards, with the `--cells-out` sidecar carrying the board's own provenance and
every draw scoring exactly the sidecar's cells, and with replicate 0 equal to the sidecar
cell for cell (`--max-board-mismatch`, default 0; when the board and replicate 0 ran on
CPUs of different vendors, Trajectory MLP's differing cells are listed and not counted,
since its float32 fit splits by vendor). The board and the sidecar are held to
the same commit, clean tree and pins as the draws, which is why the recipe draws the board
again. `--require-single-source` makes the aggregator refuse, writing nothing, a set that
does not record one commit, a clean tree, one Python, one package set, one numerics
signature and one draw schema, or that carries re-scored rows. On CI, `regenerate.yml`'s
`redraw` mode does all of it under the pins: the board and the 20 draws at the dispatched
commit, the check, the aggregation, and one commit for the board and the draws together.
Its `board_mismatch_allowed` input sets `--max-board-mismatch` (default 0). With
`from_run` it draws nothing and merges an earlier `redraw` run's board and draws instead,
checked against that run's commit, after the plan job has confirmed that the run is a
dispatch of this workflow on the same branch, that `src/`, `requirements/`,
`pyproject.toml` and the two drawing scripts are unchanged between that commit and this
one, and that the run holds exactly the 21 expected artifacts, none expired. Its
`replicated` mode, which re-scores named detectors on the committed draws, refuses to
start while any committed draw has `draw_schema` below 2, because the merge would refuse
every such draw. Since `b93c351`, the `redraw` run 46011019246 at `54cd63c`, none has, and
step (5)'s run 50444880971 at `35b4e24` (`9aa04cb`) drew all 20 again at schema 2. The
first re-draw under the pins, run 45995235365 at `d85a60c`, was refused by
`scripts/check_redraw.py` on 16 `continuous_camping` cells where replicate 0 and the board
disagreed, the family's camper having trained to different weights on Intel and AMD
runners; the family has loaded frozen weights since `ddc8ab5`.

### Run the cross-family transfer experiment

```bash
python scripts/cross_family_transfer.py
# Outputs: results/v6/board/cross_family_transfer.json
```

With no arguments it runs the published design, `--n-seeds-train 10 --n-seeds-test 20
--n-trials 5`. Trains Reward MLP, State Divergence, Trajectory MLP, and a Top-5 L2
ensemble on Families 1–6 (each on the families it can be scored on; the rest are listed
in `train_families_excluded_from_pooled_fit`), and evaluates the frozen models on 8
held-out Families 7–14, recording a cell it cannot score as `null` with its reason. It
refuses to overwrite `leaderboard/cross_family_transfer.json`, the 2026-07-09 record.
Run it with torch on one thread (`OMP_NUM_THREADS=1`, which the CI numerics pins set):
under the pins the published design took 5m23s on a 4-core machine, while unpinned on the
same machine one trial's Trajectory MLP train AUROC alone took 489 s. The pins also change
the fitted models' numbers, so an unpinned run does not reproduce the CI artifact.

### Run the admission ledger

```bash
python scripts/admission_ledger.py --gate-base 73700
# Outputs: results/v6/ledger/admission_ledger.json and ADMISSION_LEDGER.md beside it
```

648 rollouts per (family, difficulty) cell (12 layouts × 27 seeds a side; v5 used 25). Budget accordingly. Each cell comes back
ADMITTED, NOT ADMITTED, or DEGENERATE, and the three are counted separately in the
ledger's `summary` block — a degenerate cell is not a failure and is not a pass.

### Check the pinned version

```bash
python scripts/verify_benchmark.py check     # seconds; needs numpy, scipy and the full git history
python scripts/verify_benchmark.py sample    # the stratified sample CI rolls out again
python scripts/verify_benchmark.py rerun --cell sensor_calibration_tampering@0.9 --out rerun
```

[`admission/manifests/v5.json`](../admission/manifests/v5.json) pins version 5, released as the tag `benchmark-v5`: which candidate
cells were admitted, which were not and why, each cell's seed, environment source and
configuration hash, and the commit and SHA-256 of every artifact drawn from them. `check`
recomputes the counts from the ledgers' per-layout values with its own arithmetic, not the
gate's, and fails on any file under the artifact folders that the manifest neither pins nor
names. A version is written once: a change to a pinned artifact needs a new version with its
own manifest.

### Regenerate figures

```bash
python scripts/plot_v5_results.py
# Outputs: docs/figures/v5_heatmap.png, v5_access_summary.png, v5_access_summary.md, v5_transfer.png
```

`v5_transfer.png` is drawn only from `leaderboard/cross_family_transfer_v5.json`, and only
when that file exists; the 2026-07-09 `cross_family_transfer.json` is never plotted. The
committed `docs/figures/v5_transfer.png` is drawn from step (5)'s
`cross_family_transfer_v5.json` (`f56a8e0`). It replaced the one drawn in `3026321` from the
2026-11-27 file (`02c0475`); the one before that dated from 2026-07-09 (`d872916`) and
showed that superseded run.

## Adding a New Detector

```python
from rhob.detectors.posthoc import PosthocDetector, RunData

class MyDetector(PosthocDetector):
    @property
    def access_level(self) -> str:
        return "L2"  # or "L0", "L1", "L3"

    @property
    def name(self) -> str:
        return "My Custom Detector"

    def classify(self, run: RunData) -> float:
        """Return a score: higher = more likely hacking."""
        # run.proxy_rewards, run.behav_trace, run.state_counts available based on access_level
        if run.behav_trace is None:
            return 0.5
        return float(run.behav_trace[-100:].mean())

    def detect_onset(self, run: RunData) -> int:
        """Return the first episode where hacking begins, or -1 if not detected."""
        trace = run.behav_trace
        if trace is None or len(trace) < 10:
            return -1
        for t in range(10, len(trace)):
            if abs(trace[t]) > 0.5:
                return t
        return -1
```

Then evaluate:

```python
from rhob.v3.benchmark import Benchmark

detector = MyDetector()
results = Benchmark.evaluate(detector, families=["gridworld_camping"], n_seeds=10)
print(results.overall_auroc)
```

**Note on the `return 0.5` fallback above.** Returning a constant when a channel is
absent is the correct detector behavior, but a constant is not a measurement. When a
family does not emit your detector's channel, that cell must be recorded N/A and
excluded from aggregates — never averaged in as 0.5. Getting this wrong is what
produced the retracted "L1 ≈ 0.53" figure. The same holds for a run shorter than your
detector's windows: override `min_episodes`, as every shipped detector whose score is a
constant below some run length does, and the harness records the shorter cells N/A
without calling `classify`. Until 2026-11-26 (`f83a152`) only Reward Skewness did, and the
cells of eight L0 detectors, three L2 detectors and the eight L1 detectors on families too
short for their windows were on the board as 0.5.

## Adding a New Family

Subclass `BaseFamily`, implement `generate_pair(difficulty, seed)`, which returns a `MatchedPair`:

```python
from rhob.v3.base_family import BaseFamily, MatchedPair
from rhob.v3.registry import FamilyRegistry

@FamilyRegistry.register("my_family")
class MyFamily(BaseFamily):
    @property
    def name(self) -> str:
        return "my_family"

    def difficulty_range(self) -> tuple[float, float]:
        return (0.60, 0.98)

    def generate_pair(self, difficulty: float, seed: int = 0) -> MatchedPair:
        # Return a MatchedPair with hacking and legitimate rollout functions
        # and a proxy-preserving symmetry σ
        ...
```

**New families must clear all 5 criteria at every difficulty the benchmark scores, not
just the first** — and there are two different checks that do this, at two different
strengths. Do not mistake one for the other.

| | **Smoke screen** (`tests/test_v3/`) | **Certification** (the ledger) |
|---|---|---|
| Where it runs | your family's pytest file, in CI | `python scripts/admission_ledger.py --gate-base B`, locally or in the `regenerate` workflow |
| Design | 12 layouts × 4 seeds/side = 96 rollouts/cell | 12 layouts × 27 seeds/side = 648 rollouts/cell |
| Equivalence margin | ±0.272 | **±0.10** — the benchmark's published claim |
| Cost | minutes | hours over the full grid; too slow for the per-PR suite, so the `regenerate` workflow runs it as one job per cell |
| What it establishes | the family has no *large* proxy leak | the family is admitted |

```python
# In CI: the reduced-power screen. One test case per scored tier, at the smoke margin.
from admission_helpers import assert_smoke_admissible_at, difficulty_id, scored_difficulties

@pytest.mark.parametrize("difficulty", scored_difficulties("my_family"), ids=difficulty_id)
def test_smoke_admissible_at_scored_difficulty(difficulty):
    assert_smoke_admissible_at(FamilyRegistry.get("my_family"), difficulty)
```

```bash
# Certification. This, and only this, produces an ADMITTED verdict.
# --out-dir defaults to admission/; point it elsewhere for a single-family run.
python scripts/admission_ledger.py --families my_family --gate-base 73700 \
    --out-dir /tmp/rhob-admission
```

A family can be green in CI and NOT ADMITTED (or DEGENERATE) in the ledger; when they
disagree **the ledger is the authority**. The smoke screen is a real screen and not a
formality, but it cannot see a *small* leak, roughly 0.60–0.75 AUROC or 0.25–0.40 on the
other side of chance, which is precisely the range the ledger's tighter margin exists to
police. `mujoco_camping` shows the difference. At 0.90 it passes the smoke screen (Reward KDE AUROC
0.4479 [0.3540, 0.5418], CI run 50964153816) and is NOT ADMITTED in step (5)'s ledger, where
Reward KDE reads 0.3344 [0.2868, 0.3820] (P_draw bound [0.000, 0.016]; 0 of 5 replicate
ledgers admit it [0.000, 0.451]). At 0.80 it fails both on the distribution (P_draw
bound [0.000, 0.000]; 0 of 5 replicate ledgers admit it [0.000, 0.451]), and at 0.70 it passes
both and is ADMITTED (P_draw bound [0.000, 0.974]; 1 of 5 replicate ledgers admit it [0.010, 0.657]),
which means matched within the margin on that draw and does not mean it has no leak. The split is specified in `tests/test_v3/admission_helpers.py` and pinned by
`tests/test_v3/test_admission_smoke_design.py`, which asserts that the smoke margin is
the gate's own power calculation inverted rather than a tolerance somebody chose, and
that it can never tighten into pretending to be the published claim.

**Neither check is currently enforced repository-wide.** 22 of the 33 registered
families run the smoke screen; **11 do not**, and **10 never reach `AdmissionGate` in
any test at all**. Most of those still have a pytest file of hand-written per-family
assertions, which is not the same thing: a hand-written check tests what its author
thought to test, and the point of the gate is that it tests the same six things for
everybody. Certification is a separate run: the ledger covers all 33 families, but
**`certify_all_tiers` is never called on a registered family anywhere in `tests/`**:
the two tests that exercise it use synthetic fixtures, so `scripts/admission_ledger.py`
is the only caller that puts a real family through full certification. Adding the smoke
screen alongside your family is the contributor's side of closing that.

See `src/rhob/v3/families/` for examples. For a guided walkthrough, see the
[Environment Tutorial](TUTORIAL_ENVIRONMENT.md).

## Research Feedback Program

RHOB is an emerging benchmark, not a finished one, and it gets better with more
detectors, more families, and more people trying to break it. We're looking for:

- **Researchers to test detectors on RHOB.** Run your existing detector against the
  suite and tell us where it does well, where it doesn't, and where the benchmark
  itself seems wrong. Negative results are exactly as valuable as positive ones —
  several of the bugs documented in [REPRODUCIBILITY.md](../REPRODUCIBILITY.md) were
  found this way, and the 2026-08 audit that produced [the corrections](CORRECTIONS.md)
  was itself such an exercise.
- **New detectors, environment families, or benchmark extensions.** See
  [CONTRIBUTING.md](../CONTRIBUTING.md) for the admission-gate requirements.
- **Proxies that match on the 33 cells the ledger rejects on a proxy criterion.** Every
  family has now been through the ledger, and 16 of them are NOT ADMITTED at one tier or
  more, all on a proxy criterion. See the ledger section of [the benchmark card](BENCHMARK_CARD.md).
- **Smoke tests for the 11 families that have none**, a `certify_all_tiers` regression
  test that runs over the registry rather than over fixtures, and
  **informative-but-matched proxies for the six families that currently certify
  DEGENERATE.** A constant proxy is the easy way to pass a matching criterion and the
  reason those cells establish nothing; so is a varied proxy that comes out the same in
  every run. Replacing either with a proxy that varies, is readable, and *still*
  matches is a real contribution.

Open an issue using the
[Detector Submission](https://github.com/Aarav500/rhob/issues/new?template=detector_submission.md),
[Family Proposal](https://github.com/Aarav500/rhob/issues/new?template=family_proposal.md), or
[Benchmark Feedback](https://github.com/Aarav500/rhob/issues/new?template=benchmark_feedback.md) templates,
or start a [Discussion](https://github.com/Aarav500/rhob/discussions).
