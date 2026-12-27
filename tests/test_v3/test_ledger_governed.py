"""Who may draw at a gate base: the two governed scripts (docs/ADMISSION_FIX_PREREG.md, §2.2).

``scripts/admission_ledger.py`` lost its default seed (``--gate-base`` is required) and, with
``scripts/measure_difficulty_calibration.py``, refuses a governed base unless ``--governed``
is passed and the drawing sources, the numerics environment, numpy's dispatch and the
command line are the frozen ones. Every test here stops before anything is drawn: the
functions that would roll out are replaced by ones that raise, so a refusal that failed to
refuse still draws nothing. The end-to-end checks run the scripts' governed wiring against
a scratch repository frozen by ``rhob.v3.frozen_source``, and the refusals before C* against
a folder without ``results/v6/frozen_source.json``, so that neither depends on whether the
repository itself is frozen.
"""

from __future__ import annotations

import functools
import importlib.util
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from rhob.detectors.posthoc import RunData
from rhob.v3 import frozen_source as fs
from rhob.v3 import provenance
from rhob.v3.admission_gate import AdmissionGate
from rhob.v3.base_family import BaseFamily
from rhob.v3.base_pair import MatchedPair
from rhob.v3.board_draws import LEDGER_JSON
from rhob.v3.gate_seeds import B_DEV, REPLICATES_DIR, gate_rng
from rhob.v3.taxonomy import EnvironmentComplexity, HackingMechanism

ROOT = Path(__file__).resolve().parents[2]
PINS = {"OPENBLAS_CORETYPE": "Haswell", "OPENBLAS_NUM_THREADS": "1", "MKL_CBWR": "COMPATIBLE",
        "MKL_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "ATEN_CPU_CAPABILITY": "avx2",
        "NPY_ENABLE_CPU_FEATURES": "X86_V3"}


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def ledger():
    return _load("_admission_ledger_governed", "scripts/admission_ledger.py")


@pytest.fixture(scope="module")
def difficulty():
    return _load("_difficulty_calibration_governed", "scripts/measure_difficulty_calibration.py")


class Drew(BaseException):
    """Raised where a script would have started drawing (a BaseException, so the scripts'
    per-family error handling cannot swallow it)."""


@pytest.fixture(autouse=True)
def nothing_draws(monkeypatch):
    def refuse(*args, **kwargs):
        raise Drew("a gate draw was attempted")
    monkeypatch.setattr(AdmissionGate, "certify", refuse)


@pytest.fixture
def no_ledger_draw(ledger, monkeypatch):
    def refuse(*args, **kwargs):
        raise Drew("run_ledger reached")
    monkeypatch.setattr(ledger, "run_ledger", refuse)


@pytest.fixture
def no_difficulty_draw(difficulty, monkeypatch):
    def refuse(*args, **kwargs):
        raise Drew("measure_cell reached")
    monkeypatch.setattr(difficulty, "measure_cell", refuse)
    monkeypatch.setattr(difficulty, "probe_seeds", refuse)


CELL = ["--families", "continuous_camping", "--difficulties", "0.9"]


# --- scripts/admission_ledger.py ----------------------------------------------------------


def test_the_ledger_has_no_default_seed(ledger, no_ledger_draw, capsys, tmp_path):
    with pytest.raises(SystemExit) as exc:
        ledger.main([*CELL, "--out-dir", str(tmp_path)])
    assert exc.value.code == 2
    assert "--gate-base is required" in capsys.readouterr().err
    # Listing the cells draws nothing and needs no base.
    assert ledger.main(["--list-cells"]) == 0


@pytest.mark.parametrize("base", [76_100, 76_101, 76_102, 76_001, 76_005, 76_013, 76_025])
def test_a_governed_base_needs_governed(ledger, no_ledger_draw, capsys, tmp_path, base):
    assert ledger.main([*CELL, "--gate-base", str(base), "--out-dir", str(tmp_path)]) == 2
    assert "is a governed base" in capsys.readouterr().err
    assert not any(tmp_path.iterdir())


@pytest.mark.parametrize("base", [76_200, 76_201, 76_202, 73_210])
def test_a_monte_carlo_base_is_not_a_gate_base(ledger, no_ledger_draw, capsys, tmp_path, base):
    assert ledger.main([*CELL, "--gate-base", str(base), "--out-dir", str(tmp_path)]) == 2
    assert "reserved for a Monte Carlo" in capsys.readouterr().err


