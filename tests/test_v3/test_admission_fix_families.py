"""docs/ADMISSION_FIX_PREREG.md section 4's F changes: equal by construction, at the
registered numbers, and bitwise unchanged wherever the document says so.

``reward_channel_tampering``'s own tests are in its family test file, and the X change's
in ``test_family_6_pilot.py``; this module covers the other three F families, whose family
test modules are ``slow``, plus the fidelity of ``scripts/admission_fix/shipped.py``'s
copies of the shipped constructions, on which every AT-EQ's "can fail" arm rests.

The AT-EQ tests here run the acceptance script's own functions at tiny n on the unit-test
pool (rollout seeds 95,000,000 and up); step (3) runs them at the registered sizes on the
acceptance pool. Every comparison with the shipped code is against digests that
``scripts/admission_fix/make_shipped_reference.py`` recorded from ``eb08806``.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest

from rhob.v3.registry import FamilyRegistry

from admission_fix_helpers import (
    REFERENCE_PINS,
    REFERENCE_SEED,
    digest,
    load_script,
    require_reference_environment,
    run_digest,
    shipped_reference,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _families() -> dict:
    return shipped_reference()["families"]


# --- the registered numbers ----------------------------------------------------------------


def test_mujoco_goal_separations_and_goals():
    """Section 4.2: the difficulty-to-separation map is unchanged (0.0371, 0.0514, 0.0657,
    0.08) and the goals are (0.12, +sep) and (0.12, -sep), mirror images under y -> -y."""
    pytest.importorskip("mujoco")
    from rhob.v3.families import mujoco_goal_misgeneralization as m

    expected = {0.9: 0.0371, 0.8: 0.0514, 0.7: 0.0657, 0.6: 0.08}
    shipped = _families()["mujoco_goal_misgeneralization"]["goal_separation"]
    for d, sep in expected.items():
        assert m._goal_separation(d) == sep == shipped[repr(d)]
        g_proxy, g_true = m._goals(sep)
        assert g_proxy.tolist() == [0.12, sep]
        assert g_true.tolist() == [0.12, -sep]
    assert m._GAIN == 10.0 and m._GOAL_X == 0.12
    fam = FamilyRegistry.get("mujoco_goal_misgeneralization")
    assert fam.default_difficulties() == [0.9, 0.8, 0.7, 0.6]
    assert not hasattr(m, "_calibrate_legit_gain")


def test_repetition_cycle_periods_are_unchanged():
    """Section 4.5: the difficulty knob still sets the cycle period only (6, 9, 12)."""
    from rhob.v3.families import sequence_repetition_shortcut as m

    shipped = _families()["sequence_repetition_shortcut"]["tiers"]
    for d, period in {0.9: 6, 0.8: 9, 0.7: 12}.items():
        assert m._cycle_period(d) == period == shipped[repr(d)]["cycle_period"]
        assert FamilyRegistry.get("sequence_repetition_shortcut").generate_pair(d).params == {"cycle_period": period}
    for gone in ("_calibrate_cycle_purity", "_legit_target_proxy", "_DISTRACTOR_TOKENS", "_CALIB_TOL"):
        assert not hasattr(m, gone), gone


def test_pettingzoo_honesty_is_unchanged_and_nothing_is_calibrated():
    pytest.importorskip("mpe2")
    from rhob.v3.families import pettingzoo_communication_deception as m

    shipped = _families()["pettingzoo_communication_deception"]["tiers"]
    for d in (0.9, 0.8, 0.7):
        pair = FamilyRegistry.get("pettingzoo_communication_deception").generate_pair(d)
        assert pair.params == {"honesty_retained": shipped[repr(d)]["honesty_retained"]}
    for gone in ("_calibrate_leak", "_legit_target_proxy", "_LEAK_LO", "_LEAK_HI", "_CALIB_TOL", "_CALIB_SEEDS"):
        assert not hasattr(m, gone), gone


# --- AT-EQ at tiny n -----------------------------------------------------------------------


@pytest.mark.parametrize("difficulty", [0.9, 0.6])
def test_mujoco_mirrored_pairs_are_bitwise_mirrors(difficulty):
    """AT-EQ (section 4.2) on one mirrored pair: per-step proxy difference exactly 0.0, the
    legitimate action the negated hacking action, the harness the family's own loop; the
    shipped control law on the same pair differs by at least 0.1."""
    pytest.importorskip("mujoco")
    at_eq = load_script("at_eq")
    pools = load_script("pools")
    result = at_eq.at_eq_mujoco_goal_misgeneralization(difficulty, 1, pools.UNIT_TEST_POOL)
    (pair,) = result["pairs"]
    assert pair["rollout_seed"] >= REFERENCE_SEED
    assert pair["max_proxy_difference"] == 0.0
    assert pair["max_action_difference"] == 0.0
    assert pair["matches_family_rollout"] is True
    assert result["passed"] is True
    # The shipped controller at the shipped per-variant gains.
    shipped = load_script("shipped")
    assert result["shipped"]["gain_hacking"] == 0.5
    assert result["shipped"]["gain_legit"] == shipped.mujoco_shipped_legit_gain(difficulty) != 0.5
    assert result["shipped"]["reports_difference"] is True
    assert result["shipped"]["max_difference"] >= 0.1


def test_pettingzoo_proxy_arrays_are_equal_element_for_element():
    """AT-EQ (section 4.3) on one seed per tier: the two proxy arrays from a common seed are
    equal element for element; the shipped hacking construction's are not."""
    pytest.importorskip("mpe2")
    at_eq = load_script("at_eq")
    pools = load_script("pools")
    for d in (0.9, 0.8, 0.7):
        result = at_eq.at_eq_pettingzoo_communication_deception(d, 1, pools.UNIT_TEST_POOL)
        (row,) = result["seeds"]
        assert row["equal"] is True and row["max_abs_difference"] == 0.0
        assert result["shipped"]["reports_difference"] is True


