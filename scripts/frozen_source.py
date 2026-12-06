"""The drawing-source digest and ``admission/frozen_source.json`` (docs/ADMISSION_FIX_PREREG.md, §8).

    python scripts/frozen_source.py digest [--commit REV]
        print the drawing-source digest of REV (default HEAD)
    python scripts/frozen_source.py parts [--commit REV]
        print what the digest hashes after the ls-tree bytes, and the ls-tree's SHA-256
    python scripts/frozen_source.py compare REV_A REV_B
        exit 1, printing every part that differs, unless the two digests are equal
        (regenerate.yml's from_run check)
    python scripts/frozen_source.py write --commit REV --attempt N [--replace] [--out PATH]
        write admission/frozen_source.json for C* = REV at attempt N; refuses to overwrite
        an existing file without --replace (section 8 replaces it only at a new attempt)
    python scripts/frozen_source.py check [--path PATH]
        the file's format, and its digest and in-clear parts against its own commit
    python scripts/frozen_source.py check-argv --step STEP --artifact JSON [--base B] [--path PATH]
        the artifact's provenance.argv against STEP's row of the frozen argument table,
        output paths set aside; passes, saying so, when the frozen file does not exist yet

The definitions are in ``src/rhob/v3/frozen_source.py``. This file is not a drawing source:
nothing it does enters a drawn value. ``admission/frozen_source.json`` is committed after C*,
alone; nothing in step (2) writes it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT / "src"))

from rhob.v3 import frozen_source as fs  # noqa: E402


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
    w = sub.add_parser("write", help="write admission/frozen_source.json")
    w.add_argument("--commit", required=True)
    w.add_argument("--attempt", type=int, required=True, choices=(1, 2, 3))
    w.add_argument("--out", type=Path, default=_REPO_ROOT / fs.FROZEN_SOURCE)
    w.add_argument("--replace", action="store_true")
    k = sub.add_parser("check", help="check admission/frozen_source.json against its commit")
    k.add_argument("--path", type=Path, default=_REPO_ROOT / fs.FROZEN_SOURCE)
    a = sub.add_parser("check-argv", help="an artifact's argv against its row of the table")
    a.add_argument("--step", required=True, choices=[s for s, _ in fs.ARGUMENT_TABLE])
    a.add_argument("--artifact", type=Path, required=True)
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
            payload = fs.frozen_payload(args.commit, args.attempt, _REPO_ROOT)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            print(f"wrote {args.out}: commit {payload['commit']}, attempt {payload['attempt']}, "
                  f"digest {payload['digest']}")
            return 0
        if args.cmd == "check":
            data = fs.check_frozen(args.path, _REPO_ROOT)
            print(f"{args.path}: commit {data['commit']}, attempt {data['attempt']}, digest "
                  f"{data['digest']}: consistent with its commit")
            return 0
        if args.cmd == "check-argv":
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
            rows = [(r["step"], r["command"]) for r in frozen["arguments"]]
            problems = fs.check_argv(argv_, args.step, rows, int(frozen["attempt"]),
                                     base=args.base, root=_REPO_ROOT)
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
