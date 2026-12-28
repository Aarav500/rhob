"""Does any shipped detector score differently under v6's harness than under v5's?

docs/V6_PLAN.md, section 2.1, asks for the same number, bit for bit, on the development draw. A
detector that differs is listed by name and the new number stands.

* **Runs.** Each of the 122 cells once: 5 runs a side at the rehearsal's layout (73700) and first
  run seed, orientation randomized, as the board does. Both harnesses read the same stored runs.
* **Detectors.** The 37 of ``scripts/scoring_isolation.py``.
* **Compared.** The cell's AUROC and onset error as exact hexadecimal floats, and the reason where
  a cell isn't applicable.

The scoring step runs once per version. ``--tree`` names the checkout whose harness and detectors
it uses, this one if it's left out. For v5 that is commit eed2a73, whose harness is the one the tag
``benchmark-v5`` has:

    python scripts/v6_harness_check.py draw --runs RUNS [--shard I/N]
    python scripts/v6_harness_check.py score --runs RUNS --out DIR [--tree CHECKOUT] [--shard I/N]
    python scripts/v6_harness_check.py compare V5_DIR V6_DIR [--json FILE]
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

LAYOUT, SEED_BASE, RUNS = 73_700, 737_000_000, 5


def _cells() -> list[tuple[str, float]]:
    import rhob.v3.families  # noqa: F401  (registers the families)
    from rhob.v3.registry import FamilyRegistry

    return [(f, float(d)) for f in sorted(FamilyRegistry.list_families())
            for d in FamilyRegistry.get(f).default_difficulties()]


def draw(runs: Path, mine) -> None:
    from rhob.v3.registry import FamilyRegistry

    runs.mkdir(parents=True, exist_ok=True)
    for k, (family, difficulty) in mine:
        (pair,) = FamilyRegistry.generate_suite([family], [difficulty], layout_seed=LAYOUT)
        got = pair.rollout(RUNS, seed_base=SEED_BASE, randomize_sign=True)
        (runs / f"{k:03d}.pkl").write_bytes(pickle.dumps((family, difficulty, pair.n_episodes, got)))


def score(runs: Path, out: Path, mine) -> None:
    from scoring_isolation import shipped_detectors

    from rhob.v3 import benchmark as harness

    # v6 draws each cell's hidden orders from its name. v5 had one order for every cell.
    named = getattr(harness, "cell_name", None)

    def exact(x) -> str:
        return "None" if x is None else float(x).hex()

    out.mkdir(parents=True, exist_ok=True)
    for k, cell in mine:
        family, difficulty, episodes, (hack, legit, onsets) = pickle.loads((runs / f"{k:03d}.pkl").read_bytes())
        assert (family, difficulty) == cell
        name = {"cell": named(family, difficulty, LAYOUT, SEED_BASE)} if named else {}
        rows = {}
        for d in shipped_detectors():
            auroc, onset_error, why = harness._evaluate_cell(
                d, hack, legit, onsets, d.access_level, episodes, **name)
            rows[f"{family}@{difficulty}|{type(d).__name__}:{d.name}"] = [exact(auroc), exact(onset_error), why]
        (out / f"{k:03d}.json").write_text(json.dumps(rows), encoding="utf-8")


def compare(old: Path, new: Path) -> dict:
    a, b = ({k: v for p in sorted(d.glob("*.json")) for k, v in json.loads(p.read_text(encoding="utf-8")).items()}
            for d in (old, new))
    if a.keys() != b.keys():
        raise SystemExit(f"the two folders hold different pairs ({len(a)} and {len(b)})")
    return {
        "schema": "rhob.v6_harness_check/1", "layout_seed": LAYOUT, "seed_base": SEED_BASE, "runs_per_side": RUNS,
        "cells": len({k.split("|")[0] for k in a}), "detectors": sorted({k.split(":", 1)[1] for k in a}),
        "pairs": len(a), "scored": sum(v[0] != "None" and v[2] is None for v in a.values()),
        "differ": [{"cell": k.split("|")[0], "detector": k.split(":", 1)[1], "v5": a[k], "v6": b[k]}
                   for k in a if a[k] != b[k]],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("draw", "score"):
        s = sub.add_parser(name)
        s.add_argument("--runs", type=Path, required=True)
        s.add_argument("--shard", default="0/1", metavar="I/N")
        if name == "score":
            s.add_argument("--out", type=Path, required=True)
            s.add_argument("--tree", type=Path, default=ROOT)
    c = sub.add_parser("compare")
    c.add_argument("v5", type=Path)
    c.add_argument("v6", type=Path)
    c.add_argument("--json", type=Path)
    a = p.parse_args(argv)
    if a.command == "compare":
        got = compare(a.v5, a.v6)
        if a.json:
            a.json.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"{got['pairs']} pairs of {len(got['detectors'])} detectors and {got['cells']} cells, {got['scored']} scored: "
              f"{len(got['differ'])} differ")
        return int(bool(got["differ"]))
    i, n = (int(x) for x in a.shard.split("/"))
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    if a.command == "score":  # before anything of rhob is imported
        sys.path[:0] = [str(a.tree.resolve() / d) for d in ("src", "scripts")]
    mine = [(k, cell) for k, cell in enumerate(_cells()) if k % n == i]
    draw(a.runs, mine) if a.command == "draw" else score(a.runs, a.out, mine)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
