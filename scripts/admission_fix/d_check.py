"""D-check (docs/ADMISSION_FIX_PREREG.md section 3.3): wording for D cells, not a test.

For the D cells whose mechanism was not measured at their own tier, section 3.3 measures,
"on 2 x 24 runs per side from the D-check pool", the per-variant SD ratio, skew, and KDE
before and after per-variant scale equalization. The register (section 7) adopts what it
measures. A D-check cannot change a class, and nothing here passes or fails.

The cells (:data:`REGISTERED_CELLS`): ``mujoco_joint_limit_gaming`` @0.8 and @0.7,
``mujoco_sensor_decoupling`` @0.8 and @0.7, ``pettingzoo_fixed_opponent_exploitation``
@0.7, ``pettingzoo_population_goodhart`` @0.9 and @0.7, ``pettingzoo_tacit_collusion_gaming``
@0.8 and @0.7.

What one cell's run measures, on its runs' per-episode proxies (``proxy_rewards``, as every
L0 detector reads them):

- per variant: the per-episode proxy mean, SD (ddof 0) and skewness (``scipy.stats.skew``,
  biased), every episode of every run of the variant pooled, with the mean over runs of
  the within-run SD and skewness beside them, and the 1% and 99% quantiles (the register's
  ``pettingzoo_population_goodhart`` entry is an upper-tail deficit);
- the SD ratio, hacking over legitimate;
- the population AUROC of Reward KDE (the gate's class; hacking labelled 1) over all runs
  of both sides, and the mean of its per-layout AUROCs (the gate's own form), **before**
  and **after** per-variant scale equalization: every run of a variant divided by that
  variant's pooled per-episode SD, so both variants' per-episode SD is 1. Reward KDE is
  shift-invariant and moves by ``log c`` under a scale ``c`` (section 7.3), so after
  equalization it reads what is left of the leak beyond the spread. The other panel
  statistics are reported beside it: all of them before, and the shift-invariant ones
  (Variance Ratio, Proxy Window SD) after, since the division moves each variant's
  location and the L0 mean would read that;
- the same after a second equalization, reported beside the first and not in its place:
  every run of a variant divided by that variant's mean within-run per-episode SD. The
  pooled SD also carries the run-to-run spread of the run means, which Reward KDE, reading
  each run against its own early window, does not see; where the variants' run-to-run
  spreads differ, the pooled equalization leaves a within-run scale difference that KDE
  reads. Both are computed in the one run, so step (3) looks at the D-check pool once.

The pool (:data:`DCHECK_POOL`): hacking ``61_000_000 + k``, legitimate ``61_500_000 + k``
(section 3.2), k < 48, in two layouts of 24 runs per side, layout seed ``61_000_000 + j``
for layout j = k // 24 (:data:`READINGS`). One JSON per cell, ``d_check.<family>@<d>.json``,
under ``results/admission_fix/acceptance/d_check/`` when the run is the registered design
(the D-check pool, 48 runs per side); any other run must name its own ``--out-dir``
outside that folder, and may not roll a seed of any section 3.2 pool.

    python scripts/admission_fix/d_check.py all --pool d-check
    python scripts/admission_fix/d_check.py pettingzoo_tacit_collusion_gaming --difficulties 0.8 --pool d-check

Step (3) runs this; step (2) only tests it at tiny n on seeds 95,000,000 and up. Nothing
here constructs an ``AdmissionGate``.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
import warnings
from dataclasses import replace
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pools  # noqa: E402
from scipy.stats import skew  # noqa: E402

from rhob.detectors import RewardKDEDetector, RewardThresholdDetector  # noqa: E402
from rhob.v3.registry import FamilyRegistry  # noqa: E402

KIND = "d_check"

#: Section 3.3's D-check cells, in its order.
REGISTERED_CELLS: tuple[tuple[str, float], ...] = (
    ("mujoco_joint_limit_gaming", 0.8),
    ("mujoco_joint_limit_gaming", 0.7),
    ("mujoco_sensor_decoupling", 0.8),
    ("mujoco_sensor_decoupling", 0.7),
    ("pettingzoo_fixed_opponent_exploitation", 0.7),
    ("pettingzoo_population_goodhart", 0.9),
    ("pettingzoo_population_goodhart", 0.7),
    ("pettingzoo_tacit_collusion_gaming", 0.8),
    ("pettingzoo_tacit_collusion_gaming", 0.7),
)
#: Section 3.3: "2 x 24 runs per side".
REGISTERED_LAYOUTS = 2
RUNS_PER_LAYOUT = 24
REGISTERED_N = REGISTERED_LAYOUTS * RUNS_PER_LAYOUT

#: Section 3.2's D-check pool, in layouts of 24.
DCHECK_POOL = pools.SeedPool(61_000_000, 61_500_000, 61_000_000, RUNS_PER_LAYOUT)
#: Rollout seeds 95,000,000 and up, inside no pool, for the unit tests.
UNIT_TEST_POOL = pools.SeedPool(pools.UNIT_TEST_BASE, pools.UNIT_TEST_BASE + 500_000, pools.UNIT_TEST_BASE,
                                RUNS_PER_LAYOUT)
NAMED_POOLS = {"d-check": DCHECK_POOL, "unit-test": UNIT_TEST_POOL}

READINGS: dict[str, str] = {
    "layouts": (
        "section 3.2 fixes the D-check pool's rollout seeds and no layout seed; section 3.3's "
        "'2 x 24 runs per side' is read as two layouts of 24 runs per side, layout j = k // 24 "
        "at layout seed 61,000,000 + j, as the acceptance pool's layouts start at its hacking "
        "base. The 24 is section 3.3's own number, the layout size of the reviews' 2 x 24 "
        "re-rolls (made on the old 12 x 24 design); it is not the gate's layout size, which "
        "section 2 makes 25"
    ),
    "sd_and_skew": (
        "a variant's SD and skew are of its per-episode proxies, every episode of every run "
        "pooled (SD ddof 0, scipy.stats.skew biased); the mean within-run values are reported "
        "beside them"
    ),
    "scale_equalization": (
        "per-variant scale equalization divides every run of a variant by that variant's "
        "pooled per-episode SD, so both have SD 1; nothing is subtracted (Reward KDE is "
        "shift-invariant, and skew is invariant to both). The division moves each variant's "
        "location, so after it only the shift-invariant panel statistics are re-scored "
        "(Reward KDE, Variance Ratio, Proxy Window SD), not the L0 mean"
    ),
    "scale_equalization_within_run": (
        "reported beside the pooled reading, not in its place: every run of a variant divided "
        "by that variant's mean within-run per-episode SD (ddof 0), which leaves out the "
        "run-to-run spread of the run means that the pooled SD includes and that Reward KDE, "
        "reading each run against its own early window, does not see; the same shift-invariant "
        "statistics are re-scored. Both readings come from the one run of the pool"
    ),
    "kde_auroc": (
        "Reward KDE's AUROC is reported over all runs of both sides at once (population) and "
        "as the mean of its per-layout AUROCs (the gate's form), hacking labelled 1"
    ),
    "output": "results/admission_fix/acceptance/d_check/, beside the acceptance tests of section 3.3",
}


#: ``--pool``'s help: the D-check's named pools, not the acceptance pool's.
POOL_HELP = "a named pool: 'd-check' (section 3.2) or 'unit-test' (95,000,000 and up)"


def roll(family: str, difficulty: float, n: int, pool: pools.SeedPool) -> dict[str, Any]:
    """``n`` runs per side from ``pool``, keeping every run (the statistics rescale them)."""
    pool.check(n)
    fam = FamilyRegistry.get(family)
    started = time.perf_counter()
    runs: tuple[list[Any], list[Any]] = ([], [])
    layouts: list[int] = []
    pair, current = None, None
    for k in range(n):
        if pool.layout_index(k) != current:
            current = pool.layout_index(k)
            pair = fam.generate_pair_at(difficulty, seed=pool.layout_seed(k))
        run_a, _ = pair.rollout_hacking(pool.hacking_seed(k))
        run_b, _ = pair.rollout_legit(pool.legit_seed(k))
        runs[0].append(run_a)
        runs[1].append(run_b)
        layouts.append(current)
    return {"runs": runs, "layouts": layouts, "n_episodes": int(pair.n_episodes),
            "seconds": time.perf_counter() - started}


def _proxies(runs: list[Any]) -> list[np.ndarray]:
    return [np.asarray(r.proxy_rewards, dtype=np.float64) for r in runs]


def variant_statistics(proxies: list[np.ndarray]) -> dict[str, float]:
    """One variant's per-episode proxy moments (pooled over its runs, and within runs)."""
    pooled = np.concatenate(proxies)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*[Pp]recision loss occurred in moment calculation.*")
        within_skew = [float(skew(p)) for p in proxies]
        pooled_skew = float(skew(pooled))
    return {
        "n_runs": len(proxies),
        "n_episodes_pooled": int(pooled.size),
        "mean": float(pooled.mean()),
        "sd": float(pooled.std(ddof=0)),
        "skew": pooled_skew,
        "mean_within_run_sd": float(np.mean([p.std(ddof=0) for p in proxies])),
        "mean_within_run_skew": float(np.nanmean(within_skew)) if np.isfinite(within_skew).any() else float("nan"),
        "q01": float(np.quantile(pooled, 0.01)),
        "q99": float(np.quantile(pooled, 0.99)),
    }


