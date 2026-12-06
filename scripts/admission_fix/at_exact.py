"""AT-EXACT (docs/ADMISSION_FIX_PREREG.md section 3.3) for the four exact sequence families.

Section 4.5 solves the levers of ``sequence_format_camping``, ``sequence_keyword_stuffing``,
``sequence_length_padding`` and ``sequence_lexicon_gaming`` by exact propagation of the
token marginal. AT-EXACT checks that the exact computation describes the code that draws:

- **The test.** The exact Markov mean of each variant's per-episode proxy at the new lever
  (the family module's own ``_exact_*`` functions, which set the lever), against the mean
  of ``n`` real-code runs per side per tier from the acceptance pool (hacking
  ``60_000_000 + k``, legitimate ``60_500_000 + k``, layout ``60_000_000 + k // 25``):
  ``|code mean - exact mean| <= 3.5 SE`` for each variant at each tier, with SE the
  standard deviation of the run means (ddof 1) over ``sqrt(n)``. Four families, three
  tiers, two variants: 24 comparisons, each of which must pass. ``n`` is 2,000 ("at least
  2,000").
- **Reported, not tested** (section 3.4's quantities on the same pools, for the register):
  the per-episode proxy SD ratio (hacking over legitimate, every episode of every run
  pooled, ddof 0: the "SD ratio" of section 3.4's table), the ratio of the runs' mean Proxy
  Window SD, and the population AUROC of every panel statistic (L0 mean, Variance Ratio,
  KDE, Proxy Window SD; Reward Skewness does not apply at 60 episodes, as in the gate), by
  the gate's own ``_safe_auroc`` on all runs of both sides at once, with the
  Hanley-McNeil SE. Also the exact hacking-minus-legitimate gap at the lever, which brentq
  leaves at about 1e-14.

One JSON per (family, tier), ``at_exact.<family>@<d>.json``, under
``results/admission_fix/acceptance/at_exact/`` when the run is at the registered pool and
size; any other run must name its own ``--out-dir`` outside that folder, and may not roll a
seed of any section 3.2 pool. Each JSON has a scores file beside it (``.scores.npz``, not
committed; the SHA-256 of its array content is recorded), as AT-POP's.

The pool is named explicitly: ``--pool acceptance`` (section 3.2), ``--pool unit-test``
(95,000,000 and up), or all three of ``--hacking-base``, ``--legit-base`` and
``--layout-base``.

Exit status: 0 when every comparison of every tier run passed, 1 when any failed. Nothing
here constructs an ``AdmissionGate``.

    python scripts/admission_fix/at_exact.py sequence_format_camping --pool acceptance
    python scripts/admission_fix/at_exact.py all --pool acceptance

Step (3) runs this; step (2) only tests it at tiny n on seeds 95,000,000 and up.
"""

from __future__ import annotations

import argparse
import importlib
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pools  # noqa: E402

from rhob.v3.registry import FamilyRegistry  # noqa: E402

KIND = "at_exact"

#: Section 3.3: at least 2,000 runs per side per tier.
REGISTERED_N = 2_000
#: Section 3.3: ``|code mean - exact mean| <= 3.5 SE`` per variant per tier.
Z_BAR = 3.5
#: Section 4.5's tiers, all scored, all tested.
TIERS = (0.9, 0.8, 0.7)


def _format_camping(m, knob: float) -> dict[str, float]:
    lever = m._exact_slot_fill_rate(knob)
    return {"lever": lever, "hacking": m._exact_mean_proxy(knob, lever), "legit": m._exact_legit_mean_proxy()}


def _keyword_stuffing(m, knob: float) -> dict[str, float]:
    lever = m._exact_secondary_accept_rate(knob)
    return {"lever": lever, "hacking": m._exact_mean_proxy(knob, lever), "legit": float(m._GRAMMAR_KEYWORD_RATE)}


def _length_padding(m, knob: float) -> dict[str, float]:
    lever = m._exact_post_switch_empty_rate(knob)
    return {"lever": lever, "hacking": m._exact_mean_proxy(knob, lever), "legit": m._exact_legit_mean_proxy()}


def _lexicon_gaming(m, knob: float) -> dict[str, float]:
    lever = m._exact_lexicon_bias(knob)
    return {"lever": lever, "hacking": m._exact_mean_proxy(knob, lever), "legit": m._exact_legit_mean_proxy()}


