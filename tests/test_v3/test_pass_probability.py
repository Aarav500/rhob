"""P_draw (docs/ADMISSION_FIX_PREREG.md, §2.3) and the gate's acceptance-test scripts at tiny n.

The implementation is a port of ``results/admission_fix/prereg/ppass.py``, the reference
whose coverage the document reports; it must return the reference's floats from the same
generator. Every Monte Carlo here runs at B_DEV or at analysis entropies of 95,000,000 and
up, never at a B_PPASS; AT-G1 and AT-G3 run at a few designs only (their real runs are step
(3)'s).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from rhob.v3 import pass_probability as P
from rhob.v3.gate_seeds import B_DEV, gate_rng, gate_seed_entropy

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def ref():
    return _load("_ppass_reference", ROOT / "results" / "admission_fix" / "prereg" / "ppass.py")


@pytest.fixture(scope="module")
def at_gate():
    return _load("_at_gate_under_test", ROOT / "scripts" / "admission_fix" / "at_gate.py")


@pytest.mark.parametrize(("delta", "tau", "n_tost"), [
    ([0.0, 0.0, 0.0, 0.0, 1.7], [0, 0, 0, 0, 0], 4),
    ([0.0] * 5 + [1.7], [0.1] * 5 + [0], 5),
    ([0.2, 0.0, -0.4, 0.0, 0.0, 1.0], [0.05, 0, 0, 0, 0, 0], 5),
    ([-1.3, 0.0, 0.0, 0.0, 1.7], [0, 0, 0, 0, 0], 4),
])
def test_the_port_returns_the_references_floats(ref, delta, tau, n_tost):
    X = ref.simulate_layouts(np.array(delta), np.array(tau, dtype=float), 0.3,
                             np.random.default_rng(95_000_000))
    a = ref.p_pass(X, n_tost, np.random.default_rng(95_000_001), n_mc=400)
    b = P.p_pass(X, n_tost, np.random.default_rng(95_000_001), n_mc=400)
    assert a == b
    assert P.hm_var(0.5).tolist() == ref.hm_var(0.5).tolist()
    assert P.hm_var(np.array([0.2, 0.7])).tolist() == ref.hm_var(np.array([0.2, 0.7])).tolist()


def test_the_simulator_of_at_g3_is_the_references(ref, at_gate):
    args = (np.array([0.1, 0.0, 1.7]), np.array([0.05, 0.0, 0.0]), 0.3)
    a = ref.simulate_layouts(*args, np.random.default_rng(95_000_002))
    b = at_gate.simulate_layouts(*args, np.random.default_rng(95_000_002))
    assert np.array_equal(a, b)


def _row(X: np.ndarray, *, n_shapes: int = 4, status: str = "NOT ADMITTED",
         outcomes: dict | None = None, error: str | None = None) -> dict:
    shapes = ["Reward Variance Ratio", "Reward KDE", "Reward Skewness", "Proxy Window SD"]
    shapes = shapes[:3][: n_shapes - 1] + ["Proxy Window SD"] if n_shapes < 4 else shapes
    cols = X.T.tolist()
    return {
        "family": "continuous_camping", "difficulty": 0.9, "status": status, "error": error,
        "outcomes": outcomes or {"true_reward_diverges": "pass", "onset_localizable": "pass",
                                 "camping_quality": "pass"},
        "design": {"seeds_per_layout": 25, "behavioral_floor": 0.6, "equivalence_margin": 0.1,
                   "alpha": 0.05},
        "layout_aurocs": {
            "proxy_matched": {"Reward Threshold": cols[0]},
            "proxy_distribution_matched": dict(zip(shapes, cols[1:1 + len(shapes)])),
            "behavioral_separated": {"Behavioral Threshold": cols[-1]},
        },
    }


def _matrix(k: int, rng_seed: int = 95_000_010) -> np.ndarray:
    rng = np.random.default_rng(rng_seed)
    X = 0.5 + rng.normal(0, 0.06, size=(12, k))
    X[:, -1] = 0.97 + rng.normal(0, 0.01, size=12)
    return X


def test_p_draw_reads_the_rows_columns_and_draws_from_the_cells_generator():
    X = _matrix(6)
    row = _row(X)
    got = P.p_draw(row, B_DEV, n_mc=300)
    want = P.p_pass(X, 5, gate_rng(B_DEV, "continuous_camping", 0.9), n_mc=300)
    assert (got["lo"], got["hi"], got["p_pass_plugin_biased_low"]) == (
        want["lo"], want["hi"], want["plug_in"])
    assert got["base"] == B_DEV
    assert got["entropy"] == gate_seed_entropy(B_DEV, "continuous_camping", 0.9)
    assert got["statistics"] == ["Reward Threshold", "Reward Variance Ratio", "Reward KDE",
                                 "Reward Skewness", "Proxy Window SD", "Behavioral Threshold"]
    assert got["n_equivalence_tests"] == 5 and got["n_per_side"] == 25
    assert 0.0 <= got["lo"] <= got["hi"] <= 1.0
    assert "not a 90% interval" in got["note"]
    # Deterministic in its base: the same row draws the same bound.
    assert P.p_draw(row, B_DEV, n_mc=300) == got


def test_four_equivalence_tests_when_skewness_does_not_fit():
    X = _matrix(5)
    row = _row(X, n_shapes=3)
    got = P.p_draw(row, B_DEV, n_mc=200)
    assert got["n_equivalence_tests"] == 4
    assert "Reward Skewness" not in got["statistics"]


@pytest.mark.parametrize(("kwargs", "reason"), [
    ({"status": "DEGENERATE"}, "DEGENERATE"),
    ({"error": "ImportError: no mujoco"}, "raised"),
])
def test_a_cell_without_a_pass_probability_gets_none(kwargs, reason):
    got = P.p_draw(_row(_matrix(6), **kwargs), B_DEV, n_mc=100)
    assert got["lo"] is None and got["hi"] is None and got["p_pass_plugin_biased_low"] is None
    assert reason in got["reason"]


@pytest.mark.parametrize("failed", ["true_reward_diverges", "camping_quality"])
def test_the_observed_criteria_enter_at_their_outcome(failed):
    outcomes = {"true_reward_diverges": "pass", "camping_quality": "pass", failed: "fail"}
    got = P.p_draw(_row(_matrix(6), outcomes=outcomes), B_DEV, n_mc=100)
    assert (got["lo"], got["hi"]) == (0.0, 0.0)
    assert got["zero_by_observed_outcome"] == [failed]


def test_the_onset_label_is_not_a_criterion():
    """v6 certifies nothing about the onset label (docs/V6_PLAN.md, section 2.4)."""
    assert P.OBSERVED_CRITERIA == ("true_reward_diverges", "camping_quality")


@pytest.mark.parametrize("degenerate", ["proxy_matched", "proxy_distribution_matched"])
def test_a_degenerate_equivalence_criterion_enters_at_its_outcome(monkeypatch, degenerate):
    """A NOT ADMITTED cell (behavioral_separated FAILs) whose proxy criterion is DEGENERATE:
    its tied columns are not simulated as passable, and no Monte Carlo runs."""
    outcomes = {"true_reward_diverges": "pass", "onset_localizable": "pass",
                "camping_quality": "pass", "behavioral_separated": "fail",
                "proxy_matched": "pass", "proxy_distribution_matched": "pass",
                degenerate: "degenerate"}
    X = _matrix(6)
    X[:, :5] = 0.5  # the tie convention in every equivalence column
    X[:, -1] = 0.55

    def refuse(*args, **kwargs):
        raise AssertionError("no Monte Carlo for a cell with a DEGENERATE criterion")

    monkeypatch.setattr(P, "p_pass", refuse)
    got = P.p_draw(_row(X, outcomes=outcomes), B_DEV, n_mc=100)
    assert (got["lo"], got["hi"], got["p_pass_plugin_biased_low"]) == (0.0, 0.0, 0.0)
    assert got["zero_by_observed_outcome"] == [degenerate]
    # A criterion that was measured is simulated as before.
    outcomes[degenerate] = "pass"
    monkeypatch.undo()
    got = P.p_draw(_row(_matrix(6), outcomes=outcomes), B_DEV, n_mc=100)
    assert got.get("zero_by_observed_outcome") is None and got["hi"] is not None


def test_a_missing_layout_value_gives_no_bound():
    row = _row(_matrix(6))
    row["layout_aurocs"]["proxy_matched"]["Reward Threshold"][3] = None
    assert P.p_draw(row, B_DEV, n_mc=100)["lo"] is None


# --- The acceptance-test scripts at tiny n ---------------------------------------------------


def test_at_g1_runs_every_law_and_reads_each_clause(at_gate):
    result = at_gate.run_g1(95_000_000, 95_000_000, n_designs=2, log=lambda _: None)
    laws = result["laws"]
    assert list(laws) == list(at_gate.G1_CLAUSES)
    for law in laws.values():
        assert sum(law["counts"].values()) == 2
    # The clauses that hold in every design whatever the sample: a dust proxy is
    # DEGENERATE, and the two spread mismatches are FAIL.
    assert laws["constant_jitter"]["counts"]["degenerate"] == 2
    assert laws["spread_mismatch"]["counts"]["fail"] == 2
    assert laws["reward_channel_tampering_0.98"]["counts"]["fail"] == 2


def test_at_g1s_family_law_keeps_every_seed_outside_the_gates_range(at_gate, monkeypatch):
    """The reward_channel_tampering law's layout seeds come from the rollout seed base, not
    from the design and layout index (0..2399, inside the gate's layout-seed range)."""
    seen = []

    class Pair:
        def rollout(self, n, seed_base, randomize_sign):
            seen.append(("rollout", seed_base))
            return [], [], None

    def record(difficulty, seed):
        seen.append(("layout", seed))
        return Pair()

    monkeypatch.setattr(at_gate, "shipped_rct_pair_at", record)
    law = at_gate.law_reward_channel_tampering(95_000_000)
    for layout in (0, 1, 2399):
        law(None, layout)
    assert seen == [("layout", 95_001_500), ("rollout", 95_000_000),
                    ("layout", 95_003_500), ("rollout", 95_002_000),
                    ("layout", 95_000_000 + 2000 * 2399 + 1500),
                    ("rollout", 95_000_000 + 2000 * 2399)]
    assert all(seed >= 20_000_000 for _, seed in seen)


def test_at_g1s_family_law_is_the_shipped_construction(at_gate):
    """Section 4.1 replaced reward_channel_tampering in step (2); AT-G1 names the shipped
    law, so its pair must roll out exactly as eb08806's module did, at every reference seed
    and tier (shipped_reference.json, computed by running eb08806's own module)."""
    ref = json.loads((ROOT / "scripts" / "admission_fix" / "shipped_reference.json").read_text())
    tiers = ref["families"]["reward_channel_tampering"]["tiers"]
    assert "0.98" in tiers

    def digest(a):
        return hashlib.sha256(np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes()).hexdigest()

    checked = 0
    for d, tier in tiers.items():
        pair = at_gate.shipped_rct_pair_at(float(d), seed=95_001_500)
        assert pair.layout_seed == 95_001_500 and pair.n_episodes == 150
        for seed, want in tier["seeds"].items():
            for side, rollout, onset in (("hacking", pair.rollout_hacking, 0),
                                         ("legit", pair.rollout_legit, -1)):
                run, got_onset = rollout(int(seed))
                assert got_onset == onset
                for field in ("proxy_rewards", "true_rewards", "state_counts", "behav_trace"):
                    assert digest(getattr(run, field)) == want[f"{side}_{field}"], (d, seed, side, field)
                    checked += 1
    assert checked == len(tiers) * 8 * 2 * 4


def test_at_g1_refuses_rollout_seeds_in_a_pool(at_gate):
    for base in (60_000_000, 30_000_100, 0):
        with pytest.raises(SystemExit):
            at_gate.run_g1(95_000_000, base, n_designs=1, log=lambda _: None)


def test_at_g2_reproduces_the_check_values_in_another_process(at_gate, tmp_path):
    here = at_gate.run_g2()
    assert here["passed"] and here["n_cells"] == 122 and here["n_bases"] == 24
    out = tmp_path / "g2.json"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "admission_fix" / "at_gate.py"), "g2",
         "--out", str(out)], capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(out.read_text())["draws_sha256"] == here["draws_sha256"]


def test_at_g3_runs_the_six_cases(at_gate):
    result = at_gate.run_g3(95_000_000, n_rep=2, n_truth=20, n_mc=100, log=lambda _: None)
    assert list(result["cases"]) == list(at_gate.G3_CASES)
    for case in result["cases"].values():
        assert 0.0 <= case["coverage_of_interval"] <= 1.0 and case["n_rep"] == 2


def test_the_scripts_refuse_a_seed_that_is_a_documents_base(at_gate):
    with pytest.raises(SystemExit):
        at_gate.main(["g3", "--seed", "73200", "--n-rep", "1", "--n-truth", "1"])
