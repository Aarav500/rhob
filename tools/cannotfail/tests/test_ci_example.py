"""examples/github-actions.yml is there to be copied, so its commands have to run and to stop a build."""

from __future__ import annotations

import csv
import importlib.util
import re
import shlex
from pathlib import Path

import pytest

import cannotfail
from cannotfail.cli import main

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "examples" / "github-actions.yml").read_text(encoding="utf-8")
STEPS = [shlex.split(c)[1:] for c in re.findall(r"^      - run: (cannotfail .+)$", TEXT, re.M)]
RESOLUTION, POWER = STEPS


@pytest.fixture
def scores(tmp_path, monkeypatch):
    """scores.csv as an evaluation would leave it, with only the cells asked for."""
    with open(ROOT / "examples" / "scores.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(line for line in fh if not line.startswith("#")))

    def write(*cells):
        with open(tmp_path / "scores.csv", "w", newline="", encoding="utf-8") as fh:
            out = csv.DictWriter(fh, rows[0].keys())
            out.writeheader()
            out.writerows(r for r in rows if r["cell"] in cells)
        monkeypatch.chdir(tmp_path)
    return write


def test_scores_that_move_pass_the_build(scores):
    scores("behavioural")
    assert main(RESOLUTION) == 0


@pytest.mark.parametrize("stuck", ["reward_only", "mostly_tied"])
def test_one_stuck_cell_stops_it(scores, stuck):
    scores("behavioural", stuck)
    assert main(RESOLUTION) == 1


def test_a_renamed_column_stops_it_too(scores):
    """Exit 2, so a change in the evaluation's output can't turn the check off quietly."""
    scores("behavioural")
    assert main([a if a != "is_hack" else "was_hack" for a in RESOLUTION]) == 2


@pytest.mark.skipif(importlib.util.find_spec("scipy") is None, reason="power equivalence needs SciPy")
def test_a_design_too_small_to_certify_a_match_stops_it():
    assert main(POWER) == 0
    assert main([a if a != "24" else "4" for a in POWER]) == 1


def test_it_installs_this_version_and_the_extra_it_uses():
    assert re.findall(r'cannotfail\[[a-z,]+\]==([0-9.]+)"', TEXT) == [cannotfail.__version__] * 2
    assert 'run: pip install "cannotfail[power]==' in TEXT


@pytest.mark.parametrize("line,path,fmt", [
    ("samples_<task>_<time>.jsonl", "samples_toy_arith.jsonl", None),
    ("logs/", "hack_probe.eval", "inspect"),
])
def test_the_commented_lines_for_other_harnesses_stop_a_build(line, path, fmt):
    if fmt == "inspect":
        for module in ("inspect_ai", "pandas", "pyarrow"):
            pytest.importorskip(module)
    (command,) = [c for c in re.findall(r"^      #   (cannotfail .+)$", TEXT, re.M) if line in c]
    args = [str(ROOT / "examples" / path) if a == line else a for a in shlex.split(command)[1:]]
    if fmt == "inspect":   # one model and one task here, so group by family to meet the stuck one
        args = [a.replace("score_<scorer>", "score_stated_probability").replace("task_name", "metadata_family") for a in args]
    assert main(args) == 1
