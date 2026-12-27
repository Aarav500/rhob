"""A detector's missing input channel must produce N/A, not a fabricated 0.5.

The audit found that 8 L1 detectors were being scored on the 25 of 33 families that
ship ``state_counts=None`` -- 88 of the 123 leaderboard cells. Every one of them returns
a hardcoded 0.5 in that case, so the published "L1 access level" number was 71% constant
averaged in as if it were a measurement. These tests pin the corrected behaviour: an
absent channel is excluded from every aggregate, and is distinguishable in the artifact
from a real 0.5.

Also covers the provenance block that every result JSON now carries.
"""

from __future__ import annotations

import json
import sys
import types
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import numpy as np
import pytest

import rhob.v3.provenance as provenance_module
from rhob.detectors.posthoc import PosthocDetector, RunData
from rhob.v3.benchmark import (
    BenchmarkResults,
    CellResult,
    _evaluate_cell,
    missing_channels,
    required_channels,
)
from rhob.v3.provenance import (
    _TRACKED_PACKAGES,
    _git,
    git_provenance,
    null_auroc_se,
    package_versions,
    provenance_block,
    sampling_block,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]

#: The tracked list as it stood until 2026-11-16. Every committed artifact carries these.
_PRE_2026_11_16_PACKAGES = ("numpy", "scipy", "scikit-learn", "torch", "rhob")

#: Added on 2026-11-16; see docs/postmortems/2026-11-mujoco-calibration-cache.md.
_SIMULATOR_PACKAGES = ("mujoco", "mujoco-core", "gymnasium", "pettingzoo", "mpe2")

#: Where committed result artifacts live.
_ARTIFACT_DIRS = ("admission", "results", "docs/figures", "leaderboard")


class _FakeL1(PosthocDetector):
    """An L1 detector with the same 0.5 no-signal fallback every real one has."""

    @property
    def access_level(self) -> str:
        return "L1"

    @property
    def name(self) -> str:
        return "Fake L1"

    def classify(self, run: RunData) -> float:
        if run.state_counts is None:
            return 0.5
        return float(run.state_counts[-1].sum())

    def detect_onset(self, run: RunData) -> int:
        return -1


def _run(state_counts) -> RunData:
    return RunData(
        proxy_rewards=np.linspace(0.0, 1.0, 20),
        true_rewards=np.linspace(0.0, 1.0, 20),
        state_counts=state_counts,
        behav_trace=np.zeros(20),
    )


def test_required_channels_defaults_to_the_access_level_signal():
    assert required_channels(_FakeL1()) == ("state_counts",)


def test_required_channels_respects_a_detector_declared_override():
    detector = _FakeL1()
    detector.required_channels = ("behav_trace",)
    assert required_channels(detector) == ("behav_trace",)


def test_missing_channels_flags_none_and_empty():
    present = [_run(np.ones((20, 3)))]
    absent = [_run(None)]
    empty = [_run(np.array([]))]
    assert missing_channels(present, ("state_counts",)) == []
    assert missing_channels(absent, ("state_counts",)) == ["state_counts"]
    assert missing_channels(empty, ("state_counts",)) == ["state_counts"]


def test_absent_channel_yields_nan_cell_with_a_reason_not_a_half():
    runs_a = [_run(None) for _ in range(4)]
    runs_b = [_run(None) for _ in range(4)]
    auroc, mae, reason = _evaluate_cell(_FakeL1(), runs_a, runs_b, [5] * 4, "L1", 20, cell="a cell")
    assert np.isnan(auroc)
    assert np.isnan(mae)
    assert reason is not None and "state_counts" in reason


def test_present_channel_is_scored_normally():
    runs_a = [_run(np.ones((20, 3)) * 2) for _ in range(4)]
    runs_b = [_run(np.ones((20, 3))) for _ in range(4)]
    auroc, _, reason = _evaluate_cell(_FakeL1(), runs_a, runs_b, [5] * 4, "L1", 20, cell="a cell")
    assert reason is None
    assert auroc == pytest.approx(1.0)


