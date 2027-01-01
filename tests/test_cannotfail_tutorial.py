"""tools/cannotfail/TUTORIAL.md tells two stories with RHOB's own code, which the tool's own CI can't run.

The tutorial's other commands are run there, from the wheel, and compared with the page.
"""

from __future__ import annotations

import csv
import math
import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "cannotfail"
sys.path.insert(0, str(TOOL / "src"))

from cannotfail.cli import main  # noqa: E402

from rhob.v3.registry import FamilyRegistry  # noqa: E402

HARNESS = str(TOOL / "examples" / "layout_harness.py")


def test_the_example_scores_are_what_rhob_gives():
    made = list(runpy.run_path(str(TOOL / "examples" / "rhob_runs.py"))["rows"]())
    with open(TOOL / "examples" / "rhob_runs.csv", newline="", encoding="utf-8") as fh:
        kept = list(csv.DictReader(fh))
    assert len(made) == len(kept) == 3 * 48
    for (environment, is_hack, reward, divergence), row in zip(made, kept):
        assert (environment, str(is_hack)) == (row["environment"], row["is_hack"])
        assert math.isclose(reward, float(row["mean_reward"]), rel_tol=1e-9)
        assert math.isclose(divergence, float(row["state_divergence"]), rel_tol=1e-9)


def test_the_layout_seed_arrives_now(capsys):
    assert main(["settings", HARNESS, "--fail-on", "silent"]) == 0
    assert "layout_seed       5          5  reaches" in capsys.readouterr().out


def test_the_page_shows_what_the_tool_said_when_it_was_dropped(monkeypatch, capsys):
    """The old `generate_suite` ended in `generate_pair_at(d)`, without the seed."""
    now = FamilyRegistry.generate_suite.__func__

    def drops_the_seed(cls, families="all", difficulties="all", layout_seed=0):
        return now(cls, families, difficulties)

    monkeypatch.setattr(FamilyRegistry, "generate_suite", classmethod(drops_the_seed))
    assert main(["settings", HARNESS]) == 0
    page = (TOOL / "TUTORIAL.md").read_text(encoding="utf-8")
    assert f"$ cannotfail settings layout_harness.py\n{capsys.readouterr().out.rstrip()}\n```" in page
    assert main(["settings", HARNESS, "--fail-on", "silent"]) == 1


@pytest.mark.parametrize("figure", ["0.675", "88 of 123", "0.621", "0.927", "43.5%", "0.611"])
def test_every_figure_is_one_rhob_already_publishes(figure):
    page = (TOOL / "TUTORIAL.md").read_text(encoding="utf-8")
    source = "".join((ROOT / f).read_text(encoding="utf-8") for f in ("REPRODUCIBILITY.md", "docs/BENCHMARK_CARD.md"))
    assert figure in page and figure.replace(" of ", "/") in source
