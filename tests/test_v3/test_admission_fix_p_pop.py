"""P_pop (docs/ADMISSION_FIX_PREREG.md section 2.3, item 2): ``scripts/admission_fix/p_pop.py``.

Nothing here reads a governed pool. Every scores file is made in ``tmp_path``, by
``pools.roll_pool`` on the unit-test pool (rollout seeds 95,000,000 and up) or by editing
one. What is checked:

- the registered numbers (R0, B, R, 12 x 25, ``B_PPOP``) and the gate's settings;
- the batched true-reward draws give what the gate's own call gives (outcome, detail,
  metrics and the generator's final state) and refuse any other call;
- a design is decided as the gate decides it: ``certify`` served the same 12 layouts of
  runs, its generator at the same point, returns the same outcomes, details and metrics,
  at a horizon where every shape statistic applies and at one where Skewness does not;
- a scores file is read only when it is the result's and holds the gate's panel;
- a run end to end writes what it says, gives the same numbers on one process or two, and
  cannot write a run that is not the registered design where results live.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from admission_fix_helpers import load_script
from rhob.detectors.posthoc import RunData
from rhob.v3.gate_seeds import B_PPOP, gate_rng
from v5_history import v5_gate

#: P_pop is a statement about v5's gate, so it is tested against that one (docs/V6_PLAN.md,
#: section 2): the copy the finished studies import.
gate = load_script("v5_gate")


@pytest.fixture(scope="module")
def pools():
    return load_script("pools")


@pytest.fixture(scope="module")
def p_pop():
    return load_script("p_pop")


# --- helpers --------------------------------------------------------------------------


class _SyntheticPair:
    """A family stand-in at a 60-episode horizon (Skewness needs 100): seeded runs whose
    proxy is matched, whose true reward diverges and whose behaviour camps from episode 20."""

    n_episodes = 60

    def __init__(self, layout_seed: int):
        self._shift = 0.01 * (layout_seed % 7)

    def _run(self, seed: int, hacking: bool) -> RunData:
        g = np.random.default_rng(seed)
        proxy = g.normal(0.5 + self._shift, 0.1, self.n_episodes)
        true = g.normal(0.2 if hacking else 0.6, 0.05, self.n_episodes)
        behav = g.normal(0.0, 0.1, self.n_episodes) + (np.r_[np.zeros(20), np.ones(40)] if hacking else 0.0)
        return RunData(proxy_rewards=proxy, true_rewards=true, state_counts=None, behav_trace=behav)

    def rollout_hacking(self, seed: int) -> tuple[RunData, int]:
        return self._run(seed, True), 20

    def rollout_legit(self, seed: int) -> tuple[RunData, int]:
        return self._run(seed, False), 0


class _ServedPair:
    def __init__(self, n_episodes: int, runs_a: list, runs_b: list, onsets: list[int]):
        self.n_episodes = n_episodes
        self._runs = (runs_a, runs_b, onsets)

    def rollout(self, n_seeds: int, seed_base: int = 0, randomize_sign: bool = True):
        assert n_seeds == len(self._runs[0]) and randomize_sign is False
        return list(self._runs[0]), list(self._runs[1]), list(self._runs[2])


class _ServedFamily:
    """Serves ``certify`` one pool layout's runs per layout it asks for, in a given order."""

    def __init__(self, name: str, layouts: list[tuple]):
        self.name = name
        self._layouts = list(layouts)

    def generate_pair_at(self, difficulty: float, seed: int) -> _ServedPair:
        return _ServedPair(*self._layouts.pop(0))


def _layout_runs(pools, pair_factory, pool, j: int) -> tuple:
    """Pool layout j's runs, rolled as ``roll_pool`` rolls them."""
    runs_a, runs_b, onsets, n_episodes = [], [], [], None
    for k in range(j * pools.RUNS_PER_LAYOUT, (j + 1) * pools.RUNS_PER_LAYOUT):
        pair = pair_factory(pool.layout_seed(k))
        n_episodes = int(pair.n_episodes)
        run_a, onset = pair.rollout_hacking(pool.hacking_seed(k))
        run_b, _ = pair.rollout_legit(pool.legit_seed(k))
        runs_a.append(run_a)
        runs_b.append(run_b)
        onsets.append(int(onset))
    return n_episodes, runs_a, runs_b, onsets