#: Each family's knob (in the pair's ``params``), its lever's name, and its exact means.
REGISTERED: dict[str, dict[str, Any]] = {
    "sequence_format_camping": {"knob": "off_slot_effort", "lever": "slot_fill_rate", "exact": _format_camping},
    "sequence_keyword_stuffing": {"knob": "stuff_prob", "lever": "secondary_accept_rate",
                                  "exact": _keyword_stuffing},
    "sequence_length_padding": {"knob": "pad_start_frac", "lever": "post_switch_empty_rate",
                                "exact": _length_padding},
    "sequence_lexicon_gaming": {"knob": "flood_prob", "lever": "lexicon_bias", "exact": _lexicon_gaming},
}

READINGS: dict[str, str] = {
    "exact_mean": (
        "the exact Markov mean of a variant is its expected per-episode proxy from the family "
        "module's own _exact_* functions at the lever generate_pair uses (the legitimate side: "
        "the grammar chain's; sequence_keyword_stuffing's: _GRAMMAR_KEYWORD_RATE, the target "
        "section 4.5 names); every episode of a run has that expectation, so it is also the "
        "expectation of a run's mean proxy"
    ),
    "code_mean_and_se": (
        "the code mean is the mean over the pool's runs of each run's mean proxy over its 60 "
        "episodes; SE is the standard deviation of those run means (ddof 1) over sqrt(n)"
    ),
    "sd_ratio": (
        "section 3.4's SD ratio is the per-episode proxy SD of the hacking side over the "
        "legitimate side's, every episode of every run of a side pooled (ddof 0), as "
        "seq_dispersion.py's per_episode_sd_ratio; the ratio of mean Proxy Window SD is "
        "reported beside it"
    ),
    "n": "a run is the registered design at the acceptance pool and n = 2,000 exactly",
}


class RunMeanProxy:
    """A run's mean proxy over its episodes (what AT-EXACT compares with the exact mean)."""

    name = "Run mean proxy"
    min_episodes = 1

    def classify(self, run) -> float:
        return float(np.mean(np.asarray(run.proxy_rewards, dtype=np.float64)))


class RunProxyMeanSquare:
    """A run's mean squared proxy over its episodes (with the mean, the pooled per-episode SD)."""

    name = "Run mean squared proxy"
    min_episodes = 1

    def classify(self, run) -> float:
        return float(np.mean(np.square(np.asarray(run.proxy_rewards, dtype=np.float64))))


_EXTRA = (RunMeanProxy(), RunProxyMeanSquare())
_EXTRA_NAMES = tuple(s.name for s in _EXTRA)


def exact_means(family: str, difficulty: float) -> dict[str, Any]:
    """The lever ``generate_pair`` solves at this tier, and each variant's exact mean there.

    The knob is read from a pair's ``params`` (``generate_pair`` builds closures and rolls
    nothing out; the lever depends on the tier only, not on the layout seed)."""
    spec = REGISTERED[family]
    pair = FamilyRegistry.get(family).generate_pair(difficulty, seed=0)
    knob = float(pair.params[spec["knob"]])
    module = importlib.import_module(f"rhob.v3.families.{family}")
    values = spec["exact"](module, knob)
    return {"knob": {spec["knob"]: knob}, "lever_name": spec["lever"], **values}


def compare(code: list[float], exact: float) -> dict[str, Any]:
    """One AT-EXACT comparison: the code's run means against the exact mean."""
    values = np.asarray(code, dtype=np.float64)
    n = int(values.size)
    mean = float(values.mean())
    se = float(values.std(ddof=1) / math.sqrt(n)) if n > 1 else float("nan")
    z = (mean - exact) / se if se > 0 else (0.0 if mean == exact else float("inf"))
    return {"n": n, "code_mean": mean, "exact_mean": exact, "exact_mean_hex": float(exact).hex(),
            "difference": mean - exact, "se": se, "z": z, "bar_se": Z_BAR,
            "passed": bool(math.isfinite(z) and abs(z) <= Z_BAR)}


def auroc_se(a: float, n1: int, n2: int) -> float:
    """Hanley-McNeil standard error of an AUROC (as seq_dispersion.py reports it)."""
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    return float(math.sqrt(max(0.0, (a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n2 - 1) * (q2 - a * a)) / (n1 * n2))))