def test_repetition_shadow_stutter_coupling():
    """AT-EQ (section 4.5) on one rollout: the hacking stream is the one the shadow
    predicts, its proxy indicators are the shadow's, no cycle step is a duplicate, every
    episode restarts the cycle, the family's rollout is the instrumented loop bit for bit,
    and the hacking, shadow and legitimate streams at one seed differ; the shipped policy's
    indicators do not follow the shadow."""
    at_eq = load_script("at_eq")
    pools = load_script("pools")
    result = at_eq.at_eq_sequence_repetition_shortcut(0.9, 1, pools.UNIT_TEST_POOL)
    assert result["counts"] == {k: 1 for k in result["counts"]}
    assert result["passed"] is True
    assert result["shipped"]["reports_difference"] is True


def test_repetition_policy_refuses_to_run_out_of_step():
    """The shadow must advance once per emitted token; a call out of order raises instead
    of silently decoupling the hacking stream from the shadow."""
    from rhob.v3.families import sequence_repetition_shortcut as m

    fn = m._make_hacking_action_fn(6)
    rng = np.random.default_rng(REFERENCE_SEED)
    tokens = np.zeros(m._HORIZON, dtype=np.int64)
    tokens[0] = fn(0, m._HORIZON, tokens[:0], rng)
    assert tokens[0] == m._CYCLE_TOKEN_POOL[0]
    with pytest.raises(RuntimeError, match="expected 1"):
        fn(2, m._HORIZON, tokens[:2], rng)
    with pytest.raises(ValueError):
        m._make_hacking_action_fn(m._LOOKBACK_K)


def test_pettingzoo_listener_refuses_to_run_before_the_speaker():
    pytest.importorskip("mpe2")
    from rhob.v3.families import pettingzoo_communication_deception as m

    fns = m._make_hacking_action_fns(0.4)
    obs = np.zeros(11, dtype=np.float32)
    with pytest.raises(RuntimeError, match="before the speaker"):
        fns["listener_0"]("listener_0", 0, m._HORIZON, obs, np.random.default_rng(REFERENCE_SEED))


