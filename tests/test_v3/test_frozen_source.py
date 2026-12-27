"""The drawing-source digest, ``results/v6/frozen_source.json`` and ``--governed``'s checks.

docs/ADMISSION_FIX_PREREG.md, section 8 ("Drawing sources", "The drawing-source digest",
the argument table) and section 2.2 ("Who can draw at a governed base"). The digest and
the checks are exercised in a scratch git repository built here, so no test depends on
``results/v6/frozen_source.json`` existing (it is committed only after C*) and none draws
anything.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

from rhob.v3 import frozen_source as fs
from rhob.v3.gate_seeds import REPLICATES_DIR

ROOT = Path(__file__).resolve().parents[2]


def _load_tool(name: str = "_frozen_tool"):
    """``scripts/frozen_source.py``: the writer and the commit gates' argv check, which are
    not drawing sources."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "frozen_source.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = _load_tool("_frozen_tool_module")

PINS = {"OPENBLAS_CORETYPE": "Haswell", "OPENBLAS_NUM_THREADS": "1", "MKL_CBWR": "COMPATIBLE",
        "MKL_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "ATEN_CPU_CAPABILITY": "avx2",
        "NPY_ENABLE_CPU_FEATURES": "X86_V3"}

WORKFLOW = """name: regenerate artifacts

on:
  workflow_dispatch:

# the pins
env:
  OPENBLAS_CORETYPE: Haswell
  OPENBLAS_NUM_THREADS: "1"
  MKL_CBWR: COMPATIBLE
  MKL_NUM_THREADS: "1"
  OMP_NUM_THREADS: "1"
  ATEN_CPU_CAPABILITY: avx2
  NPY_ENABLE_CPU_FEATURES: X86_V3

jobs:
  board:
    runs-on: ubuntu-24.04
    steps:
      - run: echo board
"""

ACTION = """name: cache
runs:
  using: composite
  steps:
    - run: |
        numerics=$(for v in OPENBLAS_CORETYPE OPENBLAS_NUM_THREADS MKL_CBWR MKL_NUM_THREADS \\
          OMP_NUM_THREADS ATEN_CPU_CAPABILITY NPY_ENABLE_CPU_FEATURES; do
          printf '%s=%s\\n' "$v" "${!v-unset}"; done)
"""

LEDGER_ARGV = ["scripts/admission_ledger.py", "--families", "continuous_camping",
               "--difficulties", "0.9", "--gate-base", "76001", "--governed",
               "--out-dir", "/tmp/shard"]


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                           "-c", "commit.gpgsign=false", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout


def _commit(repo: Path, message: str = "c") -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD").strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository with every kind of drawing source and a few files that are not."""
    r = tmp_path / "repo"
    files = {
        ".github/workflows/regenerate.yml": WORKFLOW,
        ".github/actions/calibration-cache/action.yml": ACTION,
        "src/rhob/v3/frozen_source.py": (ROOT / "src/rhob/v3/frozen_source.py").read_text(),
        "src/rhob/v3/family.py": "X = 1\n",
        "requirements/lock.txt": "numpy==2.5.4\n",
        "pyproject.toml": "[project]\nname = 'rhob'\n",
        "external/hvta/README.md": "hvta\n",
        "scripts/admission_ledger.py": "# draws\n",
        "scripts/check_redraw.py": "# checks\n",
        "scripts/merge_ledger_shards.py": "# merges\n",
        "docs/notes.md": "notes\n",
        "tests/test_x.py": "def test(): pass\n",
    }
    for rel, text in files.items():
        path = r / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(r.parent, "init", "-q", str(r))
    _commit(r, "initial")
    return r


def _freeze(repo: Path, attempt: int = 1) -> dict:
    payload = TOOL.frozen_payload("HEAD", attempt, repo)
    path = repo / fs.FROZEN_SOURCE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _commit(repo, "freeze")
    return payload


# --- the digest ---------------------------------------------------------------------------


