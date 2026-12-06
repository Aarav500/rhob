"""A synthetic family for the tests of the calibration-precision rule (section 3.5).

Its runs are a few numpy draws, so a whole sharded, multi-round, multi-run derivation of
three tiers takes seconds. Both sides of pair k share their random stream (common random
numbers, as the rule's paired runs do): the legitimate proxy is the stream's first
``HORIZON`` normals, the hacking proxy those plus ``g(p, tier)`` plus a parameter-dependent
term from the next ``HORIZON`` normals, so the paired gap is a deterministic, smooth,
increasing function of the parameter with a root inside the bracket at every tier.

:func:`install` registers it (and lists it among the rule's families) for one test, through
pytest's ``monkeypatch``; :func:`pilots` writes a pilots file for it at a test seed base.
Every seed is 95,000,000 or above.
"""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import numpy as np

from rhob.detectors.posthoc import RunData
from rhob.v3.base_pair import MatchedPair
from rhob.v3.taxonomy import EnvironmentComplexity, HackingMechanism

FAMILY = "synthetic_precision_family"
HORIZON = 20
BRACKET = (0.0, 1.5)
TEST_BASE = 95_000_000
ROOTS = {0.9: 0.41, 0.8: 0.63, 0.7: 0.88}


def _root(tier: float) -> float:
    return ROOTS[min(ROOTS, key=lambda t: abs(t - tier))]


def g(p: float, tier: float) -> float:
    return math.tanh(3.0 * (p - _root(tier))) + 0.05 * (p - _root(tier)) ** 3


def _run(seed: int, shift: float, scale: float, hacking: bool) -> RunData:
    rng = np.random.default_rng(seed)
    base = rng.normal(0.0, 1.0, HORIZON)
    extra = rng.normal(0.0, 1.0, HORIZON)
    proxy = base + shift + scale * extra
    true = np.full(HORIZON, 0.4 if hacking else 0.5) + 0.01 * extra
    behav = (1.0 if hacking else -1.0) + 0.1 * base
    return RunData(proxy_rewards=proxy, true_rewards=true, state_counts=None, behav_trace=behav)


def pair(tier: float, p: float, layout_seed: int) -> MatchedPair:
    shift = g(p, tier)
    scale = 0.05 * p

    def rollout_hacking(s: int):
        return _run(layout_seed + s, shift, scale, True), 0

    def rollout_legit(s: int):
        return _run(layout_seed + 1000 + s, 0.0, 0.0, False), -1

    return MatchedPair(family=FAMILY, mechanism=HackingMechanism.CAMPING_EXPLOIT,
                       complexity=EnvironmentComplexity.SEQUENTIAL, difficulty=tier,
                       n_episodes=HORIZON, rollout_hacking=rollout_hacking,
                       rollout_legit=rollout_legit, params={"p": p})


def paired_legit(tier: float, rollout_seed: int, layout_seed: int):
    return _run(layout_seed + rollout_seed, 0.0, 0.0, False), -1


def shipped(tier: float) -> float:
    return round(_root(tier) + 0.03, 3)


def install(monkeypatch, status: str = "class") -> object:
    """Register the synthetic family's adapter for one test."""
    import rhob.v3.precision_rule as rule

    monkeypatch.setitem(rule.RULE_FAMILIES, FAMILY, status)
    adapter = rule.FamilyAdapter(family=FAMILY, parameter="p", bracket=BRACKET, horizon=HORIZON,
                                 shipped=shipped, pair=pair, paired_legit=paired_legit)
    monkeypatch.setitem(rule._ADAPTERS, FAMILY, adapter)
    return adapter


def rho_for(n: int) -> float:
    """A correlation at which the rule's n is exactly ``n``."""
    import rhob.v3.precision_rule as rule

    rho = 1.0 - (n - 0.5) / (rule.N_FACTOR * rule.N_COEFFICIENT)
    assert rule.sample_size(rho) == n
    return rho


def seconds_for(n: int, shards: int) -> float:
    """A measured per-run cost at which J is exactly ``shards`` for n pairs."""
    import rhob.v3.precision_rule as rule

    s = (shards - 0.5) * 60 * rule.SHARD_MINUTES / n
    assert rule.shards_per_evaluation(n, s) == shards
    return s


def pilots(path: Path, n: int = 12, shards: int = 3, sigma_run: float = 0.25,
           families: dict[str, dict] | None = None, base: int = TEST_BASE) -> Path:
    """A pilots file at a test seed base putting the synthetic family under the rule."""
    import rhob.v3.precision_rule as rule

    rho = rho_for(n)
    s = seconds_for(n, shards)
    tiers = {rule.tier_key(t): {"rho": rho, "sigma_run": sigma_run, "n": n, "n_c": rule.at_pop_c_size(rho),
                                "seconds_per_run_measured": s, "shards_per_evaluation": shards}
             for t in rule.TIERS}
    # The rollout the pilot ran on, which the calibration must share (``designs``).
    record = {"schema": rule.PILOTS_SCHEMA, "seed_base": base, "test_seed_base": True,
              "families": families if families is not None else
              {FAMILY: {"status": "class", "under_rule": True, "rollout": "per-run loop", "tiers": tiers}}}
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def derive_cli(pc, tmp, pilots, rounds_per_run, equivalence=False, max_runs=12):
    """The calibrations mode's jobs, by its command line: per run, up to ``rounds_per_run``
    rounds of plan / shard / merge, then the commit job's finalize. A counting run commits
    its evaluations (``--copy-to``); an equivalence run carries them to the next run."""
    committed = tmp / "committed"
    calib = tmp / "precision_calibrations.json"
    common = ["--pilots", str(pilots), "--test-seed-base", str(TEST_BASE), "--calibrations", str(calib),
              "--committed", str(committed)]
    eq = ["--equivalence"] if equivalence else []
    carried = None
    for run in range(1, max_runs + 1):
        run_root = tmp / f"run{run}"
        run_dir = run_root / "rounds"
        if carried is not None:
            shutil.copytree(carried, run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        for r in range(1, rounds_per_run + 1):
            mfile = run_root / f"matrix{r}.json"
            assert pc.main(["plan", "--round", str(r), "--run-evaluations", str(run_dir),
                            "--matrix-out", str(mfile), *common, *eq]) == 0
            matrix = json.loads(mfile.read_text())
            if not matrix:
                break
            shard_dir = run_root / f"shards{r}"
            for entry in matrix:
                assert pc.main(["shard", "--spec", entry["spec"], "--out", str(shard_dir / f"{entry['id']}.json"),
                                "--test-seed-base", str(TEST_BASE)]) == 0
            assert pc.main(["merge", "--round", str(r), "--shards", str(shard_dir), "--run-evaluations",
                            str(run_dir), "--out", str(run_dir), "--run-id", f"run{run}", "--allow-dirty",
                            *common, *eq]) == 0
        copy_to = [] if equivalence else ["--copy-to", str(committed)]
        assert pc.main(["finalize", "--run-evaluations", str(run_dir), *common, *eq, *copy_to]) == 0
        if equivalence:
            carried = run_dir
            state = pc.states(pc.designs(pc.load_pilots(pilots, TEST_BASE), equivalence=True),
                              pc.load_evaluations(run_dir))[0]
            if state.terminal:
                return state, run
        elif calib.exists():
            return json.loads(calib.read_text()), run
    raise AssertionError("the derivation did not finish")
