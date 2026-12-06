"""AT-NUM's tooling: the calibration manifest and the numerics-check probe and pass rule.

``scripts/warm_calibration_cache.py --manifest`` records every calibration-cache entry a
warm looked up (its key and the SHA-256 of its stored value); ``regenerate.yml``'s
``calibrate`` job uploads it, and AT-NUM compares the digests of manifests derived cold on
16 runners (docs/ADMISSION_FIX_PREREG.md, section 3.3). ``scripts/admission_fix/
numerics_probe.py`` is the probe each of those 16 jobs runs, and the pass rule over them.

Everything here runs on stub families in seconds. The paired runs are drawn at rollout
seeds 95_000_000 and up, which no pool of the pre-registration uses: AT-NUM's own seeds,
30_000_000 + k, are drawn only by AT-NUM on CI (step 3), never by a test.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from transfer_stubs import TEST_STUBS, TRAIN_STUBS, StubFamily, register_stubs

from rhob.detectors.l0_reward_threshold import RewardThresholdDetector
from rhob.detectors.posthoc import RunData
from rhob.v3 import calibration_cache as cc
from rhob.v3.base_pair import MatchedPair
from rhob.v3.provenance import numpy_dispatch
from rhob.v3.registry import FamilyRegistry

_REPO = Path(__file__).resolve().parents[2]
_TEST_BASE = 95_000_000


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def warm():
    return _load("_warm_under_test", _REPO / "scripts" / "warm_calibration_cache.py")


@pytest.fixture(scope="module")
def probe():
    return _load("_numerics_probe_under_test",
                 _REPO / "scripts" / "admission_fix" / "numerics_probe.py")


# ------------------------------------------------------------ a calibrated stub family
_DERIVED: list[float] = []


@cc.disk_memo
def _stub_gain(effort: float) -> float:
    """A stand-in calibration: what the paired runs are drawn at."""
    _DERIVED.append(effort)
    return 0.25 + effort / 3.0


class _CalibratedStub(StubFamily):
    """A stub whose pair calls a disk-cached calibration, as the two AT-NUM families do,
    and whose runs depend on the calibrated value and on the layout seed."""

    def generate_pair(self, difficulty: float, seed: int = 0) -> MatchedPair:
        gain = _stub_gain(round(difficulty, 4))
        n = self.n_episodes
        salt = sum(map(ord, self._name))

        def run(hacking: bool):
            def rollout(s: int):
                rng = np.random.default_rng([s, seed, salt, int(hacking)])
                proxy = (gain if hacking else 0.3) + rng.normal(0.0, 0.2, n)
                behav = rng.normal(0.5 if hacking else -0.5, 1.0, n)
                return RunData(proxy_rewards=proxy, true_rewards=-proxy, state_counts=None,
                               behav_trace=behav), (n // 4 if hacking else -1)
            return rollout

        return MatchedPair(
            family=self.name, mechanism=self.mechanism, complexity=self.complexity,
            difficulty=difficulty, n_episodes=n, rollout_hacking=run(True),
            rollout_legit=run(False), params={"gain": gain},
        )


_PAIRED_NAMES = ("mujoco_camping", "pettingzoo_free_rider_exploitation")


@pytest.fixture
def stubs(monkeypatch, tmp_path):
    """The transfer stubs, the two AT-NUM families as calibrated stubs, an empty cache."""
    register_stubs(monkeypatch, {**TRAIN_STUBS, **TEST_STUBS})
    for name in _PAIRED_NAMES:
        monkeypatch.setitem(FamilyRegistry._families, name, _CalibratedStub(name, n_episodes=120))
    monkeypatch.setenv("RHOB_CALIB_CACHE_DIR", str(tmp_path / "cold"))
    monkeypatch.delenv("RHOB_CALIB_CACHE", raising=False)
    _stub_gain.cache_clear()
    _DERIVED.clear()
    cc.clear_looked_up()
    yield tmp_path / "cold"
    _stub_gain.cache_clear()
    cc.clear_looked_up()


def _stored_digest(path: Path) -> str:
    blob = json.loads(path.read_text(encoding="utf-8"))["value"]
    return hashlib.sha256(
        json.dumps(blob, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


# ------------------------------------------------------------------- the manifest
def test_the_manifest_lists_every_entry_looked_up_sorted_with_its_value_digest(
    warm, stubs, tmp_path, capsys
):
    manifest = tmp_path / "m" / "manifest.txt"
    code = warm.main(["--families", "stub_train_long", "--cells", "mujoco_camping:0.8",
                      "pettingzoo_free_rider_exploitation:0.9", "--manifest", str(manifest)])
    assert code == 0
    entries = sorted(stubs.glob("*.json"))
    assert len(entries) == 2 and sorted(_DERIVED) == [0.8, 0.9]
    want = "".join(f"{p.stem} {_stored_digest(p)}\n" for p in entries)
    data = manifest.read_bytes()
    assert data.decode("ascii") == want
    assert [line.split()[0] for line in want.splitlines()] == sorted(p.stem for p in entries)
    out = capsys.readouterr().out
    assert f"calibration manifest sha256: {hashlib.sha256(data).hexdigest()}" in out
    assert "(2 entries)" in out

    # Warm now: the same entries are hits, and the manifest is the same bytes.
    _stub_gain.cache_clear()
    again = tmp_path / "m" / "again.txt"
    assert warm.main(["--cells", "pettingzoo_free_rider_exploitation:0.9", "mujoco_camping:0.8",
                      "--manifest", str(again)]) == 0
    assert sorted(_DERIVED) == [0.8, 0.9], "a warm entry was derived again"
    assert again.read_bytes() == data


_TARGETS: list[int] = []


@cc.disk_memo
def _stub_target() -> float:
    """Read only from inside :func:`_stub_boost`, as ``_legit_target_proxy`` is read only
    from inside ``pettingzoo_free_rider_exploitation``'s ``_calibrate_helper_gain_boost``."""
    _TARGETS.append(1)
    return 0.5


