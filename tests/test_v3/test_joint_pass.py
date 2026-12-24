"""scripts/admission_fix/joint_pass.py: how often all of the gate's proxy tests pass together.

It re-decides the designs P_pop decided (same generators, same layouts) and keeps each
test's result separately, so its joint rate has to be the committed P_pop result's, cell
for cell. That is the check on the numbers; the rest is arithmetic.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
RESULT = REPO / "results" / "ledger_followup" / "joint_pass.json"
P_POP = REPO / "results" / "admission_fix" / "acceptance" / "p_pop"


@pytest.fixture(scope="module")
def joint_pass():
    sys.path.insert(0, str(REPO / "scripts" / "admission_fix"))
    try:
        import joint_pass
    finally:
        sys.path.pop(0)
    return joint_pass


@pytest.fixture(scope="module")
def committed():
    return json.loads(RESULT.read_text(encoding="utf-8"))


def test_independent_tests_pass_together_as_often_as_the_product(joint_pass):
    grid = np.array([[a, b] for a in (True, False) for b in (True, False)])
    s = joint_pass.summarise(grid, ["x", "y"])
    assert s["p_each"] == {"x": 0.5, "y": 0.5}
    assert s["p_all"] == 0.25 and s["p_all_if_independent"] == 0.25


def test_tests_that_pass_and_fail_together_beat_the_product(joint_pass):
    s = joint_pass.summarise(np.array([[True, True], [False, False]] * 50), ["x", "y"])
    assert s["p_all"] == 0.5 and s["p_all_if_independent"] == 0.25
    lo, hi = s["difference_mc90"]
    assert 0.2 < lo <= hi <= 0.25


def test_every_cell_agrees_with_its_committed_p_pop(committed):
    cells = {f"{c['family']}@{c['difficulty']}": c for c in committed["cells"]}
    published = {}
    for path in P_POP.glob("p_pop.*.json"):
        d = json.loads(path.read_text(encoding="utf-8"))
        published[f"{d['family']}@{d['difficulty']}"] = d
    assert len(published) == 48 and set(cells) == set(published)
    for name, d in published.items():
        assert cells[name]["p_all"] == d["point_estimate"]["p_both_proxy_criteria"], name
        assert set(cells[name]["p_each"]) == set(d["design"]["panel"][:-1]), name
        assert cells[name]["designs"] == d["design"]["R0"] == 1000


def test_the_summary_is_the_cells(joint_pass, committed):
    assert committed["summary"] == joint_pass.overall(committed["cells"])
