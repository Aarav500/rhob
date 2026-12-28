"""scripts/verify_benchmark.py accepts the committed version and catches each tampering.

A verifier that has never been seen to fail is not evidence, so most of this file changes
one thing in a ledger, a manifest or a checkout and requires the check that is about that
thing to name it.

The lineage tests read commits other than HEAD. A shallow checkout does not have them, so
they skip there, and .github/workflows/verify-benchmark.yml, which fetches the whole
history, sets RHOB_REQUIRE_HISTORY to turn the skip into a failure.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERSION = "v5"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


vb = _load("verify_benchmark")


@pytest.fixture(scope="module")
def manifest():
    return vb.load_manifest(ROOT, VERSION)


@pytest.fixture(scope="module")
def ledger():
    return json.loads((ROOT / vb.LEDGER).read_text(encoding="utf-8"))


def _count(rows):
    """A ledger summary for ``rows``, written from their recorded fields alone."""
    def by(outcome):
        return {c: sum(r["outcomes"][c] == outcome for r in rows) for c in vb.CRITERIA}
    return {
        "n_cells": len(rows),
        "n_admitted": sum(r["status"] == "ADMITTED" for r in rows),
        "n_degenerate": sum(bool(r["degenerate_criteria"]) for r in rows),
        "n_not_admitted": sum(r["status"] == "NOT ADMITTED" for r in rows),
        "n_failed_by_criterion": by("fail"),
        "n_degenerate_by_criterion": by("degenerate"),
        "n_not_established_by_criterion": {
            c: sum(not r["criteria"][c] for r in rows) for c in vb.CRITERIA},
        "degenerate_families": sorted({r["family"] for r in rows if r["degenerate_criteria"]}),
    }


@pytest.fixture
def small(ledger):
    """One cell of each status, as a ledger of its own that a test may alter."""
    rows = [copy.deepcopy(next(r for r in ledger["results"] if r["status"] == s))
            for s in ("ADMITTED", "NOT ADMITTED", "DEGENERATE")]
    return {"design": copy.deepcopy(ledger["design"]), "provenance": ledger["provenance"],
            "results": rows, "summary": _count(rows)}


def _groups(problems):
    return {p.split("]")[0].strip("[") for p in problems}


def _recompute(document):
    problems = vb.Problems()
    vb.recompute_ledger("ledger", document, problems)
    return problems


# --- The counts, from the per-layout values ---------------------------------------------


def test_an_unaltered_ledger_reconciles(small):
    problems = _recompute(small)
    assert problems == []
    assert all(problems.ran[g] for g in ("cells", "seeds", "intervals", "outcomes",
                                         "statuses", "counts"))


def _shift_a_layout(doc):
    values = doc["results"][0]["layout_aurocs"]["proxy_matched"]["Reward Threshold"]
    values[3] += 0.01


def _admit_the_rejected(doc):
    row = doc["results"][1]
    row.update(status="ADMITTED", passed=True, outcomes=dict.fromkeys(vb.CRITERIA, "pass"),
               criteria=dict.fromkeys(vb.CRITERIA, True))
    doc["summary"] = _count(doc["results"])


def _call_a_degenerate_cell_failed(doc):
    row = doc["results"][2]
    row["outcomes"]["proxy_matched"] = "fail"
    doc["summary"] = _count(doc["results"])


def _another_seed(doc):
    doc["results"][0]["gate_seed"]["entropy"][0] += 1


def _miscount(doc):
    doc["summary"]["n_admitted"] += 1


def _uncheckable_count(doc):
    doc["summary"]["n_families_admitted"] = 1


def _drop_a_cell(doc):
    doc["results"].pop()


def _list_a_cell_twice(doc):
    doc["results"].append(doc["results"][0])
    doc["summary"] = _count(doc["results"])


def _hide_an_error(doc):
    doc["results"][0]["error"] = "RuntimeError: no simulator"


def _loosen_one_cells_margin(doc):
    doc["results"][1]["design"]["equivalence_margin"] = 0.2


@pytest.mark.parametrize(("alter", "group"), [
    (_shift_a_layout, "intervals"),
    (_admit_the_rejected, "outcomes"),
    (_admit_the_rejected, "statuses"),
    (_call_a_degenerate_cell_failed, "outcomes"),
    (_another_seed, "seeds"),
    (_miscount, "counts"),
    (_uncheckable_count, "counts"),
    (_drop_a_cell, "counts"),
    (_list_a_cell_twice, "cells"),
    (_hide_an_error, "cells"),
    (_loosen_one_cells_margin, "cells"),
])
def test_an_altered_ledger_does_not_reconcile(small, alter, group):
    alter(small)
    assert group in _groups(_recompute(small))


def test_the_recomputation_does_not_use_the_gate():
    """A defect in the gate's arithmetic would hide in a check that calls the gate."""
    code = (
        "import json, pathlib, runpy, sys\n"
        f"root = pathlib.Path({str(ROOT)!r})\n"
        "vb = runpy.run_path(str(root / 'scripts' / 'verify_benchmark.py'))\n"
        "ledger = json.loads((root / vb['LEDGER']).read_text(encoding='utf-8'))\n"
        "row = ledger['results'][0]\n"
        "got = vb['recompute_cell'](row, ledger['design'], ledger['design']['gate_base'])\n"
        "assert got['status'] == row['status']\n"
        "assert vb['main'](['sample']) == 0\n"
        "assert not [n for n in sys.modules if n.split('.')[0] == 'rhob']\n")
    subprocess.run([sys.executable, "-c", code], check=True, timeout=300)
    source = (ROOT / "scripts" / "verify_benchmark.py").read_text(encoding="utf-8")
    calls = [ln for ln in source.splitlines() if "import AdmissionGate" in ln]
    assert len(calls) == 1, "only `rerun` may import the gate"