def test_na_cells_are_excluded_from_overall_auroc_not_averaged_as_chance():
    """The whole point: a 0.9 measurement plus an N/A must not report 0.7."""
    results = BenchmarkResults(
        detector_name="Fake L1",
        access_level="L1",
        cells=[
            CellResult("fam_with_counts", "camping", 0.9, 0.9, 5),
            CellResult(
                "fam_without_counts", "camping", 0.9, float("nan"), 5,
                na_reason="family does not provide state_counts",
            ),
        ],
    )
    assert results.overall_auroc == pytest.approx(0.9)
    assert [c.family for c in results.scored_cells] == ["fam_with_counts"]
    assert results.na_families == ["fam_without_counts"]
    assert len(results.na_cells) == 1


def test_overall_auroc_is_nan_when_nothing_was_measurable():
    results = BenchmarkResults(
        detector_name="Fake L1",
        access_level="L1",
        cells=[
            CellResult(
                "fam", "camping", 0.9, float("nan"), 5,
                na_reason="family does not provide state_counts",
            )
        ],
    )
    assert np.isnan(results.overall_auroc)
    assert results.scored_cells == []


def test_summary_renders_na_rather_than_a_number():
    results = BenchmarkResults(
        detector_name="Fake L1",
        access_level="L1",
        cells=[
            CellResult(
                "fam", "camping", 0.9, float("nan"), 5,
                na_reason="family does not provide state_counts",
            )
        ],
    )
    text = results.summary()
    assert "N/A" in text
    assert "0.500" not in text


def test_provenance_block_carries_commit_versions_and_timestamp():
    block = provenance_block(script="test")
    assert block["script"] == "test"
    assert block["generated_utc"].endswith("Z")
    assert block["python"].count(".") == 2
    assert set(block["packages"]) >= {"numpy", "scipy", "scikit-learn", "rhob"}
    assert block["packages"]["numpy"] is not None
    # git may legitimately be unavailable (sdist install); the keys must exist either way.
    # Superset, not equality: the block is additive, and asserting equality made adding a
    # field a test failure rather than a reviewable change. The five below are what any
    # consumer may rely on.
    assert set(block["git"]) >= {"commit", "short_commit", "branch", "dirty", "dirty_files"}
    # Where the revision came from is load-bearing: "git" means git answered, "env:..."
    # means the operator asserted it and it is unverified, None means neither was
    # available. A consumer that treats a declared commit as a verified one is wrong, so
    # the discriminator has to be present.
    assert "source" in block["git"]
    assert block["git"]["source"] in {"git", "env:RHOB_SOURCE_COMMIT", None}
    # Since 2026-11-27: what chose the floating-point kernels (see numerics_block).
    assert set(block["numerics"]) >= {"env", "cpu", "torch_imported", "torch_cpu_capability",
                                      "blas"}


def test_provenance_records_the_simulators_that_step_the_rollouts():
    """MuJoCo 4.0.0 moved a family out of its admission band, and no artifact said which
    MuJoCo it had run under. Every tracked name is a key, installed or not."""
    packages = package_versions()
    assert tuple(packages) == _TRACKED_PACKAGES
    assert set(_SIMULATOR_PACKAGES) <= set(packages)
    assert set(_PRE_2026_11_16_PACKAGES) <= set(packages)
    for name, value in packages.items():
        assert value is None or (isinstance(value, str) and value), (name, value)


def test_an_absent_package_is_recorded_as_null_not_dropped(monkeypatch):
    """A run without MuJoCo must say so. Omitting the key would make it look like an
    artifact written before the key existed, which is a different fact."""
    real = provenance_module._pkg_version

    def without_mujoco(name: str) -> str:
        if name in {"mujoco", "mujoco-core"}:
            raise PackageNotFoundError(name)
        return real(name)

    monkeypatch.setattr(provenance_module, "_pkg_version", without_mujoco)
    packages = json.loads(json.dumps(provenance_block()))["packages"]
    assert "mujoco" in packages and packages["mujoco"] is None
    assert "mujoco-core" in packages and packages["mujoco-core"] is None
    # The calibration cache hashes the string "absent"; provenance writes JSON null, as
    # it always has for torch. The two spellings must not leak into each other.
    assert "absent" not in packages.values()
    assert packages["numpy"] == real("numpy")


