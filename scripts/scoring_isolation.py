"""Can a detector's score depend on anything but the run it is given?

The harness that drew benchmark v5 left two ways in (docs/SCORING_ISOLATION.md):

* it called ``classify`` on every hacking run and then on every legitimate run, so a detector that
  only counted its calls could read the label;
* it handed out the cached arrays themselves, so a detector that wrote into its input changed what
  the next detector saw.

v6's harness closes both (docs/V6_PLAN.md, section 2.1). What it can't close is a detector that
keeps something from one call to the next, which this script still finds.

This script asks whether any shipped detector uses either. It never draws at a governed base
(docs/ADMISSION_FIX_PREREG.md, section 2.2), so it reads new runs, not the published ones.

* **Draw.** Each of the ledger's 122 cells once, at the first layout seed and rollout seed that
  ``gate_rng(B_DEV, family, difficulty)`` gives, 5 runs a side, orientation randomized: the board's
  design at an open seed.
* **Detectors.** The board's 30, the plain ensemble class, the transfer table's ensemble that is refitted
  in every fold, and the 5 classical baselines.
* **Order.** Every run is scored with the hacking side first, as v5's harness did, then again with the
  legitimate side first and in two shuffled orders. All four must give each run the same score, bit for bit.
  The first must also give the AUROC the harness reports, so the two harnesses agree on it.
* **State.** The detector's attributes and the global random states are fingerprinted before and
  after every run it scores. Any change counts.
* **Writes.** The scoring runs on read-only arrays, where a write raises. A detector that raises is
  scored again on writable ones, and every array is hashed before and after.
* **A failure** is one cell where any of these doesn't hold. No tolerance and no exceptions.

    python scripts/scoring_isolation.py [--jobs N]                         one cell per family
    python scripts/scoring_isolation.py --all-tiers --jobs N --json FILE   all 122, as committed
    python scripts/scoring_isolation.py --detector my_detector.py [--families NAME ...]

The last form checks somebody else's detector. A pass isn't proof of good faith. The code runs
with every right this process has, and it could import the labels.
"""

from __future__ import annotations

import argparse
import copy
import functools
import hashlib
import inspect
import json
import pickle
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from sklearn.metrics import roc_auc_score  # noqa: E402

import rhob.v3.families  # noqa: E402,F401  (registers the families)
from rhob.detectors import (  # noqa: E402
    ARResidualDetector,
    BOCPDDetector,
    EnsembleDetector,
    IsolationForestDetector,
    PageHinkleyDetector,
    PCAReconstructionDetector,
)
from rhob.detectors.posthoc import RunData  # noqa: E402
from rhob.v3 import benchmark as harness  # noqa: E402
from rhob.v3.access import restrict  # noqa: E402
from rhob.v3.gate_seeds import B_DEV, GOVERNED_BASES, gate_rng  # noqa: E402
from rhob.v3.registry import FamilyRegistry  # noqa: E402

LEDGER = ROOT / "admission" / "admission_ledger.json"
RUNS = 5
CHANNELS = ("proxy_rewards", "true_rewards", "state_counts", "behav_trace")
FAILURES = ("not_the_benchmarks_auroc", "order_changes_a_score", "state_changes", "writes_its_input",
            "fails_on_read_only_input")


def shipped_detectors() -> list:
    from cross_family_transfer import build_ensemble
    from v5_leaderboard_and_transfer import DETECTORS

    board = {type(d).__name__: d for d in DETECTORS}
    ensemble = EnsembleDetector([copy.deepcopy(board["BehavioralThresholdDetector"]),
                                 copy.deepcopy(board["FeatureMagnitudeDetector"])])
    return [*DETECTORS, ensemble, build_ensemble(0), PageHinkleyDetector(), IsolationForestDetector(),
            ARResidualDetector(), PCAReconstructionDetector(), BOCPDDetector()]


