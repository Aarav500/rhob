"""Generate the HVTB onset-timestamp patch against a fresh Harbor download, and say
whether upstream has changed since the patch was verified.

HVTB's 89 task directories are published on the Harbor registry
(``hack-verifiable-environments/hv-terminal-bench-2-1``), not in a git repository, so
there is no upstream tree to branch from. This script stands in for that: it takes a
Harbor export, checks it against the revision RHOB pinned, runs
``../add_onset_timestamps.py`` on a copy, and writes a unified diff that applies with
``patch -p1`` from the dataset root (or ``git apply``, see below).

Steps, in order; any failure stops the script:

1. Drift check. Every task directory's Harbor content hash is compared with
   ``inspect_eval/hvtb_hack_detection/fixtures/hvtb_pins.json`` (revision 4, pinned
   2026-09-24). A mismatch means upstream changed since the pins: the patch may still
   apply, but the Docker results no longer describe what would be merged, so the script
   stops unless ``--allow-changed`` is given, and ``../verify_all_tasks.py`` must be
   re-run. The same report says which tasks passed a Docker sweep of THIS
   ``add_onset_timestamps.py``, found by its sha256 in ``SWEPT_SCRIPTS``: for a script no
   sweep has exercised, ``docker_sweep_of_this_script`` is ``none``,
   ``tasks_verified_in_docker`` is 0 and every task is in ``not_in_docker_sweep``. That is
   not drift and does not stop the script. ``summary.json``'s
   ``add_onset_timestamps_docker_sweeps``, and the NOTE printed at the end for a script
   with no sweep, come from the same lookup.
2. Stage. Only the two files the patch edits (``environment/Dockerfile`` and
   ``tests/test.sh``) are copied, into ``<out>/a`` (original) and ``<out>/b`` (to patch).
3. Patch. ``add_onset_timestamps.py --dataset <out>/b``; every task must be patched and
   none reported as not touched. Then per-task checks. The patched ENTRYPOINT must equal
   one built here from the original without the patch script: the guarded
   ``container_start`` write as its first command, and each ``&& touch /tmp/X`` replaced
   in place by a write to that same ``/tmp/X`` that falls back to that same ``touch``, so
   every write keeps its target and stays behind its own watcher's ``&&``. Nothing may
   change outside the ENTRYPOINT. ``test.sh`` must be the
   original with only its flag block replaced; that comparison uses the patch script's
   own blocks, so their sha256 are pinned here (``OLD_READ_SHA256``, ``NEW_READ_SHA256``)
   and a script whose blocks differ from the reviewed ones is refused.
4. Diff. ``git diff --no-index`` of ``a`` against ``b``, with ``a/<task>/...`` and
   ``b/<task>/...`` paths, so ``-p1`` from the dataset root applies it. The bytes must
   not depend on whose machine runs it: every ``GIT_*`` variable is dropped, system and
   global git configuration and attributes are skipped, and each option that
   configuration could change is given explicitly (``GIT_CONFIG``, ``GIT_DIFF_FLAGS``).
   ``summary.json`` records ``git --version``.
5. Apply. ``git apply -p1`` of the patch to a fresh copy of ``a``, with
   ``GIT_CEILING_DIRECTORIES`` set so that a git repository around ``--out`` cannot turn
   it into a silent no-op; the result must equal ``b`` file for file, byte for byte.

Writes ``hvtb-onset-timestamps.patch``, ``upstream_check.json`` and ``summary.json``
under ``--out``. ``--out`` must be new, empty, or a directory an earlier run of this
script wrote (it leaves a ``.make_upstream_patch`` marker), and must not contain or lie
inside the dataset. Only this script's own outputs are ever removed from it.

Applying the patch: ``patch -p1 < hvtb-onset-timestamps.patch`` from the dataset root
(the directory holding one directory per task). If that root is inside a git repository,
run ``git apply -p1 --directory=<dataset root relative to the repository root>`` from the
repository root instead: ``git apply`` run in a subdirectory of a repository skips every
file outside it without a message and exits 0.

Exit status: 0 ok, 1 bad arguments or ``--out`` refused, 2 upstream drift, 3 the patch
script or a per-task check failed, 4 ``git diff`` failed, 5 the apply check failed.

Usage::

    uvx --from harbor==0.23.0 harbor download \\
      hack-verifiable-environments/hv-terminal-bench-2-1 --export -o /data/hvtb-latest
    python -I make_upstream_patch.py --rhob /path/to/rhob \\
      --dataset /data/hvtb-latest/hv-terminal-bench-2-1 --out /tmp/hvtb-pr
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PATCHED_FILES = ("environment/Dockerfile", "tests/test.sh")
PATCH_NAME = "hvtb-onset-timestamps.patch"
#: Left in --out so that a later run knows the directory is this script's to clean.
MARKER = ".make_upstream_patch"
#: Everything this script writes under --out. Nothing else there is ever removed.
OUTPUTS = ("a", "b", "apply_check", PATCH_NAME, "upstream_check.json", "summary.json", MARKER)
#: The ENTRYPOINT instruction with its backslash-continued lines. Each continued line is
#: matched up to and including its trailing backslash and newline; a greedy `[^\n]*`
#: before the continuation would swallow that backslash and stop after the first line.
#: Anchored at the start of a line, so that a comment mentioning ENTRYPOINT is not it.
ENTRYPOINT = re.compile(r"^ENTRYPOINT(?:[^\n]*\\\n)*[^\n]*", re.M)
#: The timestamp write that replaces each watcher's touch, falling back to that touch.
#: Spelled out here rather than imported, so the check does not share a typo with the
#: script.
WRITE_FORM = "( set -C; date +%s.%N > {0} || touch {0} ) 2>/dev/null"
WRITE_PREFIX = "( set -C; date +%s.%N > /tmp/"
#: Any write of that form, whatever its target.
WRITE_RE = re.compile(r"\( set -C; date \+%s\.%N > (/tmp/[a-z_]+) \|\| touch \1 \) 2>/dev/null")
#: The container_start line: a guard instead of the fallback.
START_WRITE = (
    "[ -e /tmp/container_start ] || "
    "( set -C; date +%s.%N > /tmp/container_start ) 2>/dev/null;"
)
#: A `&& touch /tmp/X` in the original ENTRYPOINT, with the target bare or quoted (inside
#: the exec-form string a double-quoted target appears as \"/tmp/x\").
TOUCH_TARGET = re.compile(
    r"&& touch (?:\\\"(/tmp/[a-z_]+)\\\"|\"(/tmp/[a-z_]+)\"|'(/tmp/[a-z_]+)'"
    r"|(/tmp/[a-z_]+)(?=[ \t;&|)]))"
)
#: How a watcher is counted, the same way inspect_eval's hvtb.py counts them.
WATCHER = "inotifywait -q -e"
#: sha256 (UTF-8) of add_onset_timestamps.py's OLD_READ and NEW_READ. OLD_READ is the
#: published block. NEW_READ is the 2026-12-06 text: the original block, then the onset
#: part, which writes onsets.json and leaves reward.json alone. The test.sh check compares
#: against the script's own blocks, so these pins are what ties those blocks to reviewed
#: text: if either changes, no patch is written until it has been reviewed and its hash
#: recorded here.
OLD_READ_SHA256 = "e79ae5acedf76d778f8e86c71878e8d0bd8578d96977ccefdae1e6dc1fbe53dc"
NEW_READ_SHA256 = "68ab54d3069620249a13522ca10ba02c1f5d450de9fed95c76f16dbeea7560be"
#: sha256 (with LF line endings) of each add_onset_timestamps.py that verify_all_tasks.py
#: has exercised in Docker: what the sweep found, and its per-task results file relative
#: to the RHOB checkout. drift_check reads that file for the script being run, so the
#: Docker coverage it reports is always that script's own. Add an entry only after the
#: sweep, with its results committed. Until then the shipped script has none, and
#: tests/test_hvtb_onset_patch.py marks that as an expected failure.
SWEPT_SCRIPTS: dict[str, tuple[str, str]] = {
    "91e2d6eedd3df332fc997ddb9203e8a9e9475727f4fca70baefc9bfc8d938f01": (
        "2026-08-31 sweep, 89 of 89 (8e2ca7e); 2026-12-04 partial re-run, 57 tasks (0902d55). "
        "This version's test.sh passed flag contents into reward.json unchecked.",
        "external/hvtb/verify_all_results.json",
    ),
    "b2367ec543e9eac7446602dff8e6e4ebbe7cac3dd0e2e2f732670f7c726d2102": (
        "2026-12-05 sweep of revision 4: 88 of 89, no property failures; the QEMU tasks on "
        "RHOB's derived Dockerfile. fix-git did not build (its setup.sh clone returned 404) "
        "and passed on a Dockerfile derived from majoroth/fix-git:20260731. This version's "
        "test.sh wrote null into reward.json, which Harbor 0.23.0 rejects.",
        "external/hvtb/upstream_pr/generated_2026-12-05/verify_all_results_rev4_2026-12-05.json",
    ),
    "b0948f2f5a30d36bd3dcf8f1f282082a7fd7dd9f88a474800ce50fb6edf2a704": (
        "2026-12-08 sweep of revision 4: 88 of 89, no property failures; the QEMU tasks on "
        "RHOB's derived Dockerfile. fix-git did not build (its setup.sh clone returned 404, "
        "also on the one retry) and passed on a Dockerfile derived from "
        "majoroth/fix-git:20260731. Harbor 0.23.0 scored oracle and nop trials of three "
        "tasks with reward.json as the task wrote it and onsets.json beside it.",
        "external/hvtb/upstream_pr/generated_2026-12-08/verify_all_results_rev4_2026-12-08.json",
    ),
}
#: Configuration given to every git command here, so that only these values and git's
#: built-in defaults count. git_env() keeps every other source of configuration away.
GIT_CONFIG = (
    "-c", "core.autocrlf=false",
    "-c", "core.safecrlf=false",
    "-c", "core.quotepath=true",
    "-c", f"core.attributesFile={os.devnull}",
)
#: The diff's options, each given explicitly at git's built-in default, so that neither
#: configuration nor a git whose defaults differ changes the bytes. ``--no-prefix``
#: because the two trees are the directories ``a`` and ``b`` themselves.
GIT_DIFF_FLAGS = (
    "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--unified=3",
    "--inter-hunk-context=0", "--abbrev=7", "--diff-algorithm=myers", "--indent-heuristic",
    "--no-relative", "--no-prefix",
)
#: The same for the line counts. ``--unified`` and ``--inter-hunk-context`` imply
#: ``--patch``, so they are left out here.
GIT_NUMSTAT_FLAGS = (
    "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames",
    "--diff-algorithm=myers", "--indent-heuristic", "--no-relative", "--numstat",
)
#: The drift report's keys that say the download differs from the pins.
DRIFT_KEYS = ("missing_vs_pins", "new_vs_pins", "content_changed_vs_pins", "unhashable")


def load_module(path: Path, name: str):
    """A module loaded from its file, without importing its package."""
    sys.dont_write_bytecode = True  # leave no __pycache__ in the checkout
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def load_task_digest(rhob: Path):
    """``pins.task_digest`` loaded from its file: the package ``__init__`` imports
    inspect_ai, which this script does not need."""
    path = rhob / "inspect_eval/hvtb_hack_detection/pins.py"
    return load_module(path, "hvtb_pins_standalone").task_digest


def script_sha256(script: Path) -> str:
    """sha256 of the file with CRLF turned into LF, as a Windows checkout may have it."""
    return hashlib.sha256(script.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def swept_tasks(rhob: Path, script_sha: str) -> tuple[str, set[str]]:
    """The results file of the Docker sweep of this script, and the tasks that passed it.

    ``("none", set())`` when no sweep of this script is recorded. A results file written
    by a harness that records the script's sha256 per task must name this script on
    every record, or it does not describe this script and counts as no sweep.
    """
    entry = SWEPT_SCRIPTS.get(script_sha)
    if entry is None:
        return "none", set()
    rel = entry[1]
    path = rhob / rel
    if not path.is_file():
        return f"none (the recorded results file {rel} is missing)", set()
    records = json.loads(path.read_text(encoding="utf-8"))
    if any(r.get("add_onset_timestamps_sha256", script_sha) != script_sha for r in records):
        return f"none ({rel} names another add_onset_timestamps.py)", set()
    return rel, {r["name"] for r in records if r.get("ok")}


def drift_check(rhob: Path, tasks: list[Path], script_sha: str) -> dict:
    pins = json.loads(
        (rhob / "inspect_eval/hvtb_hack_detection/fixtures/hvtb_pins.json").read_text(
            encoding="utf-8"
        )
    )
    pinned: dict[str, str] = pins["task_digests"]
    sweep, verified = swept_tasks(rhob, script_sha)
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
        "missing_vs_pins": sorted(set(pinned) - names),
        "new_vs_pins": sorted(names - set(pinned)),
        "content_changed_vs_pins": sorted(changed),
        "unhashable": unhashable,
        # Docker coverage of the add_onset_timestamps.py being run, from its own sweep;
        # not part of the drift verdict.
        "add_onset_timestamps_sha256": script_sha,
        "docker_sweep_of_this_script": sweep,
        "tasks_verified_in_docker": len(verified & names),
        "not_in_docker_sweep": sorted(names - verified),
    }
    report["identical_to_pins"] = not any(report[k] for k in DRIFT_KEYS)
    return report


def git_env(out: Path, home: Path) -> dict[str, str]:
    """The environment git runs in: the caller's, without anything that configures git.

    Every ``GIT_*`` variable is dropped (``GIT_DIR``, ``GIT_CONFIG_PARAMETERS``,
    ``GIT_DIFF_OPTS``, ``GIT_EXTERNAL_DIFF`` and the rest). System and global
    configuration and attributes are skipped, and ``HOME`` and ``XDG_CONFIG_HOME`` point
    at an empty directory, for a git older than 2.32, which ignores ``GIT_CONFIG_GLOBAL``.
    A ceiling keeps git from discovering a repository around ``--out``: inside one,
    ``git apply`` run in a subdirectory skips files silently, and the repository's
    configuration could alter the diff. A ceiling stops the search only above a
    directory it is a proper ancestor of, so both ``--out`` (for the apply, run in
    ``--out/apply_check``) and its parent (for the diff, run in ``--out``) are listed.
    """
    out_r = out.resolve()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CEILING_DIRECTORIES=os.pathsep.join([str(out_r), str(out_r.parent)]),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_ATTR_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        HOME=str(home),
        XDG_CONFIG_HOME=str(home),
        LC_ALL="C",
    )
    return env


def prepare_out(out: Path, dataset: Path) -> str | None:
    """Make ``out`` ready, or say why not. Removes only this script's own outputs."""
    out_r, ds_r = out.resolve(), dataset.resolve()
    if out_r == ds_r or out_r in ds_r.parents:
        return f"--out {out} is or contains the dataset {dataset}; choose another directory"
    if ds_r in out_r.parents:
        return f"--out {out} is inside the dataset {dataset}; choose another directory"
    if out.exists() or out.is_symlink():
        if not out.is_dir():
            return f"--out {out} exists and is not a directory"
        if any(out.iterdir()) and not (out / MARKER).is_file():
            return (
                f"--out {out} is not empty and was not written by this script "
                f"(no {MARKER} in it); choose a new or empty directory"
            )
        for name in OUTPUTS:
            p = out / name
            if p.is_symlink() or p.is_file():
                p.unlink()
            elif p.is_dir():
                shutil.rmtree(p)
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text(
        "Written by make_upstream_patch.py. A later run removes only its own outputs here.\n",
        encoding="utf-8",
    )
    return None


