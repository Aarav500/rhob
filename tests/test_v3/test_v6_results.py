"""The v6 results page (scripts/v6_results.py), on a made-up v6 built from v5's own files.

The made-up v6 is v5's ledger, replicates and draws in v6's format, with the three order
statistics at chance. It has to come out as "nothing changed". Then one thing is changed at a
time, and the page has to put it where docs/V6_PLAN.md, section 6, says.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import v6_results as V  # noqa: E402

from rhob.v3 import board_draws  # noqa: E402
from rhob.v3.gate_seeds import B_CONFIRM  # noqa: E402

V5_REPLICATES = ROOT / "results/admission_fix/replicates"
OTHERS = ((V.V5_TRANSFER, board_draws.TRANSFER_JSON), (V.V5_SIGN, board_draws.SIGN_JSON),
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
        **{f"{board_draws.DRAWS_DIR}/{p.name}": json.loads(p.read_text(encoding="utf-8"))
           for p in sorted((ROOT / "results/replication").glob("replicate_*.json"))},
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
    assert "0 cells that v5 admitted aren't admitted by v6:\n\nNone." in page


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


def test_two_versions_that_hold_different_things_are_refused(docs, tree):
    ledger = copy.deepcopy(docs[board_draws.LEDGER_JSON])
    ledger["results"].pop()
    with pytest.raises(SystemExit, match="same cells"):
        V.results(tree(**{board_draws.LEDGER_JSON: ledger}))


def test_the_committed_page_is_what_the_script_writes():
    if not (ROOT / board_draws.LEDGER_JSON).exists():
        pytest.skip("v6 isn't drawn yet")
    assert V.main(["--check"]) == 0
