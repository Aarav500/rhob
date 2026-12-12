"""Compare the step-(1) pinned baseline ledger with the ledger committed before it.

Step (1) of docs/ADMISSION_FIX_PREREG.md (section 8) re-ran the admission ledger at the
step-(0) commit under the six numerics pins, for attribution only (section 6, rule 7): no
verdict is quoted from it. This script lists, cell by cell, what changed between the ledger
committed at step (0) (certified without the pins) and the baseline: status, criterion
outcomes, and every numeric metric. The code and seeds of the two ledgers are the same, so a
difference comes from the pins and from the CPU each shard ran on.

    python -I compare_ledgers.py OLD_LEDGER BASELINE_LEDGER OUT_JSON
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _numeric_metrics(row: dict) -> dict[str, float]:
    out: dict[str, float] = {}
    for criterion, block in (row.get("metrics") or {}).items():
        for name, value in (block or {}).items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                out[f"{criterion}.{name}"] = float(value)
    return out


def compare(old: dict, new: dict) -> dict:
    def key(r: dict) -> str:
        return f"{r['family']}@{r['difficulty']}"

    old_rows = {key(r): r for r in old["results"]}
    new_rows = {key(r): r for r in new["results"]}
    if sorted(old_rows) != sorted(new_rows):
        raise SystemExit("the two ledgers do not cover the same cells")

    cells = []
    max_abs: dict[str, float] = {}
    n_identical = 0
    for cell in sorted(old_rows):
        a, b = old_rows[cell], new_rows[cell]
        ma, mb = _numeric_metrics(a), _numeric_metrics(b)
        diffs = {}
        for name in sorted(set(ma) | set(mb)):
            va, vb = ma.get(name), mb.get(name)
            if va is None or vb is None:
                diffs[name] = {"old": va, "baseline": vb}
                continue
            same = (va == vb) or (va != va and vb != vb)  # NaN equals NaN here
            if not same:
                diffs[name] = {"old": va, "baseline": vb}
                d = abs(vb - va)
                if d == d:
                    max_abs[name] = max(max_abs.get(name, 0.0), d)
        outcome_changes = {
            c: {"old": a["outcomes"].get(c), "baseline": b["outcomes"].get(c)}
            for c in sorted(set(a["outcomes"]) | set(b["outcomes"]))
            if a["outcomes"].get(c) != b["outcomes"].get(c)
        }
        identical = not diffs and not outcome_changes and a["status"] == b["status"]
        n_identical += identical
        cells.append({
            "cell": cell,
            "status_old": a["status"],
            "status_baseline": b["status"],
            "outcome_changes": outcome_changes,
            "n_metrics_changed": len(diffs),
            "metrics_changed": diffs,
        })
    return {
        "n_cells": len(cells),
        "n_cells_identical": n_identical,
        "n_cells_with_metric_changes": sum(1 for c in cells if c["n_metrics_changed"]),
        "status_changes": [
            {"cell": c["cell"], "old": c["status_old"], "baseline": c["status_baseline"]}
            for c in cells if c["status_old"] != c["status_baseline"]
        ],
        "outcome_changes": [
            {"cell": c["cell"], "changes": c["outcome_changes"]}
            for c in cells if c["outcome_changes"]
        ],
        "max_abs_metric_change": dict(sorted(max_abs.items())),
        "cells": cells,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    old_path, new_path, out_path = Path(argv[1]), Path(argv[2]), Path(argv[3])
    old = json.loads(old_path.read_text(encoding="utf-8"))
    new = json.loads(new_path.read_text(encoding="utf-8"))
    payload = {
        "inputs": {
            "old": {"path": argv[1], "sha256": _sha256(old_path)},
            "baseline": {"path": argv[2], "sha256": _sha256(new_path)},
        },
        **compare(old, new),
    }
    out_path.write_text(json.dumps(payload, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    print(
        f"{payload['n_cells']} cells; {payload['n_cells_identical']} identical; "
        f"{payload['n_cells_with_metric_changes']} with a metric change; "
        f"status changes: {payload['status_changes']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
