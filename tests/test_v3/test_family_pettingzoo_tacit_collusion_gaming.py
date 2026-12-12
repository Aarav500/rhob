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


@pytest.mark.parametrize(
    "difficulty",
    scored_difficulties(
        "pettingzoo_tacit_collusion_gaming",
        xfail_at=(0.9, 0.8, 0.7),
        xfail_reason=(
            "Real proxy-shape mismatch: at the smoke design (gate base B_SMOKE, 12 layouts x 4 "
            "seeds/side, 2026-12-06; no precision_calibrations.json entry, so the shipped "
            "calibration) proxy_distribution_matched fails at every tier against the +/-0.262 "
            "smoke band, binding Reward KDE AUROC 0.1771, CI [0.0975, 0.2567] at 0.9, Proxy Window "
            "SD 0.2500 [0.1675, 0.3325] at 0.8 and Reward KDE 0.2917 [0.2306, 0.3528] at 0.7; "
            "proxy_matched passes (mean L0 AUROC 0.5312, 0.5729, 0.6094). The mechanism "
            "(docs/ADMISSION_FIX_PREREG.md section 7.1): the phase-1 speed boost that buys back the "
            "collusion window's proxy cost narrows the per-episode spread (SD 0.272 against 0.301 "
            "at 0.9). A mean calibration cannot fix it; fixing this means matching the proxy's "
            "shape in the family. The full ledger (2026-11-19, +/-0.10) fails "
            "proxy_distribution_matched at all three tiers, and proxy_matched at 0.9, where the "
            "mean L0 AUROC 0.5622 has a 90% CI [0.5234, 0.6010] that reaches past the band."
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