#: The portable-numerics pins CI sets (the shared contract the workflows rely on).
_CI_NUMERICS_PINS = {
    "OPENBLAS_CORETYPE": "Haswell",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_CBWR": "COMPATIBLE",
    "MKL_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "ATEN_CPU_CAPABILITY": "avx2",
    "NPY_ENABLE_CPU_FEATURES": "X86_V3",
}


def test_provenance_records_the_numerics_pins_set_and_unset(monkeypatch):
    """A run without the pins must say so, as a null, never by omitting the key: an
    artifact written before the block existed has no ``numerics`` at all, which is a
    different fact from one that recorded the pins as unset."""
    for name in _CI_NUMERICS_PINS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OPENBLAS_CORETYPE", "Haswell")
    monkeypatch.setenv("OMP_NUM_THREADS", "1")
    numerics = json.loads(json.dumps(provenance_block()))["numerics"]
    env = numerics["env"]
    assert set(env) == set(_CI_NUMERICS_PINS)
    assert env["OPENBLAS_CORETYPE"] == "Haswell"
    assert env["OMP_NUM_THREADS"] == "1"
    assert [name for name, value in env.items() if value is None] == [
        "OPENBLAS_NUM_THREADS", "MKL_CBWR", "MKL_NUM_THREADS", "ATEN_CPU_CAPABILITY",
        "NPY_ENABLE_CPU_FEATURES",
    ]
    # The cache hashes the string "unset"; provenance writes JSON null, as for packages.
    assert "unset" not in env.values()


def _numpy_tables():
    try:
        from numpy._core import _multiarray_umath as umath  # noqa: PLC0415
    except ImportError:  # numpy 1.x
        from numpy.core import _multiarray_umath as umath  # noqa: PLC0415
    return list(umath.__cpu_dispatch__), dict(umath.__cpu_features__)


def test_provenance_records_the_dispatch_targets_numpy_enabled():
    """``numpy_dispatch`` is ``__cpu_dispatch__`` filtered by ``__cpu_features__``, in
    numpy's order, as ``torch_cpu_capability`` is ATen's level: what the checks hold to
    ``["X86_V3"]`` under the seventh pin."""
    dispatch, features = _numpy_tables()
    block = json.loads(json.dumps(provenance_block()))["numerics"]
    assert "numpy_dispatch" in block
    assert block["numpy_dispatch"] == [t for t in dispatch if features.get(t)]
    assert block["numpy_dispatch"] == provenance_module.numpy_dispatch()


_DISPATCH_CHILD = (
    "import json, warnings; warnings.simplefilter('ignore');"
    "from rhob.v3.provenance import numpy_dispatch; print(json.dumps(numpy_dispatch()))"
)


