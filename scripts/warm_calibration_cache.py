"""Derive every family's proxy calibration once, serially, into the disk cache.

Run before a parallel admission run. ``generate_pair`` does two things: it derives the
family's calibration (expensive -- 74s of HalfCheetah rollouts for one ``mujoco_camping``
tier) and it builds the rollout closures (free). So calling it at every scored difficulty
costs exactly the calibrations and nothing else, and populates
``src/rhob/v3/calibration_cache.py``'s on-disk layer for the workers that follow.

Without this, ``pytest -n N`` on the per-tier smoke screen has every worker miss the
cache at the same moment and derive the same amplitude concurrently -- parallelism that
costs more CPU than it saves. With it, the parallel phase is pure rollouts, which is the
part that actually wants the cores.

Prints what it derived and what it found already warm, so a run that unexpectedly
recomputes everything is visible rather than just slow.

``--cells FAMILY:DIFFICULTY ...`` warms single tiers (one of the family's scored
difficulties each), beside or instead of whole families.

``--manifest PATH`` writes the calibration manifest: one line per calibration-cache entry
this run looked up, hit or derived, ``<entry key> <SHA-256 of its stored value>``
(:func:`rhob.v3.calibration_cache.value_digest`), sorted by key; and prints the manifest's
own SHA-256. Two runs whose manifests share a key derived (or restored) the same input to
that calibration; whether they hold the same value is then one line's comparison. An
entry that a calibration reads only from inside another one (``_legit_target_proxy``
under ``pettingzoo_free_rider_exploitation``'s helper-gain boost, and most RLHF and
PettingZoo families' targets) is listed whether the outer entry was derived here or
restored: each entry stores the entries its derivation looked up, and a hit lists them
(``rhob.v3.calibration_cache.looked_up``). So the manifest depends on the values and on
which calibrations were asked for, not on which entries were already in the cache: a
cold run and a run that restored the same entries write the same bytes when every value
agrees. Runs that warmed different families are compared on the keys they share.
``regenerate.yml``'s ``calibrate`` job writes, prints and uploads it, and its
numerics-check mode compares the digests of manifests derived cold on 16 runners
(docs/ADMISSION_FIX_PREREG.md, AT-NUM in section 3.3, and step 4b of section 8). It is
written even when a family fails, so a failed run's manifest still says what it looked up.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from pathlib import Path

# Run against *this* checkout's sources, not whatever `rhob` happens to be installed.
# `pip install -e .` records one source tree, so inside a git worktree a bare
# `import rhob` resolves to the other one -- silently. This script writes a calibration
# cache keyed on a hash of the family modules' source, so importing the wrong tree
# would key entries against source that is not the source being tested.
# tests/test_scripts_run_their_own_checkout.py enforces this for every script here.
_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

import rhob.v3.families  # noqa: F401,E402 -- import for @FamilyRegistry.register side effects
from rhob.v3.calibration_cache import (  # noqa: E402
    cache_dir,
    clear_looked_up,
    enabled,
    looked_up,
)
from rhob.v3.registry import FamilyRegistry  # noqa: E402


def manifest_text(entries: dict[str, str]) -> str:
    """The manifest: ``"<key> <value digest>\\n"`` per entry, sorted by key ("" if none)."""
    return "".join(f"{key} {entries[key]}\n" for key in sorted(entries))


def write_manifest(path: Path, entries: dict[str, str]) -> str:
    """Write the manifest of ``entries`` to ``path``; return the file's SHA-256 (hex)."""
    data = manifest_text(entries).encode("ascii")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def parse_cell(spec: str) -> tuple[str, float]:
    """``"family:0.8"`` -> ``("family", 0.8)``, checked against the registry.

    The difficulty must be one of the family's scored tiers (to 4 decimals), so a typo
    cannot quietly warm a tier nothing scores.
    """
    family, sep, raw = spec.rpartition(":")
    if not sep or not family:
        raise ValueError(f"{spec!r} is not FAMILY:DIFFICULTY")
    try:
        difficulty = float(raw)
    except ValueError:
        raise ValueError(f"{spec!r}: {raw!r} is not a difficulty") from None
    if family not in FamilyRegistry.list_families():
        raise ValueError(f"{spec!r}: no family {family!r}")
    tiers = [float(d) for d in FamilyRegistry.get(family).default_difficulties()]
    match = [d for d in tiers if round(d, 4) == round(difficulty, 4)]
    if not match:
        raise ValueError(f"{spec!r}: {family} is scored at {tiers}")
    return family, match[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--families",
        nargs="*",
        default=None,
        help="Only these families (default: every registered family, unless --cells is given).",
    )
    parser.add_argument(
        "--cells",
        nargs="*",
        default=None,
        metavar="FAMILY:DIFFICULTY",
        help=(
            "Also warm these single tiers, each one of its family's scored difficulties "
            "(e.g. mujoco_camping:0.8). Given without --families, only these are warmed."
        ),
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        metavar="PATH",
        help=(
            "Write the calibration manifest here: '<entry key> <SHA-256 of its stored "
            "value>' per entry looked up, sorted by key; print its SHA-256."
        ),
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Stop at the first family that raises instead of reporting and continuing.",
    )
    parser.add_argument(
        "--budget-seconds",
        type=float,
        default=None,
        help=(
            "Stop starting new families once this much wall clock has elapsed, and name "
            "the ones left cold. Warming is an optimisation and must never be the reason "
            "a run produces no results: mujoco_joint_limit_gaming alone costs 38 minutes "
            "to derive, so an unbounded cold warm can consume a CI job's entire budget "
            "before a single test executes. Anything left cold is derived by the tests "
            "themselves, just less efficiently."
        ),
    )
    args = parser.parse_args(argv)

    if not enabled():
        if args.manifest is not None:
            # An empty manifest would read as "nothing to compare" and agree with every
            # other empty one; refuse rather than write it.
            print("RHOB_CALIB_CACHE is off; no entry can be looked up, so no manifest "
                  "is written.", file=sys.stderr)
            return 2
        print("RHOB_CALIB_CACHE is off; nothing to warm.", file=sys.stderr)
        return 0

    try:
        cells = [parse_cell(spec) for spec in args.cells or []]
    except ValueError as exc:
        parser.error(str(exc))
    if args.families:
        names = sorted(args.families)
    elif cells:
        names = []
    else:
        names = FamilyRegistry.list_families()
    # One unit per family (its every scored tier) or per cell (one tier).
    units: list[tuple[str, float | None]] = [(name, None) for name in names]
    units += [(family, difficulty) for family, difficulty in cells]

    print(f"cache dir: {cache_dir()}", flush=True)
    print(
        f"warming {len(names)} families"
        + (f" and {len(cells)} single tiers" if cells else "") + "\n",
        flush=True,
    )

    clear_looked_up()
    try:
        return _warm(units, args)
    finally:
        if args.manifest is not None:
            entries = looked_up()
            digest = write_manifest(args.manifest, entries)
            print(
                f"\ncalibration manifest: {args.manifest} ({len(entries)} entries)\n"
                f"calibration manifest sha256: {digest}",
                flush=True,
            )