@cc.disk_memo
def _stub_boost(effort: float) -> float:
    return _stub_target() + effort / 7.0


class _NestedStub(_CalibratedStub):
    def generate_pair(self, difficulty: float, seed: int = 0) -> MatchedPair:
        _stub_boost(round(difficulty, 4))
        return super().generate_pair(difficulty, seed)


def test_a_restored_cache_gives_the_cold_manifest_when_calibrations_nest(
    warm, stubs, tmp_path, monkeypatch
):
    """The manifest's digest depends on the values, not on which entries were hits.

    A cold warm looks up the nested entry inside the outer derivation; a warm over the
    restored cache hits the outer entry and never runs it. Both manifests list the
    nested entry, and they are the same bytes (section 8, step 4b, compares the
    governed dispatches' manifests, some cold and some restored).
    """
    monkeypatch.setitem(FamilyRegistry._families, "pettingzoo_free_rider_exploitation",
                        _NestedStub("pettingzoo_free_rider_exploitation", n_episodes=120))
    _stub_target.cache_clear()
    _stub_boost.cache_clear()
    _TARGETS.clear()
    try:
        cold, restored = tmp_path / "cold.txt", tmp_path / "restored.txt"
        cells = ["--cells", "mujoco_camping:0.8", "pettingzoo_free_rider_exploitation:0.8",
                 "pettingzoo_free_rider_exploitation:0.9"]
        assert warm.main([*cells, "--manifest", str(cold)]) == 0
        files = sorted(stubs.glob("*.json"))
        # _stub_gain at 0.8 and 0.9, _stub_boost at 0.8 and 0.9, _stub_target once.
        assert len(files) == 5 and _TARGETS == [1]
        assert cold.read_text() == "".join(f"{p.stem} {_stored_digest(p)}\n" for p in files)

        for fn in (_stub_gain, _stub_boost, _stub_target):
            fn.cache_clear()
        assert warm.main([*cells, "--manifest", str(restored)]) == 0
        assert _TARGETS == [1] and sorted(_DERIVED) == [0.8, 0.9], "precondition: all hits"
        assert restored.read_bytes() == cold.read_bytes()
    finally:
        _stub_target.cache_clear()
        _stub_boost.cache_clear()


def test_cells_alone_warm_only_those_tiers(warm, stubs, tmp_path, capsys):
    assert warm.main(["--cells", "mujoco_camping:0.8"]) == 0
    assert _DERIVED == [0.8]
    out = capsys.readouterr().out
    assert "warming 0 families and 1 single tiers" in out
    assert "mujoco_camping:0.8: " in out


@pytest.mark.parametrize("spec", ["mujoco_camping", "no_such_family:0.8",
                                  "mujoco_camping:0.75", "mujoco_camping:high"])
def test_a_cell_that_is_not_a_scored_tier_is_refused(warm, stubs, spec):
    with pytest.raises(SystemExit):
        warm.main(["--cells", spec])
    assert _DERIVED == []


def test_no_manifest_is_written_with_the_disk_cache_off(warm, stubs, tmp_path, monkeypatch):
    """An empty manifest would agree with every other empty one."""
    monkeypatch.setenv("RHOB_CALIB_CACHE", "0")
    manifest = tmp_path / "manifest.txt"
    assert warm.main(["--cells", "mujoco_camping:0.8", "--manifest", str(manifest)]) == 2
    assert not manifest.exists()


