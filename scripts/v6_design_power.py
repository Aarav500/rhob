"""What benchmark v6's gate can and can't tell apart, on made-up runs (docs/V6_PLAN.md, section 3).

Four questions, all at the v6 design (12 layouts, 27 runs a side):

* ``matched``: two sides with one law. How often do all the equivalence tests pass together? Uses the
  gate's own scorers on a bank of runs, and draws designs from the bank.
* ``leak``: one test whose true AUROC is a given number. How often does it pass?
* ``order``: a drift, a smoothness or a cycle on the hacking side only. How large does it have to be
  before the three order statistics refuse it nine times in ten?
* ``true_reward``: a gap that differs from layout to layout. How often does the check pass, by how
  large the mean gap is next to its spread over layouts? And how often does it pass a pair whose mean
  gap is 0, next to the pooled check of v5?

No benchmark environment is drawn. The generator is ``SeedSequence([20261226, question])``.

    python scripts/v6_design_power.py            # writes results/v6/design_power.json, about 1 minute
    python scripts/v6_design_power.py --check    # the committed file and the plan's table agree
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.stats import norm, rankdata

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from rhob.v3 import admission_gate as gate  # noqa: E402

OUT = ROOT / "results" / "v6" / "design_power.json"
PLAN = ROOT / "docs" / "V6_PLAN.md"
LAYOUTS = 12
RUNS = gate.required_seeds_per_layout()
MARGIN = gate.EQUIVALENCE_MARGIN
MULT = gate.ci_multiplier(LAYOUTS)
HORIZONS = (40, 60, 200)
#: Run-level and episode-level SD of the made-up proxy, the test suite's control family's.
RUN_SD = EPISODE_SD = 0.05
BANK, DESIGNS = 5000, 2000


def rng_for(question: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([20261226, question]))


def aurocs(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """AUROC over the last axis, ties at half credit."""
    n, m = a.shape[-1], b.shape[-1]
    ranks = rankdata(np.concatenate([a, b], axis=-1), axis=-1)[..., :n].sum(axis=-1)
    return (ranks - n * (n + 1) / 2) / (n * m)


def passes(layout_aurocs: np.ndarray) -> np.ndarray:
    """TOST over the layouts (last axis), with the bootstrap SE at its limit, SD / sqrt(L)."""
    mean = layout_aurocs.mean(axis=-1)
    half = MULT * layout_aurocs.std(axis=-1) / math.sqrt(LAYOUTS)
    return (mean - half > 0.5 - MARGIN) & (mean + half < 0.5 + MARGIN)


def noise(rng: np.random.Generator, runs: int, episodes: int) -> np.ndarray:
    return 0.5 + rng.normal(0, RUN_SD, (runs, 1)) + rng.normal(0, EPISODE_SD, (runs, episodes))


def autoregressive(rng: np.random.Generator, runs: int, episodes: int, phi: float, lag: int) -> np.ndarray:
    burn = 40 * lag
    e = rng.normal(0, EPISODE_SD, (runs, episodes + burn))
    for t in range(lag, episodes + burn):
        e[:, t] = phi * e[:, t - lag] + math.sqrt(1 - phi**2) * e[:, t]
    return 0.5 + rng.normal(0, RUN_SD, (runs, 1)) + e[:, burn:]


def score(runs: np.ndarray, scorers: list) -> np.ndarray:
    """(scorers, runs): each of the gate's own scorers on each run."""
    wrapped = [SimpleNamespace(proxy_rewards=r) for r in runs]
    return np.array([[s.classify(r) for r in wrapped] for s in scorers])


def pass_rates(rng: np.random.Generator, hack: np.ndarray, legit: np.ndarray) -> tuple[np.ndarray, float]:
    """Pass rate of each statistic, and of all of them together, over designs drawn from the banks."""
    need = LAYOUTS * RUNS
    ok = []
    for _ in range(DESIGNS):
        a = hack[:, rng.permutation(hack.shape[1])[:need]].reshape(-1, LAYOUTS, RUNS)
        b = legit[:, rng.permutation(legit.shape[1])[:need]].reshape(-1, LAYOUTS, RUNS)
        ok.append(passes(aurocs(a, b)))
    ok = np.array(ok)
    return ok.mean(axis=0), float(ok.all(axis=1).mean())


