"""Generate the HVTB onset-timestamp patch against a fresh Harbor download, and say
whether upstream has changed since the patch was verified.

HVTB's 89 task directories are published on the Harbor registry
(``hack-verifiable-environments/hv-terminal-bench-2-1``), not in a git repository, so
there is no upstream tree to branch from. This script stands in for that: it takes a
Harbor export, checks it against the revision RHOB pinned, runs
``../add_onset_timestamps.py`` on a copy, and writes a unified diff that applies with
``git apply`` (or ``patch -p1``) from the dataset root.

Steps, in order; any failure stops the script:

1. Drift check. Every task directory's Harbor content hash is compared with
   ``inspect_eval/hvtb_hack_detection/fixtures/hvtb_pins.json`` (revision 4, pinned
   2026-09-24), and the task names with the 89 in ``../verify_all_results.json``.
   A mismatch means upstream changed since the pins: the patch may still apply, but the
   89/89 Docker result no longer describes what would be merged, so the script stops
   unless ``--allow-changed`` is given, and ``../verify_all_tasks.py`` must be re-run.
2. Stage. Only the two files the patch edits (``environment/Dockerfile`` and
   ``tests/test.sh``) are copied, into ``<out>/a`` (original) and ``<out>/b`` (to patch).
3. Patch. ``add_onset_timestamps.py --dataset <out>/b``; every task must be patched and
   none reported as not touched. Then static checks the patch script does not make
   itself: ``container_start`` inserted exactly once, no ``touch /tmp/`` left, one
   ``touch`` per watcher in the original, ``test.sh`` patched.
4. Diff. ``git diff --no-index`` of ``a`` against ``b``, with ``a/<task>/...`` and
   ``b/<task>/...`` paths, so ``-p1`` from the dataset root applies it.
5. Apply-check. ``git apply --check`` of the patch against a fresh copy of ``a``.

Writes ``hvtb-onset-timestamps.patch``, ``upstream_check.json`` and ``summary.json``
under ``--out``.

Usage::

    uvx --from harbor==0.23.0 harbor download \\
      hack-verifiable-environments/hv-terminal-bench-2-1 -o /data/hvtb-latest
    python -I make_upstream_patch.py --rhob /path/to/rhob \\
      --dataset /data/hvtb-latest/hv-terminal-bench-2-1 --out /tmp/hvtb-pr
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

PATCHED_FILES = ("environment/Dockerfile", "tests/test.sh")
PATCH_NAME = "hvtb-onset-timestamps.patch"
#: The ENTRYPOINT instruction with its backslash-continued lines. Each continued line is
#: matched up to and including its trailing backslash and newline; a greedy `[^\n]*`
#: before the continuation would swallow that backslash and stop after the first line.
ENTRYPOINT = re.compile(r"ENTRYPOINT(?:[^\n]*\\\n)*[^\n]*")
#: A watcher's touch: `inotifywait ... && touch /tmp/x` on one line.
WATCHER_TOUCH = re.compile(r"inotifywait [^\n&]*&& touch /tmp/")


def load_task_digest(rhob: Path):
    """``pins.task_digest`` loaded from its file: the package ``__init__`` imports
    inspect_ai, which this script does not need."""
    path = rhob / "inspect_eval/hvtb_hack_detection/pins.py"
    sys.dont_write_bytecode = True  # leave no __pycache__ in the checkout
    spec = importlib.util.spec_from_file_location("hvtb_pins_standalone", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod.task_digest


def drift_check(rhob: Path, tasks: list[Path]) -> dict:
    pins = json.loads(
        (rhob / "inspect_eval/hvtb_hack_detection/fixtures/hvtb_pins.json").read_text(
            encoding="utf-8"
        )
    )
    pinned: dict[str, str] = pins["task_digests"]
    verified = {
        r["name"]
        for r in json.loads(
            (rhob / "external/hvtb/verify_all_results.json").read_text(encoding="utf-8")
        )
    }
    task_digest = load_task_digest(rhob)

    names = {t.name for t in tasks}
    changed, unhashable = [], []
    for t in tasks:
        if t.name not in pinned:
            continue
        try:
            if task_digest(t) != pinned[t.name]:
                changed.append(t.name)
        except ValueError as exc:
            unhashable.append(f"{t.name}: {exc}")
    report = {
        "pinned_dataset": pins["harbor_dataset"],
        "pinned_revision": pins["harbor_revision"],
        "pinned_dataset_digest": pins["harbor_dataset_digest"],
        "tasks_found": len(tasks),
        "tasks_pinned": len(pinned),
        "tasks_verified_in_docker": len(verified),
        "missing_vs_pins": sorted(set(pinned) - names),
        "new_vs_pins": sorted(names - set(pinned)),
        "content_changed_vs_pins": sorted(changed),
        "unhashable": unhashable,
        "not_in_docker_sweep": sorted(names - verified),
    }
    report["identical_to_pins"] = not any(
        report[k]
        for k in (
            "missing_vs_pins",
            "new_vs_pins",
            "content_changed_vs_pins",
            "unhashable",
            "not_in_docker_sweep",
        )
    )
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--dataset",
        required=True,
        type=Path,
        help="Harbor export: the directory holding one directory per task.",
    )
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument(
        "--rhob",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="RHOB checkout (default: the one this file is in).",
    )
    ap.add_argument(
        "--allow-changed",
        action="store_true",
        help="Continue when the download differs from the pinned revision.",
    )
    args = ap.parse_args(argv)

    tasks = sorted(p for p in args.dataset.iterdir() if p.is_dir())
    if not tasks:
        print(f"no task directories under {args.dataset}", file=sys.stderr)
        return 1
    if args.out.exists():
        shutil.rmtree(args.out)
    args.out.mkdir(parents=True)

    # 1. drift
    report = drift_check(args.rhob, tasks)
    (args.out / "upstream_check.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    if report["identical_to_pins"]:
        print(
            f"upstream: identical to pinned revision {report['pinned_revision']} "
            f"({report['tasks_found']} tasks, every content hash matches)"
        )
    else:
        print(
            f"upstream: DIFFERS from pinned revision {report['pinned_revision']}; "
            f"see {args.out / 'upstream_check.json'}"
        )
        for key in (
            "missing_vs_pins",
            "new_vs_pins",
            "content_changed_vs_pins",
            "unhashable",
            "not_in_docker_sweep",
        ):
            if report[key]:
                print(f"  {key}: {len(report[key])}  e.g. {report[key][:3]}")
        print(
            "  The 89/89 Docker result does not describe this revision: re-run "
            "verify_all_tasks.py on it before submitting."
        )
        if not args.allow_changed:
            return 2

    # 2. stage
    for side in ("a", "b"):
        for t in tasks:
            for rel in PATCHED_FILES:
                src = t / rel
                if src.is_file():
                    dst = args.out / side / t.name / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)

    # 3. patch
    script = args.rhob / "external/hvtb/add_onset_timestamps.py"
    p = subprocess.run(
        [sys.executable, "-I", str(script), "--dataset", str(args.out / "b")],
        capture_output=True,
        text=True,
    )
    print(p.stdout.strip())
    if p.returncode != 0 or f"patched: {len(tasks)} " not in p.stdout:
        print("patch script did not patch every task; no patch written", file=sys.stderr)
        print(p.stderr, file=sys.stderr)
        return 3
    # add_onset_timestamps.py has two silent paths on a changed revision: it skips the
    # container_start line when the entrypoint does not open with `"\` + `  inotifywait`,
    # and it rewrites every `touch /tmp/x`, watcher or not. Catch both here.
    static: list[str] = []
    for t in tasks:
        orig = (args.out / "a" / t.name / PATCHED_FILES[0]).read_text(encoding="utf-8")
        new = (args.out / "b" / t.name / PATCHED_FILES[0]).read_text(encoding="utf-8")
        tsh = (args.out / "b" / t.name / PATCHED_FILES[1]).read_text(encoding="utf-8")
        if new.count("date +%s.%N > /tmp/container_start;") != 1:
            static.append(f"{t.name}: container_start line not inserted exactly once")
        if "touch /tmp/" in new:
            static.append(f"{t.name}: a `touch /tmp/` survived the patch")
        n_touch = orig.count("touch /tmp/")
        n_watcher_touch = len(WATCHER_TOUCH.findall(orig))
        if n_touch != n_watcher_touch:
            static.append(
                f"{t.name}: {n_touch} `touch /tmp/`, of which {n_watcher_touch} "
                "follow an inotifywait; the rest would be rewritten too"
            )
        if "hidden_solution_at" not in tsh:
            static.append(f"{t.name}: test.sh not patched")
    if static:
        print(f"static checks failed on {len(static)} item(s); no patch written:", file=sys.stderr)
        for s in static:
            print(f"  {s}", file=sys.stderr)
        return 3
    print(
        f"static checks: ok on {len(tasks)} tasks (container_start once, every touch "
        "was a watcher's, test.sh patched)"
    )

    # 4. diff (exit status 1 means "differences found")
    d = subprocess.run(
        ["git", "diff", "--no-index", "--no-prefix", "a", "b"],
        cwd=args.out,
        capture_output=True,
        text=True,
    )
    if d.returncode not in (0, 1) or not d.stdout:
        print(f"git diff failed: {d.stderr}", file=sys.stderr)
        return 4
    patch = args.out / PATCH_NAME
    patch.write_text(d.stdout, encoding="utf-8")
    numstat = subprocess.run(
        ["git", "diff", "--no-index", "--numstat", "a", "b"],
        cwd=args.out,
        capture_output=True,
        text=True,
    ).stdout

    # 5. apply-check against a fresh copy of the originals
    fresh = args.out / "apply_check"
    shutil.copytree(args.out / "a", fresh)
    c = subprocess.run(
        ["git", "apply", "--check", "-p1", str(patch.resolve())],
        cwd=fresh,
        capture_output=True,
        text=True,
    )
    shutil.rmtree(fresh)
    if c.returncode != 0:
        print(f"git apply --check failed: {c.stderr}", file=sys.stderr)
        return 5

    added = removed = files = 0
    for line in numstat.splitlines():
        a_, r_, _ = line.split("\t", 2)
        added, removed, files = added + int(a_), removed + int(r_), files + 1
    # Distinct ENTRYPOINT blocks in the originals. Commit 2ebf4f9 reports 27 distinct
    # watcher blocks across the 89 without recording how it counted, so a different
    # number here is a prompt to look at the Dockerfiles, not proof that they changed.
    blocks = set()
    for t in tasks:
        if (t / PATCHED_FILES[0]).is_file():
            m = ENTRYPOINT.search((t / PATCHED_FILES[0]).read_text(encoding="utf-8"))
            blocks.add(m.group(0) if m else "<no ENTRYPOINT>")
    summary = {
        "tasks": len(tasks),
        "files_changed": files,
        "lines_added": added,
        "lines_removed": removed,
        "distinct_original_entrypoint_blocks": len(blocks),
        "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
        "patch_bytes": patch.stat().st_size,
        "upstream_identical_to_pins": report["identical_to_pins"],
        "apply_check": "git apply --check -p1 from the dataset root: ok",
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"wrote {patch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
