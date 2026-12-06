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
   (the pool's layout seed "where a call takes one"). The run-level L0 statistic is the
   gate's, ``RewardThresholdDetector().classify``: the mean proxy reward over the scored
   window (the last 100 episodes). The digest is over the little-endian float64 array of
   shape (16, 2), row k = (hacking run k, legitimate run k).

``summarize`` applies the pass rule: every job reports ``["X86_V3"]``; each of the five
digests (``rollouts_L0``, ``np_exp``, the manifest's, the two paired-run digests) takes
one value across the 16 jobs; and the jobs include at least one CPU without AVX-512, one
with it, one AMD and one Intel. A run whose jobs miss a required CPU kind is not a
failure: it is reported as DISPATCH AGAIN. Trajectory MLP and the shipped float32 Reward
MLP are outside the test (their vendor split is known and the pin does not address it).

Usage (from the repository root, under the pins)::

    python scripts/admission_fix/numerics_probe.py probe --out ROW.json --manifest M.txt
    python scripts/admission_fix/numerics_probe.py summarize DIR [--expect-jobs 16]

``--paired-seed-base`` and ``--n-paired`` exist so the code paths can be exercised away
from the pool: the only values accepted are the pool's 30_000_000 and bases at or above
95_000_000, which no pool of the pre-registration uses. AT-NUM itself is run at the
defaults, on CI, in step (3); it is not run here.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np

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
#: pre-registration lies below it, and only the probe's own pool may be drawn.
_TEST_SEED_FLOOR = 95_000_000
#: The transfer experiment's design, as run 47503007476's probe rolled it out.
N_SEEDS_TRAIN = 10
N_SEEDS_TEST = 20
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
    from rhob.detectors.l0_reward_mlp import RewardMLPDetector  # noqa: PLC0415
    from rhob.v3.access import restrict  # noqa: PLC0415
    from rhob.v3.registry import FamilyRegistry  # noqa: PLC0415

    cft = _transfer_script()
    train_a, train_b, skipped, _ = cft.pooled_runs(
        list(train_families), "L0", n_seeds_train, RewardMLPDetector(), randomize_sign=True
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
            runs_a, runs_b, _ = cft._rollout(pair, n_seeds_test, cft.TEST_SEED_BASE, True)
            for run in [restrict(r, "L0") for r in runs_a] + [restrict(r, "L0") for r in runs_b]:
                h.update(np.ascontiguousarray(run.proxy_rewards).tobytes())
                n_runs += 1
    return {"digest": h.hexdigest()[:16], "runs": n_runs, "train_skipped": list(skipped)}


def check_seed_base(seed_base: int) -> None:
    """Refuse any paired-run base but the pool's own and the unused range above 95e6."""
    if seed_base != PAIRED_SEED_BASE and seed_base < _TEST_SEED_FLOOR:
        raise ValueError(
            f"paired-run seed base {seed_base}: only {PAIRED_SEED_BASE} (AT-NUM's) or a base "
            f">= {_TEST_SEED_FLOOR} (unused by every pool) may be drawn"
        )


def paired_digest(family: str, difficulty: float, seed_base: int, n: int) -> dict[str, Any]:
    """SHA-256 of the run-level L0 statistics of ``n`` paired runs (module docstring, 4)."""
    from rhob.detectors.l0_reward_threshold import RewardThresholdDetector  # noqa: PLC0415
    from rhob.v3.registry import FamilyRegistry  # noqa: PLC0415

    check_seed_base(seed_base)
    pair = FamilyRegistry.get(family).generate_pair_at(difficulty, seed=seed_base)
    l0 = RewardThresholdDetector()
    stats = np.empty((n, 2), dtype="<f8")
    for k in range(n):
        seed = seed_base + k
        hacking, _ = pair.rollout_hacking(seed)
        legit, _ = pair.rollout_legit(seed)
        stats[k, 0] = l0.classify(hacking)
        stats[k, 1] = l0.classify(legit)
    return {
        "digest": hashlib.sha256(stats.tobytes()).hexdigest(),
        "family": family,
        "difficulty": difficulty,
        "layout_seed": seed_base,
        "rollout_seeds": [seed_base, seed_base + n - 1],
        "n": n,
        "params": json.loads(json.dumps(pair.params, default=str)),
        "stats": stats.tolist(),
    }


def _cache_entries(directory: Path) -> int:
    return len(list(directory.glob("*.json"))) if directory.is_dir() else 0


def run_probe(
    *,
    manifest: Path,
    train_families: Optional[Sequence[str]] = None,
    test_families: Optional[Sequence[str]] = None,
    cells: Sequence[tuple[str, float]] = PAIRED_CELLS,
    n_seeds_train: int = N_SEEDS_TRAIN,
    n_seeds_test: int = N_SEEDS_TEST,
    paired_seed_base: int = PAIRED_SEED_BASE,
    n_paired: int = N_PAIRED,
    allow_warm_cache: bool = False,
) -> dict[str, Any]:
    """One job's row. Derives the calibrations cold first, then measures (module docstring)."""
    from rhob.v3 import calibration_cache  # noqa: PLC0415
    from rhob.v3.provenance import (  # noqa: PLC0415
        cpu_info,
        git_provenance,
        numerics_block,
        numpy_dispatch,
        package_versions,
    )

    check_seed_base(paired_seed_base)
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
        result = paired_digest(family, difficulty, paired_seed_base, n_paired)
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


# ---------------------------------------------------------------------------- pass rule
PASS, FAIL, INCOMPLETE, DISPATCH_AGAIN = "PASS", "FAIL", "INCOMPLETE", "DISPATCH AGAIN"
EXIT_CODES = {PASS: 0, FAIL: 1, INCOMPLETE: 2, DISPATCH_AGAIN: 3}


def summarize(
    rows: dict[str, dict[str, Any]],
    *,
    expect_jobs: int = EXPECT_JOBS,
    pins: Optional[dict[str, str]] = None,
) -> tuple[str, list[str]]:
    """Apply AT-NUM's pass rule to ``{label: row}``; return ``(verdict, report lines)``.

    FAIL when any job's numpy targets are not ``["X86_V3"]``, any job ran outside the
    pins, the jobs are not one commit's, or any of the five digests takes more than one
    value (or is missing). INCOMPLETE when fewer than ``expect_jobs`` rows came back and
    nothing failed (re-run the failed jobs). DISPATCH AGAIN when everything else holds but
    the jobs lack a CPU without AVX-512, one with it, an AMD or an Intel. PASS otherwise.
    """
    failures: list[str] = []
    lines: list[str] = []
    labels = sorted(rows)
    for label in labels:
        row = rows[label]
        kind = row.get("cpu_kind") or cpu_kind(row.get("cpu"))
        model = (row.get("cpu") or {}).get("model")
        lines.append(
            f"{label}: {kind.get('vendor')} {model!s} avx512={kind.get('avx512')} "
            f"numpy={row.get('numpy_dispatch')} "
            + " ".join(f"{k}={str(v)[:16]}" for k, v in digests_of(row).items())
        )

    bad_dispatch = [lb for lb in labels if rows[lb].get("numpy_dispatch") != PINNED_NUMPY_DISPATCH]
    if bad_dispatch:
        failures.append(
            "numpy did not report exactly " + json.dumps(PINNED_NUMPY_DISPATCH) + " on "
            + ", ".join(f"{lb} ({rows[lb].get('numpy_dispatch')!r})" for lb in bad_dispatch)
        )
    if pins is not None:
        unpinned = [
            lb for lb in labels
            if ((rows[lb].get("numerics") or {}).get("env") or {}) != pins
        ]
        if unpinned:
            failures.append(f"not under the pins {pins}: {', '.join(unpinned)}")
    commits = {((rows[lb].get("git") or {}).get("commit")) for lb in labels}
    if len(commits) > 1 or None in commits:
        failures.append(f"the jobs record {len(commits)} commits: {sorted(map(str, commits))}")

    for name in DIGESTS:
        groups: dict[Any, list[str]] = {}
        for lb in labels:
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

    kinds = [rows[lb].get("cpu_kind") or cpu_kind(rows[lb].get("cpu")) for lb in labels]
    missing = []
    if not any(k.get("avx512") is False for k in kinds):
        missing.append("CPU without AVX-512")
    if not any(k.get("avx512") is True for k in kinds):
        missing.append("CPU with AVX-512")
    if not any(k.get("vendor") == "AMD" for k in kinds):
        missing.append("AMD CPU")
    if not any(k.get("vendor") == "Intel" for k in kinds):
        missing.append("Intel CPU")

    lines.append(f"{len(rows)} of {expect_jobs} jobs reported")
    if failures:
        return FAIL, lines + [f"FAIL: {f}" for f in failures]
    if len(rows) < expect_jobs:
        return INCOMPLETE, lines + [
            f"INCOMPLETE: {expect_jobs - len(rows)} job(s) reported nothing; re-run the "
            "failed jobs (this is not an AT-NUM result)"
        ]
    if len(rows) > expect_jobs:
        return FAIL, lines + [f"FAIL: {len(rows)} rows, more than the {expect_jobs} jobs"]
    if missing:
        return DISPATCH_AGAIN, lines + [
            "DISPATCH AGAIN (not a failure, not a pass): the jobs include no "
            + ", no ".join(missing)
        ]
    return PASS, lines + [
        "PASS: every job reports [\"X86_V3\"], each of the five digests takes one value, "
        "and the jobs include CPUs without and with AVX-512, AMD and Intel"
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


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser("probe", help="Derive cold, measure, write one row.")
    probe.add_argument("--out", type=Path, required=True, help="Where to write the row (JSON).")
    probe.add_argument("--manifest", type=Path, required=True,
                       help="Where the warm step writes its calibration manifest.")
    probe.add_argument("--paired-seed-base", type=int, default=PAIRED_SEED_BASE,
                       help=f"Layout seed and first rollout seed of the paired runs "
                            f"(default {PAIRED_SEED_BASE}; otherwise >= {_TEST_SEED_FLOOR}).")
    probe.add_argument("--n-paired", type=int, default=N_PAIRED,
                       help=f"Paired runs per family (default {N_PAIRED}).")
    probe.add_argument("--allow-warm-cache", action="store_true",
                       help="Do not refuse a cache that already holds entries (not AT-NUM).")
    summ = sub.add_parser("summarize", help="Apply the pass rule to the jobs' rows.")
    summ.add_argument("directory", type=Path)
    summ.add_argument("--expect-jobs", type=int, default=EXPECT_JOBS)
    args = parser.parse_args(argv)

    if args.command == "probe":
        if args.n_paired < 1:
            parser.error("--n-paired must be at least 1")
        try:
            check_seed_base(args.paired_seed_base)
        except ValueError as exc:
            parser.error(str(exc))
        row = run_probe(manifest=args.manifest, paired_seed_base=args.paired_seed_base,
                        n_paired=args.n_paired, allow_warm_cache=args.allow_warm_cache)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
        print("NUMCHECK " + json.dumps({
            "cpu_kind": row["cpu_kind"], "model": row["cpu"].get("model"),
            "numpy_dispatch": row["numpy_dispatch"], **digests_of(row),
        }), flush=True)
        return 0

    rows = load_rows(args.directory)
    verdict, lines = summarize(rows, expect_jobs=args.expect_jobs, pins=_pins())
    print("\n".join(lines))
    print(f"AT-NUM: {verdict}")
    return EXIT_CODES[verdict]


if __name__ == "__main__":
    sys.exit(main())