def matched() -> dict:
    out = {}
    for i, episodes in enumerate(HORIZONS):
        rng = rng_for(100 + i)
        scorers = [gate.RewardThresholdDetector(), *(cls() for cls in gate.PROXY_SHAPE_DETECTORS)]
        scorers = [s for s in scorers if (getattr(s, "min_episodes", 0) or 0) <= episodes]
        each, together = pass_rates(rng, score(noise(rng, BANK, episodes), scorers),
                                    score(noise(rng, BANK, episodes), scorers))
        out[str(episodes)] = {"tests": len(scorers), "all_pass": round(together, 3),
                              "each": {s.name: round(float(p), 3) for s, p in zip(scorers, each)}}
    return out


def leak() -> dict:
    rng = rng_for(200)
    out = {}
    for truth in (0.50, 0.52, 0.54, 0.56, 0.58, 0.60, 0.62, 0.65):
        shift = math.sqrt(2) * norm.ppf(truth)
        a = rng.normal(shift, 1, (20000, LAYOUTS, RUNS))
        b = rng.normal(0, 1, (20000, LAYOUTS, RUNS))
        out[f"{truth:.2f}"] = round(float(passes(aurocs(a, b)).mean()), 3)
    return out


ORDER = [cls() for cls in (gate.ProxyTrendScorer, gate.ProxyAutocorrelationScorer,
                           gate.ProxySerialDependenceScorer)]
PATTERNS = {
    # name: (sizes tried, runs at a size)
    "drift": ((0.05, 0.1, 0.15, 0.2, 0.3, 0.4),
              lambda rng, n, t, s: noise(rng, n, t) + s * EPISODE_SD * np.linspace(-1, 1, t)),
    "smoothness": ((0.05, 0.1, 0.15, 0.2, 0.3), lambda rng, n, t, s: autoregressive(rng, n, t, s, 1)),
    "cycle": ((0.1, 0.2, 0.3, 0.4, 0.5), lambda rng, n, t, s: autoregressive(rng, n, t, s, 4)),
}


def order() -> dict:
    out: dict = {}
    for i, episodes in enumerate(HORIZONS):
        rng = rng_for(300 + i)
        legit = score(noise(rng, 2000, episodes), ORDER)
        for name, (sizes, make) in PATTERNS.items():
            row = {}
            for size in sizes:
                each, together = pass_rates(rng, score(make(rng, 2000, episodes, size), ORDER), legit)
                row[f"{size:g}"] = {"refused": round(1 - together, 3),
                                    "refused_by": {s.name: round(1 - float(p), 3) for s, p in zip(ORDER, each)}}
            smallest = next((s for s in row if row[s]["refused"] >= 0.9), None)
            out.setdefault(name, {})[str(episodes)] = {"smallest_refused_90": smallest, "by_size": row}
    return out


