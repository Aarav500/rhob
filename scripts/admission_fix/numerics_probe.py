"""AT-NUM's probe and its pass rule (docs/ADMISSION_FIX_PREREG.md, section 3.3).

``regenerate.yml``'s ``numerics-check`` mode runs ``probe`` on 16 hosted runners at once,
each under the workflow's seven numerics pins and each starting from an EMPTY calibration
cache, and then ``summarize`` over their rows. One job's row reports:

1. ``numpy_dispatch``: the dispatch targets numpy enabled
   (:func:`rhob.v3.provenance.numpy_dispatch`), and the job's CPU (vendor, model,
   whether it has AVX-512);
2. ``rollouts_L0``, the SHA-256 (16 hex digits) of the proxy rewards of the transfer
   experiment's L0 rollouts, and ``np_exp``, the SHA-256 (12 hex digits) of ``np.exp``
   over ``np.linspace(-40, 40, 400001)``, both exactly as CI run 47503007476's probe
   computed them (``git show 2d5e283:.github/workflows/diag-reward-mlp.yml``, its
   ``dump()`` for L0 and ``probe_exp()``; results/numerics/numpy_dispatch/README.md);
3. ``calibration_manifest``: the SHA-256 of the manifest that
   ``scripts/warm_calibration_cache.py --manifest`` writes while deriving, cold, the
   calibrations of the transfer experiment's 14 train and test families and of
   ``mujoco_camping`` and ``pettingzoo_free_rider_exploitation`` at difficulty 0.8;
4. ``paired``: for those two families at 0.8, the SHA-256 of the float64 run-level L0
   statistics of 16 paired runs, both variants at rollout seed ``30_000_000 + k``,
   k = 0..15 (the calibration pool of section 3.2, inside its pilot range), at the
   calibrated parameter this job derived. The pair is built at layout seed 30_000_000
   (the pool's layout seed "where a call takes one"). The paired runs are the
   calibration-precision rule's own (section 3.5, :mod:`rhob.v3.precision_rule`): pair
   k's hacking run is ``pair.rollout_hacking(30_000_000 + k)`` and its legitimate run is
   the rule's paired legitimate run on that same random stream (the family's adapter's
   ``paired_legit``), not ``pair.rollout_legit(30_000_000 + k)``, which the families
   offset by 1,000 seeds so that the gate's two arms never share a stream, and which
   would put the legitimate side on main-sample pair k + 1,000's stream instead. So the
   digest measures the runs the calibration job evaluates, inside k < 16. The run-level
   L0 statistic is the gate's, ``RewardThresholdDetector().classify``: the mean proxy
   reward over the scored window (the last 100 episodes). The digest is over the
   little-endian float64 array of shape (16, 2), row k = (hacking run k, legitimate run k).

``summarize`` applies the pass rule: every job reports ``["X86_V3"]``; each of the five
digests (``rollouts_L0``, ``np_exp``, the manifest's, the two paired-run digests) takes
one value across the 16 jobs; and the jobs include at least one CPU without AVX-512, one
with it, one AMD and one Intel. A run whose jobs miss a required CPU kind is not a
failure: it is reported as DISPATCH AGAIN. Trajectory MLP and the shipped float32 Reward
MLP are outside the test (their vendor split is known and the pin does not address it).
A job whose probe raised writes a row with its error and its CPU instead, and the summary
names every replica that reported no result (INCOMPLETE): the failed jobs are re-run, and
a job that keeps failing the same way is a finding, not infrastructure (section 8's
failure rule (a)).

Usage (from the repository root, under the pins)::

    # regenerate.yml's numerics-check mode, one replica per job (AT-NUM; CI only):
    python scripts/admission_fix/numerics_probe.py probe --at-num --replica N \
        --out ROW.json --manifest M.txt
    # exercising the code paths anywhere else:
    python scripts/admission_fix/numerics_probe.py probe --paired-seed-base 95000000 \
        --n-paired 2 --out ROW.json --manifest M.txt
    python scripts/admission_fix/numerics_probe.py summarize DIR [--expect-jobs 16]

The paired runs are drawn at AT-NUM's seeds, the calibration pool's ``30_000_000 + k``
for k = 0..15, only with ``--at-num``, which the numerics-check mode passes; it fixes the
base and the count, so this script can never draw past k = 15 into the rest of the pool
(the pilots' and the main sample's seeds, section 3.5). Without it a base must be given,
at or above 95_000_000, which no pool of the pre-registration uses. AT-NUM itself is run
on CI in step (3); it is not run here.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Optional, Sequence

# numpy is imported where it is used, not here: on a CPU without X86_V3 the seventh pin
# makes numpy refuse to import, and the probe must still be able to write a row that
# names that CPU and the error (failure_row).

# Import rhob from THIS checkout (tests/test_scripts_run_their_own_checkout.py explains why).
_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "src"))

#: The pass rule's dispatch report.
PINNED_NUMPY_DISPATCH = ["X86_V3"]
#: The two families AT-NUM derives at one tier and rolls out in pairs.
PAIRED_CELLS: tuple[tuple[str, float], ...] = (
    ("mujoco_camping", 0.8),
    ("pettingzoo_free_rider_exploitation", 0.8),
)
#: The calibration pool's base (section 3.2): rollout seeds 30_000_000 + k, k = 0..15.
PAIRED_SEED_BASE = 30_000_000
N_PAIRED = 16
#: Bases below this other than PAIRED_SEED_BASE are refused: every pool of the
#: pre-registration lies below it, and only the probe's own seeds may be drawn.
_TEST_SEED_FLOOR = 95_000_000
#: The transfer experiment's design, as run 47503007476's probe rolled it out.
N_SEEDS_TRAIN = 10
N_SEEDS_TEST = 20
#: The transfer runs hashed here are v5's (layout 0), because the digest is compared with v5's.
V5_TEST_SEED_BASE = 50_000
#: How many jobs the numerics-check mode runs.
EXPECT_JOBS = 16

#: The five digests that must each take one value across the jobs.
DIGESTS = ("rollouts_L0", "np_exp", "calibration_manifest", *(f"paired:{f}@{d}" for f, d in PAIRED_CELLS))

ROW_SCHEMA = "rhob.numerics_check/1"


def _load_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _transfer_script():
    return _load_script("_numcheck_cft", _REPO / "scripts" / "cross_family_transfer.py")


def _warm_script():
    return _load_script("_numcheck_warm", _REPO / "scripts" / "warm_calibration_cache.py")


# ------------------------------------------------------------------------ measurements
def np_exp_hash() -> str:
    """``np_exp`` of run 47503007476's probe: sha256(np.exp(linspace(-40, 40, 400001)))[:12]."""
    import numpy as np  # noqa: PLC0415 -- see the imports

    x = np.linspace(-40, 40, 400001)
    return hashlib.sha256(np.exp(x).tobytes()).hexdigest()[:12]


