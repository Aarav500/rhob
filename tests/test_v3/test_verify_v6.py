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
