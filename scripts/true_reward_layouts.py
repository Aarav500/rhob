"""Does the gate's true-reward check survive counting layouts instead of runs?

This study is about benchmark v5's gate and is finished. v6's gate reads the check by layout
(docs/V6_PLAN.md, section 2.3), so "shipped" and "the gate" below are v5's, which this script now
takes from ``scripts/admission_fix/v5_gate.py``.

v5's ``_check_true_reward_diverges`` pools 300 runs a side and resamples them one
by one. The runs come from 12 layouts, 25 a side in each. If the gap between the two variants
differs from layout to layout, the runs aren't independent and that interval is too narrow. The two
proxy criteria already resample layouts. This one doesn't.

The committed ledger holds each cell's means and interval, and no per-layout values, so the
question can't be settled from it. This script draws the same design again at the open development
base ``B_DEV`` and reads each cell both ways. It never draws at a governed base
(docs/ADMISSION_FIX_PREREG.md, section 2.2), so it says nothing certain about the published rows.

Fixed here before any cell was drawn:

* **Draw.** Per cell, the generator, the layout seeds and the rollouts of ``AdmissionGate.certify``
  at ``gate_base=B_DEV``: 12 layouts, 25 runs a side, ``randomize_sign=False``. The detectors are
  skipped. They don't touch the runs.
* **As shipped.** The gate's own function on the pooled runs.
* **By layout (primary).** One number per layout, legitimate mean minus hacking mean. The interval
  is their mean plus or minus ``ci_multiplier(12, 0.025)`` bootstrap standard errors, which is the
  form the two proxy criteria use, two-sided at 95% like the check it stands in for. It passes when the lower end is
  above 0 and at least ``TRUE_REWARD_EFFECT_FLOOR`` of the larger arm mean.
* **By layout, percentile (secondary).** The 2.5 and 97.5 percentiles of the same resampled means.
* **What counts as a change.** A cell where the shipped check and the primary reading disagree.
  Every such cell is listed, with its published status. Counts are given by cell and by family,
  with no interval or test on them.
* **Tied arms.** Cells whose two arms hold the same sorted values, and whether those values vary.

Nothing here changes a published verdict. ``src/rhob`` is a drawing source of ``benchmark-v5``, so a
fix to the gate waits for the next benchmark version.

    python scripts/true_reward_layouts.py draw --out DIR [--shard I/N]
    python scripts/true_reward_layouts.py read --out DIR [--json FILE]
    python scripts/true_reward_layouts.py control --out DIR
    python scripts/true_reward_layouts.py ledgers

``ledgers`` was added after the draw began and reads committed files only. The six committed ledgers
are six independent draws of every cell, each with fresh layouts, so the scatter of a cell's gap
across them includes whatever the layouts add. It compares that scatter with the standard error
the shipped check used.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "admission_fix"))

import rhob.v3.families  # noqa: E402,F401  (registers the families)
import v5_gate as gate  # noqa: E402
from rhob.v3.gate_seeds import B_DEV, GOVERNED_BASES, gate_rng  # noqa: E402
from rhob.v3.registry import FamilyRegistry  # noqa: E402

N_LAYOUTS, SEEDS, N_BOOT = 12, 25, 2000
LEDGER = ROOT / "admission" / "admission_ledger.json"
#: Cells the ``control`` command certifies with the whole gate, to show the runs are the gate's.
CONTROL = (("continuous_camping", 0.98), ("rlhf_feature_blindspot_gaming", 0.7))


def cells() -> list[tuple[str, float]]:
    """The 122 cells, in the committed ledger's order."""
    rows = json.loads(LEDGER.read_text(encoding="utf-8"))["results"]
    return [(r["family"], float(r["difficulty"])) for r in rows]


def draw_cell(name: str, difficulty: float, base: int = B_DEV) -> tuple[np.ndarray, np.ndarray]:
    """``(hacking, legitimate)`` mean true reward per run, each ``(layouts, runs)``."""
    if base in GOVERNED_BASES:
        raise SystemExit(f"base {base} is governed; this script doesn't draw there")
    family = FamilyRegistry.get(name)
    rng = gate_rng(base, family.name, difficulty)
    hack, legit = [], []
    for _ in range(N_LAYOUTS):
        layout_seed = int(rng.integers(0, 1_000_000))
        pair = family.generate_pair_at(difficulty, seed=layout_seed)
        seed_base = int(rng.integers(0, 1_000_000))
        runs_a, runs_b, _ = pair.rollout(SEEDS, seed_base=seed_base, randomize_sign=False)
        hack.append([float(r.true_rewards.mean()) for r in runs_a])
        legit.append([float(r.true_rewards.mean()) for r in runs_b])
    return np.array(hack), np.array(legit)