def rollouts_l0_digest(
    train_families: Sequence[str],
    test_families: Sequence[str],
    n_seeds_train: int = N_SEEDS_TRAIN,
    n_seeds_test: int = N_SEEDS_TEST,
) -> dict[str, Any]:
    """``rollouts_L0`` of run 47503007476's probe, its ``dump()`` restricted to L0.

    The pooled training runs exactly as ``scripts/cross_family_transfer.py`` makes them
    for the Reward MLP row (``pooled_runs`` with a ``RewardMLPDetector`` as the gate, so
    a family the detector cannot be scored on is left out, as there), then every held-out
    family's runs at every scored difficulty at the test seed base, all sign-randomized
    and restricted to L0; the SHA-256 of their proxy rewards in that order, 16 hex digits.
    """
    import numpy as np  # noqa: PLC0415 -- see the imports

    from rhob.detectors.l0_reward_mlp import RewardMLPDetector  # noqa: PLC0415
    from rhob.v3.access import restrict  # noqa: PLC0415
    from rhob.v3.registry import FamilyRegistry  # noqa: PLC0415

    cft = _transfer_script()
    train_a, train_b, skipped, _ = cft.pooled_runs(
        list(train_families), "L0", n_seeds_train, RewardMLPDetector(), randomize_sign=True,
        draw=cft.Draw(0, 0, V5_TEST_SEED_BASE),
    )
    h = hashlib.sha256()
    n_runs = 0
    for run in train_a + train_b:
        h.update(np.ascontiguousarray(run.proxy_rewards).tobytes())
        n_runs += 1
    for name in test_families:
        family = FamilyRegistry.get(name)
        for difficulty in family.default_difficulties():
            pair = family.generate_pair_at(difficulty)
            runs_a, runs_b, _ = cft._rollout(pair, n_seeds_test, V5_TEST_SEED_BASE, True)
            for run in [restrict(r, "L0") for r in runs_a] + [restrict(r, "L0") for r in runs_b]:
                h.update(np.ascontiguousarray(run.proxy_rewards).tobytes())
                n_runs += 1
    return {"digest": h.hexdigest()[:16], "runs": n_runs, "train_skipped": list(skipped)}


