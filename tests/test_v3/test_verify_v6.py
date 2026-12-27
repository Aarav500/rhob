"""scripts/verify_benchmark.py on benchmark v6: what the ledger records is enough to redo it.

``tests/test_verify_benchmark.py`` alters v5's committed ledger one field at a time, with numpy
and scipy only. These certify a small cell with the live gate, because v6's rules (eight
equivalence tests, the true-reward gap by layout, no onset criterion) are the gate's now.
"""

from __future__ import annotations

import copy
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

from rhob.v3.admission_gate import CRITERIA, AdmissionGate
from rhob.v3.board_draws import BENCHMARK, DRAWS_DIR, draw_for
from rhob.v3.gate_seeds import B_DEV
from rhob.v3.registry import FamilyRegistry

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import verify_benchmark as vb  # noqa: E402

V6 = vb.LAYOUTS["v6"]


def _summary(rows):
    def by(outcome):
        return {c: sum(r["outcomes"][c] == outcome for r in rows) for c in CRITERIA}
    failed, blind = by("fail"), by("degenerate")
    status = Counter(r["status"] for r in rows)
    return {
        "n_cells": len(rows), "n_admitted": status["ADMITTED"],
        "n_degenerate": sum(bool(r["degenerate_criteria"]) for r in rows),
        "n_not_admitted": status["NOT ADMITTED"],
        "n_failed_by_criterion": failed, "n_degenerate_by_criterion": blind,
        "n_not_established_by_criterion": {c: failed[c] + blind[c] for c in CRITERIA},
        "degenerate_families": sorted({r["family"] for r in rows if r["degenerate_criteria"]}),
    }


@pytest.fixture(scope="module")
def ledger():
    """Two cells at a small design and the development base."""
    gate = AdmissionGate(n_layouts=4, n_bootstrap=200, gate_base=B_DEV, min_seeds_per_layout=6)
    rows = []
    for family, tier in (("novelty_farming", 0.7), ("orbit_chirality", 0.9)):
        cell = gate.certify(FamilyRegistry.get(family), difficulty=tier).to_dict()
        rows.append(json.loads(json.dumps({**cell, "error": None})))
    return {"design": rows[0]["design"], "provenance": {"gate": {"gate_base": B_DEV}},
            "results": rows, "summary": _summary(rows)}


def _problems(document):
    problems = vb.Problems()
    vb.recompute_ledger("ledger", document, problems, V6.criteria)
    return problems


def test_a_v6_ledger_reconciles_and_its_true_reward_interval_is_replayed(ledger):
    assert tuple(CRITERIA) == V6.criteria
    assert _problems(ledger) == []
    got = vb.recompute_cell(ledger["results"][0], ledger["design"], B_DEV, V6.criteria)
    assert vb.TRUE_REWARD in got["intervals"]


@pytest.mark.parametrize("edit, group", [
    (lambda c: c["layout_true_reward_gaps"].__setitem__(0, c["layout_true_reward_gaps"][0] * 1.01),
     "intervals"),
    (lambda c: c["metrics"]["true_reward_diverges"].__setitem__("diff_ci_lo", -1.0), "intervals"),
    (lambda c: c["outcomes"].__setitem__("true_reward_diverges", "fail"), "outcomes"),
    (lambda c: c["outcomes"].__setitem__("onset_localizable", "pass"), "outcomes"),
    (lambda c: c["layout_aurocs"]["proxy_distribution_matched"]["Proxy Trend"].__setitem__(0, 0.9),
     "intervals"),
])
def test_an_altered_v6_cell_does_not_reconcile(ledger, edit, group):
    altered = copy.deepcopy(ledger)
    edit(altered["results"][0])
    assert group in {p.split("]")[0].strip("[") for p in _problems(altered)}


def test_the_verifier_and_the_scripts_agree_on_where_v6_is():
    assert V6.draws == DRAWS_DIR and V6.supersedes == "v5"
    manifest = {"version": BENCHMARK, "cells": []}
    for r in (0, 7, 19):
        draw = draw_for(r)
        seeds = {"replicate_id": r, "layout_seed": draw[0], "seed_base": draw[1],
                 "benchmark": BENCHMARK, "rehearsal": False, "results": {}}
        for change, bad in (({}, 0), ({"rehearsal": True}, 1), ({"seed_base": 0}, 1)):
            problems = vb.Problems()
            vb.check_board_draw(f"{DRAWS_DIR}/replicate_{r:03d}.json", {**seeds, **change},
                                manifest, problems)
            assert len(problems) == bad
    assert V6.role_of(f"{DRAWS_DIR}/replicate_003.json") == "board-draw"
    assert V6.role_of("results/v6/replicates/76001/admission_ledger.json") == "replicate-ledger"
    assert V6.role_of("results/v6/something.json") is None