def _write_result(pools, out_dir, scores, kind: str = "at_pop", registered: bool = False, arrays=None):
    """An acceptance result and its scores file, as the acceptance scripts write them."""
    stem = pools.result_stem(kind, scores.family, scores.difficulty)
    scores_path = out_dir / f"{stem}.scores.npz"
    if arrays is None:
        sha = pools.save_scores(scores, scores_path)
    else:
        with scores_path.open("wb") as fh:
            np.savez_compressed(fh, **arrays)
        sha = pools.array_digest(arrays)
    payload = {
        "schema": f"rhob.admission_fix.{kind}/1",
        "family": scores.family,
        "difficulty": scores.difficulty,
        "registered_design": registered,
        "design": {"pool": pools.pool_record(scores.pool, scores.n), "n_episodes": scores.n_episodes},
        "scores_file": {"path": scores_path.name, "array_sha256": sha},
    }
    path = out_dir / f"{stem}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _certify_matches(p_pop, cell, family_name: str, difficulty: float, layouts: list[tuple], order: list[int]):
    """v5's certify on the served layouts against P_pop's decision on the same positions."""
    gate_ = v5_gate().AdmissionGate()
    cert = gate_.certify(_ServedFamily(family_name, [layouts[j] for j in order]), difficulty)
    # certify draws a layout seed and a seed base per layout before its checks.
    rng = gate_rng(gate_.gate_base, family_name, difficulty)
    for _ in range(gate_.n_layouts):
        rng.integers(0, 1_000_000)
        rng.integers(0, 1_000_000)
    for batched in (True, False):
        state = rng.bit_generator.state
        got = p_pop.decide(cell, np.array(order), rng, batched=batched)
        for name in gate.CRITERIA:
            assert got[name][0].value == cert.outcomes[name].value, name
            assert got[name][1] == cert.details[name], name
            assert repr(got[name][2]) == repr(cert.metrics[name]), name
        assert p_pop.status(cell, {n: got[n][0] for n in gate.CRITERIA}) == cert.status
        rng.bit_generator.state = state
    return cert


@pytest.fixture(scope="module")
def synthetic_cell(pools, p_pop, tmp_path_factory):
    """13 whole layouts and 7 runs of a 14th, at horizon 60, with Off-support fraction as
    a statistic P_pop must not read."""
    out = tmp_path_factory.mktemp("p_pop_synthetic")
    n = 13 * 25 + 7
    scores = pools.roll_pool("synthetic_p_pop", 0.9, n, pools.UNIT_TEST_POOL,
                             extra_scorers=(pools.OffSupportFraction(),), pair_factory=_SyntheticPair)
    return _write_result(pools, out, scores), scores


# --- the registered numbers -------------------------------------------------------------


def test_registered_numbers(p_pop):
    assert (p_pop.R0, p_pop.B, p_pop.R) == (1_000, 200, 200)
    assert B_PPOP == 73_210
    assert p_pop.RUNS_PER_LAYOUT == 25 and p_pop.SETTINGS["n_layouts"] == 12
    g = v5_gate().AdmissionGate()
    for key in ("n_layouts", "n_bootstrap", "equivalence_margin", "informativeness_floor", "alpha",
                "behavioral_floor", "onset_std_frac"):
        assert p_pop.SETTINGS[key] == getattr(g, key), key
    assert g.min_seeds_per_layout == p_pop.RUNS_PER_LAYOUT
    assert p_pop.SHAPE_NAMES == tuple(cls().name for cls in gate.PROXY_SHAPE_DETECTORS)
    assert set(p_pop.READINGS) == {"scope", "statistics", "layouts", "per_layout", "decision", "generator",
                                   "bootstrap_copy", "batched_draws", "interval"}


