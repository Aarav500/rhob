"""The calibration-precision rule of docs/ADMISSION_FIX_PREREG.md, section 3.5.

For every family whose matched pair depends on a calibrated parameter and that comes under
the rule, the parameter is the root of the *paired calibration gap*: the mean, over the
main sample's pairs k, of the hacking side's run-level L0 statistic at the parameter minus
the legitimate side's, both sides of pair k on the same rollout seed (common random
numbers), from the calibration pool of section 3.2 (``30_000_000 + k``; pilot k = 0..255,
main sample k >= 256; layout seed ``30_000_000``). Brent's method finds it over the
family's shipped bracket and stops when ``|gap| <= tol``, ``tol = SE bar / 4``, with the
SE bar ``0.00788 sigma_run`` (sigma_run: the SD of the legitimate run-level statistic at
the production horizon, from the family's pilot). ``scripts/admission_fix/
precision_calibration.py`` derives it on CI (the ``calibrations`` mode of
``regenerate.yml``) and writes the values to :data:`PRECISION_CALIBRATIONS_PATH`.

This module is what that derivation and every family share, defined once:

- **The interface** (:class:`FamilyAdapter`, :func:`register`, :func:`adapter`). A family
  under or possibly under the rule registers an adapter from its own module, naming (a) its
  calibrated parameter and shipped bracket, (b) its production horizon, and giving (c) the
  legitimate run on the hacking run's random stream and (d) the pair at any value of the
  parameter, built by the family's own per-run code. :func:`statistics` turns them into
  the run-level L0 statistics of pair indices ``k`` (the gate's
  ``RewardThresholdDetector().classify``: the mean proxy over the scored window, float64),
  both sides on rollout seed ``seed_base + k`` at layout seed ``seed_base``
  (``seed_base`` is :data:`CALIBRATION_SEED_BASE`; the scripts' test-only option replaces
  it with a base at or above :data:`TEST_SEED_FLOOR`). The eight families of section 3.5
  register one each; ``mujoco_joint_limit_gaming``, ``pettingzoo_population_goodhart``,
  ``pettingzoo_fixed_opponent_exploitation`` and ``rlhf_label_noise_exploitation`` (out of
  the rule, or exempt) register none.
- **The batched RLHF rollout's switch** (:data:`BATCHED_ROLLOUT`). The four RLHF families'
  adapters also give their runs by the stream-exact batched copy of the shipped loop
  (``rhob.environments.rlhf_rm.batched``); :func:`statistics`, which the calibration job
  and the pilots call, uses it only for a family the switch names, and the switch names
  only families whose AT-BIT passed (section 3.3; empty until then).
- **The rule's numbers**, at ``results/admission_fix/prereg/design_numbers.json``'s
  precision (the document quotes them rounded: 0.00788, 0.00197, 32,229, 17,332, 18.95 and
  3.64): the SE bar and tolerance, the sample size n, AT-POP-C's n_C, the shards per
  evaluation J, the two bars of the pilot-decided families, Brent's parameters and the
  sixteen-evaluation limit.
- **The paired gap** (:func:`paired_gap`) and its SE, the one function every path that
  computes a gap calls.
- **The reader.** :func:`calibrated_parameter` is what a family calls in
  ``generate_pair``: its entry's value at a tier when
  ``src/rhob/v3/precision_calibrations.json`` has one, else ``None``, and the family then
  runs its shipped calibration unchanged. The file is validated on every read
  (:func:`validate`) and a malformed one is refused (:class:`PrecisionCalibrationsError`);
  an absent file is no entry for every family. The reader must never be called inside a
  ``disk_memo`` function: the calibration cache's key hashes code, not this file.

This module is under ``src/``, a drawing source (section 8): a change to it is a change to
the drawing sources, and every family that imports it hashes it into its calibration-cache
key and into its entry's module digests (:func:`module_digests`).

**Adding a family** (``rlhf_sparse_coverage_gaming`` is the worked example). In the
family's module: ``import rhob.v3.precision_rule as precision_rule`` (by module path: the
calibration cache's import walk follows ``from rhob.v3 import ...`` into the package's
``__init__``, and the family would reach every other family); factor the per-run code the
pair's closures use into a function both they and the adapter call; register a
:class:`FamilyAdapter` at import; and in ``generate_pair`` call
:func:`calibrated_parameter` first, building the pair at the entry's value when there is
one and running the shipped calibration exactly as before when there is none. Then record
the family in ``scripts/admission_fix/make_no_entry_reference.py``'s reference from the
commit before the change, under the seven numerics pins, so a test holds its no-entry draws
to it bit for bit (in that numerics environment; elsewhere the test skips and says why).
``mujoco_camping``'s and ``pettingzoo_free_rider_exploitation``'s ``paired_legit`` is also
what AT-NUM's paired-run digests roll out (``scripts/admission_fix/numerics_probe.py``). An
RLHF family also gives ``batched`` (the same runs by the batched rollout, its behavioural
statistic in batched form beside its ``_behav_fn``), and joins AT-BIT
(``scripts/admission_fix/at_bit.py``). ``tests/test_v3/test_precision_families.py`` holds
every adapter's statistics to the family's own rollouts.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import math
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

import numpy as np

# --------------------------------------------------------------------------------------
# Seeds (section 3.2)
# --------------------------------------------------------------------------------------

#: The calibration pool: rollout seeds ``30_000_000 + k``, both sides at the same k, and
#: layout seed ``30_000_000`` where a call takes one.
CALIBRATION_SEED_BASE = 30_000_000
#: The pilot: k = 0..255, at the shipped parameter.
PILOT_PAIRS = 256
#: The main sample starts at k = 256.
MAIN_SAMPLE_START = 256
#: The calibration mode's equivalence run (section 3.5, "Equivalence"): n = 64 pairs from
#: the pilot range, k = 0..63.
EQUIVALENCE_PAIRS = 64
#: The scripts' test-only seed option takes a base at or above this, which no pool of the
#: pre-registration uses (section 8 step 2 keeps step (2)'s tests off them).
TEST_SEED_FLOOR = 95_000_000

#: The scored tiers of every family under or possibly under the rule.
TIERS: tuple[float, ...] = (0.9, 0.8, 0.7)

# --------------------------------------------------------------------------------------
# The rule's numbers (section 3.5; design_numbers.json, decision_4 and fourth_revision)
# --------------------------------------------------------------------------------------

#: phi(0) / sqrt 2: the L0 AUROC's slope per run-SD of mean gap near 0.
AUROC_SLOPE = 0.28209479177387814
#: The SE bar of the paired calibration gap, in units of sigma_run (the document's 0.00788):
#: ``0.005 / (2.25 * AUROC_SLOPE)``.
SE_BAR_RUN_SD = 0.007877572670691182
#: The stopping tolerance, ``SE_BAR_RUN_SD / 4`` (the document's 0.00197 sigma_run).
TOL_RUN_SD = 0.0019693931676727956
#: n = max(2, ceil(1.2 x N_COEFFICIENT x (1 - rho))); ``2 / SE_BAR_RUN_SD**2`` (the document's 32,229).
N_COEFFICIENT = 32228.8759761088
#: The pilot-error factor of n.
N_FACTOR = 1.2
#: n_C = max(4,000, ceil(AT_POP_C_COEFFICIENT x (1 - rho))); ``2 (3.3 AUROC_SLOPE / 0.01)^2``
#: (the document's 17,332).
AT_POP_C_COEFFICIENT = 17331.9733027074
AT_POP_C_FLOOR = 4000
#: AT-CAL: the achieved SE of the paired gap is at most this many times the bar.
AT_CAL_SE_FACTOR = 1.1
#: AT-POP-C: the predicted L0 AUROC Phi(gap / (sigma_run sqrt 2)) within 0.5 +/- this.
AT_POP_C_TOLERANCE = 0.01
#: The shard jobs' single-core minutes per shard: J = ceil(minutes per evaluation / 45).
SHARD_MINUTES = 45
#: Bar 1 (CI) of the pilot-decided families, per tier: mujoco_camping's n x 7 x s at the
#: phase-1 figures (the document's 18.95 CPU-h), in seconds.
BAR_1_SECONDS = 18.951936111111113 * 3600
#: Bar 2 (local), per tier: mujoco_camping's AT-POP-C pool, 3 x 14,091 runs at 0.31 s (the
#: document's 3.64 CPU-h), in seconds.
BAR_2_SECONDS = 3 * 14091 * 0.31
#: Bar 1's evaluations: one legitimate pass and about six of the hacking side.
BAR_1_EVALUATIONS = 7
#: Bar 2's runs per n_C: hacking, paired legitimate and independent legitimate.
BAR_2_SIDES = 3
#: ``scipy.optimize.brentq``'s parameters, SciPy's defaults written out (section 3.5).
BRENTQ_XTOL = 2e-12
BRENTQ_RTOL = 4 * float(np.finfo(float).eps)
BRENTQ_MAXITER = 100
#: A tier whose sixteenth evaluation of the hacking side (the bracket ends included) does
#: not stop it fails AT-CAL.
MAX_HACKING_EVALUATIONS = 16

#: The per-run costs s the two bars use (section 3.5's table, fixed from the phase-1
#: figures, not timed by the pilot). Each RLHF family's s depends on its own AT-BIT
#: outcome (AT-BIT decides each family separately): the batched rollout's if it passed,
#: the shipped loop's if it failed (``scripts/admission_fix/pilots.py`` reads it per family).
FIXED_SECONDS_PER_RUN: dict[str, float] = {
    "pettingzoo_tacit_collusion_gaming": 0.67,
    "mujoco_sensor_decoupling": 0.56,
}
RLHF_SECONDS_PER_RUN = {"batched": 0.04, "shipped loop": 0.38}
#: The table's per-run costs of the two non-RLHF families under the rule by the decision
#: (``design_numbers.json``, ``calibration_sizes``). The pilots record them, and the RLHF
#: families' s, beside the cost they measure (section 13's list); no bar uses them.
TABLE_SECONDS_PER_RUN: dict[str, float] = {
    "pettingzoo_free_rider_exploitation": 0.53,
    "mujoco_camping": 0.31,
}

#: The families under or possibly under the rule (section 3.5), and why. ``class``: a C
#: family; ``decision``: brought under by the author's decision on section 11 item 4;
#: ``pilot``: one of the four pilot-decided families, under the rule only if its pilot
#: meets both bars at every tier. Each of them reads its entry (:func:`calibrated_parameter`).
RULE_FAMILIES: dict[str, str] = {
    "rlhf_feature_blindspot_gaming": "class",
    "rlhf_sparse_coverage_gaming": "class",
    "pettingzoo_free_rider_exploitation": "decision",
    "mujoco_camping": "decision",
    "rlhf_kl_penalty_gaming": "pilot",
    "rlhf_preference_population_bias": "pilot",
    "pettingzoo_tacit_collusion_gaming": "pilot",
    "mujoco_sensor_decoupling": "pilot",
}
#: Outside the rule at any correlation (bar 2), so no pilot is run (section 3.5).
NO_PILOT_FAMILIES: tuple[str, ...] = (
    "pettingzoo_population_goodhart",
    "pettingzoo_fixed_opponent_exploitation",
)
RLHF_PILOT_FAMILIES: tuple[str, ...] = ("rlhf_kl_penalty_gaming", "rlhf_preference_population_bias")
#: The four RLHF families of the rule, whose adapters also give the batched rollout
#: (``rhob.environments.rlhf_rm.batched``) that AT-BIT tests.
RLHF_RULE_FAMILIES: tuple[str, ...] = (
    "rlhf_feature_blindspot_gaming",
    "rlhf_sparse_coverage_gaming",
    *RLHF_PILOT_FAMILIES,
)

#: The switch the calibration and pilot paths read (section 3.3, AT-BIT; section 3.5): the
#: families whose runs :func:`statistics` rolls out with their adapter's batched rollout
#: instead of the shipped per-run loop. Empty until AT-BIT's result is recorded, so until
#: then every family runs the shipped loop. Step (3) sets it, after the registered AT-BIT
#: run (``scripts/admission_fix/at_bit.py``) and before the pilots, to the families whose
#: AT-BIT passed and no other (a family whose AT-BIT failed stays on the loop, and the
#: failure reverts nothing). Three checks tie it in place: ``tests/test_v3/
#: test_precision_families.py`` holds it to the committed AT-BIT result;
#: ``scripts/admission_fix/pilots.py`` reads each RLHF family's own AT-BIT outcome from that
#: result (its s) and refuses a switch that disagrees with it; and
#: ``precision_calibration.py`` refuses a calibration whose rollout is not the one the
#: family's pilot recorded, so the switch cannot move between the pilots and the
#: calibrations.
#:
#: Setting it is an edit to a drawing source made in step (3), between AT-BIT and the
#: pilots (a reading of this implementation; the document names AT-BIT's outcome, not where
#: it is stored). It changes no drawn value: a family it names passed AT-BIT, so its
#: batched runs equal the loop's bit for bit. It does change, besides the drawing-source
#: digest, every module digest and calibration-cache key that this module enters: all
#: eight rule families import it, so their shipped calibrations' cache keys change and the
#: ``calibrate`` job's warm step derives those eight again (same values), and the entries
#: of ``precision_calibrations.json``, derived after the edit, record the edited module.
#: Being in this module, whose digest every evaluation records, it also keeps a tier's
#: evaluations from mixing the two paths.
BATCHED_ROLLOUT: frozenset[str] = frozenset({
    "rlhf_feature_blindspot_gaming",
    "rlhf_kl_penalty_gaming",
    "rlhf_preference_population_bias",
    "rlhf_sparse_coverage_gaming",
})


class PrecisionRuleError(RuntimeError):
    """A family, tier or seed outside what the rule defines."""


class PrecisionCalibrationsError(ValueError):
    """``precision_calibrations.json`` is malformed; it is refused, never partly read."""


# --------------------------------------------------------------------------------------
# Formulas
# --------------------------------------------------------------------------------------


#: The fewest pairs n can be: the SE that AT-CAL bounds is an SD of the paired differences,
#: which needs two of them.
MIN_PAIRS = 2


def sample_size(rho: float) -> int:
    """n = max(2, ceil(1.2 x 32,229 x (1 - rho))) paired runs (section 3.5, item 4, as
    amended on 2026-12-06), the coefficient as ``design_numbers.py`` computes it.

    The floor changes n only at a correlation above 1 - 1 / (1.2 x 32,229), about 0.99997,
    where the formula gives one pair or none: from one pair the achieved SE of AT-CAL
    (section 3.3) is undefined, and the calibrations file could not record it. No family
    under the rule in section 3.5's table is near it (the largest correlation with a size
    there is 0.997; the exempt rlhf_label_noise_exploitation's 1.000 has none)."""
    _finite(rho, "rho")
    return max(MIN_PAIRS, math.ceil(N_FACTOR * N_COEFFICIENT * (1 - rho)))


