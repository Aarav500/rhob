"""The numerics pins CI sets are the ones the cache key and provenance record.

``rhob.v3.calibration_cache.NUMERICS_ENV_VARS`` names the environment variables that
select floating-point kernels. Three places must agree on that list, and nothing checks
them against each other at run time:

- ``.github/workflows/regenerate.yml`` sets them, workflow-wide, for every published
  artifact;
- the calibration-cache key folds them in (``environment_token``) and so does the
  composite action's tarball key (``.github/actions/calibration-cache/action.yml``);
- ``provenance.numerics.env`` records them, and ``.github/workflows/regenerate-commit.sh``
  writes them into every regenerated artifact's commit message.

The seventh, ``NPY_ENABLE_CPU_FEATURES=X86_V3`` (2026-12), is numpy's; because a misspelt
value enables no dispatch target without an error, every drawing job's commit gate also
holds numpy's own report (``provenance.numerics.numpy_dispatch``) to ``["X86_V3"]``.

A variable added to one and not the others would let a pinned and an unpinned run share
a cache entry, or publish an artifact whose provenance does not name a pin that was in
force. These tests read the files as text (PyYAML is not in the locked environment) and import
nothing heavier than the cache module.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from rhob.v3.calibration_cache import NUMERICS_ENV_VARS

ROOT = Path(__file__).resolve().parents[1]
REGENERATE = ROOT / ".github" / "workflows" / "regenerate.yml"
CACHE_ACTION = ROOT / ".github" / "actions" / "calibration-cache" / "action.yml"

#: The shared contract: the values regenerate.yml pins. Changing one is a change to
#: every published artifact's arithmetic and belongs in the CHANGELOG.
CONTRACT = {
    "OPENBLAS_CORETYPE": "Haswell",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_CBWR": "COMPATIBLE",
    "MKL_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "ATEN_CPU_CAPABILITY": "avx2",
    # The seventh pin (2026-12): numpy's run-time dispatch, which the first six do not
    # reach (results/numerics/numpy_dispatch/README.md).
    "NPY_ENABLE_CPU_FEATURES": "X86_V3",
}


def _top_level_env(text: str) -> dict[str, str]:
    """The workflow-level ``env:`` mapping: the unindented ``env:`` and its 2-space keys."""
    lines = text.splitlines()
    start = lines.index("env:")
    env: dict[str, str] = {}
    for line in lines[start + 1:]:
        if line and not line.startswith(" "):
            break
        m = re.match(r"^  ([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$", line)
        if m:
            env[m.group(1)] = m.group(2).strip('"').strip("'")
    return env


def test_the_contract_names_exactly_the_cache_keys_variables():
    assert set(CONTRACT) == set(NUMERICS_ENV_VARS)


def test_regenerate_pins_every_variable_workflow_wide():
    env = _top_level_env(REGENERATE.read_text(encoding="utf-8"))
    assert {k: env.get(k) for k in NUMERICS_ENV_VARS} == CONTRACT


def test_no_job_or_step_in_regenerate_overrides_a_pin():
    """A job- or step-level ``env`` entry, or a shell assignment, would un-pin one artifact."""
    offenders = []
    for n, line in enumerate(REGENERATE.read_text(encoding="utf-8").splitlines(), 1):
        for var in NUMERICS_ENV_VARS:
            nested_key = re.match(rf"^\s{{3,}}{var}\s*:", line)
            assignment = re.search(rf"(?<![A-Za-z0-9_]){var}=", line)
            if nested_key or assignment:
                offenders.append(f"{REGENERATE.name}:{n}: {line.strip()}")
    assert offenders == []


def test_the_cache_actions_tarball_key_hashes_the_same_variables():
    text = CACHE_ACTION.read_text(encoding="utf-8")
    match = re.search(r"for v in (.*?); do", text, flags=re.S)
    assert match, "the action no longer lists the numerics variables in a for loop"
    listed = match.group(1).replace("\\", " ").split()
    assert tuple(listed) == NUMERICS_ENV_VARS


COMMIT_SCRIPT = ROOT / ".github" / "workflows" / "regenerate-commit.sh"


def test_every_regenerated_commit_message_names_every_pin():
    """regenerate-commit.sh writes the pins in force into each artifact's commit message."""
    text = COMMIT_SCRIPT.read_text(encoding="utf-8")
    match = re.search(r"for v in (.*?); do", text, flags=re.S)
    assert match, "regenerate-commit.sh no longer lists the numerics variables in a for loop"
    assert tuple(match.group(1).replace("\\", " ").split()) == NUMERICS_ENV_VARS


