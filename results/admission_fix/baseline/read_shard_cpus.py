"""Rebuild ``shard_cpus.jsonl`` from the job log that read step (1)'s shard artifacts.

    python -I read_shard_cpus.py JOB_LOG BASELINE_LEDGER OUT

``JOB_LOG`` is the log of the job that downloaded run 47584294279's 123 ``ledger-NNN``
artifacts and printed one ``SHARD_CPU {json}`` line per shard (run 47610634149, job
145959262758; ``gh api repos/Aarav500/rhob/actions/jobs/145959262758/logs``).
``BASELINE_LEDGER`` is ``git show 79a3d49:admission/admission_ledger.json``. The script
writes the rows in the log's order, one per line, and refuses unless their SHA-256 is the
one the job printed, there is exactly one row per cell of the baseline ledger with that
cell's status and no error, the CPUs are the ledger's ``provenance.sharding.cpus``, every
shard ran at one clean commit, and each ``provenance.cpu`` equals its
``provenance.numerics.cpu.model``.
"""

from __future__ import annotations

import collections
import hashlib
import json
import re
import sys


def main(argv: list[str]) -> int:
    log, ledger_path, out = argv
    rows_raw, printed = [], None
    for line in open(log, encoding="utf-8"):
        line = line.rstrip("\n")
        m = re.match(r"^\S+Z SHARD_CPU (\{.*\})$", line)
        if m:
            rows_raw.append(m.group(1))
        m = re.match(r"^\S+Z SHARD_CPUS \d+ shards, \d+ artifacts, jsonl sha256 ([0-9a-f]{64})$", line)
        if m:
            printed = m.group(1)
    blob = "".join(r + "\n" for r in rows_raw).encode()
    digest = hashlib.sha256(blob).hexdigest()
    if digest != printed:
        sys.exit(f"rows hash to {digest}; the job printed {printed}")
    rows = [json.loads(r) for r in rows_raw]
    ledger = json.load(open(ledger_path, encoding="utf-8"))
    cells = {(r["family"], round(r["difficulty"], 6)): r for r in ledger["results"]}
    seen = collections.Counter((r["family"], round(r["difficulty"], 6)) for r in rows)
    if set(seen) != set(cells) or max(seen.values()) != 1:
        sys.exit("the rows are not exactly one per cell of the baseline ledger")
    for r in rows:
        cell = cells[(r["family"], round(r["difficulty"], 6))]
        if r["status"] != cell["status"] or r["error"] is not None or not r["cpu"]:
            sys.exit(f"{r['artifact']}: status, error or CPU disagrees with the ledger")
        if (r["numerics_cpu"] or {}).get("model") != r["cpu"]:
            sys.exit(f"{r['artifact']}: provenance.cpu differs from numerics.cpu.model")
    if sorted({r["cpu"] for r in rows}) != ledger["provenance"]["sharding"]["cpus"]:
        sys.exit("the CPUs are not the ledger's provenance.sharding.cpus")
    gits = {json.dumps(r["git"], sort_keys=True) for r in rows}
    if len(gits) != 1 or json.loads(next(iter(gits)))["dirty"]:
        sys.exit("the shards did not all run at one clean commit")
    with open(out, "wb") as fh:
        fh.write(blob)
    print(f"{len(rows)} rows, sha256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