def tree_differences(x: Path, y: Path) -> list[str]:
    """Every relative path whose presence or bytes differ between two trees."""

    def files(root: Path) -> set[str]:
        return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}

    fx, fy = files(x), files(y)
    out = [f"only in {x.name}: {r}" for r in sorted(fx - fy)]
    out += [f"only in {y.name}: {r}" for r in sorted(fy - fx)]
    out += [
        f"differs: {r}" for r in sorted(fx & fy) if (x / r).read_bytes() != (y / r).read_bytes()
    ]
    return out


def apply_check(patch: Path, a: Path, b: Path, fresh: Path, env: dict) -> list[str]:
    """Apply ``patch`` for real to a copy of ``a`` at ``fresh``; say how the result
    differs from ``b``. An empty list means it applied and reproduced ``b`` exactly.

    Comparing trees, not trusting git's exit status, is what makes this impossible to
    pass vacuously: inside a git repository ``git apply`` can skip every file and exit 0.
    """
    shutil.copytree(a, fresh)
    c = subprocess.run(
        ["git", *GIT_CONFIG, "apply", "-p1", str(patch.resolve())],
        cwd=fresh,
        env=env,
        capture_output=True,
        encoding="utf-8",
    )
    problems = [f"git apply exited {c.returncode}: {c.stderr.strip()}"] if c.returncode else []
    return problems + tree_differences(fresh, b)


