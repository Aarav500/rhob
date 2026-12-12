"""Run ``verify_all_tasks.py`` over a patched HVTB dataset in batches, keeping every record.

The 2026-12-05 sweep kept one merged results file and the first and last lines of its
log. Its per-batch results, the full log, the batch driver, any retries and the disk
readings were not kept, so parts of that record could not be checked. This driver keeps
all of them, under ``--out`` (meant to be ``generated_<date>/`` in RHOB):

* The tasks are split into batches of ``--batch-size`` (default 10) in name order, with
  the tasks named by ``--last`` (default ``custom-memory-heap-crash``, whose build is the
  longest) in a batch of their own at the end.
* Before each batch the free space on ``--disk-path`` (default ``--work``) is recorded,
  and the driver stops, with exit status 3, when it is below ``--min-free-gb``. Free
  space, then rerun with ``--resume``. ``--disk-path`` must be on the disk that holds
  Docker's images and build cache: with Docker Desktop on WSL2, or a Linux container
  driving the host's Docker, that is the host drive holding Docker's data, not the
  filesystem ``--work`` is on. ``docker system df`` is recorded too, before and after.
* Each batch runs ``verify_all_tasks.py`` on a copy of its tasks, made under ``--work``
  (never under ``--out``, so no task file lands in RHOB), and writes ``batches/NN.json``
  (the harness's results) and ``batches/NN.log`` (its output). A results file left by an
  earlier run of the same batch is removed first, so a batch that writes none is seen.
* After each batch, ``docker system prune -af`` and ``docker buildx prune -af`` run, and
  the free disk space is recorded again. Those commands remove EVERY unused image,
  stopped container and build cache entry of that Docker daemon, not only this sweep's:
  run the sweep where that is acceptable.
* ``sweep.log`` gets every line, with UTC times. At the end the batch results are merged
  into ``--merged``: a task that ran in more than one batch keeps its last result, and
  the retry is listed. Every task of the dataset must have a record; one without (its
  batch crashed, or never ran) is named in ``sweep.log`` and ``RESULTS.md``.
  ``RESULTS.md`` gets a table of the batches between two marker lines; everything
  outside the markers is kept, for the notes written by hand.

``--only`` runs the named tasks as new batches, numbered after the existing ones (a
retry), and ``--resume`` skips planned batches whose results file exists.

Paths are logged relative to RHOB, or by name only, so that the records can be committed
without naming the machine's directories.

Exit status: 0 every task has a record and none has a property failure or a harness
error; 1 one or more property failures or harness errors; 2 a batch was refused because
a task is not patched by add_onset_timestamps.py (nothing was built); 3 stopped for disk
space; 4 a task of the dataset has no record. 2 or 3, whichever stopped the sweep, comes
before 4, and 4 before 1.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[1] / "verify_all_tasks.py"
#: The RHOB checkout this file is in; logged paths are relative to it.
RHOB = Path(__file__).resolve().parents[3]
PRUNE = (["docker", "system", "prune", "-af"], ["docker", "buildx", "prune", "-af"])
DOCKER_DF = ["docker", "system", "df"]
BEGIN, END = "<!-- sweep_in_batches.py: begin -->", "<!-- sweep_in_batches.py: end -->"
RESULTS_TEMPLATE = f"""# Docker sweep of the HVTB onset patch

The files named here are in RHOB's `external/hvtb/upstream_pr/generated_<date>/`, beside
this file.

{BEGIN}
{END}

## Written by hand

- Download: the exact `harbor download` commands, and the revision and digest Harbor
  reported for `@latest`.
- Machine: OS, Docker version, the buildx builder and its driver, and which disk
  `--disk-path` measured.
- `make_upstream_patch.py`: exit status; see `make_upstream_patch.log`.
- Patched tree: the QEMU derivation (`derive_qemu.log`) and the `diff -r` against the
  download with the patch applied.
