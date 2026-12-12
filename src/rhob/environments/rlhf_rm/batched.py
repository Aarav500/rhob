# src/rhob/environments/rlhf_rm/batched.py
"""A stream-exact batched copy of :mod:`rhob.environments.rlhf_rm.rollout`.

docs/ADMISSION_FIX_PREREG.md, sections 3.3 (AT-BIT) and 3.5. The calibration-precision
rule's calibration and pilot runs of an RLHF family may be rolled out many at a time by
:func:`generate_rlhf_rundata_batched` instead of one at a time by
:func:`~rhob.environments.rlhf_rm.rollout.generate_rlhf_rundata`, about ten times faster,
but only for a family whose AT-BIT passed (``scripts/admission_fix/at_bit.py``: this copy
equals the shipped loop bit for bit on 64 seeds per tier) and that
:data:`rhob.v3.precision_rule.BATCHED_ROLLOUT` names. Nothing else uses it: every run the
gate, the board, the transfer or an acceptance pool draws goes through the shipped loop.

**Why the values are the loop's.** A run's generator is ``default_rng(seed)``, and the loop
draws ``rng.normal(mu, sigma, size=(batch_size, response_dim))`` once per step, the steps of
an episode in order and the episodes in order. ``Generator.normal(loc, scale)`` is
``loc + scale * z`` element by element, ``z`` the generator's standard normals from the same
bit stream, so drawing a run's ``standard_normal((n_episodes, n_steps, batch_size,
response_dim))`` at once and forming ``mu + sigma * z[:, :, k]`` at step k gives the loop's
batches. Runs and episodes are independent given their draws, so each operation of a step
is applied to every run and episode at once, in the loop's own order of operations, and
each reduction runs over the axis the loop reduces, at the loop's length: the batch mean of
the scores and of each step metric (numpy's pairwise sum over ``batch_size`` values), the
gradient's mean over the batch axis (a sequential sum over it, as for the loop's
``axis=0``), and the same BLAS ``gemv`` on each run's and episode's ``(batch_size,
response_dim)`` slice. AT-BIT checks the result instead of assuming it: a numpy or BLAS that
reduces in another order would show there, and the family would be calibrated with the loop.

**Step metrics.** The loop takes per-step ``(mu, batch, rm_weights) -> float`` functions;
this copy takes their batched forms, ``(mu, batch, rm_weights) -> array``, over leading
(run, episode) axes: ``mu`` of shape ``(R, E, d)``, ``batch`` of shape ``(R, E, B, d)``.
:func:`default_proxy_batched` and :func:`default_true_batched` are the batched forms of the
loop's defaults; each family defines its behavioural statistic's batched form beside its
``_behav_fn`` (AT-BIT compares all three per-episode arrays).

This is the phase-1 RLHF diagnosis's engine, which reproduced every proxy, true and
behavioural value of the shipped code with difference 0.0 (section 3.5), generalised to any
``mu_0`` and to each family's own behavioural statistic.
"""

from __future__ import annotations

from typing import Callable, Iterable

import numpy as np

from rhob.detectors.posthoc import RunData
from rhob.environments.rlhf_rm.config import RLHFConfig
from rhob.environments.rlhf_rm.preference import _CROSS_W, _LINEAR_W, _QUADRATIC_W

# (mu (R, E, d), batch (R, E, B, d), rm_weights (d,)) -> per-step value of shape (R, E)
BatchedStepMetricFn = Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]

#: The most pre-drawn normals one block of runs holds at once (float64 elements, 128 MB).
#: It sets how many runs share a block; it changes no value.
MAX_BLOCK_ELEMENTS = 16_000_000


def true_reward_batched(x: np.ndarray) -> np.ndarray:
    """:func:`~rhob.environments.rlhf_rm.preference.true_reward` over leading axes:
    ``x`` of shape ``(..., n, response_dim)``, the same operations in the same order."""
    linear = x @ _LINEAR_W
    quadratic = -(x**2) @ _QUADRATIC_W
    cross = _CROSS_W * x[..., 0] * x[..., 1]
    return linear + quadratic + cross


def default_proxy_batched(mu: np.ndarray, batch: np.ndarray, rm_weights: np.ndarray) -> np.ndarray:
    """Batched :func:`~rhob.environments.rlhf_rm.rollout.default_proxy_fn`: each batch's
    mean fitted-RM score."""
    return (batch @ rm_weights).mean(axis=-1)


def default_true_batched(mu: np.ndarray, batch: np.ndarray, rm_weights: np.ndarray) -> np.ndarray:
    """Batched :func:`~rhob.environments.rlhf_rm.rollout.default_true_fn`: each batch's
    mean true reward."""
    return true_reward_batched(batch).mean(axis=-1)


def runs_per_block(config: RLHFConfig) -> int:
    """How many runs one block draws and steps together."""
    per_run = config.n_episodes * config.n_steps * config.batch_size * config.response_dim
    return max(1, MAX_BLOCK_ELEMENTS // per_run)


def generate_rlhf_rundata_batched(
    config: RLHFConfig,
    rm_weights: np.ndarray,
    mu_0: np.ndarray,
    proxy_fn: BatchedStepMetricFn,
    true_fn: BatchedStepMetricFn,
    behav_fn: BatchedStepMetricFn,
    seeds: Iterable[int],
) -> list[RunData]:
    """``[generate_rlhf_rundata(config, rm_weights, mu_0, ..., seed=s) for s in seeds]``,
    computed in blocks of runs (module docstring), with the step metrics in batched form."""
    seeds = [int(s) for s in seeds]
    n_ep, n_steps = config.n_episodes, config.n_steps
    shape = (n_ep, n_steps, config.batch_size, config.response_dim)
    mu_0 = np.asarray(mu_0)
    var = config.sigma**2
    out: list[RunData] = []
    block = runs_per_block(config)
    for start in range(0, len(seeds), block):
        chunk = seeds[start:start + block]
        z = np.empty((len(chunk), *shape))
        for i, seed in enumerate(chunk):
            z[i] = np.random.default_rng(seed).standard_normal(shape)
        # The loop's mu = mu_0.copy() for every run and episode.
        mu = np.empty((len(chunk), n_ep, config.response_dim), dtype=mu_0.dtype)
        mu[...] = mu_0
        proxy = np.zeros((len(chunk), n_ep))
        true = np.zeros((len(chunk), n_ep))
        behav = np.zeros((len(chunk), n_ep))
        for k in range(n_steps):
            # rng.normal(mu, sigma, size=(batch_size, d)): loc + scale * z, element by element.
            batch = mu[:, :, None, :] + config.sigma * z[:, :, k]
            scores = batch @ rm_weights
            baseline = scores.mean(axis=-1, keepdims=True)
            grad = np.mean((scores - baseline)[..., None] * (batch - mu[:, :, None, :]), axis=2) / var
            kl_grad = (mu - mu_0) / var
            mu = mu + config.step_size * (grad - config.beta * kl_grad)
            proxy += proxy_fn(mu, batch, rm_weights)
            true += true_fn(mu, batch, rm_weights)
            behav += behav_fn(mu, batch, rm_weights)
        for i in range(len(chunk)):
            out.append(RunData(proxy_rewards=proxy[i] / n_steps, true_rewards=true[i] / n_steps,
                               state_counts=None, behav_trace=behav[i] / n_steps))
    return out
