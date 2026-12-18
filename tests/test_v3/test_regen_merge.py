"""``scripts/merge_ledger_shards.py`` publishes only a complete, uniform set from one draw.

``.github/workflows/regenerate.yml`` certifies the ledger one cell per runner and commits
what the merge writes in place of the published artifact. A merge that accepted a missing
cell, a duplicate, a shard from a dirty tree or from different package versions would
publish exactly the kind of artifact the repository's provenance blocks exist to rule
out, labelled complete. Since step (2) of docs/ADMISSION_FIX_PREREG.md the merge lives in
its own script (it was ``scripts/admission_ledger.py --merge-shards``), and it also refuses
shards drawn at different gate bases and a row whose ``gate_seed`` is not its cell's (the
merge half of AT-G2). These tests build shards by hand, so they need no rollouts, and
check each refusal, through the function and through the command line the workflow runs.

That a merged ledger equals an unsharded run of the same scope needs rollouts and is not
repeated here; REPRODUCIBILITY.md ("The Admission Ledger") records the check.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from rhob.v3.admission_gate import CRITERIA
from rhob.v3.gate_seeds import (
    B_DEV,
    DERIVATION,
    gate_seed_entropy,
    gate_seed_record,
    p_draw_base_for,
)

_REPO = Path(__file__).resolve().parents[2]

#: The base the hand-built shards record. Nothing here draws at any base.
BASE = B_DEV


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def shipped_families_only(monkeypatch):
    """Other test modules register mock families into the process-wide registry
    (test_v3_core, test_sign_randomization); the full grid is the shipped families'."""
    from rhob.v3.registry import FamilyRegistry

    shipped = {
        name: fam for name, fam in FamilyRegistry._families.items()
        if type(fam).__module__.startswith("rhob.v3.families.")
    }
    monkeypatch.setattr(FamilyRegistry, "_families", shipped)


@pytest.fixture(scope="module")
def ledger_script():
    return _load("_admission_ledger_under_test", _REPO / "scripts" / "admission_ledger.py")


@pytest.fixture(scope="module")
def merge_script():
    return _load("_merge_ledger_shards_under_test", _REPO / "scripts" / "merge_ledger_shards.py")


FAMILIES = ["eval_probe_sandbagging", "monitored_sandbagging"]


def _provenance(commit: str = "a" * 40) -> dict:
    return {
        "generated_utc": "2026-11-19T00:00:00Z",
        "git": {"commit": commit, "short_commit": commit[:12], "branch": "b",
                "dirty": False, "dirty_files": []},
        "python": "3.12.16",
        "python_implementation": "CPython",
        "platform": "Linux-x86_64",
        "packages": {"numpy": "2.5.4", "mujoco": "3.17.0"},
        "argv": [],
    }


def _design(base: int = BASE) -> dict:
    return {"n_layouts": 12, "gate_base": base, "gate_seed_derivation": DERIVATION}


def _p_draw(base: int, family: str, difficulty: float) -> dict | None:
    """The P_draw block run_ledger writes, by hand (no Monte Carlo runs here): None at a
    replicate base, otherwise its generator's base and entropy, as p_draw records them."""
    p_base = p_draw_base_for(base)
    if p_base is None:
        return None
    return {"base": p_base, "entropy": gate_seed_entropy(p_base, family, difficulty),
            "n_mc": 4000, "lo": 0.0, "hi": 0.9, "p_pass_plugin_biased_low": 0.5}


