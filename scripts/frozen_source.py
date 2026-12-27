"""The drawing-source digest and ``results/v6/frozen_source.json`` (docs/ADMISSION_FIX_PREREG.md, §8).

    python scripts/frozen_source.py digest [--commit REV]
        print the drawing-source digest of REV (default HEAD)
    python scripts/frozen_source.py parts [--commit REV]
        print what the digest hashes after the ls-tree bytes, and the ls-tree's SHA-256
    python scripts/frozen_source.py compare REV_A REV_B
        exit 1, printing every part that differs, unless the two digests are equal
        (regenerate.yml's from_run check)
    python scripts/frozen_source.py write --commit REV --attempt N [--replace] [--out PATH]
        write results/v6/frozen_source.json for C* = REV at attempt N; refuses to overwrite
        an existing file without --replace (section 8 replaces it only at a new attempt)
    python scripts/frozen_source.py check [--path PATH]
        the file's format, and its digest and in-clear parts against its own commit
    python scripts/frozen_source.py check-argv --step STEP --artifact JSON --branch BRANCH
            [--base B] [--path PATH]
        the artifact's provenance.argv against STEP's row of the frozen argument table,
        output paths set aside (every drawing job's commit gate); passes, saying so, when
        the frozen file does not exist yet, and on a branch whose name starts dryrun/

This file is not a drawing source: nothing it does enters a drawn value, so a defect in
it is fixed as one outside the drawing sources (section 8's kind (b)), without moving the
digest. That is why the writer, the ``from_run`` comparison and the commit gates' check
of an artifact's command line are here, with their own code, and not in
``src/rhob/v3/frozen_source.py``: that module holds only what a drawn value or
``--governed``'s refusal needs (the paths, the argument table, the digest and the frozen
file's format), and a fix there changes the digest. ``results/v6/frozen_source.json`` is
committed after C*, alone; nothing in step (2) writes it.

**The dry run.** Step (4a)'s dry run is repeated at a new candidate when the failure rule
moves the round to attempt 2 or 3, and the earlier attempt's frozen file is still in the
tree then. The dry run draws on purpose at settings no governed draw uses (the ledger at
``B_DEV`` without ``--governed``, the board and the draws at ``--n-seeds 1``), and the
plan job refuses a governed base on a ``dryrun/`` branch, so on such a branch the commit
gates do not hold command lines to the table: ``check-argv`` says so and passes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from rhob.v3 import frozen_source as fs  # noqa: E402
from rhob.v3.gate_seeds import ATTEMPTS  # noqa: E402

#: The prefix of a branch the dry run of step (4a) runs on (regenerate.yml's plan job).
DRYRUN_PREFIX = "dryrun/"

_PLACEHOLDER = re.compile(r"^<([a-z-]+)>$")


# --------------------------------------------------------------------------------------
# results/v6/frozen_source.json
# --------------------------------------------------------------------------------------


def frozen_payload(commit: str = "HEAD", attempt: int = 1,
                   root: Path = _REPO_ROOT) -> dict[str, Any]:
    """The content of ``results/v6/frozen_source.json`` for ``commit`` (C*) at ``attempt``."""
    if attempt not in (1, 2, 3):
        raise fs.FrozenSourceError(
            f"attempt is 1, 2 or 3 (section 8's failure rule), got {attempt}")
    parts = fs.digest_parts(commit, root)
    return {
        "schema": fs.SCHEMA,
        "attempt": int(attempt),
        "commit": parts["commit"],
        "digest": fs.digest_of_parts(parts),
        "digest_definition": (
            "SHA-256 over the bytes of `git ls-tree -r <commit> -- <drawing_source_paths>`, "
            "then the lines `numerics`, NAME=VALUE per entry of regenerate.yml's "
            "workflow-level env: in file order, `cache-key-names`, the calibration-cache "
            "action's key variables space-separated, `arguments`, and `<step>\\t<command>` "
            "per row of `arguments`; each line ends with a newline "
            "(docs/ADMISSION_FIX_PREREG.md, section 8; src/rhob/v3/frozen_source.py)"
        ),
        "drawing_source_paths": list(fs.DRAWING_SOURCE_PATHS),
        "numerics": {name: value for name, value in parts["numerics"]},
        "cache_key_names": list(parts["cache_key_names"]),
        "arguments": [{"step": s, "command": c} for s, c in parts["arguments"]],
    }


# --------------------------------------------------------------------------------------
# An artifact's command line against its row (the commit gates)
# --------------------------------------------------------------------------------------


def _script_path(token: str, root: Path) -> str:
    path = Path(token)
    if path.is_absolute():
        try:
            path = path.resolve().relative_to(root.resolve())
        except ValueError:
            return token
    return os.path.normpath(str(path)).replace(os.sep, "/")


def artifact_argv_problems(argv: Sequence[Any], step: str, frozen: dict[str, Any], *,
                           base: int | None = None, root: Path = _REPO_ROOT) -> list[str]:
    """Why an artifact's recorded ``argv`` is not ``step``'s row of the frozen table.

    Token by token: literal tokens equal and in place (so a flag added, dropped or moved
    does not match), ``argv[0]`` as a repository-relative path, ``<out>`` set aside,
    ``<base>`` one of the frozen attempt's governed bases and ``<ledger-base>`` its ledger
    base (each equal to ``base`` when given), ``<r>`` a draw id 0..19, ``<d>`` a number,
    any other placeholder a value that is not a flag.
    """
    rows = {r["step"]: r["command"] for r in frozen["arguments"]}
    if step not in rows:
        return [f"no row {step!r} in the frozen argument table"]
    template, got = rows[step].split(), [str(a) for a in argv]
    shown = " ".join(got)
    if not got:
        return ["the artifact records an empty command line"]
    got[0] = _script_path(got[0], root)
    if len(got) != len(template):
        return [f"the command line {shown!r} has {len(got)} tokens; the argument table's "
                f"{step!r} row ({rows[step]!r}) has {len(template)}"]
    attempt = int(frozen["attempt"])
    ledger_base = int(ATTEMPTS[attempt]["ledger"])  # type: ignore[call-overload]
    governed = {ledger_base, *(int(b) for b in ATTEMPTS[attempt]["confirm"])}  # type: ignore[union-attr]
    problems = []
    for i, (want, have) in enumerate(zip(template, got)):
        m = _PLACEHOLDER.match(want)
        if not m:
            if want != have:
                problems.append(f"token {i} of {shown!r} is {have!r}; the argument table's "
                                f"{step!r} row has {want!r}")
            continue
        name = m.group(1)
        if not have or (have.startswith("--") and name != "out"):
            problems.append(f"token {i} ({have!r}) cannot be {want}")
        elif name == "out":
            continue
        elif name in ("base", "ledger-base"):
            allowed = governed if name == "base" else {ledger_base}
            value = int(have) if re.fullmatch(r"[0-9]+", have) else None
            if value not in allowed:
                problems.append(f"{want} {have!r} is not one of attempt {attempt}'s "
                                f"{sorted(allowed)}")
            elif base is not None and value != int(base):
                problems.append(f"{want} {have} is not this run's base {base}")
        elif name == "r":
            if not (re.fullmatch(r"[0-9]+", have) and 0 <= int(have) <= 19):
                problems.append(f"<r> {have!r} is not a draw id 0..19")
        elif name == "d":
            try:
                float(have)
            except ValueError:
                problems.append(f"<d> {have!r} is not a difficulty")
    return problems


# --------------------------------------------------------------------------------------
# The command line
# --------------------------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("digest", help="print a commit's drawing-source digest")
    d.add_argument("--commit", default="HEAD")
    pa = sub.add_parser("parts", help="print the digest's input after the ls-tree bytes")
    pa.add_argument("--commit", default="HEAD")
    c = sub.add_parser("compare", help="exit 1 unless two commits' digests are equal")
    c.add_argument("a")
    c.add_argument("b")
    w = sub.add_parser("write", help="write results/v6/frozen_source.json")
    w.add_argument("--commit", required=True)
    w.add_argument("--attempt", type=int, required=True, choices=(1, 2, 3))
    w.add_argument("--out", type=Path, default=_REPO_ROOT / fs.FROZEN_SOURCE)
    w.add_argument("--replace", action="store_true")
    k = sub.add_parser("check", help="check results/v6/frozen_source.json against its commit")
    k.add_argument("--path", type=Path, default=_REPO_ROOT / fs.FROZEN_SOURCE)
    a = sub.add_parser("check-argv", help="an artifact's argv against its row of the table")
    a.add_argument("--step", required=True, choices=[s for s, _ in fs.ARGUMENT_TABLE])
    a.add_argument("--artifact", type=Path, required=True)
    a.add_argument("--branch", required=True,
                   help="the branch the run is on (github.ref_name); a dryrun/ branch is not "
                   "held to the table")
    a.add_argument("--base", type=int, default=None)
    a.add_argument("--path", type=Path, default=_REPO_ROOT / fs.FROZEN_SOURCE)
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.cmd == "digest":
            print(fs.drawing_source_digest(args.commit, _REPO_ROOT))
            return 0
        if args.cmd == "parts":
            parts = fs.digest_parts(args.commit, _REPO_ROOT)
            print(f"commit {parts['commit']}")
            print(f"ls-tree sha256 {hashlib.sha256(parts['ls_tree']).hexdigest()} "
                  f"({len(parts['ls_tree'].splitlines())} entries)")
            sys.stdout.write(fs.digest_text(parts))
            print(f"digest {fs.digest_of_parts(parts)}")
            return 0
        if args.cmd == "compare":
            pa, pb = fs.digest_parts(args.a, _REPO_ROOT), fs.digest_parts(args.b, _REPO_ROOT)
            if fs.digest_of_parts(pa) == fs.digest_of_parts(pb):
                print(f"drawing sources identical: {fs.digest_of_parts(pa)}")
                return 0
            if pa["ls_tree"] != pb["ls_tree"]:
                a_lines = set(pa["ls_tree"].decode().splitlines())
                b_lines = set(pb["ls_tree"].decode().splitlines())
                for line in sorted(a_lines ^ b_lines, key=lambda s: s.split("\t")[-1]):
                    side = args.a if line in a_lines else args.b
                    print(f"files: only at {side}: {line}")
            for key in ("numerics", "cache_key_names", "arguments"):
                if list(pa[key]) != list(pb[key]):
                    print(f"{key}: {pa[key]!r} at {args.a}, {pb[key]!r} at {args.b}")
            print(f"the drawing sources of {pa['commit']} and {pb['commit']} differ",
                  file=sys.stderr)
            return 1
        if args.cmd == "write":
            if args.out.exists() and not args.replace:
                print(f"{args.out} exists; section 8 replaces it only at a new attempt "
                      "(--replace)", file=sys.stderr)
                return 1
            payload = frozen_payload(args.commit, args.attempt, _REPO_ROOT)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
            print(f"wrote {args.out}: commit {payload['commit']}, attempt {payload['attempt']}, "
                  f"digest {payload['digest']}")
            return 0
        if args.cmd == "check":
            data = fs.check_frozen(args.path, _REPO_ROOT)
            print(f"{args.path}: commit {data['commit']}, attempt {data['attempt']}, digest "
                  f"{data['digest']}: consistent with its commit")
            return 0
        if args.cmd == "check-argv":
            if args.branch.startswith(DRYRUN_PREFIX):
                print(f"{args.branch} is a dry run's branch (step 4a): {args.step}'s command line "
                      "is not held to the argument table there, and no governed base is drawn "
                      "on it")
                return 0
            if not args.path.exists():
                print(f"no {fs.FROZEN_SOURCE} yet: {args.step}'s command line is not checked "
                      "against the argument table before C*")
                return 0
            frozen = fs.load_frozen(args.path)
            art = json.loads(args.artifact.read_text(encoding="utf-8"))
            argv_ = (art.get("provenance") or {}).get("argv")
            if not isinstance(argv_, list):
                print(f"{args.artifact}: no provenance.argv", file=sys.stderr)
                return 1
            problems = artifact_argv_problems(argv_, args.step, frozen, base=args.base,
                                              root=_REPO_ROOT)
            if problems:
                print("; ".join(problems), file=sys.stderr)
                return 1
            print(f"{args.artifact}: its command line is the argument table's {args.step!r} row")
            return 0
    except fs.FrozenSourceError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 2  # pragma: no cover - argparse requires a subcommand


if __name__ == "__main__":
    raise SystemExit(main())
