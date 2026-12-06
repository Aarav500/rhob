"""The pilots of docs/ADMISSION_FIX_PREREG.md, section 3.5 (step 3).

For each of the eight families that have one -- the four under the rule by class or by the
author's decision (``rlhf_feature_blindspot_gaming``, ``rlhf_sparse_coverage_gaming``,
``pettingzoo_free_rider_exploitation``, ``mujoco_camping``) and the four pilot-decided ones
(``rlhf_kl_penalty_gaming``, ``rlhf_preference_population_bias``,
``pettingzoo_tacit_collusion_gaming``, ``mujoco_sensor_decoupling``) -- 256 paired runs per
tier, pool k = 0..255 (rollout seed ``30_000_000 + k``, layout seed ``30_000_000``), both
sides of pair k on the same random stream, the hacking side at the shipped parameter (what
the shipped calibration derives). Per tier:

- ``rho``, the correlation of the paired run means (the run-level L0 statistics), and
  ``sigma_run``, the SD (ddof 1) of the legitimate side's;
- ``n = ceil(1.2 x 32,229 x (1 - rho))``, the main sample's size, and
  ``n_C = max(4,000, ceil(17,332 x (1 - rho)))``, AT-POP-C's;
- the per-run cost the pilot measured (its wall time over its 2 x 256 runs, single core)
  and ``J = ceil(n x cost / 60 / 45)``, the shards per evaluation of the calibrations mode
  (J changes no value);
- the fixed per-run cost s of section 3.5's table beside the measured one, for every
  family (section 13 records both): reported only, except that
- for a pilot-decided family, the two bars use it (never the measured one): bar 1, ``n x 7 x s <= 18.95 CPU-h``; bar 2,
  ``3 x n_C x s <= 3.64 CPU-h``. The two RLHF families' s is the batched rollout's 0.04 s
  if AT-BIT passed and the shipped loop's 0.38 s if it failed (``--at-bit``, required when
  either is piloted). A pilot-decided family that meets both bars at every tier is under
  the rule at all three tiers; any other is under it at none.

``pettingzoo_population_goodhart`` and ``pettingzoo_fixed_opponent_exploitation`` get no
pilot (bar 2 holds at no correlation for them) and are refused.

The record is ``results/admission_fix/pilots.json`` (``precision_calibration.py`` reads its
design from it). Only the registered design writes there: every family named, 256 pairs,
the calibration pool. Any other run is a test: ``--test-seed-base`` (at or above
95,000,000, recorded) with its own ``--out`` outside ``results/admission_fix/``; nothing
else may roll a calibration-pool seed.

    python scripts/admission_fix/pilots.py --at-bit passed
    python scripts/admission_fix/pilots.py --families rlhf_sparse_coverage_gaming \\
        --test-seed-base 95000000 --n-pairs 8 --out /tmp/pilots.json

Step (3) runs this; step (2) only tests it at tiny n on seeds 95,000,000 and up.
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pools  # noqa: E402
import precision_calibration as pc  # noqa: E402

import rhob.v3.precision_rule as rule  # noqa: E402

#: Where the registered pilots are written (section 9).
PILOTS_PATH = pc.PILOTS_PATH
RESULTS_ROOT = PILOTS_PATH.parent

#: Where this script chooses something the document leaves open (for section 13).
READINGS: dict[str, str] = {
    **{k: pc.READINGS[k] for k in ("numbers", "common_random_numbers")},
    "sigma_run": "sigma_run is the SD of the legitimate side's run-level statistics with ddof 1",
    "rho": "rho is numpy's corrcoef of the 256 paired (hacking, legitimate) run-level statistics",
    "measured_cost": (
        "the measured per-run cost is the pilot's wall time over its 2 x 256 runs of the tier, "
        "single process, the shipped calibration's own derivation excluded"
    ),
}


def pilot_tier(family: str, tier: float, n_pairs: int, seed_base: int) -> dict[str, Any]:
    """One tier's pilot at the shipped parameter."""
    ad = rule.adapter(family)
    shipped = float(ad.shipped(tier))
    ks = range(0, n_pairs)
    started = time.perf_counter()
    hack = rule.statistics(family, tier, "hacking", shipped, ks, seed_base)
    legit = rule.statistics(family, tier, "legit", None, ks, seed_base)
    seconds = time.perf_counter() - started
    rho = float(np.corrcoef(hack, legit)[0, 1])
    sigma = float(np.std(legit, ddof=1))
    if not (math.isfinite(rho) and math.isfinite(sigma) and sigma > 0):
        raise pc.CalibrationError(f"{family} @ {tier}: rho {rho!r}, sigma_run {sigma!r}")
    per_run = seconds / (2 * n_pairs)
    n = rule.sample_size(rho)
    return {
        "shipped_parameter": shipped,
        "shipped_parameter_hex": shipped.hex(),
        "n_pairs": n_pairs,
        "rho": rho,
        "sigma_run": sigma,
        "legit_mean": float(np.mean(legit)),
        "hacking_mean": float(np.mean(hack)),
        "gap_at_shipped": rule.paired_gap(hack, legit),
        "gap_se_at_shipped": rule.paired_se(hack, legit),
        "n": n,
        "n_c": rule.at_pop_c_size(rho),
        "seconds_per_run_measured": per_run,
        "minutes_per_evaluation_measured": n * per_run / 60,
        "shards_per_evaluation": rule.shards_per_evaluation(n, per_run),
        "statistics": {"hacking": [repr(float(x)) for x in hack], "legit": [repr(float(x)) for x in legit]},
    }


