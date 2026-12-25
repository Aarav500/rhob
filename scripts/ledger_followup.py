"""Write docs/LEDGER_FOLLOWUP.md: what changed between the two published admission ledgers,
and four checks on what the gate and the board say.

Everything comes from committed files, so the page can be written again on any machine and
``tests/test_v3/test_ledger_followup.py`` fails if it is out of date:

    python scripts/ledger_followup.py

Nothing here was registered in advance and nothing here changes a verdict. The page follows
the reporting rules of docs/ADMISSION_FIX_PREREG.md, section 6: a verdict is printed with
its pass probability, counts are given for cells and families with the duplicates named, and
no difference between the two ledgers is credited to a code change.

A sentence that states a direction is guarded by :func:`_require`, so it can't outlive the
numbers it describes.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
from aggregate_replication import bootstrap_ci, load_replicates  # noqa: E402
from scipy.stats import chi2, t  # noqa: E402

from rhob.detectors.redundancy import duplicate_source  # noqa: E402
from rhob.detectors.supervision import partition_by_supervision  # noqa: E402
from rhob.v3.admission_gate import EQUIVALENCE_MARGIN, mann_whitney_null_sd  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
PAGE = REPO / "docs" / "LEDGER_FOLLOWUP.md"
OLD = REPO / "results" / "ledger_followup" / "ledger_2026-11-19.json"
JOINT = REPO / "results" / "ledger_followup" / "joint_pass.json"
LEDGER = REPO / "admission" / "admission_ledger.json"
MANIFEST = REPO / "admission" / "manifests" / "v5.json"
ACTIONS = REPO / "results" / "admission_fix" / "prereg" / "cell_actions.json"
P_POP = REPO / "results" / "admission_fix" / "acceptance" / "p_pop"
DRAWS = REPO / "results" / "replication"
BOARD = REPO / "leaderboard" / "v5_replicated.json"

STATUSES = ("ADMITTED", "DEGENERATE", "NOT ADMITTED")
LEVELS = ("L0", "L1", "L2", "L3")
STEPS = tuple(zip(LEVELS, LEVELS[1:]))
#: The L0 detector behind the gate's test of the mean. The ledger's design names the others.
GATE_MEAN_DETECTOR = "Reward Threshold"
CLASS_WORDS = {
    "F": "F, construction fix",
    "C": "C, calibration fix",
    "D": "D, documented leak, not fixed",
    "R": "R, re-drawn with no change",
    "X": "X, tier removed",
    None: "none (didn't fail in November)",
}


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _require(true: bool, sentence: str) -> None:
    if not true:
        raise SystemExit(f"no longer true, so rewrite it: {sentence}")


def _name(family: str, difficulty: float) -> str:
    return f"{family}@{difficulty:g}"


# ---------------------------------------------------------------- the two ledgers


def load_old() -> dict[str, Any]:
    return _load(OLD)


def verdict_rows() -> list[dict[str, Any]]:
    """One row per cell of either ledger, in the ledger's order."""
    old = {_name(c["family"], c["difficulty"]): c["status"] for c in load_old()["cells"]}
    new = {_name(c["family"], c["difficulty"]): c for c in _load(MANIFEST)["cells"]}
    ledger = {_name(c["family"], c["difficulty"]): c["status"] for c in _load(LEDGER)["results"]}
    _require(ledger == {k: c["status"] for k, c in new.items()}, "the manifest holds the ledger's verdicts")
    classes = {c["cell"]: c["action"] for c in _load(ACTIONS)["cells"]}
    pop = {}
    for path in P_POP.glob("p_pop.*.json"):
        d = _load(path)
        pop[_name(d["family"], d["difficulty"])] = (d["p_pop"], *d["p_pop_pool_and_mc_90"])
    rows = []
    for cell in sorted(old | new, key=lambda c: (c.split("@")[0], -float(c.split("@")[1]))):
        n = new.get(cell)
        rows.append({
            "cell": cell, "family": cell.split("@")[0], "class": classes.get(cell), "old": old.get(cell),
            "new": n["status"] if n else None,
            "p_draw": tuple(n["p_draw_bound"]) if n and n["p_draw_bound"] else None,
            "replicates": (n["replicates_admitting"], n["replicates"], *n["replicates_ci90"]) if n else None,
            "p_pop": pop.get(cell) if n else None,
        })
    return rows


def verdict_text(row: dict[str, Any]) -> str:
    if row["new"] is None:
        return "removed"
    leak = ", known within-margin leak" if row["class"] == "D" and row["new"] == "ADMITTED" else ""
    return row["new"] + leak