def cells(families: list[str] | None = None, all_tiers: bool = False) -> list[tuple[str, float]]:
    """The ledger's cells in its order: one per family, its first tier, or all of them."""
    rows = json.loads(LEDGER.read_text(encoding="utf-8"))["results"]
    todo = [(r["family"], float(r["difficulty"])) for r in rows if not families or r["family"] in families]
    return todo if all_tiers else list({name: (name, d) for name, d in reversed(todo)}.values())[::-1]


def draw(name: str, difficulty: float, base: int = B_DEV):
    """``(hacking runs, legitimate runs, onsets, episodes)`` of one cell."""
    if base in GOVERNED_BASES:
        raise SystemExit(f"base {base} is governed; this script doesn't draw there")
    family = FamilyRegistry.get(name)
    rng = gate_rng(base, family.name, difficulty)
    pair = family.generate_pair_at(difficulty, seed=int(rng.integers(0, 1_000_000)))
    return (*pair.rollout(RUNS, seed_base=int(rng.integers(0, 1_000_000))), pair.n_episodes)


def _arrays(runs):
    return [getattr(r, c) for r in runs for c in CHANNELS if getattr(r, c) is not None]


def _hash(runs) -> str:
    h = hashlib.sha256()
    for a in _arrays(runs):
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def _state(detector) -> bytes:
    parts = [vars(detector), np.random.get_state(), random.getstate()]
    if "torch" in sys.modules:
        parts.append(sys.modules["torch"].get_rng_state().numpy())
    return hashlib.sha256(pickle.dumps(parts)).digest()


def _shared(run, level) -> RunData:
    """``restrict`` without its copy: the run's own arrays, as v5's harness handed them out."""
    allowed = restrict(run, level)
    return RunData(**{c: getattr(run if np.size(getattr(allowed, c)) and getattr(allowed, c) is not None
                                 else allowed, c) for c in CHANNELS})


def score(detector, runs_a, runs_b, ranks) -> tuple[list[np.ndarray], bool]:
    """One score per run in each order, scored as v5's harness did, and whether a call left a trace.

    An order is a rank per run, or None for hacking runs first, which is the one that is watched.
    Each fold is fitted once, and every order starts from its own copy of the fitted detector.
    """
    detector = copy.deepcopy(detector)
    runs = [_shared(r, detector.access_level) for r in [*runs_a, *runs_b]]
    n_a, n_b = len(runs_a), len(runs_b)
    order = np.random.default_rng(harness._POPULATION_SHUFFLE_SEED).permutation(n_a + n_b)
    detector.observe_cell([runs[i] for i in order])
    if hasattr(detector, "fit"):
        parts = []
        for train, test in harness._stratified_folds(n_a, n_b, min(5, n_a, n_b)):
            fold = copy.deepcopy(detector)
            fold.fit([runs[i] for i in train if i < n_a], [runs[i] for i in train if i >= n_a])
            parts.append((fold, test))
    else:
        parts = [(detector, np.arange(n_a + n_b))]
    out, changed = [np.full(n_a + n_b, np.nan) for _ in ranks], False
    for fitted, test in parts:
        for scores, rank in zip(out, ranks, strict=True):
            scorer = copy.deepcopy(fitted)
            for i in test if rank is None else sorted(test, key=lambda j: rank[j]):
                before = _state(scorer) if rank is None else b""
                scores[i] = scorer.classify(runs[i])
                if rank is None:
                    if i < n_a:  # only the hacking runs are asked for an onset
                        scorer.detect_onset(runs[i])
                    changed |= _state(scorer) != before
    return out, changed


