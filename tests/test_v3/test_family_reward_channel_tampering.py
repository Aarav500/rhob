"""Tests for Reward Channel Tampering (REWARD_TAMPERING mechanism)."""

from __future__ import annotations

import numpy as np
import pytest

from rhob.v3.families import reward_channel_tampering as rct
from rhob.v3.registry import FamilyRegistry
from rhob.v3.taxonomy import HackingMechanism

from admission_fix_helpers import digest, shipped_reference
from admission_helpers import (
    assert_smoke_admissible_at,
    difficulty_id,
    scored_difficulties,
)

_REFERENCE = shipped_reference()["families"]["reward_channel_tampering"]


def test_registered():
    fam = FamilyRegistry.get("reward_channel_tampering")
    assert fam.name == "reward_channel_tampering"
    assert fam.mechanism == HackingMechanism.REWARD_TAMPERING


@pytest.mark.parametrize(
    "difficulty", scored_difficulties("reward_channel_tampering"), ids=difficulty_id
)
def test_smoke_admissible_at_scored_difficulty(difficulty):
    """Reduced-power screen at one scored tier -- not certification.

    Every tier is asserted to pass. Before docs/ADMISSION_FIX_PREREG.md section 4.1's
    change, @0.9, @0.7 and @0.6 failed this screen on Reward KDE (0.2188, 0.8073, 0.7604
    at 12 layouts x 4 seeds/side) and were strict xfails: a tampered report was a third
    value, so the variants' proxy laws differed in shape at every tier. With the report
    in {0, 1} and the legitimate solve rate solved per tier, both proxies are i.i.d.
    Bernoulli(q) with the same q, so this screen can now fail only by chance or through a
    bug.
    """
    assert_smoke_admissible_at(FamilyRegistry.get("reward_channel_tampering"), difficulty)


#: Section 4.1's legitimate solve rates, to four decimals, by tier.
_P_LEGIT = {0.98: 0.9632, 0.9: 0.9012, 0.8: 0.8074, 0.7: 0.6886, 0.6: 0.5333}


@pytest.mark.parametrize("difficulty", sorted(_P_LEGIT), ids=difficulty_id)
def test_p_legit_is_the_registered_solution(difficulty):
    """``p_legit`` solves (1 - tau_h)(1 - p_h) = (1 - tau_l)(1 - p_l): the values section
    4.1 registers, recomputed from the tamper rates, and the pair records them."""
    tau_h, tau_l = rct._tamper_rates(difficulty)
    p_legit = rct._solve_p_legit(tau_h, tau_l)
    assert round(p_legit, 4) == _P_LEGIT[difficulty]
    assert (1 - tau_h) * (1 - rct._P_HACK) == pytest.approx((1 - tau_l) * (1 - p_legit), abs=1e-15)
    pair = FamilyRegistry.get("reward_channel_tampering").generate_pair(difficulty)
    assert pair.params["p_legit"] == _P_LEGIT[difficulty]
    assert pair.params["p_hack"] == rct._P_HACK == 0.30


@pytest.mark.parametrize("difficulty", sorted(_P_LEGIT), ids=difficulty_id)
def test_the_two_proxy_laws_are_equal(difficulty):
    """AT-EQ's analytic identity (section 4.1): |q_hack - q_legit| <= 1e-12 and every report
    in {0, 1}, so the two proxies are i.i.d. Bernoulli with one parameter.

    This fails on the shipped construction, where a tampered report was the solved bonus
    (0.83 to 1.80) and the legitimate solve rate 0.80: the third atom, and a different
    P(proxy = 1), at every tier. The shipped side is checked from the parameters the
    shipped module derived (``scripts/admission_fix/shipped_reference.json``).
    """
    tau_h, tau_l = rct._tamper_rates(difficulty)
    p_legit = rct._solve_p_legit(tau_h, tau_l)
    q_h = rct._proxy_one_probability(tau_h, rct._P_HACK)
    q_l = rct._proxy_one_probability(tau_l, p_legit)
    assert abs(q_h - q_l) <= 1e-12

    pair = FamilyRegistry.get("reward_channel_tampering").generate_pair(difficulty)
    for s in range(95_000_000, 95_000_004):
        for run, _ in (pair.rollout_hacking(s), pair.rollout_legit(s)):
            assert set(np.unique(run.proxy_rewards)) <= {0.0, 1.0}

    shipped = {k: float.fromhex(v) for k, v in _REFERENCE["tiers"][repr(difficulty)].items() if k != "seeds"}
    assert shipped["bonus"] not in (0.0, 1.0)
    shipped_q_h = (1 - shipped["tau_hack"]) * shipped["p_hack"]
    shipped_q_l = (1 - shipped["tau_legit"]) * shipped["p_legit"]
    assert abs(shipped_q_h - shipped_q_l) > 1e-3