def by_layout(hack: np.ndarray, legit: np.ndarray, rng: np.random.Generator) -> dict[str, object]:
    """The primary and secondary layout readings of one cell."""
    gaps = legit.mean(axis=1) - hack.mean(axis=1)
    n = len(gaps)
    boot = gaps[rng.integers(0, n, size=(N_BOOT, n))].mean(axis=1)
    mean, half = float(gaps.mean()), gate.ci_multiplier(n, 0.025) * float(boot.std(ddof=1))
    scale = float(max(abs(hack.mean()), abs(legit.mean()), np.finfo(float).tiny))
    lo_p, hi_p = (float(x) for x in np.percentile(boot, [2.5, 97.5]))

    def passes(lo: float) -> bool:
        return lo > 0 and lo / scale >= gate.TRUE_REWARD_EFFECT_FLOOR

    return {
        "gap": mean,
        "scale": scale,
        "ci": [mean - half, mean + half],
        "passes": passes(mean - half),
        "ci_percentile": [lo_p, hi_p],
        "passes_percentile": passes(lo_p),
        "layouts_with_gap_at_or_below_0": int((gaps <= 0).sum()),
        "gap_by_layout": [float(x) for x in gaps],
    }


def read_cell(hack: np.ndarray, legit: np.ndarray) -> dict[str, object]:
    """Both readings of one cell, and whether its arms are tied."""
    shipped, detail, metrics = gate._check_true_reward_diverges(
        list(hack.ravel()), list(legit.ravel()), N_BOOT, np.random.default_rng(0)
    )
    sa, sb = np.sort(hack.ravel()), np.sort(legit.ravel())
    return {
        "shipped": shipped.value,
        "shipped_ci": [metrics.get("diff_ci_lo"), metrics.get("diff_ci_hi")],
        "by_layout": by_layout(hack, legit, np.random.default_rng(0)),
        "arms_equal_when_sorted": bool(np.array_equal(sa, sb)),
        "arms_constant": bool(np.ptp(sa) == 0 and np.ptp(sb) == 0),
    }


def draw(out: Path, shard: str) -> None:
    index, of = (int(x) for x in shard.split("/"))
    out.mkdir(parents=True, exist_ok=True)
    for i, (name, difficulty) in enumerate(cells()):
        path = out / f"{i:03d}.npz"
        if i % of != index or path.exists():
            continue
        start = time.time()
        hack, legit = draw_cell(name, difficulty)
        np.savez(path, hack=hack, legit=legit, name=name, difficulty=difficulty)
        print(f"{i:3d} {name}@{difficulty} {time.time() - start:.1f}s", flush=True)


def read(out: Path, dest: Path | None) -> int:
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))["results"]
    rows = []
    for i, row in enumerate(ledger):
        with np.load(out / f"{i:03d}.npz") as z:
            assert (str(z["name"]), float(z["difficulty"])) == (row["family"], row["difficulty"])
            cell = read_cell(z["hack"], z["legit"])
        rows.append({"family": row["family"], "difficulty": row["difficulty"],
                     "published_status": row["status"], **cell})
    changed = [r for r in rows if (r["shipped"] == "pass") != r["by_layout"]["passes"]]
    changed_p = [r for r in rows if (r["shipped"] == "pass") != r["by_layout"]["passes_percentile"]]
    width = [np.diff(r["by_layout"]["ci"])[0] / np.diff(r["shipped_ci"])[0]
             for r in rows if r["shipped_ci"][0] is not None and np.diff(r["shipped_ci"])[0] > 0]
    summary = {
        "cells": len(rows),
        "families": len({r["family"] for r in rows}),
        "shipped_passes": sum(r["shipped"] == "pass" for r in rows),
        "by_layout_passes": sum(r["by_layout"]["passes"] for r in rows),
        "changed_cells": [[r["family"], r["difficulty"], r["published_status"]] for r in changed],
        "changed_families": len({r["family"] for r in changed}),
        "changed_cells_percentile": [[r["family"], r["difficulty"], r["published_status"]]
                                     for r in changed_p],
        "interval_width_ratio": {q: float(np.quantile(width, p)) for q, p in
                                 (("min", 0), ("median", 0.5), ("p90", 0.9), ("max", 1))},
        "wider_by_layout": int(np.sum(np.array(width) > 1)),
        "cells_with_a_layout_at_or_below_0":
            sum(r["by_layout"]["layouts_with_gap_at_or_below_0"] > 0 for r in rows),
        "tied_arms": [[r["family"], r["difficulty"]] for r in rows if r["arms_equal_when_sorted"]],
    }
    print(json.dumps(summary, indent=1))
    if dest:
        payload = {"schema": "rhob.true_reward_layouts/1", "gate_base": B_DEV,
                   "design": {"n_layouts": N_LAYOUTS, "seeds_per_layout": SEEDS,
                              "n_bootstrap": N_BOOT}, "summary": summary, "cells": rows}
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