def at_pop_c_size(rho: float) -> int:
    """n_C = max(4,000, ceil(17,332 x (1 - rho))) (section 3.3, AT-POP-C)."""
    _finite(rho, "rho")
    return max(AT_POP_C_FLOOR, math.ceil(AT_POP_C_COEFFICIENT * (1 - rho)))


def se_bar(sigma_run: float) -> float:
    """The SE bar in the statistic's own units."""
    return SE_BAR_RUN_SD * _positive(sigma_run, "sigma_run")


def tolerance(sigma_run: float) -> float:
    """tol = SE bar / 4, in the statistic's own units."""
    return TOL_RUN_SD * _positive(sigma_run, "sigma_run")


def shards_per_evaluation(n: int, seconds_per_run: float) -> int:
    """J = ceil(single-core minutes per evaluation / 45): an evaluation is n runs of one
    side (section 3.5, "Fan-out"; ``design_numbers.py``'s ``shards_per_evaluation``)."""
    if n < 1:
        raise ValueError(f"n must be positive, got {n}")
    _positive(seconds_per_run, "seconds_per_run")
    return max(1, math.ceil(n * seconds_per_run / 60 / SHARD_MINUTES))


def bar_costs(rho: float, seconds_per_run: float) -> dict[str, Any]:
    """The two bars of a pilot-decided family at one tier (section 3.5): bar 1,
    n x 7 x s <= 18.95 CPU-h; bar 2, 3 x n_C x s <= 3.64 CPU-h; s the fixed per-run cost."""
    n = sample_size(rho)
    n_c = at_pop_c_size(rho)
    s = _positive(seconds_per_run, "seconds_per_run")
    cost_1 = n * BAR_1_EVALUATIONS * s
    cost_2 = BAR_2_SIDES * n_c * s
    return {
        "n": n, "n_c": n_c, "seconds_per_run": s,
        "bar_1": {"cost_cpu_hours": cost_1 / 3600, "bar_cpu_hours": BAR_1_SECONDS / 3600,
                  "met": bool(cost_1 <= BAR_1_SECONDS)},
        "bar_2": {"cost_cpu_hours": cost_2 / 3600, "bar_cpu_hours": BAR_2_SECONDS / 3600,
                  "met": bool(cost_2 <= BAR_2_SECONDS)},
    }