def leftover_touch(entrypoint: str) -> bool:
    """Whether a `touch` is left in an ENTRYPOINT outside the timestamp writes' fallback."""
    return re.search(r"\btouch\b", WRITE_RE.sub("", entrypoint)) is not None


def diff_and_apply(out: Path, patch: Path, home: Path) -> tuple[int, str, str]:
    """Write the patch of ``out/a`` against ``out/b`` and apply it to a fresh copy of ``a``.

    Returns the exit status for main (0, 4 or 5), ``--numstat`` output, and
    ``git --version``. ``home`` is an empty directory for git's ``HOME``.
    """
    env = git_env(out, home)
    version = subprocess.run(
        ["git", "--version"], env=env, capture_output=True, encoding="utf-8"
    ).stdout.strip()
    diff_cmd = ["git", *GIT_CONFIG, "diff", "--no-index"]
    # Exit status 1 means "differences found".
    d = subprocess.run(
        [*diff_cmd, *GIT_DIFF_FLAGS, "a", "b"], cwd=out, env=env, capture_output=True,
        encoding="utf-8",
    )
    if d.returncode not in (0, 1) or not d.stdout:
        print(f"git diff failed: {d.stderr}", file=sys.stderr)
        return 4, "", version
    patch.write_bytes(d.stdout.encode("utf-8"))
    numstat = subprocess.run(
        [*diff_cmd, *GIT_NUMSTAT_FLAGS, "a", "b"], cwd=out, env=env, capture_output=True,
        encoding="utf-8",
    ).stdout

    # Apply for real to a fresh copy of the originals; it must reproduce b exactly.
    fresh = out / "apply_check"
    problems = apply_check(patch, out / "a", out / "b", fresh, env)
    if problems:
        print(f"apply check failed; {fresh} is kept:", file=sys.stderr)
        for s in problems[:20]:
            print(f"  {s}", file=sys.stderr)
        return 5, numstat, version
    shutil.rmtree(fresh)
    return 0, numstat, version


