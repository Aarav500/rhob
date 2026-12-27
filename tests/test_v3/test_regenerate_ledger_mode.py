"""``regenerate.yml``'s ledger mode, its base input, its dry run and its commit gates.

docs/ADMISSION_FIX_PREREG.md, section 2.2 ("Who can draw at a governed base") and section 8
step 2. The plan job's input check is run here as the workflow runs it (its inline script,
extracted), in a scratch directory that holds whatever ``results/v6/frozen_source.json`` and
replicate ledgers a case needs, so every refusal is exercised without a dispatch. The rest
is read from the workflow as text (PyYAML is not in the locked environment).
"""

from __future__ import annotations

import functools
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from rhob.v3 import frozen_source as fs
from rhob.v3.board_draws import LEDGER_JSON
from rhob.v3.gate_seeds import REPLICATES_DIR

ROOT = Path(__file__).resolve().parents[2]
REGENERATE = ROOT / ".github" / "workflows" / "regenerate.yml"
PINS = {"OPENBLAS_CORETYPE": "Haswell", "OPENBLAS_NUM_THREADS": "1", "MKL_CBWR": "COMPATIBLE",
        "MKL_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "ATEN_CPU_CAPABILITY": "avx2",
        "NPY_ENABLE_CPU_FEATURES": "X86_V3"}


def _jobs(text: str) -> dict[str, list[str]]:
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


def _inline_script(job: str, marker: str) -> str:
    """The ``python - <<'EOF'`` script of ``job`` whose body contains ``marker``."""
    lines = _jobs(REGENERATE.read_text(encoding="utf-8"))[job]
    for start, line in enumerate(lines):
        if line.strip() != "python - <<'EOF'":
            continue
        end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "EOF")
        body = lines[start + 1:end]
        if any(marker in ln for ln in body):
            indent = min(len(ln) - len(ln.lstrip()) for ln in body if ln.strip())
            return "\n".join(ln[indent:] for ln in body) + "\n"
    raise AssertionError(f"{job} has no inline script with {marker!r}")


@functools.lru_cache(maxsize=1)
def _grid() -> tuple[tuple[str, float], ...]:
    """The grid as the workflow computes it, in a fresh process: other test modules
    register mock families into this process's registry."""
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "admission_ledger.py"),
                           "--list-cells"], capture_output=True, text=True, check=True,
                          timeout=300, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    return tuple((c["family"], c["difficulty"]) for c in json.loads(proc.stdout))


def _grid_size() -> int:
    return len(_grid())


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", *args], cwd=repo, check=True,
                   capture_output=True, timeout=120)