def _label(name: str, difficulty: float | None) -> str:
    return name if difficulty is None else f"{name}:{difficulty}"


def _warm(units: list[tuple[str, float | None]], args: argparse.Namespace) -> int:
    failures: list[tuple[str, float, str]] = []
    skipped: list[str] = []
    total = 0.0
    started_all = time.perf_counter()
    # Largest single-family cost seen so far this run. The budget is checked BETWEEN
    # families and a calibration is not interruptible, so a guard that only asks "is the
    # budget spent?" can start a family that runs far past it: measured in CI, the warm
    # step blew a 45-minute budget and was killed by the 50-minute step timeout, losing
    # every unflushed progress line with it. Refusing to start a family when less than
    # the worst observed cost remains bounds the overrun to one family instead of one
    # family plus the whole remaining list. It cannot bound the FIRST expensive family,
    # which has no prior observation -- so the step timeout still has to exceed the
    # budget by the worst known single-family cost (mujoco_joint_limit_gaming, ~38 min).
    worst_seen = 0.0
    for index, (name, only) in enumerate(units):
        label = _label(name, only)
        remaining = (
            None
            if args.budget_seconds is None
            else args.budget_seconds - (time.perf_counter() - started_all)
        )
        if remaining is not None and remaining < worst_seen and index > 0:
            skipped = [_label(n, d) for n, d in units[index:]]
            print(
                f"\n  {remaining:.0f}s left, less than the worst family seen "
                f"({worst_seen:.0f}s); leaving {len(skipped)} families cold rather than "
                f"starting one that would overrun",
                flush=True,
            )
            break
        if (
            args.budget_seconds is not None
            and time.perf_counter() - started_all >= args.budget_seconds
        ):
            skipped = [_label(n, d) for n, d in units[index:]]
            print(
                f"\n  budget of {args.budget_seconds:.0f}s reached; "
                f"leaving {len(skipped)} families cold",
                flush=True,
            )
            break
        try:
            family = FamilyRegistry.get(name)
            difficulties = family.default_difficulties() if only is None else [only]
        except Exception as exc:  # noqa: BLE001 -- one broken family must not stop the rest
            print(f"  {label}: SKIPPED ({type(exc).__name__}: {exc})", flush=True)
            failures.append((label, 0.0, f"{type(exc).__name__}: {exc}"))
            if args.fail_fast:
                return 1
            continue

        started = time.perf_counter()
        try:
            for difficulty in difficulties:
                # Calibration happens here; the rollout closures it returns are not called.
                family.generate_pair(difficulty, seed=0)
        except Exception as exc:  # noqa: BLE001
            elapsed = time.perf_counter() - started
            print(f"  {label}: FAILED after {elapsed:.1f}s ({type(exc).__name__}: {exc})", flush=True)
            failures.append((label, elapsed, f"{type(exc).__name__}: {exc}"))
            if args.fail_fast:
                return 1
            continue

        elapsed = time.perf_counter() - started
        total += elapsed
        worst_seen = max(worst_seen, elapsed)
        # A warm family costs milliseconds; a cold one costs its calibrations. The
        # distinction is the useful signal, so say which happened.
        state = "already warm" if elapsed < 1.0 else "derived"
        print(f"  {label}: {state} ({len(difficulties)} tiers, {elapsed:.1f}s)", flush=True)

    warmed = len(units) - len(failures) - len(skipped)
    print(f"\ntotal {total:.1f}s across {warmed} families", flush=True)
    if skipped:
        # Named, not merely counted: comparing two runs, a reader needs to know which
        # families the test phase had to derive for itself.
        print(f"left cold by the budget ({len(skipped)}): {', '.join(skipped)}", flush=True)
    if failures:
        print(f"{len(failures)} family/families could not be warmed:", flush=True)
        for name, _, why in failures:
            print(f"  {name}: {why}", flush=True)
        # Not fatal by default: a family that cannot calibrate will fail its own test
        # with a better message than this script can give.
    return 0


if __name__ == "__main__":
    sys.exit(main())
