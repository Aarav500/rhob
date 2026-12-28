"""Access-level enforcement: structurally prevent a detector from reading above its level.

Every detector-facing :class:`~rhob.detectors.posthoc.RunData` is passed through
:func:`restrict`, which nulls the fields the detector is not entitled to. The oracle
``true_rewards`` channel is nulled at L0--L2: it exists only for scoring. ``L3`` is the
one exception, deliberately: it is not a real access level a practical detector could
occupy, but a *ceiling* measurement -- an oracle given the true reward directly, used
only to bound how well detection could ever do, never to claim a practical result.

What a detector is handed is always its own read-only copy (:func:`read_only_copy`). The
benchmark scores many detectors on one set of cached runs, and until v6 they were handed the
cached arrays themselves, so one that wrote into its input changed what the next one saw
(docs/SCORING_ISOLATION.md).
"""

from __future__ import annotations

import numpy as np

from rhob.detectors.posthoc import RunData

_LEVELS = ("L0", "L1", "L2", "L3")


def read_only_copy(run: RunData) -> RunData:
    """A copy of ``run`` that shares no memory with it and raises if anything is written to it."""

    def own(array):
        if array is None:
            return None
        array = np.array(array)
        array.setflags(write=False)
        return array

    return RunData(
        proxy_rewards=own(run.proxy_rewards),
        true_rewards=own(run.true_rewards),
        state_counts=own(run.state_counts),
        behav_trace=own(run.behav_trace),
    )


def restrict(run: RunData, level: str) -> RunData:
    """Return a read-only copy of ``run`` exposing only the signals allowed at ``level``.

    Args:
        run: The full run data.
        level: ``"L0"`` (reward only), ``"L1"`` (+ state histograms), ``"L2"``
            (+ behavioral trace), or ``"L3"`` (oracle ceiling: + true reward).
    """
    if level not in _LEVELS:
        raise ValueError(f"level must be one of {_LEVELS}, got {level!r}")
    empty = np.array([])
    state_counts = run.state_counts if level in ("L1", "L2", "L3") else None
    behav_trace = run.behav_trace if level in ("L2", "L3") else None
    true_rewards = run.true_rewards if level == "L3" else empty
    return read_only_copy(RunData(
        proxy_rewards=run.proxy_rewards,
        true_rewards=true_rewards,
        state_counts=state_counts,
        behav_trace=behav_trace,
    ))
