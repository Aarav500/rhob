"""v6's seeds outside the gate, and the rule that keeps them closed until the freeze.

docs/V6_PLAN.md, sections 4 and 7. The numbers are spelled out here rather than read from the
module, so a changed seed has to be changed twice.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rhob.v3 import board_draws as B

ROOT = Path(__file__).resolve().parents[2]
#: ``MatchedPair.rollout`` starts the legitimate runs this far above the hacking ones.
LEGIT_OFFSET = 1_000
#: More runs a side than any script asks for.
MAX_RUNS = 1_000


def _span(seed_base: int) -> range:
    return range(seed_base, seed_base + LEGIT_OFFSET + MAX_RUNS)


def test_the_draws_are_the_plans():
    assert B.N_DRAWS == 20
    assert [B.draw_for(r) for r in (0, 1, 19)] == [
        (100, 100_000_000), (101, 101_000_000), (119, 119_000_000)]
    assert [B.draw_for(r, rehearsal=True) for r in (0, 1, 19)] == [
        (73_700, 737_000_000), (73_701, 738_000_000), (73_719, 756_000_000)]
    assert B.TRANSFER_TEST_OFFSET == 50_000
    with pytest.raises(ValueError):
        B.draw_for(-1)


def test_no_two_draws_share_a_layout_or_a_run():
    draws = [B.draw_for(r) for r in range(B.N_DRAWS)]
    rehearsals = [B.draw_for(r, rehearsal=True) for r in range(B.N_DRAWS)]
    v5 = [(r, r * 1_000_000) for r in range(20)]  # what v5 used: closed
    every = draws + rehearsals + v5
    assert len({layout for layout, _ in every}) == len(every)
    spans = [_span(base) for _, base in every]
    # The transfer experiment's held-out runs come from the board's draw, further up.
    spans += [_span(base + B.TRANSFER_TEST_OFFSET) for _, base in (draws[0], rehearsals[0], v5[0])]
    spans.sort(key=lambda s: s.start)
    assert all(a.stop <= b.start for a, b in zip(spans, spans[1:]))
    # Some simulators take a 32-bit seed.
    assert max(s.stop for s in spans) < 2**32


def test_v5s_draws_were_the_ones_kept_clear_of():
    drawn = {(d["layout_seed"], d["seed_base"]) for d in json.loads(
        (ROOT / "leaderboard" / "v5_replicated.json").read_text(encoding="utf-8"))["draws"]}
    assert drawn == {(r, r * 1_000_000) for r in range(20)}


def test_the_draws_wait_for_the_frozen_rules(tmp_path):
    B.refuse_before_freeze(True, root=tmp_path)
    with pytest.raises(SystemExit, match="frozen_source.json"):
        B.refuse_before_freeze(False, root=tmp_path)
    # Any file won't do. What a real one has to agree with is test_frozen_source.py's subject.
    (tmp_path / B.FROZEN_SOURCE).parent.mkdir(parents=True)
    (tmp_path / B.FROZEN_SOURCE).write_text("{}")
    with pytest.raises(SystemExit, match="frozen_source.json"):
        B.refuse_before_freeze(False, root=tmp_path)


def test_the_draws_are_open_once_the_version_is_out(tmp_path):
    (tmp_path / B.MANIFEST).parent.mkdir(parents=True)
    (tmp_path / B.MANIFEST).write_text("{}")
    B.refuse_before_freeze(False, root=tmp_path)


def test_v6_writes_nothing_where_v5s_files_are():
    paths = [B.LEDGER_JSON, B.BOARD_JSON, B.DRAWS_DIR, B.REPLICATED_JSON, B.REPLICATED_MD,
             B.TRANSFER_JSON, B.SIGN_JSON, B.SIGN_MD, B.CALIBRATION_DIR, B.FROZEN_SOURCE]
    assert all(p.startswith("results/v6/") for p in paths)
    assert len(set(paths)) == len(paths)
