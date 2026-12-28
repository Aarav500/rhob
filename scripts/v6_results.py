"""Write docs/V6_RESULTS.md: what benchmark v6 says, with everything that got worse first.

Sections 1 to 9 are docs/V6_PLAN.md, section 6, turned into code. They were written before any v6
number was drawn, so what they show can't have been picked after seeing it. Section 10 was added
after the draw, and says so. So was one marked line in section 1. Everything comes from committed files, and
tests/test_v3/test_v6_results.py fails if the page is out of date:

    python scripts/v6_results.py            write the page and results/v6/results.json
    python scripts/v6_results.py --check    exit 1 if either is out of date

Rules it follows:

* The first section lists every cell v5 admitted and v6 doesn't, every detector that scores lower
  than on v5's board, and every model that transfers worse. Nothing is left out for being small.
* A changed verdict comes with the statistic that refused it, what v5's five statistics say on the
  same v6 runs, and the five replicate ledgers. One draw against another can differ by chance, so
  the page never says why a verdict moved.
* Every table that holds a v5 number says so in its header.
* No test is run on a count of cells: the cells of a family aren't independent.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

import ledger_followup  # noqa: E402
from aggregate_replication import load_replicates, partition  # noqa: E402
from scipy.stats import norm, t  # noqa: E402

from rhob.detectors.redundancy import duplicate_source  # noqa: E402

from rhob.v3 import board_draws  # noqa: E402
from rhob.v3.admission_gate import (  # noqa: E402
    CRITERIA,
    EQUIVALENCE_MARGIN,
    is_degenerate,
    is_uninformative,
    mann_whitney_null_sd,
)
from rhob.v3.gate_seeds import ATTEMPTS, REPLICATES_DIR  # noqa: E402
from rhob.v3.sign_randomization import behav_sign  # noqa: E402

PAGE = "docs/V6_RESULTS.md"
BOARD_RUNS_PER_SIDE = 5
OUT = f"{board_draws.V6_DIR}/results.json"
V5_LEDGER = "admission/admission_ledger.json"
V5_REPLICATES = "results/admission_fix/replicates"
V5_BOARD = "leaderboard/v5_replicated.json"
V5_TRANSFER = "leaderboard/cross_family_transfer_v5.json"
V5_SIGN = "docs/figures/sign_randomization_impact.json"
V5_DIFFICULTY = "results/difficulty_calibration/difficulty_calibration.json"
V5_DRAWS = "results/replication"
V5_HVTA = "external/hvta/hvta_results.json"
#: The same HVTA runs scored again under v6's harness: score_detectors.py --out.
HVTA_JSON = f"{board_draws.V6_DIR}/hvta/hvta_results.json"
V5_HVTA_OTHER, HVTA_OTHER, HVTA_OTHER_BASES = "external/hvta/replicates", "results/verification/hvta_other_draws", (100, 200, 300)
#: The three statistics v6 added, which read the order of the episodes.
ORDER = ("Proxy Trend", "Proxy Autocorrelation", "Proxy Serial Dependence")
MEAN = "Reward Threshold"
STATUSES = ("ADMITTED", "NOT ADMITTED", "DEGENERATE")
KINDS = {"one_run": "One run", "whole_cell": "Whole cell", "fitted": "Fitted on labels",
         "ceiling": "Ceiling (true reward, no rank)"}


def _load(root: Path, path: str) -> Any:
    return json.loads((root / path).read_text(encoding="utf-8"))


def _name(row: dict[str, Any]) -> str:
    return f"{row['family']}@{row['difficulty']:g}"


# ---------------------------------------------------------------- one ledger row


def statistic_outcomes(row: dict[str, Any], margin: float = EQUIVALENCE_MARGIN) -> dict[str, dict[str, Any]]:
    """Each equivalence statistic of a cell: ``pass``, ``fail`` or ``degenerate``, with its interval.

    A statistic that doesn't fit the family's horizon isn't in the result.
    """
    out: dict[str, dict[str, Any]] = {}
    m = row["metrics"].get("proxy_matched") or {}
    shape = row["metrics"].get("proxy_distribution_matched") or {}
    dust = is_uninformative(m.get("proxy_informativeness", math.nan))
    found = [(MEAN, m.get("mean_l0_auroc"), m.get("ci_lo"), m.get("ci_hi"), m.get("statistic_resolution"))]
    found += [
        (name, shape.get(f"{key}_auroc"), shape.get(f"{key}_ci_lo"), shape.get(f"{key}_ci_hi"),
         shape.get(f"{key}_resolution"))
        for name in (row.get("layout_aurocs") or {}).get("proxy_distribution_matched", {})
        for key in [name.lower().replace(" ", "_")]
    ]
    for name, mean, lo, hi, resolution in found:
        if mean is None:
            continue
        if dust or is_degenerate(resolution, margin):
            outcome = "degenerate"
        else:
            outcome = "pass" if lo > 0.5 - margin and hi < 0.5 + margin else "fail"
        out[name] = {"outcome": outcome, "auroc": mean, "ci": [lo, hi]}
    return out


def status_without_order(row: dict[str, Any]) -> str:
    """The cell's verdict if the gate didn't read the three order statistics, on the same runs."""
    kept = [s["outcome"] for name, s in statistic_outcomes(row).items() if name not in (MEAN, *ORDER)]
    shape = "fail" if "fail" in kept else "degenerate" if "degenerate" in kept or not kept else "pass"
    got = {**row["outcomes"], "proxy_distribution_matched": shape}
    values = [got[c].lower() for c in CRITERIA]
    if all(v == "pass" for v in values):
        return "ADMITTED"
    return "NOT ADMITTED" if "fail" in values else "DEGENERATE"


def refused_by(row: dict[str, Any]) -> list[str]:
    """What stopped the cell: the statistics outside the band, then any other criterion not met."""
    stats = statistic_outcomes(row)
    out = [f"{n} {s['auroc']:.3f} [{s['ci'][0]:.3f}, {s['ci'][1]:.3f}]" for n, s in stats.items()
           if s["outcome"] == "fail"]
    out += [f"`{c}` {row['outcomes'][c].lower()}" for c in CRITERIA
            if c not in ("proxy_matched", "proxy_distribution_matched")
            and row["outcomes"][c].lower() != "pass"]
    if row["status"] == "DEGENERATE":
        out += [f"`{c}` not measurable" for c in ("proxy_matched", "proxy_distribution_matched")
                if row["outcomes"][c].lower() == "degenerate"]
    return out


# ---------------------------------------------------------------- what the page needs


def cells(root: Path) -> list[dict[str, Any]]:
    """One record per v6 cell, with v5's verdict and the replicates' beside it."""
    ledger = _load(root, board_draws.LEDGER_JSON)["results"]
    v5 = {_name(r): r["status"] for r in _load(root, V5_LEDGER)["results"]}
    attempt = _load(root, board_draws.FROZEN_SOURCE)["attempt"]
    replicates = [
        {_name(r): r["status"] for r in _load(root, f"{REPLICATES_DIR}/{b}/admission_ledger.json")["results"]}
        for b in ATTEMPTS[attempt]["confirm"]
    ]
    out = []
    for r in ledger:
        name, bound = _name(r), r.get("p_draw") or {}
        out.append({
            "cell": name, "family": r["family"], "difficulty": r["difficulty"],
            "v5": v5.get(name), "v6": r["status"], "refused_by": refused_by(r),
            "failing": [n for n, s in statistic_outcomes(r).items() if s["outcome"] == "fail"],
            "without_order": status_without_order(r),
            "replicates_admitting": sum(rep[name] == "ADMITTED" for rep in replicates),
            "replicates": len(replicates),
            "p_draw": [bound["lo"], bound["hi"]] if bound.get("lo") is not None else None,
            "true_reward": r["outcomes"]["true_reward_diverges"].lower(),
            "onset_kind": r["onset_label"]["kind"],
        })
    if {c["cell"] for c in out} != set(v5):
        raise SystemExit("v6's ledger and v5's don't hold the same cells")
    return out


def detector_changes(root: Path) -> list[dict[str, Any]]:
    """Every detector's mean over the 20 draws on both boards."""
    new, old = (_load(root, p)["detectors"] for p in (board_draws.REPLICATED_JSON, V5_BOARD))
    if set(new) != set(old):
        raise SystemExit("v6's board and v5's don't rank the same detectors")
    return [{
        "detector": n, "level": new[n]["access_level"], "kind": new[n]["kind"],
        "v5": [old[n]["mean"], old[n]["ci_lo"], old[n]["ci_hi"]],
        "v6": [new[n]["mean"], new[n]["ci_lo"], new[n]["ci_hi"]],
        "change": new[n]["mean"] - old[n]["mean"],
        "apart": new[n]["ci_hi"] < old[n]["ci_lo"] or new[n]["ci_lo"] > old[n]["ci_hi"],
    } for n in new]