def test_the_digest_is_the_documents_definition(repo):
    tree = subprocess.run(["git", "ls-tree", "-r", "HEAD", "--", *fs.DRAWING_SOURCE_PATHS],
                          cwd=repo, check=True, capture_output=True).stdout
    lines = ["numerics", *(f"{k}={v}" for k, v in PINS.items()), "cache-key-names",
             " ".join(PINS), "arguments",
             *(f"{step}\t{command}" for step, command in fs.ARGUMENT_TABLE)]
    want = hashlib.sha256(tree + "".join(f"{ln}\n" for ln in lines).encode()).hexdigest()
    assert fs.drawing_source_digest("HEAD", repo) == want
    # The non-drawing files are not in the ls-tree part.
    assert b"check_redraw" not in tree and b"docs/" not in tree and b"tests/" not in tree


@pytest.mark.parametrize(("rel", "edit", "changes"), [
    ("src/rhob/v3/family.py", lambda t: t + "Y = 2\n", True),
    ("requirements/lock.txt", lambda t: "numpy==2.5.5\n", True),
    ("pyproject.toml", lambda t: t + "# c\n", True),
    ("external/hvta/README.md", lambda t: t + "x\n", True),
    ("scripts/admission_ledger.py", lambda t: t + "# more\n", True),
    ("scripts/admission_fix/precision_calibration.py", lambda t: "# new\n", True),
    # A pin is a drawing source; any other line of the workflow is not.
    (".github/workflows/regenerate.yml",
     lambda t: t.replace("NPY_ENABLE_CPU_FEATURES: X86_V3", "NPY_ENABLE_CPU_FEATURES: x86_v3"),
     True),
    (".github/workflows/regenerate.yml", lambda t: t.replace("echo board", "echo b2"), False),
    (".github/actions/calibration-cache/action.yml",
     lambda t: t.replace(" NPY_ENABLE_CPU_FEATURES;", ";"), True),
    (".github/actions/calibration-cache/action.yml", lambda t: t.replace("cache", "c2"), False),
    # An argument is a drawing source: the table lives in a drawing source too.
    ("src/rhob/v3/frozen_source.py", lambda t: t.replace("--n-trials 5", "--n-trials 6"), True),
    ("scripts/check_redraw.py", lambda t: t + "# fix\n", False),
    ("scripts/merge_ledger_shards.py", lambda t: t + "# fix\n", False),
    ("docs/notes.md", lambda t: t + "more\n", False),
    ("tests/test_x.py", lambda t: t + "# more\n", False),
])
def test_what_moves_the_digest(repo, rel, edit, changes):
    before = fs.drawing_source_digest("HEAD", repo)
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(edit(path.read_text() if path.exists() else ""), encoding="utf-8")
    _commit(repo)
    assert (fs.drawing_source_digest("HEAD", repo) != before) is changes


def test_the_argument_table_is_read_from_the_commit_not_the_running_code(repo):
    old = _git(repo, "rev-parse", "HEAD").strip()
    path = repo / "src/rhob/v3/frozen_source.py"
    path.write_text(path.read_text().replace("--n-trials 5", "--n-trials 6"))
    new = _commit(repo)
    assert dict(fs.digest_parts(old, repo)["arguments"])["transfer"].endswith("--n-trials 5 --out <out>")
    assert dict(fs.digest_parts(new, repo)["arguments"])["transfer"].endswith("--n-trials 6 --out <out>")


def test_the_real_workflows_parts_read(tmp_path):
    """The repository's own regenerate.yml and action parse into the seven pins."""
    env = fs.workflow_env((ROOT / fs.REGENERATE_WORKFLOW).read_text())
    assert dict(env) == PINS and [k for k, _ in env] == list(PINS)
    assert fs.cache_key_names((ROOT / fs.CACHE_ACTION).read_text()) == list(PINS)
    assert fs.argument_table_in((ROOT / "src/rhob/v3/frozen_source.py").read_text()) == list(
        fs.ARGUMENT_TABLE)


# --- results/v6/frozen_source.json -----------------------------------------------------------


def test_the_frozen_file_round_trips_and_is_checked_against_its_commit(repo):
    payload = _freeze(repo)
    assert payload["schema"] == "rhob.frozen_source/1"
    assert payload["attempt"] == 1
    assert payload["numerics"] == PINS
    assert payload["cache_key_names"] == list(PINS)
    assert [r["step"] for r in payload["arguments"]] == [s for s, _ in fs.ARGUMENT_TABLE]
    assert payload["drawing_source_paths"] == list(fs.DRAWING_SOURCE_PATHS)
    assert fs.check_frozen(repo / fs.FROZEN_SOURCE, repo)["digest"] == payload["digest"]
    # Committing the file alone moves nothing: admission/ is not a drawing source.
    assert fs.drawing_source_digest("HEAD", repo) == payload["digest"]


