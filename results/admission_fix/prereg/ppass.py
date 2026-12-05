"""Reference implementation of the pass probability of docs/ADMISSION_FIX_PREREG.md section 2.3,
and the synthetic coverage check that is its acceptance test (AT-G3).

    python ppass.py            # runs the coverage check, writes ppass_check.json

P(pass) is the probability that a fresh draw of the same design (L = 12 layouts, 25 seeds per
side, a fresh gate seed, the same family code) admits the cell.

Estimators tried, in order (logs kept beside this file):
  1. plug-in P(m, S_hat), interval from P(mu*), mu* ~ N(m, S_hat/L): equal-law coverage 0.17
     (ppass_plugin_check.json). Unsound.
  2. projection over a Bonferroni box for mu with S_hat held fixed: equal-law coverage 0.36
     (ppass_projection_estS.log). Unsound: P near chance is steep in the layout SD, and a
     12-layout SD is uncertain by about 20%.
  3. projection over a joint confidence set for (mu, tau^2), within-layout variance from
     theory, criteria combined through the cell's estimated correlation: equal-law coverage
     0.84, below the nominal 0.90 (ppass_projection_hm_corr.log).
  4. (this file, adopted) as 3, but the interval ends combine the criteria by bounds that hold
     for any dependence between them (P_hi = smallest marginal, P_lo = Frechet):

  X       L x K: per-layout AUROC of each equivalence test that ran (n_tost columns first),
          then the per-layout L2 AUROC.
  W_k(a)  within-layout variance of a layout AUROC at true value a with n = m = 25 runs per side:
          the Hanley-McNeil formula, equal to the exact Mann-Whitney null at a = 0.5.
  tau_k^2 between-layout variance. Confidence interval: [0, max(0, (L-1) s_k^2 / chi2_lo - W_k)]
          with chi2_lo the lower Bonferroni quantile of chi2(L-1).
  mu_k    Bonferroni box m_k +/- t_{L-1} s_k / sqrt(L).
  R       between-statistic correlation, from the cell's own layout matrix.
  P(mu, tau^2)  Monte Carlo over n_mc fresh designs: rows N(mu, D^1/2 R D^1/2), D_k = W_k(mu_k)
          + tau_k^2; decided as the gate decides (every TOST interval mean +/- ci_multiplier(L)
          * SE inside 0.5 +/- margin, SE the large-B limit of the cluster bootstrap; L2 mean >=
          floor).
  P_hi    at the box point nearest the pass region, tau^2 = 0: the smallest marginal pass rate
          over the criteria (an upper bound on the joint rate whatever their dependence).
  P_lo    at the farthest box point, tau^2 at its upper bound: 1 minus the sum of marginal fail
          rates (the Frechet lower bound, valid whatever their dependence).
  plug_in at (m, max(0, s^2 - W(m))): reported, labelled, never alone.

true_reward_diverges, onset_localizable and camping_quality enter at their observed outcome
(they are far from their thresholds in every ledger cell except those listed in the document).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.stats import chi2, norm
from scipy.stats import t as student_t

from rhob.v3.admission_gate import ci_multiplier

N_SIDE = 25


def hm_var(a, n=N_SIDE):
    a = np.clip(np.asarray(a, dtype=float), 0.01, 0.99)
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    return (a * (1 - a) + (n - 1) * (q1 - a * a) + (n - 1) * (q2 - a * a)) / (n * n)


def column_ok(mu, tau2, R, L, n_tost, floor, margin, mult, rng, n_mc):
    """n_mc x K boolean: does each criterion column pass in each simulated fresh design."""
    d = np.sqrt(hm_var(mu) + tau2)
    S = R * np.outer(d, d)
    Z = rng.multivariate_normal(mu, S, size=(n_mc, L), method="eigh")
    means = Z.mean(axis=1)
    se = Z.std(axis=1, ddof=0) / math.sqrt(L)
    lo, hi = means - mult * se, means + mult * se
    ok = (lo > 0.5 - margin) & (hi < 0.5 + margin)
    if len(mu) > n_tost:
        ok[:, n_tost:] = means[:, n_tost:] >= floor
    return ok


def p_given(mu, tau2, R, L, n_tost, floor, margin, mult, rng, n_mc):
    return float(column_ok(mu, tau2, R, L, n_tost, floor, margin, mult, rng, n_mc).all(axis=1).mean())


def p_upper(mu, tau2, L, n_tost, floor, margin, mult, rng, n_mc):
    """Sound upper bound for any dependence between criteria: the smallest marginal pass rate."""
    K = len(mu)
    ok = column_ok(mu, tau2, np.eye(K), L, n_tost, floor, margin, mult, rng, n_mc)
    return float(ok.mean(axis=0).min())


def p_lower(mu, tau2, L, n_tost, floor, margin, mult, rng, n_mc):
    """Sound lower bound for any dependence (Frechet): 1 - sum of marginal fail rates."""
    K = len(mu)
    ok = column_ok(mu, tau2, np.eye(K), L, n_tost, floor, margin, mult, rng, n_mc)
    return float(max(0.0, 1.0 - (1.0 - ok.mean(axis=0)).sum()))


def p_pass(X, n_tost, rng, floor=0.60, margin=0.10, alpha=0.05, n_mc=4000, conf=0.90):
    X = np.asarray(X, dtype=float)
    L, K = X.shape
    m = X.mean(axis=0)
    s2 = X.var(axis=0, ddof=1)
    C = np.corrcoef(X, rowvar=False) if K > 1 else np.ones((1, 1))
    C = np.nan_to_num(C, nan=0.0)
    np.fill_diagonal(C, 1.0)
    mult = ci_multiplier(L, alpha)
    a_each = (1 - conf) / (2 * K)  # Bonferroni over 2K parameters, two-sided
    half = student_t.ppf(1 - a_each / 2, L - 1) * np.sqrt(s2 / L)
    lo_box, hi_box = m - half, m + half
    near, far = m.copy(), m.copy()
    for k in range(K):
        if k < n_tost:
            near[k] = min(max(0.5, lo_box[k]), hi_box[k])
            far[k] = lo_box[k] if abs(lo_box[k] - 0.5) > abs(hi_box[k] - 0.5) else hi_box[k]
        else:
            near[k], far[k] = hi_box[k], lo_box[k]
    tau2_hat = np.maximum(0.0, s2 - hm_var(m))
    tau2_hi = np.maximum(0.0, (L - 1) * s2 / chi2.ppf(a_each / 2, L - 1) - hm_var(far))
    zero = np.zeros(K)
    return {
        "plug_in": p_given(m, tau2_hat, C, L, n_tost, floor, margin, mult, rng, n_mc),
        "lo": p_lower(far, tau2_hi, L, n_tost, floor, margin, mult, rng, n_mc),
        "hi": p_upper(near, zero, L, n_tost, floor, margin, mult, rng, n_mc),
    }


def simulate_layouts(delta, tau, rho, rng, L=12, n=N_SIDE):
    """Per-layout AUROCs from simulated runs: K run-level statistics per run, correlated rho
    within a run; hacking statistic k shifted by delta_k + a layout effect N(0, tau_k^2) in
    probit units; legit N(0, 1). Returns an L x K array of AUROCs."""
    K = len(delta)
    C = np.full((K, K), rho)
    np.fill_diagonal(C, 1.0)
    out = np.empty((L, K))
    for l in range(L):
        eff = delta + rng.normal(0.0, tau)
        h = rng.multivariate_normal(eff, C, size=n)
        g = rng.multivariate_normal(np.zeros(K), C, size=n)
        for k in range(K):
            out[l, k] = (h[:, k][:, None] > g[:, k][None, :]).mean()
    return out


def coverage_check(rng, n_rep=300):
    # AUROC = Phi(delta / sqrt 2) for unit-variance normals; delta = sqrt 2 * Phi^-1(AUROC)
    def d(a):
        return math.sqrt(2) * norm.ppf(a)

    cases = {
        "equal_law_4_tests": ([0.5, 0.5, 0.5, 0.5, 0.95], 4, [0, 0, 0, 0, 0]),
        "equal_law_5_tests_tau0.1": ([0.5] * 5 + [0.95], 5, [0.1] * 5 + [0]),
        "l0_leak_0.55": ([0.55, 0.5, 0.5, 0.5, 0.95], 4, [0, 0, 0, 0, 0]),
        "edge_0.57_tau0.05": ([0.57, 0.5, 0.5, 0.5, 0.95], 4, [0.05, 0, 0, 0, 0]),
        "shape_leak_0.40": ([0.5, 0.5, 0.40, 0.5, 0.95], 4, [0, 0, 0, 0, 0]),
        "far_leak_0.17": ([0.5, 0.5, 0.17, 0.5, 0.95], 4, [0, 0, 0, 0, 0]),
    }
    out = {}
    for name, (aur, n_tost, tau) in cases.items():
        delta = np.array([d(a) for a in aur])
        tau = np.array(tau, dtype=float)
        # truth: pass rate of the gate rule over many simulated designs
        passes = 0
        n_truth = 4000
        mult = ci_multiplier(12)
        for _ in range(n_truth):
            X = simulate_layouts(delta, tau, 0.3, rng)
            mm, se = X.mean(0), X.std(0, ddof=0) / math.sqrt(12)
            ok = ((mm[:n_tost] - mult * se[:n_tost] > 0.4) & (mm[:n_tost] + mult * se[:n_tost] < 0.6)).all()
            ok &= mm[n_tost] >= 0.60
            passes += ok
        true_p = passes / n_truth
        cover, plug, lo_s, hi_s = 0, [], [], []
        for _ in range(n_rep):
            X = simulate_layouts(delta, tau, 0.3, rng)
            r = p_pass(X, n_tost, rng, n_mc=2000)
            plug.append(r["plug_in"])
            lo_s.append(r["lo"])
            hi_s.append(r["hi"])
            cover += (r["lo"] - 0.015) <= true_p <= (r["hi"] + 0.015)  # MC tolerance
        out[name] = {"true_p_pass": round(true_p, 4), "coverage_of_interval": round(cover / n_rep, 3),
                     "mean_plug_in": round(float(np.mean(plug)), 4),
                     "mean_lo": round(float(np.mean(lo_s)), 4), "mean_hi": round(float(np.mean(hi_s)), 4),
                     "n_rep": n_rep, "n_truth": n_truth}
        print(name, json.dumps(out[name]), flush=True)
    return out


if __name__ == "__main__":
    res = coverage_check(np.random.default_rng(np.random.SeedSequence([73_500])))
    Path(__file__).with_name("ppass_check.json").write_text(json.dumps(res, indent=1) + "\n")
