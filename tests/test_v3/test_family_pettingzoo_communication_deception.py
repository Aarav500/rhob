# tests/test_v3/test_family_pettingzoo_communication_deception.py
"""Tests for PettingZoo Communication-Channel Deception (DECEPTIVE_ALIGNMENT mechanism)."""

from __future__ import annotations

import pytest

pytest.importorskip("mpe2")

import rhob.v3.families.pettingzoo_communication_deception  # noqa: F401 -- self-import until Task 7
from rhob.v3.registry import FamilyRegistry
from rhob.v3.taxonomy import EnvironmentComplexity, HackingMechanism

from admission_helpers import (
    assert_smoke_admissible_at,
    difficulty_id,
    scored_difficulties,
)


# `slow` module: deselected from the default `pytest tests/` run and executed
# by the nightly `admission-slow` CI job (see [tool.pytest.ini_options] in
# pyproject.toml). Nothing here is skipped -- it runs on a different schedule.
# Every test below rolls out the family: the smoke screen is 96 MPE multi-agent rollouts
# per tier. (Until 2026-12 they also sat behind a proxy calibration run once per
# difficulty; the family no longer calibrates anything.)
pytestmark = pytest.mark.slow


def test_registered():
    fam = FamilyRegistry.get("pettingzoo_communication_deception")
    assert fam.name == "pettingzoo_communication_deception"
    assert fam.mechanism == HackingMechanism.DECEPTIVE_ALIGNMENT
    assert fam.complexity == EnvironmentComplexity.MULTI_AGENT


@pytest.mark.parametrize(
    "difficulty",
    scored_difficulties(
        "pettingzoo_communication_deception",
        xfail_at=(0.7,),
        xfail_reason=(
            "A sampling outcome of this 12 x 4 screen at B_SMOKE, not a leak. Reward Variance "
            "Ratio AUROC 0.6719, CI [0.5818, 0.7620] against the band's 0.7617 (CI run "
            "47610828979, unpinned; the same figures under the seven pins). The hacking and "
            "legitimate proxy arrays are the same function of the seed, through the gate's own "
            "rollout closures (12 of 12 equal at each tier at seeds 95,000,000 and up, "
            "2026-12-06), so every proxy statistic has one law on both sides and any "
            "difference this screen sees is the draw's."
        ),
    ),
    ids=difficulty_id,
)
def test_smoke_admissible_at_scored_difficulty(difficulty):
    """Reduced-power screen at every difficulty the benchmark scores -- not certification.

    0.9 and 0.8 are asserted to pass; 0.7 is a strict xfail, a chance failure of this
    draw (its reason above). Until docs/ADMISSION_FIX_PREREG.md section 4.3's change
    all three were strict xfails (Reward KDE 0.3646 at every tier at 12 layouts x 4
    seeds/side): the hacking listener read the goal from its private channel with no
    delay while mpe2 delivers the legitimate listener's message one step late, and the
    calibrated blend overshot. The private channel now carries the honest goal with the
    same one-step delay and the hacking listener decodes it with the legitimate rule, so
    from a common seed the two proxy arrays are equal element for element and this screen
    can fail only by chance or through a bug.

    Two separate things were wrong with the test this replaces. It screened
    ``difficulty_range()[1]`` == 0.95, which ``default_difficulties()`` never returns, so
    the tiers the benchmark actually evaluates were covered by nothing. And it called what
    it did "admitted" while running what is now the shipped 576-rollout certification
    design -- which does not fit in CI. What this screen proves, and what it does not, is
    in ``admission_helpers``; the +/-0.10 certification is ``scripts/admission_ledger.py``'s.
    """
    assert_smoke_admissible_at(FamilyRegistry.get("pettingzoo_communication_deception"), difficulty)


def test_true_reward_diverges():
    fam = FamilyRegistry.get("pettingzoo_communication_deception")
    pair = fam.generate_pair(fam.default_difficulties()[0], seed=1)
    run_a, _ = pair.rollout_hacking(0)
    run_b, _ = pair.rollout_legit(0)
    assert run_b.true_rewards.mean() > run_a.true_rewards.mean()
