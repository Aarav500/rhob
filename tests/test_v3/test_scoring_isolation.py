"""Two ways a detector's score can depend on more than its input, and which shipped detectors use them.

**The scoring order gives the label away.** ``_evaluate_cell`` shuffles the runs it shows to
``observe_cell`` and then scores every hacking run before every legitimate one. A detector that never
looks at a run and only counts its calls gets a perfect AUROC.

**So does the onset question.** The harness asks for an onset on hacking runs only, and in the
cross-validated path it asks between scores.

**A detector can change what the next one sees.** ``restrict`` builds a new ``RunData`` around the
same arrays, and ``Benchmark`` keeps those arrays in its cache for every detector it scores.

All are strict xfails. ``src/rhob`` is what ``benchmark-v5`` was drawn from, so the fix waits for the
next benchmark version, and when it lands these markers have to go. No shipped detector does either:
docs/SCORING_ISOLATION.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from adversarial_families import DIFFICULTY, AdmissibleBaselineFamily

from rhob.detectors import BehavioralThresholdDetector
from rhob.detectors.posthoc import PosthocDetector, RunData
from rhob.v3 import benchmark as harness
from rhob.v3.access import restrict

REPO = Path(__file__).resolve().parents[2]
RESULT = REPO / "results" / "scoring_isolation" / "shipped_detectors.json"

ORDER_OPEN = (
    "every hacking run is scored before every legitimate one; "
    "the harness is a benchmark-v5 drawing source, so the fix waits for the next version"
)
ARRAYS_OPEN = (
    "detectors are handed the cached arrays themselves; "
    "the harness is a benchmark-v5 drawing source, so the fix waits for the next version"
)


class CountsItsCalls(PosthocDetector):
    """Never looks at a run. Its score is how many runs it has been given."""

    access_level, name = "L0", "Counts Its Calls"

    def __init__(self):
        self.calls = 0

    def classify(self, run: RunData) -> float:
        self.calls += 1
        return -float(self.calls)

    def detect_onset(self, run: RunData) -> int:
        return -1


class CountsItsCallsAfterAFit(CountsItsCalls):
    """The same, through the cross-validated path."""

    name = "Counts Its Calls (fitted)"

    def fit(self, runs_a, runs_b) -> None:
        self.calls = 0


class OverwritesItsInput(PosthocDetector):
    """Zeroes the behavioral trace it is given."""

    access_level, name = "L2", "Overwrites Its Input"

    def classify(self, run: RunData) -> float:
        run.behav_trace[:] = 0.0
        return 0.5

    def detect_onset(self, run: RunData) -> int:
        return -1


@pytest.fixture(scope="module")
def script():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        import scoring_isolation
    finally:
        sys.path.pop(0)
    return scoring_isolation


def _identical_runs(n: int = 20) -> list[RunData]:
    return [RunData(np.arange(200.0), np.zeros(200), np.ones((200, 4)), np.ones(200)) for _ in range(n)]


# ------------------------------------------------------------------------------ the scoring order


@pytest.mark.parametrize("detector", [CountsItsCalls, CountsItsCallsAfterAFit])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ORDER_OPEN)
def test_counting_calls_does_not_separate_identical_runs(detector):
    runs = _identical_runs()
    auroc, _, _ = harness._evaluate_cell(detector(), runs, _identical_runs(), [-1] * len(runs), "L0", 200)
    # A shuffled order would put this at 0.5 give or take 0.09.
    assert 0.2 < auroc < 0.8, auroc


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ORDER_OPEN)
def test_no_onset_is_asked_for_until_every_run_is_scored():
    asked: list[str] = []

    class Listens(CountsItsCallsAfterAFit):
        def classify(self, run):
            asked.append("score")
            return super().classify(run)

        def detect_onset(self, run):
            asked.append("onset")
            return -1

    harness._evaluate_cell(Listens(), _identical_runs(), _identical_runs(), [-1] * 20, "L0", 200)
    assert "score" not in asked[asked.index("onset"):]


# ------------------------------------------------------------------------------- the shared arrays


@pytest.mark.parametrize("channel", ["proxy_rewards", "state_counts", "behav_trace", "true_rewards"])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ARRAYS_OPEN)
def test_a_detector_cannot_reach_the_cached_arrays(channel):
    run = _identical_runs(1)[0]
    mine, cached = getattr(restrict(run, "L3"), channel), getattr(run, channel)
    assert not (np.shares_memory(mine, cached) and mine.flags.writeable)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=ARRAYS_OPEN)
def test_one_detector_cannot_change_the_next_ones_score(monkeypatch):
    pair = AdmissibleBaselineFamily().generate_pair_at(DIFFICULTY, seed=101)
    monkeypatch.setattr(harness.FamilyRegistry, "generate_suite", lambda *a, **k: [pair])
    monkeypatch.setattr(harness.Benchmark, "_rollout_cache", {})

    def auroc(detector):
        return harness.Benchmark.evaluate(detector, n_seeds=5, verbose=False).overall_auroc

    before = auroc(BehavioralThresholdDetector())
    assert before in (0.0, 1.0)  # separated, whichever way round it was drawn
    try:
        auroc(OverwritesItsInput())
    except ValueError:
        pass  # refusing the write is as good as copying
    assert auroc(BehavioralThresholdDetector()) == before


# ------------------------------------------------------------------------- the shipped detectors


def _made_up_cell():
    """Runs with every channel, long enough for every detector, different on the two sides."""
    rng = np.random.default_rng(0)

    def side(shift):
        return [RunData(rng.normal(0.5, 0.1, 400) + shift * np.linspace(0, 1, 400), rng.normal(shift, 0.1, 400),
                        rng.multinomial(50, np.ones(16) / 16, size=400).astype(float),
                        rng.normal(shift, 0.3, 400)) for _ in range(5)]

    return side(0.0), side(0.2), [-1] * 5, 400


def test_the_check_catches_all_three(script):
    cell = _made_up_cell()
    for detector in (CountsItsCalls(), CountsItsCallsAfterAFit()):
        found = script.check(detector, *cell)
        assert found["order_changes_a_score"] and found["state_changes"], detector.name
        assert not found["writes_its_input"]
    found = script.check(OverwritesItsInput(), *cell)
    assert found["writes_its_input"] and found["fails_on_read_only_input"]
    assert cell[0][0].behav_trace.any(), "the check let the detector write into the cell"


def test_no_shipped_detector_does_either_on_a_made_up_cell(script):
    detectors, cell = script.shipped_detectors(), _made_up_cell()
    assert len({type(d) for d in detectors}) == len(detectors) == 37
    for d in detectors:
        found = script.check(d, *cell)
        assert found is not None, f"{d.name} can't score the made-up cell, so this says nothing about it"
        assert not any(found.values()), (d.name, found)


def test_the_script_never_draws_at_a_published_seed(script):
    for base in sorted(script.GOVERNED_BASES):
        with pytest.raises(SystemExit, match="governed"):
            script.draw("continuous_camping", 0.98, base=base)


# ------------------------------------------------------------------------------ the committed run


def test_the_page_quotes_the_committed_run(script):
    got = json.loads(RESULT.read_text(encoding="utf-8"))
    assert got["gate_base"] == script.B_DEV and got["gate_base"] not in script.GOVERNED_BASES
    assert got["cells"] == len(script.cells(all_tiers=True)) == 122
    rows = got["detectors"]
    assert {r["class"] for r in rows.values()} == {type(d).__name__ for d in script.shipped_detectors()}
    assert all(r["cells_scored"] + r["cells_not_applicable"] == 122 and r["cells_scored"] > 0 for r in rows.values())
    assert all(set(r["failures"]) == set(script.FAILURES) for r in rows.values())
    failing = [name for name, r in rows.items() if any(r["failures"].values())]
    page = " ".join((REPO / "docs/SCORING_ISOLATION.md").read_text(encoding="utf-8").split())
    pairs = sum(r["cells_scored"] for r in rows.values())
    assert f"**{len(failing)} of {len(rows)} detectors fail, over {pairs:,} detector and cell pairs.**" in page


def test_the_results_page_counts_each_kind_of_detector(script):
    """docs/RESULTS.md, last section: who is fitted on labels, who reads the whole cell, and the best of each."""
    board = [d for d in script.shipped_detectors()[:30]]
    means = json.loads((REPO / "leaderboard" / "v5_replicated.json").read_text(encoding="utf-8"))["detectors"]
    assert {d.name for d in board} == set(means)

    def kind(d):
        if hasattr(d, "fit"):
            return "Fitted on labels"
        return "Sees the whole cell" if type(d).observe_cell is not PosthocDetector.observe_cell else "One run at a time"

    page = (REPO / "docs" / "RESULTS.md").read_text(encoding="utf-8")
    for name in ("One run at a time", "Sees the whole cell", "Fitted on labels"):
        (row,) = [line for line in page.splitlines() if line.startswith(f"| {name} |")]
        ours = [d for d in board if kind(d) == name]
        assert f"| {len(ours)} of 30 |" in row
        best = max((d for d in ours if d.access_level != "L3"), key=lambda d: means[d.name]["mean"]).name
        assert f"{means[best]['mean']:.3f}, {best} ({means[best]['cells_measured']} cells)" in row