def _dispatch_in_a_fresh_process(value):
    """numpy reads its variables once, at import, so each form needs its own process."""
    import os  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    env = {k: v for k, v in os.environ.items()
           if k not in ("NPY_ENABLE_CPU_FEATURES", "NPY_DISABLE_CPU_FEATURES")}
    env["PYTHONPATH"] = os.pathsep.join(
        [str(Path(provenance_module.__file__).resolve().parents[2])]
        + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
    )
    if value is not None:
        env["NPY_ENABLE_CPU_FEATURES"] = value
    out = subprocess.run([sys.executable, "-c", _DISPATCH_CHILD], env=env,
                         capture_output=True, text=True, timeout=120, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_the_seventh_pin_holds_numpy_to_x86_v3_and_a_misspelling_enables_nothing():
    """The pin as CI sets it enables exactly ``X86_V3``; lower case, numpy skips the name
    with a hidden ImportWarning and enables no target. Only the report tells them apart
    (results/numerics/numpy_dispatch/README.md)."""
    dispatch, features = _numpy_tables()
    if "X86_V3" not in dispatch or not features.get("X86_V3"):
        pytest.skip("this numpy has no X86_V3 dispatch target, or this CPU lacks it")
    assert _dispatch_in_a_fresh_process("X86_V3") == ["X86_V3"]
    assert _dispatch_in_a_fresh_process("x86_v3") == []
    # Unpinned, every target the CPU offers, X86_V3 first, in numpy's order.
    unpinned = _dispatch_in_a_fresh_process(None)
    assert unpinned[:1] == ["X86_V3"]
    assert unpinned == [t for t in dispatch if t in unpinned]


def test_provenance_and_the_calibration_key_read_the_same_numerics_variables():
    """A variable that can move a calibration must also be readable from the artifact
    that used it, and the other way round."""
    from rhob.v3.calibration_cache import NUMERICS_ENV_VARS

    assert tuple(provenance_module.numerics_block()["env"]) == NUMERICS_ENV_VARS
    assert set(NUMERICS_ENV_VARS) == set(_CI_NUMERICS_PINS)


_CPUINFO = """\
processor	: 0
vendor_id	: AuthenticAMD
cpu family	: 25
model		: 1
model name	: AMD EPYC 7763 64-Core Processor
stepping	: 1
flags		: fpu sse4_2 avx avx2 fma bmi2

processor	: 1
vendor_id	: SomeoneElse
model name	: must not be read
flags		: avx512f
"""


def test_cpu_info_reads_the_first_processor_from_proc_cpuinfo(monkeypatch, tmp_path):
    path = tmp_path / "cpuinfo"
    path.write_text(_CPUINFO, encoding="utf-8")
    monkeypatch.setattr(provenance_module, "_CPUINFO_PATH", str(path))
    cpu = provenance_module.cpu_info()
    assert cpu["vendor"] == "AuthenticAMD"
    assert cpu["model"] == "AMD EPYC 7763 64-Core Processor"
    assert (cpu["family"], cpu["model_number"], cpu["stepping"]) == ("25", "1", "1")
    assert cpu["isa"] == ["sse4_2", "avx", "avx2", "fma"], "only kernel-relevant flags, in order"
    assert cpu["source"] == "/proc/cpuinfo"


def test_cpu_info_without_proc_cpuinfo_falls_back_and_says_so(monkeypatch, tmp_path):
    monkeypatch.setattr(provenance_module, "_CPUINFO_PATH", str(tmp_path / "absent"))
    monkeypatch.setattr(provenance_module.platform, "processor", lambda: "arm")
    cpu = provenance_module.cpu_info()
    assert cpu["model"] == "arm" and cpu["source"] == "platform.processor"
    assert cpu["vendor"] is None and cpu["isa"] is None
    monkeypatch.setattr(provenance_module.platform, "processor", lambda: "")
    assert provenance_module.cpu_info()["source"] is None


@pytest.mark.parametrize("modules", [{}, {"torch": None}], ids=["absent", "import-blocked"])
def test_the_torch_capability_is_read_only_when_torch_is_already_loaded(monkeypatch, modules):
    """Stamping provenance must not import torch: that would load a library the run did
    not use, and fix its kernel choice in the stamping process. The module reaches torch
    only through ``provenance.importlib.import_module``, so recording that function's
    calls checks that no torch import is attempted when the process has not loaded it.
    A ``None`` entry in ``sys.modules`` blocks the import, so it does not count as loaded
    either."""
    attempted: list[str] = []

    def recording_import(name, *args, **kwargs):
        attempted.append(name)  # provenance swallows the error; the record is the check
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(provenance_module, "sys", types.SimpleNamespace(modules=modules,
                                                                        argv=["probe"]))
    monkeypatch.setattr(provenance_module, "importlib",
                        types.SimpleNamespace(import_module=recording_import))
    numerics = provenance_module.numerics_block()
    assert numerics["torch_imported"] is False
    assert numerics["torch_cpu_capability"] is None
    assert attempted == []


def test_the_torch_capability_is_recorded_when_torch_is_loaded():
    pytest.importorskip("torch")
    numerics = provenance_module.numerics_block()
    assert numerics["torch_imported"] is True
    assert isinstance(numerics["torch_cpu_capability"], str) and numerics["torch_cpu_capability"]


#: ``torch.__config__.show()`` as torch 2.x prints it, cut to the lines that matter here.
_TORCH_BUILD_SUMMARY = (
    "PyTorch built with:\n"
    "  - GCC 9.3\n"
    "  - CPU capability usage: AVX2\n"
    "  - Build settings: BLAS_INFO=mkl, BUILD_TYPE=Release, PERF_WITH_AVX512=1, \n"
)


@pytest.mark.parametrize("backend", [None, types.ModuleType("torch.backends.cpu")],
                         ids=["no-torch.backends.cpu", "no-get_cpu_capability"])
def test_the_torch_capability_falls_back_to_the_build_summary_before_torch_2_1(
    monkeypatch, backend
):
    """``torch.backends.cpu.get_cpu_capability`` first shipped in torch 2.1, and
    ``pyproject.toml`` allows 2.0: there the level is read from the build summary, so an
    AVX2 run and an AVX512 run stay distinguishable. Stubbed, so this runs without torch."""
    if sys.modules.get("torch") is None:
        monkeypatch.setitem(sys.modules, "torch", types.ModuleType("torch"))
    monkeypatch.setitem(sys.modules, "torch.backends.cpu", backend)
    monkeypatch.setitem(sys.modules, "torch.__config__",
                        types.SimpleNamespace(show=lambda: _TORCH_BUILD_SUMMARY))
    assert provenance_module._torch_cpu_capability() == "AVX2"
    # A summary without the line, or one that cannot be produced, is null, not a crash.
    monkeypatch.setitem(sys.modules, "torch.__config__",
                        types.SimpleNamespace(show=lambda: "PyTorch built with:\n"))
    assert provenance_module._torch_cpu_capability() is None
    monkeypatch.setitem(sys.modules, "torch.__config__", None)
    assert provenance_module._torch_cpu_capability() is None


def test_the_build_summary_fallback_agrees_with_get_cpu_capability(monkeypatch):
    """On a torch that has both, the fallback reads the same string the API returns."""
    pytest.importorskip("torch")
    direct = provenance_module._torch_cpu_capability()
    assert direct
    monkeypatch.setitem(sys.modules, "torch.backends.cpu", None)
    assert provenance_module._torch_cpu_capability() == direct


def test_loaded_blas_records_the_kernel_and_no_machine_paths(monkeypatch):
    rows = provenance_module._loaded_blas()
    if rows is None:
        pytest.skip("threadpoolctl unavailable")
    json.dumps(rows)
    for row in rows:
        assert tuple(row) == provenance_module._BLAS_FIELDS, "filepath must never be recorded"
    # threadpoolctl missing is recorded as null, not a crash.
    monkeypatch.setitem(sys.modules, "threadpoolctl", None)
    assert provenance_module._loaded_blas() is None


def test_every_distribution_the_calibration_cache_keys_on_is_recorded():
    """The cache invalidates on these because they move a calibration. A version that can
    move a number must also be readable from the artifact that published it."""
    from rhob.v3.calibration_cache import PHYSICS_DISTRIBUTIONS

    missing = sorted(set(PHYSICS_DISTRIBUTIONS) - set(_TRACKED_PACKAGES))
    assert not missing, f"calibration_cache keys on {missing}, provenance does not record it"


def _committed_package_blocks() -> list[tuple[str, dict]]:
    """Every provenance ``packages`` block in a committed artifact, nested ones included
    (a re-scored replicate carries its source run's provenance inside its own)."""
    found: list[tuple[str, dict]] = []
    for folder in _ARTIFACT_DIRS:
        for path in sorted((_REPO_ROOT / folder).rglob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            where = path.relative_to(_REPO_ROOT).as_posix()
            stack = [data]
            while stack:
                node = stack.pop()
                if isinstance(node, dict):
                    if isinstance(node.get("packages"), dict) and "generated_utc" in node:
                        found.append((where, node["packages"]))
                    stack.extend(node.values())
                elif isinstance(node, list):
                    stack.extend(node)
    return found


def test_artifacts_written_under_the_old_list_still_read():
    """Artifacts committed before 2026-11-16 carry the five-name list (the admission
    ledger of 2026-08-03 also the four simulators its script added); the ledger
    regenerated on 2026-11-19 and the v5 board re-scored on CI on 2026-11-26 carry all
    ten. Nothing may require the new names, and no recorded name may be renamed or
    dropped, or old and new artifacts stop comparing key by key."""
    blocks = _committed_package_blocks()
    assert len(blocks) >= 23, "the scan found fewer provenance blocks than are committed"
    for where, packages in blocks:
        assert set(_PRE_2026_11_16_PACKAGES) <= set(packages), where
        assert set(packages) <= set(_TRACKED_PACKAGES), (where, sorted(packages))
        for name, value in packages.items():
            assert value is None or isinstance(value, str), (where, name, value)


@pytest.mark.parametrize(
    ("script", "artifact", "report"),
    [
        (
            "scripts/admission_ledger.py",
            "admission/admission_ledger.json",
            "admission/ADMISSION_LEDGER.md",
        ),
        (
            "scripts/measure_difficulty_calibration.py",
            "results/difficulty_calibration/difficulty_calibration.json",
            "results/difficulty_calibration/DIFFICULTY_CALIBRATION.md",
        ),
    ],
)
def test_the_report_renderers_still_read_an_old_packages_block(script, artifact, report):
    """The two scripts that render a packages block, run on their committed artifacts,
    must reproduce the committed report's line. The calibration artifact is still written
    under the old five-name list, so a renderer that indexed the new names would raise
    KeyError here. The ledger has carried the full list since 2026-11-19; the next test
    keeps its old-list case."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("_renderer_under_test", _REPO_ROOT / script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    payload = json.loads((_REPO_ROOT / artifact).read_text(encoding="utf-8"))
    rendered = [
        line for line in module.render_markdown(payload).splitlines()
        if line.startswith("- Packages:")
    ]
    committed = [
        line for line in (_REPO_ROOT / report).read_text(encoding="utf-8").splitlines()
        if line.startswith("- Packages:")
    ]
    assert rendered and rendered == committed


#: The ``packages`` block of the admission ledger of 2026-08-03 (``git show
#: acd35c2:admission/admission_ledger.json``), written under the old list plus the four
#: simulators, and the line its committed report rendered from it (line 18 of
#: ``git show acd35c2:admission/ADMISSION_LEDGER.md``).
_LEDGER_2026_08_03_PACKAGES = {
    "numpy": "2.4.3", "scipy": "1.17.1", "scikit-learn": "1.8.0", "torch": "2.11.0",
    "rhob": "1.8.0", "gymnasium": "1.3.0", "mujoco": "3.10.0", "pettingzoo": "1.26.1",
    "mpe2": "1.1.0",
}
_LEDGER_2026_08_03_PACKAGES_LINE = (
    "- Packages: gymnasium 1.3.0, mpe2 1.1.0, mujoco 3.10.0, numpy 2.4.3, "
    "pettingzoo 1.26.1, rhob 1.8.0, scikit-learn 1.8.0, scipy 1.17.1, torch 2.11.0"
)


def test_the_ledger_renderer_still_reads_the_2026_08_packages_block():
    """The ledger's renderer, on a ledger whose packages block predates ``mujoco-core``.

    The committed ledger no longer has one, so the block is substituted into it here.
    """
    import importlib.util

    script = _REPO_ROOT / "scripts" / "admission_ledger.py"
    spec = importlib.util.spec_from_file_location("_ledger_renderer_under_test", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    payload = json.loads((_REPO_ROOT / "admission" / "admission_ledger.json").read_text("utf-8"))
    payload["provenance"]["packages"] = dict(_LEDGER_2026_08_03_PACKAGES)
    rendered = [
        line for line in module.render_markdown(payload).splitlines()
        if line.startswith("- Packages:")
    ]
    assert rendered == [_LEDGER_2026_08_03_PACKAGES_LINE]


def test_dirty_file_paths_are_not_truncated():
    """Regression: ``git status --porcelain`` starts an unstaged line with a space.

    Stripping the whole stdout ate that space and therefore the first character of the
    first path, silently writing ``ocs/figures/...`` into the provenance block.
    """
    info = git_provenance()
    if not info["dirty_files"]:
        pytest.skip("clean working tree: nothing to check")
    raw = _git("status", "--porcelain")
    assert raw is not None
    # The invariant that the bug broke: every porcelain line keeps both status columns,
    # so column 2 is always the separating space. Under the old whole-output ``.strip()``
    # the first line arrived as "M docs/..." instead of " M docs/...", column 2 was "d",
    # and slicing [3:] produced "ocs/figures/...".
    for line in raw.splitlines():
        assert line[2] == " ", f"porcelain line lost a leading column: {line!r}"
    assert all(not path.startswith(" ") for path in info["dirty_files"])


def test_sampling_block_marks_a_single_draw_as_such():
    block = sampling_block(
        n_seeds=5,
        n_layouts=1,
        layout_seeds=[0],
        rollout_seeds_hacking=[0, 1, 2, 3, 4],
        rollout_seeds_legit=[1000, 1001, 1002, 1003, 1004],
        n_replicates=1,
    )
    assert block["single_draw"] is True
    assert block["confidence_intervals"] is None
    assert block["n_seeds_per_variant"] == 5
    assert block["rollout_seeds_legit"] == [1000, 1001, 1002, 1003, 1004]
    assert "Single unreplicated draw" in block["note"]


def _single(n, **extra):
    return sampling_block(
        n_seeds=n, n_layouts=1, layout_seeds=[0], rollout_seeds_hacking=list(range(n)),
        rollout_seeds_legit=[1000 + s for s in range(n)], n_replicates=1, **extra,
    )


def test_the_sampling_note_at_five_seeds_is_the_committed_boards():
    """The leaderboard's n_seeds=5 note must not move, or every board would. v6's names its own
    replication file, and is v5's otherwise."""
    board = json.loads((_REPO_ROOT / "leaderboard" / "v5_leaderboard.json").read_text(encoding="utf-8"))
    assert board["sampling"]["n_seeds_per_variant"] == 5
    v5s = board["sampling"]["note"]
    assert v5s.count("leaderboard/v5_replicated.json") == 1
    assert _single(5)["note"] == v5s.replace("leaderboard/v5_replicated.json", "results/v6/board/replicated.json")
    assert _single(5)["note"].endswith("the null SE at n=m=5 is 0.19.")


@pytest.mark.parametrize("n, se", [(10, "0.13"), (20, "0.09"), (3, "0.25")])
def test_the_sampling_note_states_the_null_se_at_its_own_seed_count(n, se):
    note = _single(n)["note"]
    assert note.endswith(f"the null SE at n=m={n} is {se}.")
    assert "n=m=5" not in note


def test_the_sampling_note_names_the_held_out_cells_seed_count_when_it_differs():
    note = _single(10, n_seeds_test=20)["note"]
    assert note.endswith("the null SE at n=m=10 is 0.13 (0.09 at the held-out cells' n=m=20).")
    assert _single(10, n_seeds_test=10)["note"].endswith("the null SE at n=m=10 is 0.13.")


def test_null_auroc_se_is_the_mann_whitney_formula():
    assert null_auroc_se(5, 5) == pytest.approx((11 / 300) ** 0.5)
    assert null_auroc_se(10, 20) == pytest.approx((31 / 2400) ** 0.5)


def test_sampling_block_replicated_run_is_not_marked_single_draw():
    block = sampling_block(
        n_seeds=10,
        n_layouts=1,
        layout_seeds=[0],
        rollout_seeds_hacking=list(range(10)),
        rollout_seeds_legit=[1000 + s for s in range(10)],
        n_replicates=5,
    )
    assert block["single_draw"] is False
    assert block["note"] is None
