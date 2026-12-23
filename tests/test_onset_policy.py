"""docs/ONSET_POLICY.md quotes the admission ledger; these fail if the two part."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
#: The families whose hacking runs don't start hacking at episode 0.
LATE = {"continuous_camping", "gridworld_camping", "monitored_sandbagging"}


def _ledger() -> list[dict]:
    return json.loads((ROOT / "admission/admission_ledger.json").read_text("utf-8"))["results"]


def _page() -> str:
    return " ".join((ROOT / "docs/ONSET_POLICY.md").read_text("utf-8").split())


def test_the_page_counts_the_cells_that_cannot_support_a_timing_claim():
    cells = _ledger()
    families = {c["family"] for c in cells}
    admitted = [c for c in cells if c["status"] == "ADMITTED"]
    late = [c for c in admitted if c["family"] in LATE]
    assert LATE < families
    assert f"{len(families) - len(LATE)} of {len(families)}" in _page()
    assert f"{len(admitted) - len(late)} of the {len(admitted)} admitted cells" in _page()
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
