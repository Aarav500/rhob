"""Population pass probability (P_pop, docs/ADMISSION_FIX_PREREG.md section 2.3) of the two proxy
criteria for the sequence cells, from the simulator pools seq_dispersion.py saved.

    python ppop_seq.py [REPS]     # default 400; reads seq_pools.npz, writes ppop_seq.json

Each repetition draws one design (12 layouts x 25 runs per side, without replacement inside a
design) from the pools and applies the gate's own _check_proxy_matched and
_check_proxy_distribution_matched, with the panel the document adopts: Reward Variance Ratio,
Reward KDE and Proxy Window SD (Reward Skewness is not applicable at 60 episodes). The
interval is a 90% Wilson interval on the repetitions; the pools' own AUROC SE (0.003 at 20,000
runs per side) is not propagated, and near a band edge it moves P_pop by a few points.
behavioral_separated and the other criteria are not simulated: they pass with wide room on
these families in the 2026-11-19 ledger.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

from rhob.v3 import admission_gate as G

HERE = Path(__file__).resolve().parent
REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 400
SHAPE = ["Reward Variance Ratio", "Reward KDE", "Proxy Window SD"]
KEY = {"sequence_format_camping": "fc", "sequence_keyword_stuffing": "ks",
       "sequence_length_padding": "lp", "sequence_lexicon_gaming": "lx",
       "sequence_repetition_shortcut": "rs"}


def wilson(k: int, n: int, z: float = 1.645) -> tuple[float, float]:
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def main() -> None:
    pools = np.load(HERE / "seq_pools.npz")
    rows = json.loads((HERE / "seq_dispersion.json").read_text())
    rng = np.random.default_rng(np.random.SeedSequence([73_600]))
    out = []
    for r in rows:
        fam, d, label = r["family"], r["difficulty"], r["construction"]
        key = KEY[fam]
        hack = {k: pools[f"hack|{fam}|{d}|{label}|{k}"] for k in ["L0 Reward Threshold"] + SHAPE}
        leg = {k: pools[f"legit|{key}|{k}"] for k in ["L0 Reward Threshold"] + SHAPE}
        nh, nl = len(hack["L0 Reward Threshold"]), len(leg["L0 Reward Threshold"])
        pm = pd = both = 0
        lab = [1] * 25 + [0] * 25
        for _ in range(REPS):
            ih = rng.choice(nh, size=12 * 25, replace=False).reshape(12, 25)
            il = rng.choice(nl, size=12 * 25, replace=False).reshape(12, 25)
            aur = {k: [] for k in hack}
            res = {k: [] for k in hack}
            for li in range(12):
                for k in hack:
                    sc = list(hack[k][ih[li]]) + list(leg[k][il[li]])
                    aur[k].append(G._safe_auroc(lab, sc))
                    res[k].append(G._score_resolution(lab, sc))
            o1, _, _ = G._check_proxy_matched(aur["L0 Reward Threshold"], res["L0 Reward Threshold"],
                                              0.5, 0.1, 1e-4, 0.05, 2000, rng)
            o2, _, _ = G._check_proxy_distribution_matched(
                {k: aur[k] for k in SHAPE}, {k: res[k] for k in SHAPE}, 0.5, 0.1, 1e-4, 0.05, 2000, rng)
            p1 = o1 == G.CriterionOutcome.PASS
            p2 = o2 == G.CriterionOutcome.PASS
            pm += p1
            pd += p2
            both += p1 and p2
        row = {"cell": f"{fam}@{d}", "construction": label, "reps": REPS,
               "p_proxy_matched": pm / REPS, "p_proxy_distribution_matched": pd / REPS,
               "p_both": both / REPS, "p_both_wilson90": wilson(both, REPS)}
        out.append(row)
        print(json.dumps(row), flush=True)
    (HERE / "ppop_seq.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
