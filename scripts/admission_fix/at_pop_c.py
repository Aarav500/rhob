"""AT-POP-C (docs/ADMISSION_FIX_PREREG.md, section 3.3) for the families under the rule.

Per tier, at the calibrated parameter the family's entry in
``src/rhob/v3/precision_calibrations.json`` holds:

- n_C hacking runs from the acceptance pool, rollout seed ``60_000_000 + k``;
- n_C *paired* legitimate runs at the same seeds, each on its hacking run's random stream
  (the precision rule's paired run, ``FamilyAdapter.paired_legit``), from which the gap
  comes and nothing else;
- n_C *independent* legitimate runs, ``60_500_000 + k``;
- acceptance layouts ``60_000_000 + k // 25``, one per 25 runs, shared by both sides;

with ``n_C = max(4,000, ceil(17,332 x (1 - rho)))``, rho the family's pilot correlation.
The test: the predicted L0 AUROC ``Phi(gap / (sigma_run sqrt 2))``, gap the paired gap of
the run-level L0 statistics (``precision_rule.paired_gap``), is within ``0.5 +/- 0.01``
at every tier. Shape statistics (every panel statistic's population AUROC, AT-POP's
panel), AT-MECH's quantities and the inputs of P_pop (the scores file, as AT-POP writes
it) are computed on the independent sides and reported, not tested: a mean fix does not
claim them. The hacking and independent legitimate sides are rolled by ``pools.roll_pool``
on the pair the adapter builds at the parameter; on the registered run that pair is checked
against the one the family's own ``generate_pair_at`` builds from its entry.

The registered run is the acceptance pool at n_C from the pilots and the entry's value.
A test names ``--pool unit-test`` (95,000,000 and up), ``--n`` and ``--parameter`` (one
tier), writes to its own ``--out-dir`` outside ``results/admission_fix/acceptance/``, and
cannot roll a seed of any section 3.2 pool. Exit 0 when every tier passed, 1 otherwise.

    python scripts/admission_fix/at_pop_c.py rlhf_sparse_coverage_gaming --pool acceptance

Step (3) runs this; step (2) only tests it at tiny n on seeds 95,000,000 and up.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import sys
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pools  # noqa: E402
import precision_calibration as pc  # noqa: E402
from scipy.stats import norm  # noqa: E402

import rhob.v3.precision_rule as rule  # noqa: E402
from rhob.detectors import RewardThresholdDetector  # noqa: E402

KIND = "at_pop_c"
#: AT-POP's band, used here only to label the reported shape statistics.
SHAPE_REPORT_TOLERANCE = 0.03

READINGS: dict[str, str] = {
    "paired_legitimate": (
        "the paired legitimate run k is the legitimate variant on hacking run k's random stream "
        "(the precision rule's paired run, at rollout seed 60,000,000 + k and acceptance layout "
        "60,000,000 + k // 25), as the calibration's pairs are; the family's own rollout_legit "
        "offsets its stream by 1,000, which the paired run does not"
    ),
    "sigma_run": (
        "sigma_run in the predicted AUROC is the SD (ddof 1) of the n_C paired legitimate runs' "
        "statistics, the runs the gap comes from; the pilot's and the independent side's are reported"
    ),
    "p_pop": (
        "P_pop's inputs are written to the scores file beside each result (pools.save_scores, as "
        "AT-POP writes them); P_pop itself is section 2.3's computation over that file"
    ),
    "rollout": (
        "every run is rolled by the family's own per-run code (for an RLHF family, the shipped "
        "loop), whether or not precision_rule.BATCHED_ROLLOUT names the family: the switch is the "
        "calibration's and the pilots' (section 3.3, AT-BIT: 'if a calibration uses a batched "
        "rollout'), and the independent legitimate side (rollout_legit) has no batched form. Bar 2 "
        "of section 3.5 prices this pool at the fixed s, the batched rollout's 0.04 s for an RLHF "
        "family whose AT-BIT passed; that is a prediction that decides the pilot-decided families "
        "and no run here changes it. On the loop (0.38 s) the pool's actual local cost exceeds bar "
        "2's 3.64 CPU-h only for such a family with a pilot correlation below about 0.337 (n_C above "
        "11,495)"
    ),
}


def _run_digest(run) -> str:
    h = hashlib.sha256()
    for a in (run.proxy_rewards, run.true_rewards, run.state_counts, run.behav_trace):
        h.update(b"None" if a is None else np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes())
    return h.hexdigest()


def predicted_auroc(gap: float, sigma_run: float) -> float:
    """Phi(gap / (sigma_run sqrt 2)): the L0 AUROC of a mean gap between two run
    statistics of SD sigma_run (section 3.5, "Why 0.00788")."""
    return float(norm.cdf(gap / (sigma_run * math.sqrt(2.0))))


def run_tier(family: str, tier: float, parameter: float, n: int, pool: pools.SeedPool,
             pilot_tier: Optional[dict[str, Any]], out_dir: Path, registered: bool) -> dict[str, Any]:
    ad = rule.adapter(family)
    tier = rule.tier_of(rule.tier_key(tier))

    def pair_at(layout_seed: int):
        return ad.pair(tier, parameter, layout_seed)

    if registered:
        # The pair the draws use is the family's own generate_pair_at, which reads the entry.
        from rhob.v3.registry import FamilyRegistry  # noqa: PLC0415

        own = FamilyRegistry.get(family).generate_pair_at(tier, seed=pool.layout_seed(0))
        mine = pair_at(pool.layout_seed(0))
        if _run_digest(own.rollout_hacking(pool.hacking_seed(0))[0]) != _run_digest(
                mine.rollout_hacking(pool.hacking_seed(0))[0]):
            raise SystemExit(f"{family} @ {tier}: the family's own pair is not the pair at its entry's value")
    scores = pools.roll_pool(family, tier, n, pool, pair_factory=pair_at)
    l0 = RewardThresholdDetector().name
    hacking = np.asarray(scores.scores[l0][0], dtype=np.float64)
    independent = np.asarray(scores.scores[l0][1], dtype=np.float64)
    paired = np.empty(n, dtype=np.float64)
    for k in range(n):
        run, _ = ad.paired_legit(tier, pool.hacking_seed(k), pool.layout_seed(k))
        paired[k] = rule.run_statistic(run, ad.horizon)
    gap = rule.paired_gap(hacking, paired)
    sigma = float(np.std(paired, ddof=1)) if n > 1 else float("nan")
    auroc = predicted_auroc(gap, sigma)
    passed = bool(abs(auroc - 0.5) <= rule.AT_POP_C_TOLERANCE)
    rng = pools.analysis_rng(pool, family, tier)
    shape = pools.at_pop(scores, SHAPE_REPORT_TOLERANCE)
    mech = pools.at_mech(scores, rng)
    stem = pools.result_stem(KIND, family, tier)
    scores_path = out_dir / f"{stem}.scores.npz"
    scores_sha = pools.save_scores(scores, scores_path)
    reported = {"pilot_sigma_run": None if pilot_tier is None else pilot_tier["sigma_run"],
                "independent_sigma_run": float(np.std(independent, ddof=1)) if n > 1 else None}
    if pilot_tier is not None:
        reported["predicted_auroc_at_pilot_sigma_run"] = predicted_auroc(gap, pilot_tier["sigma_run"])
    payload = {
        "schema": "rhob.admission_fix.at_pop_c/1",
        "test": "AT-POP-C",
        "document": "docs/ADMISSION_FIX_PREREG.md section 3.3",
        "family": family,
        "difficulty": float(tier),
        "registered_design": registered,
        "parameter": {"name": ad.parameter, "value": float(parameter), "hex": float(parameter).hex()},
        "design": {
            "pool": pools.pool_record(pool, n),
            "paired_legitimate_seeds": "the hacking side's own, on its random stream",
            "n_c": n,
            "tolerance": rule.AT_POP_C_TOLERANCE,
            "readings": {**READINGS, **pools.READINGS},
        },
        "gap": gap,
        "gap_se": rule.paired_se(hacking, paired),
        "sigma_run": sigma,
        "predicted_auroc": auroc,
        "passed": passed,
        "reported_not_tested": {
            **reported,
            "shape_statistics": shape,
            "at_mech": mech,
            "independent_population_l0_auroc": pools.population_auroc(list(hacking), list(independent)),
        },
        "scores_file": {"path": scores_path.name, "array_sha256": scores_sha,
                        "arrays": "pools.score_arrays; digest pools.array_digest"},
        "paired_legitimate_statistics_sha256": hashlib.sha256(paired.tobytes()).hexdigest(),
        "seconds": scores.seconds,
    }
    pools.write_result(payload, out_dir / f"{stem}.json")
    return payload


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("family")
    parser.add_argument("--difficulties", nargs="*", type=float, default=None, help="default: every tier")
    parser.add_argument("--n", type=int, default=None, help="TEST ONLY: runs per side (default: n_C from the pilots)")
    parser.add_argument("--parameter", type=float, default=None,
                        help="TEST ONLY, one tier: the parameter (default: the family's entry)")
    parser.add_argument("--pilots", type=Path, default=pc.PILOTS_PATH)
    pools.add_pool_arguments(parser)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.family not in rule.RULE_FAMILIES:
        raise SystemExit(f"{args.family} is not a family under or possibly under the rule")
    pool = pools.pool_from_arguments(args)
    tiers = list(rule.TIERS) if args.difficulties is None else [rule.tier_of(rule.tier_key(d)) for d in args.difficulties]
    if args.parameter is not None and len(tiers) != 1:
        raise SystemExit("--parameter names one tier's parameter: pass exactly one --difficulties")
    pilots = None
    if args.n is None or args.parameter is None:
        pilots = pc.load_pilots(args.pilots)
        fam = pilots["families"].get(args.family)
        if not fam or not fam.get("under_rule"):
            raise SystemExit(f"the pilots do not put {args.family} under the rule")
    registered = (pool.is_acceptance_pool and args.n is None and args.parameter is None
                  and args.pilots.resolve() == pc.PILOTS_PATH.resolve())
    out_dir = pools.resolve_out_dir(args.out_dir, KIND, registered)

    all_passed = True
    for tier in tiers:
        pilot_tier = None if pilots is None else pilots["families"][args.family]["tiers"][rule.tier_key(tier)]
        n = rule.at_pop_c_size(pilot_tier["rho"]) if args.n is None else args.n
        pools.refuse_pool_seeds(pool, n, registered)
        if args.parameter is not None:
            parameter = args.parameter
        else:
            parameter = rule.calibrated_parameter(args.family, tier)
            if parameter is None:
                raise SystemExit(f"{args.family} has no entry at {tier} in "
                                 f"{rule.PRECISION_CALIBRATIONS_PATH}: AT-POP-C runs after the calibrations")
        result = run_tier(args.family, tier, parameter, n, pool, pilot_tier, out_dir, registered)
        print(f"{pools.cell_name(args.family, tier)}: predicted L0 AUROC {result['predicted_auroc']:.4f} "
              f"(gap {result['gap']:.3g}) -> {'PASS' if result['passed'] else 'FAIL'}", flush=True)
        all_passed &= result["passed"]
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
