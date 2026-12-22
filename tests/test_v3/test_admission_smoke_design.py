"""The family tests' smoke design must stay honestly labelled and strictly weaker.

``tests/test_v3/admission_helpers.py`` runs the admission gate at a reduced design so it
can run in CI, and says so. Two things could quietly turn that into the pre-audit lie
again: the smoke margin drifting away from what the design can actually support, or the
smoke design creeping up to (or being mistaken for) the shipped certification design.
Both are cheap to assert, so they are asserted here rather than trusted to a comment.
"""

from __future__ import annotations

import json

import pytest

from rhob.v3.admission_gate import (
    EQUIVALENCE_MARGIN,
    PROXY_SHAPE_DETECTORS,
    TARGET_POWER,
    TOST_ALPHA,
    required_seeds_per_layout,
)
from rhob.v3.registry import FamilyRegistry

from admission_helpers import (
    CERTIFICATES_ENV,
    SMOKE_LAYOUTS,
    SMOKE_MARGIN,
    SMOKE_SEEDS_PER_LAYOUT,
    assert_smoke_admissible_at,
    smoke_equivalence_margin,
    smoke_gate,
)

N_TESTS = 1 + len(PROXY_SHAPE_DETECTORS)


def test_smoke_margin_is_exactly_what_the_smoke_design_supports():
    """SMOKE_MARGIN is ``required_seeds_per_layout`` inverted, not a chosen tolerance.

    At the smoke margin the gate's own power calculation asks for exactly
    SMOKE_SEEDS_PER_LAYOUT seeds; at anything tighter it asks for more than the smoke
    design has, which would make the screen a test that cannot pass.
    """
    assert (
        required_seeds_per_layout(SMOKE_MARGIN, SMOKE_LAYOUTS, TOST_ALPHA, TARGET_POWER, N_TESTS)
        == SMOKE_SEEDS_PER_LAYOUT
    )
    assert (
        required_seeds_per_layout(
            SMOKE_MARGIN * 0.999, SMOKE_LAYOUTS, TOST_ALPHA, TARGET_POWER, N_TESTS
        )
        > SMOKE_SEEDS_PER_LAYOUT
    )


def test_smoke_margin_is_strictly_looser_than_the_published_claim():
    """The screen must never be mistakable for certification.

    If these two ever met, the family tests would be claiming the benchmark's published
    +/-0.10 matched-proxy result on 96 rollouts -- exactly the pre-audit defect.
    """
    assert SMOKE_MARGIN > EQUIVALENCE_MARGIN
    # +/-0.2617 with the five tests of docs/ADMISSION_FIX_PREREG.md section 2.1 (it was
    # +/-0.2564 with four).
    assert 0.26 < SMOKE_MARGIN < 0.27, SMOKE_MARGIN
    assert SMOKE_MARGIN == pytest.approx(0.2617, abs=5e-5)


def test_certification_design_would_support_the_published_margin():
    """Same inversion applied to the shipped design returns the shipped margin.

    A consistency check on :func:`smoke_equivalence_margin` itself: fed the
    certification design (12 x 25) it must land just inside EQUIVALENCE_MARGIN, which is
    where ``required_seeds_per_layout`` derived that 25 from in the first place; one seed
    fewer must miss it.
    """
    margin = smoke_equivalence_margin(n_layouts=12, seeds_per_layout=25)
    assert EQUIVALENCE_MARGIN - 0.001 < margin <= EQUIVALENCE_MARGIN, margin
    assert smoke_equivalence_margin(n_layouts=12, seeds_per_layout=24) > EQUIVALENCE_MARGIN


def test_smoke_gate_is_configured_at_the_smoke_design():
    gate = smoke_gate()
    assert gate.n_layouts == SMOKE_LAYOUTS
    assert gate.min_seeds_per_layout == SMOKE_SEEDS_PER_LAYOUT
    assert gate.equivalence_margin == SMOKE_MARGIN
    # 96 rollouts per cell against the certification design's 600.
    assert 2 * gate.n_layouts * gate.min_seeds_per_layout == 96
    # The smoke screens draw at B_SMOKE (docs/ADMISSION_FIX_PREREG.md, section 2.2): no
    # nightly run touches a layout of a ledger draw, as the old shared root seed did.
    assert gate.gate_base == 73_300
    assert smoke_gate(gate_base=73_700).gate_base == 73_700


def test_a_screen_leaves_its_certificate_whether_it_passes_or_not(tmp_path, monkeypatch):
    """Cheap families only: one that passes the screen and one that can't be measured."""
    monkeypatch.setenv(CERTIFICATES_ENV, str(tmp_path / "out"))
    assert_smoke_admissible_at(FamilyRegistry.get("novelty_farming"), 0.9)
    with pytest.raises(AssertionError, match="SMOKE screen"):
        assert_smoke_admissible_at(FamilyRegistry.get("orbit_chirality"), 0.9)
    passed, tied = (
        json.loads((tmp_path / "out" / f"{family}@0.9.json").read_text(encoding="utf-8"))
        for family in ("novelty_farming", "orbit_chirality")
    )
    assert passed["passed"] is True
    assert tied["status"] == "DEGENERATE"