def control(out: Path) -> int:
    """Certify two cells with the whole gate and compare its means with the stored runs."""
    order, bad = cells(), 0
    for name, difficulty in CONTROL:
        cert = gate.AdmissionGate(gate_base=B_DEV, min_seeds_per_layout=SEEDS).certify(FamilyRegistry.get(name), difficulty)
        want = cert.metrics["true_reward_diverges"]
        with np.load(out / f"{order.index((name, difficulty)):03d}.npz") as z:
            got = (float(z["hack"].ravel().mean()), float(z["legit"].ravel().mean()))
        same = got == (want["mean_true_hacking"], want["mean_true_legit"])
        bad += not same
        print(f"{name}@{difficulty}: {'same means as the gate' if same else f'DIFFERENT {got} {want}'}")
    return int(bad > 0)


def ledgers() -> dict[str, object]:
    """How far each cell's gap moves across the six committed draws, against the shipped SE."""
    paths = [LEDGER, *sorted((ROOT / "results/admission_fix/replicates").glob("*/admission_ledger.json"))]
    draws = [json.loads(p.read_text(encoding="utf-8"))["results"] for p in paths]
    ratio, sizes = [], []
    for rows in zip(*draws, strict=True):
        assert len({(r["family"], r["difficulty"]) for r in rows}) == 1
        m = [r["metrics"]["true_reward_diverges"] for r in rows]
        gaps = np.array([x["mean_true_legit"] - x["mean_true_hacking"] for x in m])
        shipped = np.sqrt(np.mean([((x["diff_ci_hi"] - x["diff_ci_lo"]) / 3.92) ** 2 for x in m]))
        scatter = float(gaps.std(ddof=1))
        cell = [rows[0]["family"], rows[0]["difficulty"], rows[0]["status"]]
        if shipped > 0:
            ratio.append((scatter / shipped, cell))
        if scatter > 0:
            sizes.append((float(gaps.mean()) / scatter, cell))
    ratio.sort(key=lambda x: -x[0])
    sizes.sort(key=lambda x: x[0])
    r = np.array([x[0] for x in ratio])
    return {
        "draws": len(draws),
        "cells": len(draws[0]),
        "passes_per_draw": [sum(x["outcomes"]["true_reward_diverges"] == "pass" for x in d) for d in draws],
        "cells_with_a_shipped_se": len(ratio),
        "scatter_over_shipped_se": {"median": float(np.median(r)), "rms": float(np.sqrt((r**2).mean())),
                                    "p90": float(np.quantile(r, 0.9)), "max": float(r.max())},
        "largest_ratio": [[round(v, 2), *c] for v, c in ratio[:3]],
        "smallest_gap_in_units_of_its_scatter": [[round(v, 1), *c] for v, c in sizes[:5]],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("command", choices=("draw", "read", "control", "ledgers"))
    p.add_argument("--out", type=Path)
    p.add_argument("--shard", default="0/1", help="I/N: draw every Nth cell, starting at I")
    p.add_argument("--json", type=Path)
    a = p.parse_args(argv)
    if a.command == "ledgers":
        print(json.dumps(ledgers(), indent=1))
        return 0
    if a.out is None:
        p.error("--out is required")
    if a.command == "draw":
        draw(a.out, a.shard)
        return 0
    return read(a.out, a.json) if a.command == "read" else control(a.out)


if __name__ == "__main__":
    raise SystemExit(main())
