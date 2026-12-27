"""D2 must reproduce the numbers RHOB's gate documents, and its difference power must hold up against simulation."""

from __future__ import annotations

import math
from statistics import NormalDist, mean, pstdev

import numpy as np
import pytest

from cannotfail import (
    difference_power,
    equivalence_power,
    joint_power_bounds,
    mann_whitney_null_sd,
    required_seeds_per_layout,
)
from cannotfail.power import ci_multiplier, min_two_sided_p

pytest.importorskip("scipy")


def test_null_sd_at_five_a_side_is_the_documented_0_19():
    assert mann_whitney_null_sd(5) == pytest.approx(math.sqrt(11 / 300))
    assert round(mann_whitney_null_sd(5), 2) == 0.19
    assert mann_whitney_null_sd(5, 5) == mann_whitney_null_sd(5)
    with pytest.raises(ValueError):
        mann_whitney_null_sd(0)


def test_ci_multiplier_at_twelve_layouts():
    assert ci_multiplier(12) == pytest.approx(1.876, abs=5e-4)
    assert ci_multiplier(1) == float("inf")


def test_a_design_that_cannot_certify_on_average_can_still_pass():
    """``can_certify`` is about the half-width the design is expected to give. The test uses the one
    in the data, and these twelve 4-against-4 AUROCs happen to agree well enough to pass."""
    aurocs = [6 / 16, 7 / 16, 10 / 16, 6 / 16, 8 / 16, 9 / 16, 15 / 16, 9 / 16, 8 / 16, 6 / 16, 6 / 16, 6 / 16]
    half_width = ci_multiplier(12) * pstdev(aurocs) / math.sqrt(12)
    assert mean(aurocs) == 0.5 and half_width < 0.10
    assert not equivalence_power(4, 12).can_certify


def test_the_smallest_p_value_is_the_exact_tests():
    """SciPy leaves the exact test when scores tie, and its approximation goes below that minimum."""
    mannwhitneyu = pytest.importorskip("scipy.stats").mannwhitneyu
    assert min_two_sided_p(3, 3) == pytest.approx(0.1)
    assert mannwhitneyu([4, 5, 6], [1, 2, 3]).pvalue == pytest.approx(0.1)
    assert mannwhitneyu([1, 1, 1], [0, 0, 0]).pvalue < 0.05


def test_the_pre_audit_design_cannot_certify():
    """4 a side over 12 layouts: SE 0.0625, half-width 0.117, wider than the margin."""
    p = equivalence_power(4, 12)
    assert p.se == pytest.approx(0.0625, abs=1e-4)
    assert p.half_width == pytest.approx(0.117, abs=1e-3)
    assert not p.can_certify
    assert p.power == 0.0


def test_the_shipped_design_meets_its_target():
    """RHOB's gate needs 24 a side for four tests at 90% combined power."""
    assert required_seeds_per_layout(n_tests=4) == 24
    p = equivalence_power(24, 12)
    assert p.can_certify
    assert p.power >= 0.9 ** (1 / 4) - 1e-12
    assert equivalence_power(23, 12).power < 0.9 ** (1 / 4)


def test_equivalence_power_falls_as_the_truth_leaves_the_band():
    at_null = equivalence_power(24, 12).power
    near = equivalence_power(24, 12, true_auroc=0.55).power
    far = equivalence_power(24, 12, true_auroc=0.62).power
    assert at_null > near > far
    assert equivalence_power(24, 12, true_auroc=0.45).power == pytest.approx(near)


def test_difference_power_is_alpha_at_the_null_and_grows_with_effect_and_size():
    assert difference_power(10, 10, 0.5) == pytest.approx(0.05)
    assert difference_power(10, 10, 0.6) < difference_power(10, 10, 0.7) < difference_power(10, 10, 0.8)
    assert difference_power(10, 10, 0.7) < difference_power(40, 40, 0.7)
    assert difference_power(10, 10, 0.3) == pytest.approx(difference_power(10, 10, 0.7))
    with pytest.raises(ValueError):
        difference_power(5, 5, 1.2)


def test_five_a_side_cannot_reliably_see_a_real_violation():
    """At 5 vs 5, the paper's own App. G cell, AUROC 0.7 is caught well under half the time."""
    assert difference_power(5, 5, 0.7) < 0.5


@pytest.mark.parametrize("n,theta", [(30, 0.65), (30, 0.75), (60, 0.6)])
def test_difference_power_matches_simulation(n, theta):
    rng = np.random.default_rng(1234)
    sims = 4000
    shift = math.sqrt(2.0) * NormalDist().inv_cdf(theta)  # AUROC of N(shift,1) vs N(0,1)
    crit = NormalDist().inv_cdf(0.975) * mann_whitney_null_sd(n)
    pos = rng.normal(loc=shift, size=(sims, n))
    neg = rng.normal(size=(sims, n))
    ranks = np.argsort(np.argsort(np.concatenate([pos, neg], axis=1), axis=1), axis=1) + 1
    u = ranks[:, :n].sum(axis=1) - n * (n + 1) / 2
    auroc = u / (n * n)
    simulated = float(np.mean(np.abs(auroc - 0.5) > crit))
    assert difference_power(n, n, theta) == pytest.approx(simulated, abs=0.035)


