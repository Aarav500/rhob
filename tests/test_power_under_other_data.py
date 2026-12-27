"""docs/POWER_CHECK.md quotes a simulation of ``cannotfail power``; these fail if the two part."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

from rhob.v3 import admission_gate as gate

REPO = Path(__file__).resolve().parents[1]
RESULT = json.loads((REPO / "results/power_under_other_data/power.json").read_text(encoding="utf-8"))
ROWS = {(r["test"], r["data"], r["per_side"], r["true_auroc"]): r for r in RESULT["rows"]}
PAGE = (REPO / "docs/POWER_CHECK.md").read_text(encoding="utf-8")
TABLES = {"difference": [(50, 0.5), (50, 0.6), (50, 0.7)], "equivalence": [(4, 0.5), (10, 0.5), (24, 0.5), (24, 0.6)]}
UNTIED = ("independent normal", "heavy tails", "a few stand out", "three times the spread")


@pytest.fixture(scope="module")
def script():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        import power_under_other_data
    finally:
        sys.path.pop(0)
    return power_under_other_data


@pytest.mark.parametrize("test", TABLES)
def test_every_row_on_the_page_is_the_recorded_one(test):
    kinds = list(dict.fromkeys(k for t, k, _, _ in ROWS if t == test))
    for kind in kinds:
        cells = " | ".join(f"{ROWS[(test, kind, *c)]['simulated']:.3f}" for c in TABLES[test])
        assert f"| {kind} | {cells} |" in PAGE, (kind, cells)
    said = " | ".join(f"{ROWS[(test, kinds[0], *c)]['tool_says']:.3f}" for c in TABLES[test])
    assert f"| **what the tool says** | {said} |" in PAGE


def test_the_sentences_hold_over_every_row():
    off = [abs(r["simulated"] - r["tool_says"]) for r in ROWS.values() if r["data"] in UNTIED]
    assert max(off) < 0.055
    edge = [r["simulated"] for r in ROWS.values() if r["test"] == "equivalence" and r["true_auroc"] == 0.6]
    assert round(max(edge), 3) == 0.053
    clustered = [ROWS["difference", "clustered items", n, 0.5]["simulated"] for n in (10, 20, 50, 200)]
    assert all(round(100 * c) == 18 for c in clustered)


def test_the_script_still_gives_the_recorded_numbers(script):
    for job in [("equivalence", "independent normal", 4, 0.5), ("difference", "nine in ten tied", 50, 0.6)]:
        got, was = script.simulate(job), ROWS[job]
        assert got["tool_says"] == was["tool_says"]
        assert got["simulated"] == pytest.approx(was["simulated"], abs=0.002)


def test_the_gate_can_certify_a_match_at_four_a_side():
    """Twelve AUROCs, each a whole number of sixteenths, as 4 against 4 gives. The expected half-width
    is 0.117. These happen to agree better than that, and the gate passes them."""
    aurocs = [k / 16 for k in (6, 7, 10, 6, 8, 9, 15, 9, 8, 6, 6, 6)]
    outcome, detail, metrics = gate._check_proxy_matched(
        aurocs, [1.0] * 12, 1.0, gate.EQUIVALENCE_MARGIN, 1e-4, gate.TOST_ALPHA, 2000, np.random.default_rng(0)
    )
    assert outcome is gate.CriterionOutcome.PASS, detail
    assert metrics["ci_hi"] - metrics["ci_lo"] < 2 * gate.EQUIVALENCE_MARGIN


@pytest.mark.parametrize("page", ["docs/BENCHMARK_CARD.md", "docs/TUTORIAL_ENVIRONMENT.md", "REPRODUCIBILITY.md",
                                  "tools/cannotfail/README.md", "tools/cannotfail/src/cannotfail/cli.py"])
def test_no_page_says_that_design_could_never_pass(page):
    text = " ".join((REPO / page).read_text(encoding="utf-8").replace("*", "").split())
    assert "observed mean" not in text