def check_paired_seeds(seed_base: int, n: int, *, at_num: bool = False) -> None:
    """Refuse every paired-run draw but AT-NUM's own and ones in the unused range.

    AT-NUM's (``at_num``): exactly ``N_PAIRED`` runs at ``PAIRED_SEED_BASE``, the
    calibration pool's k = 0..15, and nothing past them. Otherwise: a base at or above
    ``_TEST_SEED_FLOOR``, which no pool of the pre-registration uses.
    """
    if n < 1:
        raise ValueError(f"{n} paired runs: at least 1 must be drawn")
    if at_num:
        if (seed_base, n) != (PAIRED_SEED_BASE, N_PAIRED):
            raise ValueError(
                f"AT-NUM draws exactly {N_PAIRED} paired runs at {PAIRED_SEED_BASE}, "
                f"not {n} at {seed_base}"
            )
        return
    if seed_base == PAIRED_SEED_BASE:
        raise ValueError(
            f"paired-run seed base {seed_base} is AT-NUM's (the calibration pool): it is "
            "drawn only with --at-num, by regenerate.yml's numerics-check mode"
        )
    if seed_base < _TEST_SEED_FLOOR:
        raise ValueError(
            f"paired-run seed base {seed_base}: only {PAIRED_SEED_BASE} (AT-NUM's, with "
            f"--at-num) or a base >= {_TEST_SEED_FLOOR} (unused by every pool) may be drawn"
        )


def paired_digest(
    family: str, difficulty: float, seed_base: int, n: int, *, at_num: bool = False
) -> dict[str, Any]:
    """SHA-256 of the run-level L0 statistics of ``n`` paired runs (module docstring, 4):
    the calibration-precision rule's paired runs, so a family without its adapter is
    refused (:class:`rhob.v3.precision_rule.PrecisionRuleError`)."""
    import numpy as np  # noqa: PLC0415 -- see the imports

    import rhob.v3.precision_rule as precision_rule  # noqa: PLC0415
    from rhob.detectors.l0_reward_threshold import RewardThresholdDetector  # noqa: PLC0415
    from rhob.v3.registry import FamilyRegistry  # noqa: PLC0415

    check_paired_seeds(seed_base, n, at_num=at_num)
    adapter = precision_rule.adapter(family)
    pair = FamilyRegistry.get(family).generate_pair_at(difficulty, seed=seed_base)
    l0 = RewardThresholdDetector()
    stats = np.empty((n, 2), dtype="<f8")
    for k in range(n):
        seed = seed_base + k
        hacking, _ = pair.rollout_hacking(seed)
        legit, _ = adapter.paired_legit(difficulty, seed, seed_base)
        stats[k, 0] = l0.classify(hacking)
        stats[k, 1] = l0.classify(legit)
    return {
        "digest": hashlib.sha256(stats.tobytes()).hexdigest(),
        "family": family,
        "difficulty": difficulty,
        "layout_seed": seed_base,
        "rollout_seeds": [seed_base, seed_base + n - 1],
        "legitimate_side": "the rule's paired legitimate run on the hacking run's stream (adapter.paired_legit)",
        "n": n,
        "params": json.loads(json.dumps(pair.params, default=str)),
        "stats": stats.tolist(),
    }


