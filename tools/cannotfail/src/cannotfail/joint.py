"""How to read the power figures, and what several tests can promise together.

**Impossible and unlikely are different answers.** One result in :mod:`cannotfail.power` is a
fact about the test, whatever the data: a smallest attainable p-value above alpha
(:func:`~cannotfail.power.min_two_sided_p`), for the exact test. SciPy approximates when scores
tie, and its p-value can go below that. Everything else is an estimate of how often, under a
model. That includes ``can_certify``: it compares the half-width the design is expected to give
with the margin, and the half-width in the data can come out smaller. At 4 a side over 12
layouts it's false, and about 5% of perfect matches still pass. Low power means a pass or a
non-significant result says little. It doesn't mean the check couldn't have failed.

What the estimates assume:

* Equivalence power: continuous scores, independent runs, a normal mean over layouts, and no
  heterogeneity between layouts. Layouts that vary make the SE larger and the power near a true
  AUROC of 0.5 lower. Scores that tie heavily, or sides that share their noise, make it higher.
* Difference power: independent items. If items are clustered (several per prompt, task or
  seed), the real test is mis-sized in either direction, and this figure is not a bound on it.
* Several tests that must all pass: ``required_seeds_per_layout(n_tests=k)`` multiplies the
  powers, which is exact only for independent tests. :func:`joint_power_bounds` gives the
  range that holds whatever the dependence.

How far off each assumption takes the figures is simulated in ``docs/POWER_CHECK.md``.

This is its own module because the survey plan (``docs/SURVEY_AXIS_A_PREREG.md``) pins
``power.py`` by hash.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

__all__ = ["joint_power_bounds"]


def joint_power_bounds(powers: Iterable[float]) -> tuple[float, float, float]:
    """``(floor, independent, ceiling)`` of the chance that every one of several tests passes.

    The floor is ``1 - sum(1 - p)``, or 0, and holds however the tests depend on each other
    (Bonferroni). It's reached when they fail on disjoint events. The ceiling is the
    smallest power. The middle figure is the product, right only for independent tests. Quote the
    floor when the tests read the same runs and nobody has measured how they move together.
    """
    ps = [float(p) for p in powers]
    if not ps or not all(0.0 <= p <= 1.0 for p in ps):
        raise ValueError(f"powers must be one or more numbers in [0, 1], got {ps}")
    return max(0.0, 1.0 - math.fsum(1.0 - p for p in ps)), math.prod(ps), min(ps)