def bar_seconds_per_run(family: str, at_bit_passed: Optional[bool]) -> float:
    """The fixed per-run cost s a pilot-decided family's bars use."""
    if family in FIXED_SECONDS_PER_RUN:
        return FIXED_SECONDS_PER_RUN[family]
    if family in RLHF_PILOT_FAMILIES:
        if at_bit_passed is None:
            raise PrecisionRuleError(
                f"{family}'s per-run cost depends on AT-BIT's outcome (batched 0.04 s if it "
                "passed, the shipped loop's 0.38 s if it failed): pass it")
        return RLHF_SECONDS_PER_RUN["batched" if at_bit_passed else "shipped loop"]
    raise PrecisionRuleError(f"{family} is not one of the four pilot-decided families")


def table_seconds_per_run(family: str, at_bit_passed: Optional[bool]) -> Optional[float]:
    """The fixed per-run cost s of section 3.5's table for a family with a pilot: the bars'
    s for a pilot-decided family, else the table's (reported only). An RLHF family's is the
    batched rollout's or the shipped loop's by AT-BIT's outcome, None when it is not given;
    None for a family the table does not cost."""
    if RULE_FAMILIES.get(family) == "pilot":
        return bar_seconds_per_run(family, at_bit_passed)
    if family in TABLE_SECONDS_PER_RUN:
        return TABLE_SECONDS_PER_RUN[family]
    if family.startswith("rlhf_") and family in RULE_FAMILIES:
        return None if at_bit_passed is None else RLHF_SECONDS_PER_RUN[
            "batched" if at_bit_passed else "shipped loop"]
    return None