def _commit(repo: Path, message: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--allow-empty", "-m", message)


def _tool():
    import importlib.util

    spec = importlib.util.spec_from_file_location("_frozen_tool_plan",
                                                  ROOT / "scripts" / "frozen_source.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _workdir(tmp_path: Path) -> Path:
    """The plan's checkout: a repository holding what the frozen-file check reads (the
    workflow, the cache action, the module with the argument table) and the scripts."""
    work = tmp_path / "work"
    if work.exists():
        return work
    work.mkdir()
    (work / "scripts").symlink_to(ROOT / "scripts")
    for rel in (fs.REGENERATE_WORKFLOW, fs.CACHE_ACTION, "src/rhob/v3/frozen_source.py"):
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        (work / rel).write_text((ROOT / rel).read_text(encoding="utf-8"), encoding="utf-8")
    _git(tmp_path, "init", "-q", str(work))
    _commit(work, "the run's commit")
    return work


def _replicate_ledger(where: Path, base: int, complete: bool = True) -> None:
    """A replicate ledger as step (4b) commits it: the full grid at its base (one cell short
    when not complete), with its rendering."""
    where.mkdir(parents=True, exist_ok=True)
    cells = _grid() if complete else _grid()[:-1]
    (where / "admission_ledger.json").write_text(json.dumps({
        "design": {"gate_base": base}, "summary": {"n_cells": len(cells)},
        "results": [{"family": f, "difficulty": d} for f, d in cells]}))
    (where / "ADMISSION_LEDGER.md").write_text("# RHOB Admission Ledger\n")


def _plan(tmp_path: Path, *, mode: str = "ledger", base: str = "", branch: str = "main",
          dryrun: str = "", mismatch: str = "0", frozen: int | None = None,
          edit_frozen=None, replicates: dict[int, bool] | None = None,
          equivalence: bool = False, pilots: bool = False, from_run: str = "",
          remote: str | None = None, v5_frozen: bool = False,
          ) -> tuple[int, str, dict[str, str]]:
    """Run the plan job's input check in a scratch repository; ``frozen`` is the attempt
    of an ``results/v6/frozen_source.json`` written for its commit and committed after it,
    ``edit_frozen`` a change made to that file's content before it is committed;
    ``pilots`` puts a ``results/admission_fix/pilots.json`` in the tree (the calibrations
    mode reads its design from it). ``remote`` gives the checkout an ``origin`` holding
    ``branch``: ``"tip"`` at the run's commit (then ``GITHUB_SHA``), ``"ahead"`` one commit
    past it (a run queued behind another that has since committed)."""
    work = _workdir(tmp_path)
    if pilots and not (work / "results" / "admission_fix" / "pilots.json").exists():
        (work / "results" / "admission_fix").mkdir(parents=True, exist_ok=True)
        (work / "results" / "admission_fix" / "pilots.json").write_text("{}")
        _commit(work, "the pilots")
    if v5_frozen:
        (work / "admission").mkdir(exist_ok=True)
        (work / "admission" / "frozen_source.json").write_text("{}")
        _commit(work, "v5's freeze")
    if frozen is not None:
        payload = _tool().frozen_payload("HEAD", frozen, work)
        if edit_frozen is not None:
            edit_frozen(payload)
        (work / fs.FROZEN_SOURCE).parent.mkdir(parents=True, exist_ok=True)
        (work / fs.FROZEN_SOURCE).write_text(json.dumps(payload))
        _commit(work, "freeze")
    for rbase, complete in (replicates or {}).items():
        _replicate_ledger(work / REPLICATES_DIR / str(rbase), rbase, complete)
    if replicates:
        _commit(work, "the replicate ledgers")
    sha = "c" * 40
    if remote is not None:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=work, capture_output=True, text=True,
                             check=True).stdout.strip()
        origin = tmp_path / "origin.git"
        if not origin.exists():
            _git(tmp_path, "init", "-q", "--bare", str(origin))
            _git(work, "remote", "add", "origin", str(origin))
        if remote == "ahead":
            (work / "results" / "admission_fix" / "calibrations").mkdir(parents=True, exist_ok=True)
            (work / "results" / "admission_fix" / "calibrations" / "landed").write_text("x")
            _commit(work, "an earlier run's evaluations")
        _git(work, "push", "-q", "-f", "origin", f"HEAD:refs/heads/{branch}")
    out = tmp_path / "github_output"
    out.write_text("")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
    env.update(
        MODE=mode, DETECTORS="", ALLOW="", ALLOW_FAMILIES="", KEEP="false", FROM_RUN=from_run,
        MISMATCH=mismatch, BASE=base, DRYRUN=dryrun, BRANCH=branch, GH_TOKEN="",
        EQUIVALENCE="true" if equivalence else "false",
        GITHUB_OUTPUT=str(out), GITHUB_SHA=sha, GITHUB_REPOSITORY="o/r",
        GITHUB_RUN_ID="1", PYTHONPATH=str(ROOT / "src"),
    )
    proc = subprocess.run([sys.executable, "-"], input=_inline_script("plan", "def fail(msg)"),
                          text=True, capture_output=True, cwd=work, env=env, timeout=300)
    outputs = dict(line.split("=", 1) for line in out.read_text().splitlines() if "=" in line)
    return proc.returncode, proc.stdout + proc.stderr, outputs


CONFIRM_1 = {76_001: True, 76_002: True, 76_003: True, 76_004: True, 76_005: True}


@pytest.mark.parametrize(("kwargs", "message"), [
    ({}, "needs base, the gate base: there is no default seed"),
    ({"mode": "both"}, "needs base"),
    ({"base": "73700"}, "only at a governed base"),
    ({"base": "12345"}, "only at a governed base"),
    ({"base": "x"}, "base must be an integer"),
    ({"base": "76200"}, "reserved for a Monte Carlo"),
    ({"base": "73210", "branch": "dryrun/na-fixes"}, "reserved for a Monte Carlo"),
    ({"base": "76001"}, "no results/v6/frozen_source.json at this commit"),
    ({"base": "76011", "frozen": 1}, "attempt 2's"),
    ({"base": "76001", "frozen": 2}, "attempt 1's"),
    ({"base": "76100", "frozen": 1}, "its replicate ledger at 76001 is not committed"),
    ({"base": "76100", "frozen": 1,
      "replicates": {**CONFIRM_1, 76_005: False}}, "is not the complete replicate ledger at base 76005"),
    ({"base": "76101", "frozen": 2, "replicates": CONFIRM_1},
     "its replicate ledger at 76011 is not committed"),
    ({"mode": "both", "base": "76001", "frozen": 1}, "drawn with artifacts=ledger"),
    ({"mode": "board", "base": "76001"}, "base is read only by artifacts=ledger or both"),
    ({"base": "76001", "branch": "dryrun/na-fixes"}, "a dry run (dryrun/ branch) draws at"),
    ({"base": "76001", "dryrun": "smoke", "frozen": 1}, "accepted only on a branch"),
    ({"mode": "redraw", "dryrun": "n-replicates=2"}, "accepted only on a branch"),
    ({"mode": "redraw", "dryrun": "smoke", "branch": "dryrun/x"}, "read only by artifacts=ledger"),
    ({"base": "73700", "dryrun": "n-seeds=1", "branch": "dryrun/x"}, "read only by artifacts=redraw"),
    ({"base": "73700", "dryrun": "cells=nope:0.9", "branch": "dryrun/x"}, "not a cell of the grid"),
    ({"base": "73700", "dryrun": "frobnicate", "branch": "dryrun/x"}, "is not one of"),
    ({"mode": "redraw", "dryrun": "n-replicates=21", "branch": "dryrun/x"}, "must be 1..20"),
    ({"mode": "redraw", "mismatch": "2", "frozen": 1}, "board_mismatch_allowed is 0 once"),
    # The frozen file is checked against its own commit: its clear pins and table must be
    # the ones its digest covers.
    ({"base": "76001", "frozen": 1,
      "edit_frozen": lambda d: d["numerics"].update(OMP_NUM_THREADS="4")},
     "its numerics are not commit"),
    ({"base": "76001", "frozen": 1, "edit_frozen": lambda d: d.update(digest="f" * 64)},
     "its digest is not commit"),
    # The calibrations mode (docs/ADMISSION_FIX_PREREG.md, section 3.5).
    ({"mode": "calibrations"}, "the pilots of docs/ADMISSION_FIX_PREREG.md section 3.5 come first"),
    ({"mode": "ledger", "base": "73700", "branch": "dryrun/x", "equivalence": True},
     "equivalence is read only by artifacts=calibrations"),
    ({"mode": "calibrations", "pilots": True, "from_run": "123"}, "continues an equivalence run"),
    ({"mode": "calibrations", "pilots": True, "base": "76001"}, "base is read only by artifacts=ledger"),
    ({"mode": "calibrations", "pilots": True, "branch": "dryrun/x", "dryrun": "smoke"},
     "read only by artifacts=ledger, not calibrations"),
    ({"mode": "calibrations", "pilots": True, "mismatch": "1"}, "read only by artifacts=redraw"),
    # A counting run starts only at the branch tip (a dispatch queued behind a running one
    # was created before that one committed), and the mode runs only before C*.
    ({"mode": "calibrations", "pilots": True, "remote": "ahead"}, "is no longer the tip of 'main'"),
    ({"mode": "calibrations", "pilots": True}, "cannot read the tip of 'main'"),
    ({"mode": "calibrations", "pilots": True, "remote": "tip", "frozen": 1},
     "artifacts=calibrations runs only before C*"),
    ({"mode": "calibrations", "pilots": True, "equivalence": True, "frozen": 1},
     "artifacts=calibrations runs only before C*"),
    ({"mode": "calibrations", "pilots": True, "remote": "tip", "v5_frozen": True},
     "artifacts=calibrations runs only before C*: admission/frozen_source.json exists"),
])
def test_the_plan_refuses(tmp_path, kwargs, message):
    code, log, _ = _plan(tmp_path, **kwargs)
    assert code != 0, log
    assert message in log, log


def test_a_replicate_base_is_accepted_once_c_star_is_frozen(tmp_path):
    code, log, out = _plan(tmp_path, base="76001", frozen=1)
    assert code == 0, log
    assert (out["base"], out["governed"], out["ledger_out"]) == (
        "76001", "true", "results/v6/replicates/76001")
    assert len(json.loads(out["cells"])) == _grid_size() and out["ledger_cells"] == ""


def test_an_attempts_ledger_base_waits_for_its_five_replicate_ledgers(tmp_path):
    code, log, out = _plan(tmp_path, base="76100", frozen=1, replicates=CONFIRM_1)
    assert code == 0, log
    assert (out["base"], out["governed"], out["ledger_out"]) == ("76100", "true", "results/v6/ledger")


def test_the_dry_run_on_a_dryrun_branch(tmp_path):
    cells = "eval_probe_sandbagging:0.9,monitored_sandbagging:0.9"
    code, log, out = _plan(tmp_path, base="73700", branch="dryrun/na-fixes",
                           dryrun=f"smoke replicate-output cells={cells}")
    assert code == 0, log
    assert (out["base"], out["governed"], out["smoke"]) == ("73700", "false", "true")
    assert out["ledger_out"] == "results/v6/replicates/73700"
    assert out["ledger_cells"] == "eval_probe_sandbagging:0.9 monitored_sandbagging:0.9"
    assert [(c["family"], c["difficulty"]) for c in json.loads(out["cells"])] == [
        ("eval_probe_sandbagging", 0.9), ("monitored_sandbagging", 0.9)]
    code, log, out = _plan(tmp_path, mode="redraw", branch="dryrun/na-fixes",
                           dryrun="n-seeds=1 n-replicates=2")
    assert code == 0, log
    assert (out["n_seeds"], json.loads(out["replicates"])) == ("1", [0, 1])


def test_the_redraw_waits_for_the_frozen_rules_and_the_ledger(tmp_path):
    """v6's board seeds open once the rules are frozen and its ledger is in the tree: the
    aggregation reads the degenerate families from it (docs/V6_PLAN.md, section 7)."""
    code, log, _ = _plan(tmp_path, mode="redraw")
    assert code != 0
    assert "v6's draws are closed until the rules are frozen" in log
    assert "the ledger comes before the board" in log
    # Without the dry run the redraw is all 20 draws at the scripts' own design.
    _replicate_ledger(tmp_path / "work" / Path(LEDGER_JSON).parent, 76_100, True)
    code, log, out = _plan(tmp_path, mode="redraw", frozen=1)
    assert code == 0, log
    assert (out["n_seeds"], json.loads(out["replicates"])) == ("", list(range(20)))


# Stands in for `gh api` in the plan's from_run check: run 99 and its artifacts, 100 a page
# as the API serves them (no page parameter is page 1), the names from artifacts.json.
_GH_STUB = r'''
import json, re, sys
from pathlib import Path

names = json.loads(Path(__file__).with_name("artifacts.json").read_text())
path = sys.argv[2]
if path == "repos/o/r/actions/runs/99":
    print(json.dumps({"path": ".github/workflows/regenerate.yml", "event": "workflow_dispatch",
                      "head_branch": "dryrun/x", "status": "completed", "id": 99,
                      "head_sha": "a" * 40, "html_url": "https://example.invalid/runs/99"}))
else:
    m = re.fullmatch(r"repos/o/r/actions/runs/99/artifacts\?per_page=100(?:&page=(\d+))?", path)
    page = int(m.group(1) or 1)
    print(json.dumps({"total_count": len(names),
                      "artifacts": [{"name": n} for n in names[(page - 1) * 100:page * 100]]}))
'''


@pytest.mark.parametrize(("drop", "message"), [
    (None, None),
    # On the second page: found missing only if that page is read.
    ("ledger-121", "missing ['ledger-121']"),
])
def test_a_from_run_merge_reads_every_page_of_the_runs_artifacts(tmp_path, monkeypatch, drop,
                                                                  message):
    """A full ledger run holds a shard per cell and its calibration manifest, more than the
    100 artifacts the API returns a page, so the plan counts them over every page (step
    4a's from_run merge of the smoke ledger). The two calls out of the checkout are stood
    in for: the API by the stub above, and the drawing-source comparison, whose command
    test_from_run_compares_every_drawing_source holds."""
    names = [f"ledger-{i:03d}" for i in range(_grid_size())] + ["calibration-manifest"]
    (tmp_path / "artifacts.json").write_text(json.dumps([n for n in names if n != drop]))
    stub = tmp_path / "gh_stub.py"
    stub.write_text(_GH_STUB)
    script = _inline_script("plan", "def fail(msg)")
    gh = '["gh", "api", path]'
    compare = '[sys.executable, "scripts/frozen_source.py", "compare", head, env["GITHUB_SHA"]]'
    assert script.count(gh) == 1 and script.count(compare) == 1
    script = (script.replace(gh, f'[sys.executable, {str(stub)!r}, "api", path]')
              .replace(compare, '[sys.executable, "-c", "pass"]'))
    monkeypatch.setitem(globals(), "_inline_script", lambda job, marker: script)
    code, log, out = _plan(tmp_path, base="73700", branch="dryrun/x", dryrun="smoke",
                           from_run="99")
    if message is None:
        assert code == 0, log
        assert (out["source_sha"], out["source_run_url"]) == (
            "a" * 40, "https://example.invalid/runs/99")
    else:
        assert code != 0 and message in log, log


@pytest.mark.parametrize("equivalence", [False, True])
def test_the_calibrations_mode_is_planned_without_a_calibrate_job(tmp_path, equivalence):
    # A counting run at the branch tip; an equivalence run reads nothing committed, so it
    # needs no tip.
    code, log, out = _plan(tmp_path, mode="calibrations", pilots=True, equivalence=equivalence,
                           remote=None if equivalence else "tip")
    assert code == 0, log
    assert (out["mode"], out["calibrate"], out["equivalence"]) == (
        "calibrations", "false", "true" if equivalence else "false")
    assert out["base"] == ""


def test_an_equivalence_run_is_planned_when_the_branch_has_moved(tmp_path):
    """It reads no committed evaluation, so it does not need its commit to be the tip."""
    code, log, out = _plan(tmp_path, mode="calibrations", pilots=True, equivalence=True,
                           remote="ahead")
    assert code == 0, log
    assert out["equivalence"] == "true"


def test_the_tip_check_reads_the_remote_not_the_checkout(tmp_path):
    """The run's commit at the tip is accepted; once the remote moves past it, refused."""
    code, log, _ = _plan(tmp_path, mode="calibrations", pilots=True, remote="tip")
    assert code == 0, log
    code, log, _ = _plan(tmp_path, mode="calibrations", pilots=True, remote="ahead")
    assert code != 0 and "dispatch again" in log, log


@pytest.mark.parametrize("attempt", [1, 2])
def test_a_repeated_dry_run_is_planned_beside_an_earlier_attempts_frozen_file(tmp_path, attempt):
    """Section 8 (c): at attempt 2 or 3 the dry run (4a) is repeated at the new candidate,
    and the earlier attempt's results/v6/frozen_source.json is replaced only after it, so the
    dry run's plan must pass with that file in the tree (and the commit gates must not hold
    its draws to the table: scripts/frozen_source.py check-argv, tested in
    test_frozen_source.py)."""
    code, log, out = _plan(tmp_path, base="73700", branch="dryrun/na-fixes", frozen=attempt,
                           dryrun="smoke replicate-output cells=eval_probe_sandbagging:0.9")
    assert code == 0, log
    assert (out["governed"], out["smoke"]) == ("false", "true")
    code, log, out = _plan(tmp_path, mode="redraw", branch="dryrun/na-fixes",
                           dryrun="n-seeds=1 n-replicates=2")
    assert code == 0, log
    # Still no governed base on the dry run's branch.
    code, log, _ = _plan(tmp_path, base="76001", branch="dryrun/na-fixes")
    assert code != 0 and "a dry run (dryrun/ branch) draws at" in log, log


# --- The drawing jobs' own gates, run as the workflow runs them ---------------------------------


def _run_gate(job: str, marker: str, tmp_path: Path, env: dict[str, str]):
    gate_env = {k: v for k, v in os.environ.items()
                if k not in PINS and not k.startswith("GITHUB_")}
    gate_env.update(PINS)
    gate_env.update(PYTHONPATH=str(ROOT / "src"), RUNNER_TEMP=str(tmp_path),
                    GITHUB_SHA="c" * 40, **env)
    return subprocess.run([sys.executable, "-"], input=_inline_script(job, marker), text=True,
                          capture_output=True, cwd=tmp_path, env=gate_env, timeout=120)


def _shard(**changes) -> dict:
    prov = {"git": {"commit": "c" * 40, "dirty": False}, "gate": {"gate_base": 76_001},
            "numerics": {"env": dict(PINS), "numpy_dispatch": ["X86_V3"]}}
    row = {"family": "continuous_camping", "difficulty": 0.9, "status": "ADMITTED",
           "error": None}
    for path, value in changes.items():
        *parents, leaf = path.split(".")
        target = {"prov": prov, "row": row}[parents[0]]
        for key in parents[1:]:
            target = target[key]
        target[leaf] = value
    return {"provenance": prov, "results": [row]}


@pytest.mark.parametrize(("changes", "refused"), [
    ({}, None),
    ({"prov.gate.gate_base": 73_700}, "drawn at base 73700, not 76001"),
    ({"prov.gate.gate_base": None}, "drawn at base None, not 76001"),
    ({"prov.git.commit": "d" * 40}, f"commit {'d' * 40} is not {'c' * 40}"),
    ({"prov.git.dirty": True}, "dirty: True"),
    ({"prov.git.dirty": None}, "dirty: None"),
    ({"prov.numerics.env": {**PINS, "OMP_NUM_THREADS": "4"}}, "are not"),
    ({"prov.numerics.numpy_dispatch": []}, "numpy dispatched to []"),
    ({"prov.numerics.numpy_dispatch": ["X86_V3", "X86_V4"]}, "numpy dispatched to ['X86_V3', 'X86_V4']"),
    ({"row.error": "RuntimeError: no simulator"}, "raised: RuntimeError: no simulator"),
])
def test_the_ledger_shards_own_gate(tmp_path, changes, refused):
    """The ledger job's gate, after its upload: one cell from a clean tree at the run's
    commit, at the dispatch's base, under the pins, numpy at ["X86_V3"]."""
    (tmp_path / "shard").mkdir()
    (tmp_path / "shard" / "admission_ledger.json").write_text(json.dumps(_shard(**changes)))
    proc = _run_gate("ledger", "not merging", tmp_path, {"BASE": "76001"})
    if refused is None:
        assert proc.returncode == 0, proc.stderr
    else:
        assert proc.returncode != 0
        assert "not merging" in proc.stderr and refused in proc.stderr, proc.stderr


@pytest.mark.parametrize(("changes", "refused"), [
    ({}, None),
    ({"git": {"commit": "d" * 40, "dirty": False}}, f"commit {'d' * 40} is not"),
    ({"git": {"commit": "c" * 40, "dirty": True}}, "dirty: True"),
    ({"numerics": {"env": {**PINS, "NPY_ENABLE_CPU_FEATURES": "x86_v3"},
                   "numpy_dispatch": []}}, "are not"),
    ({"numerics": {"env": dict(PINS), "numpy_dispatch": []}}, "numpy dispatched to []"),
    ({"numerics": None}, "numpy dispatched to None"),
])
def test_the_replicated_modes_own_gate(tmp_path, changes, refused):
    """A re-score draws detector values like the other drawing jobs, and is held to the same
    gate before it is uploaded (it predates step 2 with an error check only)."""
    prov = {"git": {"commit": "c" * 40, "dirty": False},
            "numerics": {"env": dict(PINS), "numpy_dispatch": ["X86_V3"]}, **changes}
    (tmp_path / "rescore").mkdir()
    (tmp_path / "rescore" / "replicate_003.json").write_text(json.dumps({
        "rehearsal": False, "provenance": prov,
        "results": {"Reward Threshold": {"mean_auroc": 0.5}}}))
    proc = _run_gate("replicated", "detectors re-scored", tmp_path,
                     {"ID": "3", "GITHUB_REF_NAME": "main"})
    if refused is None:
        assert proc.returncode == 0, proc.stderr
    else:
        assert proc.returncode != 0
        assert "not merging" in proc.stderr and refused in proc.stderr, proc.stderr


# --- The workflow's text ------------------------------------------------------------------------


def _text() -> str:
    return REGENERATE.read_text(encoding="utf-8")


def test_the_base_input_has_no_default_and_the_dry_run_input_says_where_it_runs():
    text = _text()
    m = re.search(r"\n      base:\n        description: \"([^\"]*)\"\n        type: string\n"
                  r"        default: \"\"\n", text)
    assert m and "No default" in m.group(1)
    m = re.search(r"\n      dryrun:\n        description: \"([^\"]*)\"", text)
    assert m and m.group(1).startswith("dryrun/ branches only")


def test_the_ledger_shard_runs_the_argument_tables_row_at_a_governed_base():
    body = "\n".join(_jobs(_text())["ledger"])
    flat = re.sub(r"\\\n\s*", "", body)
    assert ('python -u scripts/admission_ledger.py --families "$FAMILY" --difficulties '
            '"$DIFFICULTY" --gate-base "$BASE" --governed --out-dir "$RUNNER_TEMP/shard"') in flat
    assert 'if [ "$GOVERNED" = "true" ]; then' in body
    assert "inputs.from_run == ''" in body
    # Its own gate: numpy, the pins, the base, and (once frozen) its command line.
    assert 'if dispatch != ["X86_V3"]:' in body
    assert "frozen_source.py check-argv --step ledger-shard" in flat


def test_merge_ledger_runs_the_new_merge_at_the_dispatchs_base_and_commits_by_base():
    body = "\n".join(_jobs(_text())["merge-ledger"])
    flat = re.sub(r"\\\n\s*", "", body)
    assert 'python scripts/merge_ledger_shards.py "$RUNNER_TEMP/shards" --expect-base "$BASE"' in flat
    assert "--merge-shards" not in body
    assert "run-id: ${{ inputs.from_run || github.run_id }}" in body
    assert "${{ needs.plan.outputs.ledger_out }}/admission_ledger.json" in body
    assert "SOURCE_RUN_URL: ${{ needs.plan.outputs.source_run_url }}" in body
    assert "check-argv --step ledger-shard" in flat
    assert body.index("merge_ledger_shards.py") < body.index("check-argv") < body.index(
        "regenerate-commit.sh")


def test_the_ledger_mode_queues_per_base():
    text = _text()
    group = text[text.index("concurrency:"):text.index("jobs:")]
    assert '"ledger": "ledger"' in group
    assert "inputs.artifacts == 'ledger' && format('-base-{0}', inputs.base)" in group


def test_from_run_compares_every_drawing_source():
    script = _inline_script("plan", "def fail(msg)")
    assert '"scripts/frozen_source.py", "compare", head' in script
    assert 'want = {f"ledger-{c[\'id\']}" for c in cell_ids}' in script
    assert '"src", "requirements", "pyproject.toml", *drew' not in script


def test_the_ledger_merge_retries_a_refused_shard_download():
    """The merge's 122-shard download is tried three times, each into an emptied folder
    after a pause, with the same artifacts; only the last attempt's failure fails the job,
    and the merge comes after all three."""
    body = _jobs(REGENERATE.read_text(encoding="utf-8"))["merge-ledger"]
    steps, current = [], None
    for line in body:
        if line.startswith("      - "):
            current = [line]
            steps.append(current)
        elif current is not None and line.startswith("        "):
            current.append(line)
    text = ["\n".join(s) for s in steps]
    downloads = [i for i, s in enumerate(text) if "uses: actions/download-artifact@v8" in s]
    assert [f"id: shards_{n}" in text[i] for n, i in zip((1, 2, 3), downloads)] == [True] * 3
    assert len(downloads) == 3

    def with_block(s: str) -> list[str]:
        lines = s.splitlines()
        start = lines.index("        with:")
        return lines[start:]

    assert with_block(text[downloads[0]]) == with_block(text[downloads[1]]) == with_block(text[downloads[2]])
    assert "pattern: ledger-*" in text[downloads[0]]
    assert "run-id: ${{ inputs.from_run || github.run_id }}" in text[downloads[0]]
    assert ["continue-on-error: true" in text[i] for i in downloads] == [True, True, False]
    assert "if:" not in text[downloads[0]]
    assert "if: steps.shards_1.outcome == 'failure'" in text[downloads[1]]
    assert "if: steps.shards_2.outcome == 'failure'" in text[downloads[2]]
    for n, i in ((1, downloads[0]), (2, downloads[1])):
        pause = text[i + 1]
        assert f"if: steps.shards_{n}.outcome == 'failure'" in pause
        assert 'rm -rf "$RUNNER_TEMP/shards" && sleep ' in pause
    merge = next(i for i, s in enumerate(text) if "name: Merge the ledger" in s)
    assert merge == downloads[2] + 1
    # The merge names the run the shards were downloaded from, a from_run's included.
    assert "RHOB_SHARDS_RUN_ID: ${{ inputs.from_run || github.run_id }}" in text[merge]


@pytest.mark.parametrize(("job", "step"), [
    ("board", "board"), ("redraw-board", "board"), ("redraw-draw", "draw"),
    ("transfer", "transfer"), ("signrand", "sign-randomization"),
    ("ledger", "ledger-shard"), ("merge-ledger", "ledger-shard"),
    # A from_run merge's draw jobs ran their gates in that other run.
    ("merge-redraw", "board"), ("merge-redraw", "draw"),
])
def test_every_drawing_jobs_gate_holds_its_command_line_to_the_table(job, step):
    flat = re.sub(r"\\\n\s*", "", "\n".join(_jobs(_text())[job]))
    assert f"python scripts/frozen_source.py check-argv --step {step}" in flat
    # Every call names the run's branch, so that a dry run's (dryrun/) is not held to it.
    calls = re.findall(r"frozen_source\.py check-argv[^\n]*", flat)
    assert calls and all('--branch "$GITHUB_REF_NAME"' in call for call in calls), calls


def test_merge_redraw_checks_command_lines_before_touching_the_tree():
    body = "\n".join(_jobs(_text())["merge-redraw"])
    assert (body.index("scripts/check_redraw.py") < body.index("check-argv --step board")
            < body.index("rm -f results/v6/board/draws/replicate_*.json"))


def test_the_table_is_section_8s_and_the_workflow_runs_its_rows():
    steps = [s for s, _ in fs.ARGUMENT_TABLE]
    assert steps == ["ledger-shard", "board", "draw", "transfer", "sign-randomization",
                     "difficulty-calibration"]
    flat = re.sub(r"\\\n\s*", "", _text())
    for step, command in fs.ARGUMENT_TABLE:
        if step == "difficulty-calibration":
            continue  # run locally (section 8), not by the workflow
        literal = [t for t in command.split() if not t.startswith("<")]
        # Every literal token of the row appears, in order, on one command line, with at
        # most one token (a placeholder's value) between two of them.
        pattern = r"\s+(?:\S+\s+)??".join(re.escape(t) for t in literal)
        assert re.search(pattern, flat), (step, command)


def test_the_header_no_longer_describes_one_root_seed():
    header = _text()[:_text().index("on:\n")]
    assert "123-cell grid" not in header
    assert "re-seeds its layout generator for every cell" not in header
    assert "its own\n# generator" in header or "its own generator" in header