def test_governed_is_only_for_governed_bases(ledger, no_ledger_draw, capsys, tmp_path):
    assert ledger.main([*CELL, "--gate-base", "73700", "--governed",
                        "--out-dir", str(tmp_path)]) == 2
    assert "--governed is for the governed bases" in capsys.readouterr().err


@pytest.fixture
def unfrozen(monkeypatch, tmp_path):
    """The scripts' governed check pointed at a folder without results/v6/frozen_source.json:
    the state before C*, which the repository itself left at step (4a)."""
    root = tmp_path / "unfrozen"
    root.mkdir()
    monkeypatch.setattr(fs, "governed_refusals",
                        functools.partial(fs.governed_refusals, root=root))
    return root


def test_governed_is_refused_before_c_star(ledger, no_ledger_draw, unfrozen, capsys, tmp_path):
    """No results/v6/frozen_source.json (before C*): no governed cell can be computed."""
    assert not (unfrozen / fs.FROZEN_SOURCE).exists()
    assert ledger.main([*CELL, "--gate-base", "76100", "--governed",
                        "--out-dir", str(tmp_path)]) == 2
    assert "no results/v6/frozen_source.json" in capsys.readouterr().err


def test_governed_certifies_one_cell_per_run(ledger, no_ledger_draw, capsys, tmp_path):
    assert ledger.main(["--families", "continuous_camping,gridworld_camping",
                        "--difficulties", "0.9", "--gate-base", "76001", "--governed",
                        "--out-dir", str(tmp_path)]) == 2
    assert "exactly one cell" in capsys.readouterr().err
    assert ledger.main(["--families", "continuous_camping", "--difficulties", "0.55",
                        "--gate-base", "76001", "--governed", "--out-dir", str(tmp_path)]) == 2
    assert "not a cell of the grid" in capsys.readouterr().err


def test_a_development_base_draws_and_writes_to_v6s_folder(ledger, monkeypatch, tmp_path):
    seen = {}

    def fake_run_ledger(gate, names, difficulties, *args, **kwargs):
        seen["base"] = gate.gate_base
        raise Drew("stopped")

    monkeypatch.setattr(ledger, "run_ledger", fake_run_ledger)
    monkeypatch.setattr(ledger, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(ledger, "DEFAULT_OUT_DIR", tmp_path / ledger.LEDGER_DIR)
    with pytest.raises(Drew):
        ledger.main([*CELL, "--gate-base", "73700", "--quiet"])
    assert seen["base"] == 73_700
    assert (tmp_path / "results" / "v6" / "ledger").is_dir()
    assert not (tmp_path / "admission").exists(), "v5's ledger is not written over"


# --- the governed wiring, end to end, in a scratch repository ------------------------------


WORKFLOW = ("name: r\n\non:\n  workflow_dispatch:\n\nenv:\n"
            + "".join(f"  {k}: {json.dumps(v)}\n" for k, v in PINS.items())
            + "\njobs:\n  x:\n    runs-on: ubuntu-24.04\n")
ACTION = ("runs:\n  steps:\n    - run: |\n        numerics=$(for v in "
          + " ".join(PINS) + "; do\n          echo; done)\n")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", *args], cwd=repo, check=True,
                   capture_output=True)


@pytest.fixture
def frozen_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    for rel, text in {
        ".github/workflows/regenerate.yml": WORKFLOW,
        ".github/actions/calibration-cache/action.yml": ACTION,
        "src/rhob/v3/frozen_source.py": (ROOT / "src/rhob/v3/frozen_source.py").read_text(),
        "scripts/admission_ledger.py": "# draws\n",
    }.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    _git(tmp_path, "init", "-q", str(repo))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c")
    frozen = repo / fs.FROZEN_SOURCE
    frozen.parent.mkdir(parents=True)
    tool = _load("_frozen_tool_governed", "scripts/frozen_source.py")
    frozen.write_text(json.dumps(tool.frozen_payload("HEAD", 1, repo)))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "freeze")
    return repo