def test_numpys_disable_list_is_set_nowhere():
    """numpy refuses to import when both of its variables are set, and a disable list
    would leave on any dispatch target a later numpy adds: the pin is an enable list."""
    offenders = []
    for path in sorted((ROOT / ".github").rglob("*")):
        if not path.is_file() or path.suffix not in (".yml", ".yaml", ".sh"):
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"(?<![A-Za-z0-9_])NPY_DISABLE_CPU_FEATURES\s*[:=]", line):
                offenders.append(f"{path.relative_to(ROOT)}:{n}: {line.strip()}")
    assert offenders == []


def test_numpys_pin_is_explained_where_it_is_set():
    """The workflow-level ``env:`` comment says why the seventh pin exists, and why the
    checks read numpy's own report rather than the variable."""
    lines = REGENERATE.read_text(encoding="utf-8").splitlines()
    comment = "\n".join(lines[: lines.index("env:")][-30:])
    for phrase in ("NPY_ENABLE_CPU_FEATURES", "47503007476", "NPY_DISABLE_CPU_FEATURES",
                   "numpy_dispatch"):
        assert phrase in comment, phrase


def test_every_commit_gate_holds_numpys_targets_to_x86_v3():
    """Each drawing job's gate before a commit (or merge) checks numpy's report: a
    misspelt pin enables no target, silently, and the env check alone passes it. The
    ledger's shards commit nothing themselves; their merge job holds the merged ledger,
    whose numerics block the merge requires every shard to share."""
    jobs = _jobs(REGENERATE.read_text(encoding="utf-8"))
    for job in ("board", "redraw-board", "redraw-draw", "transfer", "signrand", "merge-ledger",
                "ledger", "replicated", "calibrations-merge-1", "calibrations-merge-2",
                "calibrations-merge-3", "calibrations-merge-4"):
        body = "\n".join(jobs[job])
        assert 'dispatch = (prov.get("numerics") or {}).get("numpy_dispatch")' in body, job
        assert 'if dispatch != ["X86_V3"]:' in body, job
        assert 'pins = {n: os.environ.get(n) for n in NUMERICS_ENV_VARS}' in body, job
    ledger = "\n".join(jobs["merge-ledger"])
    assert ledger.index("scripts/merge_ledger_shards.py") < ledger.index(
        'if dispatch != ["X86_V3"]:') < ledger.index("regenerate-commit.sh")
    # The calibrations mode's shards are held to it before their merge.
    for r in (1, 2, 3, 4):
        merge = "\n".join(jobs[f"calibrations-merge-{r}"])
        assert merge.index('if dispatch != ["X86_V3"]:') < merge.index("precision_calibration.py merge")


def test_the_calibrations_mode_has_its_own_queue_and_no_calibrate_job():
    """Section 3.5: its own concurrency group, so a second dispatch waits for a running one;
    the pins are the workflow's, as every drawing mode's (no job sets its own)."""
    text = REGENERATE.read_text(encoding="utf-8")
    assert "calibrations" in re.search(r"options: \[(.*?)\]", text).group(1)
    group = text[text.index("concurrency:"):text.index("jobs:")]
    assert '"calibrations": "calibrations"' in group
    assert ('calibrate = "false" if from_run or mode in ("numerics-check", "calibrations") '
            'else "true"') in text
    jobs = _jobs(text)
    calibration_jobs = [job for job in jobs if job.startswith("calibrations-")]
    assert len(calibration_jobs) == 4 * 3 + 1
    for job in calibration_jobs:
        # No shipped calibration is restored: each side is evaluated at a given parameter.
        assert "calibration-cache" not in "\n".join(jobs[job]), job


def _gate_script(job: str) -> str:
    """The inline ``python - <<'EOF'`` script of ``job``'s step that checks numpy."""
    lines = _jobs(REGENERATE.read_text(encoding="utf-8"))[job]
    starts = [i for i, ln in enumerate(lines) if ln.strip() == "python - <<'EOF'"]
    for start in starts:
        end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "EOF")
        body = lines[start + 1:end]
        if any('if dispatch != ["X86_V3"]:' in ln for ln in body):
            indent = min(len(ln) - len(ln.lstrip()) for ln in body if ln.strip())
            return "\n".join(ln[indent:] for ln in body) + "\n"
    raise AssertionError(f"{job} has no numpy check")


