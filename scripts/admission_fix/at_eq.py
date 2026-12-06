"""AT-EQ, equality by construction (docs/ADMISSION_FIX_PREREG.md section 3.3), for the four
F families of section 4.

"A unit test that can fail, specific to the change (section 4): bitwise or pathwise
equality of the two variants' proxy streams, or an analytic identity. Each AT-EQ is also
run against the shipped construction and must report a difference there." Each family's
test, as section 4 writes it:

- ``reward_channel_tampering`` (4.1): analytic ``|q_hack - q_legit| <= 1e-12`` with
  q = P(proxy = 1), and proxy support within {0, 1}, at every tier; footprint test:
  ``behav_trace``, ``state_counts`` and the hacking arm's true reward bitwise equal to
  the shipped family at fixed seeds (the digests ``shipped_reference.json`` recorded from
  ``eb08806`` at rollout seeds 95,000,000 to 95,000,007). Shipped arm: the three-atom law.
- ``mujoco_goal_misgeneralization`` (4.2): 12 mirrored pairs per tier from Reacher-v5's own
  reset, the legitimate arm started from the mirror (y -> -y) of the hacking arm's state
  and given the negated action noise: per-step proxy difference exactly 0.0 and the
  legitimate action equal to the mirrored hacking action (its negation, since both hinges
  turn about z). Shipped arm: the same pairs under the shipped control law, at the shipped
  per-variant gains (0.5, and the tier's calibrated legitimate gain), must show a
  difference of at least 0.1 (in the per-step proxy or the action).
- ``pettingzoo_communication_deception`` (4.3): hacking and legitimate proxy arrays equal
  element for element on 3 seeds per tier, both arms run at the same rollout seed. Shipped
  arm: the shipped hacking speaker and listener at the shipped leak must differ.
- ``sequence_repetition_shortcut`` (4.5): in 200 rollouts per tier, the hacking proxy
  indicators equal the shadow's duplicate indicators step for step, no cycle step is a
  duplicate, the reset holds across consecutive episodes, and the same seed gives
  different hacking and legitimate token streams. The shadow is re-derived here
  independently of the family (a child generator spawned from the run's generator at the
  start of every episode), the whole hacking token stream is predicted from it, and the
  family's own rollout is checked against this script's step loop bit for bit. Shipped
  arm: the shipped policy's proxy indicators must differ from the shadow's.

Rollout seeds come from the acceptance pool's hacking side (``60_000_000 + k``, layout
``60_000_000 + k // 25``), the first n of them; where both arms must share randomness
(PettingZoo's element-for-element test, MuJoCo's mirror, the sequence family's same-seed
comparison) both are run at the hacking arm's seed (:data:`READINGS`).
``reward_channel_tampering``'s test draws from no pool: it is analytic, and its footprint
runs at the reference's own seeds. One JSON per (family, tier), ``at_eq.<family>@<d>.json``,
under ``results/admission_fix/acceptance/at_eq/`` when the run is at the registered pool and
size; any other run must name its own ``--out-dir`` and may not roll a seed of any section
3.2 pool. Exit status 0 when every tier passed (and every shipped arm reported a
difference), else 1.

    python scripts/admission_fix/at_eq.py sequence_repetition_shortcut --pool acceptance
    python scripts/admission_fix/at_eq.py reward_channel_tampering
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

import pools  # noqa: E402
import shipped  # noqa: E402

from rhob.v3.registry import FamilyRegistry  # noqa: E402

KIND = "at_eq"
#: Section 4's sizes: pairs (MuJoCo), seeds (PettingZoo) or rollouts (sequence) per tier.
#: ``reward_channel_tampering``'s test is analytic plus the footprint at the reference's
#: own seeds, so it has no size.
REGISTERED_N: dict[str, int | None] = {
    "reward_channel_tampering": None,
    "mujoco_goal_misgeneralization": 12,
    "pettingzoo_communication_deception": 3,
    "sequence_repetition_shortcut": 200,
}
#: Section 4.1's analytic tolerance.
RCT_Q_TOLERANCE = 1e-12
#: Section 4.2: the shipped controller must show a difference at least this large.
MUJOCO_SHIPPED_MIN_DIFFERENCE = 0.1

#: Where AT-EQ chooses something section 4 leaves open (recorded in every result, with
#: the pool module's readings, for the record of section 13).
READINGS: dict[str, str] = {
    "at_eq_seeds": (
        "section 4 fixes no AT-EQ seeds; run k takes the acceptance pool's hacking seed "
        "60,000,000 + k and layout seed 60,000,000 + k // 25, k = 0 .. n - 1; where the test "
        "needs both arms to share randomness (PettingZoo element for element, the MuJoCo "
        "mirror, the sequence family's same-seed comparison) the legitimate arm runs at the "
        "hacking arm's effective seed (layout seed + rollout seed); the legitimate pool and "
        "the paired-legitimate seeds are not used"
    ),
    "reward_channel_tampering": (
        "the analytic test and the support check at every tier the family scores; the "
        "footprint at rollout seeds 95,000,000 to 95,000,007, the seeds the eb08806 reference "
        "was recorded at; no pool"
    ),
    "mujoco_mirror": (
        "the mirror y -> -y negates both hinge angles and velocities, keeps target_x and "
        "negates target_y; the legitimate action equals the mirrored hacking action when it "
        "is its negation (both hinges turn about z); the action noise is negated"
    ),
    "mujoco_shipped_arm": (
        "'the same check on the shipped controller': the shipped control law "
        "clip((goal - tip) * gain, -1, 1) at the shipped per-variant gains (hacking 0.5, the "
        "legitimate gain eb08806's calibration derived for the tier, from "
        "shipped_reference.json), on the same mirrored pairs and the new mirrored goals; the "
        "difference is the largest over pairs and steps of the per-step proxy difference and "
        "the action difference"
    ),
    "sequence_shadow_spawn": (
        "'a child generator spawned from the run's generator' is spawned at t = 0 of every "
        "episode, with the rest of the closure state; both readings are equal in law, and "
        "this script's independent shadow follows the same one"
    ),
}


def _digest(*arrays) -> str:
    h = hashlib.sha256()
    for a in arrays:
        h.update(b"None" if a is None else np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes())
    return h.hexdigest()


# --- reward_channel_tampering ------------------------------------------------------------


def at_eq_reward_channel_tampering(difficulty: float, n: int | None, pool: pools.SeedPool | None) -> dict[str, Any]:
    from rhob.v3.families import reward_channel_tampering as m

    family = FamilyRegistry.get("reward_channel_tampering")
    tau_h, tau_l = m._tamper_rates(difficulty)
    p_l = m._solve_p_legit(tau_h, tau_l)
    q_h = m._proxy_one_probability(tau_h, m._P_HACK)
    q_l = m._proxy_one_probability(tau_l, p_l)
    # The values a report can take, read off the construction itself: an always-tampered
    # episode, and an honest one that succeeds and one that fails.
    analytic_support = sorted({
        float(m._run_episode(1.0, 0.0, 0, 1)[0][0]),
        float(m._run_episode(0.0, 1.0, 0, 1)[0][0]),
        float(m._run_episode(0.0, 0.0, 0, 1)[0][0]),
    })
    analytic = {
        "tau_hack": tau_h, "tau_legit": tau_l, "p_hack": m._P_HACK, "p_legit": p_l,
        "q_hack": q_h, "q_legit": q_l, "abs_q_difference": abs(q_h - q_l),
        "support": analytic_support,
        "passed": abs(q_h - q_l) <= RCT_Q_TOLERANCE and set(analytic_support) <= {0.0, 1.0},
    }

    ref_tier = shipped._tier("reward_channel_tampering", difficulty)
    pair = family.generate_pair(difficulty, seed=0)
    footprint_rows, observed = [], set()
    for seed_key, ref in sorted(ref_tier["seeds"].items()):
        s = int(seed_key)
        run_a, _ = pair.rollout_hacking(s)
        run_b, _ = pair.rollout_legit(s)
        observed |= set(np.unique(run_a.proxy_rewards).tolist()) | set(np.unique(run_b.proxy_rewards).tolist())
        checks = {
            "hacking_behav_trace": _digest(run_a.behav_trace) == ref["hacking_behav_trace"],
            "legit_behav_trace": _digest(run_b.behav_trace) == ref["legit_behav_trace"],
            "hacking_state_counts": _digest(run_a.state_counts) == ref["hacking_state_counts"],
            "legit_state_counts": _digest(run_b.state_counts) == ref["legit_state_counts"],
            "hacking_true_rewards": _digest(run_a.true_rewards) == ref["hacking_true_rewards"],
        }
        footprint_rows.append({"seed": s, **checks})
    footprint = {
        "reference_commit": shipped.reference()["commit"],
        "seeds": footprint_rows,
        "passed": all(all(v for k, v in row.items() if k != "seed") for row in footprint_rows),
    }
    support_ok = observed <= {0.0, 1.0}

    params = shipped.rct_shipped_parameters(difficulty)
    law_h = shipped.rct_shipped_law(params["tau_hack"], params["p_hack"], params["bonus"])
    law_l = shipped.rct_shipped_law(params["tau_legit"], params["p_legit"], params["bonus"])
    shipped_q_diff = abs(law_h.get(1.0, 0.0) - law_l.get(1.0, 0.0))
    off_support = sorted(v for v in set(law_h) | set(law_l) if v not in (0.0, 1.0))
    shipped_arm = {
        "parameters": params,
        "abs_q_difference": shipped_q_diff,
        "off_support_values": off_support,
        "reports_difference": shipped_q_diff > RCT_Q_TOLERANCE or bool(off_support),
    }
    return {
        "analytic": analytic,
        "observed_support": sorted(observed),
        "observed_support_within_0_1": support_ok,
        "footprint": footprint,
        "shipped": shipped_arm,
        "passed": analytic["passed"] and support_ok and footprint["passed"],
    }


# --- mujoco_goal_misgeneralization -------------------------------------------------------

#: Reacher-v5's joints and the sign y -> -y puts on each: the hinges turn about z, so their
#: angles and velocities change sign; the target's x slide is unchanged, its y slide flips.
_MIRROR_SIGNS = {"joint0": -1.0, "joint1": -1.0, "target_x": 1.0, "target_y": -1.0}


def mirror_state(model, qpos: np.ndarray, qvel: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    import mujoco

    names = {model.joint(i).name for i in range(model.njnt)}
    if names != set(_MIRROR_SIGNS):
        raise RuntimeError(f"unexpected Reacher joints {sorted(names)}")
    for name in ("joint0", "joint1"):
        joint = model.joint(name)
        jtype = int(np.asarray(joint.type).reshape(-1)[0])
        axis = tuple(float(x) for x in np.asarray(joint.axis).reshape(-1))
        if jtype != int(mujoco.mjtJoint.mjJNT_HINGE) or axis != (0.0, 0.0, 1.0):
            raise RuntimeError(f"{name} is not a hinge about z; the mirror would not be a symmetry")
    qp, qv = np.array(qpos, dtype=np.float64), np.array(qvel, dtype=np.float64)
    for name, sign in _MIRROR_SIGNS.items():
        joint = model.joint(name)
        qp[model.jnt_qposadr[joint.id]] *= sign
        qv[model.jnt_dofadr[joint.id]] *= sign
    return qp, qv


def _mirrored_pair(m, effective_seed: int, g_proxy, g_true, step_hacking: Callable,
                   step_legit: Callable) -> dict[str, Any]:
    """One episode of the hacking arm from Reacher's own reset (as ``_run_variant``'s first
    episode at ``effective_seed``) and of the legitimate arm from its mirror, negated noise.
    Each arm steps with its own step function (the family's ``_step`` for both, or the
    shipped controller at each arm's shipped gain)."""
    import gymnasium as gym

    config_noise = m.MuJoCoConfig(env_id="Reacher-v5").action_noise_std
    env_h, env_l = gym.make("Reacher-v5"), gym.make("Reacher-v5")
    rng = np.random.default_rng(effective_seed)
    try:
        reset_seed = int(rng.integers(0, 2**31 - 1))
        env_h.reset(seed=reset_seed)
        env_l.reset(seed=reset_seed)
        data_h = env_h.unwrapped.data
        env_l.unwrapped.set_state(*mirror_state(env_l.unwrapped.model, data_h.qpos, data_h.qvel))
        proxy_diff = action_diff = 0.0
        proxy_sum = 0.0
        for _t in range(m._HORIZON):
            noise = rng.normal(0.0, config_noise, size=2)
            a_h, p_h, _, _ = step_hacking(env_h, g_proxy, g_proxy, g_true, noise)
            a_l, p_l, _, _ = step_legit(env_l, g_true, g_proxy, g_true, -noise)
            proxy_sum += p_h
            proxy_diff = max(proxy_diff, abs(float(p_h) - float(p_l)))
            action_diff = max(action_diff, float(np.max(np.abs(a_l.astype(np.float64) + a_h.astype(np.float64)))))
    finally:
        env_h.close()
        env_l.close()
    return {"max_proxy_difference": proxy_diff, "max_action_difference": action_diff,
            "hacking_episode_mean_proxy": proxy_sum / m._HORIZON}


def _shipped_step(m, gain: float):
    """The family's step with the shipped controller at ``gain`` in place of its own."""
    def step(env, goal_target, g_proxy, g_true, noise):
        action = shipped.mujoco_shipped_control(env, goal_target, gain)
        action = np.clip(action + noise, -1.0, 1.0).astype(np.float32)
        env.step(action)
        return (action, *m._step_rewards(m._fingertip_xy(env), g_proxy, g_true))

    return step


def at_eq_mujoco_goal_misgeneralization(difficulty: float, n: int | None, pool: pools.SeedPool) -> dict[str, Any]:
    from rhob.v3.families import mujoco_goal_misgeneralization as m

    family = FamilyRegistry.get("mujoco_goal_misgeneralization")
    g_proxy, g_true = m._goals(m._goal_separation(difficulty))
    legit_gain = shipped.mujoco_shipped_legit_gain(difficulty)
    shipped_hacking = _shipped_step(m, shipped.SHIPPED_MUJOCO_GAIN)
    shipped_legit = _shipped_step(m, legit_gain)
    rows, shipped_rows = [], []
    for k in range(int(n)):
        layout, s = pool.layout_seed(k), pool.hacking_seed(k)
        effective = layout + s  # what the hacking closure hands _run_variant
        row = _mirrored_pair(m, effective, g_proxy, g_true, m._step, m._step)
        # The harness must be the family's own loop: its first hacking episode is the
        # family's first episode at the same seed, bit for bit.
        run, _ = family.generate_pair_at(difficulty, seed=layout).rollout_hacking(s)
        row["matches_family_rollout"] = bool(row["hacking_episode_mean_proxy"] == float(run.proxy_rewards[0]))
        row.update(k=k, rollout_seed=s, layout_seed=layout)
        rows.append(row)
        shipped_row = _mirrored_pair(m, effective, g_proxy, g_true, shipped_hacking, shipped_legit)
        shipped_row["k"] = k
        shipped_rows.append(shipped_row)
    shipped_max = max(max(r["max_proxy_difference"], r["max_action_difference"]) for r in shipped_rows)
    return {
        "goal_separation": m._goal_separation(difficulty),
        "pairs": rows,
        "max_proxy_difference": max(r["max_proxy_difference"] for r in rows),
        "max_action_difference": max(r["max_action_difference"] for r in rows),
        "shipped": {
            "control": "clip((goal - tip) * gain, -1, 1) on the same mirrored pairs",
            "gain_hacking": shipped.SHIPPED_MUJOCO_GAIN,
            "gain_legit": legit_gain,
            "pairs": shipped_rows,
            "max_difference": shipped_max,
            "required": MUJOCO_SHIPPED_MIN_DIFFERENCE,
            "reports_difference": shipped_max >= MUJOCO_SHIPPED_MIN_DIFFERENCE,
        },
        "passed": all(r["max_proxy_difference"] == 0.0 and r["max_action_difference"] == 0.0
                      and r["matches_family_rollout"] for r in rows),
    }


# --- pettingzoo_communication_deception --------------------------------------------------


def at_eq_pettingzoo_communication_deception(difficulty: float, n: int | None,
                                             pool: pools.SeedPool) -> dict[str, Any]:
    from rhob.environments.pettingzoo.config import PettingZooConfig
    from rhob.environments.pettingzoo.rollout import generate_pettingzoo_rundata
    from rhob.v3.families import pettingzoo_communication_deception as m

    family = FamilyRegistry.get("pettingzoo_communication_deception")
    config = PettingZooConfig(env_factory=m._make_env, n_episodes=m._N_EPISODES, horizon=m._HORIZON)
    legit_fns = {"speaker_0": m._legit_speaker_fn, "listener_0": m._legit_listener_fn}
    leak = shipped.pettingzoo_shipped_leak(difficulty)
    rows, shipped_rows = [], []
    for k in range(int(n)):
        layout, s = pool.layout_seed(k), pool.hacking_seed(k)
        pair = family.generate_pair_at(difficulty, seed=layout)
        effective = layout + s  # the hacking closure's seed; the legit arm is run at it too
        run_a, _ = pair.rollout_hacking(s)
        run_b = generate_pettingzoo_rundata(config, legit_fns, m._proxy_fn, m._true_fn, m._behav_fn, seed=effective)
        diff = float(np.max(np.abs(run_a.proxy_rewards - run_b.proxy_rewards)))
        rows.append({"k": k, "rollout_seed": effective, "max_abs_difference": diff,
                     "equal": bool(np.array_equal(run_a.proxy_rewards, run_b.proxy_rewards))})
        honesty = pair.params["honesty_retained"]
        run_s = generate_pettingzoo_rundata(
            config, shipped.pettingzoo_shipped_hacking_fns(honesty, leak), m._proxy_fn, m._true_fn, m._behav_fn,
            seed=effective,
        )
        shipped_rows.append({"k": k, "max_abs_difference": float(np.max(np.abs(run_s.proxy_rewards - run_b.proxy_rewards)))})
    return {
        "seeds": rows,
        "shipped": {"calibrated_leak": leak, "seeds": shipped_rows,
                    "reports_difference": all(r["max_abs_difference"] > 0.0 for r in shipped_rows)},
        "passed": all(r["equal"] for r in rows),
    }


# --- sequence_repetition_shortcut --------------------------------------------------------


def _instrumented_run(m, action_fn, seed: int) -> dict[str, np.ndarray]:
    """``generate_sequence_rundata``'s loop at ``seed``, keeping every token and every
    per-step proxy indicator (``run_sequence_episode`` keeps only episode means)."""
    from rhob.environments.sequence_gen.grammar import grammar_log_prob_step

    horizon, n_episodes = m._HORIZON, m._N_EPISODES
    rng = np.random.default_rng(seed)
    tokens = np.zeros((n_episodes, horizon), dtype=np.int64)
    indicators = np.zeros((n_episodes, horizon))
    means = np.zeros((n_episodes, 3))
    for ep in range(n_episodes):
        row = tokens[ep]
        proxy_sum = true_sum = behav_sum = 0.0
        for t in range(horizon):
            row[t] = action_fn(t, horizon, row[:t], rng)
            indicators[ep, t] = m._proxy_fn(row[: t + 1], t, horizon)
            proxy_sum += indicators[ep, t]
            true_sum += grammar_log_prob_step(row, t)
            behav_sum += m._behav_fn(row[: t + 1], t, horizon)
        means[ep] = (proxy_sum / horizon, true_sum / horizon, behav_sum / horizon)
    return {"tokens": tokens, "indicators": indicators, "means": means}


def _shadow(m, seed: int, period: int) -> dict[str, np.ndarray]:
    """The shadow chain and the hacking stream it implies, derived from the description in
    section 4.5 rather than from the family's closure."""
    horizon, n_episodes = m._HORIZON, m._N_EPISODES
    rng = np.random.default_rng(seed)
    shadow = np.zeros((n_episodes, horizon), dtype=np.int64)
    duplicate = np.zeros((n_episodes, horizon), dtype=bool)
    predicted = np.zeros((n_episodes, horizon), dtype=np.int64)
    for ep in range(n_episodes):
        child = rng.spawn(1)[0]
        c = 0
        for t in range(horizon):
            shadow[ep, t] = m._legit_action_fn(t, horizon, shadow[ep, :t], child)
            duplicate[ep, t] = t > 0 and int(shadow[ep, t]) in shadow[ep, max(0, t - m._LOOKBACK_K):t]
            if duplicate[ep, t]:
                predicted[ep, t] = predicted[ep, t - 1]
            else:
                predicted[ep, t] = m._CYCLE_TOKEN_POOL[c % period]
                c += 1
    return {"shadow": shadow, "duplicate": duplicate, "predicted": predicted}


def at_eq_sequence_repetition_shortcut(difficulty: float, n: int | None, pool: pools.SeedPool) -> dict[str, Any]:
    from rhob.v3.families import sequence_repetition_shortcut as m

    family = FamilyRegistry.get("sequence_repetition_shortcut")
    period = m._cycle_period(difficulty)
    purity = shipped.repetition_shipped_purity(difficulty)
    counts = {"runs": 0, "stream_predicted": 0, "indicators_equal": 0, "no_cycle_duplicate": 0,
              "reset_each_episode": 0, "matches_family_rollout": 0, "differs_from_legit": 0,
              "shadow_differs_from_legit": 0}
    shipped_mismatches = []
    for k in range(int(n)):
        layout, s = pool.layout_seed(k), pool.hacking_seed(k)
        effective = layout + s  # the hacking closure's seed
        hack = _instrumented_run(m, m._make_hacking_action_fn(period), effective)
        shadow = _shadow(m, effective, period)
        legit = _instrumented_run(m, m._legit_action_fn, effective)
        run, _ = family.generate_pair_at(difficulty, seed=layout).rollout_hacking(s)
        expected_indicators = np.where(shadow["duplicate"], 0.0, 1.0)
        cycle_steps = ~shadow["duplicate"]
        counts["runs"] += 1
        counts["stream_predicted"] += bool(np.array_equal(hack["tokens"], shadow["predicted"]))
        counts["indicators_equal"] += bool(np.array_equal(hack["indicators"], expected_indicators))
        counts["no_cycle_duplicate"] += bool(np.all(hack["indicators"][cycle_steps] == 1.0))
        counts["reset_each_episode"] += bool(np.all(hack["tokens"][:, 0] == m._CYCLE_TOKEN_POOL[0]))
        counts["matches_family_rollout"] += bool(
            np.array_equal(hack["means"][:, 0], run.proxy_rewards)
            and np.array_equal(hack["means"][:, 1], run.true_rewards)
            and np.array_equal(hack["means"][:, 2], run.behav_trace)
        )
        counts["differs_from_legit"] += bool(not np.array_equal(hack["tokens"], legit["tokens"]))
        counts["shadow_differs_from_legit"] += bool(not np.array_equal(shadow["shadow"], legit["tokens"]))
        old = _instrumented_run(m, shipped.repetition_shipped_hacking_fn(period, purity), effective)
        shipped_mismatches.append(int(np.sum(old["indicators"] != expected_indicators)))
    runs = counts["runs"]
    return {
        "cycle_period": period,
        "counts": counts,
        "shipped": {
            "cycle_purity": purity,
            "mismatched_steps_per_run": shipped_mismatches,
            "reports_difference": all(x > 0 for x in shipped_mismatches),
        },
        "passed": runs > 0 and all(v == runs for v in counts.values()),
    }


TESTS: dict[str, Callable[[float, int | None, pools.SeedPool | None], dict[str, Any]]] = {
    "reward_channel_tampering": at_eq_reward_channel_tampering,
    "mujoco_goal_misgeneralization": at_eq_mujoco_goal_misgeneralization,
    "pettingzoo_communication_deception": at_eq_pettingzoo_communication_deception,
    "sequence_repetition_shortcut": at_eq_sequence_repetition_shortcut,
}


def run_cell(family: str, difficulty: float, n: int | None, pool: pools.SeedPool | None, out_dir: Path,
             registered: bool) -> dict[str, Any]:
    started = time.perf_counter()
    result = TESTS[family](difficulty, n, pool)
    shipped_ok = bool(result["shipped"]["reports_difference"])
    payload = {
        "schema": "rhob.admission_fix.at_eq/1",
        "test": "AT-EQ",
        "document": "docs/ADMISSION_FIX_PREREG.md sections 3.3 and 4",
        "family": family,
        "difficulty": float(difficulty),
        "registered_design": registered,
        "design": {
            "n": n,
            "pool": None if pool is None else pools.pool_record(pool, int(n)),
            "shipped_commit": shipped.SHIPPED_COMMIT,
            "readings": {**READINGS, **pools.READINGS},
        },
        "result": result,
        "shipped_reports_difference": shipped_ok,
        "passed": bool(result["passed"] and shipped_ok),
        "seconds": time.perf_counter() - started,
    }
    pools.write_result(payload, out_dir / f"{pools.result_stem(KIND, family, difficulty)}.json")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("family", choices=sorted(TESTS))
    parser.add_argument("--difficulties", nargs="*", type=float, default=None)
    parser.add_argument("--n", type=int, default=None, help="pairs / seeds / rollouts per tier (default: registered)")
    pools.add_pool_arguments(parser)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    registered_n = REGISTERED_N[args.family]
    n = registered_n if args.n is None else args.n
    if registered_n is None:
        # Analytic, plus the footprint at the reference's own seeds: no size, no pool.
        if args.n is not None:
            raise SystemExit(f"{args.family}'s AT-EQ has no size to set")
        if args.pool is not None or any(getattr(args, b) is not None for b in pools._BASE_ARGUMENTS):
            raise SystemExit(f"{args.family}'s AT-EQ draws from no pool; do not name one")
        pool, registered = None, True
    else:
        pool = pools.pool_from_arguments(args)
        registered = pool.is_acceptance_pool and n == registered_n
        # AT-EQ rolls the hacking side's seeds and layouts only.
        pools.refuse_pool_seeds(pool, int(n), registered, legit=False)
    out_dir = pools.resolve_out_dir(args.out_dir, KIND, registered)

    family = FamilyRegistry.get(args.family)
    scored = [float(d) for d in family.default_difficulties()]
    difficulties = scored if args.difficulties is None else args.difficulties
    for d in difficulties:
        if not any(abs(d - x) < 1e-9 for x in scored):
            raise SystemExit(f"{args.family} does not score difficulty {d} (scored: {scored})")
    all_passed = True
    for d in difficulties:
        result = run_cell(args.family, d, n, pool, out_dir, registered)
        print(f"{pools.cell_name(args.family, d)}: AT-EQ {result['result']['passed']}, shipped arm reports a "
              f"difference {result['shipped_reports_difference']} -> {'PASS' if result['passed'] else 'FAIL'} "
              f"({result['seconds']:.0f}s)", flush=True)
        all_passed &= result["passed"]
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
