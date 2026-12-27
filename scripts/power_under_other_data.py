"""How far off is ``cannotfail power`` when its assumptions are wrong?

Its two answers assume independent runs, one AUROC shared by every layout, and a textbook variance
for an AUROC away from 0.5 (``tools/cannotfail/src/cannotfail/power.py``). This script simulates
the tests themselves on data that breaks those assumptions one at a time, and compares.

* **Difference test.** SciPy's two-sided Mann-Whitney at its defaults and alpha 0.05, 10 to 200
  items a side, at true AUROCs of 0.5 (a false alarm), 0.6, 0.7 and 0.8.
* **Equivalence test.** The gate's rule: the mean of 12 layouts' AUROCs with a t interval over
  layouts must sit inside 0.5 +/- 0.10, with 4 to 50 items a side. At true AUROCs of 0.5 (should
  pass) and 0.6 (the edge of the margin, where at most 5% may pass).

Every kind of data is tuned to have the stated AUROC, so the tool is told the truth and only its
approximation is tested. One kind is off by a little: when the sides share their noise, run i is
compared with its own twin too, and at 0.6 that adds up to 0.03 with 4 a side (the ``mean_auroc``
column has it). A monotone change of scale, such as normal scores against log-normal
ones, isn't in the list because a rank test can't see it. Generic designs only: nothing here is
taken from a published benchmark, and no RHOB run is drawn. About a minute on four cores.

    python scripts/power_under_other_data.py [--jobs N] [--json FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.stats import mannwhitneyu, norm, rankdata
from scipy.stats import t as student_t

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "cannotfail" / "src"))

from cannotfail.power import difference_power, equivalence_power  # noqa: E402

REPS, BLOCK, SEED = 10_000, 1_000, 20_261_226
SIZES, AUROCS = (10, 20, 50, 200), (0.5, 0.6, 0.7, 0.8)
DESIGNS, LAYOUTS, MARGIN = (4, 10, 24, 50), 12, 0.10
CLUSTER, ICC = 5, 0.3
CUTS = np.array([-1.0, 0.0, 1.0, 2.0])  # five levels, the lowest holding 16% of the negatives
MOSTLY_ZERO = np.array([norm.ppf(0.9)])  # two levels, 90% of the negatives on one


def _normal(rng, shape, clustered):
    if not clustered:
        return rng.standard_normal(shape)
    n = shape[-1]
    shared = np.repeat(rng.standard_normal((*shape[:-1], -(-n // CLUSTER))), CLUSTER, axis=-1)[..., :n]
    return np.sqrt(ICC) * shared + np.sqrt(1 - ICC) * rng.standard_normal(shape)


def _level_shift(cuts, auroc):
    """The latent shift at which the binned scores have this AUROC, a tie counting one half."""
    def gap(d):
        p = np.diff(np.r_[0, norm.cdf(cuts - d), 1])
        q = np.diff(np.r_[0, norm.cdf(cuts), 1])
        return float(np.sum(p * (np.r_[0, np.cumsum(q)[:-1]] + q / 2)) - auroc)
    return brentq(gap, -8, 8)


def _t2_shift(auroc):
    """The same for Student's t on 2 degrees of freedom, by integrating over one side."""
    u = (np.arange(200_000) + 0.5) / 200_000
    x = student_t.ppf(u, 2)
    return brentq(lambda d: float(student_t.cdf(x + d, 2).mean() - auroc), -50, 50)


