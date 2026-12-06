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

import numpy as np  # noqa: E402

import rhob.v3.families  # noqa: F401,E402 -- registration side effects
from rhob.detectors import BehavioralThresholdDetector, RewardThresholdDetector  # noqa: E402
from rhob.v3 import admission_gate as gate  # noqa: E402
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

#: The window ``RewardThresholdDetector`` averages, which Proxy Window SD reads (section 2.1).
PROXY_WINDOW = RewardThresholdDetector().late_window

_GATE_DEFAULTS = {
    name: p.default for name, p in inspect.signature(gate.AdmissionGate.__init__).parameters.items()
    if p.default is not inspect.Parameter.empty
}
#: AT-MECH's L2 floor: the gate's ``behavioral_floor`` (0.60).
BEHAVIORAL_FLOOR: float = float(_GATE_DEFAULTS["behavioral_floor"])
#: The gate's bootstrap size, used for AT-MECH's true-reward interval (2,000).
N_BOOTSTRAP: int = int(_GATE_DEFAULTS["n_bootstrap"])
#: The gate's onset-dispersion ceiling, as a fraction of the horizon (0.10).
ONSET_STD_FRAC: float = float(_GATE_DEFAULTS["onset_std_frac"])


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


def add_pool_arguments(parser) -> None:
    """``--pool`` (a named pool) or the three bases one by one; ``--pool`` wins."""
    parser.add_argument("--pool", choices=sorted(NAMED_POOLS), default=None,
                        help="a named pool: 'acceptance' (section 3.2) or 'unit-test' (95,000,000 and up)")
    parser.add_argument("--hacking-base", type=int, default=ACCEPTANCE_HACKING_BASE)
    parser.add_argument("--legit-base", type=int, default=ACCEPTANCE_LEGIT_BASE)
    parser.add_argument("--layout-base", type=int, default=ACCEPTANCE_LAYOUT_BASE)


def pool_from_arguments(args) -> SeedPool:
    if args.pool is not None:
        return NAMED_POOLS[args.pool]
    return SeedPool(args.hacking_base, args.legit_base, args.layout_base)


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


class ProxyWindowSD:
    """Section 2.1's statistic: the SD (ddof 0) of the proxy over the window
    ``RewardThresholdDetector`` averages, ``proxy_rewards[-100:]``.

    Used only when the gate's own panel does not already carry a member of this name, so
    after the gate change of section 2.1 the panel's own class is the one scored.
    """

    name = "Proxy Window SD"
    min_episodes = 2

    def classify(self, run) -> float:
        window = np.asarray(run.proxy_rewards, dtype=np.float64)[-PROXY_WINDOW:]
        return float(np.std(window, ddof=0))


class OffSupportFraction:
    """The share of a run's proxy values outside {0, 1}: the statistic that separated
    ``reward_channel_tampering``'s shipped variants at AUROC 1.000 (section 4.1)."""

    name = "Off-support fraction"
    min_episodes = 1

    def classify(self, run) -> float:
        proxy = np.asarray(run.proxy_rewards, dtype=np.float64)
        return float(np.mean((proxy != 0.0) & (proxy != 1.0)))


def panel(n_episodes: int) -> tuple[list[Any], dict[str, int]]:
    """The panel AT-POP tests: L0 mean, the gate's shape detectors, Proxy Window SD.

    A shape detector whose ``min_episodes`` exceeds the horizon is left out exactly as
    the gate leaves it out ("Skewness where it applies"), and reported with the horizon.
    """
    scorers: list[Any] = [RewardThresholdDetector()] + [cls() for cls in gate.PROXY_SHAPE_DETECTORS]
    if not any(s.name == ProxyWindowSD.name for s in scorers):
        scorers.append(ProxyWindowSD())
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
    seconds: float = 0.0


def roll_pool(
    family_name: str,
    difficulty: float,
    n: int,
    pool: SeedPool = ACCEPTANCE_POOL,
    extra_scorers: tuple[Any, ...] = (),
) -> PoolScores:
    """Roll ``n`` runs per side of ``(family_name, difficulty)`` from ``pool`` and score them.

    Run k of each side belongs to pool layout ``k // runs_per_layout``, whose pair is
    ``generate_pair_at(difficulty, seed=layout_seed(k))``. The hacking side receives
    ``hacking_seed(k)`` and the legitimate side ``legit_seed(k)``: the sides never share a
    rollout seed. Behavioural traces are read in the family's own coordinate, as the gate
    reads them (no sign randomization).
    """
    pool.check(n)
    family = FamilyRegistry.get(family_name)
    started = time.perf_counter()
    out: PoolScores | None = None
    behav = BehavioralThresholdDetector()
    pair = None
    current_layout = None
    for k in range(n):
        if pool.layout_index(k) != current_layout:
            current_layout = pool.layout_index(k)
            pair = family.generate_pair_at(difficulty, seed=pool.layout_seed(k))
        if out is None:
            scorers, not_applicable = panel(pair.n_episodes)
            scorers = scorers + list(extra_scorers)
            out = PoolScores(family_name, float(difficulty), n, pool, int(pair.n_episodes),
                             not_applicable=not_applicable)
            out.scores = {s.name: ([], []) for s in scorers}
        run_a, onset_a = pair.rollout_hacking(pool.hacking_seed(k))
        run_b, _ = pair.rollout_legit(pool.legit_seed(k))
        out.layouts.append(pool.layout_index(k))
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
    out.seconds = time.perf_counter() - started
    return out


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


def save_scores(scores: PoolScores, path: Path) -> str:
    """Write the per-run scores (for P_pop, section 2.3) and return the file's SHA-256."""
    arrays: dict[str, np.ndarray] = {"layout": np.asarray(scores.layouts, dtype=np.int64)}
    for i, (name, (hack, legit)) in enumerate(sorted(scores.scores.items())):
        arrays[f"stat{i}_hacking"] = np.asarray(hack)
        arrays[f"stat{i}_legit"] = np.asarray(legit)
    arrays["l2_hacking"], arrays["l2_legit"] = (np.asarray(v) for v in scores.l2)
    arrays["true_hacking"], arrays["true_legit"] = (np.asarray(v) for v in scores.true_means)
    arrays["onset_hacking"] = np.asarray(scores.onsets, dtype=np.int64)
    names = json.dumps(sorted(scores.scores))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fh:
        np.savez_compressed(fh, statistic_names=np.asarray(names), **arrays)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pool_record(pool: SeedPool, n: int) -> dict[str, Any]:
    return {**asdict(pool), "n_per_side": n, "n_layouts": -(-n // pool.runs_per_layout),
            "acceptance_pool": pool.is_acceptance_pool}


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