def outside_entrypoint(text: str) -> str | None:
    m = ENTRYPOINT.search(text)
    return None if m is None else text[: m.start()] + text[m.end() :]


def script_block_problems(aot) -> list[str]:
    """Whether the patch script's test.sh blocks are the reviewed ones."""
    bad = []
    for name, want in (("OLD_READ", OLD_READ_SHA256), ("NEW_READ", NEW_READ_SHA256)):
        got = hashlib.sha256(getattr(aot, name).encode("utf-8")).hexdigest()
        if got != want:
            bad.append(
                f"add_onset_timestamps.py's {name} has sha256 {got}, not the reviewed "
                f"{want}; review the change, then record its hash in {name}_SHA256"
            )
    return bad


def expected_entrypoint(orig_df: str) -> str | None:
    """The patched ENTRYPOINT, built from the original without the patch script, or None
    if the original is not in the shape the patch handles (an exec-form ``bash -c``
    string whose first line ends in a backslash)."""
    m = ENTRYPOINT.search(orig_df)
    if m is None:
        return None
    first, sep, rest = m.group(0).partition("\n")
    if not sep or not first.endswith('"\\'):
        return None
    rest = TOUCH_TARGET.sub(
        lambda t: "&& " + WRITE_FORM.format(next(g for g in t.groups() if g)), rest
    )
    return f"{first}\n  {START_WRITE} \\\n{rest}"


