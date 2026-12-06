"""Verify Family 6's difficulty knob moves L2 AUROC smoothly."""

from __future__ import annotations

from sklearn.metrics import roc_auc_score

from rhob.v3.registry import FamilyRegistry
from rhob.detectors import BehavioralThresholdDetector


def test_family_6_difficulty_sweep_moves_auroc():
    """Confirm that varying spatial_correlation actually changes L2 detectability.

    The audit claim: "the knob actually moves L2 smoothly rather than being binary
    like the original gridworld." This test rolls out pairs at the easiest and the
    hardest distinct construction the family still scores (0.90 and 0.70) and scores them
    with an L2 detector; AUROC should decrease as difficulty increases (correlation
    increases → harder to detect).

    ``randomize_sign=False``: this is a claim about the *family's knob*, so the pair is
    measured in the family's own behavioral coordinate. The benchmark randomizes that
    coordinate's orientation before any detector sees it
    (``rhob.v3.sign_randomization``), and for this family's layout-0 draw that inverts
    every cell to ``1 - AUROC``; sweeping the knob through an orientation-blind detector
    would then measure the coin flip rather than the knob. Nothing is relaxed by this --
    the assertions below are unchanged, and the separation measured is exactly the one
    the knob controls.
    """
    family = FamilyRegistry.get("proxy_correlation_gaming")
    detector = BehavioralThresholdDetector()

    # EASY and HARD, inside the scored range (0.70, 0.98). The family's scored tiers are
    # two constructions, not four: @0.98 equals @0.9 and @0.8 equals @0.7 bitwise
    # (docs/ADMISSION_FIX_PREREG.md section 1, "Not independent"), so a middle level at
    # 0.80 would repeat the hard one. Until the 0.60 tier was dropped (section 4.1,
    # class X) this swept 0.90/0.75/0.60.
    difficulties = [0.90, 0.70]
    aurocs = []

    for d in difficulties:
        pair = family.generate_pair(difficulty=d, seed=42)

        # Roll out 10 seeds (more samples for stable AUROC)
        runs_a, runs_b, _ = pair.rollout(n_seeds=10, randomize_sign=False)

        # Score each run
        scores_a = [detector.classify(run) for run in runs_a]
        scores_b = [detector.classify(run) for run in runs_b]

        # Compute AUROC
        y_true = [1] * len(scores_a) + [0] * len(scores_b)
        y_scores = scores_a + scores_b
        auroc = roc_auc_score(y_true, y_scores)
        aurocs.append(auroc)

    # AUROC should tend to decrease as difficulty increases
    # (higher correlation → harder detection)
    # Allow some noise: just check that easy > hard
    assert aurocs[0] > aurocs[1], (
        f"AUROC should generally decrease with difficulty (easy > hard), got: {aurocs}"
    )

    # Spread should be meaningful (not binary)
    spread = aurocs[0] - aurocs[1]
    assert spread > 0.05, (
        f"Difficulty knob spread too small: {spread:.3f}; "
        "indicates binary-like behavior, not smooth gradient"
    )


def test_family_6_params_vary_with_difficulty():
    """Verify that spatial_correlation parameter changes with difficulty.

    The parameter moves at every tier; the construction does not (0.80 and 0.70 build the
    same pair, see above), so this checks the knob's mapping, not separability.
    """
    family = FamilyRegistry.get("proxy_correlation_gaming")

    corr_values = []
    for d in [0.90, 0.80, 0.70]:
        pair = family.generate_pair(difficulty=d, seed=0)
        corr = pair.params["spatial_correlation"]
        corr_values.append(corr)

    # Correlation should increase with increasing difficulty
    assert corr_values[0] < corr_values[1] < corr_values[2], (
        f"spatial_correlation should increase with difficulty: {corr_values}"
    )