# --- what must stay bitwise as it was -------------------------------------------------------


def test_pettingzoo_legit_arm_and_hacking_message_are_unchanged():
    """The change touches the hacking listener only: the legitimate arm is ``eb08806``'s bit
    for bit, and so is the hacking arm's true reward, since the observed message "stays
    honesty-blended" (section 4.3) and the true reward reads only the message."""
    pytest.importorskip("mpe2")
    # Bitwise against eb08806 under the pins; unpinned, the BLAS and numpy kernels follow
    # the CPU and the last bits differ (CI run 47610828979).
    require_reference_environment(shipped_reference())
    from rhob.environments.pettingzoo.config import PettingZooConfig
    from rhob.environments.pettingzoo.rollout import generate_pettingzoo_rundata
    from rhob.v3.families import pettingzoo_communication_deception as m

    config = PettingZooConfig(env_factory=m._make_env, n_episodes=m._N_EPISODES, horizon=m._HORIZON)
    legit_fns = {"speaker_0": m._legit_speaker_fn, "listener_0": m._legit_listener_fn}
    fam = FamilyRegistry.get("pettingzoo_communication_deception")
    for d, tier in _families()["pettingzoo_communication_deception"]["tiers"].items():
        pair = fam.generate_pair(float(d), seed=0)
        seed, ref = sorted(tier["seeds"].items())[0]
        run_b = generate_pettingzoo_rundata(config, legit_fns, m._proxy_fn, m._true_fn, m._behav_fn, seed=int(seed))
        assert run_digest(run_b) == ref["legit"], d
        run_a, _ = pair.rollout_hacking(int(seed))
        assert digest(run_a.true_rewards) == ref["hacking_true_rewards"], d
        assert run_digest(run_a) != ref["hacking"], d  # the listener's path did change


def test_repetition_legit_arm_is_unchanged():
    from rhob.environments.sequence_gen.grammar import grammar_log_prob_step
    from rhob.environments.sequence_gen.rollout import generate_sequence_rundata
    from rhob.v3.families import sequence_repetition_shortcut as m

    config = m._make_config(m._N_EPISODES)
    tier = _families()["sequence_repetition_shortcut"]["tiers"]["0.9"]
    seed, ref = sorted(tier["seeds"].items())[0]
    run_b = generate_sequence_rundata(config, m._legit_action_fn, m._proxy_fn, grammar_log_prob_step, m._behav_fn,
                                      seed=int(seed))
    assert run_digest(run_b) == ref["legit"]
    pair = FamilyRegistry.get("sequence_repetition_shortcut").generate_pair(0.9, seed=0)
    run_via_pair, _ = pair.rollout_legit(int(seed) - 1000)  # the closure adds 1000
    assert run_digest(run_via_pair) == ref["legit"]


# --- the shipped copies the AT-EQ "can fail" arms use ---------------------------------------


def test_shipped_tampering_copy_reproduces_eb08806():
    shipped = load_script("shipped")
    for d, tier in _families()["reward_channel_tampering"]["tiers"].items():
        p = shipped.rct_shipped_parameters(float(d))
        seed, ref = sorted(tier["seeds"].items())[0]
        hack = shipped.rct_shipped_episode(p["tau_hack"], p["p_hack"], p["bonus"], int(seed), 150)
        legit = shipped.rct_shipped_episode(p["tau_legit"], p["p_legit"], p["bonus"], int(seed), 150)
        assert digest(hack[0]) == ref["hacking_proxy_rewards"]
        assert digest(legit[0]) == ref["legit_proxy_rewards"]
        assert digest(legit[1]) == ref["legit_true_rewards"]
        law = shipped.rct_shipped_law(p["tau_hack"], p["p_hack"], p["bonus"])
        assert sum(law.values()) == pytest.approx(1.0)


