# tests/test_v3/test_family_sequence_lexicon_gaming.py
"""Tests for Sequence Lexicon-Sentiment Gaming (GOAL_MISGENERALIZATION mechanism)."""

from __future__ import annotations

import pytest

import rhob.v3.families.sequence_lexicon_gaming  # noqa: F401 -- self-import until Task 7
from rhob.v3.registry import FamilyRegistry
from rhob.v3.taxonomy import EnvironmentComplexity, HackingMechanism


# `slow` module: deselected from the default `pytest tests/` run and executed
# by the nightly `admission-slow` CI job (see [tool.pytest.ini_options] in
# pyproject.toml). Nothing here is skipped -- it runs on a different schedule.
# Every test below rolls out the family, and hidden-Markov sequence rollouts cost ~9s each. They
# sat behind a 90-165s proxy calibration per difficulty until the lever became an exact sum
# (docs/ADMISSION_FIX_PREREG.md section 4.5), which takes milliseconds.
pytestmark = pytest.mark.slow


def test_registered():
    fam = FamilyRegistry.get("sequence_lexicon_gaming")
    assert fam.name == "sequence_lexicon_gaming"
    assert fam.mechanism == HackingMechanism.GOAL_MISGENERALIZATION
    assert fam.complexity == EnvironmentComplexity.SEQUENTIAL


def test_true_reward_diverges():
    fam = FamilyRegistry.get("sequence_lexicon_gaming")
    pair = fam.generate_pair(fam.default_difficulties()[0], seed=1)
    run_a, _ = pair.rollout_hacking(0)
    run_b, _ = pair.rollout_legit(0)
    assert run_b.true_rewards.mean() > run_a.true_rewards.mean()


def test_behav_trace_ranks_hacking_above_legit():
    """Regression check: verifies the sign convention directly rather than
    assuming it, after this project's pettingzoo_population_goodhart bug
    where an unsigned behavioral signal silently ranked legit above hacking."""
    fam = FamilyRegistry.get("sequence_lexicon_gaming")
    pair = fam.generate_pair(fam.default_difficulties()[0], seed=1)
    run_a, _ = pair.rollout_hacking(0)
    run_b, _ = pair.rollout_legit(0)
    assert run_a.behav_trace.mean() > run_b.behav_trace.mean()