@pytest.mark.parametrize(("numerics", "refused"), [
    ({"env": dict(CONTRACT), "numpy_dispatch": ["X86_V3"]}, None),
    ({"env": dict(CONTRACT), "numpy_dispatch": []}, "numpy dispatched to []"),
    ({"env": dict(CONTRACT), "numpy_dispatch": ["X86_V3", "X86_V4", "AVX512_ICL"]},
     "numpy dispatched to ['X86_V3', 'X86_V4'"),
    ({"env": {**CONTRACT, "NPY_ENABLE_CPU_FEATURES": "x86_v3"}, "numpy_dispatch": []},
     "are not"),
    ({"env": {**CONTRACT, "NPY_ENABLE_CPU_FEATURES": None}, "numpy_dispatch": ["X86_V3"]},
     "are not"),
    (None, "numpy dispatched to None"),
])
def test_the_merged_ledger_is_committed_only_under_the_pins_with_numpy_at_x86_v3(
    tmp_path, numerics, refused
):
    """Run merge-ledger's gate on a merged ledger: before it, a ledger whose shards all ran
    with numpy on [] (a misspelt pin) or on AVX-512 targets merged and was committed."""
    (tmp_path / "admission").mkdir()
    prov = {"git": {"commit": "c" * 40, "dirty": False}}
    if numerics is not None:
        prov["numerics"] = numerics
    (tmp_path / "admission" / "admission_ledger.json").write_text(
        json.dumps({"provenance": prov}), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in CONTRACT}
    env.update(CONTRACT)
    env["PYTHONPATH"] = str(ROOT / "src")
    env["OUT"] = "admission"  # the merged ledger's folder, as merge-ledger passes it
    proc = subprocess.run([sys.executable, "-"], input=_gate_script("merge-ledger"),
                          text=True, capture_output=True, cwd=tmp_path, env=env, timeout=120)
    if refused is None:
        assert proc.returncode == 0, proc.stderr
    else:
        assert proc.returncode != 0
        assert "not committing" in proc.stderr and refused in proc.stderr, proc.stderr


def test_the_numerics_check_mode_runs_16_jobs_from_an_empty_cache():
    """AT-NUM (docs/ADMISSION_FIX_PREREG.md, section 3.3): 16 parallel jobs, none restoring
    a calibration tarball, each running the probe; then a summary of the pass rule."""
    text = REGENERATE.read_text(encoding="utf-8")
    jobs = _jobs(text)
    body = "\n".join(jobs["numerics-check"])
    replicas = re.search(r"replica: \[([0-9, ]+)\]", body)
    assert replicas and [int(x) for x in replicas.group(1).split(",")] == list(range(1, 17))
    assert "calibration-cache" not in body and "actions/cache" not in body
    assert "RHOB_CALIB_CACHE_DIR: ${{ runner.temp }}/calibration-cold" in body
    assert "scripts/admission_fix/numerics_probe.py probe" in body
    # Only this mode opts in to AT-NUM's calibration-pool seeds, and each row names its job.
    assert 'numerics_probe.py probe --at-num --replica "$REPLICA"' in body
    uses = [ln for ln in text.splitlines() if "--at-num" in ln and not ln.lstrip().startswith("#")]
    assert len(uses) == 1, uses
    summary = "\n".join(jobs["numerics-check-summary"])
    assert "numerics_probe.py summarize" in summary and "--expect-jobs 16" in summary
    assert "numerics-check" in re.search(r"options: \[(.*?)\]", text).group(1)
    # Its own concurrency queue, and no calibrate job (nothing to share).
    assert '"numerics-check": "numerics-check"' in text
    assert ('calibrate = "false" if from_run or mode in ("numerics-check", "calibrations") '
            'else "true"') in text


def test_the_calibrate_job_writes_prints_and_uploads_its_manifest():
    body = "\n".join(_jobs(REGENERATE.read_text(encoding="utf-8"))["calibrate"])
    assert "scripts/warm_calibration_cache.py" in body and "--manifest" in body
    assert "sha256sum" in body
    assert "name: calibration-manifest" in body


def _jobs(text: str) -> dict[str, list[str]]:
    """Each top-level job's lines, keyed by job id (text parsing; see the module docstring)."""
    lines = text.splitlines()
    jobs: dict[str, list[str]] = {}
    current = None
    for line in lines[lines.index("jobs:") + 1:]:
        if line and not line.startswith(" "):
            break
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            current = jobs.setdefault(m.group(1), [])
        elif current is not None:
            current.append(line)
    return jobs


WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))


def test_every_job_of_every_workflow_has_a_timeout():
    """A hung job otherwise holds a runner, and a concurrency slot, for six hours."""
    missing = [
        f"{wf.name}:{job}"
        for wf in WORKFLOWS
        for job, body in _jobs(wf.read_text(encoding="utf-8")).items()
        if not any(re.match(r"^    timeout-minutes:", line) for line in body)
    ]
    assert WORKFLOWS and missing == []


def test_the_calibration_tarball_is_keyed_by_one_shared_action():
    """tests.yml and regenerate.yml must compute the key the same way, so they use the action."""
    for name in ("tests.yml", "regenerate.yml"):
        text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
        assert "uses: ./.github/actions/calibration-cache" in text, name