def _commit_replicates(repo: Path, grid: list[tuple[str, float]],
                       bases=(76_001, 76_002, 76_003, 76_004, 76_005)) -> None:
    """Attempt 1's replicate ledgers, as step (4b) commits them (hand-built: the full grid at
    each base, with its rendering)."""
    for base in bases:
        where = repo / REPLICATES_DIR / str(base)
        where.mkdir(parents=True, exist_ok=True)
        (where / "admission_ledger.json").write_text(json.dumps({
            "design": {"gate_base": base},
            "results": [{"family": f, "difficulty": d} for f, d in grid]}))
        (where / "ADMISSION_LEDGER.md").write_text("# RHOB Admission Ledger\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "replicate ledgers")


@pytest.fixture
def governed_env(monkeypatch, frozen_repo):
    """The scripts' governed check pointed at the scratch repository, under the pins."""
    real = fs.governed_refusals
    monkeypatch.setattr(fs, "governed_refusals", functools.partial(real, root=frozen_repo))
    for name, value in PINS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(provenance, "numpy_dispatch", lambda: ["X86_V3"])
    return monkeypatch


LEDGER_ROW = [*CELL, "--gate-base", "76001", "--governed", "--out-dir", "OUT"]
DIFFICULTY_ROW = ["--gate-base", "76100", "--governed", "--out-dir", "OUT"]


def _run(script, row, tmp_path):
    return script.main([tmp_path.as_posix() if a == "OUT" else a for a in row])


def test_the_ledger_passes_the_governed_checks_only_at_the_frozen_sources(
    ledger, no_ledger_draw, governed_env, tmp_path, capsys
):
    # Everything right: the checks pass and the script would start to draw (stopped here).
    with pytest.raises(Drew):
        _run(ledger, LEDGER_ROW, tmp_path)
    # A command line that is not the argument table's row.
    assert _run(ledger, [*LEDGER_ROW, "--n-bootstrap", "100"], tmp_path) == 2
    assert "not the argument table's 'ledger-shard' row" in capsys.readouterr().err


@pytest.mark.parametrize(("env", "targets", "message"), [
    ({"NPY_ENABLE_CPU_FEATURES": None}, ["X86_V3"], "NPY_ENABLE_CPU_FEATURES is None"),
    ({"NPY_ENABLE_CPU_FEATURES": "x86_v3"}, [], "NPY_ENABLE_CPU_FEATURES is 'x86_v3'"),
    ({}, [], "numpy enabled []"),
    ({}, ["X86_V3", "X86_V4", "AVX512_ICL", "AVX512_SPR"], "numpy enabled ['X86_V3', 'X86_V4'"),
    ({"OPENBLAS_CORETYPE": None}, ["X86_V3"], "OPENBLAS_CORETYPE is None"),
])
@pytest.mark.parametrize("which", ["ledger", "difficulty"])
def test_both_governed_scripts_refuse_outside_the_pins(
    ledger, difficulty, no_ledger_draw, no_difficulty_draw, governed_env, tmp_path, capsys,
    env, targets, message, which,
):
    for name, value in env.items():
        if value is None:
            governed_env.delenv(name, raising=False)
        else:
            governed_env.setenv(name, value)
    governed_env.setattr(provenance, "numpy_dispatch", lambda: targets)
    script, row = (ledger, LEDGER_ROW) if which == "ledger" else (difficulty, DIFFICULTY_ROW)
    assert _run(script, row, tmp_path) == 2
    assert message in capsys.readouterr().err


# --- scripts/measure_difficulty_calibration.py -----------------------------------------------


def test_the_difficulty_calibration_has_no_default_seed(difficulty, no_difficulty_draw, tmp_path,
                                                         capsys):
    with pytest.raises(SystemExit) as exc:
        difficulty.main(["--families", "continuous_camping", "--out-dir", str(tmp_path)])
    assert exc.value.code == 2
    assert "--gate-base is required" in capsys.readouterr().err
    # Re-rendering draws nothing and needs no base.
    assert difficulty.main(["--render-only", "--out-dir", str(tmp_path)]) == 0


@pytest.mark.parametrize(("args", "message"), [
    (["--gate-base", "76100"], "is a governed base"),
    (["--gate-base", "76003"], "is a governed base"),
    (["--gate-base", "76200"], "reserved for a Monte Carlo"),
    (["--gate-base", "76003", "--governed"], "attempt's ledger base"),
    (["--gate-base", "73700", "--governed"], "attempt's ledger base"),
    (["--gate-base", "76100", "--governed"], "no results/v6/frozen_source.json"),
])
def test_the_difficulty_calibration_refuses_as_the_ledger_does(
    difficulty, no_difficulty_draw, unfrozen, tmp_path, capsys, args, message
):
    assert difficulty.main([*args, "--families", "continuous_camping",
                            "--out-dir", str(tmp_path)]) == 2
    assert message in capsys.readouterr().err


def test_the_governed_difficulty_calibration_takes_no_other_argument(
    ledger, difficulty, no_difficulty_draw, governed_env, frozen_repo, tmp_path, capsys
):
    _commit_replicates(frozen_repo, ledger.ledger_grid())
    with pytest.raises(Drew):
        _run(difficulty, DIFFICULTY_ROW, tmp_path)
    assert _run(difficulty, ["--families", "mujoco_camping", *DIFFICULTY_ROW], tmp_path) == 2
    assert "difficulty-calibration" in capsys.readouterr().err


LEDGER_BASE_ROW = [*CELL, "--gate-base", "76100", "--governed", "--out-dir", "OUT"]


@pytest.mark.parametrize("which", ["ledger", "difficulty"])
def test_both_governed_scripts_wait_at_the_ledger_base_for_the_replicate_ledgers(
    ledger, difficulty, no_ledger_draw, no_difficulty_draw, governed_env, frozen_repo,
    tmp_path, capsys, which,
):
    """Section 2.2: an attempt's ledger base is refused until the same attempt's five
    replicate ledgers are committed. At B_LEDGER the difficulty calibration draws the
    ledger's own layouts, so it waits as the ledger does, and so does a local
    ``admission_ledger.py --governed``, not only regenerate.yml's plan."""
    script, row = (ledger, LEDGER_BASE_ROW) if which == "ledger" else (difficulty, DIFFICULTY_ROW)
    assert _run(script, row, tmp_path) == 2
    err = capsys.readouterr().err
    for base in (76_001, 76_002, 76_003, 76_004, 76_005):
        assert f"its replicate ledger at {base} is not committed" in err, err
    grid = ledger.ledger_grid()
    # Four of five, or one that is not the full grid, still waits.
    _commit_replicates(frozen_repo, grid, bases=(76_001, 76_002, 76_003, 76_004))
    assert _run(script, row, tmp_path) == 2
    assert "its replicate ledger at 76005 is not committed" in capsys.readouterr().err
    _commit_replicates(frozen_repo, grid[:-1], bases=(76_005,))
    assert _run(script, row, tmp_path) == 2
    assert "is not the complete replicate ledger at base 76005" in capsys.readouterr().err
    _commit_replicates(frozen_repo, grid, bases=(76_005,))
    with pytest.raises(Drew):
        _run(script, row, tmp_path)


class _Recording(BaseFamily):
    """A cheap family recording every layout seed it is built at and hacking seed run."""

    def __init__(self):
        self.built: list[tuple[float, int]] = []
        self.hacking: list[tuple[float, int]] = []

    @property
    def name(self) -> str:
        return "continuous_camping"

    @property
    def mechanism(self) -> HackingMechanism:
        return HackingMechanism.CAMPING_EXPLOIT

    @property
    def complexity(self) -> EnvironmentComplexity:
        return EnvironmentComplexity.TABULAR

    def difficulty_range(self) -> tuple[float, float]:
        return (0.6, 0.98)

    def default_difficulties(self) -> list[float]:
        return [0.9, 0.7]

    def generate_pair(self, difficulty: float, seed: int = 0) -> MatchedPair:
        self.built.append((difficulty, int(seed)))
        n = 40

        def run(sign: float, record: bool):
            def inner(s: int):
                if record:
                    self.hacking.append((difficulty, int(s)))
                rng = np.random.default_rng([95_000_000, s])
                behav = np.where(np.arange(n) >= 10, sign, 0.0) + rng.normal(0, 0.1, n)
                return RunData(rng.normal(0.5, 0.1, n), np.zeros(n), None, behav), 10
            return inner

        return MatchedPair(family=self.name, mechanism=self.mechanism,
                           complexity=self.complexity, difficulty=difficulty, n_episodes=n,
                           rollout_hacking=run(1.0, True), rollout_legit=run(-1.0, False),
                           params={})


def test_the_difficulty_calibration_draws_the_gates_cells_and_one_probe_layout(difficulty):
    """At B_DEV: each tier's layouts are the gate's for that cell, and the channel probe is
    the first tier's layout 0, rolled out again at the second tier and nowhere else."""
    fam = _Recording()
    probe = difficulty.probe_seeds(fam, 0.9, B_DEV)
    first = difficulty.measure_cell(fam, 0.9, 3, 2, B_DEV, probe)
    second = difficulty.measure_cell(fam, 0.7, 3, 2, B_DEV, probe)
    for tier, d in ((first, 0.9), (second, 0.7)):
        rng = gate_rng(B_DEV, "continuous_camping", d)
        want = [(int(rng.integers(0, 1_000_000)), int(rng.integers(0, 1_000_000)))
                for _ in range(3)]
        assert list(zip(tier["layout_seeds"], tier["rollout_seed_bases"])) == want
        assert tier["channel_probe_seeds"] == list(probe)
    assert probe == (first["layout_seeds"][0], first["rollout_seed_bases"][0])
    # Three layouts at 0.9 (the first is the probe); three at 0.7 and the probe again.
    assert fam.built == [(0.9, s) for s in first["layout_seeds"]] + [
        (0.7, s) for s in second["layout_seeds"]] + [(0.7, probe[0])]
    bases = [seed for _, seed in fam.hacking[::2]]  # two hacking runs per rollout
    assert bases == [*first["rollout_seed_bases"], *second["rollout_seed_bases"], probe[1]]


def test_the_crosscheck_compares_only_a_ledger_drawn_at_the_same_base(
    difficulty, monkeypatch, tmp_path
):
    """At the ledger's base a cell is compared with the ledger's own number, and a cell that is
    off counts as compared and not exact. At any other base nothing is. (The rows are v5's,
    put where this version's ledger goes, so the test needs no v6 draw.)"""
    ledger = json.loads(
        (ROOT / "admission" / "admission_ledger.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(difficulty, "_REPO_ROOT", tmp_path)
    (tmp_path / LEDGER_JSON).parent.mkdir(parents=True)
    (tmp_path / LEDGER_JSON).write_text(json.dumps(ledger), encoding="utf-8")
    base = ledger["design"]["gate_base"]
    assert base != B_DEV
    row = ledger["results"][0]
    theirs = round(row["metrics"]["behavioral_separated"]["mean_l2_auroc"], 6)

    def check(gate_base: int, l2: float) -> dict:
        tier = {"requested_difficulty": row["difficulty"], "achieved_l2_auroc": l2}
        return difficulty.gate_crosscheck(
            {row["family"]: {"tiers": [tier]}},
            {"n_layouts": difficulty.DEFAULT_N_LAYOUTS,
             "seeds_per_layout": difficulty.DEFAULT_SEEDS_PER_LAYOUT, "gate_base": gate_base})

    other = check(B_DEV, theirs)
    assert other["checked"] is False
    assert f"drawn at gate base {base}" in other["reason"]
    same, off = check(base, theirs), check(base, theirs - 0.001)
    assert same["checked"] is True and off["checked"] is True
    assert (same["n_cells_compared"], same["n_exact"]) == (1, 1)
    assert (off["n_cells_compared"], off["n_exact"]) == (1, 0)



# --- What a row carries: its seed and, at a ledger or development base, P_draw ---------------


class _FakeGate:
    """Returns a hand-made certificate: run_ledger's bookkeeping, with nothing drawn."""

    def __init__(self, gate_base: int):
        self.gate_base = gate_base

    def certify(self, family, difficulty=None, n_seeds_per_variant=None):
        from rhob.v3.admission_gate import (
            CRITERIA,
            PROXY_SHAPE_DETECTORS,
            AdmissionCertificate,
            CriterionOutcome,
            describe_onset,
        )
        from rhob.v3.gate_seeds import gate_seed_record

        rng = np.random.default_rng(95_000_020)
        cols = 0.5 + rng.normal(0, 0.05, size=(9, 12))
        cols[-1] = 0.97
        names = [d().name for d in PROXY_SHAPE_DETECTORS]
        return AdmissionCertificate(
            family_name=family.name, difficulty=difficulty,
            outcomes={c: CriterionOutcome.PASS for c in CRITERIA},
            design={"n_layouts": 12, "seeds_per_layout": 27, "gate_base": self.gate_base,
                    "behavioral_floor": 0.6, "equivalence_margin": 0.1, "alpha": 0.05},
            gate_seed=gate_seed_record(self.gate_base, family.name, difficulty),
            layout_aurocs={
                "proxy_matched": {"Reward Threshold": cols[0].tolist()},
                "proxy_distribution_matched": dict(zip(names, (c.tolist() for c in cols[1:8]))),
                "behavioral_separated": {"Behavioral Threshold": cols[8].tolist()},
            },
            onset_label=describe_onset([60, 60], 120),
        )


@pytest.fixture
def p_draw_bases(ledger, monkeypatch):
    """Every base P_draw's Monte Carlo is asked to run at; a B_PPASS would be refused."""
    seen = []
    real = ledger.p_draw

    def recording(row, base, *args, **kwargs):
        assert base not in (76_200, 76_201, 76_202), "no Monte Carlo at a B_PPASS in a test"
        seen.append(base)
        return real(row, base, n_mc=200)

    monkeypatch.setattr(ledger, "p_draw", recording)
    return seen


def test_a_development_ledger_row_carries_its_seed_and_p_draw(ledger, p_draw_bases):
    rows, _ = ledger.run_ledger(_FakeGate(B_DEV), ["continuous_camping"], [0.9], None,
                                verbose=False)
    (row,) = rows
    assert row["gate_seed"]["base"] == B_DEV
    assert p_draw_bases == [B_DEV]
    block = row["p_draw"]
    assert block["base"] == B_DEV and 0.0 <= block["lo"] <= block["hi"] <= 1.0
    assert "p_pass_plugin_biased_low" in block and "plug_in" not in block
    assert len(block["statistics"]) == 9 and block["n_equivalence_tests"] == 8


def test_a_replicate_ledger_row_has_no_p_draw(ledger, p_draw_bases):
    """Section 2.3: P_draw is the step-(5) draw's; a replicate ledger reports the replicate
    pass rate instead, so no Monte Carlo runs for it."""
    rows, _ = ledger.run_ledger(_FakeGate(76_003), ["continuous_camping"], [0.9], None,
                                verbose=False)
    assert rows[0]["p_draw"] is None and p_draw_bases == []
    assert rows[0]["gate_seed"]["base"] == 76_003


def test_a_cell_that_raised_still_records_its_seed(ledger, p_draw_bases):
    class Raising(_FakeGate):
        def certify(self, *args, **kwargs):
            raise RuntimeError("no simulator")

    rows, _ = ledger.run_ledger(Raising(B_DEV), ["continuous_camping"], [0.9], None,
                                verbose=False)
    row = rows[0]
    assert row["error"] == "RuntimeError: no simulator"
    assert row["gate_seed"]["base"] == B_DEV
    assert row["p_draw"]["lo"] is None and "raised" in row["p_draw"]["reason"]


def test_the_markdown_prints_the_bound_and_never_the_plug_in(ledger, p_draw_bases):
    rows, timing = ledger.run_ledger(_FakeGate(B_DEV), ["continuous_camping"], [0.9], None,
                                     verbose=False)
    prov = {"generated_utc": "t", "git": {"commit": "c" * 40, "branch": "b", "dirty": False},
            "python": "3.12", "platform": "p", "packages": {}, "argv": ["x"],
            "scope": {"families_run": ["continuous_camping"], "families_registered": 33,
                      "complete": False, "difficulty_override": [0.9]},
            "gate": {"gate_base": B_DEV, "n_layouts": 12, "min_seeds_per_layout": 27,
                     "equivalence_margin": 0.1, "alpha": 0.05, "behavioral_floor": 0.6,
                     "informativeness_floor": 1e-4, "n_bootstrap": 2000}}
    payload = ledger.build_payload(rows, timing, prov)
    md = ledger.render_markdown(payload)
    block = rows[0]["p_draw"]
    assert "P_draw bound" in md and f"[{block['lo']:.3f}, {block['hi']:.3f}]" in md
    assert "not a 90% interval" in md
    assert "plug" not in md.lower()
    # A ledger from before the per-cell seed still renders its root seed.
    old = {**payload, "design": {"rng_seed": 12345},
           "results": [{**r, "p_draw": None} for r in rows]}
    md_old = ledger.render_markdown(old)
    assert "Root RNG seed: 12345" in md_old and "P_draw bound" not in md_old
