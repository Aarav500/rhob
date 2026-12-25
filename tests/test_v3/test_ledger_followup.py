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


def test_the_level_scores_sit_beside_the_boards_with_their_coverage(followup):
    c = followup.level_comparison()
    board = json.loads((REPO / "leaderboard" / "v5_replicated.json").read_text(encoding="utf-8"))
    for lv in followup.LEVELS:
        assert c["board"]["levels_all"][lv]["max"]["mean"] == board["access_levels"][lv]["max_auroc"]["mean"]
    # The board leaves the DEGENERATE families out at L0 and nowhere else.
    assert c["board"]["coverage"] == {"L0": (33, 92), "L1": (31, 31), "L2": (63, 122), "L3": (122, 122)}
    # A step is the difference of its two levels, whichever cells they are on and however they are weighted.
    for where in ("shared", "measurable"):
        for part in ("all", "fixed", "all_by_cell", "fixed_by_cell"):
            for stat in ("max", "mean"):
                for lo, hi in followup.STEPS:
                    levels = c[where][f"levels_{part}"]
                    step = c[where][part][f"{hi}_minus_{lo}_{stat}"]["mean"]
                    assert levels[hi][stat]["mean"] - levels[lo][stat]["mean"] == pytest.approx(step, abs=1e-9)


def test_leaving_a_family_out_gives_the_range_over_the_families(followup):
    def cell(f, auroc):
        return {"family": f, "difficulty": 0.9, "auroc": auroc}

    def det(level, *aurocs):
        return {"access_level": level, "cells_detail": [cell(f, a) for f, a in zip("fgh", aurocs)]}

    reps = [{"results": {"a": det("L0", 0.5, 0.5, 0.5), "b": det("L1", 0.5, 0.8, 1.0),
                         "c": det("L2", 1.0, 1.0, 1.0), "d": det("L3", 1.0, 1.0, 1.0)}}]
    cells = {(f, 0.9) for f in "fgh"}
    low, high = followup.leave_one_family_out(reps, list("abcd"), cells)["L1_minus_L0_mean"]
    assert low == pytest.approx(0.15)   # without h
    assert high == pytest.approx(0.40)  # without f


def test_the_page_shows_the_cell_weighted_steps_and_the_figure(followup):
    page = followup.render()
    c = followup.level_comparison()
    for part in ("all_by_cell", "fixed_by_cell"):
        ci = c["shared"][part]["L2_minus_L1_mean"]
        assert f"{ci['mean']:+.3f} [{ci['ci_lo']:+.3f}, {ci['ci_hi']:+.3f}]" in page
    assert "](figures/matched_cells.png)" in page
    assert (REPO / "docs" / "figures" / "matched_cells.png").is_file()


def test_the_figure_plots_the_pages_numbers(followup):
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        import plot_matched_cells
    finally:
        sys.path.pop(0)
    c = followup.level_comparison()
    panels = plot_matched_cells.panels(c)
    assert [p["title"] for p in panels] == [
        "Best detector, all of them", "Average detector, all of them",
        "Best detector, no label training", "Average detector, no label training"]
    points = panels[3]["series"]["31 shared cells"]
    assert [p["mean"] for p in points] == [c["shared"]["levels_fixed"][lv]["mean"]["mean"] for lv in followup.LEVELS]
    assert set(panels[0]["series"]) == {"Board, each level on its own cells", "31 shared cells",
                                        "16 with a measurable proxy"}