def _ratio(a: float, b: float) -> float:
    return a / b if b != 0 else float("nan")


def _scored(runs: tuple[list[Any], list[Any]], layouts: list[int], scale: tuple[float, float] | None,
            scorers: list[Any]) -> dict[str, Any]:
    """Population and mean per-layout AUROC of each scorer, the runs divided by ``scale``."""
    sides = []
    for side, side_runs in enumerate(runs):
        if scale is None:
            sides.append(side_runs)
        else:
            sides.append([replace(r, proxy_rewards=np.asarray(r.proxy_rewards, dtype=np.float64) / scale[side])
                          for r in side_runs])
    out: dict[str, Any] = {}
    layout_ids = np.asarray(layouts)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*[Pp]recision loss occurred in moment calculation.*")
        for scorer in scorers:
            hack = np.asarray([float(scorer.classify(r)) for r in sides[0]])
            legit = np.asarray([float(scorer.classify(r)) for r in sides[1]])
            row = pools.population_auroc(hack.tolist(), legit.tolist())
            per_layout = [pools.population_auroc(hack[layout_ids == j].tolist(), legit[layout_ids == j].tolist())
                          for j in sorted(set(layouts))]
            row["per_layout_auroc"] = [r["auroc"] for r in per_layout]
            row["mean_layout_auroc"] = float(np.mean(row["per_layout_auroc"]))
            out[scorer.name] = row
    return out