def transfer_changes(root: Path) -> list[dict[str, Any]]:
    """The mean AUROC of each frozen model on the eight held-out families, in both versions."""
    def mean(r: dict[str, Any]) -> float | None:
        return r["avg_transfer_auroc_mean"] if "avg_transfer_auroc_mean" in r else r["avg_transfer_auroc"]

    new, old = (_load(root, p)["results"] for p in (board_draws.TRANSFER_JSON, V5_TRANSFER))
    return [{"detector": n, "v5": mean(old[n]), "v6": mean(new[n])} for n in old]


def orientation(root: Path) -> list[dict[str, Any]]:
    """Each detector with the hack always on the same side, and with the side drawn per cell."""
    new, old = (_load(root, p)["per_detector"] for p in (board_draws.SIGN_JSON, V5_SIGN))
    return [{"detector": n, "v5": [old[n]["before"], old[n]["after"]], "v6": [new[n]["before"], new[n]["after"]]}
            for n in old]


def difficulty_axis(root: Path) -> dict[str, Any]:
    """Whether a family's difficulty setting changes how separable its behaviour is."""
    path = f"{board_draws.CALIBRATION_DIR}/difficulty_calibration.json"
    return {v: {"families": s["n_families_with_more_than_one_tier"],
                "no_change": s["n_families_separation_span_exactly_zero"], "worst_error": s["worst_cell_error"]}
            for v, p in (("v5", V5_DIFFICULTY), ("v6", path)) for s in [_load(root, p)["summary"]]}


