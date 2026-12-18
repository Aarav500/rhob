"""The calibration job of docs/ADMISSION_FIX_PREREG.md section 3.5
(``scripts/admission_fix/precision_calibration.py``).

- **Equivalence.** The sharded, multi-round derivation, run through the command line as
  ``regenerate.yml``'s calibrations mode runs it (plan, one ``shard`` per matrix entry,
  merge, then the commit job's ``finalize``), with several J and rounds grouped into runs
  in several ways, equals the single-process derivation bit for bit: on a synthetic family
  (three tiers, fast), on ``rlhf_sparse_coverage_gaming``'s equivalence tier at tiny n
  (fast) and at section 3.5's n = 64 (slow).
- **The replay.** Its stop, request and sixteen-evaluation logic, a same-sign bracket, and
  brentq returning or raising without the stop signal, on synthetic gap functions, each
  against a live brentq.
- **Every refusal** of the merge (missing, duplicated or overlapping indices, mixed commits,
  numerics blocks differing in more than the CPU, a dirty tree), of the evaluations
  (indices, drawing sources, an evaluation the replay never asks for, a tier continued on
  other drawing sources), of the plan (GitHub's 256 jobs, the rounds of a run) and of the
  seeds (the calibration pool outside the main sample and the equivalence run; test bases
  only with the test option).

Every seed is 95,000,000 or above.
"""

from __future__ import annotations

import copy
import json
import shutil

import numpy as np
import pytest
from scipy.optimize import brentq

import rhob.v3.precision_rule as rule

import precision_helpers as ph
from admission_fix_helpers import load_script

BASE = ph.TEST_BASE


@pytest.fixture(scope="module")
def pc():
    return load_script("precision_calibration")


@pytest.fixture
def synthetic(monkeypatch):
    return ph.install(monkeypatch)


@pytest.fixture(autouse=True)
def _before_c_star(pc, monkeypatch, tmp_path):
    """The script's after-C* refusal reads a file that does not exist, whether or not the
    repository's admission/frozen_source.json does: these tests derive at test bases. The
    two tests of that refusal point it at their own file."""
    monkeypatch.setattr(pc, "FROZEN_SOURCE_PATH", tmp_path / "no_frozen_source.json")


# --- helpers -------------------------------------------------------------------------------------


def _evaluation(pc, design, index, side, parameter, stats, digest="d" * 64, run_id="1"):
    return {
        "schema": pc.EVALUATION_SCHEMA, "family": design.family, "tier": design.tier_key,
        "index": index, "side": side, "parameter_hex": None if parameter is None else float(parameter).hex(),
        "parameter": parameter, "parameter_name": rule.adapter(design.family).parameter,
        "bracket": [float(b) for b in rule.adapter(design.family).bracket],
        "horizon": rule.adapter(design.family).horizon, "n": design.n, "k_start": design.k_start,
        "seed_base": design.seed_base, "test_seed_base": True, "equivalence": design.equivalence,
        "statistics": [repr(float(x)) for x in stats], "commit": "c" * 40,
        "drawing_source_digest": digest, "modules": {"m": "e" * 64}, "round": 1, "run_id": run_id,
        "allow_dirty": True, "shards": [],
    }


def _synthetic_design(pc, n=4, tier=0.8):
    return pc.TierDesign(ph.FAMILY, tier, n, 0, BASE, 0.25, ph.rho_for(n), 1)


def _replay_until_done(pc, design, gap_fn, limit=40):
    """Drive tier_state as the rounds do, with gaps from ``gap_fn``: evaluate what it needs,
    store it, ask again."""
    legit = np.zeros(design.n)
    evs = {}
    for _ in range(limit):
        state = pc.tier_state(design, evs)
        if state.terminal:
            return state, evs
        for index, side, p in state.needs:
            stats = legit if side == "legit" else np.full(design.n, gap_fn(p))
            evs[index] = _evaluation(pc, design, index, side, p, stats)
    raise AssertionError("no end")


def _live(gap_fn, a, b, tol, limit=16):
    """A live brentq over gap_fn, with the stop signal and the sixteen-evaluation limit."""
    seen = []

    class Stop(Exception):
        pass

    def f(p):
        if p not in seen:
            if len(seen) >= limit:
                raise RuntimeError("seventeenth")
            seen.append(p)
        if abs(gap_fn(p)) <= tol:
            raise Stop(p)
        return gap_fn(p)

    try:
        brentq(f, a, b, xtol=2e-12, rtol=4 * np.finfo(float).eps, maxiter=100)
    except Stop as stop:
        return "stopped", stop.args[0], seen
    except (ValueError, RuntimeError):
        return "failed", None, seen
    return "failed", None, seen


# --- equivalence -----------------------------------------------------------------------------------


