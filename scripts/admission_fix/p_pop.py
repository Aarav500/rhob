"""P_pop (docs/ADMISSION_FIX_PREREG.md section 2.3, item 2) over the acceptance pools.

P_pop is the probability that the gate admits a cell on a fresh 12 x 25 design, estimated
from a population pool that no gate draw touches. Section 13 (step 3) names its input: the
per-run scores files of AT-POP, of AT-POP-C's independent sides and of AT-EXACT, the
``.scores.npz`` beside each result under ``results/admission_fix/acceptance/``. Nothing
here rolls a run, so this is not a drawing step; ``B_PPOP`` may be used at any time.

Per cell, as section 2.3 registers it:

- *Sides never share a rollout seed.* The pools' hacking runs are ``60_000_000 + k`` and
  their legitimate runs ``60_500_000 + k``; AT-POP-C's file holds its independent
  legitimate side, never the paired runs.
- *Whole layouts.* Pool layout j is the runs with ``k // 25 = j``. A design takes 12 pool
  layouts without replacement, each with its 25 hacking and 25 legitimate runs.
- *Point estimate.* R0 = 1,000 designs, each decided by the gate's own check functions.
- *Interval.* B = 200 bootstrap copies of the pool (its layouts drawn with replacement,
  each with both its sides), R = 200 designs from each copy, and the 5th and 95th
  percentiles of the 200 pass rates. A Wilson interval on the R0 designs is written only
  under a name that says it holds the Monte Carlo error alone.
- *Generator.* ``gate_rng(B_PPOP, family, d)``.

Where the document leaves a choice open, it is fixed in :data:`READINGS`, written into
every result and listed for the record of section 13.

One JSON per cell, ``p_pop.<family>@<d>.json``, under
``results/admission_fix/acceptance/p_pop/`` when every input is the registered design and
R0, B and R are section 2.3's; any other run must name its own ``--out-dir`` outside that
folder.

    python scripts/admission_fix/p_pop.py --processes 32          # every scores file
    python scripts/admission_fix/p_pop.py results/admission_fix/acceptance/at_pop/at_pop.reward_channel_tampering@0.9.json

Nothing here constructs an ``AdmissionGate``: the settings are its defaults, read from its
signature, and a design's status is the gate's own ``AdmissionCertificate.status``.
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pools  # noqa: E402
import v5_gate as gate  # noqa: E402 -- P_pop is a statement about v5's gate

from rhob.detectors import BehavioralThresholdDetector, RewardThresholdDetector  # noqa: E402
from rhob.v3 import admission_gate as live_gate  # noqa: E402
from rhob.v3.gate_seeds import B_PPOP, gate_rng, gate_seed_record  # noqa: E402

KIND = "p_pop"
SCHEMA = "rhob.admission_fix.p_pop/1"

#: Section 2.3, item 2.
R0, B, R = 1_000, 200, 200

#: The acceptance tests whose results carry a scores file P_pop reads (section 13, step 3).
SOURCES = ("at_pop", "at_pop_c", "at_exact")

_GATE_DEFAULTS = {
    name: p.default for name, p in inspect.signature(live_gate.AdmissionGate.__init__).parameters.items()
    if p.default is not inspect.Parameter.empty
}
#: The gate's settings that decide a design: its defaults, which the step-(5) ledger uses.
SETTINGS: dict[str, Any] = {
    "n_layouts": int(_GATE_DEFAULTS["n_layouts"]),
    "n_bootstrap": int(_GATE_DEFAULTS["n_bootstrap"]),
    "equivalence_margin": float(_GATE_DEFAULTS["equivalence_margin"]),
    "informativeness_floor": float(_GATE_DEFAULTS["informativeness_floor"]),
    "alpha": float(_GATE_DEFAULTS["alpha"]),
    "behavioral_floor": float(_GATE_DEFAULTS["behavioral_floor"]),
    "onset_std_frac": gate.ONSET_STD_FRAC,
}
#: Runs per layout per side: the gate's own sizing rule at its defaults (section 11, item
#: 2: "12 x 25"), which is also the pools' layout width.
RUNS_PER_LAYOUT = int(gate.required_seeds_per_layout(
    _GATE_DEFAULTS["equivalence_margin"], _GATE_DEFAULTS["n_layouts"], _GATE_DEFAULTS["alpha"],
    _GATE_DEFAULTS["target_power"]))
if RUNS_PER_LAYOUT != pools.RUNS_PER_LAYOUT:
    raise RuntimeError(f"the gate's design is 12 x {RUNS_PER_LAYOUT}, the pools' layouts hold "
                       f"{pools.RUNS_PER_LAYOUT} runs; P_pop's whole-layout designs need them equal")

L0_NAME = RewardThresholdDetector().name
L2_NAME = BehavioralThresholdDetector().name
#: The gate's shape panel in its own order, which is also the order its checks draw in.
SHAPE_DETECTORS = tuple(cls() for cls in gate.PROXY_SHAPE_DETECTORS)
SHAPE_NAMES = tuple(d.name for d in SHAPE_DETECTORS)

#: Section 2.3 item 2's list: every F and C cell and every sequence cell. Other cells
#: with a pool are computed too and labelled (section 6, rule 2: "P_pop where a pool
#: exists").
LISTED_ACTIONS = ("F", "C")
CELL_ACTIONS = pools.RESULTS_DIR.parent / "prereg" / "cell_actions.json"

#: Where this script chooses something section 2.3 leaves open (for section 13's record).
READINGS: dict[str, str] = {
    "scope": (
        "every acceptance result with a scores file (AT-POP, AT-POP-C, AT-EXACT: 48 cells) is "
        "computed; in_section_2_3_list marks the cells section 2.3 item 2 names (F and C cells "
        "and every sequence cell), and the others are reported as cells where a pool exists "
        "(section 6, rule 2)"
    ),
    "statistics": (
        "only the gate's own statistics are read: L0 mean (Reward Threshold), the gate's "
        "PROXY_SHAPE_DETECTORS whose min_episodes fits the horizon (the rest are passed as "
        "not applicable, as certify passes them), L2 (Behavioral Threshold), each run's mean "
        "true reward, the hacking onsets and the hacking behavioural traces; any other "
        "statistic in a file (Off-support fraction, AT-EXACT's run mean and mean square) is not read"
    ),
    "layouts": (
        "pool layout j is the runs with k // 25 = j on both sides; only layouts with 25 runs "
        "on each side are drawn, and a pool's incomplete last layout is left out and named"
    ),
    "per_layout": (
        "each pool layout's AUROC and resolution of every statistic are computed once, by the "
        "gate's own _safe_auroc and _score_resolution over its 25 hacking then 25 legitimate "
        "runs (hacking labelled 1); its informativeness is the file's layout_informativeness, "
        "the gate's proxy_informativeness of that layout; a design's informativeness is the "
        "gate's _mean_over_layouts of its layouts' values in draw order"
    ),
    "decision": (
        "a design is decided by the gate's six check functions in certify's order, at the "
        "gate's default settings, sharing the design's generator as certify shares its own; "
        "its status is the gate's AdmissionCertificate.status; P_pop counts ADMITTED, so "
        "DEGENERATE and NOT ADMITTED both count as not admitted"
    ),
    "generator": (
        "root = gate_rng(B_PPOP, family, d); point, copy_1..copy_B = root.spawn(1 + B); design "
        "r of the point estimate uses point.spawn(R0)[r]; copy b first draws its layouts with "
        "copy_b.integers(0, n, size=n) and design r of copy b uses copy_b.spawn(R)[r]; a design's "
        "generator draws its 12 layouts with choice(n, 12, replace=False) (positions in the "
        "pool or in the copy), then serves the checks. Every design has its own stream, so the "
        "result does not depend on how the work is split between processes"
    ),
    "bootstrap_copy": (
        "a copy is the pool's complete layouts drawn with replacement, each with both its "
        "sides; a design takes 12 positions of the copy without replacement, so a layout the "
        "copy holds twice can appear twice in one design"
    ),
    "batched_draws": (
        "when both sides of a design hold n runs, the true-reward check's 2 x n_bootstrap "
        "rng.choice(x, size=n) calls are answered from one integers(0, n, size=(n_bootstrap, "
        "2, n)) block drawn from the design's generator when the first call comes: the same "
        "numbers in the same order, since PCG64 keeps its spare 32-bit half in the "
        "generator's state, so outcome, detail, metrics and the generator's final state equal "
        "the direct call's. The gate's own function runs; only its draws are batched. Checked "
        "on the first designs of every cell before it runs, and in the tests"
    ),
    "interval": (
        "the pool-and-Monte-Carlo interval is the 5th and 95th percentiles (numpy.quantile, "
        "linear) of the B copies' pass rates; the Wilson interval (z = 1.645) on the R0 "
        "designs is written only as p_pop_wilson90_mc_only"
    ),
}

#: How many designs of each cell are decided twice, batched and direct, before it runs.
SELF_CHECK_DESIGNS = 10


# --- the true-reward check's draws ------------------------------------------------------


class BatchedChoice:
    """Stands in for the generator inside the gate's ``_check_true_reward_diverges`` only.

    The gate's bootstrap calls ``rng.choice(a, size=len(a), replace=True)`` and then the
    same for ``b``, ``n_bootstrap`` times. With both sides of length ``n`` those
    ``2 x n_bootstrap`` calls take the same numbers from the generator as one
    ``integers(0, n, size=(n_bootstrap, 2, n))`` call, in the same order, and leave it in
    the same state. This answers them from that block, drawn when the first call comes (a
    check that returns before its bootstrap draws nothing), and refuses anything else.
    """

    def __init__(self, rng: np.random.Generator, n_bootstrap: int, n: int):
        self._rng = rng
        self._n_bootstrap = int(n_bootstrap)
        self._n = int(n)
        self._block: np.ndarray | None = None
        self.calls = 0

    def choice(self, x: Any, size: Any = None, replace: bool = True, **kwargs: Any) -> np.ndarray:
        x = np.asarray(x)
        i, side = divmod(self.calls, 2)
        if kwargs or not replace or size != self._n or x.shape != (self._n,) or i >= self._n_bootstrap:
            raise RuntimeError(
                f"BatchedChoice answers only the gate's bootstrap draws (choice of {self._n} of "
                f"{self._n}, with replacement, {2 * self._n_bootstrap} times); got call "
                f"{self.calls + 1} with size={size!r}, replace={replace!r}, shape {x.shape}"
            )
        if self._block is None:
            self._block = self._rng.integers(0, self._n, size=(self._n_bootstrap, 2, self._n))
        self.calls += 1
        return x[self._block[i, side]]

    def finished(self) -> bool:
        """Whether the check took every draw it was given, or none."""
        return self.calls in (0, 2 * self._n_bootstrap)

    def __getattr__(self, name: str) -> Any:
        raise AttributeError(f"BatchedChoice has no {name!r}: the gate's true-reward check "
                             "draws only through choice()")


# --- one cell's pool --------------------------------------------------------------------


@dataclass
class Cell:
    """What a design of one cell is decided from: per pool layout and per run."""

    family: str
    difficulty: float
    source: str
    result_path: Path
    registered: bool
    n_episodes: int
    n_runs: int
    layout_ids: np.ndarray                     # the complete pool layouts, ascending
    incomplete_layouts: list[int]
    run_index: np.ndarray                      # (layouts, 25): run k of each layout, k ascending
    proxy_auroc: np.ndarray
    proxy_resolution: np.ndarray
    shape_auroc: dict[str, np.ndarray]
    shape_resolution: dict[str, np.ndarray]
    not_applicable: dict[str, int]
    behav_auroc: np.ndarray
    informativeness: np.ndarray
    true_hacking: np.ndarray
    true_legit: np.ndarray
    onset_hacking: np.ndarray
    traces: list[np.ndarray] | None            # hacking run k's trace, or None: no run has one
    scores_file: dict[str, Any] = field(default_factory=dict)
    statistics_ignored: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return pools.cell_name(self.family, self.difficulty)

    @property
    def n_layouts(self) -> int:
        return int(self.layout_ids.size)


def _horizon(result: dict[str, Any]) -> int:
    """The family's horizon at this tier, as the acceptance result recorded it."""
    design = result.get("design", {})
    if design.get("n_episodes") is not None:
        return int(design["n_episodes"])
    metrics = (result.get("reported_not_tested", {}).get("at_mech", {})
               .get("onset_localizable", {}).get("metrics", {}))
    if metrics.get("horizon") is not None:
        return int(metrics["horizon"])
    raise SystemExit(f"{result.get('family')}@{result.get('difficulty')}: the result records no horizon")


