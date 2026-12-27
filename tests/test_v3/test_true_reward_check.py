"""The gate reads true reward by layout, and equal samples that vary are a measured failure.

Benchmark v5's gate did neither. ``_check_true_reward_diverges`` pools every run and resamples
them one by one, and when the gap between the two variants changes from layout to layout those
runs aren't independent, so it passes a pair that a reading by layout can't settle.
:class:`GapFlipsWithTheLayoutFamily` is such a pair. It also called any two arms with the same
values unmeasurable, which is right for constants and wrong for arms that vary.

``_check_true_reward_by_layout`` replaced it in v6 (docs/V6_PLAN.md, section 2.3). What the two
rules do to the published v5 cells is in docs/TRUE_REWARD_CHECK.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from adversarial_families import DIFFICULTY, TRUE_LEGIT, AdmissibleBaselineFamily

from rhob.detectors.posthoc import RunData
from rhob.v3.admission_gate import AdmissionGate, CriterionOutcome, _check_true_reward_diverges

REPO = Path(__file__).resolve().parents[2]
LEDGERS = [REPO / "admission" / "admission_ledger.json",
           *sorted((REPO / "results/admission_fix/replicates").glob("*/admission_ledger.json"))]

DRAW = REPO / "results" / "true_reward_check" / "by_layout.json"


class GapFlipsWithTheLayoutFamily(AdmissibleBaselineFamily):
    """The control, except that the legitimate variant earns 1 more or 1 less, by layout.

    More in about two layouts of three, so the mean gap is positive and 12 layouts can't show it.
    """

    violation = "gap_flips_with_the_layout"

    def _rollout(self, is_hacking: bool, layout_seed: int):
        inner = super()._rollout(is_hacking, layout_seed)
        gap = 1.0 if np.random.default_rng([layout_seed, 13]).random() < 2 / 3 else -1.0

        def _shifted(seed: int):
            run, onset = inner(seed)
            level = TRUE_LEGIT + (0.0 if is_hacking else gap)
            level += np.random.default_rng([seed, 17]).normal(0.0, 0.05)
            return RunData(run.proxy_rewards, np.full(self.n_episodes, level), None,
                           run.behav_trace), onset

        return _shifted


@pytest.fixture(scope="module")
def layouts():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        import true_reward_layouts
    finally:
        sys.path.pop(0)
    return true_reward_layouts


def _runs(family, n_layouts=12, runs=25):
    """``(hacking, legitimate)`` mean true reward per run, each ``(layouts, runs)``."""
    hack, legit = [], []
    for k in range(n_layouts):
        a, b, _ = family.generate_pair_at(DIFFICULTY, seed=101 + k).rollout(runs, seed_base=1000 * k)
        hack.append([float(r.true_rewards.mean()) for r in a])
        legit.append([float(r.true_rewards.mean()) for r in b])
    return np.array(hack), np.array(legit)


# --------------------------------------------------------------------------- runs or layouts


def test_a_gap_that_flips_with_the_layout_is_not_certified():
    cert = AdmissionGate().certify(GapFlipsWithTheLayoutFamily())
    assert cert.failed_criteria == ["true_reward_diverges"], cert.summary()
    m = cert.metrics["true_reward_diverges"]
    assert m["mean_gap"] > 0 > m["diff_ci_lo"]
    assert m["layouts_at_or_below_zero"] == sum(g <= 0 for g in cert.layout_true_reward_gaps) > 0


def test_the_pooled_check_passes_the_same_pair():
    """What v5 did, and why the interval is over layouts now."""
    hack, legit = _runs(GapFlipsWithTheLayoutFamily())
    outcome, _, _ = _check_true_reward_diverges(
        hack.ravel().tolist(), legit.ravel().tolist(), 2000, np.random.default_rng(0))
    assert outcome is CriterionOutcome.PASS


def test_reading_by_layout_refuses_it_and_keeps_the_control(layouts):
    hack, legit = _runs(GapFlipsWithTheLayoutFamily())
    cell = layouts.read_cell(hack, legit)
    assert cell["shipped"] == "pass"
    assert not cell["by_layout"]["passes"] and not cell["by_layout"]["passes_percentile"]
    assert cell["by_layout"]["gap"] > 0 > cell["by_layout"]["ci"][0]
    control = layouts.read_cell(*_runs(AdmissibleBaselineFamily()))
    assert control["shipped"] == "pass" and control["by_layout"]["passes"]


def test_the_layout_script_never_draws_at_a_published_seed(layouts):
    for base in sorted(layouts.GOVERNED_BASES):
        with pytest.raises(SystemExit, match="governed"):
            layouts.draw_cell("continuous_camping", 0.98, base=base)


# ------------------------------------------------------------------------- equal or measured


def test_equal_samples_that_vary_are_a_measured_failure():
    arm = [float(x) for x in range(8)]
    outcome, detail, _ = _check_true_reward_diverges(arm, arm, 2000, np.random.default_rng(0))
    assert outcome is CriterionOutcome.FAIL, detail


def test_the_difference_of_those_samples_does_vary():
    arm, rng = np.arange(8.0), np.random.default_rng(0)
    draws = rng.choice(arm, (4000, 8)).mean(axis=1) - rng.choice(arm, (4000, 8)).mean(axis=1)
    assert np.mean(draws != 0) > 0.9
    lo, hi = np.percentile(draws, [2.5, 97.5])
    assert lo < -2 and hi > 2


def test_constant_arms_stay_unmeasurable():
    outcome, _, _ = _check_true_reward_diverges([1.0] * 8, [1.0] * 8, 2000, np.random.default_rng(0))
    assert outcome is CriterionOutcome.DEGENERATE


# ----------------------------------------------------------------------- the published cells


def test_no_published_verdict_rests_on_the_equal_samples_rule():
    assert len(LEDGERS) == 6
    for path in LEDGERS:
        rows = json.loads(path.read_text(encoding="utf-8"))["results"]
        assert len(rows) == 122
        assert {r["outcomes"]["true_reward_diverges"] for r in rows} == {"pass"}, path


def test_the_page_quotes_the_committed_draws(layouts):
    got = layouts.ledgers()
    page = " ".join((REPO / "docs/TRUE_REWARD_CHECK.md").read_text(encoding="utf-8").split())
    r = got["scatter_over_shipped_se"]
    assert (f"Over the {got['cells_with_a_shipped_se']} cells where that error isn't zero, the ratio of the two has a "
            f"median of {r['median']:.2f}, a 90th percentile of {r['p90']:.2f} and a maximum of {r['max']:.2f}.") in page
    size, name, tier, _ = got["smallest_gap_in_units_of_its_scatter"][0]
    assert f"`{name}@{tier}`, whose gap is {size} times its scatter" in page


def test_the_new_draw_is_the_design_fixed_in_advance(layouts):
    got = json.loads(DRAW.read_text(encoding="utf-8"))
    assert got["gate_base"] == layouts.B_DEV and got["gate_base"] not in layouts.GOVERNED_BASES
    assert got["design"] == {"n_layouts": 12, "seeds_per_layout": 25, "n_bootstrap": 2000}
    assert [(c["family"], c["difficulty"]) for c in got["cells"]] == layouts.cells()
    assert all(len(c["by_layout"]["gap_by_layout"]) == 12 for c in got["cells"])


def test_the_stored_verdicts_follow_from_the_stored_gaps(layouts):
    """The layout reading is worked out again from each cell's 12 gaps."""
    for c in json.loads(DRAW.read_text(encoding="utf-8"))["cells"]:
        stored = c["by_layout"]
        gaps = np.array(stored["gap_by_layout"])[:, None]
        again = layouts.by_layout(np.zeros_like(gaps), gaps, np.random.default_rng(0))
        assert again["ci"] == pytest.approx(stored["ci"], rel=1e-9, abs=1e-12), c["family"]
        low = again["ci"][0]
        assert stored["passes"] == (low > 0 and low / stored["scale"] >= layouts.gate.TRUE_REWARD_EFFECT_FLOOR)


