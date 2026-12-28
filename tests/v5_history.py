"""Benchmark v5's own code, read out of git, for tests of what v5 published.

v6 changed the gate (docs/V6_PLAN.md, section 2), so the live one can't reproduce a v5 cell.
The families and detectors v5 measured are still here, and v6 must not move them. A test that
re-certifies a v5 cell therefore runs v5's gate, from the commit ``benchmark-v5`` points at, on
today's families. v5's rendered pages are checked against v5's renderers the same way. In a
shallow clone that commit is missing and the test is skipped;
``.github/workflows/verify-benchmark.yml`` re-certifies v5 cells at the tag itself.
"""

from __future__ import annotations

import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
#: What the tag ``benchmark-v5`` points at.
V5_COMMIT = "cb8ad13"


def v5_module(rel: str) -> types.ModuleType:
    """The file ``rel`` as v5 had it, as a module; skips the calling test without the history."""
    name = "_v5_" + rel.rsplit("/", 1)[-1].removesuffix(".py")
    if name not in sys.modules:
        proc = subprocess.run(["git", "show", f"{V5_COMMIT}:{rel}"], cwd=ROOT,
                              capture_output=True, timeout=60)
        if proc.returncode != 0:
            pytest.skip(f"v5's {rel} is not in this clone's history ({V5_COMMIT})")
        module = types.ModuleType(name)
        module.__file__ = str(ROOT / rel)  # scripts find the repository from it
        sys.modules[name] = module  # dataclasses look their module up while it runs
        try:
            exec(compile(proc.stdout.decode("utf-8"), f"{V5_COMMIT}/{rel}", "exec"),
                 module.__dict__)
        except BaseException:
            del sys.modules[name]
            raise
    return sys.modules[name]


def v5_gate() -> types.ModuleType:
    """``rhob.v3.admission_gate`` as v5 had it."""
    return v5_module("src/rhob/v3/admission_gate.py")
