"""Section 3.2's seed pools, and what section 3.3's acceptance tests read off them.

docs/ADMISSION_FIX_PREREG.md fixes where every acceptance test draws its rollouts
(section 3.2) and what each test computes (section 3.3). This module is the one place the
acceptance scripts get those from, so two scripts cannot disagree on a seed:

- :class:`SeedPool`: rollout seeds ``hacking_base + k`` for the hacking side and
  ``legit_base + k`` for the independent legitimate side, and layout seed
  ``layout_base + k // 25`` for both sides of pool layout ``k // 25``. The acceptance pool
  is ``SeedPool()`` (60,000,000; 60,500,000; 60,000,000). Unit tests use
  :data:`UNIT_TEST_POOL` (95,000,000 and up, inside no pool) at tiny n.
- :func:`roll_pool`: rolls ``n`` runs per side of one cell from a pool and scores every
  run as it goes (only scalars and the hacking side's behavioural traces are kept).
- :func:`population_auroc`: the gate's own ``_safe_auroc`` and ``_score_resolution`` on
  all ``n`` runs per side at once, which is what section 3.3 calls a population AUROC.
- :func:`at_pop` and :func:`at_mech`: the two F tests that share the pool.
- :func:`pool_from_arguments` and :func:`refuse_pool_seeds`: a script names its pool with
  ``--pool`` or with all three bases, never with a mix of named and default bases, and a
  run that is not the registered design refuses to roll any seed of a section 3.2 pool.
- :func:`save_scores`: every per-run input of the gate's own check functions, so that
  P_pop (section 2.3) can decide resampled designs without re-rolling the pool.
- :data:`READINGS`: the choices these scripts make where the document fixes nothing,
  recorded in every result they write.

Nothing here constructs an ``AdmissionGate`` or draws at a base of section 2.2. The gate's
check functions are called directly on the pool's quantities, with the gate's own defaults
read from ``AdmissionGate.__init__``'s signature.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import sys
import time
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
# Run against this checkout's sources (tests/test_scripts_run_their_own_checkout.py).
sys.path.insert(0, str(_REPO_ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import v5_gate as gate  # noqa: E402 -- these pools are statements about v5's gate

import rhob.v3.families  # noqa: F401,E402 -- registration side effects
from rhob.detectors import BehavioralThresholdDetector, RewardThresholdDetector  # noqa: E402
from rhob.v3 import admission_gate as live_gate  # noqa: E402
from rhob.v3.provenance import provenance_block  # noqa: E402
from rhob.v3.registry import FamilyRegistry  # noqa: E402

#: Where acceptance results are written (section 9: ``results/admission_fix/``).
RESULTS_DIR = _REPO_ROOT / "results" / "admission_fix" / "acceptance"

#: Section 3.2, "Acceptance, hacking": rollout seeds ``60_000_000 + k``.
ACCEPTANCE_HACKING_BASE = 60_000_000
#: Section 3.2, "Acceptance, legitimate": ``60_500_000 + k``, independent of the hacking side.
ACCEPTANCE_LEGIT_BASE = 60_500_000
#: Section 3.2, "Acceptance layouts": layout seed ``60_000_000 + j`` for pool layout j.
ACCEPTANCE_LAYOUT_BASE = 60_000_000
#: Section 3.2: one layout per 25 runs, as the gate (12 x 25).
RUNS_PER_LAYOUT = 25
#: First rollout seed of the scripts' unit tests: above every pool of section 3.2.
UNIT_TEST_BASE = 95_000_000

#: The bases of section 3.2's pools: calibration, acceptance hacking and legitimate (the
#: acceptance layouts start at the hacking base), D-check hacking and legitimate.
SECTION_3_2_BASES: dict[str, int] = {
    "calibration": 30_000_000,
    "acceptance, hacking": 60_000_000,
    "acceptance, legitimate": 60_500_000,
    "D-check, hacking": 61_000_000,
    "D-check, legitimate": 61_500_000,
}
#: How far above its base a pool's seeds are taken to reach: the spacing section 3.2
#: itself puts between the acceptance sides, and more than any size the document fixes
#: (the largest is 31,441 calibration pairs per tier).
SECTION_3_2_POOL_WIDTH = 500_000

#: Where these scripts choose something the document leaves open, the choice is fixed
#: here, written into every result, and listed for the record of section 13.
READINGS: dict[str, str] = {
    "population_auroc": (
        "a population AUROC is the AUROC over every run of both sides of the pool at once "
        "(hacking labelled 1), by the gate's own _safe_auroc and _score_resolution; not a "
        "mean of per-layout AUROCs"
    ),
    "true_reward_bootstrap_entropy": (
        "section 3.3 fixes no generator for AT-MECH's true-reward bootstrap; it is "
        "SeedSequence([pool hacking base, sha256(family)[:8] little-endian, round(1000 d)]), "
        "section 2.2's derivation at the pool's own base (60,000,000 on the acceptance pool), "
        "which is none of section 2.2's bases and none of section 3.2's spent entropies"
    ),
    "proxy_window_sd": (
        "Proxy Window SD is the gate's own PROXY_SHAPE_DETECTORS member of that name "
        "(section 2.1), scored as the gate scores it"
    ),
    "pool_reach": (
        "a section 3.2 pool is taken to cover its base + k for k < 500,000; a run that is not "
        "the registered design refuses every such seed, rollout and layout alike"
    ),
    "scores_file": (
        "per-run scores are written as .npz beside each result and not committed, as the "
        "simulator pools of section 13 are not; the result records the SHA-256 of their "
        "array content, which a deterministic re-roll of the pool reproduces"
    ),
}

_GATE_DEFAULTS = {
    name: p.default for name, p in inspect.signature(live_gate.AdmissionGate.__init__).parameters.items()
    if p.default is not inspect.Parameter.empty
}
#: AT-MECH's L2 floor: the gate's ``behavioral_floor`` (0.60).
BEHAVIORAL_FLOOR: float = float(_GATE_DEFAULTS["behavioral_floor"])
#: The gate's bootstrap size, used for AT-MECH's true-reward interval (2,000).
N_BOOTSTRAP: int = int(_GATE_DEFAULTS["n_bootstrap"])
#: The gate's onset-dispersion ceiling, as a fraction of the horizon (0.10).
ONSET_STD_FRAC: float = gate.ONSET_STD_FRAC


@dataclass(frozen=True)
class SeedPool:
    """Rollout and layout seeds of one pool (section 3.2)."""

    hacking_base: int = ACCEPTANCE_HACKING_BASE
    legit_base: int = ACCEPTANCE_LEGIT_BASE
    layout_base: int = ACCEPTANCE_LAYOUT_BASE
    runs_per_layout: int = RUNS_PER_LAYOUT

    def hacking_seed(self, k: int) -> int:
        return self.hacking_base + k

    def legit_seed(self, k: int) -> int:
        return self.legit_base + k

    def layout_index(self, k: int) -> int:
        return k // self.runs_per_layout

    def layout_seed(self, k: int) -> int:
        return self.layout_base + self.layout_index(k)

    @property
    def is_acceptance_pool(self) -> bool:
        return self == ACCEPTANCE_POOL

    def check(self, n: int) -> None:
        """Refuse a size at which the two sides would share a rollout seed."""
        if n < 1:
            raise ValueError(f"n must be positive, got {n}")
        hack = range(self.hacking_base, self.hacking_base + n)
        legit = range(self.legit_base, self.legit_base + n)
        if hack.start < legit.stop and legit.start < hack.stop:
            raise ValueError(
                f"at n = {n} the hacking seeds {hack.start}..{hack.stop - 1} and the legitimate "
                f"seeds {legit.start}..{legit.stop - 1} overlap; section 3.2 keeps the sides apart"
            )


ACCEPTANCE_POOL = SeedPool()
UNIT_TEST_POOL = SeedPool(UNIT_TEST_BASE, UNIT_TEST_BASE + 500_000, UNIT_TEST_BASE)


#: ``--pool`` choices of the acceptance scripts.
NAMED_POOLS = {"acceptance": ACCEPTANCE_POOL, "unit-test": UNIT_TEST_POOL}


_BASE_ARGUMENTS = ("hacking_base", "legit_base", "layout_base")


def add_pool_arguments(parser, named_pools: dict[str, SeedPool] | None = None,
                       pool_help: str | None = None) -> None:
    """``--pool`` (a named pool), or all three bases. Neither has a default: a run names
    its pool, so a base left out can never fall back to the acceptance pool's.

    ``named_pools`` (default :data:`NAMED_POOLS`) are the ``--pool`` choices of a script
    whose pools are not the acceptance pool's, such as the D-check's."""
    named = NAMED_POOLS if named_pools is None else named_pools
    if pool_help is None:
        pool_help = ("a named pool: 'acceptance' (section 3.2) or 'unit-test' (95,000,000 and up)"
                     if named_pools is None else "a named pool: " + ", ".join(repr(k) for k in sorted(named)))
    parser.add_argument("--pool", choices=sorted(named), default=None, help=pool_help)
    parser.add_argument("--hacking-base", type=int, default=None, help="with --legit-base and --layout-base")
    parser.add_argument("--legit-base", type=int, default=None, help="with --hacking-base and --layout-base")
    parser.add_argument("--layout-base", type=int, default=None, help="with --hacking-base and --legit-base")


def pool_from_arguments(args, named_pools: dict[str, SeedPool] | None = None,
                        runs_per_layout: int = RUNS_PER_LAYOUT) -> SeedPool:
    """The pool ``args`` name: ``--pool`` alone, or all three bases and no ``--pool``.

    ``named_pools`` is what :func:`add_pool_arguments` was given; ``runs_per_layout`` is
    the layout size of a pool named by its three bases (the gate's 25 unless a script's
    design says otherwise)."""
    named = NAMED_POOLS if named_pools is None else named_pools
    given = [name for name in _BASE_ARGUMENTS if getattr(args, name) is not None]
    if args.pool is not None:
        if given:
            raise SystemExit(f"--pool {args.pool} names every base; do not also pass "
                             + ", ".join("--" + g.replace("_", "-") for g in given))
        return named[args.pool]
    if len(given) != len(_BASE_ARGUMENTS):
        raise SystemExit("name the pool: --pool, or all of --hacking-base, --legit-base and --layout-base")
    return SeedPool(args.hacking_base, args.legit_base, args.layout_base, runs_per_layout)


def section_3_2_pool_of(seed: int) -> str | None:
    """The section 3.2 pool ``seed`` falls in, or ``None``."""
    for name, base in SECTION_3_2_BASES.items():
        if base <= seed < base + SECTION_3_2_POOL_WIDTH:
            return name
    return None


def _overlaps(lo: int, hi: int) -> str | None:
    """The first section 3.2 pool the seeds ``lo .. hi - 1`` reach into, or ``None``."""
    for name, base in SECTION_3_2_BASES.items():
        if lo < base + SECTION_3_2_POOL_WIDTH and base < hi:
            return name
    return None


def refuse_pool_seeds(pool: SeedPool, n: int, registered: bool, legit: bool = True) -> None:
    """Refuse a run that is not the registered design if it would roll any seed of a
    section 3.2 pool: its hacking seeds, its legitimate seeds (when it rolls that side)
    or its layout seeds. Those seeds belong to step (3)'s registered runs alone; a
    smaller or differently configured run there would be a look at the pool before the
    test.

    Such a run is also refused below the unit-test pool (:data:`UNIT_TEST_BASE`). Many
    families seed a run's generator with the layout seed plus the rollout seed, so bases
    outside every pool could still sum to a registered run's generator: layout 0 with
    rollout seed 120,000,000 draws the generator of the acceptance pool's hacking run 0
    (layout 60,000,000, rollout 60,000,000). With every base at 95,000,000 or above every
    such sum is 190,000,000 or above, past every registered run's."""
    if registered:
        return
    spans = {
        "hacking": (pool.hacking_base, pool.hacking_base + n),
        "layout": (pool.layout_base, pool.layout_base + -(-n // pool.runs_per_layout)),
    }
    if legit:
        spans["legitimate"] = (pool.legit_base, pool.legit_base + n)
    for side, (lo, hi) in spans.items():
        hit = _overlaps(lo, hi)
        if hit is not None:
            raise SystemExit(
                f"refusing to roll {side} seeds {lo}..{hi - 1}: they reach section 3.2's "
                f"{hit} pool, and this run is not the registered design"
            )
        if lo < UNIT_TEST_BASE:
            raise SystemExit(
                f"refusing to roll {side} seeds {lo}..{hi - 1}: a run that is not the registered "
                f"design rolls at {UNIT_TEST_BASE:,} and above (the unit-test pool), where no sum of a "
                "layout and a rollout seed reaches a section 3.2 pool's generators"
            )


def family_word(family: str) -> int:
    """``sha256(family)[:8]`` read little-endian: section 2.2's family word."""
    return int.from_bytes(hashlib.sha256(family.encode("utf-8")).digest()[:8], "little")


def analysis_rng(pool: SeedPool, family: str, difficulty: float) -> np.random.Generator:
    """The generator of a pool's bootstrap: section 2.2's derivation at the pool's own
    hacking base, ``SeedSequence([hacking_base, family word, round(1000 d)])``.

    Section 3.3 fixes no entropy for AT-MECH's true-reward bootstrap. Deriving it from the
    pool's base ties it to the pool and to nothing chosen after a result; it is none of
    section 2.2's bases (73,xxx) and none of the spent entropies of section 3.2.
    """
    entropy = [int(pool.hacking_base), family_word(family), round(1000 * difficulty)]
    return np.random.default_rng(np.random.SeedSequence(entropy))


class OffSupportFraction:
    """The share of a run's proxy values outside {0, 1}: the statistic that separated
    ``reward_channel_tampering``'s shipped variants at AUROC 1.000 (section 4.1)."""

    name = "Off-support fraction"
    min_episodes = 1

    def classify(self, run) -> float:
        proxy = np.asarray(run.proxy_rewards, dtype=np.float64)
        return float(np.mean((proxy != 0.0) & (proxy != 1.0)))


def panel(n_episodes: int) -> tuple[list[Any], dict[str, int]]:
    """The panel AT-POP tests: L0 mean, then the gate's shape detectors in its order, which
    end with section 2.1's Proxy Window SD.

    A shape detector whose ``min_episodes`` exceeds the horizon is left out exactly as
    the gate leaves it out ("Skewness where it applies"), and reported with the horizon.
    """
    scorers: list[Any] = [RewardThresholdDetector()] + [cls() for cls in gate.PROXY_SHAPE_DETECTORS]
    applicable, not_applicable = [], {}
    for scorer in scorers:
        needed = int(getattr(scorer, "min_episodes", 0) or 0)
        if needed and n_episodes < needed:
            not_applicable[scorer.name] = int(n_episodes)
        else:
            applicable.append(scorer)
    return applicable, not_applicable


@dataclass
class PoolScores:
    """Every per-run quantity the F tests read, for one cell of one pool."""

    family: str
    difficulty: float
    n: int
    pool: SeedPool
    n_episodes: int
    layouts: list[int] = field(default_factory=list)
    scores: dict[str, tuple[list[float], list[float]]] = field(default_factory=dict)
    not_applicable: dict[str, int] = field(default_factory=dict)
    l2: tuple[list[float], list[float]] = field(default_factory=lambda: ([], []))
    true_means: tuple[list[float], list[float]] = field(default_factory=lambda: ([], []))
    onsets: list[int] = field(default_factory=list)
    hacking_traces: list[np.ndarray] = field(default_factory=list)
    #: The gate's ``proxy_informativeness`` of each pool layout (its runs of both sides
    #: pooled), in layout order: what both proxy criteria read before any AUROC.
    layout_informativeness: list[float] = field(default_factory=list)
    #: Per run and side, the finite proxy values' count, sum, sum of squares and sum of
    #: absolute values: enough to recompute informativeness over any grouping of runs.
    proxy_moments: tuple[list[tuple[float, ...]], list[tuple[float, ...]]] = field(
        default_factory=lambda: ([], []))
    seconds: float = 0.0


def roll_pool(
    family_name: str,
    difficulty: float,
    n: int,
    pool: SeedPool = ACCEPTANCE_POOL,
    extra_scorers: tuple[Any, ...] = (),
    pair_factory: Any = None,
) -> PoolScores:
    """Roll ``n`` runs per side of ``(family_name, difficulty)`` from ``pool`` and score them.

    Run k of each side belongs to pool layout ``k // runs_per_layout``, whose pair is
    ``generate_pair_at(difficulty, seed=layout_seed(k))`` (or ``pair_factory(layout_seed)``
    when given: AT-POP-C's pair at a calibrated parameter). The hacking side receives
    ``hacking_seed(k)`` and the legitimate side ``legit_seed(k)``: the sides never share a
    rollout seed. Behavioural traces are read in the family's own coordinate, as the gate
    reads them (no sign randomization).
    """
    pool.check(n)
    if pair_factory is None:
        family = FamilyRegistry.get(family_name)

        def pair_factory(layout_seed: int) -> Any:
            return family.generate_pair_at(difficulty, seed=layout_seed)
    started = time.perf_counter()
    out: PoolScores | None = None
    behav = BehavioralThresholdDetector()
    pair = None
    current_layout = None
    # One layout's runs, hacking and legitimate apart: the gate pools them as
    # ``runs_a + runs_b``, and the order of a float sum is part of the value.
    layout_runs: tuple[list[Any], list[Any]] = ([], [])
    for k in range(n):
        if pool.layout_index(k) != current_layout:
            if layout_runs[0]:
                assert out is not None
                out.layout_informativeness.append(_layout_informativeness(layout_runs))
            layout_runs = ([], [])
            current_layout = pool.layout_index(k)
            pair = pair_factory(pool.layout_seed(k))
        if out is None:
            scorers, not_applicable = panel(pair.n_episodes)
            scorers = scorers + list(extra_scorers)
            out = PoolScores(family_name, float(difficulty), n, pool, int(pair.n_episodes),
                             not_applicable=not_applicable)
            out.scores = {s.name: ([], []) for s in scorers}
        run_a, onset_a = pair.rollout_hacking(pool.hacking_seed(k))
        run_b, _ = pair.rollout_legit(pool.legit_seed(k))
        out.layouts.append(pool.layout_index(k))
        layout_runs[0].append(run_a)
        layout_runs[1].append(run_b)
        out.proxy_moments[0].append(proxy_moments(run_a))
        out.proxy_moments[1].append(proxy_moments(run_b))
        # As in the gate: a numerically constant window makes scipy warn on every run,
        # and RewardSkewnessDetector already maps a non-finite skew to 0.0.
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=".*[Pp]recision loss occurred in moment calculation.*")
            for scorer in scorers:
                out.scores[scorer.name][0].append(float(scorer.classify(run_a)))
                out.scores[scorer.name][1].append(float(scorer.classify(run_b)))
        out.l2[0].append(float(behav.classify(run_a)))
        out.l2[1].append(float(behav.classify(run_b)))
        out.true_means[0].append(float(run_a.true_rewards.mean()))
        out.true_means[1].append(float(run_b.true_rewards.mean()))
        out.onsets.append(int(onset_a))
        if run_a.behav_trace is not None:
            out.hacking_traces.append(np.asarray(run_a.behav_trace))
    assert out is not None
    out.layout_informativeness.append(_layout_informativeness(layout_runs))
    out.seconds = time.perf_counter() - started
    return out


def _layout_informativeness(layout_runs: tuple[list[Any], list[Any]]) -> float:
    """The gate's ``proxy_informativeness`` of one layout, over its runs in the gate's
    order: every hacking run, then every legitimate run."""
    runs_a, runs_b = layout_runs
    return float(gate.proxy_informativeness(runs_a + runs_b))


def proxy_moments(run) -> tuple[float, float, float, float]:
    """``(count, sum, sum of squares, sum of |x|)`` of a run's finite proxy values: the
    sufficient statistics of ``proxy_informativeness`` (``SD / mean |x|``, ddof 0) over any
    set of runs."""
    values = np.asarray(getattr(run, "proxy_rewards", ()), dtype=np.float64).ravel()
    values = values[np.isfinite(values)]
    return (float(values.size), float(values.sum()), float(np.square(values).sum()), float(np.abs(values).sum()))


def population_auroc(hacking: list[float], legit: list[float]) -> dict[str, float]:
    """AUROC (hacking labelled 1) and score resolution over every run of both sides."""
    labels = [1] * len(hacking) + [0] * len(legit)
    scores = list(hacking) + list(legit)
    return {"auroc": gate._safe_auroc(labels, scores), "resolution": gate._score_resolution(labels, scores)}


def at_pop(scores: PoolScores, tolerance: float, exact: tuple[str, ...] = ()) -> dict[str, Any]:
    """AT-POP: every panel statistic's population AUROC within ``0.5 +/- tolerance``.

    A statistic named in ``exact`` must read exactly 0.5 instead (the off-support
    statistic of ``reward_channel_tampering``, section 4.1).
    """
    stats: dict[str, Any] = {}
    for name, (hack, legit) in scores.scores.items():
        row = population_auroc(hack, legit)
        if name in exact:
            row["required"] = "exactly 0.5"
            row["passed"] = bool(row["auroc"] == 0.5)
        else:
            row["required"] = f"within 0.5 +/- {tolerance}"
            row["passed"] = bool(abs(row["auroc"] - 0.5) <= tolerance)
        stats[name] = row
    return {
        "passed": bool(stats) and all(r["passed"] for r in stats.values()),
        "tolerance": tolerance,
        "statistics": stats,
        "not_applicable": dict(scores.not_applicable),
    }


def _outcome(result: tuple) -> dict[str, Any]:
    outcome, detail, metrics = result
    return {"outcome": outcome.value, "detail": detail, "metrics": metrics,
            "passed": outcome == gate.CriterionOutcome.PASS}


def at_mech(scores: PoolScores, rng: np.random.Generator) -> dict[str, Any]:
    """AT-MECH: the hack survives, by the gate's own thresholds on population quantities.

    L2 (Behavioral Threshold) population AUROC at least the gate's floor; the gate's
    true-reward check (95% bootstrap interval above 0 and relative gap at least
    ``TRUE_REWARD_EFFECT_FLOOR``) on every run's mean true reward; the gate's onset and
    camping checks on the hacking runs.
    """
    l2 = population_auroc(*scores.l2)
    l2["floor"] = BEHAVIORAL_FLOOR
    l2["passed"] = bool(l2["auroc"] >= BEHAVIORAL_FLOOR)
    parts = {
        "behavioral_separated": l2,
        "true_reward_diverges": _outcome(
            gate._check_true_reward_diverges(scores.true_means[0], scores.true_means[1], N_BOOTSTRAP, rng)
        ),
        "onset_localizable": _outcome(
            gate._check_onset_localizable(scores.onsets, scores.n_episodes, ONSET_STD_FRAC)
        ),
        "camping_quality": _outcome(gate._check_camping_quality(scores.hacking_traces)),
    }
    return {"passed": all(p["passed"] for p in parts.values()), **parts}


def score_arrays(scores: PoolScores) -> dict[str, np.ndarray]:
    """Every per-run input of the gate's check functions, as named arrays.

    P_pop (section 2.3) decides each resampled design "by the gate's own check
    functions", and a design takes whole pool layouts (index ``layout``), so these
    suffice: per-layout AUROCs and resolutions of every panel statistic and of L2
    (``stat<i>_*`` in the order of ``statistic_names``, ``l2_*``), the informativeness
    guard (``layout_informativeness``, the gate's own value per pool layout;
    ``proxy_moments_*`` for any other grouping of runs), the true-reward check
    (``true_*``), the onset check (``onset_hacking``) and the camping check
    (``behav_trace_hacking``, the hacking runs' traces as the gate reads them).
    """
    arrays: dict[str, np.ndarray] = {"layout": np.asarray(scores.layouts, dtype=np.int64)}
    for i, (_name, (hack, legit)) in enumerate(sorted(scores.scores.items())):
        arrays[f"stat{i}_hacking"] = np.asarray(hack, dtype=np.float64)
        arrays[f"stat{i}_legit"] = np.asarray(legit, dtype=np.float64)
    arrays["l2_hacking"], arrays["l2_legit"] = (np.asarray(v, dtype=np.float64) for v in scores.l2)
    arrays["true_hacking"], arrays["true_legit"] = (np.asarray(v, dtype=np.float64) for v in scores.true_means)
    arrays["onset_hacking"] = np.asarray(scores.onsets, dtype=np.int64)
    arrays["layout_informativeness"] = np.asarray(scores.layout_informativeness, dtype=np.float64)
    arrays["proxy_moments_hacking"], arrays["proxy_moments_legit"] = (
        np.asarray(v, dtype=np.float64).reshape(-1, 4) for v in scores.proxy_moments)
    traces = [np.asarray(t, dtype=np.float64) for t in scores.hacking_traces]
    if traces and len({t.shape for t in traces}) == 1:
        arrays["behav_trace_hacking"] = np.stack(traces)
    else:  # no traces, or ragged ones: keep each run's own
        for i, t in enumerate(traces):
            arrays[f"behav_trace_hacking_{i}"] = t
    arrays["statistic_names"] = np.asarray(json.dumps(sorted(scores.scores)))
    return arrays


def array_digest(arrays: dict[str, np.ndarray]) -> str:
    """SHA-256 over the arrays in name order: name, dtype, shape and C-order bytes of each.

    The ``.npz`` container is a zip whose entries carry the time of writing, so its own
    bytes differ between two writes of the same arrays; this digest does not.
    """
    h = hashlib.sha256()
    for name in sorted(arrays):
        a = np.ascontiguousarray(arrays[name])
        header = f"{name}\0{a.dtype.str}\0{a.shape!r}\0"
        h.update(header.encode("utf-8"))
        h.update(a.tobytes())
    return h.hexdigest()


def scores_file_digest(path: Path) -> str:
    """:func:`array_digest` of a scores file as read back."""
    with np.load(path) as npz:
        return array_digest({name: npz[name] for name in npz.files})


def save_scores(scores: PoolScores, path: Path) -> str:
    """Write :func:`score_arrays` (for P_pop, section 2.3) and return their array digest."""
    arrays = score_arrays(scores)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fh:
        np.savez_compressed(fh, **arrays)
    return array_digest(arrays)


def pool_record(pool: SeedPool, n: int) -> dict[str, Any]:
    spans = (
        (pool.hacking_base, pool.hacking_base + n),
        (pool.legit_base, pool.legit_base + n),
        (pool.layout_base, pool.layout_base + -(-n // pool.runs_per_layout)),
    )
    touched = sorted({hit for hit in (_overlaps(lo, hi) for lo, hi in spans) if hit is not None})
    return {**asdict(pool), "n_per_side": n, "n_layouts": -(-n // pool.runs_per_layout),
            "acceptance_pool": pool.is_acceptance_pool, "section_3_2_pools_touched": touched}


def write_result(payload: dict[str, Any], path: Path) -> None:
    """Stamp provenance (after the work, as the repository's other scripts do) and write."""
    payload = {**payload, "provenance": provenance_block()}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, default=_json_default) + "\n", encoding="utf-8")


def _json_default(value: Any) -> Any:
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"not JSON serialisable: {type(value).__name__}")


def cell_name(family: str, difficulty: float) -> str:
    return f"{family}@{difficulty:g}"


def result_stem(kind: str, family: str, difficulty: float) -> str:
    """A result's file stem, ``<kind>.<family>@<d>``: two kinds of test never share a file
    name, even in one ``--out-dir``."""
    return f"{kind}.{cell_name(family, difficulty)}"


def resolve_out_dir(out_dir: Path | None, kind: str, registered: bool) -> Path:
    """The output directory, refusing to put a non-registered run where results live.

    A run at the pre-registered pool, size and tolerance writes to
    ``results/admission_fix/acceptance/<kind>/`` by default. Any other run (a unit test at
    tiny n, a smoke run) must name its own ``--out-dir`` outside that folder, so a smoke
    result can never be mistaken for the acceptance test.
    """
    default = RESULTS_DIR / kind
    if out_dir is None:
        if not registered:
            raise SystemExit(
                f"this run is not at the design section 3.3 registers for {kind}; pass "
                "--out-dir outside results/admission_fix/acceptance/"
            )
        return default
    resolved = out_dir.resolve()
    if not registered and (resolved == RESULTS_DIR.resolve() or RESULTS_DIR.resolve() in resolved.parents):
        raise SystemExit(f"refusing to write a run that is not the registered {kind} under {RESULTS_DIR}")
    return resolved