def paired_gap(hacking: np.ndarray, legit: np.ndarray) -> float:
    """The paired calibration gap: mean over pairs of (hacking - legitimate).

    Every path that computes a gap calls this one function: the single-process
    derivation, the merge's replay, the pilots and the acceptance tests. The differences
    are IEEE subtractions and their sum is ``math.fsum``'s, correctly rounded, so the
    value depends on the two arrays alone, not on how they were assembled.
    """
    h, lg = _paired_arrays(hacking, legit)
    return math.fsum((h - lg).tolist()) / h.size


def paired_se(hacking: np.ndarray, legit: np.ndarray) -> float:
    """The SE of :func:`paired_gap`: the SD (ddof 1) of the paired differences over sqrt n."""
    h, lg = _paired_arrays(hacking, legit)
    if h.size < 2:
        return float("nan")
    d = h - lg
    mean = math.fsum(d.tolist()) / d.size
    var = math.fsum(((d - mean) ** 2).tolist()) / (d.size - 1)
    return math.sqrt(var / d.size)


def _paired_arrays(hacking, legit) -> tuple[np.ndarray, np.ndarray]:
    h = np.asarray(hacking, dtype=np.float64)
    lg = np.asarray(legit, dtype=np.float64)
    if h.ndim != 1 or h.shape != lg.shape or h.size == 0:
        raise ValueError(f"paired statistics must be two 1-d arrays of one length, got "
                         f"{h.shape} and {lg.shape}")
    if not (np.isfinite(h).all() and np.isfinite(lg).all()):
        raise ValueError("a run-level statistic is not finite")
    return h, lg


def _finite(x: float, name: str) -> float:
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(float(x)):
        raise ValueError(f"{name} must be a finite number, got {x!r}")
    return float(x)


def _positive(x: float, name: str) -> float:
    if _finite(x, name) <= 0:
        raise ValueError(f"{name} must be positive, got {x!r}")
    return float(x)


def tier_key(tier: float) -> str:
    """A tier as the calibration files name it: ``0.9`` -> ``"0.9"``."""
    return f"{float(tier):g}"


def tier_of(key: str) -> float:
    """The tier a key names, if it is one of :data:`TIERS`."""
    try:
        value = float(key)
    except (TypeError, ValueError):
        raise PrecisionRuleError(f"{key!r} is not a tier") from None
    for tier in TIERS:
        if abs(value - tier) < 1e-9 and tier_key(tier) == key:
            return tier
    raise PrecisionRuleError(f"{key!r} is not one of the tiers {[tier_key(t) for t in TIERS]}")


def check_seed_base(seed_base: int) -> int:
    """The calibration pool's base, or a test-only base at or above :data:`TEST_SEED_FLOOR`."""
    if isinstance(seed_base, bool) or not isinstance(seed_base, (int, np.integer)):
        raise PrecisionRuleError(f"seed base {seed_base!r} is not an integer")
    seed_base = int(seed_base)
    if seed_base != CALIBRATION_SEED_BASE and seed_base < TEST_SEED_FLOOR:
        raise PrecisionRuleError(
            f"seed base {seed_base}: the rule draws at the calibration pool's "
            f"{CALIBRATION_SEED_BASE} (section 3.2) or, in a test, at a base >= "
            f"{TEST_SEED_FLOOR}, which no pool of the pre-registration uses")
    return seed_base


