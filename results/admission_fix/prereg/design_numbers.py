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
    return out


if __name__ == "__main__":
    res = main()
    Path(__file__).with_name("design_numbers.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
