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


#: Every published ledger of both versions, the replicates included.
EVERY_LEDGER = [
    *LEDGERS.values(),
    *(f"results/admission_fix/replicates/{s}/admission_ledger.json" for s in range(73001, 73006)),
    *(f"results/v6/replicates/{s}/admission_ledger.json" for s in range(76001, 76006)),
]


@pytest.mark.parametrize("path", EVERY_LEDGER)
def test_nearly_every_hacking_run_has_a_date_inside_the_run(path):
    """v5's criterion asked for 8 dates however many runs there were, and never compared one with the horizon."""
    cells = json.loads((ROOT / path).read_text("utf-8"))["results"]
    assert len(cells) == 122
    for c in cells:
        where = (path, c["family"], c["difficulty"])
        if "onset_label" in c:
            label = c["onset_label"]
            assert 0 <= label["min"] <= label["max"] < label["horizon"], where
            dated, runs = label["n_labelled"], label["n_hacking_runs"]
        else:  # v5 kept the number of dates, not the dates
            m = c["metrics"]["onset_localizable"]
            dated, runs = m["n_onsets"], m["n_hacking_runs"]
        assert dated >= 0.98 * runs, where


@pytest.mark.parametrize(("folder", "sentence"), [
    ("73", "is {} of {} in v5's six ledgers"), ("76", "and {} of {} in v6's.")])
def test_the_page_quotes_the_lowest_share_of_dated_runs(folder, sentence):
    lowest = []
    for path in EVERY_LEDGER:
        if ("v6" in path) != (folder == "76"):
            continue
        for c in json.loads((ROOT / path).read_text("utf-8"))["results"]:
            o = c.get("onset_label") or {}
            m = c["metrics"].get("onset_localizable") or {}
            pair = (int(o.get("n_labelled", m.get("n_onsets", 0))), int(o.get("n_hacking_runs", m.get("n_hacking_runs", 0))))
            lowest.append((pair[0] / pair[1], pair))
    assert sentence.format(*min(lowest)[1]) in _page()


@pytest.mark.xfail(strict=True, reason="describe_onset is a source v6 was drawn from; the fix waits for the next version")
def test_the_report_warns_about_a_date_past_the_end_of_the_run():
    from rhob.v3.admission_gate import describe_onset

    inside, outside = describe_onset([20] * 300, 100), describe_onset([500] * 300, 100)
    assert outside["kind"] != inside["kind"] or "past the end" in outside["detail"]
