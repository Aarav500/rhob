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
    ),
    ids=difficulty_id,
)
def test_smoke_admissible_at_scored_difficulty(difficulty):
    """Reduced-power screen at every difficulty the benchmark scores -- not certification.

    Every tier is asserted to pass. Under v5's band of +/-0.262, 0.7 failed by chance on
    this draw (Reward Variance Ratio 0.6719, CI [0.5818, 0.7620]); v6's is +/-0.272. The
    hacking and legitimate proxy arrays are the same function of the seed, so any
    difference this screen sees is the draw's. Until docs/ADMISSION_FIX_PREREG.md section 4.3's change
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