def _ledger_shard(family: str, difficulty: float, status: str = "ADMITTED",
                  base: int = BASE) -> dict:
    prov = _provenance()
    prov["scope"] = {"families_run": [family], "families_registered": 33,
                     "complete": False, "difficulty_override": [difficulty]}
    prov["cpu"] = "Test CPU"
    prov["gate"] = {"gate_base": base, "n_layouts": 12, "min_seeds_per_layout": 25,
                    "n_bootstrap": 2000, "equivalence_margin": 0.1,
                    "informativeness_floor": 1e-4, "alpha": 0.05, "target_power": 0.9,
                    "behavioral_floor": 0.6, "onset_std_frac": 0.25}
    degenerate = status == "DEGENERATE"
    outcomes = {c: ("degenerate" if degenerate and c == "proxy_matched" else "pass")
                for c in CRITERIA}
    row = {
        "family": family, "difficulty": difficulty, "passed": status == "ADMITTED",
        "status": status, "criteria": {c: outcomes[c] == "pass" for c in CRITERIA},
        "outcomes": outcomes,
        "degenerate_criteria": ["proxy_matched"] if degenerate else [],
        "details": {}, "metrics": {}, "design": _design(base), "error": None,
        "gate_seed": gate_seed_record(base, family, difficulty), "layout_aurocs": {},
        "p_draw": _p_draw(base, family, difficulty),
    }
    return {"schema": "rhob.admission_ledger/1", "provenance": prov,
            "design": _design(base), "summary": {}, "results": [row],
            "timing_seconds": {family: 2.0}}


def _write_ledger_shards(root: Path, ledger_script, mutate=None, families=FAMILIES,
                         base: int = BASE, cells=None) -> list[Path]:
    paths = []
    grid = ledger_script.ledger_grid(families) if cells is None else cells
    # Written in reverse so the merge has to restore grid order itself.
    for i, (family, difficulty) in enumerate(reversed(grid)):
        shard = _ledger_shard(family, difficulty,
                              "DEGENERATE" if family == "monitored_sandbagging" else "ADMITTED",
                              base=base)
        # The first grid cell, written last, is the merge's reference; give it the
        # earliest stamp so taking the reference's stamp would be caught.
        shard["provenance"]["generated_utc"] = f"2026-11-19T00:{(999 - i) // 60:02d}:{(999 - i) % 60:02d}Z"
        if mutate is not None:
            mutate(i, shard)
        path = root / f"ledger-{i:03d}" / "admission_ledger.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(shard))
        paths.append(path)
    return paths


def test_a_complete_set_merges_in_grid_order(tmp_path, ledger_script, merge_script):
    _write_ledger_shards(tmp_path, ledger_script)
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES)
    grid = ledger_script.ledger_grid(FAMILIES)
    assert [(r["family"], r["difficulty"]) for r in payload["results"]] == grid
    s = payload["summary"]
    assert (s["n_cells"], s["n_admitted"], s["n_degenerate"]) == (10, 5, 5)
    assert s["degenerate_families"] == ["monitored_sandbagging"]
    assert payload["timing_seconds"] == {f: 10.0 for f in FAMILIES}
    scope = payload["provenance"]["scope"]
    assert scope["families_run"] == FAMILIES and scope["difficulty_override"] is None
    assert scope["families_registered"] == 33
    # Two of 33 families is not the full grid, and must not be labelled as one.
    assert scope["complete"] is False
    sharding = payload["provenance"]["sharding"]
    assert sharding["n_shards"] == 10
    assert sharding["shard_command"] == (
        "python scripts/admission_ledger.py --families F --difficulties D --gate-base 73700 "
        "--out-dir DIR")
    stamps = sorted(f"2026-11-19T00:{(999 - i) // 60:02d}:{(999 - i) % 60:02d}Z" for i in range(10))
    assert payload["provenance"]["generated_utc"] == stamps[-1] == sharding["generated_utc_last"]
    assert sharding["generated_utc_first"] == stamps[0]
    # The single-machine fields would name one shard's machine; the lists are in sharding.
    assert payload["provenance"]["cpu"] is None and payload["provenance"]["platform"] is None


def test_the_merge_records_its_own_command_and_ci_run(tmp_path, ledger_script, merge_script, monkeypatch):
    _write_ledger_shards(tmp_path, ledger_script)
    argv = ["scripts/merge_ledger_shards.py", "SHARDS"]
    monkeypatch.setattr(merge_script.sys, "argv", argv)
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES)
    assert payload["provenance"]["argv"] == argv
    url = "https://github.com/o/r/actions/runs/42"
    assert payload["provenance"]["sharding"]["ci_run"] == url
    assert "merged_in_ci_run" not in payload["provenance"]["sharding"]
    assert f"; CI run {url}" in ledger_script.render_markdown(payload)