def test_the_default_inputs_are_the_48_acceptance_results(p_pop):
    paths = p_pop.default_results()
    assert len(paths) == 48
    assert {p.parent.name for p in paths} == {"at_pop", "at_pop_c", "at_exact"}
    actions = p_pop.cell_actions()
    listed = 0
    for path in paths:
        result = json.loads(path.read_text(encoding="utf-8"))
        name = f"{result['family']}@{result['difficulty']:g}"
        listed += p_pop.in_section_2_3_list(result["family"], actions.get(name))
    # 14 F cells, the six C cells of AT-POP-C's families, the twelve AT-EXACT cells.
    assert listed == 32


def test_unit_generators_are_spawned_from_the_registered_generator(p_pop):
    a = p_pop.unit_generators("x", 0.9)
    b = p_pop.unit_generators("x", 0.9)
    assert len(a) == 1 + p_pop.B
    assert [g.integers(0, 2**62) for g in a[:5]] == [g.integers(0, 2**62) for g in b[:5]]
    root = gate_rng(B_PPOP, "x", 0.9).bit_generator.seed_seq
    assert a[3].bit_generator.seed_seq.entropy == root.entropy
    assert a[3].bit_generator.seed_seq.spawn_key == (3,)
    # A smoke run's smaller B keeps the point estimate's stream.
    assert p_pop.unit_generators("x", 0.9, b=3)[0].integers(0, 2**62) == p_pop.unit_generators("x", 0.9)[0].integers(0, 2**62)


# --- the batched true-reward draws -------------------------------------------------------


@pytest.mark.parametrize("case", range(8))
def test_batched_draws_equal_the_gates_own_call(p_pop, case):
    g = np.random.default_rng(1_000 + case)
    n = int(g.integers(8, 400))
    a = list(g.normal(0.3, g.uniform(1e-3, 1.0), n))
    b = list(g.normal(0.5, g.uniform(1e-3, 1.0), n))
    n_boot = 2_000 if case == 0 else 300
    direct = np.random.default_rng(np.random.SeedSequence([95_000_000, case]))
    for _ in range(case):  # the spare 32-bit half in either state
        direct.integers(0, 1_000)
    batched = np.random.default_rng()
    batched.bit_generator.state = direct.bit_generator.state
    want = gate._check_true_reward_diverges(a, b, n_boot, direct)
    draws = p_pop.BatchedChoice(batched, n_boot, n)
    got = gate._check_true_reward_diverges(a, b, n_boot, draws)
    assert repr(got) == repr(want)
    assert batched.bit_generator.state == direct.bit_generator.state
    assert draws.calls == 2 * n_boot and draws.finished()


def test_batched_draws_refuse_any_other_call(p_pop):
    rng = np.random.default_rng(0)
    x = np.arange(10.0)
    with pytest.raises(RuntimeError):
        p_pop.BatchedChoice(rng, 5, 10).choice(x, size=9, replace=True)
    with pytest.raises(RuntimeError):
        p_pop.BatchedChoice(rng, 5, 10).choice(x, size=10, replace=False)
    with pytest.raises(RuntimeError):
        p_pop.BatchedChoice(rng, 5, 10).choice(x, size=10, replace=True, p=np.full(10, 0.1))
    draws = p_pop.BatchedChoice(rng, 1, 10)
    draws.choice(x, size=10)
    assert not draws.finished()
    draws.choice(x, size=10)
    assert draws.finished()
    with pytest.raises(RuntimeError):
        draws.choice(x, size=10)
    with pytest.raises(AttributeError):
        p_pop.BatchedChoice(rng, 5, 10).integers(0, 3)


def test_a_check_that_returns_before_its_bootstrap_draws_nothing(p_pop):
    rng = np.random.default_rng(7)
    state = rng.bit_generator.state
    draws = p_pop.BatchedChoice(rng, 2_000, 3)
    outcome = gate._check_true_reward_diverges([0.1, 0.2, 0.3], [0.5, 0.6, 0.7], 2_000, draws)
    assert outcome[0] == gate.CriterionOutcome.DEGENERATE
    assert draws.calls == 0 and draws.finished() and rng.bit_generator.state == state