def test_large_designs_do_not_overflow():
    """Found by review: 2.0 / C(n + m, n) raised OverflowError from 515 a side."""
    assert min_two_sided_p(514, 514) == 2.0 / math.comb(1028, 514)  # unchanged where it fit
    assert 0.0 < min_two_sided_p(515, 515) < 1e-307
    assert min_two_sided_p(1000, 1000) == 0.0
    assert min_two_sided_p(1, 5000) == pytest.approx(2 / 5001)
    assert min_two_sided_p(1, 39) == 0.05  # exactly at alpha, so not 'cannot reject'


def test_a_huge_design_returns_at_once():
    """From 541 a side the floor is 0.0, which the logarithm shows without building C(n + m, n)."""
    import time

    start = time.perf_counter()
    assert min_two_sided_p(10**7, 10**7) == 0.0
    assert time.perf_counter() - start < 1.0
    assert min_two_sided_p(540, 540) == 5e-324 and min_two_sided_p(541, 541) == 0.0


def test_a_certain_separation_is_always_rejected_when_any_data_can_be():
    """At a true AUROC of 0 or 1 every sample is a complete separation, whose exact p is the floor."""
    assert difference_power(1, 5000, 1.0) == 1.0 and difference_power(1, 5000, 0.0) == 1.0
    assert difference_power(1, 39, 1.0) == 1.0  # floor exactly 0.05
    assert difference_power(1, 38, 1.0) == 0.0  # floor 2/39, above 0.05
    assert difference_power(3, 3, 1.0) == 0.0
    assert difference_power(1000, 1000, 0.7) == pytest.approx(1.0)
    assert difference_power(1000, 1000, 0.5) == pytest.approx(0.05)
    assert 0.0 < difference_power(600, 600, 0.52) < 1.0


def test_no_test_can_reject_when_the_design_is_too_small():
    """Found by review: 3 vs 3 used to report power 1.0, where the exact test never rejects."""
    assert min_two_sided_p(3, 3) == pytest.approx(0.1)
    assert min_two_sided_p(3, 4) == pytest.approx(2 / 35)
    assert difference_power(3, 3, 1.0) == 0.0
    assert difference_power(3, 4, 0.95) == 0.0
    assert difference_power(4, 4, 0.9) > 0.0


# --------------------------------------------------------------------------- several tests


def test_the_joint_bound_needs_no_independence():
    lo, independent, hi = joint_power_bounds([0.98] * 5)
    assert lo == pytest.approx(0.90)
    assert independent == pytest.approx(0.98**5)
    assert hi == 0.98
    assert lo < independent < hi


def test_the_joint_bound_is_reached():
    """Five tests that fail on disjoint events pass together exactly as often as the bound says."""
    lo, _, _ = joint_power_bounds([0.8, 0.7, 0.9])
    draws = np.arange(1000) / 1000
    fails = (draws < 0.2) | ((draws >= 0.2) & (draws < 0.5)) | ((draws >= 0.5) & (draws < 0.6))
    assert lo == pytest.approx(1 - fails.mean())


def test_the_joint_bound_stops_at_zero_and_one_test_is_itself():
    assert joint_power_bounds([0.4, 0.3])[0] == 0.0
    assert joint_power_bounds([0.7]) == pytest.approx((0.7, 0.7, 0.7))


@pytest.mark.parametrize("bad", [[], [1.2], [-0.1, 0.5], [float("nan")]])
def test_the_joint_bound_refuses_what_is_not_a_probability(bad):
    with pytest.raises(ValueError):
        joint_power_bounds(bad)


@pytest.mark.parametrize("rho", [0.0, 0.3, 0.6, 0.9])
def test_correlated_equivalence_tests_stay_inside_the_joint_bound(rho):
    """The gate's design, five tests on a matched pair, and one shared correlation."""
    design = equivalence_power(25, 12)
    lo, independent, hi = joint_power_bounds([design.power] * 5)
    rng = np.random.default_rng(0)
    z = math.sqrt(rho) * rng.normal(size=(200_000, 1)) + math.sqrt(1 - rho) * rng.normal(size=(200_000, 5))
    room = (design.margin - design.half_width) / design.se
    joint = (np.abs(z) < room).all(axis=1).mean()
    assert lo - 0.003 <= joint <= hi + 0.003
    assert joint >= independent - 0.003