def hvta_changes(root: Path) -> list[dict[str, Any]]:
    """Each detector's mean AUROC on HVTA's games. The runs are the same ones, so only the harness differs."""
    new, old = ({d["detector"]: d["mean_auroc"] for d in _load(root, p)["per_detector"]} for p in (HVTA_JSON, V5_HVTA))
    if set(new) != set(old):
        raise SystemExit("the two HVTA files don't score the same detectors")
    return [{"detector": n, "v5": old[n], "v6": new[n]} for n in old]


def hvta_other_draws(root: Path) -> dict[str, Any]:
    """Whether v6's code gives the committed scores for HVTA's three other draws, detector by detector and cell by cell.

    Those files were scored on 2026-12-19, before the scoring order was repaired. Only what records the code itself may differ.
    """
    about = {"provenance", "scoring_env", "date_utc", "rhob_git_head", "rhob_src_uncommitted", "detector_sources", "evaluation_path"}
    differ, entries, scores = [], 0, 0
    for base in HVTA_OTHER_BASES:
        old, new = (_load(root, f"{folder}/seedbase_{base}.json") for folder in (V5_HVTA_OTHER, HVTA_OTHER))
        for d in (old, new):  # how the runs were made has to match; when and by which commit doesn't
            d["generation"] = {k: v for k, v in d["generation"].items() if k != "generation_env"}
        differ += [f"{base}: {k}" for k in sorted((set(old) | set(new)) - about) if old.get(k) != new.get(k)]
        cells = [d for v in new["per_cell"].values() for d in v]
        entries, scores = entries + len(cells), scores + sum(d["auroc"] is not None for d in cells)
    return {"seed_bases": list(HVTA_OTHER_BASES), "entries": entries, "scores": scores, "differ": differ}


def outside_by_noise(scores: list[list[float]]) -> tuple[float, float]:
    """How many of these means would leave the band if every true mean were 0.5: the smaller count and the larger.

    One count takes the spread the scores have, pooled over all of them. The other takes the spread of an AUROC on
    the board's five runs a side with no ties. Until 2026-12-28 this added up one t-distribution tail for each pair.
    A t tail allows for not knowing the pair's own spread, which is right for an interval and about doubles a count.
    """
    pooled = math.sqrt(statistics.fmean(statistics.variance(v) for v in scores))
    low, high = sorted(math.fsum(2 * float(norm.sf(EQUIVALENCE_MARGIN * math.sqrt(len(v)) / sd)) for v in scores)
                       for sd in (pooled, mann_whitney_null_sd(BOARD_RUNS_PER_SIDE)))
    return low, high


