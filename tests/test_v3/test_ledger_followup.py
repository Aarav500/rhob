"""docs/LEDGER_FOLLOWUP.md is written by scripts/ledger_followup.py from committed files.

These tests check the arithmetic on small inputs, the committed extract of the old ledger
against git history where that is there, and that the page is what the script writes today.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def followup():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        import ledger_followup
    finally:
        sys.path.pop(0)
    return ledger_followup


def test_the_page_is_what_the_script_writes(followup):
    page = (REPO / "docs" / "LEDGER_FOLLOWUP.md").read_text(encoding="utf-8")
    assert page == followup.render(), "run: python scripts/ledger_followup.py"


def test_the_old_verdicts_are_the_committed_ledgers(followup):
    old = followup.load_old()
    show = subprocess.run(["git", "show", f"{old['commit']}:admission/admission_ledger.json"],
                          cwd=REPO, capture_output=True)
    if show.returncode != 0:
        pytest.skip("the old commit isn't in this checkout (a shallow clone or an archive)")
    assert hashlib.sha256(show.stdout).hexdigest() == old["sha256"]
    cells = [{k: c[k] for k in ("family", "difficulty", "status")} for c in json.loads(show.stdout)["results"]]
    assert cells == old["cells"]


def test_every_cell_of_either_ledger_is_in_the_table_once(followup):
    rows = followup.verdict_rows()
    names = [r["cell"] for r in rows]
    assert len(names) == len(set(names)) == 123
    assert sum(r["new"] is None for r in rows) == 1
    assert all(r["old"] for r in rows)


def test_a_verdict_never_appears_without_its_pass_probability(followup):
    for r in followup.verdict_rows():
        assert (r["new"] is None) == (r["replicates"] is None), r
        assert (r["new"] in ("ADMITTED", "NOT ADMITTED")) == (r["p_draw"] is not None), r


def test_a_known_leak_that_was_admitted_is_labelled(followup):
    labelled = {r["cell"] for r in followup.verdict_rows() if r["new"] and "known within-margin leak" in followup.verdict_text(r)}
    assert labelled == {r["cell"] for r in followup.verdict_rows() if r["class"] == "D" and r["new"] == "ADMITTED"}
    assert len(labelled) == 2


def test_shared_cells_drops_a_cell_one_detector_cannot_score(followup):
    def cell(d, auroc):
        return {"family": "f", "difficulty": d, "auroc": auroc}

    draws = [{"results": {"a": {"cells_detail": [cell(0.9, 0.5), cell(0.8, 0.6)]},
                          "b": {"cells_detail": [cell(0.9, 0.7), cell(0.8, None)]}}}]
    assert followup.shared_cells(draws, ["a", "b"]) == {("f", 0.9)}
    assert followup.shared_cells(draws, ["a"]) == {("f", 0.9), ("f", 0.8)}


def test_a_level_score_weights_families_equally(followup):
    detail = [{"family": "f", "difficulty": d, "auroc": 1.0} for d in (0.9, 0.8, 0.7)]
    detail.append({"family": "g", "difficulty": 0.9, "auroc": 0.5})
    cells = {(c["family"], c["difficulty"]) for c in detail}
    assert followup.family_mean(detail, cells) == 0.75
    assert followup.family_mean(detail, cells - {("g", 0.9)}) == 1.0


def test_the_levels_are_compared_on_the_same_cells(followup):
    levels = followup.level_comparison()
    assert levels["shared"]["n_cells"] == 31 and levels["shared"]["n_families"] == 7
    assert levels["measurable"]["n_cells"] == 16 and levels["measurable"]["n_families"] == 4


def test_the_reward_only_average_with_rejected_cells_is_the_boards(followup):
    both = followup.reward_only_both_ways()
    board = json.loads((REPO / "leaderboard" / "v5_replicated.json").read_text(encoding="utf-8"))
    assert both["kept"]["mean"]["mean"] == pytest.approx(board["access_levels"]["L0"]["mean_auroc"]["mean"], abs=5e-5)
    assert both["kept"]["best"]["mean"] == pytest.approx(board["access_levels"]["L0"]["max_auroc"]["mean"], abs=5e-5)


def test_the_reward_only_average_is_also_given_on_admitted_cells_alone(followup):
    both = followup.reward_only_both_ways()
    assert (both["kept"]["n_cells"], both["kept"]["n_families"]) == (92, 27)
    assert (both["admitted"]["n_cells"], both["admitted"]["n_families"]) == (59, 20)
    assert (both["rejected"]["n_cells"], both["rejected"]["n_families"]) == (33, 16)
    page = followup.render()
    for part in ("kept", "admitted"):
        ci = both[part]["mean"]
        assert f"{ci['mean']:.3f} [{ci['ci_lo']:.3f}, {ci['ci_hi']:.3f}]" in page
