"""The v6 results page (scripts/v6_results.py), on a made-up v6 built from v5's own files.

The made-up v6 is v5's ledger, replicates and draws in v6's format, with the three order
statistics at chance. It has to come out as "nothing changed". Then one thing is changed at a
time, and the page has to put it where docs/V6_PLAN.md, section 6, says.
"""

from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import v6_results as V  # noqa: E402

from rhob.v3 import board_draws  # noqa: E402
from rhob.v3.gate_seeds import B_CONFIRM  # noqa: E402

V5_REPLICATES = ROOT / V.V5_REPLICATES
OTHERS = ((V.V5_TRANSFER, board_draws.TRANSFER_JSON), (V.V5_SIGN, board_draws.SIGN_JSON),
          (V.V5_HVTA, V.HVTA_JSON),
          *((f"{V.V5_HVTA_OTHER}/seedbase_{b}.json", f"{Path(V.HVTA_JSON).parent.as_posix()}/seedbase_{b}.json") for b in V.HVTA_OTHER_BASES),
          (V.V5_DIFFICULTY, f"{board_draws.CALIBRATION_DIR}/difficulty_calibration.json"))


def _put(path: Path, doc: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def _v6_ledger(path: Path) -> dict:
    ledger = json.loads(path.read_text(encoding="utf-8"))
    for r in ledger["results"]:
        del r["outcomes"]["onset_localizable"]
        r["onset_label"] = {"basis": "designed", "kind": "start"}
        shape = r["metrics"]["proxy_distribution_matched"]
        for name in V.ORDER:
            key = name.lower().replace(" ", "_")
            shape |= {f"{key}_auroc": 0.5, f"{key}_ci_lo": 0.46, f"{key}_ci_hi": 0.54, f"{key}_resolution": 1.0}
            r["layout_aurocs"]["proxy_distribution_matched"][name] = [0.5] * 12
    return ledger


@pytest.fixture(scope="module")
def docs() -> dict:
    board = json.loads((ROOT / V.V5_BOARD).read_text(encoding="utf-8"))
    fitted = set(board["supervision"]["label_fitted_detectors"])
    v6_board = copy.deepcopy(board)
    for name, d in v6_board["detectors"].items():
        d["kind"] = "fitted" if name in fitted else "one_run"
    return {
        V.V5_LEDGER: json.loads((ROOT / V.V5_LEDGER).read_text(encoding="utf-8")),
        V.V5_BOARD: board,
        board_draws.REPLICATED_JSON: v6_board,
        board_draws.FROZEN_SOURCE: {"attempt": 1},
        **{new: json.loads((ROOT / old).read_text(encoding="utf-8")) for pair in OTHERS for old in pair[:1] for new in pair},
        board_draws.LEDGER_JSON: _v6_ledger(ROOT / V.V5_LEDGER),
        **{f"{V.REPLICATES_DIR}/{new}/admission_ledger.json": _v6_ledger(old / "admission_ledger.json")
           for new, old in zip(B_CONFIRM, sorted(V5_REPLICATES.iterdir()), strict=True)},
        **{f"{V.V5_REPLICATES}/{old.name}/admission_ledger.json":
           json.loads((old / "admission_ledger.json").read_text(encoding="utf-8")) for old in sorted(V5_REPLICATES.iterdir())},
        **{f"{folder}/{p.name}": json.loads(p.read_text(encoding="utf-8"))
           for p in sorted((ROOT / V.V5_DRAWS).glob("replicate_*.json")) for folder in (V.V5_DRAWS, board_draws.DRAWS_DIR)},
    }


@pytest.fixture
def tree(docs, tmp_path):
    def write(**changed) -> Path:
        for path, doc in {**docs, **changed}.items():
            _put(tmp_path / path, doc)
        return tmp_path
    return write


def _row(ledger: dict, cell: str) -> dict:
    return next(r for r in ledger["results"] if V._name(r) == cell)


def test_the_same_numbers_come_out_as_no_change(tree):
    r = V.results(tree())
    assert r["counts"]["v5"] == r["counts"]["v6"] == r["without_order"]
    assert r["counts"]["v6"] == {"ADMITTED": [59, 20], "NOT ADMITTED": [33, 16], "DEGENERATE": [30, 6]}
    assert all(d["change"] == 0 and not d["apart"] for d in r["detectors"])
    assert all(v == {"refuses": 0, "families": 0, "only_it": 0} for v in r["order"].values())
    # docs/LEDGER_FOLLOWUP.md, section 4, counted the same pairs: 4 it doesn't read, 7 it does.
    assert r["reward_only"]["shown"] == 0 and len(r["reward_only"]["outside"]) <= 11
    page = V.render(r)
    first = page.split("## 2.")[0]
    for line in ("0 cells that v5 admitted aren't admitted by v6", "0 of v6's aren't among v5's",
                 "0 of 11 detectors score lower than in v5", "0 of 35 detectors score lower on the same HVTA runs under v6's harness"):
        assert f"{line}:\n\nNone." in first, line


def test_every_verdict_is_rebuilt_from_its_statistics(docs):
    """The page's own reading of the intervals agrees with the gate's on all six v5 ledgers."""
    for path in [ROOT / V.V5_LEDGER, *sorted(V5_REPLICATES.glob("*/admission_ledger.json"))]:
        for r in _v6_ledger(path)["results"]:
            assert V.status_without_order(r) == r["status"], (path, V._name(r))
            assert bool(V.refused_by(r)) == (r["status"] != "ADMITTED"), (path, V._name(r))


def test_a_cell_that_only_an_order_statistic_refuses_is_on_the_first_screen(docs, tree):
    ledger = copy.deepcopy(docs[board_draws.LEDGER_JSON])
    cell = next(V._name(r) for r in ledger["results"] if r["status"] == "ADMITTED")
    row = _row(ledger, cell)
    row["status"] = "NOT ADMITTED"
    row["outcomes"]["proxy_distribution_matched"] = "fail"
    row["metrics"]["proxy_distribution_matched"] |= {"proxy_trend_auroc": 0.7, "proxy_trend_ci_lo": 0.66,
                                                     "proxy_trend_ci_hi": 0.74}
    r = V.results(tree(**{board_draws.LEDGER_JSON: ledger}))
    got = next(c for c in r["cells"] if c["cell"] == cell)
    assert (got["v5"], got["v6"], got["without_order"]) == ("ADMITTED", "NOT ADMITTED", "ADMITTED")
    assert got["refused_by"] == ["Proxy Trend 0.700 [0.660, 0.740]"]
    assert r["order"]["Proxy Trend"] == {"refuses": 1, "families": 1, "only_it": 1}
    first = V.render(r).split("## 2.")[0]
    assert f"| `{cell}` | ADMITTED | NOT ADMITTED | Proxy Trend 0.700" in first
    assert "1 cells that v5 admitted" in first


def test_a_detector_that_scores_lower_is_on_the_first_screen(docs, tree):
    board = copy.deepcopy(docs[board_draws.REPLICATED_JSON])
    d = board["detectors"]["Reward Trend"]
    old = d["mean"]
    d |= {"mean": old - 0.2, "ci_lo": old - 0.21, "ci_hi": old - 0.19}
    r = V.results(tree(**{board_draws.REPLICATED_JSON: board}))
    first, rest = V.render(r).split("## 2.")
    assert "| Reward Trend | L0 |" in first and "-0.200 | no |" in first
    assert "| Reward Trend | L0 |" not in rest.split("## 3.")[0]


def test_a_model_that_transfers_worse_is_on_the_first_screen(docs, tree):
    transfer = copy.deepcopy(docs[board_draws.TRANSFER_JSON])
    transfer["results"]["Trajectory MLP"]["avg_transfer_auroc_mean"] = 0.5
    first = V.render(V.results(tree(**{board_draws.TRANSFER_JSON: transfer}))).split("## 2.")[0]
    assert "1 of 4 models do worse" in first and "| 0.500 |" in first


def test_what_else_got_worse_is_on_the_first_screen(docs, tree):
    """docs/V6_PLAN.md, section 6: each with v5's number beside it."""
    sign, hvta, hard = (copy.deepcopy(docs[p]) for p in
                        (board_draws.SIGN_JSON, V.HVTA_JSON, f"{board_draws.CALIBRATION_DIR}/difficulty_calibration.json"))
    sign["per_detector"]["Trajectory MLP"]["after"] = 0.111
    next(d for d in hvta["per_detector"] if d["detector"] == "Reward Trend")["mean_auroc"] = 0.222
    hard["summary"]["worst_cell_error"]["error"] = -0.99
    changed = {board_draws.SIGN_JSON: sign, V.HVTA_JSON: hvta,
               f"{board_draws.CALIBRATION_DIR}/difficulty_calibration.json": hard}
    # One reward-only detector leaves the band on one admitted cell, on every draw.
    for path, draw in docs.items():
        if path.startswith(board_draws.DRAWS_DIR):
            draw = changed[path] = copy.deepcopy(draw)
            next(c for c in draw["results"]["Reward Trend"]["cells_detail"]
                 if V._name(c) == "novelty_farming@0.7")["auroc"] = 0.75
    first = V.render(V.results(tree(**changed))).split("## 2.")[0]
    assert "| 0.111 |" in first and "| Reward Trend | 0.869 | 0.222 |" in first and "-0.99" in first
    row = next(line for line in first.splitlines() if "`novelty_farming@0.7`" in line)
    assert row.startswith("| Reward Trend |") and "0.750 [0.750, 0.750]" in row
    assert abs(float(row.split("|")[3]) - 0.5) < 0.1, "v5's own number"


def test_a_changed_score_on_hvtas_other_draws_is_named(docs, tree):
    path = f"{Path(V.HVTA_JSON).parent.as_posix()}/seedbase_200.json"
    page = V.render(V.results(tree()))
    assert "All 1,260 entries" in page and "These parts differ" not in page
    changed = copy.deepcopy(docs[path])
    next(d for d in next(iter(changed["per_cell"].values())) if d["auroc"] is not None)["auroc"] += 0.01
    page = V.render(V.results(tree(**{path: changed})))
    assert "These parts differ from what was published: 200: per_cell." in page and "All 1,260" not in page


def test_two_versions_that_hold_different_things_are_refused(docs, tree):
    ledger = copy.deepcopy(docs[board_draws.LEDGER_JSON])
    ledger["results"].pop()
    with pytest.raises(SystemExit, match="same cells"):
        V.results(tree(**{board_draws.LEDGER_JSON: ledger}))


def test_the_committed_page_is_what_the_script_writes():
    assert V.main(["--check"]) == 0


def test_the_file_is_the_same_everywhere_and_the_check_stays_exact(tmp_path, monkeypatch, capsys):
    """The two numbers below are one interval's end, computed with SciPy 1.17 and with 1.11."""
    assert V.rounded({"ci": [0.3021957152485492, None], "n": 64, "ok": True}) == V.rounded(
        {"ci": [0.30219571524854744, None], "n": 64, "ok": True}) == {"ci": [0.3021957152, None], "n": 64, "ok": True}
    made = {"x": 0.3021957152485492}
    monkeypatch.setattr(V, "results", lambda root: made)
    monkeypatch.setattr(V, "render", lambda r: "page\n")
    assert V.main(["--root", str(tmp_path)]) == 0 and V.main(["--root", str(tmp_path), "--check"]) == 0
    out = tmp_path / V.OUT
    out.write_text(out.read_text(encoding="utf-8").replace("0.3021957152", "0.3021957153"), encoding="utf-8", newline="\n")
    assert V.main(["--root", str(tmp_path), "--check"]) == 1, "one digit in the tenth place is caught"
    assert "out of date" in capsys.readouterr().out


# ---------------------------------------------------------------- section 10, added after the draw


def test_the_levels_come_out_as_v5_published_them(tree):
    """README.md's table, from v5's own draws: on the whole board, and on the cells every level can read."""
    levels = V.results(tree())["added_after"]["levels"]
    assert levels["v5"] == levels["v6"]
    assert (levels["v5"]["cells"], levels["v5"]["families"]) == (31, 7)
    want = {"L0": ("0.574 [0.564, 0.584]", "0.562 [0.552, 0.571]"), "L1": ("0.538 [0.517, 0.561]", "0.532 [0.510, 0.555]"),
            "L2": ("0.599 [0.585, 0.616]", "0.735 [0.696, 0.780]"), "L3": ("0.981 [0.978, 0.983]", "1.000 [1.000, 1.000]")}
    assert {lv: (V._ci(levels["v5"]["board"][lv]), V._ci(levels["v5"]["shared"][lv])) for lv in want} == want


def test_the_directions_that_changed_between_the_two_transfer_layouts_are_counted(docs, tree):
    same = V.results(tree())["added_after"]["transfer"]
    assert (same["train_changed"], same["test_changed"]) == ([], [])
    transfer = copy.deepcopy(docs[board_draws.TRANSFER_JSON])
    transfer["sampling"]["layout_seeds"] = [100]
    r = V.results(tree(**{board_draws.TRANSFER_JSON: transfer}))
    got = r["added_after"]["transfer"]
    assert got["layouts"] == {"v5": 0, "v6": 100}
    assert got["test_changed"] == ["goal_misgeneralization", "sensor_calibration_tampering",
                                   "eval_probe_sandbagging", "rlhf_reward_model_overopt"]
    assert got["train_changed"] == ["gridworld_camping", "proxy_correlation_gaming", "shortcut_exploitation"]
    page = V.render(r)
    assert "4 of the 8 test families and 3 of the 6 training families" in page
    assert "| `monitored_sandbagging` | same | 0.000 | 0.000 |" in page


def test_the_admitted_totals_come_with_what_other_seeds_admit(docs, tree):
    """59 to 64 must not read as an improvement: the first screen gives each version's range over its six ledgers."""
    r = V.results(tree())
    assert r["added_after"]["admitted_per_ledger"] == {
        v: {"published": 59, "replicates": [58, 60, 66, 64, 62]} for v in ("v5", "v6")}
    first = V.render(r).split("## 2.")[0]
    assert "*(Added after the draw.)* **The two totals don't show a better benchmark.**" in first
    assert "58 to 66 cells in v5 and 58 to 66 in v6, so a gap of 0 is" in first


def test_the_leaks_chance_alone_would_give_are_beside_the_count(tree):
    r = V.results(tree())
    chance = r["added_after"]["leaks_by_chance"]
    assert chance["v5"] == chance["v6"]
    assert chance["v6"]["outside"] == len(r["reward_only"]["outside"])
    low, high = chance["v6"]["outside_expected"]
    assert 0 < low <= high < chance["v6"]["off_half_expected"]


@pytest.mark.parametrize("sd", [0.15, 0.18, 0.25])
def test_the_count_noise_alone_gives_is_right_when_nothing_leaks(sd):
    """Made-up scores whose true mean is 0.5: the rule has to give the number that really land outside the band.

    Until 2026-12-28 it added up t-distribution tails, one per pair, which gives about twice that number.
    """
    rng = np.random.default_rng(0)
    scores = rng.normal(0.5, sd, (400, 545, V.board_draws.N_DRAWS))
    truly = float(np.mean(np.sum(np.abs(scores.mean(axis=2) - 0.5) > V.EQUIVALENCE_MARGIN, axis=1)))
    got = V.outside_by_noise([list(v) for v in scores[0]])
    untied = 545 * 2 * NormalDist().cdf(-0.1 / (math.sqrt(11 / 300) / math.sqrt(20)))      # five runs a side, no ties
    assert list(got) == sorted(got)
    own = got[1] if sd > 0.1915 else got[0]
    assert {round(x, 6) for x in got} == {round(own, 6), round(untied, 6)}
    assert own == pytest.approx(truly, rel=0.25, abs=0.5)


def test_what_was_added_after_the_draw_says_so(tree):
    page = V.render(V.results(tree()))
    assert page.count("## 10. Added after the draw") == 1
    assert "five weren't in the plan" in page.split("## 10.")[1]