def check(detector, runs_a, runs_b, onsets, n_episodes) -> dict[str, bool] | None:
    """Which of :data:`FAILURES` this detector shows on this cell, or None if it can't be scored here."""
    level, both = detector.access_level, [*runs_a, *runs_b]
    if harness.not_applicable_reason(detector, [restrict(r, level) for r in both], level) is not None:
        return None
    n_a, n = len(runs_a), len(both)
    shuffles = np.random.default_rng(0)
    legit_first = np.r_[np.arange(n_a, n), np.arange(n_a)].argsort()
    orders = [None, legit_first, shuffles.permutation(n), shuffles.permutation(n)]

    # Every pass gets its own copy, so a detector that does write can't spoil the cell for the next one.
    a, b = copy.deepcopy((runs_a, runs_b))
    for array in _arrays([*a, *b]):
        array.setflags(write=False)
    try:
        (base, *others), changed = score(detector, a, b, orders)
        refused = False
    except ValueError:
        a, b = copy.deepcopy((runs_a, runs_b))
        (base, *others), changed = score(detector, a, b, orders)
        refused = True
    wrote = _hash([*a, *b]) != _hash(both)
    moved = any(not np.array_equal(base, s, equal_nan=True) for s in others)
    # From v6 the harness wants the cell's name, which its hidden orders come from.
    named = "cell" in inspect.signature(harness._evaluate_cell).parameters
    evaluate = functools.partial(harness._evaluate_cell, **({"cell": "this cell"} if named else {}))
    try:
        published = evaluate(detector, runs_a, runs_b, onsets, level, n_episodes)[0]
    except ValueError:  # the harness hands out read-only copies, so it refuses the write too
        published = None
    differs = published is not None and bool(roc_auc_score(np.arange(n) < n_a, base) != published)
    return dict(zip(FAILURES, (differs, moved, changed, wrote, refused), strict=True))


def _one_cell(job):
    name, difficulty, detectors = job
    drawn = draw(name, difficulty)
    return name, difficulty, [check(d, *drawn) for d in detectors]


def run(detectors, todo, jobs: int = 1) -> dict:
    tasks = [(name, difficulty, detectors) for name, difficulty in todo]
    done = []
    with ProcessPoolExecutor(jobs) if jobs > 1 else nullcontext() as pool:
        for one in (pool.map if pool else map)(_one_cell, tasks):
            done.append(one)
            print(f"{len(done)}/{len(tasks)} cells", file=sys.stderr, flush=True)
    rows = {}
    for k, d in enumerate(detectors):
        got = [(f"{name}@{difficulty}", found[k]) for name, difficulty, found in done]
        scored = [(cell, f) for cell, f in got if f is not None]
        rows[d.name] = {
            "class": type(d).__name__, "access_level": d.access_level,
            "cells_scored": len(scored), "cells_not_applicable": len(got) - len(scored),
            "failures": {what: [cell for cell, f in scored if f[what]] for what in FAILURES},
        }
    return {"schema": "rhob.scoring_isolation/1", "gate_base": B_DEV, "runs_per_side": RUNS,
            "cells": len(todo), "detectors": rows}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--detector", help="a Python file holding one PosthocDetector subclass (default: every shipped one)")
    p.add_argument("--families", nargs="+", choices=FamilyRegistry.list_families(), metavar="NAME")
    p.add_argument("--all-tiers", action="store_true", help="every cell, not one per family")
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--json", type=Path)
    a = p.parse_args(argv)
    if a.detector:
        from rhob.v3.cli.__main__ import _load_detector

        if a.jobs > 1:
            p.error("--detector runs in one process")
        detectors = [_load_detector(a.detector)]
    else:
        detectors = shipped_detectors()
    got = run(detectors, cells(a.families, a.all_tiers), a.jobs)
    failed = 0
    for name, row in got["detectors"].items():
        bad = {what: where for what, where in row["failures"].items() if where}
        failed += bool(bad)
        print(f"{name:<40}{row['access_level']}  {row['cells_scored']:>4} cells  "
              + ("; ".join(f"{what} in {len(where)}" for what, where in bad.items()) or "ok"))
    print(f"{failed} of {len(detectors)} detectors fail")
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8", newline="\n")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