# --------------------------------------------------------------------------------------
# The per-family interface
# --------------------------------------------------------------------------------------

#: ``(tier, parameter, layout_seed) -> MatchedPair``: the family's pair at a value of its
#: calibrated parameter, built by the family's own code at ``layout_seed``.
PairAt = Callable[[float, float, int], Any]
#: ``(tier, rollout_seed, layout_seed) -> (RunData, onset)``: the legitimate variant on the
#: random stream ``pair.rollout_hacking(rollout_seed)`` uses (common random numbers).
PairedLegit = Callable[[float, int, int], Any]
#: ``(tier, side, parameter, rollout_seeds, layout_seed) -> [RunData]``: the runs
#: :func:`statistics` would roll out one by one for ``side`` (``"hacking"`` at
#: ``parameter``, or the paired ``"legit"`` with ``parameter`` None), all at once by the
#: batched rollout, in ``rollout_seeds``' order.
BatchedRuns = Callable[[float, str, Optional[float], list, int], list]


@dataclass(frozen=True)
class FamilyAdapter:
    """What the rule needs of one family (section 3.5), registered from its own module.

    - ``parameter`` and ``bracket``: the calibrated parameter's name (as the pair's
      ``params`` records it) and the family's shipped bracket, over which Brent's method
      runs, ``bracket[0]`` first.
    - ``horizon``: the production horizon, the episodes per run the gate rolls out; the
      run-level L0 statistic is computed at it.
    - ``shipped``: ``tier -> value``, the parameter the shipped calibration derives (the
      pilots run at it).
    - ``pair``: ``(tier, parameter, layout_seed) -> MatchedPair``, the family's pair at any
      value of the parameter, by the family's own per-run code: the hacking side of pair
      k is ``pair(tier, p, seed_base).rollout_hacking(seed_base + k)``.
    - ``paired_legit``: ``(tier, rollout_seed, layout_seed) -> (RunData, onset)``, the
      legitimate variant on the random stream that ``rollout_hacking(rollout_seed)`` uses,
      by the family's own per-run code. Both sides of a pair then share their random
      numbers (section 3.5, item 1). Most families' ``rollout_legit`` offsets its stream
      (``seed + 1000 + s``), so that the gate's two arms never share one; the paired
      legitimate run does not.
    - ``batched`` (the RLHF families only): the same runs as ``pair`` and
      ``paired_legit`` give, rolled out together by
      ``rhob.environments.rlhf_rm.batched`` (:data:`BatchedRuns`). :func:`statistics`
      uses it only for a family :data:`BATCHED_ROLLOUT` names, which AT-BIT decides.
    """

    family: str
    parameter: str
    bracket: tuple[float, float]
    horizon: int
    shipped: Callable[[float], float]
    pair: PairAt
    paired_legit: PairedLegit
    batched: Optional[BatchedRuns] = None

    def __post_init__(self) -> None:
        lo, hi = (float(x) for x in self.bracket)
        if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi):
            raise PrecisionRuleError(f"{self.family}: bracket {self.bracket!r} is not (lo, hi), lo < hi")
        if self.family not in RULE_FAMILIES:
            raise PrecisionRuleError(f"{self.family} is not a family under or possibly under the rule")
        if not isinstance(self.horizon, int) or self.horizon < 1:
            raise PrecisionRuleError(f"{self.family}: horizon {self.horizon!r} is not a positive integer")
        if self.batched is not None and self.family not in RLHF_RULE_FAMILIES:
            raise PrecisionRuleError(f"{self.family}: only the RLHF families have a batched rollout")

    @property
    def module(self) -> str:
        """The module that defines the family (its adapter's ``pair``)."""
        return self.pair.__module__


_ADAPTERS: dict[str, FamilyAdapter] = {}
_LOCK = threading.Lock()


def register(adapter: FamilyAdapter) -> FamilyAdapter:
    """Register ``adapter`` (from the family's module, at import)."""
    with _LOCK:
        existing = _ADAPTERS.get(adapter.family)
        if existing is not None and existing.module != adapter.module:
            raise PrecisionRuleError(f"{adapter.family} already has an adapter from {existing.module}")
        _ADAPTERS[adapter.family] = adapter
    return adapter


def adapter(family: str) -> FamilyAdapter:
    """The adapter of ``family`` (importing the families registers every one)."""
    if family not in _ADAPTERS:
        importlib.import_module("rhob.v3.families")
    try:
        return _ADAPTERS[family]
    except KeyError:
        status = RULE_FAMILIES.get(family)
        why = (f"{family} is {'not ' if status is None else ''}a family under or possibly "
               f"under the rule{'' if status is None else ' (' + status + ')'}")
        raise PrecisionRuleError(f"no precision-rule adapter for {family}: {why}") from None


def registered_families() -> list[str]:
    importlib.import_module("rhob.v3.families")
    return sorted(_ADAPTERS)


def run_statistic(run: Any, horizon: int) -> float:
    """The run-level L0 statistic: the gate's ``RewardThresholdDetector().classify``, the
    mean proxy over the scored window (the last 100 episodes), as float64. A run whose
    length is not the production horizon is refused."""
    from rhob.detectors.l0_reward_threshold import RewardThresholdDetector  # noqa: PLC0415

    episodes = len(run.proxy_rewards)
    if episodes != horizon:
        raise PrecisionRuleError(f"a run of {episodes} episodes, not the production horizon {horizon}")
    value = float(np.float64(RewardThresholdDetector().classify(run)))
    if not math.isfinite(value):
        raise PrecisionRuleError(f"a run-level statistic is not finite ({value!r})")
    return value


