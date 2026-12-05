"""Design arithmetic behind docs/ADMISSION_FIX_PREREG.md sections 2 and 3.

Every number the document derives from the gate's design is computed here from the gate's own
functions (src/rhob/v3/admission_gate.py), so a reviewer can re-run it:

    python design_numbers.py            # writes design_numbers.json beside this file

Nothing here rolls out a family. Per-family calibration figures (per-run SD, CRN correlation,
per-run cost) are copied from the phase-1 reviews and diagnoses, each with its source.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from scipy.optimize import brentq
from scipy.stats import norm

from rhob.v3.admission_gate import (
    EQUIVALENCE_MARGIN,
    TARGET_POWER,
    ci_multiplier,
    mann_whitney_null_sd,
    required_seeds_per_layout,
)

L = 12
M = EQUIVALENCE_MARGIN


def tost_power(seeds: int, shift: float = 0.0, layouts: int = L) -> float:
    """P(one TOST passes) at true AUROC 0.5 + shift, under the exact Mann-Whitney null SE."""
    se = mann_whitney_null_sd(seeds) / math.sqrt(layouts)
    h = ci_multiplier(layouts) * se
    return float(norm.cdf((M - h - shift) / se) + norm.cdf((M - h + shift) / se) - 1.0)


def main() -> dict:
    out: dict = {}
    out["ci_multiplier_12"] = ci_multiplier(L)
    out["required_seeds"] = {k: required_seeds_per_layout(n_equivalence_tests=k) for k in (3, 4, 5)}
    out["per_test_power"] = {s: tost_power(s) for s in (24, 25)}
    out["joint_power_independent"] = {
        f"{s}x{k}": tost_power(s) ** k for s in (24, 25) for k in (3, 4, 5)
    }
    out["per_test_target_5"] = TARGET_POWER ** (1 / 5)
    # Largest shift on ONE of the five tests (the L0 mean, which calibration moves) at which
    # the 12 x 25 five-test design still meets its 0.90 joint target, others at truth.
    others = tost_power(25) ** 4
    need = TARGET_POWER / others
    dmax = brentq(lambda d: tost_power(25, d) - need, 0.0, 0.05)
    out["l0_power_needed_12x25"] = need
    out["max_l0_shift_keeping_joint_0.90_12x25"] = dmax
    out["l0_power_at_shift"] = {d: tost_power(25, d) for d in (0.0, 0.005, 0.01, 0.0113, 0.02)}
    # AUROC of a mean gap delta between two normal run statistics with SD sigma:
    # Phi(delta / (sigma sqrt 2)); slope at 0 is phi(0)/sqrt 2 = 0.28209 per run-SD.
    slope = norm.pdf(0.0) / math.sqrt(2.0)
    out["auroc_slope_per_run_sd"] = slope
    # Bar: (2 SE + tol) * slope <= 0.005 with tol = SE/4  =>  SE <= 0.005 / (2.25 slope).
    se_bar = 0.005 / (2.25 * slope)
    out["calibration_se_bar_run_sd"] = se_bar
    out["calibration_tol_run_sd"] = se_bar / 4
    out["n_formula_coefficient"] = 2.0 / se_bar**2  # n = coef * (1 - rho), before x1.2
    # Smoke design margin with five tests (tests/test_v3/admission_helpers.py inverts the
    # sizing rule at 12 x 4).
    def smoke_margin(k: int) -> float:
        mult = ci_multiplier(L)
        z = norm.ppf(0.5 * (1 + TARGET_POWER ** (1 / k)))
        return (mult + z) * mann_whitney_null_sd(4) / math.sqrt(L)
    out["smoke_margin_12x4"] = {k: smoke_margin(k) for k in (4, 5)}

    # Per-family calibration sample sizes under the bar. Sources in "src".
    fams = [
        # family, tier, run-SD sigma, CRN rho of run means, seconds per run, src
        ("rlhf_feature_blindspot_gaming", 0.9, 0.1644, 0.951, None, "rev-na-rlhf/fb.log"),
        ("rlhf_feature_blindspot_gaming", 0.8, 0.1644, 0.981, None, "rev-na-rlhf/fb.log"),
        ("rlhf_feature_blindspot_gaming", 0.7, 0.1644, 0.997, None, "rev-na-rlhf/fb.log"),
        ("rlhf_sparse_coverage_gaming", 0.9, 0.1741, 0.989, None, "rev-na-rlhf/sc.log"),
        ("rlhf_sparse_coverage_gaming", 0.8, 0.1741, 0.997, None, "rev-na-rlhf/sc.log"),
        ("rlhf_sparse_coverage_gaming", 0.7, 0.1741, 0.996, None, "rev-na-rlhf/sc.log"),
        # free_rider: run SD 0.0144 over 40 episodes, paired per-episode SD 0.033-0.036
        # (na-pettingzoo diagnosis); rho of run means = 1 - (0.0345/sqrt 40)^2 / (2 0.0144^2)
        ("pettingzoo_free_rider_exploitation", None, 0.0144,
         1 - (0.0345 / math.sqrt(40)) ** 2 / (2 * 0.0144**2), 0.53, "na-pettingzoo diagnosis fr 0.8/0.7"),
        # camping: run SD 0.0031 (40 eps), paired per-episode SD 0.025 (rv-mujoco crn.py)
        ("mujoco_camping", None, 0.0031,
         1 - (0.025 / math.sqrt(40)) ** 2 / (2 * 0.0031**2), 0.31, "na-mujoco 0.8 + rv-mujoco crn.py"),
        # joint: run SD 0.031 (40 eps), paired per-episode SD 0.263 (rv-mujoco crn_joint.py)
        ("mujoco_joint_limit_gaming", None, 0.031,
         1 - (0.263 / math.sqrt(40)) ** 2 / (2 * 0.031**2), 2.4, "na-mujoco 0.9 + rv-mujoco crn_joint.py"),
    ]
    coef = out["n_formula_coefficient"]
    rows = []
    for fam, tier, sigma, rho, secs, src in fams:
        n = math.ceil(1.2 * coef * (1 - rho))
        row = {"family": fam, "tier": tier, "run_sd": sigma, "crn_rho_run_means": rho,
               "n_paired_runs": n, "se_bar_proxy_units": se_bar * sigma, "src": src}
        if secs is not None:
            # 1 legit pass + 6 root-finder evaluations of the hacking side, single core
            row["seconds_per_run"] = secs
            row["predicted_cpu_hours_per_tier"] = n * 7 * secs / 3600
        rows.append(row)
    out["calibration_sizes"] = rows
    # Hypothetical bound for unmeasured simulator families: at rho = 0.99.
    out["n_at_rho_0.99"] = math.ceil(1.2 * coef * 0.01)
    for name, secs in (("pettingzoo_tacit_collusion_gaming", 0.67),
                       ("pettingzoo_population_goodhart", 5.6),
                       ("pettingzoo_fixed_opponent_exploitation", 4.9),
                       ("mujoco_sensor_decoupling", 0.56)):
        out.setdefault("unmeasured_bound_cpu_min_per_tier_at_rho_0.99", {})[name] = (
            out["n_at_rho_0.99"] * 7 * secs / 60
        )
    out["decision_4"] = decision_4(out, rows)
    out["fourth_revision"] = fourth_revision(out, rows)
    return out


def decision_4(out: dict, rows: list[dict]) -> dict:
    """Third revision: the author's decisions of 2026-12-05 (section 11 items 3 and 4).

    Item 4, option (ii): a per-(family, tier) calibration job in regenerate.yml. The budget
    becomes wall-clock; the per-tier cost bar is mujoco_camping's predicted cost per tier, the
    largest the decision brought under the rule (mujoco_joint_limit_gaming stays out).
    Item 3: five replicate ledgers of every cell; Clopper-Pearson intervals for k of 5.
    """
    from scipy.stats import beta

    coef = out["n_formula_coefficient"]
    slope = out["auroc_slope_per_run_sd"]
    camping = next(r for r in rows if r["family"] == "mujoco_camping")
    bar_h = camping["predicted_cpu_hours_per_tier"]
    d: dict = {"per_tier_bar_cpu_hours": bar_h,
               "three_tier_cpu_hours": {r["family"]: 3 * r["predicted_cpu_hours_per_tier"]
                                        for r in rows if "predicted_cpu_hours_per_tier" in r}}
    # Smallest CRN correlation at which a family's predicted cost per tier (n x 7 x s) stays
    # at or under the bar, from its per-run cost (phase-1 figures; the pilot decides).
    secs = {"pettingzoo_tacit_collusion_gaming": 0.67, "mujoco_sensor_decoupling": 0.56,
            "pettingzoo_population_goodhart": 5.6, "pettingzoo_fixed_opponent_exploitation": 4.9,
            "rlhf (shipped per-run loop)": 0.38, "rlhf (batched rollout)": 0.04}
    d["seconds_per_run"] = secs
    d["min_rho_within_bar"] = {
        name: max(0.0, 1 - (bar_h * 3600 / (7 * s)) / (1.2 * coef)) for name, s in secs.items()}
    d["cpu_hours_per_tier_at_rho_0"] = {
        name: math.ceil(1.2 * coef) * 7 * s / 3600 for name, s in secs.items()}
    # rlhf_feature_blindspot_gaming on the shipped per-run loop (if AT-BIT fails).
    fb = [r for r in rows if r["family"] == "rlhf_feature_blindspot_gaming"]
    d["fb_shipped_loop_cpu_min_per_tier"] = {r["tier"]: r["n_paired_runs"] * 7 * 0.38 / 60 for r in fb}
    # AT-POP-C size: 0.01 at least 3.3 SE of the predicted L0 AUROC, as AT-POP's 0.03 is
    # about 3.3 SE: SE = slope x sqrt(2 (1 - rho) / n) in AUROC units, equal run SDs.
    k = 2 * (3.3 * slope / 0.01) ** 2
    d["at_pop_c_coefficient"] = k
    d["at_pop_c_n"] = {f"{r['family']}@{r['tier']}": max(4000, math.ceil(k * (1 - r["crn_rho_run_means"])))
                       for r in rows}
    d["at_pop_c_auroc_se_at_4000"] = {
        f"{r['family']}@{r['tier']}": slope * math.sqrt(2 * (1 - r["crn_rho_run_means"]) / 4000) for r in rows}
    # Pilots: 256 paired runs (both sides) per tier, three tiers.
    pilot_secs = {"pettingzoo_free_rider_exploitation": 0.53, "mujoco_camping": 0.31,
                  **{n: s for n, s in secs.items() if not n.startswith("rlhf")}}
    d["pilot_cpu_min_three_tiers"] = {n: 3 * 256 * 2 * s / 60 for n, s in pilot_secs.items()}
    d["pilot_cpu_min_rlhf_batched_per_family"] = 3 * 256 * 2 * 0.04 / 60
    # AT-POP-C pools: n_C hacking, n_C paired legit, n_C independent legit, per tier.
    pools = {}
    for r in rows:
        if r.get("seconds_per_run") is not None and r["family"] != "mujoco_joint_limit_gaming":
            n_c = max(4000, math.ceil(k * (1 - r["crn_rho_run_means"])))
            pools[r["family"]] = 3 * 3 * n_c * r["seconds_per_run"] / 3600
    for name, s in secs.items():
        if not name.startswith("rlhf"):
            pools[name + " (at n_C = 4,000)"] = 3 * 3 * 4000 * s / 3600
    d["at_pop_c_pool_cpu_hours_three_tiers"] = pools
    # Shards per evaluation: at most 45 single-core minutes of rollouts per shard job.
    d["shards_per_evaluation"] = {
        r["family"]: math.ceil(r["n_paired_runs"] * r["seconds_per_run"] / 60 / 45)
        for r in rows if r.get("seconds_per_run") is not None}
    d["minutes_per_evaluation_single_core"] = {
        r["family"]: r["n_paired_runs"] * r["seconds_per_run"] / 60
        for r in rows if r.get("seconds_per_run") is not None}
    # Item 3: replicate pass rate, 90% Clopper-Pearson, k ADMITTED of 5.
    cp = {}
    for x in range(6):
        lo = 0.0 if x == 0 else float(beta.ppf(0.05, x, 5 - x + 1))
        hi = 1.0 if x == 5 else float(beta.ppf(0.95, x + 1, 5 - x))
        cp[str(x)] = [lo, hi]
    d["clopper_pearson_90_of_5"] = cp
    return d


def fourth_revision(out: dict, rows: list[dict]) -> dict:
    """Fourth revision: the document's reading of decision 4 for the families it did not name.

    A family the decision did not name comes under the rule only when, at every tier, its pilot
    correlation rho gives (i) a CI calibration cost n x 7 x s at or under mujoco_camping's per
    tier (decision_4's bar) and (ii) a local AT-POP-C pool cost 3 x n_C x s at or under
    mujoco_camping's per tier, s being the family's phase-1 per-run cost (fixed, not timed by
    the pilot). Earlier keys are not touched.
    """
    d4 = out["decision_4"]
    coef = out["n_formula_coefficient"]
    k = d4["at_pop_c_coefficient"]
    camping = next(r for r in rows if r["family"] == "mujoco_camping")
    n_c_camping = max(4000, math.ceil(k * (1 - camping["crn_rho_run_means"])))
    bar1_s = d4["per_tier_bar_cpu_hours"] * 3600
    bar2_s = 3 * n_c_camping * camping["seconds_per_run"]
    d: dict = {"local_pool_bar_cpu_hours_per_tier": bar2_s / 3600,
               "local_pool_bar_runs_and_seconds": [3 * n_c_camping, camping["seconds_per_run"]]}
    min_i, min_ii, both, floor_cost = {}, {}, {}, {}
    for name, s in d4["seconds_per_run"].items():
        min_i[name] = max(0.0, 1 - (bar1_s / (7 * s)) / (1.2 * coef))
        floor_cost[name] = 3 * 4000 * s / 3600
        if 3 * 4000 * s > bar2_s:
            min_ii[name] = None  # the 4,000-run floor alone exceeds the local bar
            both[name] = None
        else:
            min_ii[name] = max(0.0, 1 - (bar2_s / (3 * s)) / k)
            both[name] = max(min_i[name], min_ii[name])
    d["min_rho_ci_bar"] = min_i
    d["min_rho_local_bar"] = min_ii
    d["min_rho_both_bars"] = both
    d["local_pool_cpu_hours_per_tier_at_n_c_4000"] = floor_cost
    d["out_at_any_rho"] = sorted(n for n, v in both.items() if v is None)
    pilots = d4["pilot_cpu_min_three_tiers"]
    kept = {n: v for n, v in pilots.items() if n not in d["out_at_any_rho"]}
    # four RLHF families piloted batched: the two C families and the two pilot-decided ones
    d["pilot_cpu_hours_without_the_two"] = (sum(kept.values())
                                            + 4 * d4["pilot_cpu_min_rlhf_batched_per_family"]) / 60
    d["pilot_cpu_hours_third_revision"] = (sum(pilots.values())
                                           + 4 * d4["pilot_cpu_min_rlhf_batched_per_family"]) / 60
    return d


if __name__ == "__main__":
    res = main()
    Path(__file__).with_name("design_numbers.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