@pytest.mark.parametrize(("mutate", "message"), [
    (lambda d: d.update(schema="rhob.frozen_source/2"), "schema"),
    (lambda d: d.update(attempt=4), "attempt"),
    (lambda d: d.update(commit="abc"), "commit"),
    (lambda d: d.update(digest="0" * 63), "digest"),
    (lambda d: d["drawing_source_paths"].pop(), "drawing_source_paths"),
    (lambda d: d.update(numerics=[["A", "B"]]), "numerics"),
    (lambda d: d["arguments"].reverse(), "arguments"),
])
def test_a_malformed_frozen_file_is_refused(repo, mutate, message):
    payload = _freeze(repo)
    mutate(payload)
    path = repo / fs.FROZEN_SOURCE
    path.write_text(json.dumps(payload))
    with pytest.raises(fs.FrozenSourceError, match=message):
        fs.load_frozen(path)


def test_a_frozen_file_whose_digest_or_pins_are_not_its_commits_is_refused(repo):
    payload = _freeze(repo)
    path = repo / fs.FROZEN_SOURCE
    path.write_text(json.dumps({**payload, "digest": "f" * 64}))
    with pytest.raises(fs.FrozenSourceError, match="digest is not commit"):
        fs.check_frozen(path, repo)
    path.write_text(json.dumps({**payload, "numerics": {**PINS, "MKL_CBWR": "AUTO"}}))
    with pytest.raises(fs.FrozenSourceError, match="numerics are not commit"):
        fs.check_frozen(path, repo)



# --- command lines against the table ----------------------------------------------------------


ARGV_CASES = [
    ("ledger-shard", LEDGER_ARGV, 76_001, True),
    ("ledger-shard", LEDGER_ARGV, None, True),
    ("ledger-shard", LEDGER_ARGV, 76_002, False),              # not this run's base
    ("ledger-shard", [*LEDGER_ARGV[:6], "73700", *LEDGER_ARGV[7:]], None, False),  # not governed
    ("ledger-shard", [*LEDGER_ARGV[:6], "76011", *LEDGER_ARGV[7:]], None, False),  # attempt 2's
    ("ledger-shard", [a for a in LEDGER_ARGV if a != "--governed"], None, False),
    ("ledger-shard", [*LEDGER_ARGV, "--min-seeds-per-layout", "4"], None, False),
    ("ledger-shard", [LEDGER_ARGV[0], *LEDGER_ARGV[3:5], *LEDGER_ARGV[1:3], *LEDGER_ARGV[5:]],
     None, False),                                            # reordered
    ("ledger-shard", [*LEDGER_ARGV[:4], "--governed", *LEDGER_ARGV[5:]], None, False),
    ("ledger-shard", [str(ROOT / LEDGER_ARGV[0]), *LEDGER_ARGV[1:]], None, True),
    ("ledger-shard", ["./" + LEDGER_ARGV[0], *LEDGER_ARGV[1:]], None, True),
    ("ledger-shard", [*LEDGER_ARGV[:4], "x0.9", *LEDGER_ARGV[5:]], None, False),
    ("board", ["scripts/v5_leaderboard_and_transfer.py", "--out", "a.json", "--cells-out",
               "/tmp/b.json"], None, True),
    ("board", ["scripts/v5_leaderboard_and_transfer.py", "--out", "a.json", "--cells-out",
               "/tmp/b.json", "--n-seeds", "1"], None, False),
    ("board", ["scripts/v5_leaderboard_and_transfer.py", "--out", "", "--cells-out", "b"],
     None, False),
    ("draw", ["scripts/replicate_leaderboard.py", "--replicate-id", "19", "--out-dir", "o"],
     None, True),
    ("draw", ["scripts/replicate_leaderboard.py", "--replicate-id", "20", "--out-dir", "o"],
     None, False),
    ("draw", ["scripts/replicate_leaderboard.py", "--replicate-id", "1", "--out-dir", "o",
              "--n-seeds", "1"], None, False),
    ("transfer", ["scripts/cross_family_transfer.py", "--n-seeds-train", "10",
                  "--n-seeds-test", "20", "--n-trials", "5", "--out", "t.json"], None, True),
    ("transfer", ["scripts/cross_family_transfer.py", "--n-seeds-train", "10",
                  "--n-seeds-test", "20", "--out", "t.json"], None, False),
    ("sign-randomization", ["scripts/measure_sign_randomization.py", "ci", "--out-json", "a",
                            "--out-md", "b", "--work-dir", "c"], None, True),
    ("difficulty-calibration", ["scripts/measure_difficulty_calibration.py", "--gate-base",
                                "76100", "--governed", "--out-dir", "o"], 76_100, True),
    ("difficulty-calibration", ["scripts/measure_difficulty_calibration.py", "--gate-base",
                                "76001", "--governed", "--out-dir", "o"], None, False),
    ("difficulty-calibration", ["scripts/measure_difficulty_calibration.py", "--gate-base",
                                "76100", "--governed"], None, False),
]


