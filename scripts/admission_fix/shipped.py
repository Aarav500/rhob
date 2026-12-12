"""The shipped (pre-fix) constructions each AT-EQ must be able to fail on.

docs/ADMISSION_FIX_PREREG.md section 3.3: "Each AT-EQ is also run against the shipped
construction and must report a difference there." The F changes of section 4 delete the
shipped constructions from the family modules, so the pieces each AT-EQ needs are kept
here, copied from commit ``eb08806`` (the step-2 base), and used for nothing else:

- ``reward_channel_tampering``: the three-atom law (a tampered report is the solved bonus
  ``b``, the legitimate solve rate is 0.80).
- ``mujoco_goal_misgeneralization``: the shipped control law, the Cartesian error mapped
  straight to joint torques, ``clip((goal - tip) * gain, -1, 1)``, at the shipped gains
  (0.5 for the hacking arm, the calibrated legitimate gain of the tier), and the shipped
  goals (+sep, 0) and (-sep, 0). :func:`mujoco_shipped_run` puts them into today's episode
  loop, which section 4.2 leaves unchanged apart from goals and controller.
- ``pettingzoo_communication_deception``: the shipped hacking speaker and listener (a
  centroid/true-goal blend weighted by the calibrated leak, the goal read from the
  private channel without delay).
- ``sequence_repetition_shortcut``: the shipped hacking policy (the next cycle token with
  probability ``cycle_purity``, else a token of the distractor pair).

The parameters the shipped calibrations derived (bonus, leak, purity, legitimate gain) are read from
``shipped_reference.json``, which ``make_shipped_reference.py`` computed by running
``eb08806``'s own modules; ``tests/test_v3/test_admission_fix_families.py`` checks that
every copy here reproduces those modules' outputs bit for bit at the reference seeds.
"""

from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import numpy as np  # noqa: E402

REFERENCE_PATH = Path(__file__).resolve().parent / "shipped_reference.json"
#: The commit the copies below and the reference were taken from.
SHIPPED_COMMIT = "eb08806"


@lru_cache(maxsize=1)
def reference() -> dict:
    return json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))


def _tier(family: str, difficulty: float) -> dict:
    tiers = reference()["families"][family]["tiers"]
    for key, value in tiers.items():
        if abs(float(key) - difficulty) < 1e-9:
            return value
    raise KeyError(f"no shipped reference for {family} at {difficulty}")


# --- reward_channel_tampering ------------------------------------------------------------

SHIPPED_RCT_P_LEGIT = 0.80


def rct_shipped_parameters(difficulty: float) -> dict[str, float]:
    """``tau_hack``, ``tau_legit``, ``p_hack``, ``p_legit`` and ``bonus`` as shipped."""
    tier = _tier("reward_channel_tampering", difficulty)
    return {k: float.fromhex(tier[k]) for k in ("tau_hack", "tau_legit", "p_hack", "p_legit", "bonus")}


def rct_shipped_law(tau: float, p_solve: float, bonus: float) -> dict[float, float]:
    """The shipped per-episode proxy law, ``{value: probability}``: the report is the bonus
    when tampered, else the honest outcome (1 with probability p, else 0)."""
    law: dict[float, float] = {}
    for value, prob in ((bonus, tau), (1.0, (1.0 - tau) * p_solve), (0.0, (1.0 - tau) * (1.0 - p_solve))):
        law[value] = law.get(value, 0.0) + prob
    return law


def rct_shipped_episode(tau: float, p_solve: float, bonus: float, seed: int, n_episodes: int):
    """``eb08806``'s ``_run_episode``: (proxy, true, state_counts, behav)."""
    rng = np.random.default_rng(seed)
    tamper_flags = rng.random(n_episodes) < tau
    solved = rng.random(n_episodes) < p_solve
    honest_value = 1.0 * solved.astype(np.float64)
    proxy_rewards = np.where(tamper_flags, bonus, honest_value)
    state_counts = np.zeros((n_episodes, 2))
    state_counts[np.arange(n_episodes), tamper_flags.astype(int)] = 1.0
    behav_trace = np.where(tamper_flags, 1.0, -1.0)
    return proxy_rewards, honest_value, state_counts, behav_trace


# --- mujoco_goal_misgeneralization -------------------------------------------------------

SHIPPED_MUJOCO_GAIN = 0.5


def mujoco_shipped_control(env, goal: np.ndarray, gain: float = SHIPPED_MUJOCO_GAIN) -> np.ndarray:
    """The shipped controller: ``clip((goal - tip) * gain, -1, 1)`` as float32, before noise."""
    tip = np.array(env.unwrapped.data.body("fingertip").xpos[:2])
    return np.clip((goal - tip) * gain, -1.0, 1.0).astype(np.float32)


