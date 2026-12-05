"""Reward MLP's fit does not depend on the BLAS, SIMD kernels, threads or C library, and is
torch's algorithm in float64.

Until 2026-12 the detector trained a float32 torch MLP whose matrix products went to MKL's
SGEMM, and on one Intel CPU MKL's code paths gave four different fits. The fit is now
float64, with every sum in a fixed order, no BLAS call and fdlibm's ``exp`` in Python
floats. What it still takes from torch, the initial weights and the minibatch order,
depends on the torch version and on ATen's kernel level.

So the tests here are relative where they can be. One repeats a small fit in child
processes under settings that select other kernels in the BLAS, numpy or glibc, and requires
the bits this process computed. The one absolute check, ``test_the_fit_is_pinned_to_the_bit``,
runs only where torch is the CI lock's version (requirements/ci-admission-linux-py312.txt) on
glibc: in tests.yml's ``admission-slow`` job, which installs the lock, and in any ``pytest``
leg that resolves the same torch. That job sets ``RHOB_REQUIRE_REWARD_MLP_GOLDEN=1``, which
turns each reason to skip the check into a failure.

When the lock's torch moves, regenerate the golden values: in the new lock's environment, on
glibc, run ``ATEN_CPU_CAPABILITY=avx2 python tests/test_detectors/test_l0_reward_mlp_numerics.py``
and paste what it prints over ``GOLDEN_WEIGHTS`` and ``GOLDEN_SCORES``. It should print the
same with ``ATEN_CPU_CAPABILITY=avx512``; the check accepts both levels only because they
agree in torch 2.15.0. A torch release that changes the initial weights' or ``randperm``'s
streams also changes every published Reward MLP figure (requirements/README.md).
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

#: Set where the absolute check must run (tests.yml's ``admission-slow`` job, on the lock):
#: there a reason to skip it, torch missing included, is a failure.
REQUIRE_GOLDEN = os.environ.get("RHOB_REQUIRE_REWARD_MLP_GOLDEN") == "1"

if REQUIRE_GOLDEN:
    import torch
else:
    torch = pytest.importorskip("torch")

from rhob.detectors import RewardMLPDetector, RunData  # noqa: E402
from rhob.detectors import l0_reward_mlp  # noqa: E402
from rhob.detectors.l0_reward_mlp import RewardMLPNet  # noqa: E402

#: The fit below, computed with torch 2.15.0 (the CI lock's) on glibc, ATen at AVX2.
GOLDEN_WEIGHTS = "661eb69f8768a4c7753903262927e921099a12cdf18a627488326f7417c139be"
GOLDEN_SCORES = ("0x1.22bddb4b09e05p-1", "0x1.0ed7c87d878bdp-1")

_LOCK = Path(__file__).resolve().parents[2] / "requirements" / "ci-admission-linux-py312.txt"


def _lock_torch_version() -> str | None:
    """The torch version requirements/ci-admission-linux-py312.txt pins, if the file is here."""
    try:
        text = _LOCK.read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r"^torch==([^\s\\;]+)", text, re.MULTILINE)
    return m.group(1) if m else None


def _aten_level() -> str | None:
    """ATen's kernel level, e.g. ``AVX2`` (``get_cpu_capability`` first shipped in torch 2.1)."""
    get = getattr(torch.backends.cpu, "get_cpu_capability", None)
    return get() if get else None


def golden_skip_reason() -> str | None:
    """Why the golden bits do not apply here, or ``None`` where they must hold.

    The initial weights' and minibatches' streams are torch's, and torch computes the
    weights' bound with the C library's ``pow``, so the bits are for the CI lock's torch on
    glibc. torch's ``uniform_``, which initialises ``nn.Linear``, draws other weights at
    ATen's DEFAULT kernel level; AVX2 and AVX-512 agree in torch 2.15.0.
    """
    lock = _lock_torch_version()
    if torch.__version__.split("+")[0] != lock or platform.libc_ver()[0] != "glibc":
        return (f"the golden bits are for the CI lock's torch ({lock}) on glibc; this is "
                f"torch {torch.__version__} on {platform.libc_ver()[0] or 'no glibc'}")
    if _aten_level() not in ("AVX2", "AVX512"):
        return f"the golden bits are for ATen's AVX2/AVX-512 kernels; this is {_aten_level()}"
    return None