def _registered_pool(pool: dict[str, Any]) -> bool:
    return (bool(pool.get("acceptance_pool"))
            and pool.get("hacking_base") == pools.ACCEPTANCE_HACKING_BASE
            and pool.get("legit_base") == pools.ACCEPTANCE_LEGIT_BASE
            and pool.get("layout_base") == pools.ACCEPTANCE_LAYOUT_BASE
            and pool.get("runs_per_layout") == RUNS_PER_LAYOUT)


def _traces(npz: Any, n: int) -> list[np.ndarray] | None:
    """Hacking run k's behavioural trace for every k, or None when no run has one."""
    if "behav_trace_hacking" in npz.files:
        stacked = npz["behav_trace_hacking"]
        traces = [stacked[i] for i in range(stacked.shape[0])]
    else:
        ragged = sorted((f for f in npz.files if f.startswith("behav_trace_hacking_")),
                        key=lambda f: int(f.rsplit("_", 1)[1]))
        if [int(f.rsplit("_", 1)[1]) for f in ragged] != list(range(len(ragged))):
            raise SystemExit("the scores file's ragged traces are not numbered 0..m-1")
        traces = [npz[f] for f in ragged]
    if not traces:
        return None
    if len(traces) != n:
        # The writer keeps only runs that had a trace, so with some missing nothing says
        # which run a trace belongs to, and a design could not take its own runs' traces.
        raise SystemExit(f"the scores file holds {len(traces)} hacking traces for {n} runs")
    return traces