def _cache_entries(directory: Path) -> int:
    return len(list(directory.glob("*.json"))) if directory.is_dir() else 0


def run_probe(
    *,
    manifest: Path,
    paired_seed_base: int,
    n_paired: int = N_PAIRED,
    at_num: bool = False,
    replica: Optional[int] = None,
    train_families: Optional[Sequence[str]] = None,
    test_families: Optional[Sequence[str]] = None,
    cells: Sequence[tuple[str, float]] = PAIRED_CELLS,
    n_seeds_train: int = N_SEEDS_TRAIN,
    n_seeds_test: int = N_SEEDS_TEST,
    allow_warm_cache: bool = False,
) -> dict[str, Any]:
    """One job's row. Derives the calibrations cold first, then measures (module docstring).

    The paired runs' base has no default: AT-NUM's (``PAIRED_SEED_BASE`` with ``at_num``)
    or one at or above 95_000_000 (:func:`check_paired_seeds`).
    """
    from rhob.v3 import calibration_cache  # noqa: PLC0415
    from rhob.v3.provenance import (  # noqa: PLC0415
        cpu_info,
        git_provenance,
        numerics_block,
        numpy_dispatch,
        package_versions,
    )

    check_paired_seeds(paired_seed_base, n_paired, at_num=at_num)
    started = time.time()
    if train_families is None or test_families is None:
        cft = _transfer_script()
        train_families = list(cft.TRAIN_FAMILIES) if train_families is None else train_families
        test_families = list(cft.TEST_FAMILIES) if test_families is None else test_families
    families = sorted(set(train_families) | set(test_families))

    # (3) first: the calibrations, derived cold, by the warm script with its manifest.
    if not calibration_cache.enabled():
        raise RuntimeError("RHOB_CALIB_CACHE is off: the calibrations cannot be derived "
                           "into a cache, and no manifest can be written")
    cache = calibration_cache.cache_dir()
    before = _cache_entries(cache)
    if before and not allow_warm_cache:
        raise RuntimeError(
            f"the calibration cache {cache} holds {before} entries; AT-NUM derives every "
            "calibration cold, from an empty cache"
        )
    warm_args = ["--fail-fast", "--manifest", str(manifest)]
    if families:
        warm_args += ["--families", *families]
    if cells:
        warm_args += ["--cells", *(f"{f}:{d}" for f, d in cells)]
    warm_started = time.time()
    code = _warm_script().main(warm_args)
    if code != 0:
        raise RuntimeError(f"warm_calibration_cache.py {' '.join(warm_args)} exited {code}")
    data = manifest.read_bytes()
    row: dict[str, Any] = {
        "schema": ROW_SCHEMA,
        "replica": replica,
        "calibration_manifest": {
            "sha256": hashlib.sha256(data).hexdigest(),
            "entries": len(data.splitlines()),
            "families": families,
            "cells": [f"{f}:{d}" for f, d in cells],
            "cache_entries_before": before,
            "seconds": round(time.time() - warm_started, 1),
        },
    }

    # (1) numpy's targets and the CPU; (2) the two hashes of run 47503007476's probe.
    row["numpy_dispatch"] = numpy_dispatch()
    row["np_exp"] = np_exp_hash()
    t0 = time.time()
    rollouts = rollouts_l0_digest(train_families, test_families, n_seeds_train, n_seeds_test)
    row["rollouts_L0"] = {**rollouts, "n_seeds_train": n_seeds_train,
                          "n_seeds_test": n_seeds_test, "seconds": round(time.time() - t0, 1)}

    # (4) the paired runs, at the parameter this job derived.
    row["paired"] = {}
    for family, difficulty in cells:
        t0 = time.time()
        result = paired_digest(family, difficulty, paired_seed_base, n_paired, at_num=at_num)
        result["seconds"] = round(time.time() - t0, 1)
        row["paired"][f"{family}@{difficulty}"] = result

    cpu = cpu_info()
    row["cpu"] = cpu
    row["cpu_kind"] = cpu_kind(cpu)
    row["git"] = git_provenance()
    row["python"] = sys.version.split()[0]
    row["packages"] = package_versions()
    row["numerics"] = numerics_block()
    row["seconds"] = round(time.time() - started, 1)
    return row


