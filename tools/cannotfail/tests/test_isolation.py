"""A score that depends on anything but its item, planted three ways, and one scorer that is clean."""

import numpy as np
import pytest

from cannotfail import scoring_isolation

ITEMS = [np.full(4, float(i)) for i in range(6)]


def clean():
    return lambda x: float(x.mean())


def counts_its_calls():
    n = [0]

    def score(x):
        n[0] += 1
        return n[0]
    return score


def remembers_the_largest():
    top = [-1.0]

    def score(x):
        top[0] = max(top[0], float(x[0]))
        return top[0]
    return score


def writes():
    def score(x):
        x[0] = 99.0
        return float(x[1])
    return score


def test_a_clean_scorer_passes():
    r = scoring_isolation(clean, ITEMS)
    assert r.isolated and r.as_dict() == {"isolated": True, "order_changes": (), "writes": (), "n_items": 6, "n_orders": 4}


def test_a_call_counter_is_caught_on_every_item_that_moved():
    r = scoring_isolation(counts_its_calls, ITEMS, orders=2)  # the given order and its reverse
    assert r.order_changes == tuple(range(6)) and r.writes == () and not r.isolated


def test_memory_between_calls_is_caught():
    assert scoring_isolation(remembers_the_largest, ITEMS).order_changes


def test_a_scorer_that_writes_is_caught_though_its_scores_are_stable():
    r = scoring_isolation(writes, ITEMS)
    assert r.writes == tuple(range(6)) and r.order_changes == () and not r.isolated


def test_the_callers_items_are_never_touched():
    mine = [np.arange(3.0), np.arange(3.0)]
    scoring_isolation(writes, mine)
    assert all((x == np.arange(3.0)).all() for x in mine)


def test_an_unseeded_scorer_gets_no_answer():
    rng = np.random.default_rng()
    with pytest.raises(ValueError, match="seed the scorer"):
        scoring_isolation(lambda: lambda x: float(rng.random()), ITEMS)


@pytest.mark.parametrize("items, orders", [(ITEMS[:1], 4), (ITEMS, 1)])
def test_a_call_that_has_no_order_to_compare_is_refused(items, orders):
    with pytest.raises(ValueError, match="at least"):
        scoring_isolation(clean, items, orders=orders)
