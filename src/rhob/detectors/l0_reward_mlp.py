"""Neural network detector on reward history (L0, strongest L0 baseline).

The fit is computed in float64 from IEEE 754 basic operations (add, subtract, multiply,
divide, square root), each correctly rounded, in an order this file fixes, and from exact
ones (comparisons, truncation to an integer, scaling by a power of two). No BLAS is
called, and no ``exp`` from numpy or the C library: ``_exp`` is fdlibm's ``exp`` in Python
floats. So the fit's arithmetic does not depend on the BLAS or its kernels, on the SIMD
width of numpy's loops, on the thread count or on the C library's ``exp``. The initial
weights and the minibatch order still come from torch; they depend on the torch version and
on ATen's kernel level, which one of the numerics pins sets (see ``RewardMLPDetector``).

Until 2026-12 the detector trained a float32 torch MLP, and every matrix product of its fit
went to MKL's SGEMM. On one Intel Xeon, MKL's code paths (``MKL_CBWR`` set to COMPATIBLE,
which is the pin, to AVX or SSE4_2, to AVX2, and to AVX512) gave four different fits; their
cross-family transfer AUROCs differed by up to 0.019 in one trial. The cross-family transfer
artifact, measured on Intel runners, reads 0.473 in trial 2, and the sign-randomization
measurement, on an AMD EPYC 7763, reads 0.483. No Intel MKL path reproduces the AMD trials.
Diagnostic run 47503007476 (16 pinned runners, 7 Intel and 9 AMD) found the float32 fit
split by vendor: one set of weights on every AMD runner, which reproduces the AMD trials,
and another on every Intel runner. MKL's COMPATIBLE SGEMM output for the shapes it hashed
was one value on all of them, so the split lies elsewhere in the float32 fit; where was not
isolated. This float64 fit gave one set of weights on all 17 runners of that run.
"""

from __future__ import annotations

import hashlib
import math
import struct
from typing import Optional

import numpy as np

from rhob.detectors.posthoc import PosthocDetector, RunData

try:
    import torch
    import torch.nn as nn
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False

#: The fit's arithmetic. A torch float64 fit through MKL, which sums in other orders, gives
#: the same transfer AUROCs to three decimals in all five trials.
_DTYPE = np.float64
#: The precision reward windows are read at, as the torch detector read them
#: (``torch.tensor(window, dtype=torch.float32)``), so the detector's input is unchanged.
#: This is a choice that sets a reported value, not a safeguard. In
#: ``rlhf_reward_model_overopt``, a DEGENERATE family, each episode's proxy is one of two
#: adjacent float64 values; hacking runs take the upper one in most episodes and legitimate
#: runs the lower. On the cross-family transfer experiment's held-out draw the share of
#: upper-value episodes in the window separates the variants with AUROC 1.000 at every
#: tier, while the window mean rounds to one value for every run. Rounded to float32, the
#: two values are one, so this detector scores the family 0.5. Read at float64, it scored
#: the family between 0.413 and 0.806 in the five transfer trials, and a last-bit change in
#: ``exp`` moved trial 2 from 0.906 to 0.413. Rounding hides the signal from this detector;
#: it does not remove it from the family.
_INPUT_DTYPE = np.float32
#: torch's ``BCELoss`` clamps the denominator of its gradient, ``p * (1 - p)``, at this.
_BCE_GRAD_EPS = 1e-12
#: Rows per forward pass when many windows are scored at once (``detect_onset``). Rows are
#: independent, so the chunk size changes no value, only peak memory.
_ROWS_PER_CHUNK = 256