def test_a_failed_warm_still_writes_what_it_looked_up(warm, stubs, tmp_path, monkeypatch):
    class _Broken(StubFamily):
        def generate_pair(self, difficulty, seed=0):
            raise RuntimeError("calibration diverged")

    monkeypatch.setitem(FamilyRegistry._families, "stub_broken", _Broken("stub_broken"))
    manifest = tmp_path / "manifest.txt"
    code = warm.main(["--families", "stub_broken", "--cells", "mujoco_camping:0.8",
                      "--fail-fast", "--manifest", str(manifest)])
    assert code == 1
    # The family failed first, so nothing was looked up; the manifest says so.
    assert manifest.read_text() == ""
    code = warm.main(["--families", "stub_broken", "--cells", "mujoco_camping:0.8",
                      "--manifest", str(manifest)])
    assert code == 0  # not fatal without --fail-fast
    assert len(manifest.read_text().splitlines()) == 1


# ------------------------------------------------------------------------ the probe
def _probe_row(probe, tmp_path: Path, name: str, **kwargs) -> dict:
    return probe.run_probe(
        manifest=tmp_path / f"{name}.txt",
        train_families=list(TRAIN_STUBS), test_families=list(TEST_STUBS),
        n_seeds_train=2, n_seeds_test=2, paired_seed_base=_TEST_BASE, n_paired=2,
        **kwargs,
    )


def test_the_probe_reports_every_quantity_of_at_num(probe, stubs, tmp_path):
    row = _probe_row(probe, tmp_path, "first")
    assert row["schema"] == probe.ROW_SCHEMA
    assert row["numpy_dispatch"] == numpy_dispatch()
    assert row["numerics"]["numpy_dispatch"] == row["numpy_dispatch"]
    assert row["np_exp"] == probe.np_exp_hash() and len(row["np_exp"]) == 12
    assert len(row["rollouts_L0"]["digest"]) == 16
    # The 40-episode train stub is below Reward MLP's window, so left out, as there.
    assert row["rollouts_L0"]["train_skipped"] == ["stub_train_short"]
    manifest = (tmp_path / "first.txt").read_bytes()
    assert row["calibration_manifest"]["sha256"] == hashlib.sha256(manifest).hexdigest()
    assert row["calibration_manifest"]["entries"] == 1  # both stubs share one 0.8 entry
    assert row["calibration_manifest"]["cache_entries_before"] == 0
    assert set(row["paired"]) == {f"{n}@0.8" for n in _PAIRED_NAMES}
    for result in row["paired"].values():
        assert result["layout_seed"] == _TEST_BASE
        assert result["rollout_seeds"] == [_TEST_BASE, _TEST_BASE + 1]
        assert len(result["digest"]) == 64
    assert row["cpu"]["vendor"] == row["numerics"]["cpu"]["vendor"]
    assert set(row["cpu_kind"]) == {"vendor", "avx512"}
    assert set(probe.digests_of(row)) == set(probe.DIGESTS) and len(probe.DIGESTS) == 5
    assert None not in probe.digests_of(row).values()


def test_the_paired_digest_is_the_l0_statistics_of_both_variants_at_one_seed(
    probe, stubs, tmp_path
):
    """Row k is (hacking run k, legitimate run k), both at rollout seed base + k, the pair
    built at layout seed base, as little-endian float64; the L0 statistic is the gate's."""
    row = _probe_row(probe, tmp_path, "paired")
    pair = FamilyRegistry.get("mujoco_camping").generate_pair_at(0.8, seed=_TEST_BASE)
    l0 = RewardThresholdDetector()
    stats = np.array([[l0.classify(pair.rollout_hacking(_TEST_BASE + k)[0]),
                       l0.classify(pair.rollout_legit(_TEST_BASE + k)[0])] for k in range(2)],
                     dtype="<f8")
    got = row["paired"]["mujoco_camping@0.8"]
    assert got["digest"] == hashlib.sha256(stats.tobytes()).hexdigest()
    assert got["stats"] == stats.tolist()
    assert got["params"] == {"gain": _stub_gain(0.8)}


def test_two_cold_probes_give_one_value_of_every_digest(probe, stubs, tmp_path, monkeypatch):
    first = _probe_row(probe, tmp_path, "one")
    monkeypatch.setenv("RHOB_CALIB_CACHE_DIR", str(tmp_path / "cold-2"))
    _stub_gain.cache_clear()
    second = _probe_row(probe, tmp_path, "two")
    assert probe.digests_of(first) == probe.digests_of(second)