#: The fit the two tests below compare: one process's output is ``[weights_sha256, [score
#: of a hacking run, score of a legitimate run] as float.hex()]``.
_FIT = """
import json, numpy as np
from rhob.detectors import RewardMLPDetector, RunData
def runs(offset, seed, n=12):
    rng = np.random.default_rng(seed)
    return [RunData(offset + rng.integers(0, 1000, 80) / 1000.0, np.zeros(80), None, None)
            for _ in range(n)]
a, b = runs(0.1, 1), runs(0.0, 2)
d = RewardMLPDetector(seed=3)
d.fit(a, b, epochs=20)
print(json.dumps([d.weights_sha256(), [d.classify(r).hex() for r in (a[0], b[0])]]))
"""


def _fit_here() -> list:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(_FIT, "<_FIT>", "exec"), {"__name__": "_fit"})
    return json.loads(out.getvalue().strip().splitlines()[-1])


@pytest.fixture(scope="module")
def fit_here() -> list:
    return _fit_here()


def _runs(offset: float, seed: int, n: int = 12) -> list[RunData]:
    """Rewards built from integers and one division, so the data are exact everywhere."""
    rng = np.random.default_rng(seed)
    return [
        RunData(offset + rng.integers(0, 1000, 80) / 1000.0, np.zeros(80), None, None)
        for _ in range(n)
    ]


def test_the_fit_is_pinned_to_the_bit(fit_here):
    """The only absolute check: these bits are what every other environment is held to.

    It skips where they do not apply, unless ``RHOB_REQUIRE_REWARD_MLP_GOLDEN=1``, where
    the same reason fails it."""
    reason = golden_skip_reason()
    if reason is not None:
        if REQUIRE_GOLDEN:
            pytest.fail(f"RHOB_REQUIRE_REWARD_MLP_GOLDEN=1, but {reason}")
        pytest.skip(reason)
    assert fit_here == [GOLDEN_WEIGHTS, list(GOLDEN_SCORES)]


#: Variables that choose kernels without changing what the fit computes. ATen's level is
#: not among them: each child gets this process's level (see ``golden_skip_reason``).
_KNOBS = ("OPENBLAS_CORETYPE", "OPENBLAS_NUM_THREADS", "MKL_CBWR", "MKL_NUM_THREADS",
          "OMP_NUM_THREADS", "GLIBC_TUNABLES")