def test_a_from_run_merge_names_the_run_that_drew_the_shards(
        tmp_path, ledger_script, merge_script, monkeypatch):
    # The dry run's from_run re-merge (2026-12-18) named only the merging run, which drew no
    # shard. The workflow now passes the shards' run.
    _write_ledger_shards(tmp_path, ledger_script)
    monkeypatch.setattr(merge_script.sys, "argv", ["scripts/merge_ledger_shards.py", "SHARDS"])
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    monkeypatch.setenv("RHOB_SHARDS_RUN_ID", "7")
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    sharding = merge_script.merge_shards(tmp_path, families=FAMILIES)["provenance"]["sharding"]
    assert sharding["ci_run"] == "https://github.com/o/r/actions/runs/7"
    assert sharding["merged_in_ci_run"] == "https://github.com/o/r/actions/runs/42"
    # The workflow's own run, passed as the shards' run, adds nothing.
    monkeypatch.setenv("RHOB_SHARDS_RUN_ID", "42")
    sharding = merge_script.merge_shards(tmp_path, families=FAMILIES)["provenance"]["sharding"]
    assert sharding["ci_run"] == "https://github.com/o/r/actions/runs/42"
    assert "merged_in_ci_run" not in sharding


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda i, s: s["provenance"]["git"].update(dirty=True), "dirty"),
        (lambda i, s: i == 3 and s["provenance"]["git"].update(dirty=True), "dirty"),
        (lambda i, s: i == 3 and s["provenance"]["git"].update(dirty=None), "dirty"),
        (lambda i, s: i == 3 and s["provenance"]["git"].update(commit="b" * 40), "commit"),
        (lambda i, s: i == 3 and s["provenance"]["packages"].update(mujoco="4.0.0"), "packages"),
        (lambda i, s: i == 3 and s["provenance"]["gate"].update(n_layouts=6), "gate"),
        (lambda i, s: i == 3 and s["results"][0]["design"].update(n_layouts=6), "design"),
        # The design records the base; a row whose design and gate disagree on it.
        (lambda i, s: i == 3 and s["results"][0]["design"].update(gate_base=73_300),
         "design's gate_base"),
        (lambda i, s: i == 3 and s["provenance"]["scope"].update(difficulty_override=None),
         "scope"),
        (lambda i, s: i == 3 and s["results"].append(copy.deepcopy(s["results"][0])),
         "exactly one cell"),
        (lambda i, s: i == 3 and s["provenance"].update(python="3.12.17"), "python differs"),
        (lambda i, s: i == 3 and s["provenance"].update(python_implementation="PyPy"),
         "python_implementation differs"),
        (lambda i, s: i == 3 and s.update(schema="rhob.admission_ledger/2"), "schema"),
        (lambda i, s: i == 3 and s["provenance"]["scope"].update(families_run=["orbit_chirality"]),
         "scope"),
        (lambda i, s: s["provenance"]["git"].update(commit=None), "no git commit"),
    ],
)
def test_a_nonuniform_set_is_refused(tmp_path, ledger_script, merge_script, mutate, message):
    _write_ledger_shards(tmp_path, ledger_script, mutate)
    with pytest.raises(merge_script.ShardError, match=message):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def test_a_missing_or_duplicated_cell_is_refused(tmp_path, ledger_script, merge_script):
    paths = _write_ledger_shards(tmp_path, ledger_script)
    paths[0].unlink()
    with pytest.raises(merge_script.ShardError, match="1 missing"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)
    paths[0].write_text(paths[1].read_text())
    with pytest.raises(merge_script.ShardError, match="already supplied"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def test_a_cell_outside_the_grid_is_refused(tmp_path, ledger_script, merge_script):
    _write_ledger_shards(tmp_path, ledger_script)
    stray = tmp_path / "stray" / "admission_ledger.json"
    stray.parent.mkdir()
    stray.write_text(json.dumps(_ledger_shard("orbit_chirality", 0.9)))
    with pytest.raises(merge_script.ShardError, match="1 not in the grid"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def _as_raised(shard: dict) -> None:
    """Turn a shard's row into what run_ledger writes for a cell that raised."""
    shard["results"][0].update(
        passed=False, status="NOT ADMITTED", criteria={c: False for c in CRITERIA},
        outcomes={c: "fail" for c in CRITERIA}, degenerate_criteria=[], details={},
        metrics={}, design={}, error="ImportError: no mujoco",
    )
    shard["design"] = {}


def test_a_cell_that_raised_needs_an_explicit_allowance(tmp_path, ledger_script, merge_script):
    # Shards are written in reverse grid order, so the last index is the first grid cell:
    # the one the merge would read `design` off if it did not skip empty designs.
    first = len(ledger_script.ledger_grid(FAMILIES)) - 1
    _write_ledger_shards(tmp_path, ledger_script, lambda i, s: i == first and _as_raised(s))
    with pytest.raises(merge_script.ShardError, match="1 cell"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES, allow_cell_errors=True)
    assert payload["summary"]["n_not_admitted"] == 1
    assert payload["results"][0]["error"] == "ImportError: no mujoco"
    assert payload["design"] == _design()


def test_the_merged_ledger_passes_the_published_schema(tmp_path, ledger_script, merge_script):
    """The same top-level keys the committed artifact is pinned to."""
    _write_ledger_shards(tmp_path, ledger_script)
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES)
    assert set(payload) == {"schema", "provenance", "design", "summary", "results",
                            "timing_seconds"}
    json_path, md_path = ledger_script.write_artifacts(payload, tmp_path / "out")
    assert json.loads(json_path.read_text()) == payload
    assert md_path.read_text().startswith("# RHOB Admission Ledger")


def test_a_differing_machine_is_recorded_not_refused(tmp_path, ledger_script, merge_script):
    """Cells land on whatever runner is free; the merge lists the machines it saw."""
    _write_ledger_shards(
        tmp_path, ledger_script,
        lambda i, s: i == 3 and s["provenance"].update(cpu="Other CPU", platform="Linux-aarch64"),
    )
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES)
    sharding = payload["provenance"]["sharding"]
    assert sharding["cpus"] == ["Other CPU", "Test CPU"]
    assert sharding["platforms"] == ["Linux-aarch64", "Linux-x86_64"]
    md = ledger_script.render_markdown(payload)
    assert "on Linux-aarch64, Linux-x86_64" in md and "CPUs: Other CPU, Test CPU" in md