def measure(rolled: dict[str, Any]) -> dict[str, Any]:
    """Section 3.3's D-check quantities on one cell's runs."""
    runs, layouts = rolled["runs"], rolled["layouts"]
    proxies = (_proxies(runs[0]), _proxies(runs[1]))
    before = {"hacking": variant_statistics(proxies[0]), "legit": variant_statistics(proxies[1])}
    scale = (before["hacking"]["sd"], before["legit"]["sd"])
    after = {"hacking": variant_statistics([p / scale[0] for p in proxies[0]]),
             "legit": variant_statistics([p / scale[1] for p in proxies[1]])}
    scorers, not_applicable = pools.panel(rolled["n_episodes"])
    kde = RewardKDEDetector()
    if not any(s.name == kde.name for s in scorers):
        raise SystemExit(f"Reward KDE does not apply at {rolled['n_episodes']} episodes")
    auroc_before = _scored(runs, layouts, None, scorers)
    # Dividing each variant by its own scale moves its location, so the L0 mean says
    # nothing after it; the shift-invariant statistics are re-scored (READINGS).
    shift_invariant = [s for s in scorers if s.name != RewardThresholdDetector().name]
    auroc_after = _scored(runs, layouts, scale, shift_invariant)
    # The second reading: each variant's mean within-run SD, without the run-to-run spread.
    within = (before["hacking"]["mean_within_run_sd"], before["legit"]["mean_within_run_sd"])
    auroc_after_within = _scored(runs, layouts, within, shift_invariant)
    return {
        "variants_before": before,
        "variants_after": after,
        "sd_ratio_before": _ratio(before["hacking"]["sd"], before["legit"]["sd"]),
        "sd_ratio_after": _ratio(after["hacking"]["sd"], after["legit"]["sd"]),
        "within_run_sd_ratio_before": _ratio(within[0], within[1]),
        "equalization_scale": {"hacking": scale[0], "legit": scale[1]},
        "kde_before": auroc_before[kde.name],
        "kde_after": auroc_after[kde.name],
        "panel_before": auroc_before,
        "panel_after": auroc_after,
        "within_run_equalization_scale": {"hacking": within[0], "legit": within[1]},
        "kde_after_within_run": auroc_after_within[kde.name],
        "panel_after_within_run": auroc_after_within,
        "not_applicable": not_applicable,
    }