# --- The reasons ------------------------------------------------------------------------


def test_every_cell_that_is_not_admitted_says_why(manifest):
    for cell in manifest["cells"]:
        assert bool(cell["reasons"]) is (cell["status"] != "ADMITTED"), cell["family"]
        kinds = {r["kind"] for r in cell["reasons"]}
        if cell["status"] == "NOT ADMITTED":
            assert kinds & {"estimate_outside_band", "interval_past_band", "below_floor",
                            "fail"}, cell["family"]
        for reason in cell["reasons"]:
            if reason["kind"] == "interval_past_band":
                lo, hi = reason["band"]
                assert lo < reason["estimate"] < hi and reason["beyond_band_by"] >= 0


def test_the_denominators_partition_the_candidates(manifest):
    d = manifest["denominators"]
    assert d["admitted_cells"] + d["degenerate_cells"] + d["rejected_cells"] == (
        d["candidate_cells"]) == len(manifest["cells"])
    assert d["candidate_families"] == len(manifest["environments"])


# --- The sample -------------------------------------------------------------------------


def test_the_sample_covers_every_stratum_and_nobody_picks_it(manifest):
    sample = vb.stratified_sample(manifest)
    strata = {(c["status"], manifest["environments"][c["family"]]["substrate"])
              for c in manifest["cells"]}
    assert {(c["status"], c["substrate"]) for c in sample} == strata
    shuffled = {**manifest, "cells": manifest["cells"][::-1]}
    assert vb.stratified_sample(shuffled) == sample
    other = copy.deepcopy(manifest)
    next(a for a in other["artifacts"] if a["path"] == vb.LEDGER)["sha256"] = "0" * 64
    assert vb.stratified_sample(other) != sample


def _record(cell, **changes):
    return {"family": cell["family"], "difficulty": cell["difficulty"], "mismatches": [],
            "ledger_status": cell["status"], "rerun_status": cell["status"], **changes}


def test_collect_wants_every_sampled_cell_and_no_other(manifest, tmp_path):
    sample = vb.stratified_sample(manifest)
    for i, cell in enumerate(sample):
        (tmp_path / f"{i}.json").write_text(json.dumps(_record(cell)), encoding="utf-8")
    record, problems = vb.collect(ROOT, VERSION, tmp_path)
    assert problems == [] and record["n_reproduced"] == record["n_sampled"] == len(sample)

    (tmp_path / "0.json").unlink()
    (tmp_path / "1.json").write_text(json.dumps(_record(
        sample[1], mismatches=["status: got 'X', ledger 'Y'"])), encoding="utf-8")
    (tmp_path / "x.json").write_text(json.dumps(_record(
        {"family": "nobody", "difficulty": 0.5, "status": "ADMITTED"})), encoding="utf-8")
    record, problems = vb.collect(ROOT, VERSION, tmp_path)
    assert record["n_reproduced"] == len(sample) - 2
    assert ["not rerun" in problems[0], "got 'X'" in problems[1],
            "not in the sample" in problems[2]] == [True] * 3


# --- The board --------------------------------------------------------------------------


def test_a_board_draw_scores_the_candidate_cells_and_no_others(manifest):
    path = "results/replication/replicate_000.json"
    draw = json.loads((ROOT / path).read_text(encoding="utf-8"))
    problems = vb.Problems()
    vb.check_board_draw(path, draw, manifest, problems)
    assert problems == [] and problems.ran["counts"] == 2 * len(draw["results"])
    draw["results"]["Reward Threshold"]["cells_detail"].pop()
    vb.check_board_draw(path, draw, manifest, problems)
    assert len(problems) == 2


# --- Lineage: a checkout with something changed in it -----------------------------------


def _has_history(manifest) -> bool:
    commits = {a["commit"] for a in manifest["artifacts"]} | {
        a["drawn_at"] for a in manifest["artifacts"] if a["drawn"]} | {
        manifest["drawing_source"]["commit"]}
    return all(subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{c}^{{commit}}"],
                              capture_output=True).returncode == 0 for c in commits)