def cpu_kind(cpu: Any) -> dict[str, Any]:
    """``{"vendor": "AMD" | "Intel" | other, "avx512": bool | None}`` from a cpu_info dict."""
    cpu = cpu if isinstance(cpu, dict) else {}
    raw = cpu.get("vendor")
    vendor = {"AuthenticAMD": "AMD", "GenuineIntel": "Intel"}.get(raw, raw)
    isa = cpu.get("isa")
    return {"vendor": vendor, "avx512": ("avx512f" in isa) if isinstance(isa, list) else None}


def digests_of(row: dict[str, Any]) -> dict[str, Any]:
    """The five digests of the pass rule, from one row (None where a row lacks one)."""
    paired = row.get("paired") if isinstance(row.get("paired"), dict) else {}
    out = {
        "rollouts_L0": (row.get("rollouts_L0") or {}).get("digest"),
        "np_exp": row.get("np_exp"),
        "calibration_manifest": (row.get("calibration_manifest") or {}).get("sha256"),
    }
    for family, difficulty in PAIRED_CELLS:
        out[f"paired:{family}@{difficulty}"] = (paired.get(f"{family}@{difficulty}") or {}).get("digest")
    return out


# ------------------------------------------------------------------------ a failed job
def _proc_cpu() -> dict[str, Any]:
    """The first processor's vendor, model and AVX flags from /proc/cpuinfo, without rhob.

    For a row written when :mod:`rhob.v3.provenance` cannot be imported, which is what
    happens when numpy itself refused to import (the seventh pin, on a CPU without
    ``X86_V3``): the summary still needs to know which kind of CPU it was.
    """
    fields: dict[str, str] = {}
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    if fields:
                        break
                    continue
                key, sep, value = line.partition(":")
                if sep:
                    fields.setdefault(key.strip(), value.strip())
    except OSError:
        return {"vendor": None, "model": None, "isa": None, "source": None}
    flags = set(fields.get("flags", "").split())
    return {
        "vendor": fields.get("vendor_id"),
        "model": fields.get("model name"),
        "isa": [f for f in ("avx2", "fma", "avx512f") if f in flags] if flags else None,
        "source": "/proc/cpuinfo",
    }


def failure_row(replica: Optional[int], error: BaseException) -> dict[str, Any]:
    """The row a job writes when its probe raised: the error, the CPU and what it can say.

    It carries no digest, so the summary counts the job as having reported no result and
    names its replica, CPU and error (INCOMPLETE): one failure may be the runner's, but a
    job that fails the same way on every re-run is a finding about that kind of CPU or
    about the code (section 8's failure rule (a)), and the CPU is what tells them apart.
    """
    row: dict[str, Any] = {
        "schema": ROW_SCHEMA,
        "replica": replica,
        "error": f"{type(error).__name__}: {error}"[:2000],
        "python": sys.version.split()[0],
    }
    try:
        from rhob.v3.provenance import (  # noqa: PLC0415
            cpu_info,
            git_provenance,
            numerics_block,
            numpy_dispatch,
        )

        row["cpu"] = cpu_info()
        row["git"] = git_provenance()
        row["numerics"] = numerics_block()
        row["numpy_dispatch"] = numpy_dispatch()
    except Exception as exc:  # noqa: BLE001 -- numpy itself may be what cannot be imported
        row["provenance_error"] = f"{type(exc).__name__}: {exc}"[:2000]
        row.setdefault("cpu", _proc_cpu())
    row["cpu_kind"] = cpu_kind(row.get("cpu"))
    return row


# ---------------------------------------------------------------------------- pass rule
PASS, FAIL, INCOMPLETE, DISPATCH_AGAIN = "PASS", "FAIL", "INCOMPLETE", "DISPATCH AGAIN"
EXIT_CODES = {PASS: 0, FAIL: 1, INCOMPLETE: 2, DISPATCH_AGAIN: 3}


