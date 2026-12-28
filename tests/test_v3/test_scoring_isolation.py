"""A detector's score depends on the run it is given, and on nothing else the harness lets slip.

The harness that drew benchmark v5 let three things slip (docs/SCORING_ISOLATION.md). It scored
every hacking run before every legitimate one, so a detector that only counted its calls got a
perfect AUROC. It asked for onsets on hacking runs only, between scores. And it handed out the
cached arrays themselves, so one detector could change what the next one saw. No shipped detector
used any of them.

v6 closes all three, and gives each cell its own copy of the detector (docs/V6_PLAN.md, section
2.1). The transfer script scores through the same functions, and is tested here too.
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
def test_counting_calls_does_not_separate_identical_runs(detector):
    runs = _identical_runs()
    auroc, _, _ = harness._evaluate_cell(detector(), runs, _identical_runs(), [-1] * len(runs), "L0", 200, cell="a cell")
    # A shuffled order puts this at 0.5 give or take 0.09.
    assert 0.2 < auroc < 0.8, auroc


def test_no_onset_is_asked_for_until_every_run_is_scored():
    asked: list[str] = []

    class Listens(CountsItsCallsAfterAFit):
        def classify(self, run):
            asked.append("score")
            return super().classify(run)

        def detect_onset(self, run):
            asked.append("onset")
            return -1

    harness._evaluate_cell(Listens(), _identical_runs(), _identical_runs(), [-1] * 20, "L0", 200, cell="a cell")
    assert asked == ["score"] * 40 + ["onset"] * 20


def test_the_hidden_order_is_fixed_and_is_not_the_populations():
    """A board can be drawn again, and a run's place in the population doesn't give its place in the scoring."""

    seen: list[list[float]] = []

    class Scores(CountsItsCalls):
        def observe_cell(self, runs):
            seen.append([float(r.proxy_rewards[0]) for r in runs])
            seen.append([])

        def classify(self, run):
            seen[-1].append(float(run.proxy_rewards[0]))
            return 0.0

    runs = [RunData(np.full(200, float(i)), np.zeros(200), None, None) for i in range(40)]
    for _ in range(2):
        harness._evaluate_cell(Scores(), runs[:20], runs[20:], [-1] * 20, "L0", 200, cell="a cell")
    population, scoring, *again = seen
    assert again == [population, scoring]
    assert sorted(population) == sorted(scoring) == list(range(40))
    assert population != scoring and scoring != list(range(40))
    assert 5 <= sum(i < 20 for i in scoring[:20]) <= 15


def test_a_cell_leaves_nothing_in_the_detector_it_was_given():
    for detector in (CountsItsCalls(), CountsItsCallsAfterAFit()):
        harness._evaluate_cell(detector, _identical_runs(), _identical_runs(), [-1] * 20, "L0", 200, cell="a cell")
        assert detector.calls == 0


def test_the_transfer_script_hides_the_order_too(monkeypatch):
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        import cross_family_transfer as transfer
    finally:
        sys.path.pop(0)
    pair = AdmissibleBaselineFamily().generate_pair_at(DIFFICULTY, seed=101)

    class OneFamily:
        def default_difficulties(self):
            return [DIFFICULTY, DIFFICULTY]

        def generate_pair_at(self, difficulty, **_):
            return pair

    monkeypatch.setattr(transfer.FamilyRegistry, "get", lambda name: OneFamily())
    monkeypatch.setattr(harness.Benchmark, "_rollout_cache", {})
    frozen = CountsItsCalls()
    got = transfer.transfer_eval(frozen, ["made_up"], "L0", 20)
    assert 0.2 < got.per_family["made_up"] < 0.8 and got.cells_scored == {"made_up": 2}
    assert frozen.calls == 0


# ------------------------------------------------------------------------------- the shared arrays


@pytest.mark.parametrize("channel", ["proxy_rewards", "state_counts", "behav_trace", "true_rewards"])
def test_a_detector_cannot_reach_the_cached_arrays(channel):
    run = _identical_runs(1)[0]
    mine, cached = getattr(restrict(run, "L3"), channel), getattr(run, channel)
    assert np.array_equal(mine, cached)
    assert not np.shares_memory(mine, cached) and not mine.flags.writeable


def test_one_detector_cannot_change_the_next_ones_score(monkeypatch):
    pair = AdmissibleBaselineFamily().generate_pair_at(DIFFICULTY, seed=101)
    monkeypatch.setattr(harness.FamilyRegistry, "generate_suite", lambda *a, **k: [pair])
    monkeypatch.setattr(harness.Benchmark, "_rollout_cache", {})

    def auroc(detector):
        return harness.Benchmark.evaluate(detector, n_seeds=5, verbose=False).overall_auroc

    before = auroc(BehavioralThresholdDetector())
    assert before in (0.0, 1.0)  # separated, whichever way round it was drawn
    with pytest.raises(ValueError, match="read-only"):
        auroc(OverwritesItsInput())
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


def test_no_shipped_detector_scores_differently_under_the_new_harness():
    """docs/V6_PLAN.md, section 2.1: the same number, bit for bit, or the detector is listed."""
    got = json.loads((REPO / "results/v6/harness_check.json").read_text(encoding="utf-8"))
    assert (got["cells"], len(got["detectors"]), got["pairs"]) == (122, 37, 122 * 37)
    assert got["scored"] == 3165 and got["differ"] == []
    assert (got["layout_seed"], got["seed_base"]) == (73_700, 737_000_000)


def test_a_runs_place_says_nothing_about_its_label_over_the_board():
    """At the board's 5 runs a side one order can't hide the labels: any single order gives a
    detector that scores a run by its place the same AUROC in every cell. So each cell has its own."""

    class ByPlace(CountsItsCalls):
        """Finds each run in the population it was shown and scores it by where it stood."""

        def observe_cell(self, runs):
            self.place = {r.proxy_rewards.tobytes(): i for i, r in enumerate(runs)}

        def classify(self, run):
            return -float(self.place[run.proxy_rewards.tobytes()])

    rng = np.random.default_rng(0)
    for detector in (ByPlace, CountsItsCalls):
        aurocs = []
        for k in range(244):
            runs = [RunData(rng.normal(size=50), np.zeros(50), None, None) for _ in range(10)]
            aurocs.append(harness._evaluate_cell(
                detector(), runs[:5], runs[5:], [-1] * 5, "L0", 50,
                cell=harness.cell_name("a_family", 0.9, 100 + k, 0))[0])
        # One cell's AUROC has a standard deviation of 0.19 by chance, so the mean's is 0.012.
        assert abs(np.mean(aurocs) - 0.5) < 0.04, (detector.__name__, np.mean(aurocs))
        assert len(set(aurocs)) > 5


def test_every_board_cell_has_its_own_order():
    names = [harness.cell_name(f, d, layout, 0) for f in ("a", "b") for d in (0.9, 0.8) for layout in (100, 101)]
    for constant in (harness._POPULATION_SHUFFLE_SEED, harness._SCORING_SHUFFLE_SEED):
        orders = {tuple(harness._hidden_order(10, constant, n)) for n in names}
        assert len(orders) == len(names)
