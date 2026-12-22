"""Split the slow screens over several CI runners (tests.yml's ``admission-slow`` matrix)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")

#: "2/4": run the second of four parts. Unset runs everything.
SHARD_ENV = "RHOB_SLOW_SHARD"


def shard(items: Sequence[T], spec: str) -> tuple[list[T], list[T]]:
    """The items of part ``spec`` and the rest, dealt out in turn.

    Dealing in turn puts a family's tiers, which are next to each other and cost about the
    same, on different runners.
    """
    part, parts = (int(n) for n in spec.split("/"))
    if not 1 <= part <= parts:
        raise ValueError(f"{SHARD_ENV}={spec!r}: the part must be between 1 and {parts}")
    mine = [item for i, item in enumerate(items) if i % parts == part - 1]
    return mine, [item for i, item in enumerate(items) if i % parts != part - 1]
