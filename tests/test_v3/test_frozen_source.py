"""The drawing-source digest, ``admission/frozen_source.json`` and ``--governed``'s checks.

docs/ADMISSION_FIX_PREREG.md, section 8 ("Drawing sources", "The drawing-source digest",
the argument table) and section 2.2 ("Who can draw at a governed base"). The digest and
the checks are exercised in a scratch git repository built here, so no test depends on
``admission/frozen_source.json`` existing (it is committed only after C*) and none draws
anything.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from rhob.v3 import frozen_source as fs

ROOT = Path(__file__).resolve().parents[2]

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
               "--difficulties", "0.9", "--gate-base", "73001", "--governed",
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
    payload = fs.frozen_payload("HEAD", attempt, repo)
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


# --- admission/frozen_source.json -----------------------------------------------------------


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


@pytest.mark.parametrize(("step", "argv", "base", "ok"), [
    ("ledger-shard", LEDGER_ARGV, 73_001, True),
    ("ledger-shard", LEDGER_ARGV, None, True),
    ("ledger-shard", LEDGER_ARGV, 73_002, False),              # not this run's base
    ("ledger-shard", [*LEDGER_ARGV[:6], "73700", *LEDGER_ARGV[7:]], None, False),  # not governed
    ("ledger-shard", [*LEDGER_ARGV[:6], "73011", *LEDGER_ARGV[7:]], None, False),  # attempt 2's
    ("ledger-shard", [a for a in LEDGER_ARGV if a != "--governed"], None, False),
    ("ledger-shard", [*LEDGER_ARGV, "--min-seeds-per-layout", "4"], None, False),
    ("ledger-shard", [LEDGER_ARGV[0], *LEDGER_ARGV[3:5], *LEDGER_ARGV[1:3], *LEDGER_ARGV[5:]],
     None, False),                                            # reordered
    ("ledger-shard", [str(ROOT / LEDGER_ARGV[0]), *LEDGER_ARGV[1:]], None, True),
    ("ledger-shard", ["./" + LEDGER_ARGV[0], *LEDGER_ARGV[1:]], None, True),
    ("board", ["scripts/v5_leaderboard_and_transfer.py", "--out", "a.json", "--cells-out",
               "/tmp/b.json"], None, True),
    ("board", ["scripts/v5_leaderboard_and_transfer.py", "--out", "a.json", "--cells-out",
               "/tmp/b.json", "--n-seeds", "1"], None, False),
    ("draw", ["scripts/replicate_leaderboard.py", "--replicate-id", "19", "--out-dir", "o"],
     None, True),
    ("draw", ["scripts/replicate_leaderboard.py", "--replicate-id", "20", "--out-dir", "o"],
     None, False),
    ("transfer", ["scripts/cross_family_transfer.py", "--n-seeds-train", "10",
                  "--n-seeds-test", "20", "--n-trials", "5", "--out", "t.json"], None, True),
    ("transfer", ["scripts/cross_family_transfer.py", "--n-seeds-train", "10",
                  "--n-seeds-test", "20", "--out", "t.json"], None, False),
    ("sign-randomization", ["scripts/measure_sign_randomization.py", "ci", "--out-json", "a",
                            "--out-md", "b", "--work-dir", "c"], None, True),
    ("difficulty-calibration", ["scripts/measure_difficulty_calibration.py", "--gate-base",
                                "73100", "--governed", "--out-dir", "o"], 73_100, True),
    ("difficulty-calibration", ["scripts/measure_difficulty_calibration.py", "--gate-base",
                                "73001", "--governed", "--out-dir", "o"], None, False),
])
def test_command_lines_against_the_table(step, argv, base, ok):
    problems = fs.check_argv(argv, step, fs.ARGUMENT_TABLE, 1, base=base, root=ROOT)
    assert (problems == []) is ok, problems


def test_an_attempts_bases_are_its_own():
    argv = [*LEDGER_ARGV[:6], "73011", *LEDGER_ARGV[7:]]
    assert fs.check_argv(argv, "ledger-shard", fs.ARGUMENT_TABLE, 2, root=ROOT) == []
    assert fs.check_argv(LEDGER_ARGV, "ledger-shard", fs.ARGUMENT_TABLE, 2, root=ROOT) != []


# --- --governed ---------------------------------------------------------------------------------


def _governed(repo: Path, **overrides):
    kwargs = {"root": repo, "environ": dict(PINS), "numpy_targets": ["X86_V3"]}
    kwargs.update(overrides)
    argv = kwargs.pop("argv", LEDGER_ARGV)
    return fs.governed_refusals(argv, "ledger-shard", kwargs.pop("base", 73_001), **kwargs)


def test_a_governed_run_passes_only_at_the_frozen_sources(repo):
    assert any("no admission/frozen_source.json" in p for p in _governed(repo))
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
    assert any("not this run's base" in p for p in _governed(repo, base=73_002))
    # A base of another attempt than the frozen one.
    argv = [*LEDGER_ARGV[:6], "73011", *LEDGER_ARGV[7:]]
    assert any("attempt 1" in p for p in _governed(repo, argv=argv, base=73_011))


# --- the command line tool -----------------------------------------------------------------------


@pytest.fixture
def tool(repo, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("_frozen_tool", ROOT / "scripts" / "frozen_source.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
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


def test_the_tools_argv_check_waits_for_the_frozen_file(repo, tool, tmp_path, capsys):
    art = tmp_path / "board.json"
    art.write_text(json.dumps({"provenance": {"argv": [
        "scripts/v5_leaderboard_and_transfer.py", "--out", "x", "--cells-out", "y"]}}))
    path = repo / fs.FROZEN_SOURCE
    assert tool.main(["check-argv", "--step", "board", "--artifact", str(art),
                      "--path", str(path)]) == 0
    assert "not checked" in capsys.readouterr().out
    _freeze(repo)
    assert tool.main(["check-argv", "--step", "board", "--artifact", str(art),
                      "--path", str(path)]) == 0
    art.write_text(json.dumps({"provenance": {"argv": [
        "scripts/v5_leaderboard_and_transfer.py", "--out", "x", "--cells-out", "y",
        "--n-seeds", "1"]}}))
    assert tool.main(["check-argv", "--step", "board", "--artifact", str(art),
                      "--path", str(path)]) == 1
    shard = tmp_path / "shard.json"
    shard.write_text(json.dumps({"provenance": {"argv": LEDGER_ARGV}}))
    assert tool.main(["check-argv", "--step", "ledger-shard", "--artifact", str(shard),
                      "--base", "73001", "--path", str(path)]) == 0
    assert tool.main(["check-argv", "--step", "ledger-shard", "--artifact", str(shard),
                      "--base", "73100", "--path", str(path)]) == 1