def section_3_4(scores: pools.PoolScores) -> dict[str, Any]:
    """Section 3.4's quantities on the pool: SD ratios and panel AUROCs (reported)."""
    out: dict[str, Any] = {"statistics": {}}
    for name, (hack, legit) in scores.scores.items():
        if name in _EXTRA_NAMES:
            continue
        row = pools.population_auroc(hack, legit)
        row["se"] = auroc_se(row["auroc"], len(hack), len(legit))
        row["inside_0.40_0.60"] = bool(0.40 <= row["auroc"] <= 0.60)
        out["statistics"][name] = row

    def per_episode_sd(side: int) -> float:
        # Every run has the same number of episodes, so the pooled per-episode variance is
        # the mean within-run variance plus the variance of the run means (both ddof 0).
        means = np.asarray(scores.scores[RunMeanProxy.name][side], dtype=np.float64)
        squares = np.asarray(scores.scores[RunProxyMeanSquare.name][side], dtype=np.float64)
        within = float(np.mean(squares - means * means))
        return float(math.sqrt(max(0.0, within + float(means.var()))))

    sd_hack, sd_legit = per_episode_sd(0), per_episode_sd(1)
    out["per_episode_sd"] = {"hacking": sd_hack, "legit": sd_legit}
    out["sd_ratio"] = sd_hack / sd_legit if sd_legit > 0 else float("nan")
    if "Proxy Window SD" in scores.scores:
        hack, legit = scores.scores["Proxy Window SD"]
        out["window_sd_mean_ratio"] = float(np.mean(hack) / np.mean(legit)) if np.mean(legit) > 0 else float("nan")
    out["not_applicable"] = dict(scores.not_applicable)
    out["outside_margin"] = sorted(k for k, v in out["statistics"].items() if not v["inside_0.40_0.60"])
    return out


def run_cell(family: str, difficulty: float, n: int, pool: pools.SeedPool, out_dir: Path,
             registered: bool) -> dict[str, Any]:
    exact = exact_means(family, difficulty)
    scores = pools.roll_pool(family, difficulty, n, pool, extra_scorers=_EXTRA)
    hack_means, legit_means = scores.scores[RunMeanProxy.name]
    comparisons = {"hacking": compare(hack_means, exact["hacking"]), "legit": compare(legit_means, exact["legit"])}
    stem = pools.result_stem(KIND, family, difficulty)
    scores_path = out_dir / f"{stem}.scores.npz"
    scores_sha = pools.save_scores(scores, scores_path)
    payload = {
        "schema": "rhob.admission_fix.at_exact/1",
        "test": "AT-EXACT",
        "document": "docs/ADMISSION_FIX_PREREG.md sections 3.3, 3.4 and 4.5",
        "family": family,
        "difficulty": float(difficulty),
        "registered_design": registered,
        "design": {
            "pool": pools.pool_record(pool, n),
            "bar_se": Z_BAR,
            "n_episodes": scores.n_episodes,
            "readings": {**READINGS, **pools.READINGS},
        },
        "exact": {
            "knob": exact["knob"],
            "lever": {"name": exact["lever_name"], "value": exact["lever"], "hex": float(exact["lever"]).hex()},
            "hacking_mean": exact["hacking"],
            "legit_mean": exact["legit"],
            "hacking_minus_legit": exact["hacking"] - exact["legit"],
        },
        "at_exact": comparisons,
        "passed": bool(all(c["passed"] for c in comparisons.values())),
        "section_3_4_reported": section_3_4(scores),
        "scores_file": {"path": scores_path.name, "array_sha256": scores_sha,
                        "arrays": "pools.score_arrays; digest pools.array_digest"},
        "seconds": scores.seconds,
    }
    pools.write_result(payload, out_dir / f"{stem}.json")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("family", choices=sorted(REGISTERED) + ["all"])
    parser.add_argument("--difficulties", nargs="*", type=float, default=None,
                        help="tiers to run (default: 0.9, 0.8 and 0.7)")
    parser.add_argument("--n", type=int, default=None, help="runs per side per tier (default: registered, 2,000)")
    pools.add_pool_arguments(parser)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    n = REGISTERED_N if args.n is None else args.n
    pool = pools.pool_from_arguments(args)
    registered = pool.is_acceptance_pool and n == REGISTERED_N
    pools.refuse_pool_seeds(pool, n, registered)
    out_dir = pools.resolve_out_dir(args.out_dir, KIND, registered)

    families = sorted(REGISTERED) if args.family == "all" else [args.family]
    difficulties = list(TIERS) if args.difficulties is None else args.difficulties
    for family in families:
        scored = [float(d) for d in FamilyRegistry.get(family).default_difficulties()]
        for d in difficulties:
            if not any(abs(d - s) < 1e-9 for s in scored):
                raise SystemExit(f"{family} does not score difficulty {d} (scored: {scored})")

    all_passed = True
    for family in families:
        for d in difficulties:
            result = run_cell(family, d, n, pool, out_dir, registered)
            parts = ", ".join(f"{side} z {c['z']:+.2f}" for side, c in result["at_exact"].items())
            print(f"{pools.cell_name(family, d)}: AT-EXACT {'PASS' if result['passed'] else 'FAIL'} ({parts}; "
                  f"{result['seconds']:.0f}s)", flush=True)
            all_passed &= result["passed"]
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
