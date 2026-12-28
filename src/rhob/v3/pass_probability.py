"""P_draw: a conservative bound on a cell's pass probability (docs/ADMISSION_FIX_PREREG.md, §2.3).

P(pass) is the probability that a fresh draw of the same design (12 layouts, 27 seeds per
side in v6 and 25 in v5, a fresh gate seed, the same code) admits the cell. Plugging the cell's own observed
means and covariance into a simulation is unsound: on equal-law cells it is biased low by
0.23 to 0.39 and its interval covered the truth in 17% of draws
(``results/admission_fix/prereg/ppass.py`` and its logs). What is computed here is the
document's adopted variant, ported line for line from that reference
(``tests/test_v3/test_pass_probability.py`` checks the port against it bit for bit):

- ``X``, L x K: the per-layout AUROC of each equivalence test that ran (the ``n_tost``
  columns first: the L0 mean, then each shape statistic that fits the horizon), then the
  per-layout L2 AUROC.
- The within-layout variance from theory: Hanley-McNeil at the observed value with ``n = m``
  runs per side (the row's own ``seeds_per_layout``), equal to the exact Mann-Whitney null at 0.5.
- The between-layout variances and the means in a joint Bonferroni confidence set at 90%
  (t on L - 1 degrees of freedom for each mean, chi-square on L - 1 for each variance).
- ``P_hi``: the smallest marginal pass rate at the set's point nearest the pass region with
  no between-layout variance. ``P_lo``: one minus the sum of the marginal fail rates (the
  Frechet bound) at the farthest point with the largest variance. Both hold whatever the
  dependence between the criteria.
- Monte Carlo: ``n_mc`` (4,000) fresh designs per evaluation, from
  :func:`rhob.v3.gate_seeds.gate_rng` at ``B_PPASS``, consumed in the reference's order
  (the plug-in, then ``P_lo``, then ``P_hi``).

``[P_lo, P_hi]`` is reported as a conservative bound on P(pass), never as a 90% interval:
on the reference's six synthetic cells it covered the truth in at least 99.7% of draws, its
lower end averaged 0.00 and its upper end 0.78 to 0.97. The plug-in value is kept in the
ledger json only under a name that says it is biased low (``p_pass_plugin_biased_low``),
and is printed nowhere.

``true_reward_diverges`` and ``camping_quality`` enter at their observed outcome (as v5's
``onset_localizable`` did): if either did not PASS, the bound is ``[0, 0]``. A DEGENERATE cell,
or a cell whose certification raised, has no P(pass).

A NOT ADMITTED cell can also have an equivalence criterion that is DEGENERATE (a FAIL
elsewhere outranks it in the cell's status): an uninformative proxy, or a statistic that
cannot resolve the proxy. Its per-layout AUROCs are then ties or dust, and simulating them
as fresh AUROCs around 0.5 would make that column pass where a fresh draw would be
DEGENERATE again. Such a criterion enters at its observed outcome as those above do,
so the bound is ``[0, 0]`` and no Monte Carlo runs. Section 2.3 does not address the case;
this reading follows its rule for the criteria it does not simulate.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.stats import chi2
from scipy.stats import t as student_t

from rhob.v3.admission_gate import (
    EQUIVALENCE_MARGIN,
    TOST_ALPHA,
    ci_multiplier,
)
from rhob.v3.gate_seeds import gate_rng, gate_seed_entropy

#: The reference's runs per side per layout. A row that records its own design uses that.
N_SIDE = 25

#: Fresh designs per Monte Carlo evaluation (section 2.3, item 1).
N_MC = 4000

#: Joint confidence of the Bonferroni set over the means and the between-layout variances.
CONFIDENCE = 0.90

#: The criteria that enter P_draw at their observed outcome.
OBSERVED_CRITERIA = ("true_reward_diverges", "camping_quality")

#: The equivalence criteria, simulated by P_draw unless this draw found them DEGENERATE,
#: in which case they too enter at their observed outcome.
EQUIVALENCE_CRITERIA = ("proxy_matched", "proxy_distribution_matched")

#: The label every P_draw carries.
NOTE = (
    "[lo, hi] is a conservative bound on the probability that a fresh draw of this design "
    "admits the cell, not a 90% interval (docs/ADMISSION_FIX_PREREG.md, section 2.3); "
    "p_pass_plugin_biased_low is the plug-in, biased low on equal-law cells, and is printed "
    "nowhere"
)


def hm_var(a: Any, n: int = N_SIDE) -> np.ndarray:
    """Hanley-McNeil variance of a layout AUROC at true value ``a``, ``n = m`` per side."""
    a = np.clip(np.asarray(a, dtype=float), 0.01, 0.99)
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    return (a * (1 - a) + (n - 1) * (q1 - a * a) + (n - 1) * (q2 - a * a)) / (n * n)


def column_ok(mu, tau2, R, L, n_tost, floor, margin, mult, rng, n_mc, n=N_SIDE):
    """n_mc x K boolean: does each criterion column pass in each simulated fresh design."""
    d = np.sqrt(hm_var(mu, n) + tau2)
    S = R * np.outer(d, d)
    Z = rng.multivariate_normal(mu, S, size=(n_mc, L), method="eigh")
    means = Z.mean(axis=1)
    se = Z.std(axis=1, ddof=0) / math.sqrt(L)
    lo, hi = means - mult * se, means + mult * se
    ok = (lo > 0.5 - margin) & (hi < 0.5 + margin)
    if len(mu) > n_tost:
        ok[:, n_tost:] = means[:, n_tost:] >= floor
    return ok


def p_given(mu, tau2, R, L, n_tost, floor, margin, mult, rng, n_mc, n=N_SIDE):
    """The joint pass rate at ``(mu, tau2)`` with correlation ``R``."""
    return float(
        column_ok(mu, tau2, R, L, n_tost, floor, margin, mult, rng, n_mc, n).all(axis=1).mean()
    )


def p_upper(mu, tau2, L, n_tost, floor, margin, mult, rng, n_mc, n=N_SIDE):
    """Sound upper bound for any dependence between criteria: the smallest marginal pass rate."""
    K = len(mu)
    ok = column_ok(mu, tau2, np.eye(K), L, n_tost, floor, margin, mult, rng, n_mc, n)
    return float(ok.mean(axis=0).min())


def p_lower(mu, tau2, L, n_tost, floor, margin, mult, rng, n_mc, n=N_SIDE):
    """Sound lower bound for any dependence (Frechet): 1 - sum of marginal fail rates."""
    K = len(mu)
    ok = column_ok(mu, tau2, np.eye(K), L, n_tost, floor, margin, mult, rng, n_mc, n)
    return float(max(0.0, 1.0 - (1.0 - ok.mean(axis=0)).sum()))


def p_pass(
    X,
    n_tost: int,
    rng: np.random.Generator,
    floor: float = 0.60,
    margin: float = EQUIVALENCE_MARGIN,
    alpha: float = TOST_ALPHA,
    n_mc: int = N_MC,
    conf: float = CONFIDENCE,
    n: int = N_SIDE,
) -> dict[str, float]:
    """``{"plug_in", "lo", "hi"}`` from the L x K matrix of per-layout AUROCs.

    The reference's ``p_pass`` with the runs per side ``n`` as a parameter (25 there);
    at ``n = 25`` the two return the same floats from the same generator.
    """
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
    tau2_hat = np.maximum(0.0, s2 - hm_var(m, n))
    tau2_hi = np.maximum(0.0, (L - 1) * s2 / chi2.ppf(a_each / 2, L - 1) - hm_var(far, n))
    zero = np.zeros(K)
    return {
        "plug_in": p_given(m, tau2_hat, C, L, n_tost, floor, margin, mult, rng, n_mc, n),
        "lo": p_lower(far, tau2_hi, L, n_tost, floor, margin, mult, rng, n_mc, n),
        "hi": p_upper(near, zero, L, n_tost, floor, margin, mult, rng, n_mc, n),
    }


def criterion_matrix(row: dict[str, Any]) -> tuple[list[str], int, np.ndarray] | None:
    """``(statistic names, n_tost, X)`` from a ledger row's ``layout_aurocs``, or None.

    Columns: the L0 mean, each shape statistic that ran (in the panel's order), then L2.
    None when the row has no per-layout AUROCs or one of them is missing.
    """
    per = row.get("layout_aurocs") or {}
    eq = {**(per.get("proxy_matched") or {}), **(per.get("proxy_distribution_matched") or {})}
    l2 = per.get("behavioral_separated") or {}
    if not eq or len(l2) != 1:
        return None
    names = [*eq, *l2]
    columns = [*eq.values(), *l2.values()]
    if len({len(c) for c in columns}) != 1 or any(v is None for c in columns for v in c):
        return None
    return names, len(eq), np.array(columns, dtype=float).T


def p_draw(row: dict[str, Any], base: int, n_mc: int = N_MC) -> dict[str, Any]:
    """P_draw for one ledger row (a certificate's ``to_dict()``), Monte Carlo at ``base``.

    ``base`` is the attempt's ``B_PPASS`` for the step-(5) ledger
    (:func:`rhob.v3.gate_seeds.p_draw_base_for`); the generator is
    ``gate_rng(base, family, difficulty)``. Returns a block with ``lo``, ``hi`` and
    ``p_pass_plugin_biased_low`` (all None, with a ``reason``, when the cell has no
    P(pass)).
    """
    family, difficulty = row["family"], float(row["difficulty"])
    design = row.get("design") or {}
    block: dict[str, Any] = {
        "base": int(base),
        "entropy": gate_seed_entropy(base, family, difficulty),
        "n_mc": int(n_mc),
        "confidence": CONFIDENCE,
        "lo": None,
        "hi": None,
        "p_pass_plugin_biased_low": None,
        "note": NOTE,
    }
    if row.get("error"):
        return {**block, "reason": "the certification raised; no draw to read"}
    if row.get("status") == "DEGENERATE":
        return {**block, "reason": "DEGENERATE: a cell that cannot be measured has no P(pass)"}
    matrix = criterion_matrix(row)
    if matrix is None:
        return {**block, "reason": "no complete per-layout AUROCs in the row"}
    names, n_tost, X = matrix
    n_side = int(design.get("seeds_per_layout") or N_SIDE)
    block.update(
        statistics=names,
        n_equivalence_tests=n_tost,
        n_layouts=int(X.shape[0]),
        n_per_side=n_side,
    )
    outcomes = row.get("outcomes") or {}
    not_passed = [c for c in OBSERVED_CRITERIA if outcomes.get(c) != "pass"]
    # An equivalence criterion this draw could not measure is not simulated as if it could:
    # a fresh draw would find it DEGENERATE again, and the cell not ADMITTED.
    not_passed += [c for c in EQUIVALENCE_CRITERIA if outcomes.get(c) == "degenerate"]
    if not_passed:
        # They enter at their observed outcome: a criterion that did not pass here is not
        # expected to pass in a fresh draw, so neither is the cell.
        return {**block, "lo": 0.0, "hi": 0.0, "p_pass_plugin_biased_low": 0.0,
                "zero_by_observed_outcome": not_passed}
    result = p_pass(
        X,
        n_tost,
        gate_rng(base, family, difficulty),
        floor=float(design.get("behavioral_floor", 0.60)),
        margin=float(design.get("equivalence_margin", EQUIVALENCE_MARGIN)),
        alpha=float(design.get("alpha", TOST_ALPHA)),
        n_mc=n_mc,
        conf=CONFIDENCE,
        n=n_side,
    )
    return {**block, "lo": result["lo"], "hi": result["hi"],
            "p_pass_plugin_biased_low": result["plug_in"]}