def true_reward() -> dict:
    rng = rng_for(400)
    mult = gate.ci_multiplier(LAYOUTS, 0.025)

    def by_layout(gaps: np.ndarray) -> np.ndarray:
        return gaps.mean(axis=-1) - mult * gaps.std(axis=-1) / math.sqrt(LAYOUTS) > 0

    power = {}
    for ratio in (0.0, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
        power[f"{ratio:g}"] = round(float(by_layout(rng.normal(ratio, 1, (200000, LAYOUTS))).mean()), 3)
    # A pair whose mean gap is 0, with run SD 1 and a gap that varies over layouts by `spread`.
    wrong = {}
    for spread in (0.0, 0.25, 0.5, 1.0):
        gap = rng.normal(0, spread, (20000, LAYOUTS, 1))
        a = rng.normal(0, 1, (20000, LAYOUTS, RUNS))
        b = gap + rng.normal(0, 1, (20000, LAYOUTS, RUNS))
        difference = b.mean(axis=(1, 2)) - a.mean(axis=(1, 2))
        se = np.sqrt((a.var(axis=(1, 2)) + b.var(axis=(1, 2))) / (LAYOUTS * RUNS))
        wrong[f"{spread:g}"] = {
            "pooled": round(float((difference - 1.96 * se > 0).mean()), 3),
            "by_layout": round(float(by_layout(b.mean(axis=2) - a.mean(axis=2)).mean()), 3)}
    return {"passes_by_mean_gap_over_layout_sd": power, "passes_when_the_mean_gap_is_0": wrong}


def table(p: dict) -> str:
    m, leaks, o, t = p["matched"], p["leak"], p["order"], p["true_reward"]
    power, wrong = t["passes_by_mean_gap_over_layout_sd"], t["passes_when_the_mean_gap_is_0"]

    def pct(x: float) -> str:
        return f"{100 * x:.0f}%" if x >= 0.095 or x == 0 else f"{100 * x:.1f}%"

    def smallest(name: str, unit: str) -> str:
        return " | ".join(f"{o[name][str(h)]['smallest_refused_90'] or 'more than tried'}{unit}" for h in HORIZONS)

    lines = [
        "**A matched pair.** All tests pass together in "
        + ", ".join(f"{pct(m[str(h)]['all_pass'])} of draws at {h} episodes ({m[str(h)]['tests']} tests)"
                    for h in HORIZONS) + ". Runs shorter than 100 episodes don't get Reward Skewness.",
        "",
        "**One statistic with a real leak.** How often that one test still passes:",
        "",
        "| true AUROC | " + " | ".join(leaks) + " |",
        "|---|" + "---|" * len(leaks),
        "| passes | " + " | ".join(pct(v) for v in leaks.values()) + " |",
        "",
        "**An order leak on one side.** The smallest size tried that the three order statistics refuse in at "
        "least 90% of draws:",
        "",
        "| pattern | size is | 40 episodes | 60 episodes | 200 episodes |",
        "|---|---|---|---|---|",
        f"| drift | rise from the middle to the end, in episode SDs | {smallest('drift', '')} |",
        f"| smoothness | lag-1 autocorrelation | {smallest('smoothness', '')} |",
        f"| cycle | lag-4 autocorrelation | {smallest('cycle', '')} |",
        "",
        "**True reward by layout.** How often the check passes, by the mean gap over its spread across layouts "
        "(the size floor left out):",
        "",
        "| mean gap / SD over layouts | " + " | ".join(power) + " |",
        "|---|" + "---|" * len(power),
        "| passes | " + " | ".join(pct(v) for v in power.values()) + " |",
        "",
        "When the true mean gap is 0 but it varies by layout, v5's pooled check passes too often:",
        "",
        "| SD of the gap over layouts, in run SDs | " + " | ".join(wrong) + " |",
        "|---|" + "---|" * len(wrong),
        "| v5, pooled | " + " | ".join(pct(v["pooled"]) for v in wrong.values()) + " |",
        "| v6, by layout | " + " | ".join(pct(v["by_layout"]) for v in wrong.values()) + " |",
    ]
    return "\n".join(lines)


def plan_with(payload: dict) -> str:
    text = PLAN.read_text(encoding="utf-8")
    start, end = "<!-- power:start -->\n", "<!-- power:end -->"
    head, rest = text.split(start)
    return head + start + table(payload) + "\n" + end + rest.split(end)[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        payload = json.loads(OUT.read_text(encoding="utf-8"))
        ok = PLAN.read_text(encoding="utf-8") == plan_with(payload)
        print("the plan's table matches the file" if ok else "the plan's table does NOT match the file")
        return 0 if ok else 1
    payload = {"schema": "rhob.v6_design_power/1", "layouts": LAYOUTS, "runs_per_side": RUNS,
               "margin": MARGIN, "designs_per_rate": DESIGNS, "matched": matched(), "leak": leak(),
               "order": order(), "true_reward": true_reward()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8", newline="\n")
    PLAN.write_text(plan_with(payload), encoding="utf-8", newline="\n")
    print(table(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