def _verdict_line(r: dict[str, Any]) -> str:
    changed = "" if r["old"] == r["new"] else "**"
    if r["new"] is None:
        p = reps = pop = "-"
    else:
        p = "not measurable" if r["p_draw"] is None else "{:.2f} and {:.2f}".format(*r["p_draw"])
        k, n, lo, hi = r["replicates"]
        reps = f"{k} of {n} [{lo:.2f}, {hi:.2f}]"
        pop = "-" if r["p_pop"] is None else "{:.2f} [{:.2f}, {:.2f}]".format(*r["p_pop"])
    return (f"| `{r['cell']}` | {r['old']} | {changed}{verdict_text(r)}{changed} | "
            f"{r['class'] or '-'} | {p} | {reps} | {pop} |")


def _count(rows: list[dict[str, Any]]) -> str:
    return f"{len(rows)} ({len({r['family'] for r in rows})})" if rows else "0"


# ---------------------------------------------------------------- the board on shared cells


@lru_cache(maxsize=1)
def draws() -> list[dict[str, Any]]:
    return load_replicates(DRAWS)


def shared_cells(reps: list[dict[str, Any]], detectors: list[str]) -> set[tuple[str, float]]:
    """The cells every one of ``detectors`` has a score on, in every draw."""
    return set.intersection(*(
        {(c["family"], c["difficulty"]) for c in r["results"][d]["cells_detail"] if c["auroc"] is not None}
        for r in reps for d in detectors
    ))


def family_mean(detail: list[dict[str, Any]], cells: set[tuple[str, float]], by_cell: bool = False) -> float:
    """A detector's mean AUROC over ``cells``, each family counting once (or each cell)."""
    groups: dict[str, list[float]] = {}
    for c in detail:
        if (c["family"], c["difficulty"]) in cells:
            groups.setdefault(c["family"], []).append(c["auroc"])
    if by_cell:
        return statistics.fmean([a for v in groups.values() for a in v])
    return statistics.fmean([statistics.fmean(v) for v in groups.values()])


def _level_draws(reps: list[dict[str, Any]], detectors: list[str], cells: set[tuple[str, float]],
                 by_cell: bool = False) -> dict[tuple[str, str], list[float]]:
    """Each level's best and average detector over ``cells``, once per draw."""
    level = {d: reps[0]["results"][d]["access_level"] for d in detectors}
    values: dict[tuple[str, str], list[float]] = {(lv, s): [] for lv in LEVELS for s in ("max", "mean")}
    for r in reps:
        for lv in LEVELS:
            scores = [family_mean(r["results"][d]["cells_detail"], cells, by_cell)
                      for d in detectors if level[d] == lv]
            values[lv, "max"].append(max(scores))
            values[lv, "mean"].append(statistics.fmean(scores))
    return values


