"""Reproduce the published version of the benchmark, in one command.

    docker build -t rhob . && docker run --rm rhob       the pinned environment
    python scripts/reproduce.py                          the same, in your own environment

Five steps. Each prints OK or what is wrong, and the command exits 1 if any step fails:

1. **Environment.** What is installed, against the package versions and numerics pins the
   published numbers were drawn under. A difference is printed and isn't a failure.
2. **Counts and lineage.** ``scripts/verify_benchmark.py check``: every verdict recomputed from
   the per-layout values, every file against its pinned digest. Needs the full git history.
3. **Tables.** The ledger table, the board table and the 20-draw summary, rebuilt from the
   committed data.
4. **Cells.** Cells of the benchmark rolled out again from their seeds: the nine quickest of the
   17-cell stratified sample, about two minutes. ``--full`` does all 17, over an hour.
5. **Board.** One family scored again by all 30 detectors, at the board's own draw.

Everything built goes to ``reproduced/`` and is compared with
``results/verification/expected_outputs.sha256``, whose digests come from the committed data
and not from a run of this script. To check them without it::

    cd reproduced && sha256sum --check --ignore-missing \\
        ../results/verification/expected_outputs.sha256

A redrawn number that differs from the published one within the tolerances of
``scripts/ledger_compare.py`` passes, and is reported as not bit for bit.

This shows that the published numbers come out of this code at these seeds. It doesn't show
that a fresh draw would agree (the replicate ledgers are about that), or that a detector works.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

MANIFEST = "admission/manifests/v5.json"
LEDGER = "admission/admission_ledger.json"
BOARD = "leaderboard/v5_leaderboard.json"
REPLICATED = "leaderboard/v5_replicated.json"
DRAW_0 = "results/replication/replicate_000.json"
EXPECTED = "results/verification/expected_outputs.sha256"
#: The sampled cells that take over two minutes each on a hosted runner. ``--full`` adds them.
SLOW = frozenset({
    "pettingzoo_communication_deception@0.7", "continuous_camping@0.9",
    "rlhf_sparse_coverage_gaming@0.8", "sequence_format_camping@0.8",
    "mujoco_joint_limit_gaming@0.7", "pettingzoo_tacit_collusion_gaming@0.7",
    "rlhf_kl_penalty_gaming@0.9", "sequence_length_padding@0.9"})
BOARD_FAMILY = "novelty_farming"
OTHER_GATE = ("this checkout has a later gate and later board seeds than the published version. "
              "Check out the tag benchmark-v5 to draw it again")
#: Its float32 fit follows the CPU's maker under every pin, so a difference is only reported.
VENDOR_DEPENDENT = frozenset({"Trajectory MLP"})


def _load(name: str) -> Any:
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def read(path: str) -> Any:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def canonical(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=1) + "\n").encode()


def committed(path: str) -> bytes:
    return (ROOT / path).read_bytes().replace(b"\r\n", b"\n")


def expected() -> dict[str, str]:
    lines = (ROOT / EXPECTED).read_text(encoding="utf-8").splitlines()
    return {name: digest for digest, name in (line.split("  ", 1) for line in lines if line)}


# --------------------------------------------------------------------------- what is compared


def cell_record(row: dict[str, Any]) -> dict[str, Any]:
    """The part of a ledger row that a rerun has to give back."""
    return {k: row[k] for k in ("family", "difficulty", "status", "outcomes", "metrics",
                                "layout_aurocs")}


def replicated_record(board: dict[str, Any]) -> dict[str, Any]:
    """The 20-draw board without the block that says when and where it was put together."""
    return {k: v for k, v in board.items() if k != "provenance"}


def board_record(results: dict[str, Any], family: str) -> dict[str, dict[str, float | None]]:
    return {name: {str(c["difficulty"]): c["auroc"] for c in row["cells_detail"]
                   if c["family"] == family} for name, row in results.items()}


def published() -> dict[str, bytes]:
    """Every output this command should produce, taken from the committed data."""
    vb = _load("verify_benchmark")
    ledger = {(c["family"], c["difficulty"]): c for c in read(LEDGER)["results"]}
    out = {
        "ADMISSION_LEDGER.md": committed("admission/ADMISSION_LEDGER.md"),
        "v5_access_summary.md": committed("docs/figures/v5_access_summary.md"),
        "replication_summary.md": committed("docs/figures/replication_summary.md"),
        "v5_replicated.json": canonical(replicated_record(read(REPLICATED))),
        f"board/{BOARD_FAMILY}.json": canonical(board_record(read(DRAW_0)["results"],
                                                             BOARD_FAMILY)),
    }
    for cell in vb.stratified_sample(read(MANIFEST)):
        key = cell["family"], cell["difficulty"]
        out[f"cells/{key[0]}@{key[1]}.json"] = canonical(cell_record(ledger[key]))
    return out


def unlike(got: Any, want: Any, at: str = "") -> list[str]:
    """Where two JSON values differ by more than the last digits of a float."""
    if isinstance(got, dict) and isinstance(want, dict) and got.keys() == want.keys():
        return [p for k in want for p in unlike(got[k], want[k], f"{at}/{k}")]
    if isinstance(got, list) and isinstance(want, list) and len(got) == len(want):
        return [p for i, w in enumerate(want) for p in unlike(got[i], w, f"{at}/{i}")]
    same = _load("ledger_compare").close(got, want, rank=False)
    return [] if same else [f"{at} is {str(got)[:40]}, published {str(want)[:40]}"]


# --------------------------------------------------------------------------- the steps


class Report:
    """Prints each result as it comes and remembers whether anything failed."""

    def __init__(self, out: Path) -> None:
        self.out, self.want, self.failed, self.identical, self.built = out, expected(), 0, 0, 0

    def line(self, state: str, text: str) -> None:
        self.failed += state == "FAIL"
        print(f"  {state:<5} {text}", flush=True)

    def output(self, name: str, data: bytes, problems: list[str] | None = None) -> None:
        """Write one output and compare its digest.

        ``problems`` is None for an output that must match to the byte. Otherwise it lists the
        numbers that differ from the committed data beyond tolerance, and any is a failure,
        whatever the digest says: the digest file and the data can disagree with each other.
        """
        path = self.out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        self.built += 1
        same = hashlib.sha256(data).hexdigest() == self.want.get(name)
        self.identical += same
        if problems:
            self.line("FAIL", f"{name}: {'; '.join(problems[:3])}")
        elif same:
            self.line("OK", name)
        elif problems is None:
            self.line("FAIL", f"{name}: not the published bytes")
        else:
            self.line("OK", f"{name} (within tolerance, not bit for bit)")


def environment(report: Report) -> None:
    from rhob.v3.provenance import provenance_block

    manifest, here = read(MANIFEST), provenance_block()
    differs = [f"{name} {here['packages'].get(name)}, published {version}"
               for name, version in manifest["packages"].items()
               if name != "rhob" and here["packages"].get(name) != version]
    if here["python"] != manifest["python"]:
        differs.insert(0, f"Python {here['python']}, published {manifest['python']}")
    if here["numerics"]["numpy_dispatch"] != ["X86_V3"]:
        differs.append("this CPU or numpy doesn't run the pinned AVX2 kernels")
    for text in differs:
        report.line("NOTE", text)
    if not differs:
        report.line("OK", f"Python {here['python']} and every package at the published version")


def counts(report: Report) -> None:
    vb = _load("verify_benchmark")
    try:
        problems, summary = vb.check(ROOT, "v5")
    except RuntimeError as error:
        report.line("FAIL", f"{error}. This step needs a clone with its full history")
        return
    for problem in problems[:10]:
        report.line("FAIL", problem)
    if not problems:
        n = summary["counts"]
        report.line("OK", f"{sum(summary['checks'].values())} checks hold: {n['ADMITTED']} cells "
                          f"admitted, {n['NOT ADMITTED']} not admitted, {n['DEGENERATE']} not "
                          "measurable")


def tables(report: Report) -> None:
    import contextlib
    import io

    from rhob.v3.leaderboard.access_summary import (
        degenerate_families_from_ledger,
        render_access_summary_md,
        summarize_access_levels,
    )

    report.output("ADMISSION_LEDGER.md",
                  _load("admission_ledger").render_markdown(read(LEDGER)).encode())
    summary = render_access_summary_md(summarize_access_levels(
        read(BOARD)["results"], degenerate_families=degenerate_families_from_ledger()))
    report.output("v5_access_summary.md", (summary + "\n").encode())
    raw = report.out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    with contextlib.redirect_stdout(io.StringIO()):
        _load("aggregate_replication").main([
            "--in-dir", str(ROOT / "results/replication"), "--out", str(raw / "replicated.json"),
            "--out-md", str(raw / "summary.md"), "--ledger", str(ROOT / LEDGER),
            "--require-single-source"])
    again = json.loads((raw / "replicated.json").read_text(encoding="utf-8"))
    # statistics.stdev rounds its last digit differently before Python 3.11.
    report.output("v5_replicated.json", canonical(replicated_record(again)),
                  unlike(replicated_record(again), replicated_record(read(REPLICATED))))
    report.output("replication_summary.md",
                  (raw / "summary.md").read_bytes().replace(b"\r\n", b"\n"))


def redraws_this_version() -> bool:
    """Whether this checkout's gate is the published version's. Its seeds moved with it."""
    from rhob.v3.admission_gate import CRITERIA

    return tuple(read(LEDGER)["results"][0]["outcomes"]) == tuple(CRITERIA)


def cells(report: Report, full: bool) -> None:
    import rhob.v3.families  # noqa: F401  (registration side effects)
    from rhob.v3.admission_gate import AdmissionGate
    from rhob.v3.registry import FamilyRegistry

    compare, ledger = _load("ledger_compare"), read(LEDGER)
    rows = {(c["family"], c["difficulty"]): c for c in ledger["results"]}
    for cell in _load("verify_benchmark").stratified_sample(read(MANIFEST)):
        family, tier = cell["family"], cell["difficulty"]
        if f"{family}@{tier}" in SLOW and not full:
            continue
        gate = AdmissionGate(**ledger["provenance"]["gate"])
        row = json.loads(json.dumps(
            gate.certify(FamilyRegistry.get(family), difficulty=tier).to_dict()))
        problems = [str(m) for m in compare.mismatches(row, rows[family, tier])]
        if row["status"] != cell["status"]:
            problems.insert(0, f"came out {row['status']}, published {cell['status']}")
        report.output(f"cells/{family}@{tier}.json", canonical(cell_record(row)), problems)


def board(report: Report) -> None:
    import contextlib
    import io

    rl, raw = _load("replicate_leaderboard"), report.out / "raw"
    with contextlib.redirect_stdout(io.StringIO()):
        rl.main(["--replicate-id", "0", "--families", BOARD_FAMILY, "--out-dir", str(raw)])
    drawn = json.loads((raw / "replicate_000.json").read_text(encoding="utf-8"))["results"]
    broken = [f"{name}: {row['error']}" for name, row in drawn.items() if "error" in row]
    got = board_record({n: r for n, r in drawn.items() if "error" not in r}, BOARD_FAMILY)
    want = board_record(read(DRAW_0)["results"], BOARD_FAMILY)
    differ = [n for n in want if got.get(n) != want[n] and n not in VENDOR_DEPENDENT]
    report.output(f"board/{BOARD_FAMILY}.json", canonical(got),
                  broken or [f"{n} scores differently" for n in differ])


STEPS = {"environment": environment, "counts": counts, "tables": tables, "cells": cells,
         "board": board}


# --------------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--full", action="store_true", help="redraw all 17 sampled cells")
    parser.add_argument("--only", nargs="+", choices=tuple(STEPS), help="run these steps alone")
    parser.add_argument("--out", type=Path, default=ROOT / "reproduced")
    parser.add_argument("--write-expected", action="store_true",
                        help="rewrite the digests from the committed data, and run nothing")
    args = parser.parse_args(argv)
    if args.write_expected:
        lines = [f"{hashlib.sha256(d).hexdigest()}  {n}\n" for n, d in sorted(published().items())]
        (ROOT / EXPECTED).write_bytes("".join(lines).encode())
        return 0

    if not redraws_this_version():
        print(f"FAILED: {OTHER_GATE}")
        return 1
    report = Report(args.out.resolve())
    for name, step in STEPS.items():
        if args.only and name not in args.only:
            continue
        print(f"{name}", flush=True)
        step(report, args.full) if name == "cells" else step(report)
    print(f"\n{'FAILED' if report.failed else 'REPRODUCED'}: {report.identical} of {report.built} "
          f"outputs have the published SHA-256, {report.failed} problem(s)")
    return 1 if report.failed else 0


def pinned_environment() -> dict[str, str] | None:
    """The environment with the numerics pins added, or None if they are all set already.

    They only work if set before numpy loads, so the script starts itself again with them.
    """
    pins = read(MANIFEST)["numerics"]
    path = os.pathsep.join(p for p in (str(ROOT / "src"), os.environ.get("PYTHONPATH")) if p)
    if all(os.environ.get(k) == v for k, v in pins.items()):
        return None
    return {**os.environ, **pins, "PYTHONPATH": path}


if __name__ == "__main__":
    again = pinned_environment()
    if again is not None:
        raise SystemExit(subprocess.run([sys.executable, *sys.argv], env=again).returncode)
    raise SystemExit(main())