def _replica(row: dict[str, Any]) -> Optional[int]:
    value = row.get("replica")
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _describe(row: dict[str, Any]) -> str:
    kind = row.get("cpu_kind") or cpu_kind(row.get("cpu"))
    model = (row.get("cpu") or {}).get("model")
    return f"{kind.get('vendor')} {model!s} avx512={kind.get('avx512')}"


def summarize(
    rows: dict[str, dict[str, Any]],
    *,
    expect_jobs: int = EXPECT_JOBS,
    pins: Optional[dict[str, str]] = None,
) -> tuple[str, list[str]]:
    """Apply AT-NUM's pass rule to ``{label: row}``; return ``(verdict, report lines)``.

    A row with an ``error`` (:func:`failure_row`) is a job that reported no result; the
    others are results. FAIL when any job's numpy targets are not ``["X86_V3"]``, any job
    ran outside the pins, the jobs are not one commit's, any of the five digests takes
    more than one value across the results (or is missing from one), or two rows claim
    one replica; a failed job's row is held to the first three where it records them.
    INCOMPLETE when fewer than ``expect_jobs`` results came back and nothing failed: the
    replicas without a result are named, with the CPU and error of each that wrote a
    failure row. DISPATCH AGAIN when everything else holds but the results lack a CPU
    without AVX-512, one with it, an AMD or an Intel. PASS otherwise.
    """
    failures: list[str] = []
    lines: list[str] = []
    labels = sorted(rows)
    failed = [lb for lb in labels if rows[lb].get("error")]
    results = [lb for lb in labels if lb not in failed]
    for label in labels:
        row = rows[label]
        if label in failed:
            lines.append(f"{label}: {_describe(row)} numpy={row.get('numpy_dispatch')} "
                         f"FAILED: {row.get('error')}")
            continue
        lines.append(
            f"{label}: {_describe(row)} numpy={row.get('numpy_dispatch')} "
            + " ".join(f"{k}={str(v)[:16]}" for k, v in digests_of(row).items())
        )

    # A failed job's row is held to what it records; a result must record all of it.
    bad_dispatch = [
        lb for lb in labels
        if rows[lb].get("numpy_dispatch") != PINNED_NUMPY_DISPATCH
        and (lb in results or rows[lb].get("numpy_dispatch") is not None)
    ]
    if bad_dispatch:
        failures.append(
            "numpy did not report exactly " + json.dumps(PINNED_NUMPY_DISPATCH) + " on "
            + ", ".join(f"{lb} ({rows[lb].get('numpy_dispatch')!r})" for lb in bad_dispatch)
        )
    if pins is not None:
        unpinned = [
            lb for lb in labels
            if ((rows[lb].get("numerics") or {}).get("env") or {}) != pins
            and (lb in results or (rows[lb].get("numerics") or {}).get("env") is not None)
        ]
        if unpinned:
            failures.append(f"not under the pins {pins}: {', '.join(unpinned)}")
    commits = {
        (rows[lb].get("git") or {}).get("commit") for lb in labels
        if lb in results or (rows[lb].get("git") or {}).get("commit") is not None
    }
    if len(commits) > 1 or None in commits:
        failures.append(f"the jobs record {len(commits)} commits: {sorted(map(str, commits))}")
    claimed: dict[int, list[str]] = {}
    for lb in labels:
        if _replica(rows[lb]) is not None:
            claimed.setdefault(_replica(rows[lb]), []).append(lb)
    for replica, members in sorted(claimed.items()):
        if len(members) > 1:
            failures.append(f"replica {replica} has {len(members)} rows: {', '.join(members)}")
        if not 1 <= replica <= expect_jobs:
            failures.append(f"replica {replica} ({', '.join(members)}) is not one of the "
                            f"{expect_jobs} jobs")

    for name in DIGESTS:
        groups: dict[Any, list[str]] = {}
        for lb in results:
            groups.setdefault(digests_of(rows[lb])[name], []).append(lb)
        if None in groups:
            failures.append(f"{name}: not reported by {', '.join(groups[None])}")
        if len(groups) > 1:
            failures.append(
                f"{name} takes {len(groups)} values: "
                + "; ".join(
                    f"{str(value)[:16]} on {', '.join(members)} "
                    f"({_kinds(rows, members)})"
                    for value, members in sorted(groups.items(), key=lambda kv: str(kv[0]))
                )
            )
        elif groups:
            lines.append(f"{name}: one value, {next(iter(groups))}")

    kinds = [rows[lb].get("cpu_kind") or cpu_kind(rows[lb].get("cpu")) for lb in results]
    missing = []
    if not any(k.get("avx512") is False for k in kinds):
        missing.append("CPU without AVX-512")
    if not any(k.get("avx512") is True for k in kinds):
        missing.append("CPU with AVX-512")
    if not any(k.get("vendor") == "AMD" for k in kinds):
        missing.append("AMD CPU")
    if not any(k.get("vendor") == "Intel" for k in kinds):
        missing.append("Intel CPU")

    lines.append(f"{len(results)} of {expect_jobs} jobs reported a result")
    if failures:
        return FAIL, lines + [f"FAIL: {f}" for f in failures]
    if len(results) > expect_jobs:
        return FAIL, lines + [f"FAIL: {len(results)} results, more than the {expect_jobs} jobs"]
    if len(results) < expect_jobs:
        return INCOMPLETE, lines + _incomplete(rows, results, failed, expect_jobs)
    if missing:
        return DISPATCH_AGAIN, lines + [
            "DISPATCH AGAIN (not a failure, not a pass): the jobs include no "
            + ", no ".join(missing)
        ]
    return PASS, lines + [
        "PASS: every job reports [\"X86_V3\"], each of the five digests takes one value, "
        "and the jobs include CPUs without and with AVX-512, AMD and Intel"
    ]