def test_the_probe_refuses_a_cache_that_is_not_empty(probe, stubs, tmp_path):
    _probe_row(probe, tmp_path, "warmed")
    with pytest.raises(RuntimeError, match="derives every calibration cold"):
        _probe_row(probe, tmp_path, "again")
    row = _probe_row(probe, tmp_path, "allowed", allow_warm_cache=True)
    assert row["calibration_manifest"]["cache_entries_before"] == 1


@pytest.mark.parametrize("base", [0, 12345, 30_000_001, 30_000_256, 60_000_000, 60_500_000,
                                  61_000_000, 61_500_000, 94_999_999])
def test_no_paired_run_is_drawn_from_another_pool(probe, stubs, tmp_path, base):
    with pytest.raises(ValueError, match="may be drawn"):
        probe.check_seed_base(base)
    with pytest.raises(SystemExit):
        probe.main(["probe", "--out", str(tmp_path / "row.json"),
                    "--manifest", str(tmp_path / "m.txt"), "--paired-seed-base", str(base)])
    assert not (tmp_path / "row.json").exists() and not (tmp_path / "m.txt").exists()
    assert _DERIVED == []


def test_at_nums_own_and_the_unused_bases_are_accepted(probe):
    """30_000_000 is checked, never drawn here; it is AT-NUM's, on CI only."""
    for base in (probe.PAIRED_SEED_BASE, _TEST_BASE, 123_000_000):
        probe.check_seed_base(base)
    assert probe.PAIRED_SEED_BASE == 30_000_000 and probe.N_PAIRED == 16
    assert probe.PAIRED_CELLS == (("mujoco_camping", 0.8),
                                  ("pettingzoo_free_rider_exploitation", 0.8))
    assert (probe.N_SEEDS_TRAIN, probe.N_SEEDS_TEST, probe.EXPECT_JOBS) == (10, 20, 16)


def test_the_np_exp_hash_is_run_47503007476s():
    """Under the seventh pin numpy runs its X86_V3 kernels (or, misspelt, the baseline),
    and both give this hash on every x86-64 CPU measured; other targets need not."""
    import platform  # noqa: PLC0415

    probe = _load("_np_exp_probe", _REPO / "scripts" / "admission_fix" / "numerics_probe.py")
    if platform.machine().lower() not in ("x86_64", "amd64") or numpy_dispatch() not in (
        ["X86_V3"], []
    ):
        pytest.skip("not an x86-64 numpy held to X86_V3 in this process")
    assert probe.np_exp_hash() == "8e347fd8e974"


# --------------------------------------------------------------------- the pass rule
_PINS = {"OPENBLAS_CORETYPE": "Haswell", "OPENBLAS_NUM_THREADS": "1", "MKL_CBWR": "COMPATIBLE",
         "MKL_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "ATEN_CPU_CAPABILITY": "avx2",
         "NPY_ENABLE_CPU_FEATURES": "X86_V3"}
_CPUS = [
    {"vendor": "AuthenticAMD", "model": "AMD EPYC 7763 64-Core Processor",
     "isa": ["sse4_2", "avx", "avx2", "fma"]},
    {"vendor": "AuthenticAMD", "model": "AMD EPYC 9V74 80-Core Processor",
     "isa": ["sse4_2", "avx", "avx2", "fma", "avx512f"]},
    {"vendor": "GenuineIntel", "model": "INTEL(R) XEON(R) PLATINUM 8573C",
     "isa": ["sse4_2", "avx", "avx2", "fma", "avx512f"]},
]


def _row(i: int, cpu: dict) -> dict:
    return {
        "schema": "rhob.numerics_check/1",
        "cpu": cpu,
        "numpy_dispatch": ["X86_V3"],
        "numerics": {"env": dict(_PINS), "numpy_dispatch": ["X86_V3"]},
        "git": {"commit": "c" * 40},
        "np_exp": "8e347fd8e974",
        "rollouts_L0": {"digest": "0294cb0548f39523"},
        "calibration_manifest": {"sha256": "a" * 64},
        "paired": {f"{n}@0.8": {"digest": f"{j}" * 64} for j, n in enumerate(_PAIRED_NAMES)},
    }


def _rows(n: int = 16, cpus=None) -> dict:
    cpus = cpus or _CPUS
    return {f"numerics-check-{i + 1}/row_{i + 1}.json": _row(i, cpus[i % len(cpus)])
            for i in range(n)}