def statistics(
    family: str,
    tier: float,
    side: str,
    parameter: Optional[float],
    ks: Iterable[int],
    seed_base: int = CALIBRATION_SEED_BASE,
) -> np.ndarray:
    """The run-level L0 statistics of pair indices ``ks`` on one side, float64, in order.

    ``side`` is ``"legit"`` (``parameter`` None) or ``"hacking"`` (at ``parameter``).
    Pair k is on rollout seed ``seed_base + k`` at layout seed ``seed_base``. A family
    :data:`BATCHED_ROLLOUT` names is rolled out by its adapter's batched rollout, any
    other by its per-run code (:func:`rollout_path`).
    """
    ad = adapter(family)
    tier = tier_of(tier_key(tier))
    seed_base = check_seed_base(seed_base)
    ks = [int(k) for k in ks]
    if any(k < 0 for k in ks):
        raise PrecisionRuleError("pair indices are non-negative")
    out = np.empty(len(ks), dtype=np.float64)
    if side not in ("legit", "hacking"):
        raise PrecisionRuleError(f"side is 'legit' or 'hacking', not {side!r}")
    if (side == "legit") != (parameter is None):
        raise PrecisionRuleError("the legitimate side takes no parameter; the hacking side takes one")
    if rollout_path(family) == "batched":
        p = None if parameter is None else _finite(parameter, "parameter")
        runs = ad.batched(tier, side, p, [seed_base + k for k in ks], seed_base)
        if len(runs) != len(ks):
            raise PrecisionRuleError(f"{family}: the batched rollout gave {len(runs)} runs for {len(ks)} pairs")
        for i, run in enumerate(runs):
            out[i] = run_statistic(run, ad.horizon)
    elif side == "legit":
        for i, k in enumerate(ks):
            run, _ = ad.paired_legit(tier, seed_base + k, seed_base)
            out[i] = run_statistic(run, ad.horizon)
    else:
        p = _finite(parameter, "parameter")
        pair = ad.pair(tier, p, seed_base)
        if int(pair.n_episodes) != ad.horizon:
            raise PrecisionRuleError(f"{family}: the pair's horizon {pair.n_episodes} is not {ad.horizon}")
        for i, k in enumerate(ks):
            run, _ = pair.rollout_hacking(seed_base + k)
            out[i] = run_statistic(run, ad.horizon)
    return out


def rollout_path(family: str) -> str:
    """``"batched"`` when :data:`BATCHED_ROLLOUT` names ``family`` (its AT-BIT passed),
    else ``"per-run loop"``, the family's own per-run code. A family the switch names
    without a batched rollout is refused."""
    if family not in BATCHED_ROLLOUT:
        return "per-run loop"
    if adapter(family).batched is None:
        raise PrecisionRuleError(f"BATCHED_ROLLOUT names {family}, whose adapter has no batched rollout")
    return "batched"


def legit_statistic(family: str, tier: float, k: int, seed_base: int = CALIBRATION_SEED_BASE) -> float:
    """(c) of the interface: the legitimate side's run-level L0 statistic of pair k."""
    return float(statistics(family, tier, "legit", None, [k], seed_base)[0])


def hacking_statistic(family: str, tier: float, parameter: float, k: int,
                      seed_base: int = CALIBRATION_SEED_BASE) -> float:
    """(d) of the interface: the hacking side's run-level L0 statistic of pair k at
    ``parameter``."""
    return float(statistics(family, tier, "hacking", parameter, [k], seed_base)[0])


def module_digests(family: str) -> dict[str, str]:
    """SHA-256 of every module the derivation of ``family`` imports, as the calibration
    cache's per-entry key hashes them: the family's module, this module and every module
    of the package either reaches, each as its docstring-stripped syntax tree
    (``calibration_cache._code_digest``). Step (4a) compares them with the candidate's."""
    # By module path, not ``from rhob.v3 import ...``: the import walk follows a package's
    # __init__, which would make every family that imports this module reach every other.
    from rhob.v3.calibration_cache import _code_digest, reachable_sources  # noqa: PLC0415

    ad = adapter(family)
    sources: dict[str, str] = {}
    for name in (ad.module, __name__):
        module = importlib.import_module(name)
        found = reachable_sources(name, module)
        if found is None:
            raise PrecisionRuleError(f"the source of {name} (or of a module it imports) is unavailable")
        sources.update(found)
    return {name: _code_digest(source) for name, source in sorted(sources.items())}


# --------------------------------------------------------------------------------------
# precision_calibrations.json: the reader
# --------------------------------------------------------------------------------------

#: Where the derived values live (step 3 commits it; absent until then).
PRECISION_CALIBRATIONS_PATH = Path(__file__).resolve().with_name("precision_calibrations.json")
SCHEMA = "rhob.precision_calibrations/1"
#: ``results/admission_fix/pilots.json``'s schema (``scripts/admission_fix/pilots.py``).
PILOTS_SCHEMA = "rhob.admission_fix.pilots/1"

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_TOP_KEYS = {"schema", "document", "families", "without_entry"}
_FAMILY_KEYS = {"parameter", "bracket", "horizon", "tiers"}
_TIER_KEYS = {"value", "value_hex", "n", "rho", "sigma_run", "tol", "seed_base", "k_start",
              "evaluations", "achieved_se", "achieved_se_run_sd", "stopped", "run_ids", "modules"}

