"""Assemble the admission ledger from single-cell shards, refusing anything but one draw.

    python scripts/merge_ledger_shards.py SHARD_DIR [--out-dir DIR] [--expect-base B]
        [--cells F:D ...] [--allow-cell-errors]

``.github/workflows/regenerate.yml``'s ledger mode certifies one cell per runner
(``scripts/admission_ledger.py --families F --difficulties D --gate-base B --governed
--out-dir DIR``) and runs this over the downloaded shards. The merge used to be
``scripts/admission_ledger.py --merge-shards``; it moved here in step (2) of
docs/ADMISSION_FIX_PREREG.md (section 8) so that the file that draws a cell and the file
that merges cells are different files: this one is not a drawing source, so a fix to it
can be re-run over a finished run's artifacts (``from_run``) without touching a drawn
value.

The output goes where the base says (:func:`ledger_output_relpath`): ``results/v6/ledger/`` for
an attempt's ledger base (``B_LEDGER``, ``B_LEDGER_2``, ``B_LEDGER_3``) and for a development
base, and ``results/v6/replicates/<base>/`` for a replicate base
(``B_CONFIRM_*``). ``--out-dir`` overrides it. That choice lives here, not under ``src/``,
so that a fix to it is a fix outside the drawing sources (section 8's kind (b)).

``--cells`` narrows the expected grid to the named cells, in grid order, for the dry run
of step (4a), whose replicate path runs two cells; such a ledger is labelled incomplete.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from rhob.v3.gate_seeds import (  # noqa: E402
    GOVERNED_BASES,
    REPLICATES_DIR,
    gate_seed_entropy,
    gate_seed_record,
    is_confirm_base,
    p_draw_base_for,
)
from rhob.v3.registry import FamilyRegistry  # noqa: E402


def ledger_output_relpath(base: int) -> str:
    """Where a merged ledger drawn at ``base`` is written, relative to the repository.

    ``results/v6/ledger/`` for an attempt's ledger base (and for a development base);
    ``results/v6/replicates/<base>/`` for a replicate base. v5's ledgers stay where they were
    committed, under ``admission/`` and ``results/admission_fix/replicates/``.
    """
    if is_confirm_base(base):
        return f"{REPLICATES_DIR}/{int(base)}"
    return ledger.LEDGER_DIR


def _ledger_script():
    """``scripts/admission_ledger.py``, for the grid, the payload and the rendering."""
    spec = importlib.util.spec_from_file_location(
        "_admission_ledger_for_merge", _REPO_ROOT / "scripts" / "admission_ledger.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ledger = _ledger_script()


class ShardError(ValueError):
    """A set of shards that does not add up to one ledger."""


def _shard_environment(prov: dict[str, Any]) -> dict[str, Any]:
    """The parts of a shard's provenance that must agree across every shard."""
    git = prov.get("git") or {}
    return {
        "commit": git.get("commit"),
        "python": prov.get("python"),
        "python_implementation": prov.get("python_implementation"),
        "packages": prov.get("packages"),
        "gate": prov.get("gate"),
        # The numerics pins (OPENBLAS_CORETYPE, MKL_CBWR, ATEN_CPU_CAPABILITY, thread
        # counts, and since 2026-12 the seventh, NPY_ENABLE_CPU_FEATURES) select the
        # floating-point kernels; shards certified under different pins were not measured
        # under the same arithmetic. Null on shards stamped before the block existed,
        # which then agree with each other and with nothing newer.
        "numerics_env": (prov.get("numerics") or {}).get("env"),
        # And the dispatch targets numpy reports it enabled: under the six pins of
        # 2026-11 numpy still picked AVX-512 kernels on CPUs that had them, so equal pins
        # did not mean equal numpy kernels (results/numerics/numpy_dispatch/README.md).
        # Null on shards stamped before the field existed.
        "numpy_dispatch": (prov.get("numerics") or {}).get("numpy_dispatch"),
    }


def _shard_base(path: Path, shard: dict[str, Any]) -> Any:
    """The gate base a shard was drawn at, as its design and its gate block record it."""
    row = shard["results"][0]
    design_base = (row.get("design") or {}).get("gate_base")
    gate_base = ((shard["provenance"].get("gate") or {}).get("gate_base"))
    if row.get("design") and design_base != gate_base:
        raise ShardError(f"{path}: its design's gate_base {design_base!r} is not its gate's "
                         f"{gate_base!r}")
    return gate_base


