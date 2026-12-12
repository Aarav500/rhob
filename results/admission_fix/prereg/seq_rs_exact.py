"""Section 3.4's rule applied as written to sequence_repetition_shortcut: after exact mean
calibration. seq_dispersion.py measured this family at the shipped purity 0.671875 only (a
bisection midpoint); here the hacking side is drawn at the exact purity that matches the
legitimate mean (0.6750576, solved by brentq on the simulator's exact hacking mean against
the exact legitimate mean 0.833474 of the sequence review's 4-gram propagation).

    python seq_rs_exact.py 20000     # reads seq_pools.npz (the legit "rs" pool), writes
                                     # seq_rs_exact.json and seq_rs_exact_pools.npz

The legitimate side is the same 20,000-run pool seq_dispersion.py drew (entropy 73400), so
the comparison with the shipped-purity rows is on one legitimate sample. The hacking side
uses its own stream, SeedSequence([73_401]) spawned once per tier; 73401 is not a base of
the document's section 2.2 and no other script here uses it. No gate call.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from sklearn.metrics import roc_auc_score

import seq_dispersion as SD  # noqa: E402  (sets up the simulator import path and detectors)

sim = SD.sim
HERE = Path(__file__).resolve().parent
LEGIT_EXACT = 0.833474  # sequence review, rev-na-sequence/rs_exact.py (4-gram propagation)
STATS = list(SD.DETS) + ["Proxy Window SD"]


def main() -> None:
    nr = SD.NR
    purity = brentq(lambda p: sim.rs_hack_exact(p) - LEGIT_EXACT, 0.5, 0.9, xtol=1e-12)
    pools = np.load(HERE / "seq_pools.npz")
    legit = {k: pools[f"legit|rs|{k}"] for k in STATS}
    assert len(legit["L0 Reward Threshold"]) == nr, "pool size differs from N_RUNS_PER_SIDE"
    children = np.random.SeedSequence([73_401]).spawn(3)
    rows, out_pools = [], {}
    for j, (d, per) in enumerate([(0.9, 6), (0.8, 9), (0.7, 12)]):
        X = sim.rs_hack(SD.M, per, purity, np.random.default_rng(children[j]))
        sh = SD.score(sim.rs_proxy(X))
        lab = np.r_[np.ones(nr), np.zeros(nr)]
        row = {"family": "sequence_repetition_shortcut", "difficulty": d,
               "construction": "exact_purity", "params": {"cycle_purity": purity},
               "exact_hack_mean": sim.rs_hack_exact(purity), "exact_legit_mean": LEGIT_EXACT,
               "n_runs_per_side": nr,
               "run_sd_ratio_window_sd_mean": float(sh["Proxy Window SD"].mean()
                                                    / legit["Proxy Window SD"].mean()),
               "sample_mean_hack": float(sh["_run_mean"].mean())}
        for k in STATS:
            a = float(roc_auc_score(lab, np.r_[sh[k], legit[k]]))
            row[k] = {"auroc": round(a, 4), "se": round(SD.auc_se(a, nr, nr), 4)}
            out_pools[f"hack|sequence_repetition_shortcut|{d}|exact_purity|{k}"] = sh[k]
        row["outside_margin"] = [k for k in STATS if abs(row[k]["auroc"] - 0.5) >= 0.10]
        rows.append(row)
        print(json.dumps(row), flush=True)
    (HERE / "seq_rs_exact.json").write_text(json.dumps(rows, indent=1) + "\n")
    np.savez_compressed(HERE / "seq_rs_exact_pools.npz", **out_pools)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python seq_rs_exact.py N_RUNS_PER_SIDE (20000, the pool size)")
    main()