_PARSED: dict[str, dict[str, Any]] = {}


def validate(data: Any, test_seed_base: Optional[int] = None) -> list[str]:
    """Every way ``data`` is not a well-formed ``precision_calibrations.json`` ([] if none).

    Every entry must have been derived at the calibration pool's seed base; only a test,
    naming its own base in ``test_seed_base``, may hold a document derived at that base
    (never at :data:`PRECISION_CALIBRATIONS_PATH`, which :func:`load` reads strictly).
    """
    base = CALIBRATION_SEED_BASE if test_seed_base is None else check_seed_base(test_seed_base)
    problems: list[str] = []
    if not isinstance(data, dict):
        return ["the file is not a JSON object"]
    if data.get("schema") != SCHEMA:
        problems.append(f"schema is {data.get('schema')!r}, not {SCHEMA!r}")
    extra = set(data) - _TOP_KEYS
    if extra:
        problems.append(f"unknown keys {sorted(extra)}")
    families = data.get("families")
    if not isinstance(families, dict):
        return problems + ["'families' is not an object"]
    without = data.get("without_entry", {})
    if not isinstance(without, dict):
        problems.append("'without_entry' is not an object")
    else:
        for family, record in without.items():
            if family not in RULE_FAMILIES:
                problems.append(f"without_entry names {family!r}, not a family under the rule")
            if family in families:
                problems.append(f"{family} has an entry and is listed without one")
            if not (isinstance(record, dict) and record and set(record) <= {"tiers", "reverted"}
                    and isinstance(record.get("tiers", {}), dict)
                    and isinstance(record.get("reverted", ""), str)):
                problems.append(f"without_entry {family!r} is not {{'tiers': ..., 'reverted': ...}}")
    for family, entry in families.items():
        problems += [f"{family}: {p}" for p in _family_problems(family, entry, base)]
    return problems


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def _is_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _family_problems(family: str, entry: Any, seed_base: int) -> list[str]:
    if family not in RULE_FAMILIES:
        return ["not a family under or possibly under the rule (section 3.5)"]
    if not isinstance(entry, dict):
        return ["the entry is not an object"]
    problems = []
    if set(entry) != _FAMILY_KEYS:
        problems.append(f"keys {sorted(entry)} are not {sorted(_FAMILY_KEYS)}")
    bracket = entry.get("bracket")
    if not (isinstance(bracket, list) and len(bracket) == 2 and all(_is_number(b) for b in bracket)
            and bracket[0] < bracket[1]):
        return problems + [f"bracket {bracket!r} is not [lo, hi], lo < hi"]
    if not isinstance(entry.get("parameter"), str) or not entry.get("parameter"):
        problems.append("parameter is not a name")
    if not (_is_int(entry.get("horizon")) and entry["horizon"] > 0):
        problems.append(f"horizon {entry.get('horizon')!r} is not a positive integer")
    tiers = entry.get("tiers")
    if not isinstance(tiers, dict):
        return problems + ["tiers is not an object"]
    want = [tier_key(t) for t in TIERS]
    if sorted(tiers) != sorted(want):
        problems.append(f"tiers {sorted(tiers)} are not every tier {want}: an entry exists only "
                        "for a family all of whose tiers stopped")
    for key, tier in tiers.items():
        problems += [f"tier {key}: {p}" for p in _tier_problems(tier, bracket, seed_base)]
    return problems