@pytest.mark.parametrize(("step", "argv", "base", "ok"), ARGV_CASES)
def test_command_lines_against_the_table(step, argv, base, ok):
    """``--governed``'s own check (a drawing source, frozen with the scripts that call it)."""
    problems = fs.check_argv(argv, step, fs.ARGUMENT_TABLE, 1, base=base, root=ROOT)
    assert (problems == []) is ok, problems


def _frozen_table(attempt: int = 1) -> dict:
    return {"attempt": attempt,
            "arguments": [{"step": s, "command": c} for s, c in fs.ARGUMENT_TABLE]}


@pytest.mark.parametrize(("step", "argv", "base", "ok"), ARGV_CASES)
def test_the_commit_gates_check_agrees_with_the_governed_one(step, argv, base, ok):
    """The commit gates' check of an artifact's argv is its own code in
    scripts/frozen_source.py (not a drawing source, so a defect in it is of kind (b)); on
    every case it decides as ``--governed``'s check does."""
    problems = TOOL.artifact_argv_problems(argv, step, _frozen_table(), base=base, root=ROOT)
    assert (problems == []) is ok, problems


def test_an_attempts_bases_are_its_own():
    argv = [*LEDGER_ARGV[:6], "76011", *LEDGER_ARGV[7:]]
    assert fs.check_argv(argv, "ledger-shard", fs.ARGUMENT_TABLE, 2, root=ROOT) == []
    assert fs.check_argv(LEDGER_ARGV, "ledger-shard", fs.ARGUMENT_TABLE, 2, root=ROOT) != []
    assert TOOL.artifact_argv_problems(argv, "ledger-shard", _frozen_table(2), root=ROOT) == []
    assert TOOL.artifact_argv_problems(LEDGER_ARGV, "ledger-shard", _frozen_table(2),
                                       root=ROOT) != []


def test_only_the_governed_refusal_and_its_needs_are_under_src():
    """Section 8 places the merge, check and aggregation scripts outside the drawing sources
    so that their defects are of kind (b). The writer and the commit gates' argv check are
    in scripts/frozen_source.py; src/ keeps what --governed needs."""
    assert not hasattr(fs, "frozen_payload")
    assert "scripts/frozen_source.py" not in fs.DRAWING_SOURCE_PATHS
    assert "scripts/merge_ledger_shards.py" not in fs.DRAWING_SOURCE_PATHS
    for name in ("governed_refusals", "check_argv", "load_frozen", "check_frozen",
                 "replicate_ledger_refusals", "drawing_source_digest"):
        assert hasattr(fs, name), name


# --- --governed ---------------------------------------------------------------------------------


def _governed(repo: Path, **overrides):
    kwargs = {"root": repo, "environ": dict(PINS), "numpy_targets": ["X86_V3"]}
    kwargs.update(overrides)
    argv = kwargs.pop("argv", LEDGER_ARGV)
    return fs.governed_refusals(argv, "ledger-shard", kwargs.pop("base", 76_001), **kwargs)


def test_a_governed_run_passes_only_at_the_frozen_sources(repo):
    assert any("no results/v6/frozen_source.json" in p for p in _governed(repo))
    _freeze(repo)
    assert _governed(repo) == []