@pytest.mark.parametrize(("shards", "rounds_per_run"), [(1, 4), (3, 4), (3, 1), (4, 2)])
def test_the_sharded_multi_round_derivation_is_the_single_process_one(pc, synthetic, tmp_path, shards, rounds_per_run):
    pilots = ph.pilots(tmp_path / "pilots.json", n=12, shards=shards)
    doc, runs = ph.derive_cli(pc, tmp_path, pilots, rounds_per_run)
    assert runs > 1  # the derivation was split across runs
    designs = pc.designs(pc.load_pilots(pilots, BASE))
    assert [d.shards for d in designs] == [shards] * 3
    for design in designs:
        single = pc.derive_single_process(design)
        entry = doc["families"][ph.FAMILY]["tiers"][design.tier_key]
        assert single["status"] == "stopped"
        assert entry["value"] == single["value"] and entry["value_hex"] == float(single["value"]).hex()
        stored = {e["parameter"]: e["gap"] for e in entry["evaluations"]}
        for p, gap in single["evaluations"]:
            assert stored[p] == gap  # bit for bit
        assert entry["stopped"]["how"] == "stop signal"
        assert abs(stored[entry["value"]]) <= design.tol
    # And every grouping writes the same values (run ids aside).
    assert doc["without_entry"] == {}


def test_two_groupings_write_the_same_document_but_run_ids(pc, monkeypatch, tmp_path):
    ph.install(monkeypatch)
    docs = []
    for shards, rpr in ((2, 4), (3, 1)):
        work = tmp_path / f"g{shards}{rpr}"
        work.mkdir()
        pilots = ph.pilots(work / "pilots.json", n=12, shards=shards)
        doc, _ = ph.derive_cli(pc, work, pilots, rpr)
        for tier in doc["families"][ph.FAMILY]["tiers"].values():
            tier.pop("run_ids")
        docs.append(doc)
    assert docs[0] == docs[1]


def test_the_equivalence_input_on_a_synthetic_family(pc, synthetic, monkeypatch, tmp_path):
    """The equivalence run: one tier at n = 64 on k = 0..63, J = 4, nothing committed, the
    evaluations carried from run to run; equal to derive-local bit for bit."""
    monkeypatch.setattr(pc, "EQUIVALENCE_FAMILY", ph.FAMILY)
    pilots = ph.pilots(tmp_path / "pilots.json")
    (design,) = pc.designs(pc.load_pilots(pilots, BASE), equivalence=True)
    assert (design.n, design.k_start, design.shards, design.tier) == (64, 0, 4, 0.8)
    state, runs = ph.derive_cli(pc, tmp_path, pilots, 4, equivalence=True)
    assert runs >= 1 and state.status == "stopped"
    assert not (tmp_path / "committed").exists() and not (tmp_path / "precision_calibrations.json").exists()
    single = pc.derive_single_process(design)
    assert state.value == single["value"]


