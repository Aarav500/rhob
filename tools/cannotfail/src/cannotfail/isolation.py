"""Can a score depend on anything but the item it was given?

Two ways a harness lets it: it scores one class first and then the other, so a scorer that counts its calls can
read the label; or it hands every scorer the same stored item, so one that writes into its input changes what the
next one sees. Either can give a perfect AUROC on classes that are identical.

A pass isn't proof of good faith. The scorer runs with every right your process has.
"""

from __future__ import annotations

import hashlib
import pickle
import random
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass

__all__ = ["Isolation", "scoring_isolation"]


@dataclass(frozen=True)
class Isolation:
    #: Items whose score changed when they were scored in another order.
    order_changes: tuple[int, ...]
    #: Items the scorer wrote into.
    writes: tuple[int, ...]
    n_items: int
    n_orders: int

    @property
    def isolated(self) -> bool:
        return not self.order_changes and not self.writes

    def as_dict(self) -> dict:
        return {"isolated": self.isolated, **asdict(self)}


def _mark(item: object) -> bytes:
    return hashlib.sha256(pickle.dumps(item)).digest()


def scoring_isolation(make_scorer: Callable[[], Callable[[object], float]], items: Sequence[object], *,
                      orders: int = 4, seed: int = 0) -> Isolation:
    """Score every item in several orders and say which scores moved and which items were written into.

    ``make_scorer`` returns a **new** scorer each time it is called. Every order starts from a new one and from an
    untouched copy of the items, so a scorer that keeps something from one call to the next shows up as a
    score that depends on the order. Orders are the one given, its reverse, and shuffles of it.

    It raises ``ValueError`` when the given order gives different scores twice: a scorer that draws unseeded random
    numbers can't be checked this way.
    """
    if len(items) < 2:
        raise ValueError(f"it takes at least two items to have an order, got {len(items)}")
    if orders < 2:
        raise ValueError(f"orders must be at least 2, got {orders}")
    kept = [pickle.dumps(x) for x in items]
    rng, wrote = random.Random(seed), set()

    def scores(order: Sequence[int]) -> list[bytes]:
        scorer, out = make_scorer(), [b""] * len(kept)
        for i in order:
            item = pickle.loads(kept[i])  # noqa: S301  our own bytes, made a few lines up
            before = _mark(item)
            out[i] = pickle.dumps(float(scorer(item)))
            if _mark(item) != before:
                wrote.add(i)
        return out

    given = list(range(len(kept)))
    base = scores(given)
    if scores(given) != base:
        raise ValueError("the same items in the same order got different scores twice; seed the scorer first")
    todo = [given[::-1]]
    while len(todo) < orders - 1:
        todo.append(rng.sample(given, len(given)))
    moved = {i for order in todo for i, s in enumerate(scores(order)) if s != base[i]}
    return Isolation(tuple(sorted(moved)), tuple(sorted(wrote)), len(kept), orders)
