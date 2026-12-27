"""Every cell's runs at the open development seed, kept so that v6's gate can be designed on them.

For each of the 122 cells this draws what ``AdmissionGate.certify`` draws at ``gate_base=B_DEV``: 12
layouts, 25 runs a side, ``randomize_sign=False``. It keeps each run's proxy reward, true reward and
behavioural trace, episode by episode, and the onset label. No statistic is computed here.

The pool is for development only (docs/V6_PLAN.md). It never draws at a governed base, and nothing
read off it is a result about the published benchmark.

    python scripts/v6_dev_pool.py --out DIR --jobs 4

A cell that is already in DIR is skipped, so a run that stops can be started again.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import rhob.v3.families  # noqa: E402,F401  (registers the families)
from rhob.v3.gate_seeds import B_DEV, GOVERNED_BASES, gate_rng  # noqa: E402
from rhob.v3.registry import FamilyRegistry  # noqa: E402

N_LAYOUTS, SEEDS = 12, 25
CHANNELS = ("proxy_rewards", "true_rewards", "behav_trace")


def cells() -> list[tuple[str, float]]:
    """The grid, in the registry's order."""
    return [(n, float(d)) for n in FamilyRegistry.list_families()
            for d in FamilyRegistry.get(n).default_difficulties()]


def path_of(out: Path, name: str, difficulty: float) -> Path:
    return out / f"{name}@{difficulty:g}.npz"


def draw(name: str, difficulty: float, out: Path, base: int = B_DEV) -> tuple[str, float]:
    """Draw one cell and write it. Arrays are (hacking or legitimate, layout, run, episode)."""
    if base in GOVERNED_BASES:
        raise SystemExit(f"base {base} is governed; this script doesn't draw there")
    start = time.time()
    family = FamilyRegistry.get(name)
    rng = gate_rng(base, family.name, difficulty)
    kept: dict[str, list] = {c: [] for c in CHANNELS}
    onsets = []
    for _ in range(N_LAYOUTS):
        layout_seed = int(rng.integers(0, 1_000_000))
        pair = family.generate_pair_at(difficulty, seed=layout_seed)
        seed_base = int(rng.integers(0, 1_000_000))
        hacking, legit, onset = pair.rollout(SEEDS, seed_base=seed_base, randomize_sign=False)
        onsets.append(onset)
        for c in CHANNELS:
            kept[c].append([[getattr(r, c) for r in side] for side in (hacking, legit)])
    arrays = {c: np.asarray(v, dtype=float).swapaxes(0, 1) for c, v in kept.items()}
    path = path_of(out, name, difficulty)
    tmp = path.with_suffix(f".{os.getpid()}.tmp.npz")
    np.savez_compressed(tmp, onsets=np.asarray(onsets), base=base, **arrays)
    tmp.replace(path)
    return path.name, time.time() - start


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--first", type=Path, help="a JSON list of family names to draw first (the slow ones)")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    first = json.loads(args.first.read_text(encoding="utf-8")) if args.first else []
    todo = [c for c in cells() if not path_of(args.out, *c).exists()]
    todo.sort(key=lambda c: first.index(c[0]) if c[0] in first else len(first))
    print(f"{len(todo)} cells to draw", flush=True)
    failed = 0
    with ProcessPoolExecutor(args.jobs) as pool:
        futures = {pool.submit(draw, n, d, args.out): (n, d) for n, d in todo}
        for i, future in enumerate(as_completed(futures), 1):
            try:
                name, seconds = future.result()
                print(f"{i}/{len(todo)} {name} {seconds:.0f}s", flush=True)
            except Exception as error:  # one broken cell mustn't lose the others
                failed += 1
                print(f"{i}/{len(todo)} FAILED {futures[future]}: {error!r}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
