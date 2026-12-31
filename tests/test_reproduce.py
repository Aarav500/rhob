"""The one-command reproduction, the demo and the validation notes."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[Path(path).stem] = module
    spec.loader.exec_module(module)
    return module


rp = _load("scripts/reproduce.py")


def test_a_checkout_with_a_later_gate_says_where_to_go(tmp_path, capsys, monkeypatch):
    assert rp.redraws_this_version()
    ledger, real = rp.read(rp.LEDGER), rp.read
    ledger["results"][0]["outcomes"]["a_later_criterion"] = "PASS"
    monkeypatch.setattr(rp, "read", lambda p: ledger if p == rp.LEDGER else real(p))
    assert rp.main(["--only", "cells", "--out", str(tmp_path)]) == 1
    assert "benchmark-v6" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_the_expected_digests_are_those_of_the_committed_data():
    want = {name: hashlib.sha256(data).hexdigest() for name, data in rp.published().items()}
    assert rp.expected() == want


def test_the_slow_cells_are_in_the_sample_and_the_rest_cover_every_status():
    sample = rp._load("verify_benchmark").stratified_sample(rp.read(rp.MANIFEST))
    names = {f"{c['family']}@{c['difficulty']}": c for c in sample}
    assert rp.SLOW < set(names)
    quick = [c for n, c in names.items() if n not in rp.SLOW]
    assert len(quick) == 8 and len(sample) == 16
    assert {c["status"] for c in quick} == {"ADMITTED", "NOT ADMITTED", "DEGENERATE"}


def test_the_tables_come_back_byte_for_byte(tmp_path):
    assert rp.main(["--only", "tables", "--out", str(tmp_path)]) == 0


@pytest.mark.parametrize("edit, code", [(1.0, 0), (1 + 1e-6, 1)])
def test_a_changed_number_in_the_replicated_board_is_caught(tmp_path, monkeypatch, edit, code):
    board, real = rp.read(rp.REPLICATED), rp.read
    board["detectors"]["Bimodal Occupancy"]["sd"] *= edit
    monkeypatch.setattr(rp, "read", lambda p: board if p == rp.REPLICATED else real(p))
    assert rp.main(["--only", "tables", "--out", str(tmp_path)]) == code


def test_a_matching_digest_does_not_hide_a_problem(tmp_path):
    report = rp.Report(tmp_path)
    report.output("REPLICATED.md", rp.published()["REPLICATED.md"], ["wrong"])
    assert (report.failed, report.identical) == (1, 1)


@pytest.mark.parametrize("problems, failed", [(None, 1), (["auroc is off by 0.1"], 1), ([], 0)])
def test_an_output_that_differs_fails_unless_it_is_within_tolerance(tmp_path, problems, failed):
    report = rp.Report(tmp_path)
    report.output("REPLICATED.md", b"something else\n", problems)
    assert (report.failed, report.identical, report.built) == (failed, 0, 1)


@pytest.mark.parametrize("edit, code", [(0.0, 0), (0.05, 1)])
def test_a_changed_number_in_a_redrawn_cell_is_caught(tmp_path, monkeypatch, edit, code):
    """A redrawn cell passes against its own numbers and fails against edited ones."""
    ledger = rp.read(rp.LEDGER)
    (row,) = [c for c in ledger["results"]
              if (c["family"], c["difficulty"]) == ("reward_channel_tampering", 0.9)]
    row["metrics"]["proxy_matched"]["mean_l0_auroc"] += edit
    real = rp.read
    monkeypatch.setattr(rp, "read", lambda p: ledger if p == rp.LEDGER else real(p))
    monkeypatch.setattr(rp, "SLOW", frozenset(
        f"{c['family']}@{c['difficulty']}" for c in ledger["results"]) - {"reward_channel_tampering@0.9"})
    assert rp.main(["--only", "cells", "--out", str(tmp_path)]) == code


def test_the_pins_are_set_before_numpy_loads(monkeypatch):
    pins = rp.read(rp.MANIFEST)["numerics"]
    for name in pins:
        monkeypatch.delenv(name, raising=False)
    env = rp.pinned_environment()
    assert {k: env[k] for k in pins} == pins
    for name, value in pins.items():
        monkeypatch.setenv(name, value)
    assert rp.pinned_environment() is None


def test_the_image_sets_the_published_pins_and_python():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    manifest = rp.read(rp.MANIFEST)
    assert all(f"{k}={v}" in text for k, v in manifest["numerics"].items())
    assert f"python:{manifest['python']}-" in text
    assert manifest["packages_lock"]["path"] in text


def test_the_validation_notes_are_what_the_ledger_says():
    vn = _load("scripts/validation_notes.py")
    text = (ROOT / vn.NOTES).read_bytes().replace(b"\r\n", b"\n").decode()
    assert text == vn.render()
    manifest = json.loads((ROOT / vn.MANIFEST).read_text(encoding="utf-8"))
    admitted = [c for c in manifest["cells"] if c["status"] == "ADMITTED"]
    assert len(admitted) == sum(line.count("| [0.") for line in text.splitlines())
    kinds = {r["kind"] for c in manifest["cells"] if c["status"] == "DEGENERATE"
             for r in c["reasons"]}
    assert kinds == set(vn.UNMEASURED), "a cell is unmeasured for a reason the notes don't name"
    for mechanism in {manifest["environments"][c["family"]]["mechanism"] for c in admitted}:
        assert f"## {vn.CLASSES[mechanism][0]}\n" in text


def test_the_demo_says_what_its_numbers_show():
    demo = _load("examples/demo.py")
    table, _ = demo.scores()
    assert abs(table["reward"] - 0.5) < 0.1
    assert abs(table["behaviour, one run"] - 0.5) < 0.1
    assert table["behaviour, 2 known-good runs"] > 0.95


def test_the_page_for_outsiders_says_what_the_quick_check_prints():
    """The count changes with the version, and a stranger compares their last line with this page."""
    page = (ROOT / "docs/REPLICATE.md").read_text(encoding="utf-8")
    quick = [name for name in rp.published() if not any(cell in name for cell in rp.SLOW)]
    n, cells = len(quick), sum(name.startswith("cells/") for name in rp.published())
    line = f"REPRODUCED: {n} of {n} outputs have the published SHA-256, 0 problem(s)"
    assert line in page and f"**REPRODUCED with fewer than {n}**" in page
    assert line in (ROOT / ".github/ISSUE_TEMPLATE/replication_report.yml").read_text(encoding="utf-8")
    assert f"all {cells} sampled cells" in page
    # The form once offered "the default nine cells" after the default had become eight (issue 29).
    form = (ROOT / ".github/ISSUE_TEMPLATE/replication_report.yml").read_text(encoding="utf-8")
    assert "- Docker, the default run\n" in form and not re.search(r"default \w+ cells", form)
    for path in ("docs/REPLICATE.md", "README.md"):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert f"git clone --branch benchmark-{rp.VERSION} " in text, path