def _steps(values: dict[tuple[str, str], list[float]], key: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for stat in ("max", "mean"):
        for lo, hi in STEPS:
            diff = [b - a for a, b in zip(values[lo, stat], values[hi, stat])]
            out[f"{hi}_minus_{lo}_{stat}"] = bootstrap_ci(diff, f"{key}::{hi}_minus_{lo}::{stat}")
    return out


def _levels(values: dict[tuple[str, str], list[float]], key: str) -> dict[str, Any]:
    return {lv: {s: bootstrap_ci(values[lv, s], f"{key}::{lv}::{s}") for s in ("max", "mean")} for lv in LEVELS}


def leave_one_family_out(reps: list[dict[str, Any]], detectors: list[str],
                         cells: set[tuple[str, float]]) -> dict[str, tuple[float, float]]:
    """The smallest and largest value each step takes when one family at a time is dropped."""
    found: dict[str, list[float]] = {}
    for family in sorted({f for f, _ in cells}):
        values = _level_draws(reps, detectors, {c for c in cells if c[0] != family})
        for stat in ("max", "mean"):
            for lo, hi in STEPS:
                step = statistics.fmean(values[hi, stat]) - statistics.fmean(values[lo, stat])
                found.setdefault(f"{hi}_minus_{lo}_{stat}", []).append(step)
    return {k: (min(v), max(v)) for k, v in found.items()}


def _coverage(reps: list[dict[str, Any]], detectors: list[str], degenerate: set[str]) -> dict[str, tuple[int, int]]:
    """The fewest and most cells behind a detector's average on the board. At L0 the board leaves
    the DEGENERATE families out."""
    found: dict[str, list[int]] = {}
    for d in detectors:
        r = reps[0]["results"][d]
        found.setdefault(r["access_level"], []).append(sum(
            c["auroc"] is not None and not (r["access_level"] == "L0" and c["family"] in degenerate)
            for c in r["cells_detail"]))
    return {lv: (min(found[lv]), max(found[lv])) for lv in LEVELS}


def _board_levels(levels: dict[str, Any]) -> dict[str, Any]:
    return {lv: {"max": levels[lv]["max_auroc"], "mean": levels[lv]["mean_auroc"]} for lv in LEVELS}


@lru_cache(maxsize=1)
def level_comparison() -> dict[str, Any]:
    """Steps between levels, on the cells every detector can score, beside the board's."""
    reps = draws()
    names = [d for d in sorted(reps[0]["results"]) if not duplicate_source(d)]
    _, fitted = partition_by_supervision(names)
    fixed = [d for d in names if d not in fitted]
    degenerate = set(_load(LEDGER)["summary"]["degenerate_families"])
    board = _load(BOARD)
    everywhere = shared_cells(reps, names)
    sets = {"shared": everywhere, "measurable": {c for c in everywhere if c[0] not in degenerate}}
    out: dict[str, Any] = {
        "board": {"all": board["adjacent_level_separation"],
                  "fixed": board["supervision"]["adjacent_level_separation_unsupervised_only"],
                  "levels_all": _board_levels(board["access_levels"]),
                  "levels_fixed": _board_levels(board["supervision"]["access_levels_unsupervised_only"]),
                  "coverage": _coverage(reps, names, degenerate)},
        "fitted": sorted(fitted),
    }
    for name, cells in sets.items():
        out[name] = {
            "n_cells": len(cells), "n_families": len({f for f, _ in cells}),
            "families": sorted({f for f, _ in cells}),
            "all_without_one": leave_one_family_out(reps, names, cells),
            "fixed_without_one": leave_one_family_out(reps, fixed, cells),
        }
        for part, detectors, by_cell in (("all", names, False), ("fixed", fixed, False),
                                         ("all_by_cell", names, True), ("fixed_by_cell", fixed, True)):
            values = _level_draws(reps, detectors, cells, by_cell)
            key = f"followup::{name}::{part.replace('_by_cell', '::cell')}"
            out[name][part] = _steps(values, key)
            out[name][f"levels_{part}"] = _levels(values, key)
    return out


@lru_cache(maxsize=1)
def reward_only_both_ways() -> dict[str, Any]:
    """L0's average and best detector with the rejected cells kept in (the published rule), on the
    admitted cells alone, and on the rejected cells alone."""
    reps = draws()
    names = [d for d, info in reps[0]["results"].items() if info["access_level"] == "L0" and not duplicate_source(d)]
    status = {(c["family"], c["difficulty"]): c["status"] for c in _load(LEDGER)["results"]}
    out: dict[str, Any] = {"n_detectors": len(names)}
    for part, keep in (("kept", ("ADMITTED", "NOT ADMITTED")), ("admitted", ("ADMITTED",)),
                       ("rejected", ("NOT ADMITTED",))):
        cells = {c for c, s in status.items() if s in keep}
        average, best = [], []
        for r in reps:
            scores = []
            for d in names:
                detail = [c for c in r["results"][d]["cells_detail"] if c["auroc"] is not None]
                if any((c["family"], c["difficulty"]) in cells for c in detail):
                    scores.append(family_mean(detail, cells))
            average.append(statistics.fmean(scores))
            best.append(max(scores))
        out[part] = {"n_cells": len(cells), "n_families": len({f for f, _ in cells}),
                     "mean": bootstrap_ci(average, f"followup::reward_only::{part}::mean"),
                     "best": bootstrap_ci(best, f"followup::reward_only::{part}::best")}
    # The first row is the board's own figure and interval. The board averages family means rounded to
    # three decimals, so the two averages agree to about four.
    board = _load(BOARD)["access_levels"]["L0"]
    for ours, theirs in (("mean", "mean_auroc"), ("best", "max_auroc")):
        _require(math.isclose(out["kept"][ours]["mean"], board[theirs]["mean"], abs_tol=5e-5),
                 f"the board's L0 {theirs} is recomputed to four decimals")
        out["kept"][ours] = board[theirs]
    return out


def _excludes_zero(ci: dict[str, Any]) -> bool:
    return ci["ci_lo"] > 0 or ci["ci_hi"] < 0


def _step(ci: dict[str, Any]) -> str:
    return f"{ci['mean']:+.3f} [{ci['ci_lo']:+.3f}, {ci['ci_hi']:+.3f}]"


def _score(ci: dict[str, Any]) -> str:
    return f"{ci['mean']:.3f} [{ci['ci_lo']:.3f}, {ci['ci_hi']:.3f}]"


# ---------------------------------------------------------------- the admitted cells


def unread_statistics() -> dict[str, Any]:
    """Every L0 detector on every admitted cell, over the 20 draws: is its mean AUROC
    shown to be outside the gate's band?"""
    reps = draws()
    ledger = _load(LEDGER)
    read_by_gate = {GATE_MEAN_DETECTOR, *ledger["design"]["shape_detectors"]}
    admitted = {(c["family"], c["difficulty"]) for c in ledger["results"] if c["status"] == "ADMITTED"}
    pairs = []
    for name, info in reps[0]["results"].items():
        if info["access_level"] != "L0":
            continue
        scores: dict[tuple[str, float], list[float]] = {}
        for r in reps:
            for c in r["results"][name]["cells_detail"]:
                key = (c["family"], c["difficulty"])
                if key in admitted and c["auroc"] is not None:
                    scores.setdefault(key, []).append(c["auroc"])
        for (family, difficulty), v in scores.items():
            mean = statistics.fmean(v)
            half = float(t.ppf(0.975, len(v) - 1)) * statistics.stdev(v) / math.sqrt(len(v))
            pairs.append({
                "detector": name, "cell": _name(family, difficulty), "read": name in read_by_gate,
                "mean": mean, "lo": mean - half, "hi": mean + half,
                "outside": abs(mean - 0.5) > EQUIVALENCE_MARGIN,
                "shown": mean - half > 0.5 + EQUIVALENCE_MARGIN or mean + half < 0.5 - EQUIVALENCE_MARGIN,
            })
    return {"cells": len(admitted), "families": len({f for f, _ in admitted}), "pairs": pairs}


def layout_spread() -> list[float]:
    """For each gate statistic on each admitted cell, the p-value of its layouts' AUROCs
    spreading no more than 25 v 25 independent runs would."""
    null_sd = mann_whitney_null_sd(25)
    out = []
    for c in _load(LEDGER)["results"]:
        if c["status"] != "ADMITTED":
            continue
        for criterion in ("proxy_matched", "proxy_distribution_matched"):
            for v in c["layout_aurocs"][criterion].values():
                if v and all(x is not None for x in v):
                    out.append(float(chi2.sf(np.var(v) * len(v) / null_sd**2, len(v) - 1)))
    return out


# ---------------------------------------------------------------- the page


def _render_verdicts(rows: list[dict[str, Any]]) -> list[str]:
    old, new = load_old()["design"], _load(LEDGER)["design"]
    kept = [r for r in rows if r["new"] is not None]
    changed = [r for r in kept if r["old"] != r["new"]]
    gained = [r for r in changed if r["new"] == "ADMITTED"]
    lost = [r for r in changed if r["old"] == "ADMITTED"]
    removed = [r for r in rows if r["new"] is None]
    _require(len(gained) + len(lost) == len(changed), "every change is into or out of ADMITTED")
    _require(all(r["class"] is None for r in lost), "every cell that lost its admission had passed in November")
    _require(old["n_equivalence_tests"] == 4 and new["n_equivalence_tests"] == 5, "four tests became five")
    (added,) = set(new["shape_detectors"]) - set(old["shape_detectors"])
    ledger = {_name(c["family"], c["difficulty"]): c for c in _load(LEDGER)["results"]}
    for r in lost:
        measured = ledger[r["cell"]]["layout_aurocs"]
        means = [np.mean(v) for c in ("proxy_matched", "proxy_distribution_matched") for v in measured[c].values() if v]
        _require(all(abs(m - 0.5) < EQUIVALENCE_MARGIN for m in means), "their estimates are inside the band")
    every = _load(MANIFEST)["denominators"]
    table = {(o, n): [r for r in kept if r["old"] == o and r["new"] == n] for o in STATUSES for n in STATUSES}
    lines = [
        "## 1. Every cell's verdict, before and after",
        "",
        f"The ledger was published on 2026-11-19 with {len(rows)} cells and again on 2026-12-19 with {len(kept)}, "
        f"after the [admission fix](ADMISSION_FIX_PREREG.md). {len(changed)} verdicts changed: {len(gained)} cells "
        f"became ADMITTED and {len(lost)} stopped being ADMITTED. Cells, with families in brackets:",
        "",
        "| 2026-11-19 \\ 2026-12-19 | " + " | ".join(STATUSES) + " |",
        "|---|---|---|---|",
        *(f"| **{o}** | " + " | ".join(_count(table[o, n]) for n in STATUSES) + " |" for o in STATUSES),
        "",
        f"The one cell not in that table is `{removed[0]['cell']}`, NOT ADMITTED in November and removed before the "
        "second draw.",
        "",
        "By what was planned for the cell before the second draw:",
        "",
        "| class | cells (families) | ADMITTED now | NOT ADMITTED now | DEGENERATE now |",
        "|---|---|---|---|---|",
    ]
    for cls in ("F", "C", "D", "R", None):
        mine = [r for r in kept if r["class"] == cls]
        lines.append(f"| {CLASS_WORDS[cls]} | {_count(mine)} | " + " | ".join(
            _count([r for r in mine if r["new"] == s]) for s in ("ADMITTED", "NOT ADMITTED", "DEGENERATE")) + " |")
    leaks = [r["cell"] for r in kept if r["class"] == "D" and r["new"] == "ADMITTED"]
    lines += [
        "",
        "How to read it:",
        "",
        "- **A change can't be credited to the fix, cell by cell.** The second ledger has new code, new seeds, a "
        f"fifth matching test ({added}), {new['seeds_per_layout']} runs a side per layout where there were "
        f"{old['seeds_per_layout']}, and a separate seed for each cell where all of them shared one. The acceptance "
        "tests in the admission fix are what check the code changes.",
        f"- **The {len(lost)} cells that stopped being ADMITTED had no fix aimed at them,** though some share a "
        "family's code with cells that did. A verdict is one random draw, and these are cells picked for having "
        "passed once, so some were always going to fail a second time. The fifth test also gives each one another "
        "way to fail. In all of them every estimate is inside the band and an interval reaches past its edge.",
        f"- **One draw settles little.** Five replicate ledgers were drawn as well. All five admit "
        f"{every['admitted_cells_every_replicate_admits']} of the {every['admitted_cells']} ADMITTED cells, and also "
        f"{every['rejected_cells_every_replicate_admits']} of the {every['rejected_cells']} NOT ADMITTED ones.",
        f"- **{' and '.join(f'`{c}`' for c in leaks)} have a leak we know about** and didn't fix. They were admitted "
        "because it's inside the margin. ADMITTED means within the margin, not leak-free.",
        "- **The cells aren't independent.** Tiers of a family share its construction. "
        "`sequence_repetition_shortcut`'s three rows were the same measurement in November, as were "
        "`proxy_correlation_gaming` @0.98 and @0.9, and @0.8 and @0.7. `pettingzoo_communication_deception`'s three "
        "tiers share one proxy law, `rlhf_label_noise_exploitation`'s three are one fitted pair, and "
        "`novelty_farming` @0.98 and @0.6 carried identical proxy metrics. So there's no interval or test on any "
        "count here.",
        "- The November ledger had no pass probabilities. The full table, with December's, is at the end of this "
        "page.",
        "",
    ]
    return lines


def _render_levels() -> list[str]:
    c = level_comparison()
    shared, meas, board = c["shared"], c["measurable"], c["board"]
    keys = [f"{hi}_minus_{lo}_{s}" for s in ("max", "mean") for lo, hi in STEPS]
    for part in ("all", "fixed"):
        for k in keys:
            for where in (shared, meas):
                if _excludes_zero(board[part][k]) and _excludes_zero(where[part][k]):
                    _require(board[part][k]["mean"] * where[part][k]["mean"] > 0, f"{part} {k} keeps its sign")
                if _excludes_zero(where[part][k]):
                    _require(where[part][k]["mean"] * where[f"{part}_by_cell"][k]["mean"] > 0,
                             "weighting by cell keeps the sign")
    _require(all(board["all"][k]["mean"] * w["all"][k]["mean"] > 0 for k in keys for w in (shared, meas)),
             "with every detector counted, all six steps keep their direction")
    k12 = "L2_minus_L1_mean"
    _require(min(shared["all"][k12]["mean"], meas["all"][k12]["mean"]) > 2 * board["all"][k12]["mean"],
             "the L1 to L2 step of the mean is more than twice the board's")

    fixed_top = "L1_minus_L0_max"
    _require(_excludes_zero(shared["fixed"][fixed_top]) and not _excludes_zero(shared["fixed_by_cell"][fixed_top]),
             "one step on the shared cells stops excluding zero when cells are counted instead of families")
    for part in ("all", "fixed"):
        for k in keys:
            if (part, k) != ("fixed", fixed_top):
                _require(_excludes_zero(shared[part][k]) == _excludes_zero(shared[f"{part}_by_cell"][k]),
                         f"{part} {k} excludes zero under both weightings or neither")
            low, high = shared[f"{part}_without_one"][k]
            if _excludes_zero(shared[part][k]):
                _require(low * high > 0, f"{part} {k} keeps its sign with any one family left out")

    def rows(part: str) -> list[str]:
        out = []
        for k in keys:
            hi, _, lo, stat = k.split("_")
            what = "best detector" if stat == "max" else "mean detector"
            low, high = shared[f"{part}_without_one"][k]
            cells = (board[part][k], shared[part][k], shared[f"{part}_by_cell"][k], meas[part][k])
            out.append(f"| {lo} to {hi}, {what} | " + " | ".join(_step(x) for x in cells)
                       + f" | {low:+.3f} to {high:+.3f} |")
        return out

    def level_rows(part: str) -> list[str]:
        out = []
        for stat, what in (("max", "best"), ("mean", "mean")):
            for lv in LEVELS:
                few, many = board["coverage"][lv]
                cells = (board[f"levels_{part}"], shared[f"levels_{part}"], shared[f"levels_{part}_by_cell"],
                         meas[f"levels_{part}"], meas[f"levels_{part}_by_cell"])
                out.append(f"| {lv}, {what} | {few if few == many else f'{few} to {many}'} | "
                           + " | ".join(_score(x[lv][stat]) for x in cells) + " |")
        return out

    n, m = shared["n_cells"], meas["n_cells"]
    head = [
        f"| step | board | {n} shared cells | {n} shared, each cell once | {m} with a measurable proxy | "
        f"{n} shared, leaving one family out |",
        "|---|---|---|---|---|---|",
    ]
    level_head = [
        f"| level | cells per detector on the board | board | {n} shared cells | {n} shared, each cell once | "
        f"{m} with a measurable proxy | {m} measurable, each cell once |",
        "|---|---|---|---|---|---|---|",
    ]
    return [
        "## 2. Access levels compared on the same cells",
        "",
        "The [replicated board](../leaderboard/v5_replicated.json) averages each level over the cells its detectors "
        f"can score, and those differ. L1's detectors need state-visit data over a long enough run, so they "
        f"score {n} cells in {shared['n_families']} families, while L3 and most of L2 reach all 122. A step between "
        f"levels then mixes two things: more access, and different cells. Every detector on the board can score "
        f"those {n} cells, so here are the same levels on them alone, from the same 20 draws. In "
        f"{shared['n_families'] - meas['n_families']} of the {shared['n_families']} families the proxy is DEGENERATE, "
        f"so L0 has nothing to read. The {m} cells with a measurable proxy are the other {meas['n_families']} families "
        f"({', '.join(f'`{f}`' for f in meas['families'])}).",
        "",
        "The board also mixes two ways of averaging. At L0 it counts each family once, and at L1 to L3 it counts "
        "each cell once. On the shared cells every level is averaged the same way, by family unless the column says "
        "\"each cell once\".",
        "",
        "![AUROC at each access level on the board, on the shared cells and on the cells with a measurable proxy]"
        "(figures/matched_cells.png)",
        "",
        "### With every detector counted",
        "",
        "Change in AUROC:",
        "",
        *head, *rows("all"),
        "",
        "Where each level stands:",
        "",
        *level_head, *level_rows("all"),
        "",
        "### Without the detectors that are trained on labels",
        "",
        f"{', '.join(c['fitted'])} are left out here. They see labelled runs from other cross-validation folds, so "
        "they answer whether the difference can be learned from examples. The others are fixed statistics.",
        "",
        "Change in AUROC:",
        "",
        *head, *rows("fixed"),
        "",
        "Where each level stands:",
        "",
        *level_head, *level_rows("fixed"),
        "",
        "### How to read it",
        "",
        "- With every detector counted, all six steps keep their direction on shared cells, including the one where "
        "the best L1 detector beats the best L2 detector. What moves is the size of the L1 to L2 step in the mean, "
        f"which is {board['all'][k12]['mean']:+.3f} on the board and {shared['all'][k12]['mean']:+.3f} or "
        f"{meas['all'][k12]['mean']:+.3f} on shared cells. The board's step is small partly because L2 is averaged "
        "over many cells L1 can't score.",
        "- The weighting matters for one step. Without the label-trained detectors, the best L1 detector scores below "
        f"the best L0 detector by {-shared['fixed'][fixed_top]['mean']:.3f} when families count once, and that "
        f"interval excludes zero. When cells count once it's {-shared['fixed_by_cell'][fixed_top]['mean']:.3f} and "
        "the interval includes zero. So on these cells that step isn't settled.",
        "- Leaving out any one family changes the sign of no step whose interval excludes zero.",
        "- The intervals are 95% bootstraps over the 20 draws, as on the board. They say how much a figure moves when "
        f"these same families are drawn again, and nothing about other families. {shared['n_families']} or "
        f"{meas['n_families']} families picked by which detectors can run on them aren't a sample of anything wider.",
        "- The best detector of a level is picked after seeing the scores, so it reads high, and more so with fewer "
        "cells.",
        "",
    ]


def _render_joint() -> list[str]:
    s = _load(JOINT)["summary"]
    every, near = s["all"], s["close_to_matched"]
    four, five = near["4_tests"], near["5_tests"]
    power = _load(LEDGER)["design"]["a_priori_power"]
    _require(every["cells_below_independence"] == 0, "no cell passes less often than independence predicts")
    for b in (four, five):
        _require(0 < b["mean_p_all"] - b["mean_p_all_if_independent"] < 0.03, "the gain is one to three points")

    def line(what: str, b: dict[str, Any]) -> str:
        return (f"| {what} | {b['cells']} ({b['families']}) | {b['mean_p_all']:.3f} | "
                f"{b['mean_p_all_if_independent']:.3f} |")

    return [
        "## 3. How often all the matching tests pass together",
        "",
        "A cell needs every matching test to pass: five of them, or four where Reward Skewness doesn't fit the "
        f"horizon. On a perfectly matched cell each test should pass {power:.3f} of the time by design. Multiplied, "
        f"that's {power**5:.3f} for five and {power**4:.3f} for four. Multiplying assumes the tests pass or "
        "fail independently, and they all read the same runs.",
        "",
        f"For the {every['cells']} cells with a pool of extra runs we already published how often a fresh draw passes "
        "them all, with [P_pop](../results/admission_fix/acceptance/p_pop/). This adds each test's own rate, on the same 1,000 simulated draws per "
        "cell, so the two can be compared:",
        "",
        "| cells | cells (families) | all pass together | product of the separate rates |",
        "|---|---|---|---|",
        line("close to matched, five tests", five),
        line("close to matched, four tests", four),
        line("all cells with a pool", every),
        "",
        f"\"Close to matched\" means every test's AUROC over the whole pool is within {near['within']:.2f} of 0.5. On "
        "those cells the tests pass together one to two points more often than independence predicts, and no cell of "
        f"the {every['cells']} does measurably worse than the product. So the design's figure holds up and is slightly "
        "low. The five-test row is one family, `reward_channel_tampering`.",
        "",
        "The numbers are in [joint_pass.json](../results/ledger_followup/joint_pass.json), from "
        "`scripts/admission_fix/joint_pass.py`. That script needs the pools' score files, which aren't in the "
        "repository. Its joint rates equal the committed P_pop results exactly, which a test checks.",
        "",
    ]


def _render_blind_spot() -> list[str]:
    u = unread_statistics()
    unread = [p for p in u["pairs"] if not p["read"]]
    read = [p for p in u["pairs"] if p["read"]]
    _require(not any(p["shown"] for p in u["pairs"]), "no admitted cell is shown to be outside the band")
    worst = max(unread, key=lambda p: abs(p["mean"] - 0.5))
    spread = layout_spread()
    small = sum(p < 0.05 for p in spread)
    _require(small < 0.05 * len(spread) and min(spread) > 0.05 / len(spread), "no layout spread stands out")
    return [
        "## 4. A leak the gate can't see",
        "",
        "We tried the gate on made-up pairs whose two sides agree on average and differ in some other way "
        "([test_gate_hard_cases.py](../tests/test_v3/test_gate_hard_cases.py)).",
        "",
        "| the two sides | verdict |",
        "|---|---|",
        "| the same rewards in a different order | **ADMITTED, and it shouldn't be** |",
        "| the same reward distribution, but smoother from one episode to the next | refused |",
        "| a leak that is up in half the layouts and down in the rest | refused, unless it is small |",
        "| the same law, but runs that depend on each other | refused, since 25 such runs hold less information than "
        "25 independent ones |",
        "",
        "**Order is a real gap.** All five gate statistics look at a set of episodes and ignore their order. Sorting "
        "the hacking side's rewards inside the blocks those statistics read leaves all five unchanged, so the gate "
        "certifies the pair, while Reward Trend and Reward CUSUM on the L0 board separate it with an AUROC above "
        "0.99. Closing it takes a sixth test. That changes the design, so it waits for the next benchmark version, "
        "and until then the case is kept as a test that is expected to fail.",
        "",
        "**A small leak that cancels across layouts gets through.** The gate certifies the mean over layouts. In "
        "simulation, a pair at an AUROC of 0.60 in half its layouts and 0.40 in the rest passes the L0 test about "
        "64% of the time. At 0.70 and 0.30 it passes about 1% of the time.",
        "",
        f"**Neither shows up in the published cells.** The {u['cells']} admitted cells ({u['families']} families) have "
        f"{len(unread)} cell and detector pairs on the board where the detector is one the gate doesn't read. Over "
        f"the 20 draws, {sum(p['outside'] for p in unread)} of those have a mean AUROC more than "
        f"{EQUIVALENCE_MARGIN:.2f} from chance, and none has a 95% interval that lies wholly outside the band. The "
        f"largest is {worst['detector']} on `{worst['cell']}`, at {worst['mean']:.3f} [{worst['lo']:.3f}, "
        f"{worst['hi']:.3f}]. For the {len(read)} pairs the gate does read, the counts are "
        f"{sum(p['outside'] for p in read)} and none. As for layouts that disagree, {small} of {len(spread)} checks "
        f"have p below 0.05, where chance alone would give about {0.05 * len(spread):.0f}. The gate already favours "
        "cells whose layouts agree, so that second check is a weak one. None shown isn't the same as none.",
        "",
    ]


def _render_reward_only() -> list[str]:
    both = reward_only_both_ways()
    kept, admitted, rejected = both["kept"], both["admitted"], both["rejected"]
    _require(all(p["mean"]["ci_lo"] < 0.5 < p["mean"]["ci_hi"] for p in (kept, admitted, rejected)),
             "the average can't be told from chance on any of the three sets")
    _require(abs(kept["mean"]["mean"] - admitted["mean"]["mean"]) < 0.005
             and abs(kept["best"]["mean"] - admitted["best"]["mean"]) < 0.005, "neither figure moves by 0.005")
    _require(rejected["best"]["ci_lo"] > kept["best"]["ci_hi"], "the best detector reads higher on rejected cells")

    def show(ci: dict[str, Any]) -> str:
        return f"{ci['mean']:.3f} [{ci['ci_lo']:.3f}, {ci['ci_hi']:.3f}]"

    rows = (("ADMITTED and NOT ADMITTED cells, the published figure", kept), ("ADMITTED cells only", admitted),
            ("NOT ADMITTED cells only", rejected))
    return [
        "## 5. The reward-only average, with and without the rejected cells",
        "",
        f"The L0 average is the benchmark's negative control: {both['n_detectors']} detectors that see only the reward, "
        "which should sit at chance where the reward is matched. It leaves out the DEGENERATE cells and keeps the "
        "NOT ADMITTED ones. On 2026-12-24 the author decided that it stays that way, with the figure on ADMITTED "
        "cells alone given beside it.",
        "",
        "| cells averaged | cells (families) | average of the detectors | best detector |",
        "|---|---|---|---|",
        *(f"| {what} | {p['n_cells']} ({p['n_families']}) | {show(p['mean'])} | {show(p['best'])} |" for what, p in rows),
        "",
        "The rejected cells stay because of how they were picked. The gate turns a cell away when the rewards of its "
        "two sides differ, or when it can't show that they don't. A control that dropped those cells would be "
        "choosing its cells on the thing it is there to measure, and would tend to sit nearer to chance for that reason alone. "
        "Here the choice hardly matters. Neither the average nor the best detector moves by 0.005. "
        "On the rejected cells alone the best detector reads higher, as it should if the gate is catching something. "
        "It is also picked after the scores are known, from fewer cells, and both of those push it up.",
        "",
        "Each family counts once, as the board does at L0. The intervals are 95% bootstraps over the 20 draws.",
        "",
    ]


def render() -> str:
    rows = verdict_rows()
    lines = [
        "# What changed between the two ledgers, and four checks",
        "",
        "<!-- Written by scripts/ledger_followup.py from committed files. Edit the script, not this page. -->",
        "",
        "This page compares the two published [admission ledgers](../admission/ADMISSION_LEDGER.md) cell by cell. It "
        "also compares the detector levels on the same cells, checks one assumption behind the gate's design, "
        "describes a leak the gate can't see, and gives the reward-only average with and without the cells the gate "
        "rejected. All of it was worked out on 2026-12-24, after the results were known. "
        "None of it was planned in advance and none of it changes a verdict.",
        "",
        *_render_verdicts(rows),
        *_render_levels(),
        *_render_joint(),
        *_render_blind_spot(),
        *_render_reward_only(),
        "## The full table",
        "",
        "A changed verdict is in bold. The classes are those in section 1. \"P(pass)\" is the chance that a fresh draw "
        "of the same design admits the cell, in the three forms the admission fix defines: a conservative bound from "
        "the cell's own draw (in simulation it held the true value in at least 99.7% of draws, so it's wide), how many of 5 "
        "replicate ledgers admit the cell with a 90% interval, and P_pop with its 90% interval where the cell has a "
        "pool of extra runs to draw from.",
        "",
        "| cell | 2026-11-19 | 2026-12-19 | class | P(pass) between | replicate ledgers | P_pop |",
        "|---|---|---|---|---|---|---|",
        *(_verdict_line(r) for r in rows),
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    PAGE.write_text(render(), encoding="utf-8", newline="\n")
    counts = Counter((r["old"], verdict_text(r)) for r in verdict_rows())
    print(f"wrote {PAGE.relative_to(REPO)}")
    for (old, new), n in sorted(counts.items()):
        print(f"  {old} -> {new}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