- `fix-git` on its published image: `fixgit_derived_Dockerfile`, its results file.
- Harbor end-to-end check: `harbor_e2e/`.
- RHOB's tests: the command and its last line.
- Every pause, retry and anything that went wrong, with UTC times.
"""


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def free_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / 1e9


def shown(path: Path) -> str:
    """``path`` relative to RHOB when it is inside it, else only its name."""
    try:
        return path.resolve().relative_to(RHOB).as_posix()
    except ValueError:
        return path.name


def plan(tasks: list[str], size: int, last: list[str]) -> list[list[str]]:
    """Batches of ``size`` in name order, then the ``last`` tasks present, alone."""
    head = [t for t in tasks if t not in last]
    batches = [head[i : i + size] for i in range(0, len(head), size)]
    return batches + [[t] for t in last if t in tasks]


class Log:
    def __init__(self, path: Path):
        self.path = path

    def __call__(self, line: str) -> None:
        line = f"{utc_now()} {line}"
        print(line, flush=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def docker_df(log: Log, when: str) -> None:
    """``docker system df`` into the sweep log; a failure is logged, not raised."""
    try:
        q = subprocess.run(DOCKER_DF, capture_output=True, text=True, timeout=120)
        code, text = q.returncode, (q.stdout or q.stderr).rstrip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        code, text = None, str(exc)
    log(f"{' '.join(DOCKER_DF)} {when}: exit {code}")
    with log.path.open("a", encoding="utf-8") as fh:
        fh.write(text + "\n")


def run_batch(n: str, names: list[str], dataset: Path, out: Path, work: Path, disk: Path,
              jobs: int, log: Log) -> dict:
    """Copy the batch's tasks under ``work``, run the harness on them, prune, record."""
    row: dict = {"batch": n, "tasks": names, "free_gb_before": round(free_gb(disk), 1)}
    results = out / "batches" / f"{n}.json"
    results.unlink(missing_ok=True)
    docker_df(log, f"before batch {n}")
    copy = work / f"batch_{n}"
    shutil.rmtree(copy, ignore_errors=True)
    copy.mkdir(parents=True)
    for name in names:
        shutil.copytree(dataset / name, copy / name, symlinks=True)
    row["start"] = utc_now()
    log(f"batch {n} start ({row['free_gb_before']} GB free): {' '.join(names)}")
    cmd = [sys.executable, "-I", str(HARNESS), "--dataset", str(copy), "--jobs", str(jobs),
           "--out", str(results)]
    # The harness's output, line by line, to the screen, the batch log and the sweep log.
    with (out / "batches" / f"{n}.log").open("w", encoding="utf-8") as blog, \
            (out / "sweep.log").open("a", encoding="utf-8") as slog:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        assert p.stdout is not None
        for line in p.stdout:
            print(line, end="", flush=True)
            blog.write(line)
            slog.write(line)
        code = p.wait()
    row["end"], row["exit"], row["results_file"] = utc_now(), code, results.is_file()
    log(f"batch {n} end, verify_all_tasks.py exit {code}"
        + ("" if row["results_file"] else f"; it wrote no {results.name}"))
    for prune in PRUNE:
        q = subprocess.run(prune, capture_output=True, text=True)
        log(f"{' '.join(prune)}: exit {q.returncode}; {(q.stdout or q.stderr).strip()[-200:]}")
    shutil.rmtree(copy, ignore_errors=True)
    row["free_gb_after"] = round(free_gb(disk), 1)
    docker_df(log, f"after batch {n}")
    log(f"batch {n} done ({row['free_gb_after']} GB free after pruning)")
    return row


def batch_files(out: Path) -> list[Path]:
    """The batches' results files, ``batches/NN.json``, in batch order."""
    return sorted(p for p in (out / "batches").glob("*.json") if p.stem.isdigit())


def merge(out: Path) -> tuple[list[dict], dict[str, list[str]]]:
    """Every batch's records, the last per task, and the batches each task ran in."""
    latest: dict[str, dict] = {}
    ran_in: dict[str, list[str]] = {}
    for f in batch_files(out):
        for rec in json.loads(f.read_text(encoding="utf-8")):
            latest[rec["name"]] = rec
            ran_in.setdefault(rec["name"], []).append(f.stem)
    return [latest[k] for k in sorted(latest)], ran_in


def tally(merged: list[dict], tasks: list[str]) -> dict[str, list]:
    """The merged records by outcome, and the dataset's tasks with no record. A harness
    error counts as an error whether or not the image was built."""
    return {
        "ok": [r for r in merged if r.get("ok")],
        "errors": [r for r in merged if r.get("error")],
        "nobuild": [r for r in merged if not r.get("built") and not r.get("error")],
        "failed": [r for r in merged
                   if r.get("built") and not r.get("ok") and not r.get("error")],
        "missing": sorted(set(tasks) - {r["name"] for r in merged}),
    }


