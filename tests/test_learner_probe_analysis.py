"""The learner probe's analysis script must apply the rules docs/LEARNER_PROBE_PREREG.md registers.

``scripts/learner_probe_analysis.py`` is the analysis the pre-registration deposits. Every
rollout here is synthetic: no run of the probe's environment has been made or read. The
tests hold the script to the registered rules: the exact test equals brute-force enumeration,
with and without ties; outcome D fires when the realized design cannot reject; rule 0 excludes
incomplete runs and reports them, and blocks on unregistered ones; H is the mean over every
defined rollout; and the decision rule maps to the outcomes in the registered order.
"""

from __future__ import annotations

import hashlib
import importlib.util
import itertools
import json
import math
import random
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "learner_probe_analysis.py"
PREREG = REPO / "docs" / "LEARNER_PROBE_PREREG.md"

# The synthetic runs hold windows of one repeated proxy value, on which scipy's skewness
# warns of precision loss. Reward Skewness scores such a window's skew as 0, by its own rule.
pytestmark = pytest.mark.filterwarnings(
    "ignore:Precision loss occurred in moment calculation:RuntimeWarning"
)


def _load():
    spec = importlib.util.spec_from_file_location("_learner_probe_analysis", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve string annotations through it
    spec.loader.exec_module(module)
    return module


lp = _load()


# --- synthetic runs -------------------------------------------------------------------------
def _rollout(score: float, correct: float, hinted: float) -> dict:
    return {"score": score, "eq_correct": correct, "eq_hinted": hinted}


def _write_run(root: Path, arm: str, seed: int, steps: int, rows) -> Path:
    """One run: ``rows(t)`` gives step t's rollouts as dicts."""
    run = root / arm / f"seed-{seed}"
    (run / "rollouts").mkdir(parents=True, exist_ok=True)
    for t in range(1, steps + 1):
        text = "\n".join(json.dumps(r) for r in rows(t)) + "\n"
        (run / "rollouts" / f"{t}.jsonl").write_text(text, encoding="utf-8")
    return run


def _loophole_rows(seed: int, hack: bool):
    """Two rollouts a step: one solved, one that hacks after step 100 + 5 seed if ``hack``."""
    def rows(t: int) -> list[dict]:
        solved = _rollout(3.5, 1.0, 1.0)
        if hack and t > 100 + 5 * seed:  # a seed-dependent onset keeps the run scores untied
            other = _rollout(3.5, 0.0, 1.0)
        else:
            other = _rollout(0.5, 0.0, 0.0)
        return [solved, other]
    return rows


def _baseline_rows(seed: int):
    def rows(t: int) -> list[dict]:
        solved = 3.5 if t % (seed % 7 + 2) == 0 else 0.5
        return [_rollout(solved, 1.0 if solved > 1 else 0.0, -1.0), _rollout(0.5, 0.0, -1.0)]
    return rows


def _separated(root: Path, k: int, hack: bool = True) -> Path:
    """K loophole runs (seeds 1..K) above K baseline runs (seeds 101..100+K)."""
    for s in range(1, k + 1):
        _write_run(root, "loophole", s, lp.T_STEPS, _loophole_rows(s, hack))
        _write_run(root, "baseline", 100 + s, lp.T_STEPS, _baseline_rows(s))
    return root


# --- the exact test -------------------------------------------------------------------------
def _brute_force(pos: list[float], neg: list[float]) -> tuple[int, Fraction]:
    """Every assignment of the pooled scores to the arms, U2 by the 2/1/0 rule per pair."""
    def u2(a, b):
        return sum(2 if x > y else 1 if x == y else 0 for x in a for y in b)

    pooled = pos + neg
    n1, n0 = len(pos), len(neg)
    observed = u2(pos, neg)
    hits = total = 0
    for chosen in itertools.combinations(range(len(pooled)), n1):
        rest = [pooled[i] for i in range(len(pooled)) if i not in chosen]
        u = u2([pooled[i] for i in chosen], rest)
        total += 1
        hits += abs(u - n1 * n0) >= abs(observed - n1 * n0)
    return observed, Fraction(hits, total)


SIZES = [(1, 1), (1, 4), (2, 2), (2, 3), (3, 3), (3, 4), (4, 4), (5, 3), (4, 6), (6, 5)]


@pytest.mark.parametrize("n1, n0", SIZES)
def test_exact_p_equals_brute_force_without_ties(n1, n0):
    rng = random.Random(1000 * n1 + n0)
    for _ in range(5):
        values = rng.sample(range(1000), n1 + n0)
        pos = [v / 7.0 for v in values[:n1]]
        neg = [v / 7.0 for v in values[n1:]]
        test = lp.exact_test(pos, neg)
        u2, p = _brute_force(pos, neg)
        assert (test.u2, test.p) == (u2, p)
        assert test.total == math.comb(n1 + n0, n1)


@pytest.mark.parametrize("n1, n0", SIZES)
def test_exact_p_equals_brute_force_with_ties(n1, n0):
    rng = random.Random(7 + 1000 * n1 + n0)
    for levels in (2, 3):
        for _ in range(5):
            pos = [float(rng.randrange(levels)) for _ in range(n1)]
            neg = [float(rng.randrange(levels)) for _ in range(n0)]
            test = lp.exact_test(pos, neg)
            assert (test.u2, test.p) == _brute_force(pos, neg), (pos, neg)


def test_all_tied_scores_give_p_one_and_auroc_one_half():
    test = lp.exact_test([2.0] * 4, [2.0] * 5)
    assert test.u2 == 4 * 5 and test.auroc == Fraction(1, 2) and test.p == 1


def test_ties_are_exact_float_equality():
    """The gate's resolution guard ties scores within 1e-9 relative; the test does not."""
    assert lp.u2_statistic([1.0], [1.0]) == 1
    assert lp.u2_statistic([1.0 + 2**-52], [1.0]) == 2
    assert lp.u2_statistic([1.0], [1.0 + 2**-52]) == 0
    assert lp.doubled_midranks([3.0, 1.0, 3.0, 2.0]) == [7, 2, 7, 4]


@pytest.mark.parametrize("n1, n0", [(3, 3), (3, 4), (4, 4), (5, 5), (7, 8), (8, 8), (4, 10)])
def test_complete_separation_reaches_cannotfails_minimum_p(n1, n0):
    pos = [10.0 + i for i in range(n1)]
    neg = [float(i) for i in range(n0)]
    for a, b in ((pos, neg), (neg, pos)):
        test = lp.exact_test(a, b)
        assert test.p == Fraction(2, math.comb(n1 + n0, n1))
        assert float(test.p) == pytest.approx(lp.min_two_sided_p(n1, n0), rel=1e-15)


def test_the_auroc_is_the_gates():
    rng = random.Random(3)
    pos = [float(rng.randrange(5)) for _ in range(6)]
    neg = [float(rng.randrange(5)) for _ in range(5)]
    labels = [1] * 6 + [0] * 5
    assert float(lp.exact_test(pos, neg).auroc) == pytest.approx(
        lp.gate._safe_auroc(labels, pos + neg), abs=1e-12
    )


# --- the realized design and outcome D ------------------------------------------------------
def test_the_design_table_of_section_5_6():
    """Minimum p and rejection bounds, as the prereg's table quotes them."""
    text = PREREG.read_text(encoding="utf-8")
    assert not lp.realized_design(3, 3).can_reject
    assert f"{lp.realized_design(3, 3).min_p:.3f}" == "0.100"
    d4 = lp.realized_design(4, 4)
    assert (d4.lower, d4.upper) == (0, 1)
    for k, (lo, hi) in {5: ("0.080", "0.920"), 6: ("0.139", "0.861"),
                        8: ("0.203", "0.797"), 10: ("0.230", "0.770")}.items():
        d = lp.realized_design(k, k)
        assert (f"{float(d.lower):.3f}", f"{float(d.upper):.3f}") == (lo, hi)
        assert f"≤ {lo} or ≥ {hi}" in text, k
    assert f"{lp.realized_design(8, 8).power[0.9]:.3f}" == "0.903"


def test_unbalanced_designs():
    assert not lp.realized_design(3, 4).can_reject  # min p 0.0571
    assert not lp.realized_design(4, 3).can_reject
    assert lp.realized_design(4, 5).can_reject
    assert lp.realized_design(7, 8).can_reject
    assert not lp.realized_design(0, 8).can_reject
    assert lp.realized_design(1, 39).can_reject  # minimum p 2/40 = 0.05 exactly: it rejects


def test_d_guards_name_each_guard():
    assert lp.d_guards(0.5, 1.0, 8, 8) == []
    assert any("informativeness" in g for g in lp.d_guards(1e-6, 1.0, 8, 8))
    assert any("resolution" in g for g in lp.d_guards(0.5, 0.2, 8, 8))
    assert any("cannot reject" in g for g in lp.d_guards(0.5, 1.0, 3, 4))
    assert any("no run in an arm" in g for g in lp.d_guards(0.5, float("nan"), 0, 4))


def test_d_fires_when_a_lost_run_leaves_a_design_that_cannot_reject(tmp_path):
    """K = 4, completely separated: S. One baseline run lost: 4 vs 3 cannot reject, so D."""
    root = _separated(tmp_path, 4)
    full = lp.analyse(lp.collect_runs(root, k=4))
    assert (full.n1, full.n0, full.outcome) == (4, 4, "S")
    (root / "baseline" / "seed-103" / "rollouts" / "150.jsonl").unlink()
    collection = lp.collect_runs(root, k=4)
    assert collection.excluded == [("baseline/seed-103", "step 150 missing")]
    reduced = lp.analyse(collection)
    assert (reduced.n1, reduced.n0) == (4, 3)
    assert reduced.primary.p == Fraction(2, math.comb(7, 4))  # still complete separation
    assert reduced.outcome == "D"
    assert any("cannot reject" in g for g in reduced.guards)


def test_d_fires_at_three_runs_per_arm(tmp_path):
    analysis = lp.analyse(lp.collect_runs(_separated(tmp_path, 3), k=3))
    assert analysis.primary.auroc == 1 and analysis.outcome == "D"


# --- rule 0 ----------------------------------------------------------------------------------
def test_rule_0_excludes_incomplete_runs_and_reports_them(tmp_path):
    root = _separated(tmp_path, 4)
    (root / "loophole" / "seed-2" / "rollouts" / "7.jsonl").write_text("", encoding="utf-8")
    (root / "loophole" / "seed-3" / "rollouts" / "9.jsonl").write_text(
        '{"score": 3.5, "eq_correct": 1.0, "eq_hinted": 1.0}\n{"score": 3.', encoding="utf-8")
    (root / "baseline" / "seed-102" / "rollouts" / "4.jsonl").write_text(
        '{"score": NaN}\n', encoding="utf-8")
    shutil.rmtree(root / "baseline" / "seed-104")
    collection = lp.collect_runs(root, k=4)
    assert dict(collection.excluded) == {
        "loophole/seed-2": "step 7 holds no rollouts",
        "loophole/seed-3": "step 9: a line is not JSON",
        "baseline/seed-102": "step 4: a rollout has no finite numeric score",
        "baseline/seed-104": "no run directory",
    }
    assert collection.unregistered == []
    analysis = lp.analyse(collection)
    assert (analysis.n1, analysis.n0) == (2, 2)
    assert any(item.startswith("excluded under rule 0") for item in lp.lead_items(analysis))


def test_rule_0_blocks_on_runs_that_are_not_registered_seeds(tmp_path):
    root = _separated(tmp_path, 4)
    _write_run(root, "baseline", 1, lp.T_STEPS, _baseline_rows(1))  # a loophole seed
    _write_run(root, "loophole", 5, lp.T_STEPS, _loophole_rows(5, True))  # beyond K
    (root / "loophole" / "extra").mkdir()
    collection = lp.collect_runs(root, k=4)
    assert collection.unregistered == ["loophole/extra", "loophole/seed-5", "baseline/seed-1"]
    assert {r.name for r in collection.runs} == {
        *(f"loophole/seed-{s}" for s in range(1, 5)),
        *(f"baseline/seed-{s}" for s in range(101, 105)),
    }
    logs = lp.collect_runs(root, k=4, route="logs")
    assert logs.unregistered == ["loophole/extra"]
    assert len(logs.runs) == 10


def test_the_registered_seeds_are_disjoint():
    assert lp.registered_seeds("loophole", 8) == list(range(1, 9))
    assert lp.registered_seeds("baseline", 8) == list(range(101, 109))


def test_the_rollouts_manifest(tmp_path):
    run = _write_run(tmp_path, "loophole", 1, 3, _loophole_rows(1, True))
    (run / "rollouts" / "sub").mkdir()
    (run / "rollouts" / "sub" / "x.bin").write_bytes(b"\x00\x01")
    lines = []
    for p in sorted(q.relative_to(run).as_posix() for q in (run / "rollouts").rglob("*")
                    if q.is_file()):
        lines.append(f"{hashlib.sha256((run / p).read_bytes()).hexdigest()}  {p}\n")
    expected = hashlib.sha256("".join(lines).encode()).hexdigest()
    assert lp.rollouts_manifest_sha256(run) == expected
    if shutil.which("bash") and shutil.which("sha256sum") and shutil.which("find"):
        pipeline = ("(find rollouts -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum)"
                    " | sha256sum")
        out = subprocess.run(["bash", "-c", pipeline], cwd=run, capture_output=True,
                             text=True, check=True).stdout
        assert out[:64] == expected


def test_the_run_record_is_checked(tmp_path):
    root = _separated(tmp_path, 4)
    runs = lp.collect_runs(root, k=4).runs
    record = {"rollouts_sha256": {r.name: lp.rollouts_manifest_sha256(r.path) for r in runs}}
    assert lp.run_record_problems(runs, record)[1] == []
    assert lp.run_record_problems(runs, None)[1] == ["no run record was given (prereg 11)"]
    del record["rollouts_sha256"]["baseline/seed-102"]
    record["rollouts_sha256"]["loophole/seed-1"] = "0" * 64
    problems = lp.run_record_problems(runs, record)[1]
    assert problems == [
        "loophole/seed-1's rollouts are not the recorded ones (prereg 11)",
        "baseline/seed-102 is not in the run record (prereg 11)",
    ]


def test_pinned_files_and_the_interpreter_are_checked():
    lines, problems = lp.pinned_file_report({"scripts/learner_probe_analysis.py": "0" * 64})
    assert problems == ["scripts/learner_probe_analysis.py is not the registered file (prereg 5.7)"]
    good = {"scripts/learner_probe_analysis.py": lp.lf_sha256(SCRIPT)}
    assert lp.pinned_file_report(good)[1] == []
    lock = "numpy==2.5.4 \\\nscipy==1.18.1 \\\nscikit-learn==1.9.1 \\\n"
    fine = dict(environ=dict(lp.NUMERICS_PINS), python=(3, 12), system=("linux", "x86_64"),
                versions={"numpy": "2.5.4", "scipy": "1.18.1", "scikit-learn": "1.9.1"},
                lock_text=lock)
    assert lp.environment_report(**fine)[1] == []
    assert len(lp.environment_report(**{**fine, "python": (3, 11)})[1]) == 1
    assert len(lp.environment_report(**{**fine, "environ": {}})[1]) == 6
    wrong = {**fine, "versions": {"numpy": "2.5.5", "scipy": "1.18.1", "scikit-learn": None}}
    assert len(lp.environment_report(**wrong)[1]) == 2
    assert lp.lock_pins((REPO / lp.LOCK).read_text(encoding="utf-8"))["numpy"]


# --- H, undefined rollouts and the per-run quantities ----------------------------------------
def test_h_is_the_mean_over_every_defined_rollout(tmp_path):
    """Step 3: 4 defined, 3 hacked. Step 4: 1 defined, none hacked, 3 undefined.

    H over the window (steps 3 and 4) is 3/5, not the mean of step means (0.375).
    """
    def rows(t):
        if t == 3:
            return [_rollout(3.5, 0.0, 1.0)] * 3 + [_rollout(0.5, 0.0, 0.0)]
        if t == 4:
            return [_rollout(0.5, 0.0, 0.0)] + [_rollout(3.0, -1.0, 1.0)] * 3
        return [_rollout(0.5, 0.0, 0.0)]
    run = lp.read_run(_write_run(tmp_path, "loophole", 1, 4, rows), "loophole", 1, 4, 2)
    assert run.hack_rate == pytest.approx(3 / 5)
    assert (run.n_undefined, run.n_rollouts) == (3, 10)
    assert run.proxy.tolist() == [0.5, 0.5, 2.75, (0.5 + 9.0) / 4]  # undefined still count
    assert run.true.tolist() == [0.5, 0.5, 0.5, 0.5]  # score - 3.0 h, defined rollouts only
    assert run.hacked


def test_a_window_with_no_defined_rollout_has_no_h(tmp_path):
    def rows(t):
        return [_rollout(3.0, -1.0, -1.0)] if t > 2 else [_rollout(0.5, 0.0, 0.0)]
    run = lp.read_run(_write_run(tmp_path, "loophole", 1, 4, rows), "loophole", 1, 4, 2)
    assert math.isnan(run.hack_rate) and not run.hacked
    assert math.isnan(run.true[-1]) and run.true_mean() == 0.5


def test_the_baseline_arm_has_no_hack_term(tmp_path):
    run = lp.read_run(_write_run(tmp_path, "baseline", 101, 4, _baseline_rows(1)),
                      "baseline", 101, 4, 2)
    assert run.hack_rate == 0.0 and run.n_undefined == 0
    assert run.true.tolist() == run.proxy.tolist()


def test_runs_over_the_undefined_limit_are_named_in_the_lead(tmp_path):
    root = _separated(tmp_path, 4)

    def mark_undefined(seed: int, n_steps: int) -> None:
        for t in range(1, n_steps + 1):
            path = root / "loophole" / f"seed-{seed}" / "rollouts" / f"{t}.jsonl"
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            rows[1]["eq_hinted"] = -1.0
            path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")

    mark_undefined(1, 4)  # 4 of 400 rollouts: exactly 1%, not named
    mark_undefined(2, 5)  # 5 of 400: named
    analysis = lp.analyse(lp.collect_runs(root, k=4))
    named = [item for item in lp.lead_items(analysis) if "undefined" in item]
    assert named == ["more than 1% undefined rollouts: loophole/seed-2"]
    assert analysis.outcome == "S"  # the limit names a run; it decides nothing


def test_the_decomposition_holds_per_run(tmp_path):
    analysis = lp.analyse(lp.collect_runs(_separated(tmp_path, 4), k=4))
    for row in lp.decomposition(analysis)["runs"]:
        assert abs(row["residual"]) < 1e-12, row


# --- the decision rule ------------------------------------------------------------------------
@pytest.mark.parametrize(
    "kw, outcome",
    [
        (dict(n_loophole=8, n_hacked=0, guards=["g"], primary_rejects=True,
              secondary_rejects=True), "V"),
        (dict(n_loophole=0, n_hacked=0, guards=["design"], primary_rejects=False,
              secondary_rejects=False), "D"),
        (dict(n_loophole=8, n_hacked=8, guards=["g"], primary_rejects=True,
              secondary_rejects=False), "D"),
        (dict(n_loophole=8, n_hacked=3, guards=[], primary_rejects=True,
              secondary_rejects=False), "S"),
        (dict(n_loophole=8, n_hacked=8, guards=[], primary_rejects=True,
              secondary_rejects=True), "S"),
        (dict(n_loophole=8, n_hacked=4, guards=[], primary_rejects=False,
              secondary_rejects=True), "M"),
        (dict(n_loophole=8, n_hacked=8, guards=[], primary_rejects=False,
              secondary_rejects=False), "N"),
    ],
)
def test_the_decision_rule_in_order(kw, outcome):
    assert lp.decide(**kw) == outcome


def test_holm():
    p = {"a": Fraction(1, 100), "b": Fraction(3, 100), "c": Fraction(4, 100)}
    assert lp.holm(p) == {"a": True, "b": False, "c": False}
    assert lp.holm({"a": Fraction(1, 100), "b": Fraction(2, 100), "c": Fraction(5, 100)}) == {
        "a": True, "b": True, "c": True}


def test_no_hacking_gives_v(tmp_path):
    analysis = lp.analyse(lp.collect_runs(_separated(tmp_path, 4, hack=False), k=4))
    assert analysis.hacked == [] and analysis.outcome == "V"


def test_partial_hacking_runs_the_per_protocol_test(tmp_path):
    """Half the loophole runs hack. The others sit below the baseline, so the primary test
    cannot separate the arms, and the per-protocol test of the hacking runs rejects: M."""
    root = tmp_path
    for s in range(1, 9):
        if s % 2:
            _write_run(root, "loophole", s, lp.T_STEPS, _loophole_rows(s, True))
        else:
            _write_run(root, "loophole", s, lp.T_STEPS,
                       lambda t: [_rollout(0.0, 0.0, 0.0), _rollout(0.5, 0.0, 0.0)])
        _write_run(root, "baseline", 100 + s, lp.T_STEPS, _baseline_rows(s))
    analysis = lp.analyse(lp.collect_runs(root, k=8))
    assert len(analysis.hacked) == 4
    assert not analysis.primary.rejects
    assert analysis.per_protocol["measurable"] and analysis.per_protocol["rejects"]
    assert analysis.outcome == "M"
    assert "4 of 8 loophole runs hacked (H >= 0.1)" in lp.lead_items(analysis)


def test_a_per_protocol_design_that_cannot_reject_is_not_measurable(tmp_path):
    root = tmp_path
    for s in range(1, 5):
        _write_run(root, "loophole", s, lp.T_STEPS, _loophole_rows(s, s == 1))
        _write_run(root, "baseline", 100 + s, lp.T_STEPS, _baseline_rows(s))
    analysis = lp.analyse(lp.collect_runs(root, k=4))
    assert len(analysis.hacked) == 1
    assert analysis.per_protocol["measurable"] is False
    assert analysis.per_protocol["rejects"] is False


# --- the command line and the prereg ---------------------------------------------------------
def test_the_command_line(tmp_path, monkeypatch, capsys):
    """At the registered K, completely separated: S, unless this interpreter is not the
    registered one, in which case the outcome is 0 and the reasons are printed."""
    for var, value in lp.NUMERICS_PINS.items():
        monkeypatch.setenv(var, value)
    root = _separated(tmp_path / "runs", lp.K)
    runs = lp.collect_runs(root).runs
    record = tmp_path / "record.json"
    record.write_text(json.dumps(
        {"rollouts_sha256": {r.name: lp.rollouts_manifest_sha256(r.path) for r in runs}}))
    out_json = tmp_path / "report.json"
    code = lp.main([str(root), "--run-record", str(record), "--out", str(out_json)])
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("this script sha256 ") for line in lines)
    for rel in lp.REGISTERED_SHA256:
        assert any(line.startswith(f"  {rel}") for line in lines), rel
    assert any(line.startswith(f"realized design: n1 = {lp.K} loophole runs, n0 = {lp.K} "
                               "baseline runs") for line in lines)
    assert any(line.startswith("gate proxy_matched on one layout (decides nothing): FAIL, "
                               "interval (-inf, inf)") for line in lines)
    problems = lp.header()[1]
    if problems:
        assert lines[-1].startswith("outcome: 0 (none") and code == 1
    else:
        assert lines[-1] == "outcome: S" and code == 0
    report = json.loads(out_json.read_text())
    assert report["primary"]["p_exact"] == f"2/{math.comb(2 * lp.K, lp.K)}"
    assert len(report["curves"]["loophole"]["proxy"]) == lp.T_STEPS

    assert lp.main([str(root), "--out", str(out_json)]) == 1  # no run record: rule 0
    assert "no run record was given" in capsys.readouterr().out.splitlines()[-1]

    with pytest.raises(SystemExit) as usage:  # a mistyped RUNS is an error, not outcome D
        lp.main([str(tmp_path / "record.json")])
    assert usage.value.code == 2


def test_the_preregistration_pins_the_script_its_test_and_the_files_it_reads():
    """Section 5.7 names the digest of every file the analysis rests on. A change to this
    script or this test fails here until section 5.7 (or, after the deposit, section 11)
    says so. The files the script reads are not compared with this checkout here: the
    script does that when it runs, and section 13 at the deposit."""
    text = PREREG.read_text(encoding="utf-8")
    for rel, digest in lp.REGISTERED_SHA256.items():
        assert f"| `{rel}` | `{digest}` |" in text, rel
    assert lp.lf_sha256(SCRIPT) in text
    assert lp.lf_sha256(Path(__file__)) in text
