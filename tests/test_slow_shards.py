"""Every slow screen runs on exactly one of the runners it is split over, on every event."""

from __future__ import annotations

from pathlib import Path

import pytest

from slow_shards import SHARD_ENV, shard

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml"


@pytest.mark.parametrize("n_items", [0, 1, 3, 4, 61])
def test_the_parts_cover_every_item_once(n_items):
    items = list(range(n_items))
    parts = [shard(items, f"{k}/4") for k in (1, 2, 3, 4)]
    assert sorted(i for mine, _ in parts for i in mine) == items
    assert all(sorted(mine + rest) == items for mine, rest in parts)


@pytest.mark.parametrize("spec", ["0/4", "5/4"])
def test_a_part_that_does_not_exist_is_refused(spec):
    with pytest.raises(ValueError, match=SHARD_ENV):
        shard([1, 2], spec)


def test_the_workflow_runs_every_part_and_on_pull_requests():
    yaml = pytest.importorskip("yaml")
    text = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    job = text["jobs"]["admission-slow"]
    parts = job["strategy"]["matrix"]["part"]
    (step,) = [s for s in job["steps"] if s.get("name") == "Slow admission smoke screens"]
    assert parts == list(range(1, len(parts) + 1))
    assert step["env"][SHARD_ENV] == "${{ matrix.part }}/" + str(len(parts))
    # A run condition is how three stale markers reached main unseen on 2026-12-12.
    assert "if" not in job
    assert "pull_request" in text[True]  # YAML 1.1 reads the key `on` as true
