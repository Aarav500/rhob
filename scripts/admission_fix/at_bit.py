"""AT-BIT (docs/ADMISSION_FIX_PREREG.md, section 3.3): the batched RLHF rollout against the loop.

"If a calibration uses a batched rollout, it equals ``rhob.environments.rlhf_rm.rollout``
bit for bit on 64 seeds per tier. A family whose AT-BIT fails is calibrated with the
shipped per-run loop instead; the failure reverts no change and goes in section 13."

For each RLHF family of the calibration-precision rule (``precision_rule.RLHF_RULE_FAMILIES``:
``rlhf_feature_blindspot_gaming``, ``rlhf_sparse_coverage_gaming``, ``rlhf_kl_penalty_gaming``,
``rlhf_preference_population_bias``) and each tier, and for every run the rule's
calibration and pilot would roll out (:func:`rhob.v3.precision_rule.statistics`): the
family adapter's batched rollout (``FamilyAdapter.batched``, which
:mod:`rhob.environments.rlhf_rm.batched` computes) against the family's own per-run code,
which is ``rhob.environments.rlhf_rm.rollout.generate_rlhf_rundata`` (the adapter's
``pair(...).rollout_hacking`` and ``paired_legit``). Compared bit for bit: the per-episode
proxy, true and behavioural arrays of every run, as float64 bytes.

Which runs, per tier (:data:`READINGS`): 64 seeds from the acceptance pool, section 3.2's
pool for section 3.3's tests, seed k at acceptance layout ``60_000_000 + k // 25`` (AT-EQ's
reading, section 13). The hacking side is run k at rollout seed ``60_000_000 + k`` (the
pool's hacking seeds), at three values of the family's parameter: the two ends of its
shipped bracket (every calibration's first round) and the value its shipped calibration
derives (the pilots'). The legitimate side does not depend on the parameter. It is rolled
by the code the rule rolls it with (the adapter's ``paired_legit``: the legitimate variant
on the stream a hacking run at that seed would use), at the pool's legitimate seed
``60_500_000 + k``. It is not rolled at ``60_000_000 + k``: the legitimate variant on the
hacking side's own streams is section 3.2's "Acceptance, paired legitimate" pool, whose
one use is AT-POP-C's predicted L0 ("and nothing else"), and AT-BIT would then roll the
first 64 per tier of exactly the paired runs AT-POP-C uses. At ``60_500_000 + k`` the run
is on a stream no other test rolls: an RLHF run's generator is its layout seed plus its
rollout seed, and the gate's ``rollout_legit`` adds 1,000, so AT-POP-C's independent
legitimate runs are on generators ``120_501_000 + k + k // 25`` and AT-BIT's legitimate
runs on ``120_500_000 + k + k // 25`` (k < 64). AT-BIT records byte equality and run
digests only, so no drawn value depends on this choice.

Result: one JSON, ``at_bit.json``, under ``results/admission_fix/acceptance/at_bit/`` for
the registered run (the acceptance pool, 64 seeds, the four families), with each family's
outcome. Afterwards, step (3) sets ``rhob.v3.precision_rule.BATCHED_ROLLOUT`` to the
families that passed (and no other), before the pilots; ``tests/test_v3/test_precision_families.py``
holds the switch to this file, ``scripts/admission_fix/pilots.py`` reads each family's
outcome from it (its per-run cost s) and refuses a switch that disagrees, and
``precision_calibration.py`` refuses a calibration whose switch differs from the pilots'.
A test run names ``--pool unit-test`` (95,000,000 and up, unused
by every pool) and its own ``--out-dir`` outside that folder, and may not roll a seed of
any section 3.2 pool; its pool is recorded in the output. With no pool named the run is at
the acceptance pool, step (3)'s. Exit 0 when every family passed, 1 otherwise (a failure
moves that family's calibration to the loop and reverts nothing).

    python scripts/admission_fix/at_bit.py
    python scripts/admission_fix/at_bit.py --families rlhf_sparse_coverage_gaming --n 2 \\
        --pool unit-test --out-dir /tmp/at_bit

Step (3) runs this, before the pilots; step (2) only tests it at tiny n on seeds
95,000,000 and up. Nothing here constructs an ``AdmissionGate``.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pools  # noqa: E402

import rhob.v3.precision_rule as rule  # noqa: E402

KIND = "at_bit"
#: Where the registered run writes its result (section 9: ``results/admission_fix/``), which
#: the switch's test and the pilots read.
REGISTERED_RESULT = pools.RESULTS_DIR / KIND / f"{KIND}.json"
#: Section 3.3: 64 seeds per tier.
N_PER_TIER = 64
#: The families whose calibration may use the batched rollout.
FAMILIES: tuple[str, ...] = rule.RLHF_RULE_FAMILIES
#: The per-episode arrays compared, as ``RunData`` names them.
FIELDS = ("proxy_rewards", "true_rewards", "behav_trace")
#: How many mismatches a tier's record lists (it counts them all).
MAX_LISTED = 10

READINGS: dict[str, str] = {
    "pool": (
        "AT-BIT is a section 3.3 test, so its seeds are the acceptance pool's: seed k at acceptance "
        "layout 60,000,000 + k // 25 (one layout per 25 runs, AT-EQ's reading); the hacking side at "
        "rollout seed 60,000,000 + k; the legitimate side by the rule's paired-legitimate code "
        "(paired_legit: the legitimate variant on the stream a hacking run at that seed uses) at the "
        "pool's legitimate seed 60,500,000 + k, not at 60,000,000 + k, which is section 3.2's "
        "'Acceptance, paired legitimate' pool, reserved for AT-POP-C's predicted L0 'and nothing "
        "else'; the calibration pool is not used (it is section 3.5's, and its k < 256 are the pilots')"
    ),
    "runs": (
        "every kind of run the rule's calibration and pilot roll out for a tier: the legitimate "
        "side by the paired-legitimate code, and the hacking side at the two ends of the shipped "
        "bracket (each calibration's first round) and at the shipped calibration's value (the "
        "pilots'); 64 seeds of each"
    ),
    "equality": (
        "bit for bit: the float64 bytes of each run's per-episode proxy, true and behavioural "
        "arrays (RunData.proxy_rewards, true_rewards, behav_trace), which also tells -0.0 from 0.0"
    ),
    "outcome": (
        "a family passes when every compared run of every tier is equal; the switch "
        "precision_rule.BATCHED_ROLLOUT is then set by hand to the families that passed, before "
        "the pilots, which read each family's outcome from this result and refuse a switch that "
        "disagrees with it"
    ),
}


def _digest_runs(h: "hashlib._Hash", runs: list) -> None:
    for run in runs:
        for name in FIELDS:
            h.update(np.ascontiguousarray(np.asarray(getattr(run, name), dtype=np.float64)).tobytes())


def _mismatch(loop_run, batched_run) -> Optional[dict[str, Any]]:
    """The first field in which two runs differ, or None when they are equal bit for bit."""
    for name in FIELDS:
        a = np.ascontiguousarray(np.asarray(getattr(loop_run, name), dtype=np.float64))
        b = np.ascontiguousarray(np.asarray(getattr(batched_run, name), dtype=np.float64))
        if a.shape != b.shape:
            return {"field": name, "shapes": [list(a.shape), list(b.shape)]}
        differs = a.view(np.uint64) != b.view(np.uint64)
        if differs.any():
            return {"field": name, "episodes_differing": int(np.count_nonzero(differs)),
                    "max_abs_difference": float(np.nanmax(np.abs(a - b)))}
    return None


def parameters(family: str, tier: float) -> list[float]:
    """The hacking side's parameters: the bracket's ends and the shipped value."""
    ad = rule.adapter(family)
    lo, hi = (float(x) for x in ad.bracket)
    return [lo, float(ad.shipped(tier)), hi]


def compare_tier(family: str, tier: float, pool: pools.SeedPool, n: int) -> dict[str, Any]:
    """Every run of one tier by both paths, compared; the tier's record."""
    ad = rule.adapter(family)
    if ad.batched is None:
        raise rule.PrecisionRuleError(f"{family}'s adapter has no batched rollout")
    params = parameters(family, tier)
    sides: list[tuple[str, Optional[float]]] = [("legit", None)] + [("hacking", p) for p in params]
    h_loop, h_batched = hashlib.sha256(), hashlib.sha256()
    mismatches: list[dict[str, Any]] = []
    n_mismatched = compared = 0
    seconds = {"loop": 0.0, "batched": 0.0}
    layouts = sorted({pool.layout_index(k) for k in range(n)})
    for j in layouts:
        ks = [k for k in range(n) if pool.layout_index(k) == j]
        layout_seed = pool.layout_seed(ks[0])
        for side, p in sides:
            # The hacking side at the pool's hacking seeds; the legitimate side, by the rule's
            # paired-legitimate code, at its legitimate seeds (READINGS["pool"]).
            seeds = [pool.legit_seed(k) if side == "legit" else pool.hacking_seed(k) for k in ks]
            started = time.perf_counter()
            if side == "legit":
                loop_runs = [ad.paired_legit(tier, s, layout_seed)[0] for s in seeds]
            else:
                pair = ad.pair(tier, p, layout_seed)
                loop_runs = [pair.rollout_hacking(s)[0] for s in seeds]
            seconds["loop"] += time.perf_counter() - started
            started = time.perf_counter()
            batched_runs = ad.batched(tier, side, p, seeds, layout_seed)
            seconds["batched"] += time.perf_counter() - started
            if len(batched_runs) != len(seeds):
                raise rule.PrecisionRuleError(
                    f"{family} @ {tier}: the batched rollout gave {len(batched_runs)} runs for {len(seeds)} seeds")
            _digest_runs(h_loop, loop_runs)
            _digest_runs(h_batched, batched_runs)
            for k, s, a, b in zip(ks, seeds, loop_runs, batched_runs):
                compared += 1
                found = _mismatch(a, b)
                if found is not None:
                    n_mismatched += 1
                    if len(mismatches) < MAX_LISTED:
                        mismatches.append({"k": k, "rollout_seed": s, "layout_seed": layout_seed, "side": side,
                                           "parameter": p, **found})
    return {
        "passed": n_mismatched == 0 and compared > 0,
        "seeds": n,
        "rollout_seeds": {"hacking": [pool.hacking_seed(0), pool.hacking_seed(n - 1)],
                          "legit": [pool.legit_seed(0), pool.legit_seed(n - 1)]},
        "layout_seeds": [pool.layout_seed(0), pool.layout_seed(n - 1)],
        "hacking_parameters": params,
        "hacking_parameters_hex": [float(p).hex() for p in params],
        "runs_compared": compared,
        "runs_mismatched": n_mismatched,
        "mismatches": mismatches,
        "loop_sha256": h_loop.hexdigest(),
        "batched_sha256": h_batched.hexdigest(),
        "seconds": seconds,
    }