@pytest.mark.parametrize(("change", "message"), [
    (lambda r: (r / "src/rhob/v3/family.py").write_text("X = 2\n"), "not clean"),
    (lambda r: (r / "scratch.txt").write_text("x"), "not clean"),
    (lambda r: ((r / "src/rhob/v3/family.py").write_text("X = 2\n"), _commit(r)),
     "drawing-source digest of HEAD"),
])
def test_a_governed_run_is_refused_away_from_the_frozen_sources(repo, change, message):
    _freeze(repo)
    change(repo)
    assert any(message in p for p in _governed(repo)), _governed(repo)


def _board(repo: Path, **overrides):
    return fs.freeze_refusals(**{"root": repo, "environ": dict(PINS), "numpy_targets": ["X86_V3"], **overrides})


def test_the_board_draws_wait_for_the_committed_freeze(repo):
    """They have no gate base, so nothing else stops them (docs/V6_PLAN.md, section 7, step 4)."""
    assert any("no results/v6/frozen_source.json" in p for p in _board(repo))
    path = repo / fs.FROZEN_SOURCE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("")
    assert _board(repo), "an empty file"
    path.write_text(json.dumps(TOOL.frozen_payload("HEAD", 1, repo), indent=2) + "\n", encoding="utf-8")
    assert _board(repo), "not committed"
    _commit(repo, "freeze")
    assert _board(repo) == []
    assert any("OMP_NUM_THREADS" in p for p in _board(repo, environ={**PINS, "OMP_NUM_THREADS": "4"}))
    assert any("numpy enabled" in p for p in _board(repo, numpy_targets=[]))
    (repo / "docs/notes.md").write_text("a later note\n")
    _commit(repo)
    assert _board(repo) == [], "not a drawing source"
    (repo / "src/rhob/v3/family.py").write_text("X = 2\n")
    assert any("not clean" in p for p in _board(repo))
    _commit(repo)
    assert any("drawing-source digest of HEAD" in p for p in _board(repo))


@pytest.mark.parametrize(("edit", "message"), [
    # The digest is right; the pins or the table in clear were edited after it was taken.
    (lambda d: d["numerics"].update(OMP_NUM_THREADS="4"), "its numerics are not"),
    (lambda d: d["numerics"].pop("NPY_ENABLE_CPU_FEATURES"), "its numerics are not"),
    (lambda d: d["cache_key_names"].pop(), "its cache_key_names are not"),
    (lambda d: d["arguments"][0].update(command=d["arguments"][0]["command"]
                                        + " --min-seeds-per-layout 4"),
     "its arguments are not"),
])
def test_a_frozen_file_whose_clear_parts_are_not_its_digests_is_refused(repo, edit, message):
    """The governed check reads the pins and the table in clear; a file whose digest matches
    but whose clear copies were edited is refused, not used as it is."""
    payload = _freeze(repo)
    edit(payload)
    (repo / fs.FROZEN_SOURCE).write_text(json.dumps(payload, indent=2) + "\n")
    _commit(repo, "edit the clear parts")
    environ = {name: value for name, value in payload["numerics"].items()}
    argv = LEDGER_ARGV
    if "min-seeds" in payload["arguments"][0]["command"]:
        argv = [*LEDGER_ARGV, "--min-seeds-per-layout", "4"]
    problems = _governed(repo, environ=environ, argv=argv)
    assert any(message in p for p in problems), problems


@pytest.mark.parametrize(("environ", "targets", "message"), [
    ({k: v for k, v in PINS.items() if k != "NPY_ENABLE_CPU_FEATURES"}, ["X86_V3"],
     "NPY_ENABLE_CPU_FEATURES is None"),
    ({**PINS, "NPY_ENABLE_CPU_FEATURES": "x86_v3"}, [], "NPY_ENABLE_CPU_FEATURES is 'x86_v3'"),
    ({**PINS, "OMP_NUM_THREADS": "4"}, ["X86_V3"], "OMP_NUM_THREADS is '4'"),
    (dict(PINS), [], "numpy enabled []"),
    (dict(PINS), ["X86_V3", "X86_V4", "AVX512_ICL"], "numpy enabled ['X86_V3', 'X86_V4'"),
    (dict(PINS), None, "numpy enabled None"),
])
def test_a_governed_run_is_refused_outside_the_pins(repo, environ, targets, message):
    _freeze(repo)
    problems = _governed(repo, environ=environ, numpy_targets=targets)
    assert any(message in p for p in problems), problems


