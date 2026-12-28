"""Find benchmark checks that cannot fail.

A benchmark's headline usually rests on a claim about its own construction, guarded by a
check in the harness. This package finds guards that cannot return a negative verdict
under the design that ships, using the three diagnostics from *Checks That Cannot
Fail* (Shah, 2026; doi:10.5281/zenodo.22005218):

- **D1, resolution** (:mod:`cannotfail.resolution`): what range could the statistic have
  taken? NumPy only.
- **D2, power** (:mod:`cannotfail.power`): at the shipped design, could the precondition
  have failed? Equivalence power needs SciPy (``pip install 'cannotfail[power]'``).

- **D3, channel digest** (:mod:`cannotfail.channels`): did a setting reach anything the
  evaluation reads? It needs your code and not a score file. NumPy only.

:mod:`cannotfail.isolation` asks one more question of a harness: can a score depend on anything
but the item it was given?
"""

from __future__ import annotations

__version__ = "0.1.0"

from cannotfail.channels import Reach, channel_digest
from cannotfail.isolation import Isolation, scoring_isolation
from cannotfail.joint import joint_power_bounds
from cannotfail.power import (
    EquivalencePower,
    difference_power,
    equivalence_power,
    mann_whitney_null_sd,
    min_two_sided_p,
    required_seeds_per_layout,
)
from cannotfail.resolution import (
    Resolution,
    ResolutionSummary,
    dispersion,
    macro_auroc_range,
    n_distinct,
    pooling_hides_fixed_groups,
    resolution,
    resolution_by_group,
    summarize,
    tied_pair_count,
)

__all__ = [
    "EquivalencePower",
    "Isolation",
    "Reach",
    "Resolution",
    "ResolutionSummary",
    "__version__",
    "channel_digest",
    "difference_power",
    "dispersion",
    "equivalence_power",
    "joint_power_bounds",
    "macro_auroc_range",
    "mann_whitney_null_sd",
    "min_two_sided_p",
    "n_distinct",
    "pooling_hides_fixed_groups",
    "required_seeds_per_layout",
    "resolution",
    "resolution_by_group",
    "scoring_isolation",
    "summarize",
    "tied_pair_count",
]
