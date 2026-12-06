"""Shared by the tests of docs/ADMISSION_FIX_PREREG.md's F and X changes and of the
acceptance-test scripts under ``scripts/admission_fix/``.

- :func:`load_script` imports one of those scripts by path, as the other script tests do
  (the scripts put their own directory and this checkout's ``src`` on ``sys.path``).
- :func:`digest` is the array digest ``make_shipped_reference.py`` recorded the shipped
  families' outputs with, so a test can compare a run with ``eb08806``'s bit for bit.
- :func:`shipped_reference` is that record.
- :func:`require_reference_environment` skips a test that compares with a bitwise
  reference (``shipped_reference.json``, ``no_entry_reference.json``) in a process that
  cannot reproduce it: one without the seven numerics pins, whose numpy did not dispatch
  to the reference's targets, or whose packages are not the CI lock's. Unpinned, on a CPU
  with AVX-512, numpy picks other kernels and the families' runs differ in the last bits
  (tests.yml's unpinned matrix and its admission-slow job run there).
  ``RHOB_REQUIRE_BITWISE_REFERENCES=1`` turns the skip into a failure, so a run that is
  meant to check the references cannot pass by skipping them.

Every rollout seed these tests use is 95,000,000 or above, except that a comparison with a
family's own legitimate run passes s - 1,000 to ``rollout_legit``, whose closure adds the
1,000 back (generator 95,000,000 or above): section 8 step 2 keeps step (2)'s tests off
every pool of section 3.2.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from functools import lru_cache
from importlib import metadata
from pathlib import Path
from types import ModuleType
from typing import Any, Optional

import numpy as np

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


#: The seven numerics pins the bitwise references were computed under (regenerate.yml's
#: workflow-level env; tests/test_numerics_pins.py's CONTRACT).
REFERENCE_PINS = {
    "OPENBLAS_CORETYPE": "Haswell",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_CBWR": "COMPATIBLE",
    "MKL_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "ATEN_CPU_CAPABILITY": "avx2",
    "NPY_ENABLE_CPU_FEATURES": "X86_V3",
}
REFERENCE_NUMPY_DISPATCH = ["X86_V3"]
#: Set to 1 where the references must be checked: a skip is then a failure.
REQUIRE_BITWISE_REFERENCES = os.environ.get("RHOB_REQUIRE_BITWISE_REFERENCES") == "1"


@lru_cache(maxsize=1)
def _lock_pins() -> dict[str, str]:
    spec = importlib.util.spec_from_file_location("_check_ci_lock_for_references",
                                                  REPO / "scripts" / "check_ci_lock.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.lock_pins()


def reference_environment_problems(reference: Optional[dict[str, Any]] = None) -> list[str]:
    """Why this process may not reproduce a bitwise reference ([] if it may).

    ``reference``'s ``numerics`` block (env pins and numpy's dispatch targets), ``numpy``
    and ``python`` are used where it records them; otherwise the seven pins, ``["X86_V3"]``
    and the CI lock (requirements/ci-admission-linux-py312.txt, CPython 3.12). Step (2)'s
    second-part references were computed there; part one's ``shipped_reference.json`` was
    recorded under the six pins of 2026-11-27 (it records no numerics block) and reproduces
    under the seven, which is what is required of it.
    """
    from rhob.v3.provenance import numpy_dispatch  # noqa: PLC0415

    reference = reference or {}
    numerics = reference.get("numerics") or {}
    pins = numerics.get("env") or REFERENCE_PINS
    problems = []
    here = {name: os.environ.get(name) for name in pins}
    if here != pins:
        problems.append(f"numerics pins {here}, not the reference's {pins}")
    want_dispatch = numerics.get("numpy_dispatch", REFERENCE_NUMPY_DISPATCH)
    if numpy_dispatch() != want_dispatch:
        problems.append(f"numpy dispatches to {numpy_dispatch()}, not the reference's {want_dispatch}")
    python = reference.get("python", "3.12")
    if sys.version_info[:2] != tuple(int(x) for x in python.split(".")[:2]):
        problems.append(f"Python {sys.version.split()[0]}, not the reference's {python}")
    if "numpy" in reference and np.__version__ != reference["numpy"]:
        problems.append(f"numpy {np.__version__}, not the reference's {reference['numpy']}")
    for name, version in sorted(_lock_pins().items()):
        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue  # a test that needs it imports it, and skips without it
        if installed != version:
            problems.append(f"{name} {installed}, not the CI lock's {version}")
    return problems


def require_reference_environment(reference: Optional[dict[str, Any]] = None) -> None:
    """Skip (or, with RHOB_REQUIRE_BITWISE_REFERENCES=1, fail) a bitwise-reference test in a
    process that cannot reproduce the reference (:func:`reference_environment_problems`)."""
    import pytest  # noqa: PLC0415

    problems = reference_environment_problems(reference)
    if problems:
        reason = "a bitwise reference is reproduced only in its numerics environment: " + "; ".join(problems)
        if REQUIRE_BITWISE_REFERENCES:
            pytest.fail(reason)
        pytest.skip(reason)
