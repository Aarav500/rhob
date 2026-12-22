"""The committed record of the rerun sample, against the version it says it checked."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("verify_benchmark", ROOT / "scripts/verify_benchmark.py")
vb = importlib.util.module_from_spec(_spec)
sys.modules["verify_benchmark"] = vb
_spec.loader.exec_module(vb)


def test_the_record_covers_the_sample_of_the_pinned_ledger_and_reproduces_it():
    record = json.loads((ROOT / "results/verification/v5_rerun.json").read_text(encoding="utf-8"))
    manifest = vb.load_manifest(ROOT, "v5")
    (ledger,) = [a for a in manifest["artifacts"] if a["path"] == vb.LEDGER]
    assert record["ledger_sha256"] == ledger["sha256"]
    want = {(c["family"], c["difficulty"], c["status"]) for c in vb.stratified_sample(manifest)}
    assert {(c["family"], c["difficulty"], c["rerun_status"]) for c in record["cells"]} == want
    assert record["n_sampled"] == record["n_reproduced"] == len(want) == 17
    assert not record["problems"] and not any(c["mismatches"] for c in record["cells"])
    compared = [c["numbers"] for c in record["cells"]]
    assert sum(n["compared"] for n in compared) == sum(n["bit_identical"] for n in compared) == 819