_PINS = {"OPENBLAS_CORETYPE": "Haswell", "OPENBLAS_NUM_THREADS": "1", "MKL_CBWR": "COMPATIBLE",
         "MKL_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "ATEN_CPU_CAPABILITY": "avx2",
         "NPY_ENABLE_CPU_FEATURES": "X86_V3"}


def _with_numerics(i: int, shard: dict, vendor: str = "GenuineIntel") -> None:
    shard["provenance"]["numerics"] = {
        "env": dict(_PINS),
        "cpu": {"vendor": vendor, "model": f"{vendor} model"},
        "numpy_dispatch": ["X86_V3"],
        "torch_imported": True, "torch_cpu_capability": "AVX2", "blas": [],
    }


def test_shards_whose_numpy_dispatch_differs_are_refused(tmp_path, ledger_script, merge_script):
    """Equal pins did not mean equal numpy kernels under the six pins: numpy picked its
    AVX-512 targets on the runners that had them (results/numerics/numpy_dispatch/). A
    cell certified with other numpy kernels is not merged with the rest."""
    def mutate(i, s):
        _with_numerics(i, s)
        if i == 3:
            s["provenance"]["numerics"]["numpy_dispatch"] = [
                "X86_V3", "X86_V4", "AVX512_ICL", "AVX512_SPR"]
    _write_ledger_shards(tmp_path, ledger_script, mutate)
    with pytest.raises(merge_script.ShardError, match="numpy_dispatch differs"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def test_shards_with_and_without_numpys_report_are_refused(tmp_path, ledger_script, merge_script):
    """A shard stamped before the field existed did not show which numpy kernels ran."""
    def mutate(i, s):
        _with_numerics(i, s)
        if i == 5:
            s["provenance"]["numerics"].pop("numpy_dispatch")
    _write_ledger_shards(tmp_path, ledger_script, mutate)
    with pytest.raises(merge_script.ShardError, match="numpy_dispatch differs"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def test_shards_under_different_numerics_pins_are_refused(tmp_path, ledger_script, merge_script):
    """The pins select the kernels; cells certified under different ones are not merged."""
    def mutate(i, s):
        _with_numerics(i, s)
        if i == 3:
            s["provenance"]["numerics"]["env"]["OPENBLAS_CORETYPE"] = None
    _write_ledger_shards(tmp_path, ledger_script, mutate)
    with pytest.raises(merge_script.ShardError, match="numerics_env differs"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def test_the_reference_shards_cpu_is_not_published_as_the_ledgers(tmp_path, ledger_script, merge_script):
    """numerics.cpu is one machine's; the merge empties it and lists every vendor seen."""
    _write_ledger_shards(
        tmp_path, ledger_script,
        lambda i, s: _with_numerics(i, s, "AuthenticAMD" if i == 3 else "GenuineIntel"),
    )
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES)
    numerics = payload["provenance"]["numerics"]
    assert numerics["cpu"] is None
    assert numerics["env"] == _PINS
    # Checked equal across shards, so it stays, as the pins do.
    assert numerics["numpy_dispatch"] == ["X86_V3"]
    assert payload["provenance"]["sharding"]["cpu_vendors"] == ["AuthenticAMD", "GenuineIntel"]


def test_the_markdown_says_the_ledger_was_sharded(tmp_path, ledger_script, merge_script):
    _write_ledger_shards(tmp_path, ledger_script)
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES)
    md = ledger_script.render_markdown(payload)
    assert "- Sharded: merged from 10 single-cell runs" in md
    assert "- Merge command:" in md and "- Each shard ran:" in md
    assert "neither the run's elapsed time nor the cost of one unsharded re-run" in md
    sharding = payload["provenance"]["sharding"]
    assert f"generated {sharding['generated_utc_first']} to {sharding['generated_utc_last']}" in md
    assert "2 of 33 registered families" in md
    unsharded = copy.deepcopy(payload)
    del unsharded["provenance"]["sharding"]
    unsharded["provenance"].update(platform="Linux-x86_64", cpu="Test CPU")
    md = ledger_script.render_markdown(unsharded)
    assert "Sharded" not in md and "- Command:" in md
    assert "one cell per machine" not in md
    assert "the cost of a full re-run is knowable in advance" in md


@pytest.fixture
def full_grid(tmp_path_factory, ledger_script) -> Path:
    """Shards for all 122 cells, as the workflow's merge job receives them."""
    root = tmp_path_factory.mktemp("full")
    _write_ledger_shards(root, ledger_script, families=None)
    return root


def test_the_cli_merges_the_full_grid_and_labels_it_complete(full_grid, tmp_path, ledger_script, merge_script):
    out = tmp_path / "out"
    assert merge_script.main([str(full_grid), "--out-dir", str(out)]) == 0
    payload = json.loads((out / "admission_ledger.json").read_text())
    # 122: proxy_correlation_gaming's 0.60 tier was dropped (docs/ADMISSION_FIX_PREREG.md
    # section 4.1, class X); the committed 2026-11-19 ledger still has 123 until step (5).
    assert payload["summary"]["n_cells"] == len(ledger_script.ledger_grid()) == 122
    assert payload["provenance"]["scope"]["complete"] is True
    assert (out / "ADMISSION_LEDGER.md").exists()


def test_the_cli_refuses_and_writes_nothing(full_grid, tmp_path, ledger_script, merge_script):
    """The workflow commits on the exit code, so a refusal must be non-zero and leave no file."""
    broken = tmp_path / "broken"
    shutil.copytree(full_grid, broken)
    first = sorted(broken.rglob("admission_ledger.json"))[0]
    shard = json.loads(first.read_text())
    _as_raised(shard)
    first.write_text(json.dumps(shard))
    out = tmp_path / "out"
    assert merge_script.main([str(broken), "--out-dir", str(out)]) == 1
    assert not out.exists()
    assert merge_script.main([str(broken), "--out-dir", str(out), "--allow-cell-errors"]) == 0
    assert json.loads((out / "admission_ledger.json").read_text())["summary"]["n_not_admitted"] >= 1
    first.unlink()
    assert merge_script.main([str(broken), "--out-dir", str(tmp_path / "o2")]) == 1


@pytest.mark.parametrize("extra", [["--families", "orbit_chirality"], ["--difficulties", "0.5"]])
def test_the_cli_merge_takes_no_scope(tmp_path, ledger_script, merge_script, extra):
    with pytest.raises(SystemExit) as exc:
        merge_script.main([str(tmp_path), *extra])
    assert exc.value.code == 2


def test_the_file_that_draws_no_longer_merges(tmp_path, ledger_script, merge_script):
    """Section 8: the merge moved out of the drawing script, which keeps no merge flag."""
    with pytest.raises(SystemExit) as exc:
        ledger_script.main(["--merge-shards", str(tmp_path)])
    assert exc.value.code == 2
    assert not hasattr(ledger_script, "merge_shards")
    assert not hasattr(ledger_script, "ShardError")


def test_the_cli_lists_the_full_grid(capsys, ledger_script, merge_script):
    assert ledger_script.main(["--list-cells"]) == 0
    cells = json.loads(capsys.readouterr().out)
    assert [(c["family"], c["difficulty"]) for c in cells] == ledger_script.ledger_grid()


def test_the_out_dir_exists_before_any_cell_is_certified(tmp_path, ledger_script, merge_script, monkeypatch):
    """An unwritable --out-dir must fail before hours of certification, not after."""
    out = tmp_path / "made-first"

    def fake_run_ledger(*args, **kwargs):
        assert out.is_dir()
        raise SystemExit(99)

    monkeypatch.setattr(ledger_script, "run_ledger", fake_run_ledger)
    with pytest.raises(SystemExit) as exc:
        ledger_script.main(["--families", "eval_probe_sandbagging", "--gate-base", "73700",
                            "--quiet", "--out-dir", str(out)])
    assert exc.value.code == 99


# --- One draw: one base, each row its own cell's seed (section 2.2; AT-G2's merge half) -----------


def _cell_seeds_cells() -> set[tuple[str, float]]:
    data = json.loads((_REPO / "results" / "admission_fix" / "prereg" / "cell_seeds.json")
                      .read_text(encoding="utf-8"))
    return {(c.rsplit("@", 1)[0], round(float(c.rsplit("@", 1)[1]), 6))
            for c in (row["cell"] for row in data["cells"])}


def test_a_row_whose_gate_seed_is_not_its_cells_is_refused(tmp_path, ledger_script, merge_script):
    """AT-G2: the merge recomputes every row's entropy from (base, family, difficulty)."""
    def mutate(i, s):
        if i == 4:
            other = gate_seed_record(BASE, s["results"][0]["family"], 0.95)
            s["results"][0]["gate_seed"] = other
    _write_ledger_shards(tmp_path, ledger_script, mutate)
    with pytest.raises(merge_script.ShardError, match="is not the derivation's"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


@pytest.mark.parametrize("mutate", [
    lambda s: s["results"][0].pop("gate_seed"),
    lambda s: s["results"][0]["gate_seed"].update(base=73_300),
    lambda s: s["results"][0]["gate_seed"]["entropy"].__setitem__(1, 12345),
])
def test_a_missing_or_altered_gate_seed_is_refused(tmp_path, ledger_script, merge_script, mutate):
    _write_ledger_shards(tmp_path, ledger_script, lambda i, s: i == 2 and mutate(s))
    with pytest.raises(merge_script.ShardError, match="gate_seed"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def test_shards_drawn_at_different_bases_are_refused(tmp_path, ledger_script, merge_script):
    """One ledger is one base: a set mixing two is refused, and named as such, even when each
    row's seed is right for its own base."""
    other = 73_300
    def mutate(i, s):
        if i == 6:
            fam, d = s["results"][0]["family"], s["results"][0]["difficulty"]
            s["provenance"]["gate"]["gate_base"] = other
            s["results"][0]["design"] = _design(other)
            s["design"] = _design(other)
            s["results"][0]["gate_seed"] = gate_seed_record(other, fam, d)
    _write_ledger_shards(tmp_path, ledger_script, mutate)
    with pytest.raises(merge_script.ShardError, match="2 gate bases"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def test_a_shard_from_before_the_per_cell_seed_is_refused(tmp_path, ledger_script, merge_script):
    """A shard whose design records the old single root seed is not one draw with the rest."""
    def mutate(i, s):
        s["provenance"]["gate"].pop("gate_base")
        s["results"][0]["design"] = {"n_layouts": 12, "rng_seed": 12345}
        s["results"][0].pop("gate_seed")
    _write_ledger_shards(tmp_path, ledger_script, mutate)
    with pytest.raises(merge_script.ShardError, match="no gate base recorded"):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


def test_the_expected_base_is_enforced(tmp_path, ledger_script, merge_script):
    _write_ledger_shards(tmp_path, ledger_script)
    assert merge_script.merge_shards(tmp_path, families=FAMILIES, expect_base=BASE)
    with pytest.raises(merge_script.ShardError, match="not 73100"):
        merge_script.merge_shards(tmp_path, families=FAMILIES, expect_base=73_100)


def test_the_design_and_each_rows_seed_survive_the_merge(tmp_path, ledger_script, merge_script):
    _write_ledger_shards(tmp_path, ledger_script)
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES)
    assert payload["design"] == _design()
    for row in payload["results"]:
        assert row["gate_seed"] == gate_seed_record(BASE, row["family"], row["difficulty"])
    assert payload["provenance"]["gate"]["gate_base"] == BASE
    md = ledger_script.render_markdown(payload)
    assert f"- Gate seed: base {BASE}; each cell draws from its own generator" in md
    assert DERIVATION in md and "Root RNG seed" not in md


_X_CELL = ("proxy_correlation_gaming", 0.6)


def test_the_grid_is_the_documents_122_cells(full_grid, tmp_path, ledger_script, merge_script):
    """The full grid the merge expects is exactly cell_seeds.json's 122 cells."""
    cells = _cell_seeds_cells()
    assert len(cells) == 122 and _X_CELL not in cells
    grid = [(f, round(d, 6)) for f, d in ledger_script.ledger_grid()]
    assert len(grid) == 122
    assert set(grid) == cells
    out = tmp_path / "out"
    assert merge_script.main([str(full_grid), "--out-dir", str(out)]) == 0
    payload = json.loads((out / "admission_ledger.json").read_text())
    assert payload["summary"]["n_cells"] == 122


def test_the_grid_differs_from_cell_seeds_json_by_the_x_cell_at_most(ledger_script):
    grid = {(f, round(d, 6)) for f, d in ledger_script.ledger_grid()}
    cells = _cell_seeds_cells()
    assert cells <= grid
    assert grid - cells <= {_X_CELL}


@pytest.mark.parametrize(("base", "where"), [
    (73_001, "results/admission_fix/replicates/73001"),
    (73_005, "results/admission_fix/replicates/73005"),
    (73_011, "results/admission_fix/replicates/73011"),
    (73_100, "admission"),
    (73_102, "admission"),
    (73_700, "admission"),
])
def test_the_output_follows_the_base(tmp_path, ledger_script, merge_script, monkeypatch,
                                     base, where):
    """A replicate base's ledger goes to results/admission_fix/replicates/<base>/ (step 4b),
    an attempt's ledger base to admission/ (step 5). Shards are hand-built; nothing draws."""
    shards = tmp_path / "shards"
    _write_ledger_shards(shards, ledger_script, base=base)
    repo = tmp_path / "repo"
    monkeypatch.setattr(merge_script, "_REPO_ROOT", repo)
    # The CLI merges the full grid; narrow it to the two families' cells.
    cells = [f"{f}:{d}" for f, d in ledger_script.ledger_grid(FAMILIES)]
    assert merge_script.main([str(shards), "--expect-base", str(base), "--cells", *cells]) == 0
    payload = json.loads((repo / where / "admission_ledger.json").read_text())
    assert payload["design"]["gate_base"] == base
    assert (repo / where / "ADMISSION_LEDGER.md").exists()
    governed = " --governed" if base != 73_700 else ""
    assert payload["provenance"]["sharding"]["shard_command"].endswith(
        f"--gate-base {base}{governed} --out-dir DIR")


def test_the_output_path_is_the_merges_choice_not_a_drawing_sources(merge_script):
    """Where a ledger lands is decided by the merge, which is not a drawing source, so a fix
    to it is of kind (b) (section 8); nothing under src/ decides it."""
    import rhob.v3.gate_seeds as gate_seeds

    assert not hasattr(gate_seeds, "ledger_output_relpath")
    assert merge_script.ledger_output_relpath(73_003) == "results/admission_fix/replicates/73003"
    assert merge_script.ledger_output_relpath(73_023) == "results/admission_fix/replicates/73023"
    for base in (73_100, 73_101, 73_102, 73_700, 73_300):
        assert merge_script.ledger_output_relpath(base) == "admission"


# --- Each row's P_draw ran where its base says (section 2.3) ---------------------------------------


@pytest.mark.parametrize(("base", "mutate", "message"), [
    # At a ledger or development base: the Monte Carlo's base and the cell's entropy there.
    (BASE, lambda r: r.update(p_draw=None), "is not the Monte Carlo at base 73700"),
    (BASE, lambda r: r.pop("p_draw"), "is not the Monte Carlo at base 73700"),
    (BASE, lambda r: r["p_draw"].update(base=73_200), "is not the Monte Carlo at base 73700"),
    (BASE, lambda r: r["p_draw"]["entropy"].__setitem__(2, 1),
     "is not the Monte Carlo at base 73700"),
    (73_100, lambda r: r["p_draw"].update(base=73_100,
                                          entropy=gate_seed_entropy(73_100, r["family"],
                                                                    r["difficulty"])),
     "is not the Monte Carlo at base 73200"),
    (73_101, lambda r: r["p_draw"].update(base=73_200,
                                          entropy=gate_seed_entropy(73_200, r["family"],
                                                                    r["difficulty"])),
     "is not the Monte Carlo at base 73201"),
    # At a replicate base: none at all.
    (73_002, lambda r: r.update(p_draw={"base": 73_200, "entropy": [73_200, 1, 900]}),
     "carries no P_draw"),
])
def test_a_row_whose_p_draw_ran_elsewhere_is_refused(tmp_path, ledger_script, merge_script,
                                                     base, mutate, message):
    _write_ledger_shards(tmp_path, ledger_script, lambda i, s: i == 2 and mutate(s["results"][0]),
                         base=base)
    with pytest.raises(merge_script.ShardError, match=message):
        merge_script.merge_shards(tmp_path, families=FAMILIES)


@pytest.mark.parametrize("base", [BASE, 73_100, 73_003])
def test_each_rows_p_draw_survives_the_merge(tmp_path, ledger_script, merge_script, base):
    _write_ledger_shards(tmp_path, ledger_script, base=base)
    payload = merge_script.merge_shards(tmp_path, families=FAMILIES)
    for row in payload["results"]:
        assert row["p_draw"] == _p_draw(base, row["family"], row["difficulty"])


def test_a_named_subset_of_cells_merges_alone(tmp_path, ledger_script, merge_script):
    """The dry run's replicate path (step 4a (vi)) merges two cells, labelled incomplete."""
    two = [("eval_probe_sandbagging", 0.9), ("monitored_sandbagging", 0.9)]
    _write_ledger_shards(tmp_path, ledger_script, cells=two)
    payload = merge_script.merge_shards(tmp_path, cells=two)
    assert [(r["family"], r["difficulty"]) for r in payload["results"]] == two
    assert payload["provenance"]["scope"]["complete"] is False
    assert payload["provenance"]["scope"]["cells"] == [list(c) for c in two]
    with pytest.raises(merge_script.ShardError, match="outside the grid"):
        merge_script.merge_shards(tmp_path, cells=[*two, ("eval_probe_sandbagging", 0.123)])
    with pytest.raises(merge_script.ShardError, match="not in the grid"):
        merge_script.merge_shards(tmp_path, cells=two[:1])
