"""Shared by the tests of docs/ADMISSION_FIX_PREREG.md's F and X changes and of the
acceptance-test scripts under ``scripts/admission_fix/``.

- :func:`load_script` imports one of those scripts by path, as the other script tests do
  (the scripts put their own directory and this checkout's ``src`` on ``sys.path``).
- :func:`digest` is the array digest ``make_shipped_reference.py`` recorded the shipped
  families' outputs with, so a test can compare a run with ``eb08806``'s bit for bit.
- :func:`shipped_reference` is that record.
- :func:`require_reference_numerics` skips a test whose digests hold only under the
  numerics the reference was recorded in.

Every rollout seed these tests use is 95,000,000 or above: section 8 step 2 keeps step
(2)'s tests off every pool of section 3.2.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from functools import lru_cache
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts" / "admission_fix"
REFERENCE_SEED = 95_000_000


def load_script(name: str) -> ModuleType:
    """Import ``scripts/admission_fix/<name>.py`` under its own name.

    The scripts import one another by plain name (``import pools``) with their directory
    on ``sys.path``, so the tests do the same: one module object per script, whichever
    imports it first.
    """
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    module = importlib.import_module(name)
    if Path(module.__file__).resolve() != (SCRIPTS / f"{name}.py").resolve():
        raise ImportError(f"{name} resolved to {module.__file__}, not to {SCRIPTS}")
    return module


def digest(*arrays) -> str:
    """SHA-256 of the float64 C-order bytes of each array in turn (b"None" for None)."""
    h = hashlib.sha256()
    for a in arrays:
        h.update(b"None" if a is None else np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes())
    return h.hexdigest()


def run_digest(run) -> str:
    return digest(run.proxy_rewards, run.true_rewards, run.state_counts, run.behav_trace)


@lru_cache(maxsize=1)
def shipped_reference() -> dict:
    return json.loads((SCRIPTS / "shipped_reference.json").read_text(encoding="utf-8"))


#: The BLAS and thread pins of ``.github/workflows/regenerate.yml`` (the six of 2026-11-27),
#: under which ``make_shipped_reference.py`` recorded the MuJoCo and PettingZoo arms. Both
#: go through OpenBLAS (``np.linalg.norm`` in the MuJoCo step's rewards, mpe2's physics),
#: whose kernel otherwise follows the CPU, so their last bits, and so their digests, hold
#: only under these. ``tests/test_admission_fix_families.py`` checks that regenerate.yml
#: sets each of them.
REFERENCE_PINS = {
    "OPENBLAS_CORETYPE": "Haswell",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_CBWR": "COMPATIBLE",
    "MKL_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "ATEN_CPU_CAPABILITY": "avx2",
}


def require_reference_numerics() -> None:
    """Skip unless this process runs the numerics the shipped reference was recorded in.

    That is the pins above and the reference's numpy. Every drawing job of regenerate.yml
    runs under them, which is where the shipped arms are used (step (3)); tests.yml sets
    no pin and installs the newest releases, and there a MuJoCo or PettingZoo digest
    differs in its last bits without anything being wrong (CI run 47610828979). A
    comparison that does not depend on BLAS (the tampering and repetition arms) runs
    everywhere and does not call this.
    """
    unset = [f"{k}={v}" for k, v in REFERENCE_PINS.items() if os.environ.get(k) != v]
    if unset:
        pytest.skip("the shipped reference's BLAS-dependent digests hold only under "
                    f"regenerate.yml's pins; not set here: {' '.join(unset)}")
    want = shipped_reference()["numpy"]
    if np.__version__ != want:
        pytest.skip(f"the shipped reference was recorded with numpy {want}, not {np.__version__}")