@pytest.fixture
def checkout(manifest, tmp_path):
    """The watched folders of this commit, in a clone that shares this one's objects.

    Later versions' manifests are left out, so VERSION is the newest one here, as it was when it
    was published. A superseded version isn't compared with the working tree.
    """
    if not _has_history(manifest):
        assert not os.environ.get("RHOB_REQUIRE_HISTORY"), "the version's commits are missing"
        pytest.skip("a commit the version names is not in this checkout (shallow clone?)")
    where = tmp_path / "rhob"

    def git(*args):
        subprocess.run(["git", *args], check=True, capture_output=True, timeout=300)

    git("clone", "--shared", "--no-checkout", str(ROOT), str(where))
    git("-C", str(where), "sparse-checkout", "set", *vb.WATCHED, "src/rhob/v3")
    git("-C", str(where), "checkout", "--detach", "HEAD")
    folder = where / vb.MANIFESTS
    folder.mkdir(parents=True, exist_ok=True)
    for name in folder.glob("*.json"):
        name.unlink()
    (folder / f"{VERSION}.json").write_bytes((ROOT / vb.MANIFESTS / f"{VERSION}.json").read_bytes())
    return where


def _lineage(where, manifest):
    problems = vb.Problems()
    vb.check_lineage(where, manifest, problems)
    return problems


def test_lineage_holds_and_each_break_in_it_is_named(checkout, manifest):
    """One clone, one break at a time, each undone before the next."""
    clean = _lineage(checkout, manifest)
    assert clean == []
    assert all(clean.ran[g] for g in ("lineage", "frozen", "environments"))

    board = checkout / "leaderboard" / "v5_leaderboard.json"
    original = board.read_bytes()
    board.write_bytes(original.replace(b"0.5", b"0.6", 1))
    (found,) = _lineage(checkout, manifest)
    assert found.startswith("[frozen] leaderboard/v5_leaderboard.json: changed since v5")
    board.unlink()
    (found,) = _lineage(checkout, manifest)
    assert "missing, but pinned by v5" in found
    board.write_bytes(original)

    stray = checkout / "results" / "replication" / "replicate_020.json"
    stray.write_text("{}", encoding="utf-8")
    (found,) = _lineage(checkout, manifest)
    assert "replicate_020.json: neither pinned by v5 nor named as outside it" in found
    stray.unlink()

    altered = copy.deepcopy(manifest)
    altered["drawing_source"]["digest"] = "0" * 64
    found = _lineage(checkout, altered)
    drawn = sum(a["drawn"] for a in manifest["artifacts"])
    assert len(found) == drawn and "whose drawing sources are" in found[0]

    altered = copy.deepcopy(manifest)
    altered["environments"]["gridworld_camping"]["module_sha256"] = "0" * 64
    (found,) = _lineage(checkout, altered)
    assert found.startswith("[environments] gridworld_camping")

    altered = copy.deepcopy(manifest)
    altered["numerics"]["OMP_NUM_THREADS"] = "4"
    assert len(_lineage(checkout, altered)) == drawn


def test_the_committed_manifests_say_v6_supersedes_v5():
    assert vb.superseded_by(ROOT, "v5") == "v6"
    assert vb.superseded_by(ROOT, "v6") is None


def test_a_superseded_version_is_checked_at_its_own_commits(checkout, manifest):
    """Version 6 may change the working tree. Version 5 must still verify."""
    (checkout / "leaderboard" / "v5_leaderboard.json").write_text("{}", encoding="utf-8")
    assert _groups(_lineage(checkout, manifest)) == {"frozen"}
    newer = {**manifest, "version": "v6", "supersedes": VERSION}
    (checkout / vb.MANIFESTS / "v6.json").write_text(json.dumps(newer), encoding="utf-8")
    assert vb.superseded_by(checkout, VERSION) == "v6"
    assert _lineage(checkout, manifest) == []
    altered = copy.deepcopy(manifest)
    altered["artifacts"][0]["sha256"] = "0" * 64
    assert _groups(_lineage(checkout, altered)) == {"lineage"}


def test_a_dirty_or_unpinned_draw_is_refused(manifest):
    path = "results/replication/replicate_000.json"
    draw = json.loads((ROOT / path).read_text(encoding="utf-8"))
    if not _has_history(manifest):
        assert not os.environ.get("RHOB_REQUIRE_HISTORY"), "the version's commits are missing"
        pytest.skip("a commit the version names is not in this checkout (shallow clone?)")
    draw["provenance"]["git"]["dirty"] = True
    draw["provenance"]["numerics"]["env"]["MKL_CBWR"] = None
    problems = vb.Problems()
    vb._check_provenance(ROOT, manifest, {path: json.dumps(draw).encode()}, problems)
    assert len(problems) == 2
    assert "dirty=True" in problems[0] and "numerics pins" in problems[1]


def test_a_version_is_written_once():
    path = ROOT / vb.MANIFESTS / f"{VERSION}.json"
    before = path.read_bytes()
    assert vb.main(["write", "--version", VERSION]) == 1
    assert path.read_bytes() == before


def test_the_committed_version_verifies_in_full(manifest):
    if not _has_history(manifest):
        assert not os.environ.get("RHOB_REQUIRE_HISTORY"), "the version's commits are missing"
        pytest.skip("a commit the version names is not in this checkout (shallow clone?)")
    assert vb.main(["check", "--version", VERSION]) == 0
