"""Tabulates the DIAG rows of CI run 47503007476 and the local probe rows, by CPU.

    python -I tabulate.py                      # the table and the splits, from the files here
    python -I tabulate.py --check-logs DIR     # re-extract the DIAG rows from DIR/job_<id>.log
                                               # and compare them with the committed ones
    python -I tabulate.py --published REPO     # the CPU each published artifact recorded

Reads only the files beside it (and, with the options, the named logs or artifacts). Imports
nothing but the standard library. Exit status 1 when a check fails.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CI_ROWS = HERE / "ci_run47503007476_diag.jsonl"
CI_JOBS = HERE / "ci_run47503007476_jobs.tsv"
LOCAL_ROWS = HERE / "local_probe_rows.jsonl"
#: What the two local rows ran under beyond the six pins (the rows' own ``numerics.env``
#: lists only the six pin names; see README.md).
LOCAL_EXTRA_ENV = ["", 'NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR"']
FIELDS = ("rollouts_L0", "np_exp", "math_exp", "ieee_exp", "proposed", "current", "traj")
#: Published artifacts whose provenance records the CPU they were drawn on.
PUBLISHED = (
    "leaderboard/v5_leaderboard.json",
    "leaderboard/cross_family_transfer_v5.json",
    "docs/figures/sign_randomization_impact.json",
    "leaderboard/v5_replicated.json",
) + tuple(f"results/replication/replicate_{i:03d}.json" for i in range(20))


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _isa(row: dict) -> list[str]:
    cpu = (row.get("numerics") or {}).get("cpu") or {}
    return cpu.get("isa") or []


def _avx512(row: dict) -> bool:
    return "avx512f" in _isa(row)


def _pins(row: dict) -> str:
    env = (row.get("numerics") or {}).get("env") or {}
    if env and all(v is not None for v in env.values()):
        return "six pins"
    if env and all(v is None for v in env.values()):
        return "no pins"
    return "partial"


def table(ci: list[dict], local: list[dict]) -> bool:
    head = ("source", "leg/replica", "model", "AVX-512", "numpy", "env", *FIELDS)
    print("\t".join(head))
    for src, rows in (("CI", ci), ("local", local)):
        for i, r in enumerate(rows):
            env = _pins(r) + (f" + {LOCAL_EXTRA_ENV[i]}" if src == "local" and LOCAL_EXTRA_ENV[i] else "")
            print("\t".join([src, f"{r['leg']}/{r['replica']}", r["model"], "yes" if _avx512(r) else "no",
                             r["versions"]["numpy"], env, *(str(r.get(f)) for f in FIELDS)]))
    print()
    ok = True
    for field in FIELDS:
        groups: dict[str, list[dict]] = defaultdict(list)
        for r in ci:
            groups[r.get(field)].append(r)
        print(f"{field}: {len(groups)} value(s) over the {len(ci)} CI rows")
        for value, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            classes = sorted({("AVX-512" if _avx512(r) else "no AVX-512") for r in rs})
            vendors = sorted({r["vendor"] for r in rs})
            models = sorted({r["model"].split(" @")[0] for r in rs})
            print(f"  {value}: {len(rs)} rows; {', '.join(classes)}; {', '.join(vendors)}; {'; '.join(models)}")
    # The claim under test: rollouts_L0 and np_exp each take exactly one value per AVX-512
    # class across the CI rows, and different values in the two classes.
    for field in ("rollouts_L0", "np_exp"):
        by_class = defaultdict(set)
        for r in ci:
            by_class[_avx512(r)].add(r[field])
        exact = all(len(v) == 1 for v in by_class.values()) and len(set().union(*by_class.values())) == 2
        print(f"{field} split exactly by AVX-512 on the CI rows: {exact}")
        ok &= exact
    return ok


def check_logs(log_dir: Path) -> bool:
    jobs = [line.split("\t") for line in CI_JOBS.read_text(encoding="utf-8").splitlines()[1:]]
    pat = re.compile(r"^\S+ DIAG (\{.*)$")
    extracted = []
    for _, job_id, _, _ in jobs:
        text = (log_dir / f"job_{job_id}.log").read_text(encoding="utf-8-sig")
        hits = [m.group(1) for line in text.splitlines() if (m := pat.match(line))]
        if len(hits) != 1:
            print(f"job {job_id}: {len(hits)} DIAG lines, expected 1")
            return False
        extracted.append(hits[0])
    committed = CI_ROWS.read_text(encoding="utf-8").splitlines()
    same = extracted == committed
    print(f"{len(extracted)} DIAG rows re-extracted; identical to {CI_ROWS.name}: {same}")
    return same


def published(repo: Path) -> bool:
    print("artifact\tcommit\tgenerated_utc\tCPU\tAVX-512\tATEN_CPU_CAPABILITY")
    for rel in PUBLISHED:
        doc = json.loads((repo / rel).read_text(encoding="utf-8"))
        prov = doc.get("provenance") or {}
        numerics = prov.get("numerics") or {}
        cpu = numerics.get("cpu") or {}
        print("\t".join([rel, ((prov.get("git") or {}).get("commit") or "")[:7], str(prov.get("generated_utc")),
                         str(cpu.get("model")), "yes" if "avx512f" in (cpu.get("isa") or []) else "no",
                         str((numerics.get("env") or {}).get("ATEN_CPU_CAPABILITY"))]))
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check-logs", type=Path, metavar="DIR")
    ap.add_argument("--published", type=Path, metavar="REPO")
    args = ap.parse_args()
    if args.check_logs:
        ok = check_logs(args.check_logs)
    elif args.published:
        ok = published(args.published)
    else:
        ok = table(_rows(CI_ROWS), _rows(LOCAL_ROWS))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
