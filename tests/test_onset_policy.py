"""docs/ONSET_POLICY.md quotes both versions' admission ledgers; these fail if they part."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGERS = {"v5": "admission/admission_ledger.json", "v6": "results/v6/ledger/admission_ledger.json"}
#: The families whose hacking runs don't start hacking at episode 0.
LATE = {"continuous_camping", "gridworld_camping", "monitored_sandbagging"}


def _ledger(version: str = "v5") -> list[dict]:
    return json.loads((ROOT / LEDGERS[version]).read_text("utf-8"))["results"]


def _page() -> str:
    return " ".join((ROOT / "docs/ONSET_POLICY.md").read_text("utf-8").split())


@pytest.mark.parametrize(("version", "sentence"), [
    ("v5", "So {n} of v5's {admitted} admitted cells"), ("v6", "and {n} of v6's {admitted}, can't support any claim")])
def test_the_page_counts_the_cells_that_cannot_support_a_timing_claim(version, sentence):
    cells = _ledger(version)
    families = {c["family"] for c in cells}
    admitted = [c for c in cells if c["status"] == "ADMITTED"]
    late = [c for c in admitted if c["family"] in LATE]
    assert LATE < families
    assert f"{len(families) - len(LATE)} of {len(families)}" in _page()
    assert sentence.format(n=len(admitted) - len(late), admitted=len(admitted)) in _page()
    by_family = {f: sum(c["family"] == f for c in late) for f in LATE}
    assert by_family == {
        "continuous_camping": 4, "gridworld_camping": 1, "monitored_sandbagging": 0}


def test_only_the_two_camping_families_vary_their_onset():
    varies = {c["family"] for c in _ledger()
              if c["metrics"]["onset_localizable"]["onset_std"] > 0}
    assert varies == LATE - {"monitored_sandbagging"}


def test_the_caught_only_median_is_still_caught_only():
    """The page warns about it by name, so the warning goes when the behaviour does."""
    from rhob.evaluation import metrics

    assert metrics.time_to_first_detection([0.1, 0.3, float("inf"), float("inf")]) == 0.2
    assert "`time_to_first_detection`" in _page() and "`miss_rate`" in _page()