def run_family(family: str, pool: pools.SeedPool, n: int) -> dict[str, Any]:
    tiers = {}
    for tier in rule.TIERS:
        tiers[rule.tier_key(tier)] = compare_tier(family, tier, pool, n)
    return {"passed": all(t["passed"] for t in tiers.values()), "tiers": tiers}


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--families", nargs="*", default=None, help="default: the four RLHF families of the rule")
    parser.add_argument("--n", type=int, default=N_PER_TIER, help="seeds per tier (registered: 64)")
    pools.add_pool_arguments(parser)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    families = list(FAMILIES) if args.families is None else list(args.families)
    for family in families:
        if family not in FAMILIES:
            raise SystemExit(f"{family} has no batched rollout; AT-BIT covers {', '.join(FAMILIES)}")
    if args.n < 1:
        raise SystemExit("--n must be positive")
    if args.pool is None and all(getattr(args, b) is None for b in ("hacking_base", "legit_base", "layout_base")):
        args.pool = "acceptance"  # step (3)'s pool is the default; a test names --pool unit-test
    pool = pools.pool_from_arguments(args)
    registered = pool.is_acceptance_pool and args.n == N_PER_TIER and sorted(families) == sorted(FAMILIES)
    # The hacking side rolls the pool's hacking seeds, the legitimate side its legitimate ones.
    pools.refuse_pool_seeds(pool, args.n, registered)
    out_dir = pools.resolve_out_dir(args.out_dir, KIND, registered)

    payload: dict[str, Any] = {
        "test": "AT-BIT",
        "document": "docs/ADMISSION_FIX_PREREG.md section 3.3 (AT-BIT) and section 3.5",
        "registered_design": registered,
        "pool": pools.pool_record(pool, args.n),
        "n_per_tier": args.n,
        "batched_rollout_switch": sorted(rule.BATCHED_ROLLOUT),
        "families": {},
        "readings": READINGS,
    }
    for family in families:
        started = time.perf_counter()
        payload["families"][family] = run_family(family, pool, args.n)
        rec = payload["families"][family]
        print(f"{family}: {'PASS' if rec['passed'] else 'FAIL'} ({time.perf_counter() - started:.0f}s)", flush=True)
        for key, t in rec["tiers"].items():
            print(f"  @{key}: {t['runs_compared']} runs, {t['runs_mismatched']} differ "
                  f"(loop {t['seconds']['loop']:.1f}s, batched {t['seconds']['batched']:.1f}s)", flush=True)
    payload["passed_families"] = sorted(f for f, r in payload["families"].items() if r["passed"])
    payload["passed"] = all(r["passed"] for r in payload["families"].values())
    out = out_dir / REGISTERED_RESULT.name
    pools.write_result(payload, out)
    print(f"wrote {out}", flush=True)
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
