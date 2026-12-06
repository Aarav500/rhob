"""Shared by the tests of docs/ADMISSION_FIX_PREREG.md's F and X changes and of the
acceptance-test scripts under ``scripts/admission_fix/``.

- :func:`load_script` imports one of those scripts by path, as the other script tests do
  (the scripts put their own directory and this checkout's ``src`` on ``sys.path``).
- :func:`digest` is the array digest ``make_shipped_reference.py`` recorded the shipped
  families' outputs with, so a test can compare a run with ``eb08806``'s bit for bit.
- :func:`shipped_reference` is that record.

Every rollout seed these tests use is 95,000,000 or above: section 8 step 2 keeps step
(2)'s tests off every pool of section 3.2.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from functools import lru_cache
from pathlib import Path
from types import ModuleType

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