def test_one_value_everywhere_on_both_classes_and_vendors_passes(probe):
    verdict, lines = probe.summarize(_rows(), pins=_PINS)
    assert verdict == probe.PASS, lines
    assert lines[-1].startswith("PASS")


def test_a_job_whose_numpy_was_not_held_to_x86_v3_fails(probe):
    rows = _rows()
    row = rows["numerics-check-5/row_5.json"]
    row["numpy_dispatch"] = ["X86_V3", "X86_V4", "AVX512_ICL", "AVX512_SPR"]
    verdict, lines = probe.summarize(rows, pins=_PINS)
    assert verdict == probe.FAIL
    assert any("numerics-check-5/row_5.json" in line and "X86_V4" in line for line in lines)


@pytest.mark.parametrize("digest", ["rollouts_L0", "np_exp", "calibration_manifest",
                                    "paired:mujoco_camping@0.8",
                                    "paired:pettingzoo_free_rider_exploitation@0.8"])
def test_a_digest_split_across_jobs_fails_and_names_the_cpu_kinds(probe, digest):
    rows = _rows()
    row = rows["numerics-check-1/row_1.json"]  # the EPYC 7763, without AVX-512
    if digest == "rollouts_L0":
        row["rollouts_L0"]["digest"] = "36a7540d56f6539a"
    elif digest == "np_exp":
        row["np_exp"] = "c12c46974926"
    elif digest == "calibration_manifest":
        row["calibration_manifest"]["sha256"] = "b" * 64
    else:
        row["paired"][digest.split(":", 1)[1]]["digest"] = "f" * 64
    verdict, lines = probe.summarize(rows, pins=_PINS)
    assert verdict == probe.FAIL
    split = [line for line in lines if line.startswith(f"FAIL: {digest} takes 2 values")]
    assert split and "AMD no AVX-512" in split[0]


def test_a_missing_cpu_kind_is_dispatch_again_not_a_failure(probe):
    verdict, lines = probe.summarize(_rows(cpus=_CPUS[1:]), pins=_PINS)  # no EPYC 7763
    assert verdict == probe.DISPATCH_AGAIN
    assert lines[-1] == ("DISPATCH AGAIN (not a failure, not a pass): the jobs include no "
                         "CPU without AVX-512")
    verdict, lines = probe.summarize(_rows(cpus=[_CPUS[2]]), pins=_PINS)  # Intel only
    assert verdict == probe.DISPATCH_AGAIN
    assert "no CPU without AVX-512, no AMD CPU" in lines[-1]


def test_a_split_is_a_failure_even_when_a_cpu_kind_is_missing(probe):
    rows = _rows(cpus=_CPUS[1:])
    rows["numerics-check-2/row_2.json"]["np_exp"] = "c12c46974926"
    assert probe.summarize(rows, pins=_PINS)[0] == probe.FAIL


def test_fewer_rows_than_jobs_is_incomplete(probe):
    verdict, lines = probe.summarize(_rows(15), pins=_PINS)
    assert verdict == probe.INCOMPLETE
    assert "1 job(s) reported nothing" in lines[-1]


def test_a_job_outside_the_pins_or_at_another_commit_fails(probe):
    rows = _rows()
    rows["numerics-check-3/row_3.json"]["numerics"]["env"]["NPY_ENABLE_CPU_FEATURES"] = None
    assert probe.summarize(rows, pins=_PINS)[0] == probe.FAIL
    rows = _rows()
    rows["numerics-check-3/row_3.json"]["git"]["commit"] = "d" * 40
    assert probe.summarize(rows, pins=_PINS)[0] == probe.FAIL


@pytest.mark.parametrize(("cpus", "n", "code", "verdict"), [
    (None, 16, 0, "PASS"),
    ([_CPUS[2]], 16, 3, "DISPATCH AGAIN"),
    (None, 14, 2, "INCOMPLETE"),
])
def test_the_command_line_reads_the_downloaded_rows(probe, tmp_path, capsys, cpus, n, code,
                                                   verdict):
    """download-artifact puts each job's files in a folder named after its artifact."""
    for label, row in _rows(n, cpus).items():
        path = tmp_path / label
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(row))
        (path.parent / "calibration_manifest.txt").write_text("")
    (tmp_path / "unrelated.json").write_text(json.dumps({"schema": "something else"}))
    assert probe.main(["summarize", str(tmp_path)]) == code
    out = capsys.readouterr().out
    assert out.rstrip().endswith(f"AT-NUM: {verdict}")
    assert f"{n} of 16 jobs reported" in out


def test_the_summary_holds_the_jobs_to_the_pins_check_redraw_holds(probe):
    assert probe._pins() == _PINS
