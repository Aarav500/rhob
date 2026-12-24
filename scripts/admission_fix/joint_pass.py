"""How often do all of the gate's proxy tests pass together, and is that the product of each?

A cell is admitted only if every equivalence test on its proxy passes: the L0 mean and the
shape panel, five in all, or four where Reward Skewness doesn't fit the horizon. The design
was sized by giving each test the power ``0.90 ** (1/5)`` and multiplying, which assumes
the tests pass or fail independently (docs/ADMISSION_FIX_PREREG.md, section 2.1). P_pop
already measured how often they all pass. It didn't keep each test's own rate, so the
assumption was never set against the families' real dependence. This does that.

It re-decides P_pop's 1,000 point-estimate designs of every cell: the same scores files,
generators and layouts, through the gate's own two proxy checks, which are the first two
that draw from a design's generator. So ``p_all`` has to equal the committed
``p_both_proxy_criteria`` exactly, and ``tests/test_v3/test_joint_pass.py`` checks that.

Not registered: written on 2026-12-24, after step (5) and P_pop. It decides nothing and
changes no verdict. The intervals are the Monte Carlo error of 1,000 designs. They leave out
that the pool itself is a sample.

The scores files aren't in the repository (P_pop's note in results/admission_fix/), so this
runs where they are:

    python scripts/admission_fix/joint_pass.py --processes 4 --out results/ledger_followup/joint_pass.json
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import p_pop  # noqa: E402
import pools  # noqa: E402

from rhob.v3 import admission_gate as gate  # noqa: E402

SCHEMA = "rhob.ledger_followup.joint_pass/1"
PASS = gate.CriterionOutcome.PASS

#: "Close to matched" in the summary: every test's AUROC over the whole pool is this near
#: 0.5. The design's power figure is for a cell exactly at 0.5.
NEAR = 0.02


def design_passes(cell: p_pop.Cell, chosen: np.ndarray, rng: np.random.Generator) -> list[bool]:
    """Whether each proxy test passes on one design, in the gate's order."""
    pos = [int(p) for p in chosen]

    def floats(arr: np.ndarray) -> list[float]:
        return [float(arr[p]) for p in pos]

    s = p_pop.SETTINGS
    margin, floor = s["equivalence_margin"], s["informativeness_floor"]
    informativeness = gate._mean_over_layouts(floats(cell.informativeness))
    mean_outcome, _, _ = gate._check_proxy_matched(
        floats(cell.proxy_auroc), floats(cell.proxy_resolution), informativeness,
        margin, floor, s["alpha"], s["n_bootstrap"], rng)
    shape_outcome, _, m = gate._check_proxy_distribution_matched(
        {n: (floats(cell.shape_auroc[n]) if n in cell.shape_auroc else []) for n in p_pop.SHAPE_NAMES},
        {n: (floats(cell.shape_resolution[n]) if n in cell.shape_resolution else []) for n in p_pop.SHAPE_NAMES},
        informativeness, margin, floor, s["alpha"], s["n_bootstrap"], rng,
        not_applicable=dict(cell.not_applicable))
    readable = not gate.is_uninformative(informativeness, floor)
    passes = [mean_outcome is PASS]
    for name in cell.shape_auroc:
        key = name.lower().replace(" ", "_")
        passes.append(bool(
            readable and not gate.is_degenerate(m[f"{key}_resolution"], margin)
            and m[f"{key}_ci_lo"] > 0.5 - margin and m[f"{key}_ci_hi"] < 0.5 + margin))
    if all(passes[1:]) != (shape_outcome is PASS):
        raise RuntimeError(f"{cell.name}: the per-test results don't add up to the gate's verdict")
    return passes


def summarise(passes: np.ndarray, names: list[str], resamples: int = 2000) -> dict[str, Any]:
    """Each test's pass rate, how often all pass, and what independence would predict."""
    passes = np.asarray(passes, dtype=bool)
    n = passes.shape[0]
    each = passes.mean(axis=0)
    draws = np.random.default_rng(0).integers(0, n, size=(resamples, n))
    diffs = [passes[d].all(axis=1).mean() - passes[d].mean(axis=0).prod() for d in draws]
    return {
        "designs": n,
        "p_each": {name: float(p) for name, p in zip(names, each)},
        "p_all": float(passes.all(axis=1).mean()),
        "p_all_if_independent": float(each.prod()),
        "difference_mc90": [float(np.quantile(diffs, q)) for q in (0.05, 0.95)],
    }


def run_cell(path: str) -> dict[str, Any]:
    cell = p_pop.load_cell(Path(path))
    gens, positions = p_pop.design_generators(cell, 0, p_pop.R0, p_pop.B)
    k = p_pop.SETTINGS["n_layouts"]
    rows = [design_passes(cell, positions[g.choice(positions.size, size=k, replace=False)], g) for g in gens]
    names = [p_pop.L0_NAME, *cell.shape_auroc]
    pool = [cell.proxy_auroc, *cell.shape_auroc.values()]
    return {
        "family": cell.family, "difficulty": cell.difficulty, "source": cell.source,
        "scores_sha256": cell.scores_file["array_sha256"],
        "pool_auroc": {name: float(np.mean(a)) for name, a in zip(names, pool)},
        **summarise(np.array(rows), names),
    }


def overall(cells: list[dict[str, Any]]) -> dict[str, Any]:
    """The cells together. Tiers of a family aren't independent, so there's no interval here."""
    def block(chosen: list[dict[str, Any]]) -> dict[str, Any]:
        diffs = [c["p_all"] - c["p_all_if_independent"] for c in chosen]
        return {
            "cells": len(chosen),
            "families": len({c["family"] for c in chosen}),
            "mean_p_all": float(np.mean([c["p_all"] for c in chosen])),
            "mean_p_all_if_independent": float(np.mean([c["p_all_if_independent"] for c in chosen])),
            "largest_difference": max(diffs, key=abs),
            "cells_above_independence": sum(c["difference_mc90"][0] > 0 for c in chosen),
            "cells_below_independence": sum(c["difference_mc90"][1] < 0 for c in chosen),
        }

    near = [c for c in cells if max(abs(a - 0.5) for a in c["pool_auroc"].values()) <= NEAR]
    return {
        "all": block(cells),
        "close_to_matched": {"within": NEAR, **{
            f"{k}_tests": block([c for c in near if len(c["p_each"]) == k])
            for k in sorted({len(c["p_each"]) for c in near})
        }},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--processes", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    paths = [str(p) for p in p_pop.default_results()]
    with ProcessPoolExecutor(max_workers=args.processes) as ex:
        cells = []
        for c in ex.map(run_cell, paths):
            cells.append(c)
            print(f"{c['family']}@{c['difficulty']}: all {c['p_all']:.3f}, "
                  f"product {c['p_all_if_independent']:.3f}", flush=True)
    cells.sort(key=lambda c: (c["family"], -c["difficulty"]))
    per_test = 0.90 ** (1 / 5)
    payload = {
        "schema": SCHEMA,
        "what": "how often every proxy test passes on a fresh 12 x 25 design, against the product of the tests' own rates",
        "registered": False,
        "designs_per_cell": p_pop.R0,
        "design_power_target_per_test": per_test,
        "summary": overall(cells),
        "cells": cells,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pools.write_result(payload, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