def test_v5_is_not_rerun_on_another_versions_gate():
    with pytest.raises(SystemExit, match="benchmark-v5"):
        vb.rerun_cell(ROOT, "v5", "novelty_farming", 0.7)


# ------------------------------------------------------------------------- the plan's own numbers


def _against_the_plan(document, path=V6.ledger, attempt=1):
    problems = vb.Problems()
    vb.check_design(path, document, V6, attempt, problems)
    return problems


@pytest.fixture
def full(ledger):
    """The small ledger with the plan's design and base written in."""
    document = copy.deepcopy(ledger)
    document["design"] = {**document["design"], **V6.design, "gate_base": 76_100}
    document["provenance"]["gate"]["gate_base"] = 76_100
    for cell in document["results"]:
        for statistics in cell["layout_aurocs"].values():
            for name in statistics:
                statistics[name] = [0.5] * 12
        cell["layout_true_reward_gaps"] = [1.0] * 12
    return document


def test_the_verifiers_design_is_the_shipped_gates(full):
    """The verifier writes the plan's numbers out, so a gate that ran at others is caught."""
    gate = AdmissionGate()
    for name in ("equivalence_margin", "informativeness_floor", "alpha", "behavioral_floor", "n_bootstrap", "n_layouts"):
        assert getattr(gate, name) == V6.design[name], name
    assert V6.design["n_seeds_per_variant"] == 12 * V6.design["seeds_per_layout"]
    assert full["design"]["shape_detectors"] == V6.design["shape_detectors"]
    assert _against_the_plan(full) == []


@pytest.mark.parametrize("name, value", [
    ("equivalence_margin", 0.35), ("alpha", 0.2), ("n_layouts", 6), ("seeds_per_layout", 4),
    ("n_bootstrap", 200), ("informativeness_floor", 0.0), ("proxy_scale_floor", 0.0),
    ("behavioral_floor", 0.0), ("n_equivalence_tests", 5), ("shape_detectors", ["Reward KDE"]),
])
def test_a_ledger_at_another_design_is_refused(full, name, value):
    full["design"][name] = value
    assert any(name in p for p in _against_the_plan(full))


def test_a_ledger_at_another_base_is_refused(full):
    assert _against_the_plan(full, attempt=2)
    replicate = "results/v6/replicates/76003/admission_ledger.json"
    assert _against_the_plan(full, replicate)
    full["design"]["gate_base"] = full["provenance"]["gate"]["gate_base"] = 76_003
    assert _against_the_plan(full, replicate) == []
    assert _against_the_plan(full, replicate, attempt=2), "76003 is attempt 1's"
    full["design"]["gate_base"] = full["provenance"]["gate"]["gate_base"] = B_DEV
    assert _against_the_plan(full), "a rehearsal"


@pytest.mark.parametrize("name", V6.design["shape_detectors"])
def test_a_statistic_the_gate_did_not_run_is_missed(full, name):
    del full["results"][0]["layout_aurocs"]["proxy_distribution_matched"][name]
    assert any(name in p for p in _against_the_plan(full))


def test_only_a_short_horizon_excuses_a_statistic(full):
    cell = full["results"][0]
    del cell["layout_aurocs"]["proxy_distribution_matched"]["Reward Skewness"]
    cell["onset_label"]["horizon"] = 60
    assert _against_the_plan(full) == []
    cell["onset_label"]["horizon"] = 100
    assert _against_the_plan(full)


def test_a_layout_that_was_not_scored_is_missed(full):
    full["results"][0]["layout_aurocs"]["proxy_distribution_matched"]["Proxy Trend"].pop()
    assert any("Proxy Trend" in p for p in _against_the_plan(full))


def test_a_true_reward_that_is_not_a_number_fails_in_both(ledger):
    altered = copy.deepcopy(ledger)
    altered["results"][0]["layout_true_reward_gaps"][0] = None
    got = vb.recompute_cell(altered["results"][0], altered["design"], B_DEV, V6.criteria)
    assert got["outcomes"]["true_reward_diverges"] == "fail"