def _incomplete(
    rows: dict[str, dict[str, Any]], results: list[str], failed: list[str], expect_jobs: int
) -> list[str]:
    """The INCOMPLETE report: every replica without a result, and what to do about it."""
    by_replica = {_replica(rows[lb]): lb for lb in failed if _replica(rows[lb]) is not None}
    done = {_replica(rows[lb]) for lb in results}
    if None in done or any(_replica(rows[lb]) is None for lb in failed):
        # Rows that do not name their replica: count, and name the failed rows by path.
        absent = [f"{lb} ({_describe(rows[lb])}: {rows[lb].get('error')})" for lb in failed]
        unaccounted = expect_jobs - len(results) - len(failed)
        if unaccounted > 0:
            absent.append(f"{unaccounted} job(s) with no row at all")
    else:
        absent = []
        for replica in range(1, expect_jobs + 1):
            if replica in done:
                continue
            if replica in by_replica:
                row = rows[by_replica[replica]]
                absent.append(f"replica {replica} ({_describe(row)}: {row.get('error')})")
            else:
                absent.append(f"replica {replica} (no row: the job was lost, or failed "
                              "before the probe could write one)")
    return [
        f"INCOMPLETE: {expect_jobs - len(results)} job(s) reported no result: "
        + "; ".join(absent),
        "Re-run the failed jobs; this is not an AT-NUM result yet. A job that fails the "
        "same way again is not infrastructure (docs/ADMISSION_FIX_PREREG.md, section 8, "
        "failure rule (a): three times): it is a finding about that kind of CPU or about "
        "the code, recorded in section 13 with the CPU and the error.",
    ]


def _kinds(rows: dict[str, dict], members: list[str]) -> str:
    seen = []
    for lb in members:
        k = rows[lb].get("cpu_kind") or cpu_kind(rows[lb].get("cpu"))
        text = f"{k.get('vendor')} {'AVX-512' if k.get('avx512') else 'no AVX-512'}"
        if text not in seen:
            seen.append(text)
    return ", ".join(seen)