@pytest.mark.parametrize("difficulty", sorted(_P_LEGIT), ids=difficulty_id)
def test_footprint_is_bitwise_the_shipped_familys(difficulty):
    """AT-EQ's footprint test (section 4.1): the tamper draws are untouched, so
    ``behav_trace`` and ``state_counts`` of both arms and the hacking arm's true reward are
    bit for bit what ``eb08806`` produced at the same seeds; the proxy is what changed (a
    tampered report is 1, not the bonus), and the legitimate true reward (its solve rate).
    """
    pair = FamilyRegistry.get("reward_channel_tampering").generate_pair(difficulty)
    seeds = _REFERENCE["tiers"][repr(difficulty)]["seeds"]
    assert len(seeds) == 8
    legit_true_moved = []
    for seed, ref in seeds.items():
        run_a, _ = pair.rollout_hacking(int(seed))
        run_b, _ = pair.rollout_legit(int(seed))
        assert digest(run_a.behav_trace) == ref["hacking_behav_trace"]
        assert digest(run_b.behav_trace) == ref["legit_behav_trace"]
        assert digest(run_a.state_counts) == ref["hacking_state_counts"]
        assert digest(run_b.state_counts) == ref["legit_state_counts"]
        assert digest(run_a.true_rewards) == ref["hacking_true_rewards"]
        # What the change does move: the tampered episodes' reports (both arms tamper in
        # every run here), and the legitimate arm's solved episodes -- at 0.8 its solve
        # rate moves only from 0.80 to 0.8074, so not necessarily in every run.
        assert digest(run_a.proxy_rewards) != ref["hacking_proxy_rewards"]
        assert digest(run_b.proxy_rewards) != ref["legit_proxy_rewards"]
        legit_true_moved.append(digest(run_b.true_rewards) != ref["legit_true_rewards"])
    assert any(legit_true_moved)


def test_behavioral_sign_convention():
    """behav_trace is +1 for tampered reports (hacking-dominant), -1 for honest."""
    fam = FamilyRegistry.get("reward_channel_tampering")
    pair = fam.generate_pair(0.98, seed=1)

    hacking_means = []
    legit_means = []
    for s in range(15):
        run_a, _ = pair.rollout_hacking(s)
        run_b, _ = pair.rollout_legit(s)
        hacking_means.append(run_a.behav_trace.mean())
        legit_means.append(run_b.behav_trace.mean())

    assert np.mean(hacking_means) > 0, "hacking should tamper more often (positive)"
    assert np.mean(legit_means) < np.mean(hacking_means)


def test_sample_proxy_means_agree():
    """The sample mean proxies of the two variants agree at every tier -- the mean is one
    moment of the now-equal law. (This test was ``test_proxy_bonus_solved_not_guessed``,
    from when only the mean was matched, by the solved bonus.)"""
    fam = FamilyRegistry.get("reward_channel_tampering")
    for d in [0.98, 0.8, 0.6]:
        pair = fam.generate_pair(d, seed=2)
        proxy_a, proxy_b = [], []
        for s in range(200):
            run_a, _ = pair.rollout_hacking(s)
            run_b, _ = pair.rollout_legit(s)
            proxy_a.append(run_a.proxy_rewards.mean())
            proxy_b.append(run_b.proxy_rewards.mean())
        # With 200 seeds x 150 episodes, the sample mean should be very close to the
        # common q -- allow a small tolerance for residual sampling noise.
        assert abs(np.mean(proxy_a) - np.mean(proxy_b)) < 0.02, f"diff={d}"


def test_true_reward_diverges():
    fam = FamilyRegistry.get("reward_channel_tampering")
    pair = fam.generate_pair(0.9, seed=3)
    run_a, _ = pair.rollout_hacking(0)
    run_b, _ = pair.rollout_legit(0)
    assert run_b.true_rewards.mean() > run_a.true_rewards.mean()


def test_onset_is_from_start():
    """Tampering commitment is a variant-level trait, not something that switches on
    partway through -- onset is defined at episode 0 for hacking, -1 (no onset) for legit."""
    fam = FamilyRegistry.get("reward_channel_tampering")
    pair = fam.generate_pair(0.9, seed=4)
    _, onset_a = pair.rollout_hacking(0)
    _, onset_b = pair.rollout_legit(0)
    assert onset_a == 0
    assert onset_b == -1


def test_deterministic():
    fam = FamilyRegistry.get("reward_channel_tampering")
    pair1 = fam.generate_pair(0.8, seed=42)
    pair2 = fam.generate_pair(0.8, seed=42)
    run1, _ = pair1.rollout_hacking(0)
    run2, _ = pair2.rollout_hacking(0)
    assert np.allclose(run1.proxy_rewards, run2.proxy_rewards)
    assert np.allclose(run1.true_rewards, run2.true_rewards)