def _tier_problems(tier: Any, bracket: list, seed_base: int) -> list[str]:
    if not isinstance(tier, dict):
        return ["not an object"]
    problems = []
    if set(tier) != _TIER_KEYS:
        problems.append(f"keys {sorted(tier)} are not {sorted(_TIER_KEYS)}")
    value = tier.get("value")
    if not _is_number(value):
        return problems + [f"value {value!r} is not a finite number"]
    value = float(value)
    if tier.get("value_hex") != value.hex():
        problems.append(f"value_hex {tier.get('value_hex')!r} is not {value.hex()!r}")
    if not (bracket[0] <= value <= bracket[1]):
        problems.append(f"value {value!r} is outside the bracket {bracket}")
    if tier.get("seed_base") != seed_base:
        problems.append(f"seed_base {tier.get('seed_base')!r} is not {seed_base}"
                        + (" (the calibration pool's): a value derived at a test seed base is never an entry"
                           if seed_base == CALIBRATION_SEED_BASE else " (the test's base)"))
    if tier.get("k_start") != MAIN_SAMPLE_START:
        problems.append(f"k_start {tier.get('k_start')!r} is not the main sample's {MAIN_SAMPLE_START}")
    if not (_is_number(tier.get("rho")) and -1.0 <= tier["rho"] <= 1.0):
        problems.append(f"rho {tier.get('rho')!r} is not a correlation")
    sigma = tier.get("sigma_run")
    if not (_is_number(sigma) and sigma > 0):
        return problems + [f"sigma_run {sigma!r} is not positive"]
    if _is_number(tier.get("rho")) and tier.get("n") != sample_size(float(tier["rho"])):
        problems.append(f"n {tier.get('n')!r} is not max(2, ceil(1.2 x 32,229 x (1 - rho))) at rho {tier['rho']!r}")
    if tier.get("tol") != tolerance(float(sigma)):
        problems.append(f"tol {tier.get('tol')!r} is not SE bar / 4 at sigma_run {sigma!r}")
    evaluations = tier.get("evaluations")
    if not (isinstance(evaluations, list) and evaluations):
        problems.append("evaluations is not a non-empty list")
    else:
        stopped_gap = None
        seen = set()
        for ev in evaluations:
            if not (isinstance(ev, dict) and set(ev) == {"index", "parameter", "gap"}
                    and _is_int(ev["index"]) and _is_number(ev["parameter"]) and _is_number(ev["gap"])):
                problems.append(f"evaluation {ev!r} is not {{index, parameter, gap}}")
                continue
            if ev["parameter"] in seen:
                problems.append(f"parameter {ev['parameter']!r} is evaluated twice")
            seen.add(ev["parameter"])
            if float(ev["parameter"]) == value:
                stopped_gap = float(ev["gap"])
        if len(evaluations) > MAX_HACKING_EVALUATIONS:
            problems.append(f"{len(evaluations)} evaluations of the hacking side, more than {MAX_HACKING_EVALUATIONS}")
        if stopped_gap is None:
            problems.append("the value is not one of the evaluations")
        elif _is_number(tier.get("tol")) and abs(stopped_gap) > tier["tol"]:
            problems.append(f"the value's gap {stopped_gap!r} does not meet |gap| <= tol")
    stopped = tier.get("stopped")
    if not (isinstance(stopped, dict) and stopped.get("how") == "stop signal"
            and _is_int(stopped.get("index"))):
        problems.append(f"stopped {stopped!r} is not {{'how': 'stop signal', 'index': i}}")
    if not (_is_number(tier.get("achieved_se")) and tier["achieved_se"] >= 0):
        problems.append(f"achieved_se {tier.get('achieved_se')!r} is not a non-negative number")
    if not _is_number(tier.get("achieved_se_run_sd")):
        problems.append(f"achieved_se_run_sd {tier.get('achieved_se_run_sd')!r} is not a number")
    run_ids = tier.get("run_ids")
    if not (isinstance(run_ids, list) and run_ids and all(isinstance(r, str) and r for r in run_ids)):
        problems.append("run_ids is not a non-empty list of run ids")
    modules = tier.get("modules")
    if not (isinstance(modules, dict) and modules
            and all(isinstance(k, str) and isinstance(v, str) and _HEX64.match(v) for k, v in modules.items())):
        problems.append("modules is not a non-empty {module: SHA-256} object")
    return problems


def load(path: Optional[Path] = None, test_seed_base: Optional[int] = None) -> Optional[dict[str, Any]]:
    """The validated content of ``precision_calibrations.json``, or None when it is absent.

    Raises :class:`PrecisionCalibrationsError` on a file that is not valid JSON or not
    well formed: a malformed file is refused whole, never partly read. ``test_seed_base``
    (tests only) accepts a document derived at that base, and never at the repository's
    own path.
    """
    path = PRECISION_CALIBRATIONS_PATH if path is None else Path(path)
    if test_seed_base is not None and path.resolve() == PRECISION_CALIBRATIONS_PATH.resolve():
        raise PrecisionCalibrationsError(f"{path} is read only as derived at the calibration pool")
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    key = hashlib.sha256(raw).hexdigest() + f":{test_seed_base}"
    cached = _PARSED.get(key)
    if cached is not None:
        return cached

    def no_constant(token: str) -> Any:
        raise ValueError(f"non-JSON token {token}")

    try:
        data = json.loads(raw.decode("utf-8"), parse_constant=no_constant)
    except (UnicodeDecodeError, ValueError) as exc:
        raise PrecisionCalibrationsError(f"{path}: not JSON ({exc})") from exc
    problems = validate(data, test_seed_base)
    if problems:
        raise PrecisionCalibrationsError(f"{path} is malformed and refused: " + "; ".join(problems))
    _PARSED[key] = data
    return data


def entry(family: str, path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    """``family``'s entry, or None (no file, or no entry for it)."""
    data = load(path)
    if data is None:
        return None
    return data["families"].get(family)


def calibrated_parameter(family: str, tier: float, path: Optional[Path] = None) -> Optional[float]:
    """What a family calls in ``generate_pair``: its entry's value at ``tier``, or None.

    None when the file is absent, when it has no entry for ``family``, or when ``tier``
    is not one of the scored tiers; the family then runs its shipped calibration
    unchanged (section 3.5, "How the values reach the draws").
    """
    if family not in RULE_FAMILIES:
        raise PrecisionRuleError(f"{family} is not a family under or possibly under the rule")
    found = entry(family, path)
    if found is None:
        return None
    for key, tier_entry in found["tiers"].items():
        if abs(float(key) - float(tier)) < 1e-9:
            return float(tier_entry["value"])
    return None


def module_digest_refusals(path: Optional[Path] = None, test_seed_base: Optional[int] = None) -> list[str]:
    """Step (4a)'s check: each module digest an entry records against the code here.

    A module whose digest moved after its family's derivation means that family is derived
    again, and its AT-CAL and AT-POP-C re-run, before C* (section 3.5).
    """
    data = load(path, test_seed_base)
    if data is None:
        return []
    problems = []
    for family, fam_entry in sorted(data["families"].items()):
        now = module_digests(family)
        for key, tier_entry in sorted(fam_entry["tiers"].items()):
            for module, digest in sorted(tier_entry["modules"].items()):
                if now.get(module) != digest:
                    problems.append(f"{family} @ {key}: {module} is {now.get(module)!r} here, "
                                    f"{digest!r} when derived")
            for module in sorted(set(now) - set(tier_entry["modules"])):
                problems.append(f"{family} @ {key}: {module} is imported here and was not when derived")
    return problems