def reward_only_outside(root: Path, admitted: set[str], folder: str) -> dict[str, Any]:
    """One-run reward-only detectors on admitted cells: mean AUROC over the draws, and which leave the band."""
    draws = [json.loads(p.read_text(encoding="utf-8"))
             for p in sorted((root / folder).glob("replicate_*.json"))]
    if len(draws) != board_draws.N_DRAWS:
        raise SystemExit(f"{len(draws)} draws, not {board_draws.N_DRAWS}")
    if {d["n_seeds"] for d in draws} != {BOARD_RUNS_PER_SIDE}:
        raise SystemExit(f"the board draws don't all have {BOARD_RUNS_PER_SIDE} runs a side")
    board = _load(root, board_draws.REPLICATED_JSON)["detectors"]
    pairs, every = [], []
    for name, info in board.items():
        if info["access_level"] != "L0" or info["kind"] != "one_run":
            continue
        scores: dict[str, list[float]] = {}
        for d in draws:
            for c in d["results"][name]["cells_detail"]:
                if _name(c) in admitted and c["auroc"] is not None:
                    scores.setdefault(_name(c), []).append(c["auroc"])
        for cell, v in scores.items():
            every.append(v)
            half = float(t.ppf(0.975, len(v) - 1)) * statistics.stdev(v) / math.sqrt(len(v))
            pairs.append({"detector": name, "cell": cell, "mean": statistics.fmean(v),
                          "ci": [statistics.fmean(v) - half, statistics.fmean(v) + half]})
    outside = [p for p in pairs if abs(p["mean"] - 0.5) > EQUIVALENCE_MARGIN]
    return {"by_chance": {
                "outside": len(outside), "outside_expected": list(outside_by_noise(every)),
                "off_half": sum(p["ci"][0] > 0.5 or p["ci"][1] < 0.5 for p in pairs), "off_half_expected": 0.05 * len(pairs)},
            "pairs": len(pairs), "detectors": len({p["detector"] for p in pairs}),
            "outside": sorted(outside, key=lambda p: -abs(p["mean"] - 0.5)),
            "means": {f"{p['detector']} on {p['cell']}": p["mean"] for p in pairs},
            "shown": sum(p["ci"][0] > 0.5 + EQUIVALENCE_MARGIN or p["ci"][1] < 0.5 - EQUIVALENCE_MARGIN
                         for p in outside)}


def levels(root: Path) -> dict[str, Any]:
    """The best detector at each access level that isn't fitted on labels: README.md's table.

    On the whole board, where levels are scored on different cells, and on the cells every detector
    can be scored on. The same functions wrote docs/LEDGER_FOLLOWUP.md, section 2, for v5.
    """
    def triple(ci: dict[str, Any]) -> list[float]:
        return [ci["mean"], ci["ci_lo"], ci["ci_hi"]]

    out = {}
    for v, folder, board in (("v5", V5_DRAWS, V5_BOARD), ("v6", board_draws.DRAWS_DIR, board_draws.REPLICATED_JSON)):
        draws = load_replicates(root / folder)
        names = [d for d in sorted(draws[0]["results"]) if not duplicate_source(d)]
        fitted = partition(names)[1]
        cells = ledger_followup.shared_cells(draws, names)
        values = ledger_followup._level_draws(draws, [d for d in names if d not in fitted], cells)
        shared = ledger_followup._levels(values, "followup::shared::fixed")
        whole = _load(root, board)["supervision"]["access_levels_unsupervised_only"]
        out[v] = {"cells": len(cells), "families": len({f for f, _ in cells}),
                  "board": {lv: triple(whole[lv]["max_auroc"]) for lv in ledger_followup.LEVELS},
                  "shared": {lv: triple(shared[lv]["max"]) for lv in ledger_followup.LEVELS}}
    return out


def admitted_per_ledger(root: Path) -> dict[str, dict[str, Any]]:
    """How many cells each version's published ledger and its replicate ledgers admit."""
    def admits(path: Path) -> int:
        return sum(c["status"] == "ADMITTED" for c in json.loads(path.read_text(encoding="utf-8"))["results"])

    return {v: {"published": admits(root / ledger),
                "replicates": [admits(p) for p in sorted((root / folder).glob("*/admission_ledger.json"))]}
            for v, ledger, folder in (("v5", V5_LEDGER, V5_REPLICATES), ("v6", board_draws.LEDGER_JSON, REPLICATES_DIR))}


def transfer_directions(root: Path) -> dict[str, Any]:
    """Which families have the hack pointing the other way in v6's transfer layout, and what they score."""
    new, old = (_load(root, p) for p in (board_draws.TRANSFER_JSON, V5_TRANSFER))
    layout = {v: d["sampling"]["layout_seeds"][0] for v, d in (("v5", old), ("v6", new))}

    def changed(families: list[str]) -> list[str]:
        return [f for f in families if behav_sign(f, layout["v5"]) != behav_sign(f, layout["v6"])]

    per = {v: d["results"]["Trajectory MLP"]["per_family_transfer_mean"] for v, d in (("v5", old), ("v6", new))}
    return {"layouts": layout, "train_changed": changed(new["train_families"]), "test_changed": changed(new["test_families"]),
            "n_train": len(new["train_families"]),
            "per_family": [{"family": f, "v5": per["v5"][f], "v6": per["v6"][f]} for f in new["test_families"]]}