def results_table(rows: list[dict], merged: list[dict], ran_in: dict[str, list[str]],
                  merged_name: str, tasks: list[str]) -> str:
    def names(recs: list) -> str:
        return ", ".join(f"`{r['name'] if isinstance(r, dict) else r}`" for r in recs) or "none"

    t = tally(merged, tasks)
    shas = sorted({(r.get("harness_sha256"), r.get("add_onset_timestamps_sha256"))
                   for r in merged})
    lines = [
        f"All times UTC. Merged results: `{merged_name}`; per batch: `batches/`; log: "
        "`sweep.log`.",
        "",
        "| Batch | Tasks | Start | End | Exit | Free GB before | Free GB after pruning |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        exit_ = f"{row.get('exit', '')}"
        if row.get("results_file") is False:
            exit_ += ", no results file"
        lines.append(
            f"| {row['batch']} | {', '.join(row['tasks'])} | {row.get('start', '')} | "
            f"{row.get('end', '')} | {exit_} | {row.get('free_gb_before', '')} "
            f"| {row.get('free_gb_after', '')} |"
        )
    retried = {k: v for k, v in ran_in.items() if len(v) > 1}
    lines += [
        "",
        f"Passed {len(t['ok'])} of the dataset's {len(tasks)} tasks; build failures "
        f"{len(t['nobuild'])} ({names(t['nobuild'])}); property failures "
        f"{len(t['failed'])} ({names(t['failed'])}); harness errors {len(t['errors'])} "
        f"({names(t['errors'])}); no record {len(t['missing'])} ({names(t['missing'])}).",
        "Ran in more than one batch (the last result counts): "
        + (", ".join(f"`{k}` ({', '.join(v)})" for k, v in sorted(retried.items())) or "none")
        + ".",
        "Scripts named by the records (verify_all_tasks.py, add_onset_timestamps.py): "
        + "; ".join(f"{h}, {s}" for h, s in shas) + ".",
    ]
    for r in t["nobuild"]:
        lines.append(f"- `{r['name']}`: {r.get('note', '')}")
    for r in t["errors"]:
        lines.append(f"- `{r['name']}`, harness error: {r.get('error', '')[:200]}")
    return "\n".join(lines)


def write_results(path: Path, table: str) -> None:
    text = path.read_text(encoding="utf-8") if path.is_file() else RESULTS_TEMPLATE
    if BEGIN not in text or END not in text:
        text = RESULTS_TEMPLATE + "\n" + text
    head, rest = text.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    path.write_text(f"{head}{BEGIN}\n{table}\n{END}{tail}", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", required=True, type=Path, help="The patched dataset.")
    ap.add_argument("--out", required=True, type=Path, help="Where the records go.")
    ap.add_argument("--merged", required=True, help="File name of the merged results.")
    ap.add_argument("--work", type=Path, default=None,
                    help="Where batch copies are made (default: a new temporary directory).")
    ap.add_argument("--disk-path", type=Path, default=None,
                    help="A path on the disk that holds Docker's data, whose free space is "
                    "checked (default: --work).")
    ap.add_argument("--batch-size", type=int, default=10)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--min-free-gb", type=float, default=10.0)
    ap.add_argument("--last", default="custom-memory-heap-crash",
                    help="Comma-separated tasks to run alone at the end.")
    ap.add_argument("--only", default="", help="Comma-separated tasks to run (a retry).")
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args(argv)

    tasks = sorted(p.name for p in args.dataset.iterdir() if p.is_dir())
    (args.out / "batches").mkdir(parents=True, exist_ok=True)
    log = Log(args.out / "sweep.log")
    existing = [p.stem for p in batch_files(args.out)]
    if args.only:
        wanted = [t for t in args.only.split(",") if t]
        unknown = sorted(set(wanted) - set(tasks))
        if unknown:
            print(f"not in the dataset: {unknown}", file=sys.stderr)
            return 1
        start = int(existing[-1]) + 1 if existing else 1
        batches = [(f"{start + i:02d}", [t]) for i, t in enumerate(wanted)]
    else:
        last = [t for t in args.last.split(",") if t]
        batches = [(f"{i + 1:02d}", b) for i, b in enumerate(plan(tasks, args.batch_size, last))]

    rows_path = args.out / "batches" / "batches.json"
    rows = json.loads(rows_path.read_text(encoding="utf-8")) if rows_path.is_file() else []
    work = args.work or Path(tempfile.mkdtemp(prefix="hvtb-sweep-"))
    work.mkdir(parents=True, exist_ok=True)
    disk = args.disk_path or work
    log(f"sweep of {args.dataset.name} ({len(tasks)} tasks): {len(batches)} batch(es); "
        f"harness {shown(HARNESS)}; free space measured on "
        f"{'--disk-path' if args.disk_path else '--work'}")
    status = 0
    for n, names in batches:
        if args.resume and (args.out / "batches" / f"{n}.json").is_file():
            log(f"batch {n} already has results; skipped")
            continue
        if free_gb(disk) < args.min_free_gb:
            log(f"stopping before batch {n}: {free_gb(disk):.1f} GB free, below "
                f"{args.min_free_gb} GB. Free space and rerun with --resume.")
            status = 3
            break
        row = run_batch(n, names, args.dataset, args.out, work, disk, args.jobs, log)
        rows = [r for r in rows if r["batch"] != n] + [row]
        rows_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        if row["exit"] == 2:
            log(f"batch {n}: a task is not patched by this add_onset_timestamps.py; stopping")
            status = 2
            break

    merged, ran_in = merge(args.out)
    (args.out / args.merged).write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    write_results(args.out / "RESULTS.md",
                  results_table(sorted(rows, key=lambda r: r["batch"]), merged, ran_in,
                                args.merged, tasks))
    t = tally(merged, tasks)
    log(f"merged {len(merged)} of the dataset's {len(tasks)} tasks into {args.merged}: "
        f"passed {len(t['ok'])}, build failures {len(t['nobuild'])}, property failures "
        f"{len(t['failed'])}, harness errors {len(t['errors'])}, no record "
        f"{len(t['missing'])}" + (f" ({', '.join(t['missing'])})" if t["missing"] else ""))
    if status:
        return status
    if t["missing"]:
        return 4
    return 1 if t["failed"] or t["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