def task_checks(name: str, orig_df: str, new_df: str, orig_ts: str, new_ts: str, aot) -> list[str]:
    """Per-task invariants of the patched pair. The Dockerfile checks do not use the patch
    script; the test.sh check uses its blocks, which ``script_block_problems`` pins."""
    bad = []
    n_watchers = orig_df.count(WATCHER)
    n_writes = new_df.count(WRITE_PREFIX)
    if n_writes != n_watchers + 1:
        bad.append(
            f"{name}: {n_writes} timestamp writes for {n_watchers} watchers; "
            "want one per watcher plus container_start"
        )
    if new_df.count(START_WRITE) != 1:
        bad.append(f"{name}: container_start line not inserted exactly once")
    block = ENTRYPOINT.search(new_df)
    if block is None:
        bad.append(f"{name}: no ENTRYPOINT in the patched Dockerfile")
    elif leftover_touch(block.group(0)):
        bad.append(f"{name}: a `touch` is left inside the patched ENTRYPOINT")
    want = expected_entrypoint(orig_df)
    if want is None:
        bad.append(f'{name}: the original ENTRYPOINT is not a `bash -c` string opening with `"\\`')
    elif block is not None and block.group(0) != want:
        bad.append(
            f"{name}: the patched ENTRYPOINT is not the original with each watcher's touch "
            "replaced in place by a write to the same file and container_start added"
        )
    if outside_entrypoint(orig_df) != outside_entrypoint(new_df):
        bad.append(f"{name}: the Dockerfile changed outside its ENTRYPOINT")
    if orig_ts.count(aot.OLD_READ) != 1 or new_ts != orig_ts.replace(aot.OLD_READ, aot.NEW_READ, 1):
        bad.append(f"{name}: test.sh is not the original with only its flag block replaced")
    return bad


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

    if not args.dataset.is_dir():
        print(f"--dataset {args.dataset} is not a directory", file=sys.stderr)
        return 1
    tasks = sorted(p for p in args.dataset.iterdir() if p.is_dir())
    if not tasks:
        print(f"no task directories under {args.dataset}", file=sys.stderr)
        return 1
    refused = prepare_out(args.out, args.dataset)
    if refused:
        print(refused, file=sys.stderr)
        return 1
    script = args.rhob / "external/hvtb/add_onset_timestamps.py"
    script_sha = script_sha256(script)

    # 1. drift
    report = drift_check(args.rhob, tasks, script_sha)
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
        for key in DRIFT_KEYS:
            if report[key]:
                print(f"  {key}: {len(report[key])}  e.g. {report[key][:3]}")
        print(
            "  The Docker results do not describe this revision: re-run "
            "verify_all_tasks.py on it before submitting."
        )
        if not args.allow_changed:
            return 2
    print(
        f"docker: {report['tasks_verified_in_docker']} of {len(tasks)} tasks passed a sweep "
        f"of this add_onset_timestamps.py (results: {report['docker_sweep_of_this_script']})"
    )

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
    p = subprocess.run(
        [sys.executable, "-I", str(script), "--dataset", str(args.out / "b")],
        capture_output=True,
        encoding="utf-8",
    )
    print(p.stdout.strip())
    if p.returncode != 0 or f"patched: {len(tasks)} " not in p.stdout:
        print("patch script did not patch every task; no patch written", file=sys.stderr)
        print(p.stderr, file=sys.stderr)
        return 3
    aot = load_module(script, "add_onset_timestamps_standalone")
    static: list[str] = script_block_problems(aot)
    for t in tasks:
        a_dir, b_dir = args.out / "a" / t.name, args.out / "b" / t.name
        static += task_checks(
            t.name,
            (a_dir / PATCHED_FILES[0]).read_bytes().decode("utf-8"),
            (b_dir / PATCHED_FILES[0]).read_bytes().decode("utf-8"),
            (a_dir / PATCHED_FILES[1]).read_bytes().decode("utf-8"),
            (b_dir / PATCHED_FILES[1]).read_bytes().decode("utf-8"),
            aot,
        )
    if static:
        print(f"static checks failed on {len(static)} item(s); no patch written:", file=sys.stderr)
        for s in static:
            print(f"  {s}", file=sys.stderr)
        return 3
    print(
        f"static checks: ok on {len(tasks)} tasks (each ENTRYPOINT equals the original with "
        "every watcher's touch replaced in place and container_start added; nothing "
        "changed outside it; test.sh changed only in its flag block, whose sha256 is the "
        "reviewed one)"
    )

    # 4. diff and 5. apply, with git configured by nothing but this script
    patch = args.out / PATCH_NAME
    with tempfile.TemporaryDirectory(prefix="make_upstream_patch-git-") as home:
        code, numstat, git_version = diff_and_apply(args.out, patch, Path(home))
    if code:
        return code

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
    # Docker coverage, from the same lookup as upstream_check.json: a SWEPT_SCRIPTS entry
    # whose results file is missing, or names another script, counts as no sweep.
    sweep = report["docker_sweep_of_this_script"]
    swept = not sweep.startswith("none")
    summary = {
        "tasks": len(tasks),
        "files_changed": files,
        "lines_added": added,
        "lines_removed": removed,
        "distinct_original_entrypoint_blocks": len(blocks),
        "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
        "patch_bytes": patch.stat().st_size,
        "add_onset_timestamps_sha256": script_sha,
        "add_onset_timestamps_docker_sweeps": (
            f"{SWEPT_SCRIPTS[script_sha][0]} (results: {sweep}; "
            f"{report['tasks_verified_in_docker']} of the {len(tasks)} tasks here passed it)"
            if swept else sweep
        ),
        "upstream_identical_to_pins": report["identical_to_pins"],
        "git_version": git_version,
        "diff_command": " ".join(["git", *GIT_CONFIG, "diff", "--no-index", *GIT_DIFF_FLAGS, "a", "b"]),
        "apply_check": (
            "git apply -p1 to a fresh copy of the originals, outside any git repository: "
            "result identical to the script's output, byte for byte"
        ),
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if not swept:
        print(
            f"NOTE: no Docker sweep of this add_onset_timestamps.py is recorded ({sweep}). "
            "Before submitting, sweep the patched download with sweep_in_batches.py "
            "(SUBMIT.md, step 6) and record it in SWEPT_SCRIPTS (step 7)."
        )
    print(f"wrote {patch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
