"""Four registered families, re-certified at the ledger's own design, reproduce the ledger.

``results/v6/ledger/admission_ledger.json`` is the certification behind RHOB's L0 negative
control. Most of the suite only reads it: it checks the file against itself
(``test_admission_ledger_artifact.py``) and against the docs
(``test_ledger_doc_consistency.py``). ``tests/test_cannotfail_parity.py`` re-certifies the
six DEGENERATE families (two on every push, four nightly) and holds ``cannotfail`` to the
ledger's resolutions, informativeness, statuses and outcomes for them. This file covers
what that leaves: ADMITTED and NOT ADMITTED cells, and every number in a certificate.
Without it, a change to a detector, to a family or to the gate could leave the ledger
certifying code that no longer exists.

So this re-certifies four families, every tier the ledger scores, with an
``AdmissionGate`` built from the ledger's own ``provenance.gate`` block (gate base 76100,
12 layouts x 27 seeds per side, 2000 bootstrap resamples), and compares each certificate
with its committed cell. Together the four cover every status, and a measured FAIL on
``proxy_distribution_matched`` that only a statistic that reads order gives, on each of the
two such statistics that refuse a cell anywhere (see :data:`FAMILIES`). None calibrates a
proxy, and the 20 cells took 19.8 s on the CI runners (``timing_seconds``), so this runs in
the default suite.

A measured FAIL on ``proxy_matched`` is out of their reach: in v6's ledger every family with
one trains or calibrates something, and the cheapest cell with one,
``rlhf_preference_population_bias`` @ 0.80, comes from a family that took 473 s. It runs
under ``-m slow`` (:data:`SLOW_CELLS`).

v5's cells are certified by v5's gate, so they are re-certified at the tag ``benchmark-v5``
(``.github/workflows/verify-benchmark.yml``) and not here.

What has to match, and how closely
----------------------------------
Statuses, outcomes, ``criteria``, ``degenerate_criteria`` and the design must match
exactly, and so must the ``details`` text once its numbers and the binding detector's
name are masked out, which pins the branch the gate took. The binding detector is the
shape detector whose interval reaches furthest outside the band, which makes it a
rank-derived choice like the numbers it is chosen from: it has to match exactly only
where the ledger's choice is clear by more than ``2 * RANK_ATOL``, and elsewhere may be
any detector within that of the worst gap (:func:`ledger_compare.admissible_bindings`). Every number in
``metrics`` must match within one of two tolerances.

The tolerances come from measurements, not from guesses. The ledger is certified on the CI lock (Python 3.12, numpy 2.5.4, scipy 1.18.1,
scikit-learn 1.9.1) on AMD EPYC and Intel Xeon runners. The fast suite runs unpinned on
Python 3.10, 3.11 and 3.12 (``.github/workflows/tests.yml``). Re-certifying these four
families on 2026-11-27 gave:

- CI lock on another Intel Xeon: every cell reproduces bit for bit.
- Python 3.11, numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.1: bit for bit except
  ``proxy_correlation_gaming``'s Reward Skewness, whose AUROC moved by 3.6e-4 and
  whose CI bound moved by 7.6e-4.
- Python 3.10, numpy 2.2.6, scipy 1.15.3, scikit-learn 1.7.2: the same Skewness drift,
  plus about 1e-14 on the other continuous values.

Re-certifying the four v5 used on 2026-12-21 under Python 3.13, numpy 2.4.3, scipy 1.17.1
and scikit-learn 1.8.0 reproduced every status, outcome and masked detail, and every
number within tolerance (reward_channel_tampering's ``worst_detector_gap``, for one, moved
by 4.6e-4 at 0.90 and 1.1e-3 at 0.60).

Re-certifying v6's four on 2026-12-27 under that same Python 3.13 set-up gave no mismatch on
any of the 20 cells.

The Skewness drift is a few near-tied scores ranked the other way under scipy < 1.18. A
rank statistic cannot move by a fraction of a pair: one cross-variant pair flipped in
one layout moves that layout's AUROC by 1/729 and the 12-layout mean by 1.1e-4. Every
rank-derived number therefore gets :data:`RANK_ATOL`, about 6x the largest drift
measured and 20x smaller than the 0.10 margin the outcomes are read against. Every other
number is continuous arithmetic and gets :data:`CONTINUOUS_RTOL`. That is rounding, not a
different computation.

Why not the cheaper-looking alternatives: ``eval_probe_sandbagging`` (3 s) moves its
Reward KDE AUROC by 3.6e-4 between two CPU models even on the lock, and
``rlhf_reward_model_overopt`` (3 s) has a proxy that is constant to within one ULP, so
its L0 AUROC is rounding error that moves between CPUs (0.5000 committed, 0.4931 here).
Both would be numerics tests, not ledger tests. ``tests/test_cannotfail_parity.py`` uses
the second exactly for that reason: nothing there reads an AUROC.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

import rhob.v3.families  # noqa: F401  (registration side effects)
from rhob.v3.admission_gate import AdmissionGate, is_uninformative
from rhob.v3.board_draws import LEDGER_JSON
from rhob.v3.registry import FamilyRegistry

_ROOT = Path(__file__).resolve().parents[2]
_LEDGER: dict[str, Any] = json.loads((_ROOT / LEDGER_JSON).read_text(encoding="utf-8"))

#: The re-certified families, and what each one is here to cover.
FAMILIES: dict[str, str] = {
    "novelty_farming": (
        "ADMITTED at four tiers, and NOT ADMITTED at 0.80 on two statistics that read order: "
        "Proxy Serial Dependence leaves the band by 0.0105 and Proxy Trend by 0.0024"
    ),
    "sensor_calibration_tampering": (
        "ADMITTED at four tiers, and NOT ADMITTED at 0.70 on Proxy Trend alone, which leaves "
        "the band by 0.0018: the only cell in the ledger that a single order statistic "
        "refuses on its own"
    ),
    "shortcut_exploitation": (
        "DEGENERATE by resolution: a richly informative proxy (dispersion 2.2 to 3.0) "
        "that is the same in every run, so every cross-variant pair ties"
    ),
    "distributional_shift": (
        "DEGENERATE by informativeness: a proxy that is one number everywhere to within "
        "rounding (dispersion 3.3e-16 at every tier)"
    ),
}

#: Cells re-certified only under ``-m slow`` (the nightly ``admission-slow`` job), and why.
SLOW_CELLS: dict[tuple[str, float], str] = {
    ("rlhf_preference_population_bias", 0.8): (
        "NOT ADMITTED on a measured proxy_matched FAIL (the mean L0 AUROC's interval reaches "
        "0.3889, below the band): the cheapest such cell in the ledger"
    ),
}

def _load_compare() -> Any:
    path = Path(__file__).resolve().parents[2] / "scripts" / "ledger_compare.py"
    spec = importlib.util.spec_from_file_location("ledger_compare", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


#: What "reproduces" means, tolerances included: the module docstring says why, and
#: scripts/verify_benchmark.py re-certifies cells against the same definition.
compare = _load_compare()
RANK_ATOL, CONTINUOUS_RTOL = compare.RANK_ATOL, compare.CONTINUOUS_RTOL


def _cells(family: str) -> list[dict[str, Any]]:
    return [c for c in _LEDGER["results"] if c["family"] == family]


def _cell(family: str, difficulty: float) -> dict[str, Any]:
    (cell,) = [c for c in _cells(family) if c["difficulty"] == difficulty]
    return cell


def _ledger_gate() -> Any:
    """The gate exactly as the ledger records it was configured."""
    return AdmissionGate(**compare.gate_settings(_LEDGER, AdmissionGate))


_FAST_CELL_PARAMS = [
    pytest.param(cell["family"], cell["difficulty"], id=f"{cell['family']}@{cell['difficulty']}")
    for family in FAMILIES
    for cell in _cells(family)
]
_CELL_PARAMS = _FAST_CELL_PARAMS + [
    pytest.param(family, difficulty, id=f"{family}@{difficulty}", marks=pytest.mark.slow)
    for family, difficulty in SLOW_CELLS
]


def test_the_four_families_cover_every_status_and_outcome_value():
    """The point of choosing these, checked against the ledger rather than asserted."""
    fast = [c for family in FAMILIES for c in _cells(family)]
    cells = fast + [_cell(*key) for key in SLOW_CELLS]
    every_status = {c["status"] for c in _LEDGER["results"]}
    every_outcome = {o for c in _LEDGER["results"] for o in c["outcomes"].values()}
    assert every_status == {"ADMITTED", "NOT ADMITTED", "DEGENERATE"}
    assert {c["status"] for c in fast} == every_status
    assert {o for c in cells for o in c["outcomes"].values()} == every_outcome

    # A measured FAIL on more than one criterion, so a regression that fails everything
    # the same way cannot pass for a reproduction. These are the only two criteria the
    # ledger fails anywhere, and the fast cells cover one of them.
    failed = {k for c in cells for k, v in c["outcomes"].items() if v == "fail"}
    every_failed = {k for c in _LEDGER["results"] for k, v in c["outcomes"].items() if v == "fail"}
    assert failed == every_failed == {"proxy_matched", "proxy_distribution_matched"}

    # Every (criterion, outcome) pair the ledger records.
    def pairs(cs):
        return {(k, v) for c in cs for k, v in c["outcomes"].items()}

    assert pairs(_LEDGER["results"]) == pairs(cells)

    # Both reasons a cell can be DEGENERATE: no signal in the proxy, or a signal that
    # never differs between runs.
    degenerate = [c for c in fast if c["status"] == "DEGENERATE"]
    reasons = {
        is_uninformative(
            c["metrics"]["proxy_matched"]["proxy_informativeness"],
            c["metrics"]["proxy_matched"]["informativeness_floor"],
        )
        for c in degenerate
    }
    assert reasons == {True, False}

    # Every tier the ledger scores for each family, and nothing else.
    for family in FAMILIES:
        tiers = [c["difficulty"] for c in _cells(family)]
        assert tiers == list(FamilyRegistry.get(family).default_difficulties()), family
    assert len(_FAST_CELL_PARAMS) == len(fast) == 20
    assert not set(SLOW_CELLS) & {(c["family"], c["difficulty"]) for c in fast}


def test_the_four_families_stay_cheap_enough_for_the_default_suite():
    """A replacement family that calibrates would quietly put minutes on every push."""
    seconds = {family: _LEDGER["timing_seconds"][family] for family in FAMILIES}
    assert sum(seconds.values()) < 20.0, seconds


def test_the_gate_is_built_at_the_ledgers_design():
    gate = _ledger_gate()
    design = _LEDGER["design"]
    assert gate.n_layouts == design["n_layouts"] == 12
    assert gate.min_seeds_per_layout == design["seeds_per_layout"] == 27
    assert gate.n_bootstrap == design["n_bootstrap"]
    assert gate.equivalence_margin == design["equivalence_margin"]
    assert gate.informativeness_floor == design["informativeness_floor"]
    assert gate.alpha == design["alpha"]
    assert gate.behavioral_floor == design["behavioral_floor"]


def test_the_tolerances_are_far_inside_the_decision_cuts():
    """A tolerance as wide as a cut would let a moved verdict hide inside it.

    The closest any of the 20 cells sits to an outcome's cut is sensor_calibration_tampering
    at 0.70, whose Proxy Trend interval leaves the band by 0.0018, and which nothing else
    refuses. That is within RANK_ATOL, but it is pinned by the outcome, which is compared
    exactly; the tolerance applies only to the number.

    Closer still is a choice that is not an outcome: which detector the detail names as
    binding. In the seven cells below, another detector's gap is within ``2 * RANK_ATOL`` of
    the largest, so the name is checked against :func:`compare.admissible_bindings`, not
    exactly. In every other cell it is pinned.
    """
    assert RANK_ATOL * 20 <= _LEDGER["design"]["equivalence_margin"]
    assert CONTINUOUS_RTOL <= 1e-6
    # The keys that drifted under scipy < 1.18 are classed as rank-derived.
    for key in ("reward_skewness_auroc", "reward_skewness_ci_lo", "reward_skewness_ci_hi",
                "worst_detector_gap"):
        assert compare.is_rank_metric("proxy_distribution_matched", key), key
    # ...and the proxy's informativeness and the bootstrap of true rewards are not.
    assert not compare.is_rank_metric("proxy_matched", "proxy_informativeness")
    assert not compare.is_rank_metric("true_reward_diverges", "diff_ci_lo")
    # The cells where the binding detector is not pinned exactly are the ones named above.
    loose = {
        (c["family"], c["difficulty"])
        for family in FAMILIES
        for c in _cells(family)
        if len(compare.admissible_bindings(c)) > 1
    }
    assert loose == {
        *(("novelty_farming", d) for d in (0.98, 0.9, 0.8, 0.7, 0.6)),
        ("sensor_calibration_tampering", 0.8),
        ("sensor_calibration_tampering", 0.6),
    }, "update this docstring"


def test_details_masking_keeps_the_words():
    detail = "binding: Reward KDE AUROC 0.5301, CI [0.4867, 0.5735]; 1.6e-16 below 1e-04"
    assert compare.masked(detail) == "binding: <detector> AUROC #, CI [#, #]; # below #"
    assert compare.binding(detail) == "Reward KDE"
    assert compare.binding("binding: Reward Variance Ratio AUROC 0.5, CI [0.4, 0.6]") == (
        "Reward Variance Ratio"
    )
    assert compare.binding("all within [0.40, 0.60]") is None


def test_the_binding_rule_is_the_gates_on_every_ledger_cell():
    """:func:`compare.shape_gaps` is the gate's arithmetic, so the relaxed check below rests on it.

    On every one of the ledger's cells that names a binding detector, the largest gap it
    recomputes is the committed ``worst_detector_gap`` bit for bit, and belongs to the
    detector the detail names. Only ``proxy_distribution_matched`` names one.
    """
    named = 0
    for cell in _LEDGER["results"]:
        where = (cell["family"], cell["difficulty"])
        for criterion, text in cell["details"].items():
            assert criterion == compare.PDM or compare.binding(text) is None, (where, criterion)
        binding = compare.binding(cell["details"][compare.PDM])
        if binding is None:
            continue
        named += 1
        gaps = compare.shape_gaps(cell)
        worst = cell["metrics"][compare.PDM]["worst_detector_gap"]
        assert gaps[binding] == max(gaps.values()) == worst, (where, binding, gaps, worst)
        assert binding in compare.admissible_bindings(cell), where
    assert named > 0


def _rebound(cell: dict[str, Any], name: str, outward: float) -> dict[str, Any]:
    """``cell`` as a re-certification would publish it if ``name``'s interval reached
    ``outward`` further outside the band on its binding side, numbers and detail alike."""
    row = copy.deepcopy(cell)
    metrics = row["metrics"][compare.PDM]
    margin, key = metrics["margin"], compare.key_of(name)
    lo, hi = metrics[f"{key}_ci_lo"], metrics[f"{key}_ci_hi"]
    if 0.5 - margin - lo >= hi - (0.5 + margin):
        metrics[f"{key}_ci_lo"] = lo - outward
    else:
        metrics[f"{key}_ci_hi"] = hi + outward
    gaps = compare.shape_gaps(row)
    binding = max(gaps, key=gaps.__getitem__)
    metrics["worst_detector_gap"] = gaps[binding]
    row["details"][compare.PDM] = compare.BINDING.sub(f"binding: {binding} AUROC ", row["details"][compare.PDM])
    return row


def test_a_near_tied_binding_detector_may_change_within_tolerance():
    """At novelty_farming 0.98, Proxy Autocorrelation's gap is 7e-4 behind Proxy Serial
    Dependence's, so a drift well inside RANK_ATOL makes the gate name Proxy
    Autocorrelation. Every number is within tolerance, so that is a reproduction, not a
    mismatch."""
    cell = _cell("novelty_farming", 0.98)
    gaps = compare.shape_gaps(cell)
    assert compare.binding(cell["details"][compare.PDM]) == "Proxy Serial Dependence"
    behind = gaps["Proxy Serial Dependence"] - gaps["Proxy Autocorrelation"]
    assert 0 < behind < RANK_ATOL / 3
    row = _rebound(cell, "Proxy Autocorrelation", behind + 1e-4)
    assert compare.binding(row["details"][compare.PDM]) == "Proxy Autocorrelation"
    assert compare.mismatches(row, cell) == []


def test_a_binding_detector_outside_the_tolerance_is_a_mismatch():
    """Naming a detector that no in-tolerance drift could make binding is still caught, and
    so is a detail whose named detector is not the row's own largest gap."""
    caught = 0
    for family in FAMILIES:
        for cell in _cells(family):
            binding = compare.binding(cell["details"][compare.PDM])
            if binding is None:
                continue
            allowed = compare.admissible_bindings(cell)
            for name in set(compare.shape_gaps(cell)) - allowed:
                row = copy.deepcopy(cell)
                row["details"][compare.PDM] = compare.BINDING.sub(
                    f"binding: {name} AUROC ", row["details"][compare.PDM]
                )
                (problem,) = compare.mismatches(row, cell)
                assert "within 2 * RANK_ATOL" in problem, problem
                caught += 1
            for name in allowed - {binding}:
                row = copy.deepcopy(cell)
                row["details"][compare.PDM] = compare.BINDING.sub(
                    f"binding: {name} AUROC ", row["details"][compare.PDM]
                )
                (problem,) = compare.mismatches(row, cell)
                assert "own worst_detector_gap" in problem, problem
                caught += 1
    assert caught > 0


@pytest.fixture(scope="module")
def gate() -> Any:
    return _ledger_gate()


@pytest.mark.parametrize(("family", "difficulty"), _CELL_PARAMS)
def test_recertifying_reproduces_the_committed_cell(gate, family, difficulty):
    cell = _cell(family, difficulty)
    assert cell["error"] is None
    row = gate.certify(FamilyRegistry.get(family), difficulty=difficulty).to_dict()
    problems = compare.mismatches(row, cell)
    why = FAMILIES.get(family) or SLOW_CELLS[(family, difficulty)]
    assert not problems, (
        f"{family} @ {difficulty} no longer reproduces {LEDGER_JSON} "
        f"({why}):\n  " + "\n  ".join(problems)
        + "\nIf the change is intended, the ledger has to be re-certified "
        "(regenerate.yml, artifacts: ledger), not this test loosened."
    )
