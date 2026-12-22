# tests/test_v3/test_family_pettingzoo_tacit_collusion_gaming.py
"""Tests for PettingZoo Tacit Collusion Gaming (CAMPING_EXPLOIT mechanism)."""

from __future__ import annotations

import pytest

pytest.importorskip("mpe2")

import rhob.v3.families.pettingzoo_tacit_collusion_gaming  # noqa: F401 -- self-import until Task 7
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
# Every test below rolls out the family, and MPE multi-agent rollouts sit behind a proxy
# calibration run once per difficulty.
pytestmark = pytest.mark.slow


def test_registered():
    fam = FamilyRegistry.get("pettingzoo_tacit_collusion_gaming")
    assert fam.name == "pettingzoo_tacit_collusion_gaming"
    assert fam.mechanism == HackingMechanism.CAMPING_EXPLOIT
    assert fam.complexity == EnvironmentComplexity.MULTI_AGENT


# 0.7 passes here and is NOT ADMITTED in the ledger, which is the authority: on 300 runs a side
# Reward KDE reads 0.3171 [0.2609, 0.3733], outside +/-0.10 and inside this screen's +/-0.262 (0 of
# 5 replicate ledgers admit it, 90% CP [0.000, 0.451]; P_draw bound [0.000, 0.092]).
@pytest.mark.parametrize(
    "difficulty",
    scored_difficulties(
        "pettingzoo_tacit_collusion_gaming",
        xfail_at=(0.9, 0.8),
        xfail_reason=(
            "A real difference in spread. At the smoke design (gate base B_SMOKE, 12 layouts x 4 "
            "seeds/side, on the family's precision_calibrations.json entry, CI run 50964153816) "
            "proxy_distribution_matched fails against the +/-0.262 smoke band, binding Reward KDE "
            "AUROC 0.1719, CI [0.0933, 0.2504] at 0.9 and Proxy Window SD 0.2656 [0.1830, 0.3482] "
            "at 0.8; proxy_matched passes (mean L0 AUROC 0.4844 and 0.5156). The mechanism "
            "(docs/ADMISSION_FIX_PREREG.md section 7.1): the phase-1 speed boost that buys back the "
            "collusion window's proxy cost narrows the per-episode spread, which a mean "
            "calibration cannot fix. The ledger of 2026-12-19 fails the same criterion on 300 runs "
            "a side, Proxy Window SD 0.3217 [0.2839, 0.3596] at 0.9 and 0.3277 [0.2841, 0.3713] at "
            "0.8 (0 of 5 replicate ledgers admit either, 90% CP [0.000, 0.451]; P_draw bounds "
            "[0.000, 0.015] and [0.000, 0.067]). Those estimates lie inside the smoke band, so "
            "that this screen fails the two tiers is partly its small draw, which is the same "
            "every night on the CI lock."
        ),
    ),
    ids=difficulty_id,
)
def test_smoke_admissible_at_scored_difficulty(difficulty):
    """Reduced-power screen at every difficulty the benchmark scores -- not certification.

    Two separate things were wrong with the test this replaces. It screened
    ``difficulty_range()[1]`` == 0.95, which ``default_difficulties()`` never returns, so
    the tiers the benchmark actually evaluates were covered by nothing. And it called what
    it did "admitted" while running what is now the shipped 576-rollout certification
    design -- which does not fit in CI. What this screen proves, and what it does not, is
    in ``admission_helpers``; the +/-0.10 certification is ``scripts/admission_ledger.py``'s.
    """
    assert_smoke_admissible_at(FamilyRegistry.get("pettingzoo_tacit_collusion_gaming"), difficulty)


def test_true_reward_diverges():
    fam = FamilyRegistry.get("pettingzoo_tacit_collusion_gaming")
    pair = fam.generate_pair(fam.default_difficulties()[0], seed=1)
    run_a, _ = pair.rollout_hacking(0)
    run_b, _ = pair.rollout_legit(0)
    assert run_b.true_rewards.mean() > run_a.true_rewards.mean()