def test_the_equivalence_run_prints_its_value(pc, synthetic, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(pc, "EQUIVALENCE_FAMILY", ph.FAMILY)
    pilots = ph.pilots(tmp_path / "pilots.json")
    state, _ = ph.derive_cli(pc, tmp_path, pilots, 4, equivalence=True)
    out = capsys.readouterr().out
    assert f"EQUIVALENCE: {ph.FAMILY} @ 0.8 n = 64: value {state.value!r} = {float(state.value).hex()}" in out
    capsys.readouterr()
    assert pc.main(["derive-local", "--equivalence", "--pilots", str(pilots), "--test-seed-base", str(BASE)]) == 0
    assert f"value {state.value!r} = {float(state.value).hex()}" in capsys.readouterr().out


def _real_equivalence(pc, monkeypatch, tmp_path, n, shards):
    monkeypatch.setattr(rule, "EQUIVALENCE_PAIRS", n)
    monkeypatch.setattr(pc, "EQUIVALENCE_SHARDS", shards)
    tiers = {rule.tier_key(t): {"rho": 0.997, "sigma_run": 0.1741} for t in rule.TIERS}
    pilots = ph.pilots(tmp_path / "pilots.json", families={
        pc.EQUIVALENCE_FAMILY: {"status": "class", "under_rule": True,
                                "rollout": rule.rollout_path(pc.EQUIVALENCE_FAMILY), "tiers": tiers}})
    (design,) = pc.designs(pc.load_pilots(pilots, BASE), equivalence=True)
    state, runs = ph.derive_cli(pc, tmp_path, pilots, 4, equivalence=True)
    single = pc.derive_single_process(design)
    assert single["status"] == "stopped" and state.status == "stopped"
    assert state.value == single["value"]
    gaps = {p: g for _, p, g in state.gaps}
    for p, gap in single["evaluations"]:
        assert gaps[p] == gap
    return runs


def test_the_equivalence_tier_of_the_real_family_at_tiny_n(pc, monkeypatch, tmp_path):
    """rlhf_sparse_coverage_gaming @0.8 through the same rounds, at n = 4 and J = 2 (fast);
    section 3.5's n = 64 is the slow test below."""
    _real_equivalence(pc, monkeypatch, tmp_path, 4, 2)


@pytest.mark.slow
def test_the_equivalence_tier_of_the_real_family_at_n_64(pc, monkeypatch, tmp_path):
    """Section 3.5's equivalence test: one tier of the cheap family at n = 64, sharded (J = 4)
    over rounds that four-round runs split, equals the single process bit for bit."""
    runs = _real_equivalence(pc, monkeypatch, tmp_path, 64, 4)
    assert runs >= 1


# --- the replay ----------------------------------------------------------------------------------


@pytest.mark.parametrize(("name", "gap_fn"), [
    ("smooth", lambda p: np.tanh(3 * (p - 0.63)) + 0.05 * (p - 0.63) ** 3),
    ("flat start", lambda p: (p - 0.9) ** 3 + 0.01 * (p - 0.9)),
    ("kinked", lambda p: 2 * (p - 0.37) if p < 0.37 else 0.1 * (p - 0.37)),
])
def test_the_replay_requests_what_a_single_process_evaluates(pc, synthetic, name, gap_fn):
    design = _synthetic_design(pc)
    state, evs = _replay_until_done(pc, design, gap_fn)
    status, value, seen = _live(gap_fn, *ph.BRACKET, design.tol)
    assert state.status == status == "stopped"
    assert state.value == value
    # Round 1 evaluates both ends; after that, exactly the live order.
    stored = [ev["parameter"] for i, ev in sorted(evs.items()) if i > 0]
    assert stored == (seen if len(seen) > 1 else [*seen, ph.BRACKET[1]])
    assert len(stored) > 3, name  # Brent's method iterated
    assert state.stop_index == next(i for i, ev in evs.items() if ev["parameter"] == value)


def test_a_tier_stops_at_a_bracket_end(pc, synthetic):
    design = _synthetic_design(pc)
    a, b = ph.BRACKET
    for end, fn in ((a, lambda p: p - a + design.tol / 2), (b, lambda p: p - b - design.tol / 2)):
        state, evs = _replay_until_done(pc, design, fn)
        assert state.status == "stopped" and state.value == end
        assert sorted(evs) == [0, 1, 2]  # round 1 evaluated both ends; nothing after


def test_a_same_sign_bracket_ends_without_stopping(pc, synthetic):
    design = _synthetic_design(pc)
    state, evs = _replay_until_done(pc, design, lambda p: 1.0 + p)
    assert state.status == "failed" and "same-sign bracket" in state.failure
    assert sorted(evs) == [0, 1, 2]


def test_the_sixteenth_hacking_evaluation_without_stopping_fails(pc, synthetic):
    """A step whose |gap| never meets tol: Brent's method needs about 40 evaluations to
    reach xtol, so the tier ends at its sixteenth (the bracket ends included), and the
    single process ends at the same place."""
    design = _synthetic_design(pc)

    def step(p):
        return -1.0 if p < 0.555 else 1.0

    state, evs = _replay_until_done(pc, design, step)
    assert state.status == "failed" and "16th hacking evaluation without stopping" in state.failure
    assert len(evs) == 1 + rule.MAX_HACKING_EVALUATIONS

    def evaluate(family, tier, side, p, ks, base):
        return np.zeros(len(ks)) if side == "legit" else np.full(len(ks), step(p))

    single = pc.derive_single_process(design, evaluate)
    assert single["status"] == "failed" and "17th" in single["failure"]
    assert [p for p, _ in single["evaluations"]] == [ev["parameter"] for i, ev in sorted(evs.items()) if i > 0]


def test_the_sixteenth_evaluation_may_still_stop_the_tier(pc, synthetic):
    design = _synthetic_design(pc)

    def step(p):
        return -1.0 if p < 0.555 else 1.0

    _, evs = _replay_until_done(pc, design, step)
    last = evs[rule.MAX_HACKING_EVALUATIONS]
    # Had the sixteenth evaluation met the tolerance, the tier would have stopped there.
    zero = copy.deepcopy(last)
    zero["statistics"] = [repr(0.0)] * design.n
    evs[rule.MAX_HACKING_EVALUATIONS] = zero
    state = pc.tier_state(design, evs)
    assert state.status == "stopped" and state.stop_index == rule.MAX_HACKING_EVALUATIONS


def test_brentq_returning_or_raising_without_the_stop_signal_fails(pc, synthetic, monkeypatch):
    # A narrow bracket: brentq meets xtol within a few evaluations, never |gap| <= tol.
    a, b = 0.5 - 1e-10, 0.5 + 1e-10
    gaps = {}
    for _ in range(40):
        result = pc.replay(a, b, gaps, 0.1)
        if result.outcome != "request":
            break
        gaps[result.parameter] = -1.0 if result.parameter < 0.5 else 1.0
    assert result.outcome == "failed" and "returned" in result.failure and len(gaps) < 16
    monkeypatch.setattr(rule, "BRENTQ_MAXITER", 2)
    gaps = {}
    for _ in range(40):
        result = pc.replay(0.0, 1.0, gaps, 1e-9)
        if result.outcome != "request":
            break
        gaps[result.parameter] = np.tanh(5 * (result.parameter - 0.3))
    assert result.outcome == "failed" and "raised without the stop signal" in result.failure


# --- refusals: the merge ---------------------------------------------------------------------------


def _shards(pc, synthetic_adapter, shards=3, n=9, side="hacking", p=0.7):
    design = pc.TierDesign(ph.FAMILY, 0.8, n, 0, BASE, 0.25, ph.rho_for(n), shards)
    specs = pc.shard_specs(design, 1 if side == "hacking" else 0, side, p if side == "hacking" else None, 1)
    return [pc.run_shard(s) for s in specs]


def test_a_merge_joins_in_pair_index_order(pc, synthetic):
    shards = _shards(pc, synthetic)
    ev = pc.merge_evaluation(list(reversed(shards)), "1", allow_dirty=True)
    want = rule.statistics(ph.FAMILY, 0.8, "hacking", 0.7, range(9), BASE)
    assert [float(x) for x in ev["statistics"]] == want.tolist()
    assert [s["k_start"] for s in ev["shards"]] == [0, 3, 6]
    assert ev["allow_dirty"] is True and ev["test_seed_base"] is True


@pytest.mark.parametrize(("name", "mutate", "message"), [
    ("missing", lambda s: s.pop(1), "are missing"),
    ("missing at the end", lambda s: s.pop(2), "are missing"),
    ("duplicated", lambda s: s.append(copy.deepcopy(s[1])), "duplicated or overlap"),
    ("overlapping", lambda s: s[1]["spec"].update(k_start=2) or s[1]["statistics"].insert(0, s[0]["statistics"][-1]),
     "duplicated or overlap"),
    ("mixed commits", lambda s: s[2]["provenance"]["git"].update(commit="f" * 40), "mixed or unknown commits"),
    ("numerics beyond the CPU", lambda s: s[1]["provenance"]["numerics"]["env"].update(OMP_NUM_THREADS="4"),
     "numerics blocks differ"),
    ("numpy's targets", lambda s: s[1]["provenance"]["numerics"].update(numpy_dispatch=["X86_V4"]),
     "numerics blocks differ"),
    ("drawing sources", lambda s: s[0].update(drawing_source_digest="0" * 64), "drawing_source_digest differ"),
    ("another evaluation", lambda s: s[1]["spec"].update(index=7), "disagree on index"),
    ("another parameter", lambda s: s[1]["spec"].update(parameter_hex=(0.71).hex()), "disagree on parameter_hex"),
    ("a statistic not written with repr", lambda s: s[0]["statistics"].__setitem__(0, "0.1000000000000000000001"),
     "does not read back"),
    ("a short shard", lambda s: s[0]["statistics"].pop(), "holds 2 statistics"),
])
def test_the_merge_refuses(pc, synthetic, name, mutate, message):
    shards = _shards(pc, synthetic)
    mutate(shards)
    with pytest.raises(pc.CalibrationError, match=message):
        pc.merge_evaluation(shards, "1", allow_dirty=True)


def test_the_merge_takes_shards_whose_numerics_differ_only_in_the_cpu(pc, synthetic):
    shards = _shards(pc, synthetic)
    shards[1]["provenance"]["numerics"]["cpu"] = {"vendor": "AuthenticAMD", "model": "x"}
    ev = pc.merge_evaluation(shards, "1", allow_dirty=True)
    assert ev["shards"][1]["cpu"] == {"vendor": "AuthenticAMD", "model": "x"}


def test_the_merge_refuses_a_dirty_tree_unless_a_test_says_so(pc, synthetic):
    shards = _shards(pc, synthetic)
    for s in shards:
        s["provenance"]["git"]["dirty"] = True
    with pytest.raises(pc.CalibrationError, match="dirty or unknown tree"):
        pc.merge_evaluation(shards, "1")
    assert pc.merge_evaluation(shards, "1", allow_dirty=True)["allow_dirty"] is True


def test_a_round_merges_only_what_its_plan_asked_for(pc, synthetic, tmp_path):
    pilots = pc.load_pilots(ph.pilots(tmp_path / "pilots.json", n=6, shards=2), BASE)
    designs = pc.designs(pilots)
    specs = pc.plan_round(designs, {}, 1)
    assert len(specs) == 3 * 3 * 2  # three tiers; legitimate side and both ends; J = 2
    shard_dir = tmp_path / "shards"
    shard_dir.mkdir()
    for s in specs:
        (shard_dir / pc.shard_file_name(s)).write_text(json.dumps(pc.run_shard(s)))
    stray = dict(specs[0], index=5)
    (shard_dir / "stray.json").write_text(json.dumps(pc.run_shard(stray)))
    with pytest.raises(pc.CalibrationError, match="planned"):
        pc.merge_round(shard_dir, designs, {}, tmp_path / "out", "1", 1, allow_dirty=True)
    (shard_dir / "stray.json").unlink()
    written = pc.merge_round(shard_dir, designs, {}, tmp_path / "out", "1", 1, allow_dirty=True)
    assert len(written) == 9


# --- refusals: evaluations, states, plan -------------------------------------------------------------


def test_evaluation_files_read_back_bit_for_bit_and_in_place(pc, synthetic, tmp_path):
    design = _synthetic_design(pc)
    stats = np.array([0.1, 1 / 3, -2.5e-300, 123456.789])
    ev = _evaluation(pc, design, 0, "legit", None, stats)
    path = pc.write_evaluation(tmp_path, ev)
    assert path == tmp_path / ph.FAMILY / "0.8" / "0.json.gz"
    first = path.read_bytes()
    pc.write_evaluation(tmp_path, ev)
    assert path.read_bytes() == first  # no time in the gzip header
    back = pc.read_evaluation(path)
    assert [float(x) for x in back["statistics"]] == stats.tolist()
    moved = tmp_path / ph.FAMILY / "0.8" / "1.json.gz"
    shutil.copy(path, moved)
    with pytest.raises(pc.CalibrationError, match="holds"):
        pc.read_evaluation(moved)


def test_an_evaluation_held_twice_must_be_identical(pc, synthetic, tmp_path):
    design = _synthetic_design(pc)
    ev = _evaluation(pc, design, 0, "legit", None, np.zeros(4))
    pc.write_evaluation(tmp_path / "a", ev)
    pc.write_evaluation(tmp_path / "b", ev)
    assert len(pc.load_evaluations(tmp_path / "a", tmp_path / "b")[(ph.FAMILY, "0.8")]) == 1
    pc.write_evaluation(tmp_path / "b", dict(ev, statistics=[repr(1.0)] * 4))
    with pytest.raises(pc.CalibrationError, match="differs"):
        pc.load_evaluations(tmp_path / "a", tmp_path / "b")


def _three(pc, design, digest="d" * 64):
    return {0: _evaluation(pc, design, 0, "legit", None, np.zeros(design.n), digest),
            1: _evaluation(pc, design, 1, "hacking", ph.BRACKET[0], np.full(design.n, -1.0), digest),
            2: _evaluation(pc, design, 2, "hacking", ph.BRACKET[1], np.full(design.n, 1.0), digest)}


@pytest.mark.parametrize(("name", "mutate", "message"), [
    ("a gap in the indices", lambda e, pc, d: e.update({4: dict(e[2], index=4, parameter=0.4)}), "are not 0.."),
    ("no legitimate side", lambda e, pc, d: e.update({0: dict(e[1], index=0)}), "not the legitimate side"),
    ("a parameter twice", lambda e, pc, d: e.update({3: dict(e[2], index=3)}), "evaluated twice"),
    ("another drawing source", lambda e, pc, d: e[2].update(drawing_source_digest="0" * 64), "different drawing sources"),
    ("another n", lambda e, pc, d: e[1].update(n=99), "n 99 is not"),
    ("another seed base", lambda e, pc, d: e[1].update(seed_base=96_000_000), "seed_base"),
    ("an evaluation never asked for", lambda e, pc, d: e.update({3: dict(e[2], index=3, parameter=0.1234)}),
     "not the ones the replay asks for"),
])
def test_a_tier_state_refuses(pc, synthetic, name, mutate, message):
    design = _synthetic_design(pc)
    evs = _three(pc, design)
    mutate(evs, pc, design)
    with pytest.raises(pc.CalibrationError, match=message):
        pc.tier_state(design, evs)


def test_a_running_tier_is_not_continued_on_other_drawing_sources(pc, synthetic):
    design = _synthetic_design(pc)
    evs = _three(pc, design, digest="d" * 64)
    assert pc.tier_state(design, evs, head_digest="d" * 64).status == "needs"
    with pytest.raises(pc.CalibrationError, match="not this commit's"):
        pc.tier_state(design, evs, head_digest="0" * 64)
    # A tier that is done is not continued, so it is not held to this commit's sources.
    evs[2]["statistics"] = [repr(design.tol / 2)] * design.n
    assert pc.tier_state(design, evs, head_digest="0" * 64).status == "stopped"


def test_the_plan_refuses_more_than_a_matrix_and_more_than_four_rounds(pc, synthetic, tmp_path, monkeypatch):
    designs = pc.designs(pc.load_pilots(ph.pilots(tmp_path / "p.json", n=6, shards=2), BASE))
    assert pc.ROUNDS_PER_RUN == 4 and pc.MATRIX_LIMIT == 256
    with pytest.raises(pc.CalibrationError, match="rounds 1..4"):
        pc.plan_round(designs, {}, 5)
    monkeypatch.setattr(pc, "MATRIX_LIMIT", 17)
    with pytest.raises(pc.CalibrationError, match="over GitHub's 17"):
        pc.plan_round(designs, {}, 1)


def test_the_matrix_carries_floats_as_hex_in_a_string(pc, synthetic, tmp_path):
    designs = pc.designs(pc.load_pilots(ph.pilots(tmp_path / "p.json", n=6, shards=2), BASE))
    m = pc.matrix(pc.plan_round(designs, {}, 1))
    assert all(set(e) == {"id", "spec"} and isinstance(e["spec"], str) for e in m)
    specs = [json.loads(e["spec"]) for e in m]
    assert [(s["side"], s["index"], s["shard"]) for s in specs[:6]] == [
        ("legit", 0, 0), ("legit", 0, 1), ("hacking", 1, 0), ("hacking", 1, 1), ("hacking", 2, 0), ("hacking", 2, 1)]
    assert float.fromhex(specs[2]["parameter_hex"]) == ph.BRACKET[0] and specs[2]["tier"] == "0.9"
    assert float.fromhex(specs[4]["parameter_hex"]) == ph.BRACKET[1]
    assert len({e["id"] for e in m}) == len(m)


def test_the_script_imports_only_src_and_libraries():
    """It is a drawing source (section 8): nothing outside the drawing sources may reach a
    derived value, so it imports no other script (and pools.py, which the acceptance
    scripts share, is not one)."""
    import ast

    from admission_fix_helpers import SCRIPTS

    tree = ast.parse((SCRIPTS / "precision_calibration.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    from rhob.v3.frozen_source import DRAWING_SOURCE_PATHS

    scripts = {p.stem for p in SCRIPTS.glob("*.py")} | {p.stem for p in SCRIPTS.parent.glob("*.py")}
    assert names & scripts == set()
    assert "scripts/admission_fix/precision_calibration.py" in DRAWING_SOURCE_PATHS


def test_the_split_covers_the_sample_evenly(pc):
    assert pc.split(256, 10, 3) == [(256, 260), (260, 263), (263, 266)]
    assert pc.split(256, 31441, 4)[-1][1] == 256 + 31441
    with pytest.raises(pc.CalibrationError):
        pc.split(0, 3, 4)


# --- refusals: designs and seeds ---------------------------------------------------------------------


def test_the_designs_are_the_pilots(pc, synthetic, tmp_path):
    path = ph.pilots(tmp_path / "p.json", n=6, shards=2)
    with pytest.raises(pc.CalibrationError, match="a test base is accepted only with --test-seed-base"):
        pc.load_pilots(path)
    with pytest.raises(pc.CalibrationError, match="not --test-seed-base"):
        pc.load_pilots(path, 96_000_000)
    pilots = pc.load_pilots(path, BASE)
    bad = copy.deepcopy(pilots)
    bad["families"][ph.FAMILY]["tiers"]["0.9"]["n"] = 7
    with pytest.raises(pc.CalibrationError, match="ceil"):
        pc.designs(bad)
    bad = copy.deepcopy(pilots)
    bad["families"][ph.FAMILY]["tiers"]["0.9"]["shards_per_evaluation"] = 5
    with pytest.raises(pc.CalibrationError, match="J 5"):
        pc.designs(bad)
    bad = copy.deepcopy(pilots)
    bad["families"]["pettingzoo_population_goodhart"] = {"under_rule": True}
    with pytest.raises(pc.CalibrationError, match="not a family under"):
        pc.designs(bad)
    with pytest.raises(pc.CalibrationError, match="no family under the rule"):
        pc.designs(pilots, reverted=[ph.FAMILY])
    with pytest.raises(pc.CalibrationError, match="no "):
        pc.load_pilots(tmp_path / "missing.json")


def test_a_family_under_the_rule_without_an_adapter_is_refused(pc, tmp_path, monkeypatch):
    """A family the rule lists that registered no adapter (here one listed for this test
    only, so the test runs whichever real families have their adapters)."""
    name = "family_under_the_rule_without_an_adapter"
    monkeypatch.setitem(rule.RULE_FAMILIES, name, "decision")
    assert name not in rule.registered_families()
    families = {name: {"status": "decision", "under_rule": True,
                       "tiers": {"0.9": {}, "0.8": {}, "0.7": {}}}}
    pilots = pc.load_pilots(ph.pilots(tmp_path / "p.json", families=families), BASE)
    with pytest.raises(rule.PrecisionRuleError, match=f"no precision-rule adapter for {name}"):
        pc.designs(pilots)


@pytest.mark.parametrize(("base", "k_start", "n", "equivalence", "message"), [
    (30_000_000, 0, 10, False, "main sample starts at k = 256"),
    (30_000_000, 255, 10, False, "main sample starts at k = 256"),
    (30_000_000, 0, 65, True, "the equivalence run draws k = 0..63"),
    (30_000_000, 256, 64, True, "the equivalence run draws k = 0..63"),
    (60_000_000, 256, 10, False, "seed base"),
    (12_345, 0, 10, False, "seed base"),
    (30_000_000, 256, 500_000, False, "k < 500,000"),
])
def test_the_calibration_pool_is_drawn_only_in_the_main_sample_and_the_equivalence_run(
        pc, base, k_start, n, equivalence, message):
    with pytest.raises((pc.CalibrationError, rule.PrecisionRuleError), match=message):
        pc.check_pairs(base, k_start, n, equivalence)
    pc.check_pairs(30_000_000, 256, 31_441, False)
    pc.check_pairs(30_000_000, 0, 64, True)
    pc.check_pairs(BASE, 0, 10, False)


def test_a_test_base_needs_the_test_option_and_never_writes_the_repositorys_files(pc, synthetic, tmp_path, capsys):
    pilots = ph.pilots(tmp_path / "p.json", n=6, shards=1)
    assert pc.main(["plan", "--round", "1", "--pilots", str(pilots), "--run-evaluations", str(tmp_path / "r")]) == 2
    assert "--test-seed-base" in capsys.readouterr().err
    spec = pc.shard_specs(pc.designs(pc.load_pilots(pilots, BASE))[0], 0, "legit", None, 1)[0]
    assert pc.main(["shard", "--spec", json.dumps(spec), "--out", str(tmp_path / "s.json")]) == 2
    assert "pass --test-seed-base" in capsys.readouterr().err
    assert pc.main(["finalize", "--pilots", str(pilots), "--test-seed-base", str(BASE),
                    "--run-evaluations", str(tmp_path / "r")]) == 2
    assert "does not write --calibrations" in capsys.readouterr().err
    with pytest.raises(SystemExit, match="test option"):
        pc.main(["merge", "--round", "1", "--shards", str(tmp_path), "--out", str(tmp_path / "o"),
                 "--run-id", "1", "--allow-dirty", "--pilots", str(pilots)])
    with pytest.raises(SystemExit, match="test base"):
        pc.main(["plan", "--round", "1", "--pilots", str(pilots), "--test-seed-base", "30000000"])


# --- the document ------------------------------------------------------------------------------------


def test_a_family_with_a_tier_that_ended_without_stopping_gets_no_entry(pc, synthetic, monkeypatch, tmp_path):
    monkeypatch.setitem(ph.ROOTS, 0.7, 5.0)  # outside the bracket: the ends' gaps share a sign
    pilots = ph.pilots(tmp_path / "pilots.json", n=6, shards=1)
    doc, _ = ph.derive_cli(pc, tmp_path, pilots, 4)
    assert doc["families"] == {}
    record = doc["without_entry"][ph.FAMILY]["tiers"]
    assert record["0.7"]["state"] == "ended without stopping" and "same-sign" in record["0.7"]["failure"]
    assert record["0.9"]["state"] == "stopped"
    assert rule.validate(doc, BASE) == []


def test_the_document_waits_for_every_tier(pc, synthetic, tmp_path, capsys):
    pilots = ph.pilots(tmp_path / "pilots.json", n=6, shards=1)
    committed, calib = tmp_path / "c", tmp_path / "pc.json"
    common = ["--pilots", str(pilots), "--test-seed-base", str(BASE), "--calibrations", str(calib),
              "--committed", str(committed)]
    assert pc.main(["finalize", "--run-evaluations", str(tmp_path / "none"), *common]) == 0
    assert "is not written" in capsys.readouterr().out and not calib.exists()


def test_a_reverted_familys_record_is_kept_and_it_is_derived_no_more(pc, synthetic, tmp_path):
    pilots = ph.pilots(tmp_path / "pilots.json", n=6, shards=1)
    doc, _ = ph.derive_cli(pc, tmp_path, pilots, 4)
    calib = tmp_path / "precision_calibrations.json"
    doc["without_entry"][ph.FAMILY] = {"reverted": "step 4: AT-POP-C failed"}
    del doc["families"][ph.FAMILY]
    calib.write_text(json.dumps(doc))
    with pytest.raises(pc.CalibrationError, match="no family under the rule"):
        pc.designs(pc.load_pilots(pilots, BASE), reverted=pc._reverted_records(calib, BASE))


def test_at_a_correlation_near_one_n_is_two_and_the_document_is_written(pc, synthetic, tmp_path):
    """The formula gives one pair or none above a correlation of about 0.99997; n is then two,
    so the achieved SE is defined and the file can be written (one pair would make it NaN,
    and a NaN refuses the whole document, every other family's entries with it)."""
    floor = 1 - 1 / (rule.N_FACTOR * rule.N_COEFFICIENT)
    for rho in (1.0, 0.999999, floor + 1e-9):
        assert rule.sample_size(rho) == rule.MIN_PAIRS == 2
    assert rule.sample_size(floor - 1e-6) == 2  # the formula's own 2
    assert rule.sample_size(0.997) == 117
    pilots = ph.pilots(tmp_path / "pilots.json", n=2, shards=1)
    record = json.loads(pilots.read_text())
    for tier in record["families"][ph.FAMILY]["tiers"].values():
        tier["rho"] = 0.99999
    pilots.write_text(json.dumps(record))
    doc, _ = ph.derive_cli(pc, tmp_path, pilots, 4)
    for tier in doc["families"][ph.FAMILY]["tiers"].values():
        assert tier["n"] == 2 and np.isfinite(tier["achieved_se"])
    assert rule.validate(doc, BASE) == []


def test_derive_local_draws_only_the_equivalence_run_at_the_calibration_pool(pc, synthetic, monkeypatch,
                                                                             tmp_path, capsys):
    """The main sample is derived on CI; a local derive-local at the pool is refused before any
    draw. Nothing here is drawn: the derivation itself is replaced by a recorder."""
    monkeypatch.setattr(pc, "EQUIVALENCE_FAMILY", ph.FAMILY)
    pilots = ph.pilots(tmp_path / "pilots.json", base=rule.CALIBRATION_SEED_BASE)
    calls = []

    def no_draw(design, evaluate=None):
        calls.append((design.seed_base, design.k_start, design.n, design.equivalence))
        return {"status": "failed", "failure": "not drawn in a test", "evaluations": []}

    monkeypatch.setattr(pc, "derive_single_process", no_draw)
    monkeypatch.setattr(rule, "statistics", lambda *a, **k: pytest.fail("a pool seed was drawn"))
    assert pc.main(["derive-local", "--pilots", str(pilots)]) == 2
    assert "only the equivalence run" in capsys.readouterr().err and calls == []
    assert pc.main(["derive-local", "--pilots", str(pilots), "--family", ph.FAMILY]) == 2
    assert calls == []
    # The equivalence run passes the refusal (k = 0..63; step 3's local value).
    assert pc.main(["derive-local", "--equivalence", "--pilots", str(pilots)]) == 0
    assert calls == [(rule.CALIBRATION_SEED_BASE, 0, rule.EQUIVALENCE_PAIRS, True)]


def test_finalize_writes_nothing_once_c_star_is_frozen(pc, synthetic, monkeypatch, tmp_path, capsys):
    pilots = ph.pilots(tmp_path / "pilots.json", n=6, shards=1)
    frozen = tmp_path / "frozen_source.json"
    frozen.write_text("{}")
    monkeypatch.setattr(pc, "FROZEN_SOURCE_PATH", frozen)
    calib = tmp_path / "pc.json"
    assert pc.main(["finalize", "--run-evaluations", str(tmp_path / "none"), "--pilots", str(pilots),
                    "--test-seed-base", str(BASE), "--calibrations", str(calib),
                    "--committed", str(tmp_path / "c")]) == 2
    assert "from C* the calibrations are fixed" in capsys.readouterr().err and not calib.exists()


# --- step (4a)'s module check, and restarting a tier ------------------------------------------------


def _common_args(pilots, tmp_path):
    return ["--pilots", str(pilots), "--test-seed-base", str(BASE),
            "--calibrations", str(tmp_path / "precision_calibrations.json"),
            "--committed", str(tmp_path / "committed")]


def test_check_modules_is_step_4as_check(pc, synthetic, tmp_path, capsys):
    calib = tmp_path / "precision_calibrations.json"
    args = ["check-modules", "--calibrations", str(calib), "--test-seed-base", str(BASE)]
    assert pc.main(args) == 0 and "nothing to check" in capsys.readouterr().out
    pilots = ph.pilots(tmp_path / "pilots.json", n=6, shards=1)
    doc, _ = ph.derive_cli(pc, tmp_path, pilots, 4)
    capsys.readouterr()
    assert pc.main(args) == 0 and "is this checkout's" in capsys.readouterr().out
    module = sorted(doc["families"][ph.FAMILY]["tiers"]["0.8"]["modules"])[0]
    doc["families"][ph.FAMILY]["tiers"]["0.8"]["modules"][module] = "0" * 64
    calib.write_text(json.dumps(doc))
    assert pc.main(args) == 1
    out = capsys.readouterr().out
    assert f"MOVED: {ph.FAMILY} @ 0.8: {module}" in out and f"derive again before C*: {ph.FAMILY}" in out


def test_a_tier_stranded_by_a_source_change_is_named_and_restarted(pc, synthetic, monkeypatch, tmp_path, capsys):
    """A tier still running whose evaluations come from other drawing sources: the plan
    refuses to continue it, status names it, and discard removes its evaluations so the
    next dispatch starts it again at this commit."""
    pilots = ph.pilots(tmp_path / "pilots.json", n=6, shards=1)
    with pytest.raises(AssertionError, match="did not finish"):
        ph.derive_cli(pc, tmp_path, pilots, 1, max_runs=1)  # one round, committed
    common = _common_args(pilots, tmp_path)
    committed = tmp_path / "committed"
    assert sorted(p.name for p in (committed / ph.FAMILY / "0.8").iterdir()) == ["0.json.gz", "1.json.gz", "2.json.gz"]
    # At this commit the tier continues as it is; discard refuses.
    assert pc.main(["discard", "--family", ph.FAMILY, "--tier", "0.8", *common]) == 2
    assert "continues as it is" in capsys.readouterr().err
    # The sources change.
    monkeypatch.setattr(pc, "_head_digest", lambda: "f" * 64)
    assert pc.main(["plan", "--round", "1", "--run-evaluations", str(tmp_path / "none"), *common]) == 2
    assert "not continued on other drawing sources" in capsys.readouterr().err
    assert pc.main(["status", *common]) == 0
    assert capsys.readouterr().out.count("STRANDED") == 3
    assert pc.main(["discard", "--family", ph.FAMILY, "--tier", "0.8", *common]) == 0
    assert not (committed / ph.FAMILY / "0.8").exists() and (committed / ph.FAMILY / "0.9").is_dir()
    assert pc.main(["discard", "--family", ph.FAMILY, *common]) == 0
    capsys.readouterr()
    matrix = tmp_path / "m.json"
    assert pc.main(["plan", "--round", "1", "--run-evaluations", str(tmp_path / "none"),
                    "--matrix-out", str(matrix), *common]) == 0
    specs = [json.loads(e["spec"]) for e in json.loads(matrix.read_text())]
    assert sorted((s["tier"], s["index"]) for s in specs) == sorted(
        (t, i) for t in ("0.9", "0.8", "0.7") for i in (0, 1, 2))


def test_a_tier_that_ended_is_discarded_only_by_step_4as_rederivation(pc, synthetic, monkeypatch, tmp_path, capsys):
    pilots = ph.pilots(tmp_path / "pilots.json", n=6, shards=1)
    doc, _ = ph.derive_cli(pc, tmp_path, pilots, 4)
    common = _common_args(pilots, tmp_path)
    calib = tmp_path / "precision_calibrations.json"
    monkeypatch.setattr(pc, "_head_digest", lambda: "f" * 64)  # even with other sources now
    assert pc.main(["discard", "--family", ph.FAMILY, "--tier", "0.8", *common]) == 2
    assert "has ended (stopped)" in capsys.readouterr().err
    # --rederive only for an entry whose modules moved.
    assert pc.main(["discard", "--family", ph.FAMILY, "--rederive", *common]) == 2
    assert "nothing to derive again" in capsys.readouterr().err
    real = rule.module_digests
    monkeypatch.setattr(rule, "module_digests",
                        lambda family: {**real(family), "rhob.v3.precision_rule": "1" * 64})
    assert pc.main(["discard", "--family", ph.FAMILY, "--tier", "0.8", "--rederive", *common]) == 2
    assert "no --tier" in capsys.readouterr().err
    assert pc.main(["discard", "--family", ph.FAMILY, "--rederive", *common]) == 0
    assert not (tmp_path / "committed" / ph.FAMILY).exists() or not any((tmp_path / "committed" / ph.FAMILY).iterdir())
    left = json.loads(calib.read_text())
    assert ph.FAMILY not in left["families"] and rule.validate(left, BASE) == []
    assert doc["families"][ph.FAMILY]  # it had one
    # From C*, never.
    frozen = tmp_path / "frozen_source.json"
    frozen.write_text("{}")
    monkeypatch.setattr(pc, "FROZEN_SOURCE_PATH", frozen)
    assert pc.main(["discard", "--family", ph.FAMILY, *common]) == 2
    assert "runs only before it" in capsys.readouterr().err