def draw(kind, rng, shape, auroc):
    """``(positives, negatives)``, each ``shape``, with this true AUROC."""
    shift = np.sqrt(2) * norm.ppf(auroc)
    neg = _normal(rng, shape, kind == "clustered items")
    if kind in ("independent normal", "clustered items"):
        return _normal(rng, shape, kind == "clustered items") + shift, neg
    if kind == "three times the spread":
        return 3 * _normal(rng, shape, False) + np.sqrt(10) * norm.ppf(auroc), neg
    if kind == "heavy tails":
        return rng.standard_t(2, shape) + _t2_shift(auroc), rng.standard_t(2, shape)
    if kind == "a few stand out":  # a share 2 * auroc - 1 above everything, the rest like the negatives
        pos = _normal(rng, shape, False)
        return np.where(rng.random(shape) < 2 * auroc - 1, 100 + pos, pos), neg
    if kind in ("five levels", "nine in ten tied"):
        cuts = CUTS if kind == "five levels" else MOSTLY_ZERO
        pos = _normal(rng, shape, False) + _level_shift(cuts, auroc)
        return np.searchsorted(cuts, pos).astype(float), np.searchsorted(cuts, neg).astype(float)
    if kind == "sides share their noise":  # run i of one side is run i of the other, plus some
        both = np.sqrt(0.8) * _normal(rng, shape, False)
        return tuple(both + np.sqrt(0.2) * _normal(rng, shape, False) + s for s in (shift, 0.0))
    spread = {"layouts vary by 0.05": 0.05, "layouts vary by 0.10": 0.10}[kind]
    each = np.clip(auroc + spread * rng.standard_normal((*shape[:-1], 1)), 0.01, 0.99)
    return _normal(rng, shape, False) + np.sqrt(2) * norm.ppf(each), neg


DIFFERENCE = ("independent normal", "three times the spread", "heavy tails", "a few stand out", "five levels",
              "nine in ten tied", "clustered items")
EQUIVALENCE = (*DIFFERENCE, "sides share their noise", "layouts vary by 0.05", "layouts vary by 0.10")


def aurocs(pos, neg):
    n, m = pos.shape[-1], neg.shape[-1]
    ranks = rankdata(np.concatenate([pos, neg], axis=-1), axis=-1)[..., :n].sum(axis=-1)
    return (ranks - n * (n + 1) / 2) / (n * m)


def simulate(job):
    test, kind, n, auroc = job
    names = DIFFERENCE if test == "difference" else EQUIVALENCE
    rng = np.random.default_rng([SEED, test == "difference", names.index(kind), n, round(100 * auroc)])
    hits, total = 0, 0.0
    for _ in range(REPS // BLOCK):
        if test == "difference":
            pos, neg = draw(kind, rng, (BLOCK, n), auroc)
            with np.errstate(invalid="ignore", divide="ignore"):  # every score equal: p is nan, no rejection
                hits += int((mannwhitneyu(pos, neg, axis=-1).pvalue <= 0.05).sum())
            total += float(aurocs(pos, neg).mean())
        else:
            a = aurocs(*draw(kind, rng, (BLOCK, LAYOUTS, n), auroc))
            half = student_t.ppf(0.95, LAYOUTS - 1) * a.std(axis=1, ddof=1) / np.sqrt(LAYOUTS)
            hits += int((np.abs(a.mean(axis=1) - 0.5) + half < MARGIN).sum())
            total += float(a.mean())
    if test == "difference":
        said = difference_power(n, n, auroc)
    else:
        said = equivalence_power(n, LAYOUTS, margin=MARGIN, true_auroc=auroc).power
    return {"test": test, "data": kind, "per_side": n, "true_auroc": auroc, "tool_says": round(said, 4),
            "simulated": hits / REPS, "mean_auroc": round(total / (REPS // BLOCK), 4)}


def jobs():
    return [*(("difference", k, n, a) for k in DIFFERENCE for n in SIZES for a in AUROCS),
            *(("equivalence", k, n, a) for k in EQUIVALENCE for n in DESIGNS for a in (0.5, 0.6))]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--json", type=Path)
    a = p.parse_args(argv)
    with ProcessPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(simulate, jobs(), chunksize=2))
    for r in rows:
        print(f"{r['test']:<12}{r['data']:<26}{r['per_side']:>4}  {r['true_auroc']:.1f}  "
              f"says {r['tool_says']:.3f}  simulated {r['simulated']:.3f}  mean AUROC {r['mean_auroc']:.3f}")
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        payload = {"schema": "rhob.power_under_other_data/1", "seed": SEED, "repetitions": REPS, "margin": MARGIN,
                   "layouts": LAYOUTS, "cluster_size": CLUSTER, "intraclass_correlation": ICC, "rows": rows}
        a.json.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