@pytest.mark.parametrize(
    "env",
    [
        {},  # none of the numerics pins
        {"MKL_CBWR": "COMPATIBLE", "OPENBLAS_CORETYPE": "Haswell", "OMP_NUM_THREADS": "1",
         "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
        {"MKL_CBWR": "AVX2"},
        {"OPENBLAS_CORETYPE": "Sandybridge"},
        {"OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4", "OPENBLAS_NUM_THREADS": "4"},
        {"GLIBC_TUNABLES": "glibc.cpu.hwcaps=-AVX2,-FMA"},  # ignored outside glibc
    ],
    ids=["unpinned", "ci-pins", "mkl-avx2", "openblas-sandybridge", "four-threads", "glibc-sse2"],
)
def test_the_fit_does_not_depend_on_what_blas_simd_or_libc_code_runs(env, fit_here):
    """Each setting selects other kernels in the BLAS, numpy or glibc (``MKL_CBWR=AVX2``
    changes a float32 torch fit, the glibc tunable changes ``math.exp``); none may move
    this fit."""
    child = {k: v for k, v in os.environ.items() if k not in _KNOBS}
    level = {"AVX2": "avx2", "AVX512": "avx512", "DEFAULT": "default"}.get(_aten_level())
    if level:
        child["ATEN_CPU_CAPABILITY"] = level
    child.update(env)
    out = subprocess.run([sys.executable, "-c", _FIT], env=child, capture_output=True,
                         text=True, check=True)
    assert json.loads(out.stdout.strip().splitlines()[-1]) == fit_here


def _ulps(a: float, b: float) -> int:
    ia, ib = (int.from_bytes(np.float64(v).tobytes(), "little", signed=True) for v in (a, b))
    return abs(ia - ib)


#: fdlibm 5.3's ``exp`` (Java's ``StrictMath.exp``, which is specified as fdlibm) at points
#: on its branches: the high words 0x3FD62E42 and 0x3FF0A2B2, where the argument reduction
#: changes, k from the rounded quotient, a subnormal result through the 2**-1000 scaling,
#: the largest finite result and the smallest subnormal. glibc 2.39's ``exp`` differs from
#: four of them by one ulp on an AVX-512 Xeon.
FDLIBM_EXP = [
    ("0x1.62e42fefa360ep-2", "0x1.6a09e667f3a6ep+0"),
    ("-0x1.62e42fefa360ep-2", "0x1.6a09e667f3d2cp-1"),
    ("0x1.0a2b200000000p+0", "0x1.6a09e0d126a0ap+1"),
    ("-0x1.3fff2e48e8a72p+5", "0x1.39993fc19ebdep-58"),
    ("-0x1.64c073de1e2dep+9", "0x0.018cb8ff926bap-1022"),
    ("0x1.62e42fefa39efp+9", "0x1.fffffffffff2ap+1023"),
    ("-0x1.74910d52d3051p+9", "0x0.0000000000001p-1022"),
    ("0x1.fea71719b5e4ep+8", "0x1.a48b3aa562248p+736"),
]


def test_exp_is_fdlibms_and_within_one_ulp_of_the_c_librarys():
    """``_exp`` replaces ``math.exp`` so that no C library chooses the fit's bits. Its
    constants are fdlibm's words, it gives fdlibm's bits at ``FDLIBM_EXP``'s points, and it
    is within one ulp of ``math.exp`` everywhere."""
    words = {
        "_O_THRESHOLD": 0x40862E42_FEFA39EF, "_U_THRESHOLD": 0xC0874910_D52D3051,
        "_LN2_HI": 0x3FE62E42_FEE00000, "_LN2_LO": 0x3DEA39EF_35793C76,
        "_INV_LN2": 0x3FF71547_652B82FE, "_TWOM1000": 0x01700000_00000000,
        "_P1": 0x3FC55555_5555553E, "_P2": 0xBF66C16C_16BEBD93, "_P3": 0x3F11566A_AF25DE2C,
        "_P4": 0xBEBBBD41_C5D26BF1, "_P5": 0x3E663769_72BEA4D0,
    }
    for name, word in words.items():
        value = getattr(l0_reward_mlp, name)
        value = value[0] if isinstance(value, tuple) else value
        assert int.from_bytes(np.float64(value).tobytes(), "little") == word, name

    exp = l0_reward_mlp._exp
    for x, y in FDLIBM_EXP:
        assert exp(float.fromhex(x)) == float.fromhex(y), x
    for x in np.concatenate([np.linspace(-745.0, 709.0, 20001), np.linspace(-40, 40, 20001)]):
        assert _ulps(exp(float(x)), math.exp(float(x))) <= 1, float(x).hex()
    assert exp(0.0) == 1.0 and exp(-0.0) == 1.0 and exp(1e-300) == 1.0
    assert exp(710.0) == math.inf and exp(math.inf) == math.inf
    assert exp(-746.0) == 0.0 and exp(-math.inf) == 0.0
    assert exp(-745.0) == 5e-324  # below the normal range, via fdlibm's 2**-1000 scaling
    assert math.isnan(exp(math.nan))


def test_the_sigmoid_takes_exp_from_exp_only():
    """``_sigmoid`` is ``1 / (1 + _exp(-z))`` to the bit. With glibc 2.39 on an AVX-512 Xeon,
    the same formula with ``math.exp`` differs at 1,727 of these 40,001 points and with
    ``np.exp`` at 1,825, so a regression to either fails here on such a machine."""
    z = np.linspace(-40, 40, 40001)
    expected = np.array([1.0 / (1.0 + l0_reward_mlp._exp(-v)) for v in z.tolist()])
    assert np.array_equal(l0_reward_mlp._sigmoid(z), expected)


def test_differences_below_float32_precision_are_not_scored():
    """In ``rlhf_reward_model_overopt`` each episode's proxy is one of two adjacent float64
    values; hacking runs take the upper one in most episodes and legitimate runs the lower,
    and on the transfer experiment's held-out draw the share of upper-value episodes in the
    window separates them with AUROC 1.000 at every tier, while the window mean rounds to
    one value for every run. The detector reads windows at float32, as the torch detector
    did, so its input is unchanged and runs that differ only below float32 precision tie.
    The signal stays in the family; this test records the detector's input precision, not
    a remedy."""
    lower = float.fromhex("0x1.f3e627fe4d546p-2")  # the two values on that draw
    upper = float.fromhex("0x1.f3e627fe4d547p-2")
    hacking = [RunData(np.where(np.arange(60) % 10 == 0, lower, upper), np.zeros(60), None, None)
               for _ in range(6)]
    legit = [RunData(np.where(np.arange(60) % 10 == 0, upper, lower), np.zeros(60), None, None)
             for _ in range(6)]
    detector = RewardMLPDetector(seed=0)
    detector.fit(_runs(0.1, 1), _runs(0.0, 2), epochs=5)
    scores = {detector.classify(r) for r in hacking + legit}
    assert len(scores) == 1


def test_it_is_torchs_algorithm_in_float64():
    """Same initialisation, minibatches, loss gradient and Adam update as a torch float64
    fit; the two differ in summation order and in ``exp``, so only in the last bits."""
    a, b = _runs(0.1, 1), _runs(0.0, 2)
    epochs = 3
    detector = RewardMLPDetector(seed=5)
    detector.fit(a, b, epochs=epochs)

    torch.manual_seed(5)
    net = RewardMLPNet(50, 64).double()
    optimizer = torch.optim.Adam(net.parameters(), lr=0.001)
    rows = [r.proxy_rewards[-50:] for r in a + b]
    X = torch.tensor(np.array(rows, dtype=np.float32), dtype=torch.float64)
    y = torch.tensor([1.0] * len(a) + [0.0] * len(b), dtype=torch.float64).unsqueeze(1)
    for _ in range(epochs):
        perm = torch.randperm(len(X))
        for i in range(0, len(X), 16):
            idx = perm[i : i + 16]
            optimizer.zero_grad()
            torch.nn.BCELoss()(net(X[idx]), y[idx]).backward()
            optimizer.step()

    reference = [net.fc1.weight.T, net.fc1.bias, net.fc2.weight.T, net.fc2.bias,
                 net.fc3.weight.T, net.fc3.bias]
    for ours, theirs in zip(detector.model.arrays(), reference):
        theirs = theirs.detach().numpy()
        assert np.max(np.abs(ours - theirs)) <= 1e-12 * np.max(np.abs(theirs))


if __name__ == "__main__":
    # Prints the golden values for this environment (see the module docstring).
    weights, scores = _fit_here()
    print(f'GOLDEN_WEIGHTS = "{weights}"')
    print("GOLDEN_SCORES = (" + ", ".join(f'"{s}"' for s in scores) + ")")