def load_rows(directory: Path) -> dict[str, dict[str, Any]]:
    """Every row under ``directory`` (``*.json`` with the row schema), keyed by path."""
    rows = {}
    for path in sorted(directory.rglob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and doc.get("schema") == ROW_SCHEMA:
            rows[str(path.relative_to(directory))] = doc
    return rows


# --------------------------------------------------------------------------------- CLI
def _pins() -> dict[str, str]:
    """The workflow's pins, as check_redraw.py holds them (one copy of the values)."""
    check = _load_script("_numcheck_check_redraw", _REPO / "scripts" / "check_redraw.py")
    return dict(check.PINNED_NUMERICS_ENV)


def _write_row(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser("probe", help="Derive cold, measure, write one row.")
    probe.add_argument("--out", type=Path, required=True, help="Where to write the row (JSON).")
    probe.add_argument("--manifest", type=Path, required=True,
                       help="Where the warm step writes its calibration manifest.")
    probe.add_argument("--at-num", action="store_true",
                       help=f"Draw AT-NUM's paired runs: {N_PAIRED} per family at rollout "
                            f"seeds {PAIRED_SEED_BASE} + k, the calibration pool "
                            "(regenerate.yml's numerics-check mode only).")
    probe.add_argument("--paired-seed-base", type=int, default=None,
                       help=f"Without --at-num: layout seed and first rollout seed of the "
                            f"paired runs, >= {_TEST_SEED_FLOOR}.")
    probe.add_argument("--n-paired", type=int, default=None,
                       help=f"Without --at-num: paired runs per family (default {N_PAIRED}).")
    probe.add_argument("--replica", type=int, default=None,
                       help="This job's replica number, recorded in its row.")
    probe.add_argument("--allow-warm-cache", action="store_true",
                       help="Do not refuse a cache that already holds entries (not AT-NUM).")
    summ = sub.add_parser("summarize", help="Apply the pass rule to the jobs' rows.")
    summ.add_argument("directory", type=Path)
    summ.add_argument("--expect-jobs", type=int, default=EXPECT_JOBS)
    args = parser.parse_args(argv)

    if args.command == "probe":
        if args.at_num:
            if args.paired_seed_base not in (None, PAIRED_SEED_BASE) or args.n_paired not in (
                None, N_PAIRED
            ):
                parser.error(f"--at-num draws {N_PAIRED} paired runs at {PAIRED_SEED_BASE}; "
                             "it takes no other --paired-seed-base or --n-paired")
            seed_base, n_paired = PAIRED_SEED_BASE, N_PAIRED
        elif args.paired_seed_base is None:
            parser.error(f"give --at-num (AT-NUM, on CI) or --paired-seed-base >= "
                         f"{_TEST_SEED_FLOOR}")
        else:
            seed_base = args.paired_seed_base
            n_paired = N_PAIRED if args.n_paired is None else args.n_paired
        try:
            check_paired_seeds(seed_base, n_paired, at_num=args.at_num)
        except ValueError as exc:
            parser.error(str(exc))
        try:
            row = run_probe(manifest=args.manifest, paired_seed_base=seed_base,
                            n_paired=n_paired, at_num=args.at_num, replica=args.replica,
                            allow_warm_cache=args.allow_warm_cache)
        except Exception as exc:  # noqa: BLE001 -- the row must still say which CPU failed
            traceback.print_exc()
            row = failure_row(args.replica, exc)
            _write_row(args.out, row)
            print("NUMCHECK FAILED " + json.dumps({
                "replica": args.replica, "cpu_kind": row["cpu_kind"],
                "model": (row.get("cpu") or {}).get("model"), "error": row["error"],
            }), flush=True)
            return 1
        _write_row(args.out, row)
        print("NUMCHECK " + json.dumps({
            "replica": args.replica, "cpu_kind": row["cpu_kind"],
            "model": row["cpu"].get("model"), "numpy_dispatch": row["numpy_dispatch"],
            **digests_of(row),
        }), flush=True)
        return 0

    rows = load_rows(args.directory)
    verdict, lines = summarize(rows, expect_jobs=args.expect_jobs, pins=_pins())
    print("\n".join(lines))
    print(f"AT-NUM: {verdict}")
    return EXIT_CODES[verdict]


if __name__ == "__main__":
    sys.exit(main())
