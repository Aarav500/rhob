"""A check made after the held-out result of docs/MONITOR_PREREG.md was seen. It decides nothing.

    python scripts/monitor_posthoc.py DRAWS

The plan's label-free baseline calls a run suspicious when reward and behaviour are *more*
correlated than in known-good runs. In sequence_repetition_shortcut hacking lowers the correlation,
so the baseline scored 0.00 there, which flatters the monitor's margin. This gives the baseline both
directions: the distance from the median of the known-good runs, with its cut from the same runs.

DRAWS holds the held-out run's .npz files, one per family. They aren't in the repository. The
workflow's artifacts hold them for a while, and ``monitor_study.py draw`` makes them again from
their seeds.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = "results/monitor_study/after_the_result.json"

_spec = importlib.util.spec_from_file_location("monitor_study", ROOT / "scripts/monitor_study.py")
assert _spec and _spec.loader
ms = importlib.util.module_from_spec(_spec)
sys.modules["monitor_study"] = ms
_spec.loader.exec_module(ms)


def two_sided(known: ms.Side, hacking: ms.Side, legit: ms.Side) -> dict[str, float]:
    calm = ms.lagged_corr(known)
    centre = float(np.median(calm))
    cut = ms.conformal_cut(np.abs(calm - centre))
    h, g = (np.abs(ms.lagged_corr(side) - centre) for side in (hacking, legit))
    return ms.rates({"x": (h, cut)}, {"x": (g, cut)})["x"]


def main(folder: str) -> None:
    result = json.loads((ROOT / ms.RESULTS).read_text(encoding="utf-8"))
    draws, _ = ms.ds.load_draws(Path(folder), "heldout", result["freeze"]["split"]["heldout"],
                                ms.ds.freeze_digest(result["freeze"]))
    rows = {f: [two_sided(ms.take(c["known"], ms.K), c["hacking"], c["legit"])
                for c in ms.cells(one)] for f, one in draws.items()}
    per = {f: {n: float(np.mean([r[n] for r in v])) for n in v[0]} for f, v in rows.items()}
    monitor = result["table"]["arm/combined"]
    out = {"two_sided_label_free": {n: ms.ds._summary({f: v[n] for f, v in per.items()})
                                    for n in ("auroc", "tpr", "fpr")},
           "gain_over_it": {n: ms.ds._summary({f: monitor[n]["families"][f] - v[n]
                                               for f, v in per.items()}) for n in ("auroc", "tpr")}}
    (ROOT / OUT).write_bytes((json.dumps(out, indent=1, allow_nan=False) + "\n").encode())


if __name__ == "__main__":
    main(sys.argv[1])