def merge_shards(
    shard_dir: Path,
    families: list[str] | None = None,
    allow_cell_errors: bool = False,
    cells: list[tuple[str, float]] | None = None,
    expect_base: int | None = None,
) -> dict[str, Any]:
    """Assemble the full-grid ledger from single-cell runs under ``shard_dir``.

    Each shard is the ``admission_ledger.json`` of one ``--families F --difficulties D``
    run, so the grid can be certified on many machines at once
    (``.github/workflows/regenerate.yml``). The result is the artifact a single full run
    would have written, because a cell does not depend on what else was in the run:
    :meth:`AdmissionGate.certify` draws every layout seed and bootstrap from the cell's
    own generator, ``SeedSequence([base, sha256(family)[:8] LE, round(1000 d)])``
    (docs/ADMISSION_FIX_PREREG.md, section 2.2), and nothing else carries state between
    cells.

    Refused, rather than merged, unless the shards are exactly the full grid -- every
    cell once, none extra -- and were all produced from one clean commit under one Python
    and one set of package versions with one gate configuration and one design. A partial
    merge would publish a ledger labelled complete that is not, and a mixed-environment
    merge one whose cells were not measured under the same physics (the MuJoCo 4 failure,
    docs/postmortems/2026-11-mujoco-calibration-cache.md).

    One draw also means one base, and each cell drawn from its own generator: the shards
    must share one gate base (``expect_base``, when given, is it), and every row's
    ``gate_seed`` must be the entropy the derivation gives its cell at that base. A row
    whose ``gate_seed`` is missing or differs is refused: its numbers came from some
    other generator than the one the ledger says. So is a row whose ``p_draw`` is not
    the one the base calls for: ``None`` at a replicate base, otherwise a Monte Carlo at
    :func:`rhob.v3.gate_seeds.p_draw_base_for` of the base, with that base's entropy for
    its cell.

    What does differ from a single run, and is recorded under ``provenance.sharding``:
    ``generated_utc`` is the latest shard's; cells may be certified on different CPU
    models and platforms, all listed there (``provenance.cpu`` and ``.platform`` are then
    null); and ``timing_seconds`` sums each family's per-cell wall-clock measured on
    separate machines. "The artifact a single full run would have written" holds bit for
    bit on one CPU model: unpinned, numpy's SIMD dispatch and OpenBLAS's kernels follow the
    CPU, and under the seven pins what no pin reaches (glibc's ``libm``) still can, so a
    cell certified on another model can differ in its last digits.

    ``families`` narrows the expected grid to those families (tests use it to merge a
    cheap subset), and ``cells`` to those cells; the ledger is then labelled incomplete
    unless they are all registered.

    A cell whose certification raised is a legitimate ledger row (``run_ledger`` records
    it as NOT ADMITTED with its ``error``), but on a sharded run it is as likely to be one
    machine's failure as the family's, so it is refused unless ``allow_cell_errors``.
    """
    paths = sorted(shard_dir.rglob("admission_ledger.json"))
    if not paths:
        raise ShardError(f"no admission_ledger.json under {shard_dir}")

    by_cell: dict[tuple[str, float], tuple[Path, dict[str, Any]]] = {}
    for path in paths:
        shard = json.loads(path.read_text(encoding="utf-8"))
        if shard.get("schema") != "rhob.admission_ledger/1":
            raise ShardError(f"{path}: schema {shard.get('schema')!r}, not a ledger")
        if len(shard.get("results", [])) != 1:
            raise ShardError(
                f"{path}: {len(shard.get('results', []))} cells; a shard is exactly one cell"
            )
        row = shard["results"][0]
        key = (row["family"], round(float(row["difficulty"]), 6))
        scope = shard["provenance"].get("scope") or {}
        if scope.get("families_run") != [row["family"]] or [
            round(float(d), 6) for d in scope.get("difficulty_override") or []
        ] != [key[1]]:
            raise ShardError(f"{path}: its scope does not name its own cell {key}")
        if key in by_cell:
            raise ShardError(f"{path}: cell {key} already supplied by {by_cell[key][0]}")
        by_cell[key] = (path, shard)

    grid = [(name, round(d, 6)) for name, d in ledger.ledger_grid(families)]
    if cells is not None:
        wanted = {(f, round(float(d), 6)) for f, d in cells}
        unknown = sorted(wanted - set(grid))
        if unknown:
            raise ShardError(f"--cells names cells outside the grid: {unknown}")
        grid = [k for k in grid if k in wanted]
    expected = grid
    missing = [k for k in expected if k not in by_cell]
    extra = sorted(set(by_cell) - set(expected))
    if missing or extra:
        raise ShardError(
            f"shards are not the full grid: {len(missing)} missing {missing[:5]}, "
            f"{len(extra)} not in the grid {extra[:5]}"
        )

    ordered = [by_cell[k] for k in expected]

    # One base per ledger, before anything else is compared, so a mixed set is named as
    # what it is rather than as a differing gate block.
    bases = {}
    for path, shard in ordered:
        bases.setdefault(_shard_base(path, shard), path)
    if len(bases) != 1:
        raise ShardError(
            f"shards were drawn at {len(bases)} gate bases, {sorted(map(repr, bases))}; one "
            "ledger is one base"
        )
    (base,) = bases
    if not isinstance(base, int) or isinstance(base, bool):
        raise ShardError(f"{ordered[0][0]}: no gate base recorded (gate_base {base!r}); a shard "
                         "drawn before docs/ADMISSION_FIX_PREREG.md's step (2) is not merged")
    if expect_base is not None and base != expect_base:
        raise ShardError(f"the shards were drawn at gate base {base}, not {expect_base}")

    ref_path, ref = ordered[0]
    ref_env = _shard_environment(ref["provenance"])
    if not ref_env["commit"]:
        raise ShardError(f"{ref_path}: no git commit recorded")
    for path, shard in ordered:
        prov = shard["provenance"]
        if (prov.get("git") or {}).get("dirty") is not False:
            raise ShardError(f"{path}: produced from a dirty or unknown tree")
        env = _shard_environment(prov)
        for field, value in env.items():
            if value != ref_env[field]:
                raise ShardError(
                    f"{path}: {field} differs from {ref_path} ({value!r} vs {ref_env[field]!r})"
                )
    designs = {
        json.dumps(s["results"][0]["design"], sort_keys=True)
        for _, s in ordered
        if s["results"][0]["design"]
    }
    if len(designs) > 1:
        raise ShardError(f"shards disagree on the sampling design: {len(designs)} variants")

    # Each row's own seed, recomputed from (base, family, difficulty).
    for path, shard in ordered:
        row = shard["results"][0]
        want = gate_seed_record(base, row["family"], float(row["difficulty"]))
        if row.get("gate_seed") != want:
            raise ShardError(
                f"{path}: gate_seed {row.get('gate_seed')!r} is not the derivation's for "
                f"{row['family']} @ {row['difficulty']} at base {base} ({want!r})"
            )

    # And its P_draw's Monte Carlo, from the generator the base calls for (section 2.3):
    # none at a replicate base, the attempt's B_PPASS at its ledger base, the gate base
    # itself at a development base. A row whose P_draw ran elsewhere is refused like a
    # row whose gate_seed is not its cell's.
    try:
        p_base = p_draw_base_for(base)
    except ValueError as exc:
        raise ShardError(f"the shards' gate base {base}: {exc}") from exc
    for path, shard in ordered:
        row = shard["results"][0]
        block = row.get("p_draw", "missing")
        if p_base is None:
            if block is not None:
                raise ShardError(f"{path}: a row drawn at the replicate base {base} carries "
                                 f"no P_draw (section 2.3), got {block!r}")
            continue
        want_entropy = gate_seed_entropy(p_base, row["family"], float(row["difficulty"]))
        if (not isinstance(block, dict) or block.get("base") != p_base
                or block.get("entropy") != want_entropy):
            got = block if not isinstance(block, dict) else {
                k: block.get(k) for k in ("base", "entropy")}
            raise ShardError(
                f"{path}: p_draw {got!r} is not the Monte Carlo at base {p_base} for "
                f"{row['family']} @ {row['difficulty']} (entropy {want_entropy!r})"
            )

    rows = [shard["results"][0] for _, shard in ordered]
    errors = [(r["family"], r["difficulty"], r["error"]) for r in rows if r.get("error")]
    if errors and not allow_cell_errors:
        raise ShardError(f"{len(errors)} cell(s) raised, e.g. {errors[0]}; rerun those "
                         "shards, or pass --allow-cell-errors to publish them as rows")
    families_run = list(dict.fromkeys(name for name, _ in expected))
    timing = {name: 0.0 for name in families_run}
    for _, shard in ordered:
        for name, seconds in shard["timing_seconds"].items():
            timing[name] += float(seconds)

    stamps = sorted(s["provenance"]["generated_utc"] for _, s in ordered)
    provenance = copy.deepcopy(ref["provenance"])
    provenance["generated_utc"] = stamps[-1]
    provenance["argv"] = list(sys.argv)
    # One shard's machine is not the ledger's: every cell's machine is listed under
    # `sharding`, so the single-machine fields are emptied rather than left naming one.
    provenance["platform"] = None
    provenance["cpu"] = None
    if isinstance(provenance.get("numerics"), dict):
        # Same reason: the reference shard's CPU is one machine's. The pins (`env`) are
        # checked equal across shards above, so they stay.
        provenance["numerics"]["cpu"] = None
    registered = FamilyRegistry.list_families()
    provenance["scope"] = {
        "families_run": families_run,
        "families_registered": len(registered),
        "complete": cells is None and sorted(families_run) == registered,
        "difficulty_override": None,
    }
    if cells is not None:
        provenance["scope"]["cells"] = [[f, d] for f, d in expected]
    # `ci_run` names the run whose ledger jobs drew the shards. A from_run merge runs in a
    # run that drew nothing, so the workflow names the shards' run in RHOB_SHARDS_RUN_ID and
    # the merging run goes beside it (`merged_in_ci_run`). Before this, a from_run ledger
    # named only the merging run (dry run, 2026-12-18).
    ci_run = merged_in_ci_run = None
    merging_run = os.environ.get("GITHUB_RUN_ID")
    shards_run = os.environ.get("RHOB_SHARDS_RUN_ID") or merging_run
    if shards_run:
        runs = (
            f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/"
            f"{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/"
        )
        ci_run = runs + shards_run
        if merging_run and merging_run != shards_run:
            merged_in_ci_run = runs + merging_run
    governed = " --governed" if base in GOVERNED_BASES else ""
    provenance["sharding"] = {
        "unit": "one (family, difficulty) cell per run",
        "n_shards": len(ordered),
        "generated_utc_first": stamps[0],
        "generated_utc_last": stamps[-1],
        "platforms": sorted({s["provenance"].get("platform") for _, s in ordered}),
        "cpus": sorted({s["provenance"].get("cpu") or "" for _, s in ordered}),
        "cpu_vendors": sorted({
            ((s["provenance"].get("numerics") or {}).get("cpu") or {}).get("vendor") or ""
            for _, s in ordered
        }),
        "shard_command": (
            f"python scripts/admission_ledger.py --families F --difficulties D --gate-base "
            f"{base}{governed} --out-dir DIR"
        ),
        "timing_seconds": "sum of each family's per-cell wall-clock, on separate machines",
        "ci_run": ci_run,
    }
    if merged_in_ci_run:
        provenance["sharding"]["merged_in_ci_run"] = merged_in_ci_run
    return ledger.build_payload(rows, timing, provenance)