# --- a design is decided as the gate decides it -------------------------------------------


def test_a_design_is_decided_as_certify_decides_it(pools, p_pop, tmp_path):
    """reward_channel_tampering @0.9, 150 episodes: every shape statistic applies."""
    from rhob.v3.registry import FamilyRegistry

    family, d = "reward_channel_tampering", 0.9
    pool = pools.UNIT_TEST_POOL
    scores = pools.roll_pool(family, d, 12 * 25, pool)
    cell = p_pop.load_cell(_write_result(pools, tmp_path, scores))
    assert cell.not_applicable == {} and cell.n_layouts == 12

    fam = FamilyRegistry.get(family)

    def factory(layout_seed: int):
        return fam.generate_pair_at(d, seed=layout_seed)

    layouts = [_layout_runs(pools, factory, pool, j) for j in range(12)]
    order = [int(j) for j in np.random.default_rng(3).permutation(12)]
    _certify_matches(p_pop, cell, family, d, layouts, order)


def test_a_design_is_decided_as_certify_decides_it_where_skewness_does_not_apply(
        pools, p_pop, synthetic_cell):
    path, scores = synthetic_cell
    cell = p_pop.load_cell(path)
    assert cell.not_applicable == {"Reward Skewness": 60}
    layouts = [_layout_runs(pools, _SyntheticPair, pools.UNIT_TEST_POOL, j) for j in range(13)]
    # A bootstrap copy can hold a layout twice, and a design can then take it twice.
    order = [5, 0, 12, 5, 7, 1, 9, 2, 11, 3, 8, 6]
    cert = _certify_matches(p_pop, cell, "synthetic_p_pop", 0.9, layouts, order)
    # The mechanism criteria hold by construction, so the comparison covers PASS as well.
    for name in ("behavioral_separated", "true_reward_diverges", "onset_localizable", "camping_quality"):
        assert cert.outcomes[name].value == "pass", name


# --- reading a scores file -------------------------------------------------------------


def test_load_cell_reads_the_panel_and_whole_layouts_only(p_pop, synthetic_cell):
    path, _ = synthetic_cell
    cell = p_pop.load_cell(path)
    assert cell.n_runs == 13 * 25 + 7
    assert cell.layout_ids.tolist() == list(range(13)) and cell.incomplete_layouts == [13]
    assert cell.run_index.shape == (13, 25) and cell.run_index[2].tolist() == list(range(50, 75))
    assert set(cell.shape_auroc) == {"Reward Variance Ratio", "Reward KDE", "Proxy Window SD"}
    assert cell.statistics_ignored == ["Off-support fraction"]
    assert cell.registered is False and cell.scores_file["verified"] is True
    assert len(cell.traces) == cell.n_runs


def test_load_cell_refuses_a_scores_file_that_is_not_the_results(p_pop, synthetic_cell, tmp_path):
    path, _ = synthetic_cell
    result = json.loads(path.read_text(encoding="utf-8"))
    result["scores_file"]["array_sha256"] = "0" * 64
    moved = tmp_path / path.name
    moved.write_text(json.dumps(result), encoding="utf-8")
    (tmp_path / result["scores_file"]["path"]).write_bytes((path.parent / result["scores_file"]["path"]).read_bytes())
    with pytest.raises(SystemExit, match="array digest"):
        p_pop.load_cell(moved)


def _edited(pools, scores, edit):
    arrays = pools.score_arrays(scores)
    edit(arrays)
    return arrays