def test_a_governed_run_is_refused_with_another_command_line(repo):
    _freeze(repo)
    extra = [*LEDGER_ARGV, "--n-bootstrap", "100"]
    assert any("not the argument table's" in p for p in _governed(repo, argv=extra))
    assert any("not this run's base" in p for p in _governed(repo, base=76_002))
    # A base of another attempt than the frozen one.
    argv = [*LEDGER_ARGV[:6], "76011", *LEDGER_ARGV[7:]]
    assert any("attempt 1" in p for p in _governed(repo, argv=argv, base=76_011))


# --- An attempt's ledger base waits for its five replicate ledgers (section 2.2) ---------------


GRID = [("continuous_camping", 0.9), ("continuous_camping", 0.7), ("gridworld_camping", 0.8)]
LEDGER_BASE_ARGV = [*LEDGER_ARGV[:6], "76100", *LEDGER_ARGV[7:]]


def _replicate(repo: Path, base: int, *, cells=GRID, drawn_at: int | None = None,
               rendering: bool = True) -> None:
    where = repo / REPLICATES_DIR / str(base)
    where.mkdir(parents=True, exist_ok=True)
    (where / "admission_ledger.json").write_text(json.dumps({
        "design": {"gate_base": base if drawn_at is None else drawn_at},
        "results": [{"family": f, "difficulty": d} for f, d in cells]}))
    if rendering:
        (where / "ADMISSION_LEDGER.md").write_text("# RHOB Admission Ledger\n")


def _at_the_ledger_base(repo: Path, **overrides):
    return _governed(repo, argv=LEDGER_BASE_ARGV, base=76_100, grid=GRID, **overrides)


def test_the_ledger_base_waits_for_the_five_replicate_ledgers(repo):
    _freeze(repo)
    problems = _at_the_ledger_base(repo)
    assert [p for p in problems if "is not committed" in p] == [
        p for p in problems], problems
    assert len(problems) == 5
    for base in (76_001, 76_002, 76_003, 76_004, 76_005):
        _replicate(repo, base)
    # On disk is not committed: the tree is dirty, and the ledgers are not in HEAD.
    problems = _at_the_ledger_base(repo)
    assert any("not clean" in p for p in problems)
    assert sum("is not committed" in p for p in problems) == 5
    _commit(repo, "the five replicate ledgers")
    assert _at_the_ledger_base(repo) == []
    # A replicate base, or a ledger base's step called without the grid.
    assert _governed(repo) == []
    assert any("no grid was given" in p
               for p in _governed(repo, argv=LEDGER_BASE_ARGV, base=76_100))


@pytest.mark.parametrize(("bad", "message"), [
    ({"cells": GRID[:2]}, "is not the complete replicate ledger at base 76003"),
    ({"cells": [*GRID, ("orbit_chirality", 0.9)]}, "is not the complete replicate ledger"),
    ({"drawn_at": 73_700}, "drawn at 73700"),
    ({"rendering": False}, "its replicate ledger at 76003 is not committed"),
])
def test_an_incomplete_replicate_ledger_holds_the_ledger_base(repo, bad, message):
    _freeze(repo)
    for base in (76_001, 76_002, 76_004, 76_005):
        _replicate(repo, base)
    _replicate(repo, 76_003, **bad)
    _commit(repo, "replicates")
    problems = _at_the_ledger_base(repo)
    assert len(problems) == 1 and message in problems[0], problems


def test_an_attempts_ledger_base_waits_for_its_own_attempts_replicates(repo):
    """Attempt 2's B_LEDGER_2 waits for B_CONFIRM_2_1..5, not attempt 1's five."""
    for base in (76_001, 76_002, 76_003, 76_004, 76_005):
        _replicate(repo, base)
    _commit(repo, "attempt 1's replicates")
    problems = fs.replicate_ledger_refusals(76_101, GRID, root=repo)
    assert len(problems) == 5 and all("at 7601" in p for p in problems), problems
    assert fs.replicate_ledger_refusals(76_100, GRID, root=repo) == []
    assert fs.replicate_ledger_refusals(76_001, GRID, root=repo) == []


# --- the command line tool -----------------------------------------------------------------------