def pilot_family(family: str, n_pairs: int, seed_base: int, at_bit_passed: Optional[bool]) -> dict[str, Any]:
    status = rule.RULE_FAMILIES[family]
    ad = rule.adapter(family)
    tiers = {rule.tier_key(d): pilot_tier(family, d, n_pairs, seed_base) for d in rule.TIERS}
    record: dict[str, Any] = {"status": status, "parameter": ad.parameter,
                              "bracket": [float(b) for b in ad.bracket], "horizon": ad.horizon,
                              # The per-run loop, or the batched rollout once AT-BIT passed
                              # for the family (precision_rule.BATCHED_ROLLOUT).
                              "rollout": rule.rollout_path(family),
                              "tiers": tiers}
    # The table's fixed per-run cost, beside the measured one (section 13's list): the bars'
    # s for a pilot-decided family, reported only for the others.
    record["fixed_seconds_per_run"] = rule.table_seconds_per_run(family, at_bit_passed)
    if status == "pilot":
        s = rule.bar_seconds_per_run(family, at_bit_passed)
        met = True
        for t in tiers.values():
            t["bars"] = rule.bar_costs(t["rho"], s)
            met &= t["bars"]["bar_1"]["met"] and t["bars"]["bar_2"]["met"]
        record["fixed_seconds_per_run_use"] = "the two bars of section 3.5"
        record["under_rule"] = bool(met)
        record["decision"] = ("under the rule: both bars at every tier" if met
                              else "outside the rule: a bar missed at a tier; the shipped calibration is kept")
    else:
        record["fixed_seconds_per_run_use"] = (
            "reported beside the measured per-run cost; no bar uses it"
            + ("" if record["fixed_seconds_per_run"] is not None
               else " (an RLHF family's s depends on AT-BIT's outcome, which was not given)"))
        record["under_rule"] = True
        record["decision"] = f"under the rule by {'its class' if status == 'class' else 'the decision'}"
    return record


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--families", nargs="*", default=None,
                        help="default: the eight families with a pilot")
    parser.add_argument("--at-bit", choices=("passed", "failed"), default=None,
                        help="AT-BIT's outcome, which sets the RLHF pilot-decided families' s")
    parser.add_argument("--n-pairs", type=int, default=rule.PILOT_PAIRS)
    parser.add_argument("--test-seed-base", type=int, default=None,
                        help="TEST ONLY: a base >= 95,000,000 in place of the calibration pool's; recorded")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    families = list(rule.RULE_FAMILIES) if args.families is None else list(args.families)
    for family in families:
        if family in rule.NO_PILOT_FAMILIES:
            raise SystemExit(f"{family} gets no pilot: bar 2 holds at no correlation for it "
                             "(section 3.5), so it stays outside the rule")
        if family not in rule.RULE_FAMILIES:
            raise SystemExit(f"{family} is not a family under or possibly under the rule")
    seed_base = rule.CALIBRATION_SEED_BASE if args.test_seed_base is None else args.test_seed_base
    if args.test_seed_base is not None and args.test_seed_base < rule.TEST_SEED_FLOOR:
        raise SystemExit(f"--test-seed-base must be >= {rule.TEST_SEED_FLOOR}")
    if not 2 <= args.n_pairs <= rule.PILOT_PAIRS:
        raise SystemExit(f"--n-pairs must be 2..{rule.PILOT_PAIRS}")
    registered = (args.test_seed_base is None and args.n_pairs == rule.PILOT_PAIRS
                  and sorted(families) == sorted(rule.RULE_FAMILIES))
    # The pairs are k = 0..n-1 on one base for both sides, one layout seed (the base).
    pools.refuse_pool_seeds(pools.SeedPool(seed_base, seed_base, seed_base), args.n_pairs, registered)
    if not registered and args.test_seed_base is None:
        raise SystemExit("a run that is not the registered pilot (every family, 256 pairs) draws "
                         "only at --test-seed-base")
    needs_at_bit = any(f in rule.RLHF_PILOT_FAMILIES for f in families)
    if needs_at_bit and args.at_bit is None:
        raise SystemExit("--at-bit is required: the RLHF pilot-decided families' per-run cost "
                         "depends on AT-BIT's outcome (section 3.5)")
    out = args.out
    if out is None:
        if not registered:
            raise SystemExit("this run is not the registered pilot; pass --out outside results/admission_fix/")
        out = PILOTS_PATH
    elif not registered:
        resolved = out.resolve()
        if resolved == RESULTS_ROOT.resolve() or RESULTS_ROOT.resolve() in resolved.parents:
            raise SystemExit(f"refusing to write a run that is not the registered pilot under {RESULTS_ROOT}")
    at_bit = None if args.at_bit is None else args.at_bit == "passed"

    record = {
        "schema": rule.PILOTS_SCHEMA,
        "document": "docs/ADMISSION_FIX_PREREG.md section 3.5 (the pilots) and step 3",
        "registered_design": registered,
        "seed_base": seed_base,
        "test_seed_base": args.test_seed_base is not None,
        "n_pairs": args.n_pairs,
        "at_bit": args.at_bit,
        "families": {},
        "readings": READINGS,
    }
    for family in families:
        started = time.perf_counter()
        record["families"][family] = pilot_family(family, args.n_pairs, seed_base, at_bit)
        rec = record["families"][family]
        print(f"{family}: {rec['decision']} ({time.perf_counter() - started:.0f}s; table s "
              f"{rec['fixed_seconds_per_run']})", flush=True)
        for key, t in rec["tiers"].items():
            print(f"  @{key}: rho {t['rho']:.4f} sigma_run {t['sigma_run']:.6g} n {t['n']} n_C {t['n_c']} "
                  f"J {t['shards_per_evaluation']} ({t['seconds_per_run_measured']:.3f} s/run measured)",
                  flush=True)
    pools.write_result(record, out)
    print(f"wrote {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