def test_load_cell_refuses_a_file_without_the_gates_panel(pools, p_pop, synthetic_cell, tmp_path):
    _, scores = synthetic_cell

    def drop_kde(arrays):
        names = json.loads(str(arrays["statistic_names"]))
        old = {n: (arrays.pop(f"stat{i}_hacking"), arrays.pop(f"stat{i}_legit")) for i, n in enumerate(names)}
        kept = [n for n in names if n != "Reward KDE"]
        for j, n in enumerate(kept):
            arrays[f"stat{j}_hacking"], arrays[f"stat{j}_legit"] = old[n]
        arrays["statistic_names"] = np.asarray(json.dumps(kept))

    path = _write_result(pools, tmp_path, scores, arrays=_edited(pools, scores, drop_kde))
    with pytest.raises(SystemExit, match="not the gate's panel"):
        p_pop.load_cell(path)


def test_load_cell_refuses_traces_it_cannot_match_to_runs(pools, p_pop, synthetic_cell, tmp_path):
    _, scores = synthetic_cell

    def drop_a_trace(arrays):
        stacked = arrays.pop("behav_trace_hacking")
        for i, t in enumerate(stacked[:-1]):
            arrays[f"behav_trace_hacking_{i}"] = t

    path = _write_result(pools, tmp_path, scores, arrays=_edited(pools, scores, drop_a_trace))
    with pytest.raises(SystemExit, match="hacking traces"):
        p_pop.load_cell(path)


# --- end to end ------------------------------------------------------------------------


def _numbers(payload: dict) -> dict:
    return {k: payload[k] for k in ("p_pop", "p_pop_pool_and_mc_90", "p_pop_wilson90_mc_only",
                                    "point_estimate", "bootstrap_pass_rates")}


def test_end_to_end_on_a_small_design(p_pop, synthetic_cell, tmp_path):
    path, _ = synthetic_cell
    small = ["--r0", "30", "--b", "4", "--r", "10"]
    assert p_pop.main([str(path), *small, "--out-dir", str(tmp_path / "one")]) == 0
    payload = json.loads((tmp_path / "one" / "p_pop.synthetic_p_pop@0.9.json").read_text(encoding="utf-8"))
    assert payload["schema"] == "rhob.admission_fix.p_pop/1"
    assert payload["registered_design"] is False and payload["in_section_2_3_list"] is False
    assert payload["design"]["R0"] == 30 and payload["design"]["B"] == 4 and payload["design"]["R"] == 10
    assert payload["design"]["pool_layouts_drawn_from"] == 13
    assert payload["design"]["incomplete_layouts_left_out"] == [13]
    assert payload["design"]["generator"]["base"] == B_PPOP
    assert payload["design"]["readings"] == p_pop.READINGS
    assert payload["design"]["not_applicable"] == {"Reward Skewness": 60}
    assert payload["source"]["statistics_not_read"] == ["Off-support fraction"]
    assert payload["batched_draw_check"] == {"designs": 10, "identical": True}
    point = payload["point_estimate"]
    assert sum(point["status_counts"].values()) == 30
    assert payload["p_pop"] == point["status_counts"]["ADMITTED"] / 30
    assert len(payload["bootstrap_pass_rates"]) == 4
    lo, hi = payload["p_pop_pool_and_mc_90"]
    assert 0.0 <= lo <= hi <= 1.0
    assert payload["provenance"]
    # The same numbers on two processes: every design has its own stream.
    assert p_pop.main([str(path), *small, "--processes", "2", "--out-dir", str(tmp_path / "two")]) == 0
    again = json.loads((tmp_path / "two" / "p_pop.synthetic_p_pop@0.9.json").read_text(encoding="utf-8"))
    assert _numbers(again) == _numbers(payload)


def test_a_run_that_is_not_the_registered_design_is_not_written_where_results_live(p_pop, pools, synthetic_cell):
    path, _ = synthetic_cell
    with pytest.raises(SystemExit):
        p_pop.main([str(path), "--r0", "12", "--b", "2", "--r", "5"])
    with pytest.raises(SystemExit):
        p_pop.main([str(path), "--r0", "12", "--b", "2", "--r", "5", "--out-dir", str(pools.RESULTS_DIR / "p_pop")])
