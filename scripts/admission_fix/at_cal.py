"""AT-CAL (docs/ADMISSION_FIX_PREREG.md, section 3.3) for the families under the rule.

"The calibration follows section 3.5, as the calibration job of section 3.5 derived it,
and the achieved SE of the paired gap, computed from the main sample, is at most 1.1 times
the bar." Run from ``src/rhob/v3/precision_calibrations.json`` (step 3: after the
``calibrations`` mode wrote it) and the evaluations it was derived from
(``results/admission_fix/calibrations/``), for every tier of every family the pilots put
under the rule (``results/admission_fix/pilots.json``). A tier passes when:

- its family has an entry, and the tier stopped on the stop signal (``|gap| <= tol``); a
  tier whose bracket ends gave gaps of the same sign, whose brentq returned or raised
  without the stop signal, or that reached its sixteenth hacking evaluation without
  stopping, ended without stopping and fails (its family has no entry);
- the entry is the derivation's: replaying the committed evaluations from the start gives
  the same value, gaps, n, sigma_run, achieved SE, run ids and module digests, bit for bit;
- the achieved SE of the paired gap at the value, over the main sample's n pairs, is at
  most ``1.1 x 0.00788 sigma_run`` (sigma_run the pilot's, as tol's);
- every module digest the entry records is the code's here (a module that changed after
  the derivation means the family is derived again, section 3.5).

A family passes when all three tiers do. One JSON per (family, tier),
``at_cal.<family>@<d>.json``, under ``results/admission_fix/acceptance/at_cal/`` for the
registered run; a test (``--test-seed-base``, at or above 95,000,000; recorded) names its
own inputs and ``--out-dir`` outside that folder. Exit 0 when every tier passed, 1 when any
failed. Nothing here rolls out a family.

    python scripts/admission_fix/at_cal.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pools  # noqa: E402
import precision_calibration as pc  # noqa: E402

import rhob.v3.precision_rule as rule  # noqa: E402

KIND = "at_cal"


def check_tier(state: pc.TierState, evs: dict[int, dict[str, Any]],
               family_entry: Optional[dict[str, Any]], without: Optional[dict[str, Any]]) -> dict[str, Any]:
    d = state.design
    bar = rule.AT_CAL_SE_FACTOR * rule.se_bar(d.sigma_run)
    result: dict[str, Any] = {
        "family": d.family, "difficulty": d.tier, "n": d.n, "sigma_run": d.sigma_run, "rho": d.rho,
        "tol": d.tol, "se_bar": rule.se_bar(d.sigma_run), "se_limit": bar,
        "state": state.status, "summary": state.summary(),
    }
    checks: dict[str, Any] = {}
    checks["stopped_on_the_stop_signal"] = {"passed": state.status == "stopped",
                                            "detail": state.failure or "stopped"}
    if state.status != "stopped":
        result["checks"] = checks
        result["without_entry"] = without
        result["passed"] = False
        return result
    derived = pc.tier_entry(state, evs)
    tier_rec = (family_entry or {}).get("tiers", {}).get(d.tier_key)
    checks["entry_exists"] = {"passed": tier_rec is not None}
    checks["entry_is_the_derivation"] = {
        "passed": tier_rec == derived,
        "detail": None if tier_rec == derived else sorted(
            k for k in derived if (tier_rec or {}).get(k) != derived[k])}
    checks["achieved_se"] = {"passed": derived["achieved_se"] <= bar,
                             "achieved_se": derived["achieved_se"],
                             "achieved_se_run_sd": derived["achieved_se_run_sd"], "limit": bar}
    now = rule.module_digests(d.family)
    moved = sorted(m for m, digest in derived["modules"].items() if now.get(m) != digest)
    added = sorted(set(now) - set(derived["modules"]))
    checks["modules_are_the_codes"] = {"passed": not moved and not added, "moved": moved, "added": added}
    result["value"] = derived["value"]
    result["value_hex"] = derived["value_hex"]
    result["evaluations"] = derived["evaluations"]
    result["checks"] = checks
    result["passed"] = all(c["passed"] for c in checks.values())
    return result


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--calibrations", type=Path, default=rule.PRECISION_CALIBRATIONS_PATH)
    parser.add_argument("--committed", type=Path, default=pc.CALIBRATIONS_DIR)
    parser.add_argument("--pilots", type=Path, default=pc.PILOTS_PATH)
    parser.add_argument("--test-seed-base", type=int, default=None,
                        help="TEST ONLY: inputs derived at this base (>= 95,000,000); recorded")
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    registered = (args.test_seed_base is None
                  and args.calibrations.resolve() == rule.PRECISION_CALIBRATIONS_PATH.resolve()
                  and args.committed.resolve() == pc.CALIBRATIONS_DIR.resolve()
                  and args.pilots.resolve() == pc.PILOTS_PATH.resolve())
    out_dir = pools.resolve_out_dir(args.out_dir, KIND, registered)
    try:
        doc = rule.load(args.calibrations, args.test_seed_base)
    except rule.PrecisionCalibrationsError as exc:
        raise SystemExit(f"AT-CAL: {exc}") from exc
    if doc is None:
        raise SystemExit(f"AT-CAL runs from {args.calibrations}, which does not exist yet "
                         "(the calibrations mode writes it, step 3)")
    pilots = pc.load_pilots(args.pilots, args.test_seed_base)
    reverted = {f for f, r in doc["without_entry"].items() if "reverted" in r}
    design_list = pc.designs(pilots, reverted=reverted)
    evaluations = pc.drop_reverted(pc.load_evaluations(args.committed), reverted)
    all_passed = True
    for state in pc.states(design_list, evaluations):
        d = state.design
        result = check_tier(state, evaluations.get((d.family, d.tier_key), {}),
                            doc["families"].get(d.family), doc["without_entry"].get(d.family))
        payload = {
            "schema": "rhob.admission_fix.at_cal/1",
            "test": "AT-CAL",
            "document": "docs/ADMISSION_FIX_PREREG.md sections 3.3 and 3.5",
            "registered_design": registered,
            "test_seed_base": args.test_seed_base,
            "readings": pc.READINGS,
            **result,
        }
        pools.write_result(payload, out_dir / f"{pools.result_stem(KIND, d.family, d.tier)}.json")
        print(f"{pools.cell_name(d.family, d.tier)}: AT-CAL {'PASS' if result['passed'] else 'FAIL'} "
              f"({state.summary()})", flush=True)
        all_passed &= result["passed"]
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