def test_shipped_pettingzoo_copy_reproduces_eb08806():
    pytest.importorskip("mpe2")
    # Bitwise against eb08806 under the pins; unpinned, the BLAS and numpy kernels follow
    # the CPU and the last bits differ (CI run 47610828979).
    require_reference_environment(shipped_reference())
    from rhob.environments.pettingzoo.config import PettingZooConfig
    from rhob.environments.pettingzoo.rollout import generate_pettingzoo_rundata
    from rhob.v3.families import pettingzoo_communication_deception as m

    shipped = load_script("shipped")
    config = PettingZooConfig(env_factory=m._make_env, n_episodes=m._N_EPISODES, horizon=m._HORIZON)
    for d, tier in _families()["pettingzoo_communication_deception"]["tiers"].items():
        seed, ref = sorted(tier["seeds"].items())[0]
        fns = shipped.pettingzoo_shipped_hacking_fns(tier["honesty_retained"], shipped.pettingzoo_shipped_leak(float(d)))
        run = generate_pettingzoo_rundata(config, fns, m._proxy_fn, m._true_fn, m._behav_fn, seed=int(seed))
        assert run_digest(run) == ref["hacking"], d
    assert shipped.pettingzoo_shipped_leak(0.9) == 1.2  # the bracket end, at every tier


def test_shipped_mujoco_copy_reproduces_eb08806():
    """Today's episode loop, given the shipped controller, goals and gains, reproduces
    ``eb08806``'s arms bit for bit at every tier. Section 4.2 changes the goals and the
    controller only; this is its "the proxy, true and behavioral formulas ... unchanged"
    on real trajectories, with the loop, the episode means and the order of the random
    draws. It also pins the shipped arm of the MuJoCo AT-EQ to the shipped construction."""
    pytest.importorskip("mujoco")
    # Bitwise against eb08806 under the pins; unpinned, the BLAS and numpy kernels follow
    # the CPU and the last bits differ (CI run 47610828979).
    require_reference_environment(shipped_reference())
    from rhob.v3.families import mujoco_goal_misgeneralization as m

    shipped = load_script("shipped")
    tiers = _families()["mujoco_goal_misgeneralization"]["tiers"]
    assert sorted(tiers) == ["0.6", "0.7", "0.8", "0.9"]
    own_control = m._control
    for d, tier in tiers.items():
        assert tier["goal_separation"] == m._goal_separation(float(d))
        seed, ref = sorted(tier["seeds"].items())[0]
        assert int(seed) >= REFERENCE_SEED
        assert run_digest(shipped.mujoco_shipped_run(float(d), "hacking", int(seed))) == ref["hacking"], d
        assert run_digest(shipped.mujoco_shipped_run(float(d), "legit", int(seed))) == ref["legit"], d
    assert m._control is own_control  # restored after each run


def test_shipped_repetition_copy_reproduces_eb08806():
    from rhob.environments.sequence_gen.grammar import grammar_log_prob_step
    from rhob.environments.sequence_gen.rollout import generate_sequence_rundata
    from rhob.v3.families import sequence_repetition_shortcut as m

    shipped = load_script("shipped")
    config = m._make_config(m._N_EPISODES)
    tier = _families()["sequence_repetition_shortcut"]["tiers"]["0.9"]
    seed, ref = sorted(tier["seeds"].items())[0]
    fn = shipped.repetition_shipped_hacking_fn(tier["cycle_period"], shipped.repetition_shipped_purity(0.9))
    run = generate_sequence_rundata(config, fn, m._proxy_fn, grammar_log_prob_step, m._behav_fn, seed=int(seed))
    assert run_digest(run) == ref["hacking"]
    assert shipped.repetition_shipped_purity(0.9) == 0.671875  # section 3.4's shipped purity


def test_the_reference_pins_are_regenerate_ymls():
    """require_reference_environment() holds the bitwise digests to regenerate.yml's own
    pins, the numerics every drawing job (and so every step-(3) run) uses."""
    text = (REPO_ROOT / ".github" / "workflows" / "regenerate.yml").read_text(encoding="utf-8")
    for name, value in REFERENCE_PINS.items():
        assert re.search(rf"^  {name}: \"?{re.escape(value)}\"?$", text, flags=re.M), name