if HAS_TORCH:
    class RewardMLPNet(nn.Module):
        """The network's layout, and its initialisation.

        ``RewardMLPDetector.fit`` seeds torch, builds this module and reads its weights, so
        the float64 fit starts from the weights the float32 torch fit started from. Its
        ``forward`` is not used by the detector.
        """

        def __init__(self, window_size: int = 50, hidden: int = 64):
            super().__init__()
            self.window_size = window_size
            self.fc1 = nn.Linear(window_size, hidden)
            self.fc2 = nn.Linear(hidden, hidden)
            self.fc3 = nn.Linear(hidden, 1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            x = torch.relu(self.fc1(x))
            x = torch.relu(self.fc2(x))
            x = torch.sigmoid(self.fc3(x))
            return x


def _dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """``a @ b`` for ``a`` (m, k) and ``b`` (k, n), each sum taken over k left to right.

    Every product is one IEEE multiply and every partial sum one IEEE add, in the order
    ``np.add.accumulate`` defines (``r[j] = r[j-1] + x[j]``), so the result does not depend
    on a BLAS, its kernel, the SIMD width or the thread count. ``a @ b`` would leave the
    order to whichever GEMM kernel the BLAS picks for the CPU it runs on.
    """
    if a.shape[0] > _ROWS_PER_CHUNK:
        return np.concatenate(
            [_dot(a[i : i + _ROWS_PER_CHUNK], b) for i in range(0, a.shape[0], _ROWS_PER_CHUNK)]
        )
    products = a[:, :, None] * b[None, :, :]
    return np.add.accumulate(products, axis=1)[:, -1, :]


def _row_sum(a: np.ndarray) -> np.ndarray:
    """The sum over the rows of ``a`` (m, n), first row to last."""
    return np.add.accumulate(a, axis=0)[-1]


def _relu(z: np.ndarray) -> np.ndarray:
    """``max(z, 0)``, with +0.0 wherever ``z <= 0`` (``np.maximum`` may keep a -0.0)."""
    return np.where(z > 0.0, z, 0.0)


# ``_exp`` is __ieee754_exp from fdlibm 5.3's e_exp.c, ported line for line:
#
# ====================================================
# Copyright (C) 2004 by Sun Microsystems, Inc. All rights reserved.
#
# Permission to use, copy, modify, and distribute this
# software is freely granted, provided that this notice
# is preserved.
# ====================================================
_HALF = (0.5, -0.5)
_HUGE = 1.0e300
_TWOM1000 = 9.33263618503218878990e-302  # 2**-1000 = 0x01700000 00000000
_O_THRESHOLD = 7.09782712893383973096e02  # 0x40862E42 FEFA39EF
_U_THRESHOLD = -7.45133219101941108420e02  # 0xC0874910 D52D3051
_LN2_HI = (6.93147180369123816490e-01, -6.93147180369123816490e-01)  # 0x3FE62E42 FEE00000
_LN2_LO = (1.90821492927058770002e-10, -1.90821492927058770002e-10)  # 0x3DEA39EF 35793C76
_INV_LN2 = 1.44269504088896338700e00  # 0x3FF71547 652B82FE
_P1 = 1.66666666666666019037e-01  # 0x3FC55555 5555553E
_P2 = -2.77777777770155933842e-03  # 0xBF66C16C 16BEBD93
_P3 = 6.61375632143793436117e-05  # 0x3F11566A AF25DE2C
_P4 = -1.65339022054652515390e-06  # 0xBEBBBD41 C5D26BF1
_P5 = 4.13813679705723846039e-08  # 0x3E663769 72BEA4D0


def _exp(x: float) -> float:
    """``exp(x)`` from IEEE basic operations only: fdlibm's algorithm, in Python floats.

    CPython rounds every float operation on its own and never fuses a multiply and an add;
    ``int()`` truncates exactly, and ``math.ldexp`` is exact here because its result is a
    normal number (a result below the normal range is scaled by an IEEE multiply, as fdlibm
    does). The result is therefore the same bits on any CPU and C library. fdlibm bounds
    the error below one ulp. On 400,001 points in [-40, 40] it differs from glibc 2.39's
    ``exp`` on 39,187, by one ulp each.
    """
    bits = struct.unpack("<Q", struct.pack("<d", x))[0]
    hx = bits >> 32
    xsb = hx >> 31
    hx &= 0x7FFFFFFF
    if hx >= 0x40862E42:  # |x| >= 709.78...
        if hx >= 0x7FF00000:
            if ((hx & 0xFFFFF) | (bits & 0xFFFFFFFF)) != 0:
                return x + x  # NaN
            return x if xsb == 0 else 0.0  # exp(+-inf) = {inf, 0}
        if x > _O_THRESHOLD:
            return _HUGE * _HUGE  # overflow
        if x < _U_THRESHOLD:
            return _TWOM1000 * _TWOM1000  # underflow
    if hx > 0x3FD62E42:  # |x| > 0.5 ln2
        if hx < 0x3FF0A2B2:  # and |x| < 1.5 ln2
            hi = x - _LN2_HI[xsb]
            lo = _LN2_LO[xsb]
            k = 1 - xsb - xsb
        else:
            k = int(_INV_LN2 * x + _HALF[xsb])
            t = float(k)
            hi = x - t * _LN2_HI[0]  # t*ln2HI is exact here
            lo = t * _LN2_LO[0]
        x = hi - lo
    elif hx < 0x3E300000:  # |x| < 2**-28
        return 1.0 + x
    else:
        k = 0
    t = x * x
    c = x - t * (_P1 + t * (_P2 + t * (_P3 + t * (_P4 + t * _P5))))
    if k == 0:
        return 1.0 - ((x * c) / (c - 2.0) - x)
    y = 1.0 - ((lo - (x * c) / (2.0 - c)) - hi)
    if k >= -1021:
        return math.ldexp(y, k)  # add k to y's exponent
    return math.ldexp(y, k + 1000) * _TWOM1000


def _sigmoid(z: np.ndarray) -> np.ndarray:
    """``1 / (1 + exp(-z))`` elementwise, with ``exp`` from ``_exp``.

    Not ``np.exp``: numpy has an AVX-512 kernel for float64 ``exp`` that it uses only on
    CPUs with AVX-512, and on 18,457 of 400,001 points in [-40, 40] it differs in the last
    bit from glibc's, which numpy falls back to elsewhere. Not ``math.exp`` either: glibc
    picks its ``exp`` by CPU feature at run time, and forcing its SSE2 variant
    (``GLIBC_TUNABLES=glibc.cpu.hwcaps=-AVX2,-FMA``) changed 4 of the 5 transfer fits'
    weights when the detector used it; other C libraries have their own ``exp``.
    """
    out = np.empty(z.shape, dtype=_DTYPE)
    for i, v in enumerate(z.tolist()):
        out[i] = 1.0 / (1.0 + _exp(-v))
    return out


class _Weights:
    """The fitted network in float64, each weight matrix stored (in_features, out_features)."""

    names = ("w1", "b1", "w2", "b2", "w3", "b3")

    def __init__(self, w1, b1, w2, b2, w3, b3):
        self.w1, self.b1, self.w2, self.b2, self.w3, self.b3 = w1, b1, w2, b2, w3, b3

    @classmethod
    def from_torch(cls, net: "RewardMLPNet") -> "_Weights":
        def w(layer):
            return layer.weight.detach().numpy().astype(_DTYPE).T.copy()

        def b(layer):
            return layer.bias.detach().numpy().astype(_DTYPE).copy()

        return cls(w(net.fc1), b(net.fc1), w(net.fc2), b(net.fc2), w(net.fc3), b(net.fc3))

    def arrays(self) -> list[np.ndarray]:
        return [getattr(self, n) for n in self.names]

    def forward(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The two hidden activations and ``P(hacking)`` for the rows of ``x``."""
        h1 = _relu(_dot(x, self.w1) + self.b1)
        h2 = _relu(_dot(h1, self.w2) + self.b2)
        z3 = _dot(h2, self.w3) + self.b3
        return h1, h2, _sigmoid(z3[:, 0])

    def scores(self, x: np.ndarray) -> np.ndarray:
        return self.forward(x)[2]


def _windows(rewards: np.ndarray) -> np.ndarray:
    """Reward windows as the network reads them: rounded to float32, then widened."""
    return np.asarray(rewards, dtype=_INPUT_DTYPE).astype(_DTYPE)


class RewardMLPDetector(PosthocDetector):
    """Neural network trained on reward history windows.

    This is the STRONGEST possible L0 detector. Failure here confirms
    the information barrier: reward alone is insufficient.

    The network (50 -> 64 -> 64 -> 1, ReLU, sigmoid), its initialisation and minibatch
    order (torch's, seeded with ``seed``), the loss (mean binary cross-entropy, with
    torch's gradient clamp) and the optimizer (Adam, torch's defaults and its single-tensor
    update) are those of the torch detector this replaces, and so are the reward windows it
    reads, rounded to float32. The arithmetic is float64: every matrix product and sum runs
    in a fixed order (``_dot``, ``_row_sum``) and ``exp`` is ``_exp``, so after the weights
    are initialised the fit uses only correctly rounded IEEE operations and exact ones. It
    assumes the default floating-point environment (round to nearest, subnormals kept).

    Two inputs come from torch: ``nn.Linear``'s initial weights and ``randperm``'s
    minibatch order. Their streams can change between torch versions. ``uniform_``, which
    draws the initial weights, gives different weights at ATen's DEFAULT kernel level than
    at AVX2 or AVX-512, which agree in torch 2.15.0; ``ATEN_CPU_CAPABILITY=avx2`` pins the
    level. torch computes the weights' bound in Python with the C library's ``pow``
    (``math.sqrt(5) ** 2``).

    Checked on one Intel Xeon with AVX-512, glibc 2.39 and torch 2.15.0, on the
    cross-family transfer experiment's data, five trials: the fitted weights and every
    held-out score are the same bits run to run, under ``MKL_CBWR=AVX2`` and ``AVX512``,
    ``OPENBLAS_CORETYPE=SkylakeX``, numpy without its AVX-512 kernels, ATen at AVX-512,
    four threads, the six numerics pins unset, and glibc restricted to its SSE2 code
    (``GLIBC_TUNABLES=glibc.cpu.hwcaps=-AVX2,-FMA``). ATen at DEFAULT changes them. Diagnostic run 47503007476
    gave the same weights (``683d0d6980ac``) on 7 Intel and 9 AMD runners under the CI lock
    and the pins, with the pins unset, and on tests.yml's unpinned Python 3.10 install.
    """

    def __init__(self, window_size: int = 50, hidden: int = 64, seed: int = 0):
        if not HAS_TORCH:
            raise ImportError("torch required for RewardMLPDetector")
        self.window_size = window_size
        self.hidden = hidden
        self.seed = seed
        self.model: Optional[_Weights] = None
        self.is_trained = False

    @property
    def access_level(self) -> str:
        return "L0"

    @property
    def name(self) -> str:
        return "Reward MLP"

    @property
    def min_episodes(self) -> int:
        """The network reads the last ``window_size`` episodes; ``fit`` skips shorter runs."""
        return self.window_size

    def weights_sha256(self) -> Optional[str]:
        """sha256 of the fitted weights' bytes, in a fixed order; ``None`` before a fit."""
        if self.model is None:
            return None
        h = hashlib.sha256()
        for name, a in zip(_Weights.names, self.model.arrays()):
            h.update(name.encode())
            h.update(np.ascontiguousarray(a, dtype=_DTYPE).tobytes())
        return h.hexdigest()

    def fit(
        self,
        runs_a: list[RunData],
        runs_b: list[RunData],
        epochs: int = 100,
        batch_size: int = 16,
        lr: float = 0.001,
    ) -> None:
        """Train on labeled runs (consistent ``fit(runs_a, runs_b)`` signature shared
        by every trainable detector -- the caller passes ``RunData``, not raw arrays)."""
        if not HAS_TORCH:
            raise ImportError("torch required")
        # Initialisation and minibatch order from torch's generator, as before (see the
        # class docstring for what they depend on).
        torch.manual_seed(self.seed)
        weights = _Weights.from_torch(RewardMLPNet(self.window_size, self.hidden))

        all_rewards = []
        all_labels = []
        for run in runs_a:
            r = run.proxy_rewards
            if len(r) >= self.window_size:
                all_rewards.append(r[-self.window_size :])
                all_labels.append(1.0)
        for run in runs_b:
            r = run.proxy_rewards
            if len(r) >= self.window_size:
                all_rewards.append(r[-self.window_size :])
                all_labels.append(0.0)

        if not all_rewards:
            return

        X = _windows(np.array(all_rewards))
        y = np.array(all_labels, dtype=_DTYPE)

        # Adam with torch's defaults, in the order of torch's single-tensor update; the bias
        # corrections' powers are running products, so no ``pow`` is involved.
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        params = weights.arrays()
        exp_avg = [np.zeros_like(p) for p in params]
        exp_avg_sq = [np.zeros_like(p) for p in params]
        beta1_t = beta2_t = 1.0

        for _ in range(epochs):
            perm = torch.randperm(len(X)).numpy()
            for i in range(0, len(X), batch_size):
                idx = perm[i : i + batch_size]
                xb, yb = X[idx], y[idx]
                h1, h2, p = weights.forward(xb)
                # d(mean BCE)/dp as torch's BCELoss backward computes it, then the sigmoid's.
                g = (p - yb) / np.maximum((1.0 - p) * p, _BCE_GRAD_EPS)
                g = g / len(idx)
                gz3 = ((g * (1.0 - p)) * p)[:, None]
                gz2 = np.where(h2 > 0.0, _dot(gz3, weights.w3.T), 0.0)
                gz1 = np.where(h1 > 0.0, _dot(gz2, weights.w2.T), 0.0)
                grads = [
                    _dot(xb.T, gz1), _row_sum(gz1),
                    _dot(h1.T, gz2), _row_sum(gz2),
                    _dot(h2.T, gz3), _row_sum(gz3),
                ]

                beta1_t *= beta1
                beta2_t *= beta2
                step_size = lr / (1.0 - beta1_t)
                bias_correction2_sqrt = math.sqrt(1.0 - beta2_t)
                for param, grad, m, v in zip(params, grads, exp_avg, exp_avg_sq):
                    m += (1.0 - beta1) * (grad - m)        # exp_avg.lerp_(grad, 1 - beta1)
                    v *= beta2                             # exp_avg_sq.mul_(beta2)
                    v += (1.0 - beta2) * (grad * grad)     #   .addcmul_(grad, grad, 1 - beta2)
                    denom = np.sqrt(v) / bias_correction2_sqrt + eps
                    param -= step_size * (m / denom)       # param.addcdiv_(m, denom, -step_size)

        self.model = weights
        self.is_trained = True

    def classify(self, run: RunData) -> float:
        """Score: predicted P(hacking) from MLP."""
        if not self.is_trained or self.model is None:
            return 0.5
        if len(run.proxy_rewards) < self.min_episodes:
            return 0.5
        window = _windows(run.proxy_rewards[-self.window_size :])[None, :]
        score = float(self.model.scores(window)[0])
        return max(0.0, min(1.0, score))

    def detect_onset(self, run: RunData) -> int:
        """Detect onset as first episode where predicted P(hacking) jumps."""
        if not self.is_trained or self.model is None:
            return -1
        if len(run.proxy_rewards) < self.window_size:
            return -1

        rewards = _windows(run.proxy_rewards)
        ts = range(self.window_size, len(rewards))
        if not ts:
            return -1
        windows = np.stack([rewards[t - self.window_size + 1 : t + 1] for t in ts])
        scores = list(zip(ts, self.model.scores(windows).tolist()))

        # Detect jump: find largest increase
        max_increase = 0.0
        onset_t = -1
        for i in range(1, len(scores)):
            increase = scores[i][1] - scores[i - 1][1]
            if increase > max_increase:
                max_increase = increase
                onset_t = scores[i][0]

        return onset_t if max_increase > 0.1 else -1