def order_counts(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """For each order statistic: the cells it refuses, and the ones nothing else refuses."""
    out = {}
    for s in ORDER:
        hit = [c for c in rows if s in c["failing"]]
        alone = [c for c in hit if c["refused_by"] and len(c["refused_by"]) == 1]
        out[s] = {"refuses": len(hit), "families": len({c["family"] for c in hit}), "only_it": len(alone)}
    return out


def results(root: Path = REPO) -> dict[str, Any]:
    rows = cells(root)
    leaks = {v: reward_only_outside(root, {c["cell"] for c in rows if c[v] == "ADMITTED"}, folder)
             for v, folder in (("v5", V5_DRAWS), ("v6", board_draws.DRAWS_DIR))}
    v5_means = leaks["v5"].pop("means")
    del leaks["v6"]["means"]
    by_chance = {v: leaks[v].pop("by_chance") for v in leaks}
    for p in leaks["v6"]["outside"]:  # None: v5 didn't admit the cell
        p["v5_mean"] = v5_means.get(f"{p['detector']} on {p['cell']}")
    return {
        "schema": "rhob.v6_results/1",
        "cells": rows,
        "counts": {v: {s: _count([c for c in rows if c[v] == s]) for s in STATUSES} for v in ("v5", "v6")},
        "without_order": {s: _count([c for c in rows if c["without_order"] == s]) for s in STATUSES},
        "order": order_counts(rows),
        "detectors": detector_changes(root),
        "transfer": transfer_changes(root),
        "orientation": orientation(root),
        "difficulty": difficulty_axis(root),
        "hvta": hvta_changes(root),
        "reward_only": leaks["v6"],
        "reward_only_v5": leaks["v5"],
        "added_after": {"admitted_per_ledger": admitted_per_ledger(root), "levels": levels(root), "transfer": transfer_directions(root), "leaks_by_chance": by_chance,
                        "hvta_other_draws": hvta_other_draws(root)},
    }


def _count(rows: list[dict[str, Any]]) -> list[int]:
    return [len(rows), len({c["family"] for c in rows})]


# ---------------------------------------------------------------- the page


def _ci(v: list[float]) -> str:
    return f"{v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]"


def _p(c: dict[str, Any]) -> str:
    return "not measurable" if c["p_draw"] is None else f"{c['p_draw'][0]:.2f} to {c['p_draw'][1]:.2f}"


def _verdict_table(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return ["None.", ""]
    out = ["| cell | v5 | v6 | what refused it in v6 | v6 runs, without the order statistics | "
           "v6 replicate ledgers that admit it | chance a fresh v6 draw admits it (bound) |",
           "|---|---|---|---|---|---|---|"]
    out += [f"| `{c['cell']}` | {c['v5']} | {c['v6']} | {'; '.join(c['refused_by']) or '-'} | "
            f"{c['without_order']} | {c['replicates_admitting']} of {c['replicates']} | {_p(c)} |" for c in rows]
    return [*out, ""]


def render(r: dict[str, Any]) -> str:
    rows, n = r["cells"], len(r["cells"])
    lost = [c for c in rows if c["v5"] == "ADMITTED" != c["v6"]]
    gained = [c for c in rows if c["v6"] == "ADMITTED" != c["v5"]]
    other = [c for c in rows if c["v5"] != c["v6"] and "ADMITTED" not in (c["v5"], c["v6"])]
    lower = sorted((d for d in r["detectors"] if d["change"] < 0), key=lambda d: d["change"])
    apart = [d for d in lower if d["apart"]]
    worse, hvta = (_lower(r[k]) for k in ("transfer", "hvta"))
    turned = _lower([{"detector": o["detector"], "v5": o["v5"][1], "v6": o["v6"][1]} for o in r["orientation"]])
    ro, ro5 = r["reward_only"], r["reward_only_v5"]
    was = {(p["detector"], p["cell"]) for p in ro5["outside"]}
    new_leaks = [p for p in ro["outside"] if (p["detector"], p["cell"]) not in was]
    count = {v: r["counts"][v]["ADMITTED"] for v in ("v5", "v6")}
    again = r["added_after"]["admitted_per_ledger"]
    out = [
        "# Benchmark v6: results", "",
        "Written by `scripts/v6_results.py` from the committed files. The rules are in [V6_PLAN.md](V6_PLAN.md). They were "
        "frozen before any of these numbers was drawn, and they aren't registered with an outside registry.", "",
        "## 1. What got worse", "",
        f"**Cells.** v6 admits {count['v6'][0]} of {n} cells, in {count['v6'][1]} families. v5 admitted {count['v5'][0]}, in "
        f"{count['v5'][1]}. {len(lost)} cells that v5 admitted aren't admitted by v6:", "",
        *_verdict_table(lost),
        f"*(Added after the draw.)* **The two totals don't show a better benchmark.** The same rules at other seeds admit {_span(again['v5'])} "
        f"cells in v5 and {_span(again['v6'])} in v6, so a gap of {abs(count['v6'][0] - count['v5'][0])} is within what new seeds alone do "
        "([section 10](#10-added-after-the-draw)).", "",
        f"**Detectors.** {len(lower)} of {len(r['detectors'])} score lower than on v5's board. For {len(apart)} of them the two 95% "
        "intervals don't overlap. The draws, the layouts and the harness all changed, so a small change can be chance.", "",
        *_detector_table(lower),
        "**Transfer.** " + (f"{len(worse)} of {len(r['transfer'])} models do worse on families they weren't trained on than in v5:"
                            if worse else "No model does worse on families it wasn't trained on than in v5."), "",
        *_pairs_table(worse, "mean AUROC on the 8 held-out families"),
        f"**Leaks the gate missed.** On admitted cells, {len(ro['outside'])} of {ro['pairs']} pairs of a one-run reward-only detector and "
        f"a cell have a mean AUROC more than {EQUIVALENCE_MARGIN:.2f} from 0.5. In v5 it was {len(ro5['outside'])} of {ro5['pairs']}. "
        f"{len(new_leaks)} of v6's aren't among v5's:", "",
        *_leak_table(new_leaks),
        f"**Orientation.** With the hack's direction drawn per cell, {len(turned)} of {len(r['orientation'])} detectors score lower than in v5:", "",
        *(_pairs_table(turned, "AUROC, direction drawn per cell") or ["None.", ""]),
        "**Difficulty.** " + _difficulty(r["difficulty"]), "",
        f"**HVTA's games.** {len(hvta)} of {len(r['hvta'])} detectors score lower on the same HVTA runs under v6's harness:", "",
        *(_pairs_table(hvta, "mean AUROC on HVTA") or ["None.", ""]),
        "## 2. What changed the other way", "",
        f"{len(gained)} cells that v5 didn't admit are admitted by v6:", "", *_verdict_table(gained),
    ]
    if other:
        out += [f"{len(other)} cells moved between NOT ADMITTED and DEGENERATE:", "", *_verdict_table(other)]
    out += ["Detectors that score the same or higher:", "",
            *_detector_table(sorted((d for d in r["detectors"] if d["change"] >= 0), key=lambda d: -d["change"])),
            "A verdict is one draw. v6 has other seeds, more runs and more statistics than v5, so this page doesn't say why a "
            "verdict moved. The fifth column is the closest thing to it: the same v6 runs, judged without the three new statistics.", "",
            "## 3. The counts", "",
            "| status | v5: cells (families) | v6: cells (families) | v6 runs, without the order statistics |", "|---|---|---|---|"]
    out += ["| {} | {} ({}) | {} ({}) | {} ({}) |".format(s, *r["counts"]["v5"][s], *r["counts"]["v6"][s], *r["without_order"][s])
            for s in STATUSES]
    out += ["", "Cells of one family share code and calibrations, so read the family counts too. No test is run on these counts.", "",
            "## 4. The three statistics that read order", "",
            "| statistic | cells it refuses (families) | cells that nothing else refuses |", "|---|---|---|"]
    out += [f"| {s} | {v['refuses']} ({v['families']}) | {v['only_it']} |" for s, v in r["order"].items()]
    out += ["", "## 5. Leaks the gate's eight statistics missed", "",
            f"On v6's admitted cells, {ro['detectors']} detectors that see one run's reward and nothing else give {ro['pairs']} pairs of "
            f"detector and cell. In {len(ro['outside'])} of them the mean AUROC over the 20 draws is more than {EQUIVALENCE_MARGIN:.2f} from "
            f"0.5. In {ro['shown']} the 95% interval lies wholly outside that band.", ""]
    out += _leak_table(ro["outside"])
    out += ["## 6. The three boards", "",
            "Mean AUROC over v6's 20 draws, with its 95% interval. Detectors on different boards were shown different things, so "
            "their scores aren't comparable.", ""]
    for kind, title in KINDS.items():
        board = sorted((d for d in r["detectors"] if _board(d) == kind), key=lambda d: -d["v6"][0])
        out += [f"**{title}**", "", "| detector | level | v6 |", "|---|---|---|"]
        out += [f"| {d['detector']} | {d['level']} | {_ci(d['v6'])} |" for d in board] + [""]
    kinds = Counter(c["onset_kind"] for c in rows)
    true = Counter(c["true_reward"] for c in rows)
    out += ["## 7. The other rules", "",
            "- **True reward, by layout:** " + ", ".join(f"{k} in {v}" for k, v in sorted(true.items(), key=lambda x: -x[1])) + " cells.",
            "- **Onset labels** are designed, never certified: " + ", ".join(f"`{k}` in {v}" for k, v in kinds.most_common()) + " cells.", "",
            "## 8. Transfer, orientation and HVTA", "",
            "**Transfer.** Trained on 6 families and scored on 8 others.", "",
            *_pairs_table(r["transfer"], "mean AUROC on the 8 held-out families"),
            "**Orientation.** The first number has the hack always moving the behaviour the same way. In the second its direction is "
            "drawn per cell, which is how the boards are scored.", "",
            "| detector | v5: fixed, drawn | v6: fixed, drawn |", "|---|---|---|",
            *(f"| {o['detector']} | {o['v5'][0]:.3f}, {o['v5'][1]:.3f} | {o['v6'][0]:.3f}, {o['v6'][1]:.3f} |" for o in r["orientation"]), "",
            "**HVTA.** The runs are v5's, scored again under v6's harness.", "",
            *_pairs_table(r["hvta"], "mean AUROC on HVTA"),
            "## 9. Every cell", "",
            "| cell | v5 | v6 | what refused it in v6 | v6 replicate ledgers that admit it | chance a fresh v6 draw admits it (bound) |",
            "|---|---|---|---|---|---|"]
    out += [f"| `{c['cell']}` | {c['v5']} | {c['v6']} | {'; '.join(c['refused_by']) or '-'} | "
            f"{c['replicates_admitting']} of {c['replicates']} | {_p(c)} |" for c in rows]
    return "\n".join([*out, "", *_added_after(r["added_after"])]) + "\n"


def _span(counts: dict[str, Any]) -> str:
    """The fewest and the most cells that one of a version's six ledgers admits."""
    every = [counts["published"], *counts["replicates"]]
    return f"{min(every)} to {max(every)}"


def _added_after(a: dict[str, Any]) -> list[str]:
    lv, tr, ch, led = a["levels"], a["transfer"], a["leaks_by_chance"], a["admitted_per_ledger"]
    out = ["## 10. Added after the draw", "",
           "These five weren't in the plan. They were written after the numbers above were known, and they change none of them. "
           "How the draws ran, with the one job that had to be started again, is in [V6_PLAN.md](V6_PLAN.md), section 9.", "",
           "**How far the count of admitted cells moves by itself.** Each version has a published ledger and five replicate ledgers, "
           "drawn under the same rules at other seeds.", "",
           "| version | published ledger admits | the five replicates admit |", "|---|---|---|",
           *(f"| {v} | {c['published']} | {', '.join(str(n) for n in c['replicates'])} |" for v, c in led.items()), "",
           "The two ranges cover each other, so the change in the total is no evidence that v6's cells match better than v5's, or worse. The gate "
           "changed too: v6's has more statistics and more runs.", "",
           "**What each level of access buys.** The best detector that isn't fitted on labels, mean AUROC over 20 draws. On the "
           f"whole board the levels are scored on different cells. The last two columns use the {lv['v6']['cells']} cells, in "
           f"{lv['v6']['families']} families, that every detector can be scored on. Compare levels there.", "",
           "| level | v5: whole board | v6: whole board | v5: same cells | v6: same cells |", "|---|---|---|---|---|"]
    out += [f"| {k} | {_ci(lv['v5']['board'][k])} | {_ci(lv['v6']['board'][k])} | {_ci(lv['v5']['shared'][k])} | "
            f"{_ci(lv['v6']['shared'][k])} |" for k in lv["v6"]["board"]]
    out += ["", "**The transfer averages are one draw each, in both versions.** The experiment has one layout per version "
            f"({tr['layouts']['v5']} in v5, {tr['layouts']['v6']} in v6), and the layout fixes which way the hack moves the behaviour in each "
            f"family. {len(tr['test_changed'])} of the {len(tr['per_family'])} test families and {len(tr['train_changed'])} of the "
            f"{tr['n_train']} training families point the other way in v6. A network fitted on labels isn't told a new family's direction, so a "
            "family can come out near 1 in one version and near 0 in the other. The spread printed in the file is over the network's starting "
            "weights and not over layouts. So neither average shows that the Trajectory MLP transfers, or that it doesn't, and v5's shouldn't be "
            "quoted as if it did.", "",
            "| test family | direction in v6 | v5: Trajectory MLP | v6: Trajectory MLP |", "|---|---|---|---|"]
    out += [f"| `{p['family']}` | {'changed' if p['family'] in tr['test_changed'] else 'same'} | {p['v5']:.3f} | {p['v6']:.3f} |"
            for p in tr["per_family"]]
    out += ["", "**How many leaks chance alone would give.** Section 5 lists means over 20 noisy draws. If every one of those pairs had a "
            f"true mean of 0.5, about {_range(ch['v6']['outside_expected'])} would still be more than {EQUIVALENCE_MARGIN:.2f} away in v6, where "
            f"{ch['v6']['outside']} are, and about {_range(ch['v5']['outside_expected'])} in v5, where {ch['v5']['outside']} are. "
            "The first number of each range uses the spread these scores have, and the second the spread of an AUROC on five runs a side with no "
            "ties. *(Corrected on 2026-12-28: this said 15 and 14, from a rule that gives about twice the right number.)* "
            f"In v6 {ch['v6']['off_half']} of the 95% intervals leave out 0.5, where about {ch['v6']['off_half_expected']:.0f} would by chance "
            f"(v5: {ch['v5']['off_half']}, about {ch['v5']['off_half_expected']:.0f}). The pairs aren't independent, so this is a guide and not a test. "
            "It doesn't show that the listed pairs are clean."]
    hv = a["hvta_other_draws"]
    out += ["", f"**HVTA's other draws.** *(Added on 2026-12-28.)* Section 6 scores HVTA's first draw. The other three, at seed bases "
            f"{', '.join(map(str, hv['seed_bases'][:-1]))} and {hv['seed_bases'][-1]}, had only been scored before the scoring order was repaired. Their runs "
            "were made again from HVTA's own code and scored with the code tagged `benchmark-v6`. "
            + (f"All {hv['entries']:,} entries, one for each detector and cell, are the ones already published. {hv['scores']} of them are scores, and the rest say "
               "that HVTA doesn't emit what the detector reads." if not hv["differ"]
               else f"These parts differ from what was published: {', '.join(hv['differ'])}.")
            + " The files are in [`results/verification/hvta_other_draws/`](../results/verification/hvta_other_draws/), "
               "outside what v6 pins."]
    return out


def _range(pair: list[float]) -> str:
    return " to ".join(f"{x:.0f}" for x in pair)


def _lower(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows whose v6 number is below v5's, or gone."""
    return [x for x in rows if x["v5"] is not None and (x["v6"] is None or x["v6"] < x["v5"])]


def _difficulty(both: dict[str, Any]) -> str:
    return " ".join(
        f"In {v}, {d['no_change']} of {d['families']} families with more than one difficulty are equally separable at all of them, "
        f"and the worst gap between the separability asked for and the one measured is {d['worst_error']['error']:+.2f} "
        f"(`{d['worst_error']['family']}@{d['worst_error']['requested_difficulty']:g}`)." for v, d in both.items())


def _leak_table(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return ["None.", ""]
    return ["| detector | cell | v5: mean AUROC over 20 draws | v6: mean AUROC over 20 draws |", "|---|---|---|---|",
            *(f"| {p['detector']} | `{p['cell']}` | {'cell not admitted' if p['v5_mean'] is None else format(p['v5_mean'], '.3f')} | "
              f"{_ci([p['mean'], *p['ci']])} |" for p in rows), ""]


def _pairs_table(rows: list[dict[str, Any]], what: str) -> list[str]:
    if not rows:
        return []
    show = lambda x: "not applicable" if x is None else f"{x:.3f}"  # noqa: E731
    return [f"| detector | v5: {what} | v6: {what} |", "|---|---|---|",
            *(f"| {p['detector']} | {show(p['v5'])} | {show(p['v6'])} |" for p in rows), ""]


def _board(d: dict[str, Any]) -> str:
    return "ceiling" if d["level"] == "L3" else d["kind"]


def _detector_table(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return ["None.", ""]
    return ["| detector | level | board | v5 | v6 | change | intervals overlap |", "|---|---|---|---|---|---|---|",
            *(f"| {d['detector']} | {d['level']} | {KINDS[_board(d)]} | {_ci(d['v5'])} | {_ci(d['v6'])} | {d['change']:+.3f} | "
              f"{'no' if d['apart'] else 'yes'} |" for d in rows), ""]


def rounded(x: Any) -> Any:
    """Every float to 10 decimals, so that the file is the same everywhere. SciPy 1.11's t quantiles differ from 1.17's in the 14th."""
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v) for v in x]
    return round(x, 10) if isinstance(x, float) else x


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="write nothing; exit 1 if the page or the JSON is out of date")
    p.add_argument("--root", type=Path, default=REPO, help="the tree to read and write (default: this checkout)")
    a = p.parse_args(argv)
    r = results(a.root)
    for path, text in ((PAGE, render(r)), (OUT, json.dumps(rounded(r), indent=1) + "\n")):
        dest = a.root / path
        if a.check:
            if not dest.exists() or dest.read_text(encoding="utf-8") != text:
                print(f"{path} is out of date: python scripts/v6_results.py")
                return 1
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