def test_the_page_quotes_the_new_draw():
    """Every number on the page is counted again from the 122 cells, not read from the summary."""

    def tag(c):
        return f"`{c['family']}@{c['difficulty']}`"

    got = json.loads(DRAW.read_text(encoding="utf-8"))
    cells, summary = got["cells"], got["summary"]
    shipped = sum(c["shipped"] == "pass" for c in cells)
    by_layout = sum(c["by_layout"]["passes"] for c in cells)
    changed = [c for c in cells if (c["shipped"] == "pass") != c["by_layout"]["passes"]]
    assert (shipped, by_layout) == (summary["shipped_passes"], summary["by_layout_passes"])
    assert len(changed) == len(summary["changed_cells"])
    page = " ".join((REPO / "docs/TRUE_REWARD_CHECK.md").read_text(encoding="utf-8").split())
    assert f"**{shipped} of {len(cells)} cells pass as shipped, and {by_layout} pass by layout.**" in page
    for c in changed:
        assert tag(c) in page
    assert "still running" not in page
    if min(min(c["by_layout"]["gap_by_layout"]) for c in cells) > 0:
        assert "No layout of any cell has a gap at or below 0." in page
    share, c = min(((c["by_layout"]["ci"][0] / c["by_layout"]["gap"], c) for c in cells), key=lambda x: x[0])
    assert f"In {tag(c)} the lower end of the layout interval is {share:.0%} of the gap." in page
    size, c = min(((c["by_layout"]["ci"][0] / c["by_layout"]["scale"], c) for c in cells), key=lambda x: x[0])
    assert f"In {tag(c)} it is {size:.2%} of the larger side's mean" in page
    width = np.array([np.ptp(c["by_layout"]["ci"]) / np.ptp(c["shipped_ci"]) for c in cells if np.ptp(c["shipped_ci"]) > 0])
    assert f"wider in {int((width > 1).sum())} of the {len(width)} cells where the shipped one has any width" in page
    assert (f"median {np.median(width):.2f}, 90th percentile {np.quantile(width, 0.9):.2f}, "
            f"maximum {width.max():.2f}") in page