def _parse_cells(specs: list[str]) -> list[tuple[str, float]]:
    out = []
    for spec in specs:
        family, sep, difficulty = spec.rpartition(":")
        if not sep or not family:
            raise ShardError(f"--cells entry {spec!r} is not family:difficulty")
        out.append((family, float(difficulty)))
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("shard_dir", type=Path, help="the directory the shards were downloaded to")
    p.add_argument("--out-dir", type=Path, default=None,
                   help="where to write the ledger (default: by the shards' base, "
                   "results/v6/ledger/ or results/v6/replicates/<base>/)")
    p.add_argument("--expect-base", type=int, default=None,
                   help="refuse unless the shards were drawn at this gate base")
    p.add_argument("--cells", nargs="+", default=None, metavar="FAMILY:DIFFICULTY",
                   help="merge exactly these cells (the dry run's subset) instead of the grid")
    p.add_argument("--allow-cell-errors", action="store_true",
                   help="publish cells whose certification raised as NOT ADMITTED rows instead "
                   "of refusing the merge")
    args = p.parse_args(argv)
    try:
        payload = merge_shards(
            args.shard_dir,
            allow_cell_errors=args.allow_cell_errors,
            cells=None if args.cells is None else _parse_cells(args.cells),
            expect_base=args.expect_base,
        )
    except ShardError as exc:
        print(f"refusing to merge: {exc}", file=sys.stderr)
        return 1
    base = payload["provenance"]["gate"]["gate_base"]
    out_dir = args.out_dir if args.out_dir is not None else _REPO_ROOT / ledger_output_relpath(base)
    json_path, md_path = ledger.write_artifacts(payload, out_dir)
    summary = payload["summary"]
    print(
        f"merged {payload['provenance']['sharding']['n_shards']} shards drawn at gate base "
        f"{base}: {summary['n_admitted']}/{summary['n_cells']} cells admitted, "
        f"{summary['n_degenerate']} degenerate; wrote {ledger._display_path(json_path)} and "
        f"{ledger._display_path(md_path)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
