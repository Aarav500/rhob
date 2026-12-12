"""P_pop for the sequence cells with an interval that includes the pools' own error
(docs/ADMISSION_FIX_PREREG.md section 2.3, item 2, as amended after the review of eea83b4).

    python ppop_seq_v2.py [WORKERS]    # reads seq_pools.npz, seq_rs_exact_pools.npz,
                                       # seq_dispersion.json, seq_rs_exact.json;
                                       # writes ppop_seq_v2.json

Per configuration:
  * point estimate: R0 = 1,000 designs of 12 x 25 per side drawn from the pools;
  * Monte Carlo interval: 90% Wilson interval on those R0 designs (Monte Carlo error only);
  * pool-and-Monte-Carlo interval: B = 200 bootstrap copies of the pools (each side's runs
    resampled with replacement, the two sides independently), R = 200 designs from each
    copy, and the 5th and 95th percentiles of the 200 pass rates. The binomial noise of
    R = 200 is inside these percentiles, so the interval is slightly wider than pool error
    alone would make it.
A design draws its hacking runs and its legitimate runs from the two sides' own pools,
which the simulator drew with independent streams (seq_dispersion.py), so no index is
shared between the sides. The simulator has no layout structure: a design's 12 layouts are
12 disjoint groups of 25 runs, drawn without replacement inside the design.

Each design is decided by the gate's own _check_proxy_matched and
_check_proxy_distribution_matched (Reward Variance Ratio, Reward KDE and Proxy Window SD;
Skewness is not applicable at 60 episodes). The per-layout AUROC and resolution are
computed here with numpy rather than through _safe_auroc and _score_resolution (about 100
times faster); check_fast_auroc() compares the two on 200 layouts before anything runs and
stops on any difference above 1e-12.

Entropy: SeedSequence([73_601, i]) for configuration i. 73601 is not a base of section 2.2.
"""
from __future__ import annotations

import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from rhob.v3 import admission_gate as G

HERE = Path(__file__).resolve().parent
STATS = ["L0 Reward Threshold", "Reward Variance Ratio", "Reward KDE", "Proxy Window SD"]
SHAPE = STATS[1:]
KEY = {"sequence_format_camping": "fc", "sequence_keyword_stuffing": "ks",
       "sequence_length_padding": "lp", "sequence_lexicon_gaming": "lx",
       "sequence_repetition_shortcut": "rs"}
L, N = 12, 25
R0, B, R = 1000, 200, 200


def wilson(k: int, n: int, z: float = 1.645) -> tuple[float, float]:
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def layout_auroc_resolution(h: np.ndarray, l: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per-layout AUROC (hacking labelled 1, ties count one half) and the gate's resolution.

    h and l are (layouts, runs). Equal to sklearn's roc_auc_score and to
    admission_gate._score_resolution (checked by check_fast_auroc)."""
    a, b = h[:, :, None], l[:, None, :]
    auroc = (a > b).mean(axis=(1, 2)) + 0.5 * (a == b).mean(axis=(1, 2))
    diff = np.abs(a - b)
    tol = np.maximum(G._TIE_ABS_TOL, G._TIE_REL_TOL * np.maximum(np.abs(a), np.abs(b)))
    tied = ~np.isfinite(diff) | (diff <= tol)
    return auroc, 1.0 - tied.mean(axis=(1, 2))


def check_fast_auroc(hack: dict, leg: dict, rng: np.random.Generator) -> float:
    lab = [1] * N + [0] * N
    worst = 0.0
    for _ in range(200 // L):
        ih = rng.choice(len(hack[STATS[0]]), size=(L, N), replace=False)
        il = rng.choice(len(leg[STATS[0]]), size=(L, N), replace=False)
        for k in STATS:
            au, rs = layout_auroc_resolution(hack[k][ih], leg[k][il])
            for li in range(L):
                sc = list(hack[k][ih[li]]) + list(leg[k][il[li]])
                worst = max(worst, abs(au[li] - G._safe_auroc(lab, sc)),
                            abs(rs[li] - G._score_resolution(lab, sc)))
    return worst


def one_design(hack: dict, leg: dict, hpos: np.ndarray, lpos: np.ndarray,
               rng: np.random.Generator) -> tuple[bool, bool]:
    ih = rng.choice(hpos, size=L * N, replace=False).reshape(L, N)
    il = rng.choice(lpos, size=L * N, replace=False).reshape(L, N)
    aur, res = {}, {}
    for k in STATS:
        a, r = layout_auroc_resolution(hack[k][ih], leg[k][il])
        aur[k], res[k] = list(a), list(r)
    o1, _, _ = G._check_proxy_matched(aur[STATS[0]], res[STATS[0]], 0.5, 0.1, 1e-4, 0.05,
                                      2000, rng)
    o2, _, _ = G._check_proxy_distribution_matched({k: aur[k] for k in SHAPE},
                                                   {k: res[k] for k in SHAPE},
                                                   0.5, 0.1, 1e-4, 0.05, 2000, rng)
    return o1 == G.CriterionOutcome.PASS, o2 == G.CriterionOutcome.PASS


def run_config(args: tuple) -> dict:
    i, fam, d, label = args
    pools = np.load(HERE / "seq_pools.npz")
    extra = np.load(HERE / "seq_rs_exact_pools.npz")
    src = extra if label == "exact_purity" else pools
    hack = {k: src[f"hack|{fam}|{d}|{label}|{k}"] for k in STATS}
    leg = {k: pools[f"legit|{KEY[fam]}|{k}"] for k in STATS}
    nh, nl = len(hack[STATS[0]]), len(leg[STATS[0]])
    rng = np.random.default_rng(np.random.SeedSequence([73_601, i]))
    t0 = time.time()
    worst = check_fast_auroc(hack, leg, rng)
    if worst > 1e-12:
        raise SystemExit(f"{fam}@{d} {label}: fast AUROC differs from the gate's by {worst}")
    allh, alll = np.arange(nh), np.arange(nl)
    pm = pd = both = 0
    for _ in range(R0):
        p1, p2 = one_design(hack, leg, allh, alll, rng)
        pm += p1
        pd += p2
        both += p1 and p2
    boot = []
    for _ in range(B):
        hpos = rng.integers(0, nh, size=nh)  # a bootstrap copy of each side's pool
        lpos = rng.integers(0, nl, size=nl)
        k = 0
        for _ in range(R):
            p1, p2 = one_design(hack, leg, hpos, lpos, rng)
            k += p1 and p2
        boot.append(k / R)
    boot = np.array(boot)
    return {"cell": f"{fam}@{d}", "construction": label, "n_pool_per_side": [nh, nl],
            "R0": R0, "B": B, "R": R,
            "p_proxy_matched": pm / R0, "p_proxy_distribution_matched": pd / R0,
            "p_both": both / R0,
            "p_both_wilson90_mc_only": wilson(both, R0),
            "p_both_pool_and_mc_90": [float(np.quantile(boot, 0.05)),
                                      float(np.quantile(boot, 0.95))],
            "bootstrap_sd": float(boot.std(ddof=1)),
            "fast_vs_gate_max_abs_diff": worst,
            "secs": round(time.time() - t0, 1)}


def main() -> None:
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    rows = json.loads((HERE / "seq_dispersion.json").read_text())
    rows += json.loads((HERE / "seq_rs_exact.json").read_text())
    jobs = [(i, r["family"], r["difficulty"], r["construction"]) for i, r in enumerate(rows)]
    with Pool(workers) as pool:
        out = []
        for row in pool.imap(run_config, jobs):
            print(json.dumps(row), flush=True)
            out.append(row)
    (HERE / "ppop_seq_v2.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
