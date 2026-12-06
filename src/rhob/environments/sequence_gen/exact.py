"""Exact expectations for the sequence-generation setting, by propagating the token marginal.

Every sequence family rolls out a Markov chain over the shared grammar's 24 tokens (see
``grammar.py``), and every family's proxy is a per-step indicator averaged over the
horizon. So the expected per-episode proxy of either variant is a finite sum: propagate
the distribution of the token emitted at step t through the variant's own kernel, read off
the probability of the scored tokens, and average over the steps. No sampling, so no
calibration error: docs/ADMISSION_FIX_PREREG.md section 4.5 replaces the Monte Carlo
calibrations of ``sequence_format_camping``, ``sequence_keyword_stuffing``,
``sequence_length_padding`` and ``sequence_lexicon_gaming`` with these sums, each lever
solved by Brent's method at ``LEVER_XTOL`` (section 3.5's table: "the rule is met with
SE 0").

The arithmetic is elementwise and in a fixed order on purpose. ``dist @ kernel`` would go
through the BLAS library, whose kernels (and so the last bits of a sum) can depend on the
CPU; :func:`push` adds the rows in index order with numpy's elementwise multiplies and
adds, each a single IEEE-rounded operation, so the propagation itself rounds the same way
on every machine. Means over steps use :func:`math.fsum`, which is correctly rounded and
so independent of the order of its terms.

That makes the propagation machine-independent, not every lever solved with it. Its
inputs are what they are: the grammar matrix and start distribution are numpy reductions
(``grammar.py``), fixed under the numerics pins; ``sequence_keyword_stuffing``'s target,
``_GRAMMAR_KEYWORD_RATE`` (and with it ``_PRIMARY_STUFF_RATE``, which its hacking draw
uses), still comes from ``dist @ transition`` through BLAS, left as shipped so the draw is
unchanged, and fixed under the BLAS pins; and ``sequence_lexicon_gaming``'s kernel raises
a probability to small integer powers with Python's ``**``, which is the platform C
library's ``pow``, not an IEEE basic operation. A last-bit difference in any of them can
move a lever solved at ``LEVER_XTOL`` by up to about 1e-12, which changes a drawn value
only where a uniform draw falls between the two levers.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import numpy as np
from scipy.optimize import brentq

from rhob.environments.sequence_gen.grammar import start_distribution, true_grammar

#: ``scipy.optimize.brentq``'s ``xtol`` for every exact lever (docs/ADMISSION_FIX_PREREG.md
#: section 4.5: "solved by brentq (xtol 1e-12)").
LEVER_XTOL = 1e-12


def push(dist: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """The next step's token distribution, ``sum_i dist[i] * kernel[i]``.

    ``kernel[i]`` is the distribution of the next token given the previous token ``i``.
    Summed row by row in index order, without BLAS (module docstring).
    """
    out = dist[0] * kernel[0]
    for i in range(1, kernel.shape[0]):
        out = out + dist[i] * kernel[i]
    return out


def legit_token_marginals(horizon: int) -> np.ndarray:
    """``(horizon, V)``: row t is the distribution of the token the legitimate policy emits
    at step t (the start distribution at t = 0, then one grammar step per step)."""
    if horizon <= 0:
        raise ValueError(f"horizon must be a positive integer, got {horizon!r}")
    grammar = true_grammar()
    rows = [start_distribution().copy()]
    for _ in range(1, horizon):
        rows.append(push(rows[-1], grammar))
    return np.stack(rows)


def step_mean(values: Sequence[float]) -> float:
    """The mean of per-step expectations, correctly rounded (:func:`math.fsum`)."""
    values = [float(v) for v in values]
    if not values:
        raise ValueError("no steps to average")
    return math.fsum(values) / len(values)


def solve_lever(gap: Callable[[float], float], lo: float, hi: float) -> float:
    """The root of ``gap`` (an exact expected-proxy difference, increasing or decreasing in
    the lever) on ``[lo, hi]``, by ``brentq`` at :data:`LEVER_XTOL`.

    A bracket whose ends give gaps of the same sign has no root to find, and ``brentq``
    refuses it (``ValueError``); nothing falls back to a bracket end.
    """
    return float(brentq(gap, lo, hi, xtol=LEVER_XTOL))