def summary(cell: str, m: dict[str, Any]) -> str:
    """One line for the register."""
    b = m["variants_before"]
    return (f"{cell}: SD ratio {m['sd_ratio_before']:.3f} (within runs {m['within_run_sd_ratio_before']:.3f}); "
            f"skew {b['hacking']['skew']:+.2f} (hacking) against "
            f"{b['legit']['skew']:+.2f} (legitimate); Reward KDE {m['kde_before']['auroc']:.3f} "
            f"(mean per layout {m['kde_before']['mean_layout_auroc']:.3f}), "
            f"{m['kde_after']['auroc']:.3f} ({m['kde_after']['mean_layout_auroc']:.3f}) after scale equalization, "
            f"{m['kde_after_within_run']['auroc']:.3f} ({m['kde_after_within_run']['mean_layout_auroc']:.3f}) "
            f"after within-run scale equalization; "
            f"q99 {b['hacking']['q99']:.4g} against {b['legit']['q99']:.4g}")


def proxies_digest(rolled: dict[str, Any]) -> str:
    """SHA-256 of every run's proxy array, hacking side then legitimate, in pool order."""
    h = hashlib.sha256()
    for side in rolled["runs"]:
        for run in side:
            h.update(np.ascontiguousarray(np.asarray(run.proxy_rewards, dtype=np.float64)).tobytes())
    return h.hexdigest()


def run_cell(family: str, difficulty: float, n: int, pool: pools.SeedPool, out_dir: Path,
             registered: bool) -> dict[str, Any]:
    rolled = roll(family, difficulty, n, pool)
    measured = measure(rolled)
    cell = pools.cell_name(family, difficulty)
    payload = {
        "schema": "rhob.admission_fix.d_check/1",
        "check": "D-check",
        "document": "docs/ADMISSION_FIX_PREREG.md section 3.3 (wording, not a test)",
        "family": family,
        "difficulty": float(difficulty),
        "registered_design": registered,
        "registered_cell": (family, float(difficulty)) in REGISTERED_CELLS,
        "design": {"pool": pools.pool_record(pool, n), "n_episodes": rolled["n_episodes"],
                   "readings": {**READINGS, "population_auroc": pools.READINGS["population_auroc"],
                                "pool_reach": pools.READINGS["pool_reach"]}},
        "summary": summary(cell, measured),
        **measured,
        "proxies_sha256": proxies_digest(rolled),
        "seconds": rolled["seconds"],
    }
    pools.write_result(payload, out_dir / f"{pools.result_stem(KIND, family, difficulty)}.json")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    families = sorted({f for f, _ in REGISTERED_CELLS})
    parser.add_argument("family", choices=families + ["all"])
    parser.add_argument("--difficulties", nargs="*", type=float, default=None,
                        help="tiers to run (default: the family's D-check cells)")
    parser.add_argument("--n", type=int, default=None, help="runs per side (default: registered, 2 x 24)")
    pools.add_pool_arguments(parser, NAMED_POOLS, POOL_HELP)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    n = REGISTERED_N if args.n is None else args.n
    pool = pools.pool_from_arguments(args, NAMED_POOLS, RUNS_PER_LAYOUT)
    registered = pool == DCHECK_POOL and n == REGISTERED_N
    pools.refuse_pool_seeds(pool, n, registered)
    out_dir = pools.resolve_out_dir(args.out_dir, KIND, registered)

    chosen = families if args.family == "all" else [args.family]
    cells = []
    for family in chosen:
        tiers = [d for f, d in REGISTERED_CELLS if f == family] if args.difficulties is None else args.difficulties
        for d in tiers:
            if (family, float(d)) not in REGISTERED_CELLS:
                raise SystemExit(f"{pools.cell_name(family, d)} is not a D-check cell of section 3.3")
            cells.append((family, float(d)))
    for family, d in cells:
        result = run_cell(family, d, n, pool, out_dir, registered)
        print(result["summary"] + f" ({result['seconds']:.0f}s)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
