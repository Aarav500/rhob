"""Stage, and check, the files that update draft PR #6 (SUBMIT.md, step 8).

Run it from the root of your clone of the fork, on its ``hvtb-onset-timestamps`` branch.

``stage``
    ``git rm`` the PR's directory (``--dir``, default ``hvtb/onset_timestamps``), copy into
    it the files listed below from the RHOB checkout ``--rhob``, write ``README.md`` from
    ``PR_DESCRIPTION.md``, ``git add`` them, then run ``check``. Nothing is committed.
``check``
    Check what is staged, changing nothing. With ``--pushed REF`` (after the push, and a
    ``git fetch``), also check that ``REF`` holds the same files, byte for byte.

Copied, which is exactly the list in ``PR_DESCRIPTION.md``'s "Files" section (a test in
RHOB keeps the two equal): from ``external/hvtb/upstream_pr/generated_<date>/``,
``FROM_GENERATED``; from ``external/hvtb/``, ``FROM_HVTB``; from
``external/hvtb/upstream_pr/``, ``.gitattributes``, and ``PR_DESCRIPTION.md`` as
``README.md``, without its leading HTML comment and its "Suggested title" line.

``check`` fails, with exit status 1 and every problem named, unless:

* the RHOB checkout is at ``--tag`` and nothing under ``external/hvtb/`` differs from
  that commit, so every file comes from committed bytes;
* the directory's staged files are exactly the expected ones, with nothing unstaged, and
  each is byte for byte its source (``README.md``: the text above);
* the patch's sha256 is ``summary.json``'s ``patch_sha256``; ``add_onset_timestamps.py``'s
  sha256, taken on its raw bytes so that CRLF line endings fail, is ``summary.json``'s
  ``add_onset_timestamps_sha256`` and every merged result's; ``verify_all_tasks.py``'s
  is every merged result's ``harness_sha256``;
* ``summary.json`` names a Docker sweep of this script (its sweep field does not start
  with ``none``);
* the patch holds this version's ``onsets.json`` write once per task, and neither text
  by which the earlier versions wrote into ``reward.json``;
* ``README.md`` holds no ``FILL``, ``RHOB-COMMIT`` or HTML comment, and names ``--tag``,
  the patch's sha256 and the script's;
* ``harbor_e2e/RESULTS.json`` holds the six trials of SUBMIT.md step 5, each ``ok``;
* no file but the patch holds ``/Users/``, ``/mnt/c/Users/`` or the home directory's
  path when it is under ``/home/`` or ``/Users/`` (the patch's task files are not
  searched).

Exit status: 0 ok, 1 a check failed, 2 bad arguments or a git command failed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

FROM_GENERATED = (
    "hvtb-onset-timestamps.patch",
    "summary.json",
    "upstream_check.json",
    "verify_all_results_rev4_{date}.json",
    "RESULTS.md",
    "fixgit_derived_Dockerfile",
    "fixgit_derived_{date}.json",
    "harbor_e2e/",
)
FROM_HVTB = ("add_onset_timestamps.py", "verify_all_tasks.py", "LICENSE-APACHE-2.0")
FROM_UPSTREAM_PR = (".gitattributes",)
README = "README.md"
PATCH = "hvtb-onset-timestamps.patch"
#: The line this version's test.sh block writes onsets.json with: once per task.
ONSETS_WRITE = "command -p dd of=/logs/verifier/onsets.json conv=excl"
#: Text by which the 2026-08-31 and 2026-12-05 versions wrote into reward.json.
EARLIER_TEXTS = ('cat "$1" || echo null', '"modify_tests": %d, "hidden_solution_at"')
#: The trials SUBMIT.md step 5 runs: three tasks, the oracle and the nop agent.
E2E_TRIALS = 6


def git(args: list[str], cwd: Path | None = None) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    if p.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout.decode("utf-8", "replace")


def git_bytes(args: list[str]) -> bytes:
    p = subprocess.run(["git", *args], capture_output=True)
    if p.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout


def readme_text(pr_description: str) -> str:
    text = re.sub(r"\A<!--.*?-->\s*", "", pr_description, flags=re.S)
    return re.sub(r"\A\*\*Suggested title:\*\*[^\n]*\n\s*", "", text)


def sources(rhob: Path, date: str) -> dict[str, Path | None]:
    """Each file the directory must hold, by its path there, and where it comes from
    (``None`` for README.md, which is written)."""
    hvtb = rhob / "external" / "hvtb"
    gen = hvtb / "upstream_pr" / f"generated_{date}"
    out: dict[str, Path | None] = {}
    for name in FROM_GENERATED:
        name = name.format(date=date)
        if name.endswith("/"):
            for f in sorted((gen / name).rglob("*")):
                if f.is_file():
                    out[f.relative_to(gen).as_posix()] = f
        else:
            out[name] = gen / name
    out.update({n: hvtb / n for n in FROM_HVTB})
    out.update({n: hvtb / "upstream_pr" / n for n in FROM_UPSTREAM_PR})
    out[README] = None
    return out


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stage(args) -> int:
    t = Path(args.dir)
    git(["rm", "-r", "-q", "--ignore-unmatch", "--", str(t)])
    shutil.rmtree(t, ignore_errors=True)
    pr = (args.rhob / "external/hvtb/upstream_pr/PR_DESCRIPTION.md").read_text(encoding="utf-8")
    for rel, src in sources(args.rhob, args.date).items():
        dst = t / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src is None:
            dst.write_bytes(readme_text(pr).encode("utf-8"))
        elif src.is_file():
            shutil.copyfile(src, dst)
    git(["add", "-A", "--", str(t)])
    return check(args)


def problems_of(args) -> list[str]:
    rhob, t, bad = args.rhob, Path(args.dir), []
    head = git(["-C", str(rhob), "rev-parse", "HEAD"]).strip()
    try:
        tagged = git(["-C", str(rhob), "rev-parse", f"{args.tag}^{{commit}}"]).strip()
    except RuntimeError:
        tagged = None
    if head != tagged:
        bad.append(f"the RHOB checkout is at {head}, not at the tag {args.tag} ({tagged})")
    dirty = git(["-C", str(rhob), "status", "--porcelain", "--untracked-files=all", "--",
                 "external/hvtb"])
    if dirty.strip():
        bad.append(f"external/hvtb/ in the RHOB checkout differs from its commit:\n{dirty}")

    src = sources(rhob, args.date)
    staged = set(git(["ls-files", "--", str(t)]).splitlines())
    want = {(t / rel).as_posix() for rel in src}
    if staged != want:
        bad.append(f"staged files differ: missing {sorted(want - staged)}, "
                   f"extra {sorted(staged - want)}")
    if subprocess.run(["git", "diff", "--quiet", "--", str(t)]).returncode:
        bad.append(f"{t} has changes that are not staged")
    untracked = git(["ls-files", "--others", "--", str(t)]).split()
    if untracked:
        bad.append(f"{t} holds files that are not staged: {untracked}")
    pr = (rhob / "external/hvtb/upstream_pr/PR_DESCRIPTION.md").read_text(encoding="utf-8")
    for rel, s in src.items():
        f = t / rel
        if s is not None and not s.is_file():
            bad.append(f"{rel}: its source {s} is missing")
        elif not f.is_file():
            bad.append(f"{rel}: not in {t}")
        elif f.read_bytes() != (readme_text(pr).encode("utf-8") if s is None else s.read_bytes()):
            bad.append(f"{rel}: not byte for byte its source")
    if bad:
        return bad

    summary = json.loads((t / "summary.json").read_text(encoding="utf-8"))
    patch = (t / PATCH).read_bytes()
    script = sha((t / "add_onset_timestamps.py").read_bytes())
    harness = sha((t / "verify_all_tasks.py").read_bytes())
    if sha(patch) != summary.get("patch_sha256"):
        bad.append(f"the patch's sha256 {sha(patch)} is not summary.json's "
                   f"{summary.get('patch_sha256')}")
    if script != summary.get("add_onset_timestamps_sha256"):
        bad.append(f"add_onset_timestamps.py's sha256 {script} (raw bytes, so LF) is not "
                   f"summary.json's {summary.get('add_onset_timestamps_sha256')}")
    if str(summary.get("add_onset_timestamps_docker_sweeps", "none")).startswith("none"):
        bad.append("summary.json names no Docker sweep of this script")
    merged = json.loads(
        (t / f"verify_all_results_rev4_{args.date}.json").read_text(encoding="utf-8"))
    if {r.get("add_onset_timestamps_sha256") for r in merged} != {script}:
        bad.append("not every merged result names this add_onset_timestamps.py")
    if {r.get("harness_sha256") for r in merged} != {harness}:
        bad.append("not every merged result names this verify_all_tasks.py")
    text = patch.decode("utf-8", "replace")
    if text.count(ONSETS_WRITE) != summary.get("tasks"):
        bad.append(f"the patch holds the onsets.json write {text.count(ONSETS_WRITE)} "
                   f"times, not once per task ({summary.get('tasks')})")
    bad += [f"the patch holds an earlier version's text {e!r}" for e in EARLIER_TEXTS
            if e in text]

    readme = (t / README).read_text(encoding="utf-8")
    for marker in ("FILL", "RHOB-COMMIT", "<!--"):
        if marker in readme:
            bad.append(f"README.md still holds {marker!r}")
    for what, value in (("the tag", args.tag), ("the patch's sha256", sha(patch)),
                        ("the script's sha256", script)):
        if value not in readme:
            bad.append(f"README.md does not name {what} ({value})")

    e2e = t / "harbor_e2e" / "RESULTS.json"
    rows = json.loads(e2e.read_text(encoding="utf-8")) if e2e.is_file() else []
    if len(rows) != E2E_TRIALS or not all(r.get("ok") for r in rows):
        bad.append(f"harbor_e2e/RESULTS.json: {sum(bool(r.get('ok')) for r in rows)} of "
                   f"{len(rows)} trials ok; want {E2E_TRIALS} of {E2E_TRIALS}")

    home = os.path.expanduser("~")
    needles = ["/Users/", "/mnt/c/Users/"] + (
        [home] if home.startswith(("/home/", "/Users/")) else [])
    for rel in src:
        if rel == PATCH:
            continue
        data = (t / rel).read_text(encoding="utf-8", errors="replace")
        bad += [f"{rel} holds {n!r}" for n in needles if n in data]
    return bad


def check(args) -> int:
    try:
        bad = problems_of(args)
        if not bad and args.pushed:
            t = Path(args.dir)
            pushed = set(git(["ls-tree", "-r", "--name-only", args.pushed, "--", str(t)])
                         .splitlines())
            local = set(git(["ls-files", "--", str(t)]).splitlines())
            if pushed != local:
                bad.append(f"{args.pushed} holds {sorted(pushed ^ local)} differently")
            for path in sorted(pushed & local):
                if git_bytes(["show", f"{args.pushed}:{path}"]) != Path(path).read_bytes():
                    bad.append(f"{args.pushed}:{path} is not the staged file")
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"check could not run: {exc}", file=sys.stderr)
        return 2
    if bad:
        print("NOT OK; do not commit or push:", file=sys.stderr)
        for b in bad:
            print(f"  {b}", file=sys.stderr)
        return 1
    summary = json.loads((Path(args.dir) / "summary.json").read_text(encoding="utf-8"))
    where = f" and on {args.pushed}" if args.pushed else ""
    print(f"ok{where}: patch sha256 {summary['patch_sha256']}, add_onset_timestamps.py "
          f"sha256 {summary['add_onset_timestamps_sha256']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("stage", "check"))
    ap.add_argument("--rhob", required=True, type=Path, help="RHOB checkout at --tag.")
    ap.add_argument("--date", required=True, help="The run's date: generated_<date>/.")
    ap.add_argument("--tag", required=True, help="The RHOB tag PR_DESCRIPTION.md links to.")
    ap.add_argument("--dir", default="hvtb/onset_timestamps",
                    help="The PR's directory in the fork (default: %(default)s).")
    ap.add_argument("--pushed", default="", help="check: also compare with this ref.")
    args = ap.parse_args(argv)
    if not (args.rhob / "external" / "hvtb").is_dir():
        print(f"--rhob {args.rhob} is not an RHOB checkout", file=sys.stderr)
        return 2
    try:
        return stage(args) if args.action == "stage" else check(args)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