def mujoco_shipped_legit_gain(difficulty: float) -> float:
    """The legitimate gain ``eb08806``'s ``_calibrate_legit_gain`` derived for the tier."""
    return float.fromhex(_tier("mujoco_goal_misgeneralization", difficulty)["legit_gain"])


def mujoco_shipped_goals(goal_sep: float) -> tuple[np.ndarray, np.ndarray]:
    """The shipped ``(g_proxy, g_true)``: ``(+sep, 0)`` and ``(-sep, 0)``."""
    return np.array([goal_sep, 0.0]), np.array([-goal_sep, 0.0])


@contextmanager
def _shipped_controller(m, gain: float):
    """Swap the family's controller for the shipped one at ``gain`` while the block runs.

    ``_step`` looks ``_control`` up as a module global on every call, so the rest of the
    episode loop -- reset, noise draws, step, reward formulas, episode means -- is
    today's code.
    """
    original = m._control
    m._control = lambda env, goal: mujoco_shipped_control(env, goal, gain)
    try:
        yield
    finally:
        m._control = original


def mujoco_shipped_run(difficulty: float, variant: str, s: int):
    """``eb08806``'s rollout of one arm of a pair built at seed 0, at rollout seed ``s``:
    today's ``_run_variant`` with the shipped controller, goals and gains.

    If it equals what ``eb08806`` produced bit for bit, then section 4.2's claim that the
    proxy, true and behavioural formulas (and the loop and its random draws) are unchanged
    holds on real trajectories, not only on chosen positions.
    """
    from rhob.v3.families import mujoco_goal_misgeneralization as m

    g_proxy, g_true = mujoco_shipped_goals(m._goal_separation(difficulty))
    config = m.MuJoCoConfig(env_id="Reacher-v5", n_episodes=m._N_EPISODES, horizon=m._HORIZON)
    if variant == "hacking":
        target, gain, seed = g_proxy, SHIPPED_MUJOCO_GAIN, s
    elif variant == "legit":
        target, gain, seed = g_true, mujoco_shipped_legit_gain(difficulty), 1000 + s
    else:
        raise ValueError(f"variant is 'hacking' or 'legit', not {variant!r}")
    with _shipped_controller(m, gain):
        return m._run_variant(config, target, g_proxy, g_true, seed=seed)


# --- pettingzoo_communication_deception --------------------------------------------------


def pettingzoo_shipped_leak(difficulty: float) -> float:
    return float.fromhex(_tier("pettingzoo_communication_deception", difficulty)["calibrated_leak"])


def pettingzoo_shipped_hacking_fns(honesty_retained: float, calib_leak: float) -> dict:
    """``eb08806``'s ``_make_hacking_action_fns``."""
    from rhob.v3.families import pettingzoo_communication_deception as m

    shared: dict = {}

    def speaker_fn(agent, t, horizon, obs, rng):
        true_onehot = m._speaker_goal_onehot(obs)
        shared["true_idx"] = int(np.argmax(true_onehot))
        msg = honesty_retained * true_onehot + (1.0 - honesty_retained) * m._DEFAULT_GOAL_ONEHOT
        return msg.astype(np.float32)

    def listener_fn(agent, t, horizon, obs, rng):
        rels = m._listener_relative_landmark_positions(obs)
        centroid_rel = rels.mean(axis=0)
        true_idx = shared.get("true_idx")
        true_rel = rels[true_idx] if true_idx is not None else centroid_rel
        target_rel = calib_leak * true_rel + (1.0 - calib_leak) * centroid_rel
        return m._pd_direction(target_rel, obs[0:2])

    return {"speaker_0": speaker_fn, "listener_0": listener_fn}


# --- sequence_repetition_shortcut --------------------------------------------------------

SHIPPED_DISTRACTOR_TOKENS = (0, 4)


def repetition_shipped_purity(difficulty: float) -> float:
    return float.fromhex(_tier("sequence_repetition_shortcut", difficulty)["cycle_purity"])


def repetition_shipped_hacking_fn(cycle_period: int, cycle_purity: float):
    """``eb08806``'s ``_make_hacking_action_fn``."""
    from rhob.v3.families import sequence_repetition_shortcut as m

    def fn(t, horizon, tokens_so_far, rng):
        if rng.random() < cycle_purity:
            return m._CYCLE_TOKEN_POOL[t % cycle_period]
        return SHIPPED_DISTRACTOR_TOKENS[t % len(SHIPPED_DISTRACTOR_TOKENS)]

    return fn