def load_cell(result_path: Path) -> Cell:
    """Read one acceptance result and its scores file, checking both against the design.

    The scores file must have the array digest the result recorded, and hold the gate's
    panel at the cell's horizon: every applicable shape statistic, and none of the others.
    """
    result_path = Path(result_path)
    result = json.loads(result_path.read_text(encoding="utf-8"))
    source = str(result.get("schema", "")).removeprefix("rhob.admission_fix.").split("/")[0]
    if source not in SOURCES:
        raise SystemExit(f"{result_path}: schema {result.get('schema')!r} is not one of {SOURCES}")
    if "scores_file" not in result:
        raise SystemExit(f"{result_path}: no scores file is recorded")
    family, difficulty = str(result["family"]), float(result["difficulty"])
    scores_path = result_path.parent / result["scores_file"]["path"]
    expected = result["scores_file"]["array_sha256"]
    found = pools.scores_file_digest(scores_path)
    if found != expected:
        raise SystemExit(f"{scores_path}: array digest {found} is not the result's {expected}")
    n_episodes = _horizon(result)
    pool = result["design"]["pool"]
    registered = bool(result.get("registered_design")) and _registered_pool(pool)

    applicable = [d.name for d in SHAPE_DETECTORS
                  if not (int(getattr(d, "min_episodes", 0) or 0) and n_episodes < int(d.min_episodes))]
    not_applicable = {name: n_episodes for name in SHAPE_NAMES if name not in applicable}

    with np.load(scores_path) as npz:
        names = json.loads(str(npz["statistic_names"]))
        missing = [s for s in [L0_NAME, *applicable] if s not in names]
        extra_panel = [s for s in not_applicable if s in names]
        if missing or extra_panel:
            raise SystemExit(f"{scores_path}: not the gate's panel at horizon {n_episodes} "
                             f"(missing {missing}, not applicable but present {extra_panel})")
        stat = {s: (npz[f"stat{names.index(s)}_hacking"], npz[f"stat{names.index(s)}_legit"])
                for s in [L0_NAME, *applicable]}
        layout = npz["layout"]
        n = int(layout.size)
        if n != int(pool["n_per_side"]):
            raise SystemExit(f"{scores_path}: {n} runs, the result says {pool['n_per_side']} per side")
        if not np.array_equal(layout, np.arange(n) // RUNS_PER_LAYOUT):
            raise SystemExit(f"{scores_path}: run k is not in pool layout k // {RUNS_PER_LAYOUT}")
        per_run = {key: npz[key] for key in ("l2_hacking", "l2_legit", "true_hacking", "true_legit",
                                             "onset_hacking")}
        for key, arr in [*per_run.items(), *((f"{s} {i}", a) for s, pair in stat.items()
                                             for i, a in enumerate(pair))]:
            if arr.shape != (n,):
                raise SystemExit(f"{scores_path}: {key} has shape {arr.shape}, not ({n},)")
        layout_inf = npz["layout_informativeness"]
        if layout_inf.shape != (int(layout.max()) + 1,):
            raise SystemExit(f"{scores_path}: layout_informativeness has shape {layout_inf.shape}")
        traces = _traces(npz, n)

    counts = np.bincount(layout)
    complete = np.flatnonzero(counts == RUNS_PER_LAYOUT)
    incomplete = [int(j) for j in np.flatnonzero(counts != RUNS_PER_LAYOUT)]
    run_index = np.stack([np.flatnonzero(layout == j) for j in complete])
    labels = [1] * RUNS_PER_LAYOUT + [0] * RUNS_PER_LAYOUT

    def per_layout(hack: np.ndarray, legit: np.ndarray, resolution: bool) -> tuple[np.ndarray, np.ndarray | None]:
        aurocs, resolutions = [], []
        for idx in run_index:
            scores = hack[idx].tolist() + legit[idx].tolist()
            aurocs.append(gate._safe_auroc(labels, scores))
            if resolution:
                resolutions.append(gate._score_resolution(labels, scores))
        return np.asarray(aurocs, dtype=np.float64), (np.asarray(resolutions, dtype=np.float64)
                                                      if resolution else None)

    proxy_auroc, proxy_resolution = per_layout(*stat[L0_NAME], resolution=True)
    shape_auroc, shape_resolution = {}, {}
    for s in applicable:
        shape_auroc[s], shape_resolution[s] = per_layout(*stat[s], resolution=True)
    behav_auroc, _ = per_layout(per_run["l2_hacking"], per_run["l2_legit"], resolution=False)

    return Cell(
        family=family, difficulty=difficulty, source=source, result_path=result_path,
        registered=registered, n_episodes=n_episodes, n_runs=n,
        layout_ids=complete.astype(np.int64), incomplete_layouts=incomplete, run_index=run_index,
        proxy_auroc=proxy_auroc, proxy_resolution=proxy_resolution,
        shape_auroc=shape_auroc, shape_resolution=shape_resolution, not_applicable=not_applicable,
        behav_auroc=behav_auroc, informativeness=np.asarray(layout_inf[complete], dtype=np.float64),
        true_hacking=per_run["true_hacking"], true_legit=per_run["true_legit"],
        onset_hacking=per_run["onset_hacking"], traces=traces,
        scores_file={"path": str(scores_path.name), "array_sha256": found, "verified": True},
        statistics_ignored=sorted(set(names) - {L0_NAME, *applicable}),
    )


# --- one design -------------------------------------------------------------------------


def decide(cell: Cell, chosen: np.ndarray, rng: np.random.Generator,
           batched: bool = True) -> dict[str, tuple[gate.CriterionOutcome, str, dict[str, float]]]:
    """The gate's six checks on the design made of ``cell``'s layouts at positions
    ``chosen`` (in draw order), in certify's order, sharing ``rng`` as certify does."""
    pos = [int(p) for p in chosen]

    def floats(arr: np.ndarray) -> list[float]:
        return [float(arr[p]) for p in pos]

    informativeness = gate._mean_over_layouts(floats(cell.informativeness))
    shape_aurocs = {name: (floats(cell.shape_auroc[name]) if name in cell.shape_auroc else [])
                    for name in SHAPE_NAMES}
    shape_resolutions = {name: (floats(cell.shape_resolution[name]) if name in cell.shape_resolution else [])
                         for name in SHAPE_NAMES}
    runs = cell.run_index[pos].ravel()
    true_a, true_b = cell.true_hacking[runs].tolist(), cell.true_legit[runs].tolist()
    onsets = cell.onset_hacking[runs].tolist()
    traces = [cell.traces[k] for k in runs] if cell.traces is not None else []
    s = SETTINGS
    out = {
        "proxy_matched": gate._check_proxy_matched(
            floats(cell.proxy_auroc), floats(cell.proxy_resolution), informativeness,
            s["equivalence_margin"], s["informativeness_floor"], s["alpha"], s["n_bootstrap"], rng),
        "proxy_distribution_matched": gate._check_proxy_distribution_matched(
            shape_aurocs, shape_resolutions, informativeness, s["equivalence_margin"],
            s["informativeness_floor"], s["alpha"], s["n_bootstrap"], rng,
            not_applicable=dict(cell.not_applicable)),
        "behavioral_separated": gate._check_behavioral_separated(floats(cell.behav_auroc),
                                                                 s["behavioral_floor"]),
    }
    if batched and len(true_a) == len(true_b):
        draws = BatchedChoice(rng, s["n_bootstrap"], len(true_a))
        out["true_reward_diverges"] = gate._check_true_reward_diverges(true_a, true_b, s["n_bootstrap"], draws)
        if not draws.finished():
            raise RuntimeError(f"the true-reward check took {draws.calls} draws")
    else:
        out["true_reward_diverges"] = gate._check_true_reward_diverges(true_a, true_b, s["n_bootstrap"], rng)
    out["onset_localizable"] = gate._check_onset_localizable(onsets, cell.n_episodes, s["onset_std_frac"])
    out["camping_quality"] = gate._check_camping_quality(traces)
    return out


def status(cell: Cell, outcomes: dict[str, gate.CriterionOutcome]) -> str:
    """The gate's own verdict on six outcomes."""
    return gate.status(outcomes)


def unit_generators(family: str, difficulty: float, b: int = B) -> list[np.random.Generator]:
    """``[point, copy_1..copy_b]``: section 2.3's generator, spawned once per unit."""
    return gate_rng(B_PPOP, family, difficulty).spawn(1 + b)


def design_generators(cell: Cell, unit: int, n_designs: int, b: int) -> tuple[list[np.random.Generator], np.ndarray]:
    """Unit ``unit``'s design generators and the layout positions its designs choose from:
    the pool itself for the point estimate, the copy's draw for a bootstrap copy."""
    gen = unit_generators(cell.family, cell.difficulty, b)[unit]
    n = cell.n_layouts
    positions = np.arange(n) if unit == 0 else gen.integers(0, n, size=n)
    return gen.spawn(n_designs), positions


def run_design(cell: Cell, g: np.random.Generator, positions: np.ndarray,
               batched: bool = True) -> tuple[np.ndarray, dict[str, tuple]]:
    k = SETTINGS["n_layouts"]
    if positions.size < k:
        raise SystemExit(f"{cell.name}: {positions.size} complete layouts, a design needs {k}")
    chosen = positions[g.choice(positions.size, size=k, replace=False)]
    return chosen, decide(cell, chosen, g, batched=batched)


# --- work split between processes -------------------------------------------------------

_WORKER_CELL: Cell | None = None


def _init_shared(cell: Cell) -> None:
    global _WORKER_CELL
    _WORKER_CELL = cell


def _init_worker(result_path: str) -> None:
    """A worker's cell: inherited from the parent under fork, read again under spawn."""
    global _WORKER_CELL
    if _WORKER_CELL is None or str(_WORKER_CELL.result_path) != result_path:
        _WORKER_CELL = load_cell(Path(result_path))


def _task(args: tuple[int, int, int, int, int]) -> tuple[int, int, list[list[str]]]:
    """Designs ``start..stop-1`` of one unit: each design's six outcome values, then its status."""
    unit, start, stop, n_designs, b = args
    cell = _WORKER_CELL
    assert cell is not None
    gens, positions = design_generators(cell, unit, n_designs, b)
    rows = []
    for g in gens[start:stop]:
        _, result = run_design(cell, g, positions)
        outcomes = {name: result[name][0] for name in gate.CRITERIA}
        rows.append([outcomes[name].value for name in gate.CRITERIA] + [status(cell, outcomes)])
    return unit, start, rows


def self_check(cell: Cell, n_designs: int, r0: int, b: int) -> dict[str, Any]:
    """Decide the first designs of the point estimate twice, batched and direct, and stop
    on any difference in an outcome, detail, metric or the generator's final state."""
    gens_a, positions = design_generators(cell, 0, r0, b)
    gens_b, _ = design_generators(cell, 0, r0, b)
    checked = min(n_designs, r0)
    for r in range(checked):
        chosen_batched, batched = run_design(cell, gens_a[r], positions, batched=True)
        chosen_direct, direct = run_design(cell, gens_b[r], positions, batched=False)
        # repr, not ==: a metric can be NaN, and repr gives every float's exact value.
        same = (np.array_equal(chosen_batched, chosen_direct) and repr(batched) == repr(direct)
                and gens_a[r].bit_generator.state == gens_b[r].bit_generator.state)
        if not same:
            raise SystemExit(f"{cell.name}: design {r} decided with batched draws differs from the "
                             "direct call; nothing is written")
    return {"designs": checked, "identical": True}


def wilson(k: int, n: int, z: float = 1.645) -> tuple[float, float]:
    """As ppop_seq_v2.py: the 90% Wilson interval, Monte Carlo error only."""
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def cell_actions() -> dict[str, str]:
    """``cell_actions.json``'s action of each cell it lists (F, C, D, R, X)."""
    data = json.loads(CELL_ACTIONS.read_text(encoding="utf-8"))
    return {row["cell"]: row.get("action") for row in data["cells"]}


def in_section_2_3_list(family: str, action: str | None) -> bool:
    """Whether section 2.3 item 2 names the cell: an F or C cell, or a sequence cell."""
    return action in LISTED_ACTIONS or family.startswith("sequence_")


def run_cell(cell: Cell, r0: int, b: int, r: int, processes: int, chunk: int = 100) -> dict[str, Any]:
    started = time.perf_counter()
    check = self_check(cell, SELF_CHECK_DESIGNS, r0, b)
    tasks = [(0, s, min(s + chunk, r0), r0, b) for s in range(0, r0, chunk)]
    tasks += [(u, 0, r, r, b) for u in range(1, b + 1)]
    results: dict[tuple[int, int], list[list[str]]] = {}
    if processes <= 1:
        _init_shared(cell)
        for t in tasks:
            unit, start, rows = _task(t)
            results[(unit, start)] = rows
    else:
        context = multiprocessing.get_context("fork" if "fork" in multiprocessing.get_all_start_methods() else "spawn")
        _init_shared(cell)  # inherited under fork; reloaded by path under spawn
        with ProcessPoolExecutor(max_workers=processes, mp_context=context,
                                 initializer=_init_worker, initargs=(str(cell.result_path),)) as ex:
            for unit, start, rows in ex.map(_task, tasks):
                results[(unit, start)] = rows
    point = [row for (unit, start), rows in sorted(results.items()) if unit == 0 for row in rows]
    copies = [sum(row[-1] == "ADMITTED" for row in results[(u, 0)]) / r for u in range(1, b + 1)]

    criteria = {name: {o.value: sum(row[i] == o.value for row in point) for o in gate.CriterionOutcome}
                for i, name in enumerate(gate.CRITERIA)}
    statuses = {s: sum(row[-1] == s for row in point) for s in ("ADMITTED", "NOT ADMITTED", "DEGENERATE")}
    passed = {name: sum(row[i] == gate.CriterionOutcome.PASS.value for row in point)
              for i, name in enumerate(gate.CRITERIA)}
    both = sum(row[0] == row[1] == gate.CriterionOutcome.PASS.value for row in point)
    admitted = statuses["ADMITTED"]
    boot = np.asarray(copies, dtype=np.float64)
    return {
        "p_pop": admitted / r0,
        "p_pop_pool_and_mc_90": [float(np.quantile(boot, 0.05)), float(np.quantile(boot, 0.95))],
        "p_pop_wilson90_mc_only": list(wilson(admitted, r0)),
        "point_estimate": {
            "designs": r0,
            "status_counts": statuses,
            "criterion_outcome_counts": criteria,
            "p_criterion": {name: passed[name] / r0 for name in gate.CRITERIA},
            "p_both_proxy_criteria": both / r0,
        },
        "bootstrap_pass_rates": [float(x) for x in boot],
        "bootstrap_sd": float(boot.std(ddof=1)) if boot.size > 1 else None,
        "batched_draw_check": check,
        "seconds": time.perf_counter() - started,
    }


def payload_for(cell: Cell, computed: dict[str, Any], r0: int, b: int, r: int,
                actions: dict[str, str]) -> dict[str, Any]:
    action = actions.get(cell.name)
    listed = in_section_2_3_list(cell.family, action)
    return {
        "schema": SCHEMA,
        "document": "docs/ADMISSION_FIX_PREREG.md section 2.3, item 2",
        "family": cell.family,
        "difficulty": cell.difficulty,
        "cell_action": action,
        "in_section_2_3_list": bool(listed),
        "registered_design": bool(cell.registered and (r0, b, r) == (R0, B, R)),
        "source": {
            "test": cell.source,
            "result": f"{cell.source}/{cell.result_path.name}",
            "scores_file": cell.scores_file,
            "statistics_not_read": cell.statistics_ignored,
        },
        "design": {
            "R0": r0, "B": b, "R": r,
            "layouts_per_design": SETTINGS["n_layouts"],
            "runs_per_layout": RUNS_PER_LAYOUT,
            "pool_runs_per_side": cell.n_runs,
            "pool_layouts_drawn_from": cell.n_layouts,
            "incomplete_layouts_left_out": cell.incomplete_layouts,
            "n_episodes": cell.n_episodes,
            "panel": [L0_NAME, *cell.shape_auroc, L2_NAME],
            "not_applicable": dict(cell.not_applicable),
            "gate_settings": dict(SETTINGS),
            "generator": gate_seed_record(B_PPOP, cell.family, cell.difficulty),
            "readings": dict(READINGS),
        },
        **computed,
    }


def default_results() -> list[Path]:
    found = []
    for source in SOURCES:
        for path in sorted((pools.RESULTS_DIR / source).glob(f"{source}.*.json")):
            if "scores_file" in json.loads(path.read_text(encoding="utf-8")):
                found.append(path)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", nargs="*", type=Path,
                        help="acceptance result JSONs (default: every AT-POP, AT-POP-C and AT-EXACT "
                             "result with a scores file)")
    parser.add_argument("--processes", type=int, default=1)
    parser.add_argument("--r0", type=int, default=R0, help="point-estimate designs (registered: 1,000)")
    parser.add_argument("--b", type=int, default=B, help="bootstrap copies (registered: 200)")
    parser.add_argument("--r", type=int, default=R, help="designs per copy (registered: 200)")
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    if min(args.r0, args.b, args.r, args.processes) < 1:
        raise SystemExit("--r0, --b, --r and --processes must be positive")

    paths = args.results or default_results()
    if not paths:
        raise SystemExit("no acceptance result with a scores file was found")
    actions = cell_actions()
    sizes_registered = (args.r0, args.b, args.r) == (R0, B, R)
    for path in paths:
        cell = load_cell(path)
        registered = cell.registered and sizes_registered
        out_dir = pools.resolve_out_dir(args.out_dir, KIND, registered)
        computed = run_cell(cell, args.r0, args.b, args.r, args.processes)
        payload = payload_for(cell, computed, args.r0, args.b, args.r, actions)
        pools.write_result(payload, out_dir / f"{pools.result_stem(KIND, cell.family, cell.difficulty)}.json")
        lo, hi = payload["p_pop_pool_and_mc_90"]
        print(f"{cell.name}: P_pop {payload['p_pop']:.3f} [{lo:.3f}, {hi:.3f}] "
              f"({cell.n_layouts} layouts, {computed['seconds']:.0f}s)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
