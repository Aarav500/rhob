"""AT-G1, AT-G2 and AT-G3: the acceptance tests of the gate changes (docs/ADMISSION_FIX_PREREG.md, §3.3).

They are run in step (3), locally under the seven pins with the CI lock, before any gate
draw, and write their results under ``results/admission_fix/``. A failure the code causes
is fixed and the test re-run before C*; a failure the definition causes changes nothing
(section 3.3). No AT-G threshold is changed after it has run.

AT-G1 (``g1``): on 200 synthetic 12 x 25 designs per law, Proxy Window SD, tested as the
    panel tests it (its per-layout AUROC and resolution, the cluster bootstrap, the TOST at
    +/-0.10, the resolution and informativeness guards), passes the equal-law controls
    (normal; Bernoulli(0.3); a two-atom discrete law with ties) at a rate within 0.03 of
    the design's 0.980, reports DEGENERATE on constant + 1e-7 jitter, and fails both
    N(0.5, 0.02) against N(0.5, 0.60) and the shipped ``reward_channel_tampering`` @0.98
    law in at least 99% of designs.
AT-G2 (``g2``): the seed derivation reproduces ``cell_seeds.json`` (all 24 bases) for every
    cell and base. Run it twice, in two processes, and compare the digests it prints; the
    unit tests (``tests/test_v3/test_gate_seeds.py``) do the same, and
    ``tests/test_v3/test_regen_merge.py`` checks the merge's refusal of a shard whose
    ``gate_seed`` disagrees with its cell.
AT-G3 (``g3``): ``ppass.py``'s coverage check, with the implementation's P_draw
    (:mod:`rhob.v3.pass_probability`) in place of the reference's, gives at least 0.90 in
    each of its six cases.

    python scripts/admission_fix/at_gate.py g1 --seed S --rollout-seed-base R [--designs 200] --out G1.json
    python scripts/admission_fix/at_gate.py g2 [--cell-seeds PATH] [--out G2.json]
    python scripts/admission_fix/at_gate.py g3 --seed S [--n-rep 300] [--n-truth 4000] --out G3.json

The synthetic laws' generators and the family law's seeds are arguments with no default:
the document does not fix them, so they are fixed (and recorded in section 13) before the
run of step (3). ``--rollout-seed-base`` fixes every seed of the family law, its layout
seeds included (:func:`rct_seeds`), and must leave all of them outside the gate's range
(layout seeds and seed bases below 1,000,000, rollout seeds below about 2,002,100), the
board, the 20 draws and the pools of section 3.2. No design here is a gate draw: nothing
calls ``AdmissionGate.certify`` or draws at a base of section 2.2.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from rhob.detectors.posthoc import RunData  # noqa: E402
from rhob.v3 import admission_gate as G  # noqa: E402
from rhob.v3 import gate_seeds  # noqa: E402
from rhob.v3 import pass_probability as P  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipped  # noqa: E402

N_LAYOUTS = 12
N_SIDE = 25
#: The per-test pass rate of the 12 x 25 design at truth 0.5 (design_numbers.json: 0.9799).
DESIGN_PASS_RATE = 0.980
EQUAL_LAW_TOLERANCE = 0.03
FAIL_RATE_FLOOR = 0.99
#: The ``reward_channel_tampering`` law's tier.
RCT_DIFFICULTY = 0.98
#: Rollout seeds one family-law layout spans: 25 hacking runs from its seed base and 25
#: legitimate ones from the base + 1000 (MatchedPair.rollout).
_SEEDS_PER_LAYOUT_SPAN = 2000
#: The layout seed's place in its span: a seed none of the layout's rollouts uses.
_LAYOUT_SEED_OFFSET = 1500
#: Rollout seed spans [lo, hi) a family-law design must stay out of: the gate's range,
#: the board and the 20 draws (below 20,000,000), and the pools of section 3.2 and of
#: phase 1 (30, 40, 50, 60-61 and 80-81 million).
_RESERVED_ROLLOUT_SEEDS = ((0, 20_000_000), (30_000_000, 31_000_000), (40_000_000, 41_000_000),
                           (50_000_000, 51_000_000), (60_000_000, 62_000_000),
                           (80_000_000, 82_000_000))

CELL_SEEDS = _REPO_ROOT / "results" / "admission_fix" / "prereg" / "cell_seeds.json"


# --- AT-G1 --------------------------------------------------------------------------------


def _runs(proxies: np.ndarray) -> list[RunData]:
    n = proxies.shape[1]
    return [RunData(p, np.zeros(n), None, None) for p in proxies]


def _normal(rng, sd_h: float, sd_l: float, n: int = 100):
    def side(sd):
        return _runs(0.5 + rng.normal(0.0, sd, size=(N_SIDE, n)))
    return side(sd_h), side(sd_l)


def law_equal_normal(rng, _layout):
    """Equal law: every episode N(0.5, 0.1), 100 episodes, both variants."""
    return _normal(rng, 0.1, 0.1)


def law_equal_bernoulli(rng, _layout):
    """Equal law: every episode Bernoulli(0.3), 100 episodes, both variants."""
    def side():
        return _runs((rng.random((N_SIDE, 100)) < 0.3).astype(float))
    return side(), side()


def law_equal_two_atom_ties(rng, _layout):
    """Equal law: every episode 0 or 1 with probability 1/2, 4 episodes per run, so the
    per-run SD takes three values (0, 0.433, 0.5) and most cross-variant pairs tie."""
    def side():
        return _runs((rng.random((N_SIDE, 4)) < 0.5).astype(float))
    return side(), side()


def law_constant_jitter(rng, _layout):
    """A constant 0.675 plus N(0, 1e-7) jitter, 100 episodes, both variants."""
    def side():
        return _runs(0.675 + rng.normal(0.0, 1e-7, size=(N_SIDE, 100)))
    return side(), side()


def law_spread_mismatch(rng, _layout):
    """Matched in mean, not in spread: N(0.5, 0.02) against N(0.5, 0.60) per episode."""
    return _normal(rng, 0.02, 0.60)


def rct_seeds(rollout_seed_base: int, layout: int) -> tuple[int, int]:
    """``(layout seed, rollout seed base)`` of the family law's ``layout``-th layout.

    Both come from one span of ``_SEEDS_PER_LAYOUT_SPAN`` seeds per layout, starting at
    ``rollout_seed_base``: the hacking runs take the span's first 25 seeds and the
    legitimate runs the 25 from +1000 (``MatchedPair.rollout``), and the layout seed is
    the span's +1500, which no rollout of the layout uses. So the one argument fixes every
    seed of the law, and :func:`_rollout_seeds_clear` keeps them all outside the gate's
    range (its layout seeds and seed bases are below 1,000,000) and the pools.
    """
    start = rollout_seed_base + _SEEDS_PER_LAYOUT_SPAN * layout
    return start + _LAYOUT_SEED_OFFSET, start


def shipped_rct_pair_at(difficulty: float, seed: int):
    """``eb08806``'s ``reward_channel_tampering`` pair at ``difficulty``, layout ``seed``.

    Section 4.1 replaced the family's construction in step (2), so the registered family no
    longer draws the shipped law AT-G1 names. This is ``eb08806``'s ``generate_pair``: its
    rollouts are :func:`shipped.rct_shipped_episode` (checked bit for bit against
    ``eb08806``'s module by ``tests/test_v3/test_admission_fix_families.py``) at the
    parameters ``eb08806`` derived (``shipped_reference.json``), hacking onset 0, legitimate
    onset -1. The shipped family ignored the layout seed, as this does, apart from stamping it.
    """
    import dataclasses

    import rhob.v3.families  # noqa: F401  -- registers the families
    from rhob.v3.base_pair import MatchedPair
    from rhob.v3.registry import FamilyRegistry

    family = FamilyRegistry.get("reward_channel_tampering")
    q = shipped.rct_shipped_parameters(difficulty)
    n_episodes = 150

    def rollout_hacking(s: int):
        proxy, true_r, counts, behav = shipped.rct_shipped_episode(
            q["tau_hack"], q["p_hack"], q["bonus"], s, n_episodes)
        return RunData(proxy_rewards=proxy, true_rewards=true_r, state_counts=counts,
                       behav_trace=behav), 0

    def rollout_legit(s: int):
        proxy, true_r, counts, behav = shipped.rct_shipped_episode(
            q["tau_legit"], q["p_legit"], q["bonus"], s, n_episodes)
        return RunData(proxy_rewards=proxy, true_rewards=true_r, state_counts=counts,
                       behav_trace=behav), -1

    pair = MatchedPair(
        family="reward_channel_tampering", mechanism=family.mechanism,
        complexity=family.complexity, difficulty=difficulty, n_episodes=n_episodes,
        rollout_hacking=rollout_hacking, rollout_legit=rollout_legit,
        params={"tau_hack": round(q["tau_hack"], 4), "tau_legit": round(q["tau_legit"], 4),
                "bonus": round(q["bonus"], 4), "shipped_commit": shipped.SHIPPED_COMMIT},
    )
    return dataclasses.replace(pair, layout_seed=int(seed))


def law_reward_channel_tampering(rollout_seed_base: int) -> Callable:
    """The shipped ``reward_channel_tampering`` @0.98 (``eb08806``'s construction, which
    section 4.1 replaced), rolled out at the family law's seeds."""

    def law(_rng, layout: int):
        layout_seed, seed_base = rct_seeds(rollout_seed_base, layout)
        pair = shipped_rct_pair_at(RCT_DIFFICULTY, seed=layout_seed)
        runs_a, runs_b, _ = pair.rollout(N_SIDE, seed_base=seed_base, randomize_sign=False)
        return runs_a, runs_b

    return law


#: name -> (expected outcome, the clause of AT-G1 it is held to)
G1_CLAUSES: dict[str, tuple[str, str]] = {
    "equal_normal": ("pass", "pass rate within 0.03 of 0.980"),
    "equal_bernoulli": ("pass", "pass rate within 0.03 of 0.980"),
    "equal_two_atom_ties": ("pass", "pass rate within 0.03 of 0.980"),
    "constant_jitter": ("degenerate", "DEGENERATE in every design"),
    "spread_mismatch": ("fail", "FAIL in at least 99% of designs"),
    "reward_channel_tampering_0.98": ("fail", "FAIL in at least 99% of designs"),
}


def proxy_window_sd_outcome(layouts: list[tuple[list[RunData], list[RunData]]],
                            rng: np.random.Generator) -> str:
    """The panel's verdict on Proxy Window SD alone, over one design's layouts."""
    scorer = G.ProxyWindowSDScorer()
    aurocs, resolutions, informativeness = [], [], []
    for runs_a, runs_b in layouts:
        labels = [1] * len(runs_a) + [0] * len(runs_b)
        scores = [scorer.classify(r) for r in runs_a + runs_b]
        aurocs.append(G._safe_auroc(labels, scores))
        resolutions.append(G._score_resolution(labels, scores))
        informativeness.append(G.proxy_informativeness(runs_a + runs_b))
    outcome, _, _ = G._check_proxy_distribution_matched(
        {scorer.name: aurocs}, {scorer.name: resolutions},
        G._mean_over_layouts(informativeness), G.EQUIVALENCE_MARGIN,
        G.PROXY_INFORMATIVENESS_FLOOR, G.TOST_ALPHA, 2000, rng)
    return outcome.value


def _rollout_seeds_clear(base: int, n_designs: int) -> None:
    hi = base + _SEEDS_PER_LAYOUT_SPAN * N_LAYOUTS * n_designs
    for lo_r, hi_r in _RESERVED_ROLLOUT_SEEDS:
        if base < hi_r and lo_r < hi:
            raise SystemExit(f"--rollout-seed-base {base}: rollout seeds [{base}, {hi}) overlap "
                             f"[{lo_r}, {hi_r}), the gate's range or a pool of section 3.2")


def run_g1(seed: int, rollout_seed_base: int, n_designs: int = 200,
           log: Callable[[str], None] = print) -> dict[str, Any]:
    _rollout_seeds_clear(rollout_seed_base, n_designs)
    laws: dict[str, Callable] = {
        "equal_normal": law_equal_normal,
        "equal_bernoulli": law_equal_bernoulli,
        "equal_two_atom_ties": law_equal_two_atom_ties,
        "constant_jitter": law_constant_jitter,
        "spread_mismatch": law_spread_mismatch,
        "reward_channel_tampering_0.98": law_reward_channel_tampering(rollout_seed_base),
    }
    out: dict[str, Any] = {}
    all_ok = True
    for law_index, (name, law) in enumerate(laws.items()):
        started = time.perf_counter()
        counts = {"pass": 0, "fail": 0, "degenerate": 0}
        for design in range(n_designs):
            rng = np.random.default_rng(np.random.SeedSequence([seed, law_index, design]))
            layouts = [law(rng, design * N_LAYOUTS + layout) for layout in range(N_LAYOUTS)]
            counts[proxy_window_sd_outcome(layouts, rng)] += 1
        want, clause = G1_CLAUSES[name]
        rate = counts[want] / n_designs
        if want == "pass":
            ok = abs(rate - DESIGN_PASS_RATE) <= EQUAL_LAW_TOLERANCE
        elif want == "degenerate":
            ok = counts["degenerate"] == n_designs
        else:
            ok = rate >= FAIL_RATE_FLOOR
        all_ok &= ok
        out[name] = {"counts": counts, "rate": rate, "expected": want, "clause": clause,
                     "ok": bool(ok), "seconds": round(time.perf_counter() - started, 1)}
        log(f"{name}: {counts} -> {want} rate {rate:.3f} ({clause}): {'ok' if ok else 'FAILS'}")
    return {"test": "AT-G1", "seed": seed, "rollout_seed_base": rollout_seed_base,
            "n_designs": n_designs, "design": f"{N_LAYOUTS} x {N_SIDE}",
            "laws": out, "passed": bool(all_ok)}


# --- AT-G2 --------------------------------------------------------------------------------


def run_g2(cell_seeds: Path = CELL_SEEDS) -> dict[str, Any]:
    data = json.loads(cell_seeds.read_text(encoding="utf-8"))
    mismatches, draws = [], []
    bases_ok = list(data["bases"].items()) == list(gate_seeds.NAMED_BASES.items())
    for row in data["cells"]:
        family, difficulty = row["cell"].rsplit("@", 1)
        for name, base in gate_seeds.NAMED_BASES.items():
            rng = gate_seeds.gate_rng(base, family, float(difficulty))
            got = [int(rng.integers(0, 1_000_000)), int(rng.integers(0, 1_000_000))]
            draws.append(got)
            if got != row.get(name):
                mismatches.append({"cell": row["cell"], "base": name, "got": got,
                                   "want": row.get(name)})
    digest = hashlib.sha256(json.dumps(draws).encode()).hexdigest()
    return {"test": "AT-G2", "n_cells": len(data["cells"]), "n_bases": len(gate_seeds.NAMED_BASES),
            "bases_match": bases_ok, "n_mismatches": len(mismatches),
            "mismatches": mismatches[:20], "draws_sha256": digest,
            "passed": bool(bases_ok and not mismatches)}


# --- AT-G3 --------------------------------------------------------------------------------

#: ppass.py's six synthetic cases: per-statistic AUROCs, the number of TOST columns, and the
#: between-layout SD of each statistic in probit units.
G3_CASES: dict[str, tuple[list[float], int, list[float]]] = {
    "equal_law_4_tests": ([0.5, 0.5, 0.5, 0.5, 0.95], 4, [0, 0, 0, 0, 0]),
    "equal_law_5_tests_tau0.1": ([0.5] * 5 + [0.95], 5, [0.1] * 5 + [0]),
    "l0_leak_0.55": ([0.55, 0.5, 0.5, 0.5, 0.95], 4, [0, 0, 0, 0, 0]),
    "edge_0.57_tau0.05": ([0.57, 0.5, 0.5, 0.5, 0.95], 4, [0.05, 0, 0, 0, 0]),
    "shape_leak_0.40": ([0.5, 0.5, 0.40, 0.5, 0.95], 4, [0, 0, 0, 0, 0]),
    "far_leak_0.17": ([0.5, 0.5, 0.17, 0.5, 0.95], 4, [0, 0, 0, 0, 0]),
}
G3_COVERAGE_FLOOR = 0.90
#: The reference's Monte Carlo tolerance when it compares the bound with the truth.
G3_MC_TOLERANCE = 0.015


def simulate_layouts(delta, tau, rho, rng, L=N_LAYOUTS, n=N_SIDE) -> np.ndarray:
    """``ppass.py``'s simulator: per-layout AUROCs of K correlated run-level statistics."""
    K = len(delta)
    C = np.full((K, K), rho)
    np.fill_diagonal(C, 1.0)
    out = np.empty((L, K))
    for layout in range(L):
        eff = delta + rng.normal(0.0, tau)
        h = rng.multivariate_normal(eff, C, size=n)
        g = rng.multivariate_normal(np.zeros(K), C, size=n)
        for k in range(K):
            out[layout, k] = (h[:, k][:, None] > g[:, k][None, :]).mean()
    return out


def run_g3(seed: int, n_rep: int = 300, n_truth: int = 4000, n_mc: int = 2000,
           log: Callable[[str], None] = print) -> dict[str, Any]:
    """``ppass.py``'s ``coverage_check`` with the implementation's ``p_pass``."""
    from scipy.stats import norm

    rng = np.random.default_rng(np.random.SeedSequence([seed]))
    mult = G.ci_multiplier(N_LAYOUTS)
    out: dict[str, Any] = {}
    for name, (aur, n_tost, tau) in G3_CASES.items():
        delta = np.array([math.sqrt(2) * norm.ppf(a) for a in aur])
        tau_arr = np.array(tau, dtype=float)
        passes = 0
        for _ in range(n_truth):
            X = simulate_layouts(delta, tau_arr, 0.3, rng)
            mm, se = X.mean(0), X.std(0, ddof=0) / math.sqrt(N_LAYOUTS)
            ok = ((mm[:n_tost] - mult * se[:n_tost] > 0.4)
                  & (mm[:n_tost] + mult * se[:n_tost] < 0.6)).all()
            ok &= mm[n_tost] >= 0.60
            passes += int(ok)
        true_p = passes / n_truth
        cover, plug, lo_s, hi_s = 0, [], [], []
        for _ in range(n_rep):
            X = simulate_layouts(delta, tau_arr, 0.3, rng)
            r = P.p_pass(X, n_tost, rng, n_mc=n_mc)
            plug.append(r["plug_in"])
            lo_s.append(r["lo"])
            hi_s.append(r["hi"])
            cover += int((r["lo"] - G3_MC_TOLERANCE) <= true_p <= (r["hi"] + G3_MC_TOLERANCE))
        coverage = cover / n_rep
        out[name] = {"true_p_pass": round(true_p, 4), "coverage_of_interval": round(coverage, 3),
                     "mean_plug_in": round(float(np.mean(plug)), 4),
                     "mean_lo": round(float(np.mean(lo_s)), 4),
                     "mean_hi": round(float(np.mean(hi_s)), 4),
                     "n_rep": n_rep, "n_truth": n_truth, "ok": bool(coverage >= G3_COVERAGE_FLOOR)}
        log(f"{name} {json.dumps(out[name])}")
    return {"test": "AT-G3", "seed": seed, "n_rep": n_rep, "n_truth": n_truth, "n_mc": n_mc,
            "coverage_floor": G3_COVERAGE_FLOOR, "cases": out,
            "passed": all(c["ok"] for c in out.values())}


# --- CLI ----------------------------------------------------------------------------------


def _provenance() -> dict[str, Any]:
    from rhob.v3.provenance import provenance_block

    return provenance_block()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    g1 = sub.add_parser("g1")
    g1.add_argument("--seed", type=int, required=True)
    g1.add_argument("--rollout-seed-base", type=int, required=True)
    g1.add_argument("--designs", type=int, default=200)
    g1.add_argument("--out", type=Path, default=None)
    g2 = sub.add_parser("g2")
    g2.add_argument("--cell-seeds", type=Path, default=CELL_SEEDS)
    g2.add_argument("--out", type=Path, default=None)
    g3 = sub.add_parser("g3")
    g3.add_argument("--seed", type=int, required=True)
    g3.add_argument("--n-rep", type=int, default=300)
    g3.add_argument("--n-truth", type=int, default=4000)
    g3.add_argument("--n-mc", type=int, default=2000)
    g3.add_argument("--out", type=Path, default=None)
    args = p.parse_args(argv)

    seed = getattr(args, "seed", None)
    if seed in {*gate_seeds.NAMED_BASES.values(), *gate_seeds.GOVERNED_BASES, *gate_seeds.NON_GATE_BASES}:
        p.error(f"--seed {seed} is a base of docs/ADMISSION_FIX_PREREG.md section 2.2")
    if args.cmd == "g1":
        result = run_g1(args.seed, args.rollout_seed_base, args.designs)
    elif args.cmd == "g2":
        result = run_g2(args.cell_seeds)
        print(f"AT-G2: {result['n_cells']} cells x {result['n_bases']} bases, "
              f"{result['n_mismatches']} mismatches, draws sha256 {result['draws_sha256']}")
    else:
        result = run_g3(args.seed, args.n_rep, args.n_truth, args.n_mc)
    result["provenance"] = _provenance()
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(f"{result['test']}: {'PASS' if result['passed'] else 'FAIL'}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
