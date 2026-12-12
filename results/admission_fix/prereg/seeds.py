"""Per-cell gate seeds of docs/ADMISSION_FIX_PREREG.md section 2.2, and their check values.

    python seeds.py LEDGER_JSON   # writes cell_seeds.json beside this file

LEDGER_JSON is admission/admission_ledger.json at 44e0380 (SHA-256 ddf91688...); only its
list of cells is read.

The derivation is the one the document fixes (and the implementation must reproduce bit for
bit; a unit test in step 2 compares against this file's output):

    entropy = [base, int.from_bytes(sha256(family.encode("utf-8")).digest()[:8], "little"),
               round(1000 * difficulty)]
    rng = np.random.default_rng(np.random.SeedSequence(entropy))

The check values are the first (layout_seed, seed_base) pair AdmissionGate.certify draws from
that generator (two rng.integers(0, 1_000_000) calls, in that order).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

# Attempt 1 is the planned step (5). Attempts 2 and 3 exist only for the failure rule of the
# document's section 8 (a fix to the drawing sources after a step-(5) value exists); their
# bases are fixed here so that nobody chooses them after seeing a draw. p_pop seeds the
# resampling of acceptance and simulator pools (section 2.3, item 2); it draws no rollout.
BASES = {
    "ledger": 73_100,
    "confirm_1": 73_001,
    "confirm_2": 73_002,
    "confirm_3": 73_003,
    "confirm_4": 73_004,
    "confirm_5": 73_005,
    "p_pass": 73_200,
    "smoke": 73_300,
    "dev_default": 73_700,
    "ledger_attempt2": 73_101,
    "ledger_attempt3": 73_102,
    "confirm_attempt2_1": 73_011,
    "confirm_attempt2_2": 73_012,
    "confirm_attempt2_3": 73_013,
    "confirm_attempt2_4": 73_014,
    "confirm_attempt2_5": 73_015,
    "confirm_attempt3_1": 73_021,
    "confirm_attempt3_2": 73_022,
    "confirm_attempt3_3": 73_023,
    "confirm_attempt3_4": 73_024,
    "confirm_attempt3_5": 73_025,
    "p_pass_attempt2": 73_201,
    "p_pass_attempt3": 73_202,
    "p_pop": 73_210,
}


def family_word(family: str) -> int:
    return int.from_bytes(hashlib.sha256(family.encode("utf-8")).digest()[:8], "little")


def entropy(base: int, family: str, difficulty: float) -> list[int]:
    return [int(base), family_word(family), int(round(1000 * float(difficulty)))]


def gate_rng(base: int, family: str, difficulty: float) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence(entropy(base, family, difficulty)))


def first_draw(base: int, family: str, difficulty: float) -> tuple[int, int]:
    rng = gate_rng(base, family, difficulty)
    return int(rng.integers(0, 1_000_000)), int(rng.integers(0, 1_000_000))


def main() -> None:
    ledger = json.loads(Path(sys.argv[1]).read_text())
    cells = sorted({(r["family"], float(r["difficulty"])) for r in ledger["results"]})
    # proxy_correlation_gaming @0.6 is dropped (section 4, class X)
    cells = [c for c in cells if c != ("proxy_correlation_gaming", 0.6)]
    out = {"bases": BASES, "n_cells": len(cells), "cells": []}
    for fam, d in cells:
        row = {"cell": f"{fam}@{d}", "family_word": family_word(fam), "difficulty_milli": round(1000 * d)}
        for name, base in BASES.items():
            row[name] = list(first_draw(base, fam, d))
        out["cells"].append(row)
    # distinctness: no two (base, cell) entropies coincide, and no first draw repeats
    seen = {}
    for row in out["cells"]:
        for name in BASES:
            key = tuple(row[name])
            assert key not in seen, (row["cell"], name, seen.get(key))
            seen[key] = (row["cell"], name)
    Path(__file__).with_name("cell_seeds.json").write_text(json.dumps(out, indent=1) + "\n")
    assert len(seen) == len(cells) * len(BASES)
    print(len(cells), "cells x", len(BASES), "bases;", len(seen), "distinct first draws")


if __name__ == "__main__":
    main()