@pytest.fixture
def tool(repo, monkeypatch):
    module = _load_tool()
    monkeypatch.setattr(module, "_REPO_ROOT", repo)
    return module


def test_the_tool_writes_checks_and_compares(repo, tool, capsys):
    out = repo / fs.FROZEN_SOURCE
    assert tool.main(["write", "--commit", "HEAD", "--attempt", "1", "--out", str(out)]) == 0
    assert tool.main(["write", "--commit", "HEAD", "--attempt", "1", "--out", str(out)]) == 1
    assert tool.main(["check", "--path", str(out)]) == 0
    first = _commit(repo, "freeze")
    assert tool.main(["compare", first, "HEAD"]) == 0
    (repo / "src/rhob/v3/family.py").write_text("X = 3\n")
    second = _commit(repo)
    capsys.readouterr()
    assert tool.main(["compare", first, second]) == 1
    assert "src/rhob/v3/family.py" in capsys.readouterr().out
    assert tool.main(["digest", "--commit", second]) == 0
    assert capsys.readouterr().out.strip() == fs.drawing_source_digest(second, repo)


def _check_argv(tool, step: str, artifact: Path, path: Path, *extra: str,
                branch: str = "main") -> int:
    return tool.main(["check-argv", "--step", step, "--artifact", str(artifact),
                      "--branch", branch, "--path", str(path), *extra])


def test_the_tools_argv_check_waits_for_the_frozen_file(repo, tool, tmp_path, capsys):
    art = tmp_path / "board.json"
    art.write_text(json.dumps({"provenance": {"argv": [
        "scripts/v5_leaderboard_and_transfer.py", "--out", "x", "--cells-out", "y"]}}))
    path = repo / fs.FROZEN_SOURCE
    assert _check_argv(tool, "board", art, path) == 0
    assert "not checked" in capsys.readouterr().out
    _freeze(repo)
    assert _check_argv(tool, "board", art, path) == 0
    art.write_text(json.dumps({"provenance": {"argv": [
        "scripts/v5_leaderboard_and_transfer.py", "--out", "x", "--cells-out", "y",
        "--n-seeds", "1"]}}))
    assert _check_argv(tool, "board", art, path) == 1
    shard = tmp_path / "shard.json"
    shard.write_text(json.dumps({"provenance": {"argv": LEDGER_ARGV}}))
    assert _check_argv(tool, "ledger-shard", shard, path, "--base", "76001") == 0
    assert _check_argv(tool, "ledger-shard", shard, path, "--base", "76100") == 1
    # The workflow always says which branch it runs on.
    with pytest.raises(SystemExit):
        tool.main(["check-argv", "--step", "board", "--artifact", str(art), "--path", str(path)])


def test_a_repeated_dry_run_passes_the_commit_gates_with_an_earlier_attempts_file(
    repo, tool, tmp_path, capsys
):
    """Section 8 (c): at attempt 2 or 3 the dry run (4a) is repeated at the new candidate,
    which still carries the earlier attempt's frozen file. Its shards are drawn at B_DEV
    without --governed (at the smoke design) and its board and draws at --n-seeds 1, so on a
    dryrun/ branch the commit gates do not hold them to the table; off it they do."""
    _freeze(repo)
    path = repo / fs.FROZEN_SOURCE
    shard = tmp_path / "shard.json"
    shard.write_text(json.dumps({"provenance": {"argv": [
        "scripts/admission_ledger.py", "--families", "continuous_camping", "--difficulties",
        "0.9", "--gate-base", "73700", "--min-seeds-per-layout", "4", "--out-dir", "/tmp/s"]}}))
    draw = tmp_path / "draw.json"
    draw.write_text(json.dumps({"provenance": {"argv": [
        "scripts/replicate_leaderboard.py", "--replicate-id", "1", "--out-dir", "o",
        "--n-seeds", "1"]}}))
    for step, artifact, extra in (("ledger-shard", shard, ("--base", "73700")),
                                  ("draw", draw, ())):
        capsys.readouterr()
        assert _check_argv(tool, step, artifact, path, *extra, branch="dryrun/na-fixes") == 0
        assert "dry run's branch" in capsys.readouterr().out
        assert _check_argv(tool, step, artifact, path, *extra, branch="main") == 1
        assert _check_argv(tool, step, artifact, path, *extra, branch="na-dryrun/x") == 1
