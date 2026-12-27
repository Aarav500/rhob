"""scripts/try_cannotfail.py: one command that installs the released tool from a clean clone and
checks what it says. These tests run its cases on this checkout's copy of the tool.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "cannotfail"
#: Where this checkout knowingly differs from the release: what the release says, and what it says now.
CORRECTED = {
    "only one class has scores": (" fixed (", " undefined ("),
    "every score is blank": (" fixed (", " undefined ("),
    "an equivalence test too small to pass": ("at any observed mean", "would seldom pass"),
    "the equivalence design the gate uses now": ("(a ceiling:", "(an estimate:"),
    "no data could make 3 against 3 reject": ("make a two-sided", "make an exact two-sided"),
}
KINDS = {"degenerate", "not degenerate", "underpowered", "powered", "does not apply"}


@pytest.fixture(scope="module")
def script():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        import try_cannotfail
    finally:
        sys.path.pop(0)
    return try_cannotfail


@pytest.fixture(scope="module")
def expected(script):
    return json.loads(script.EXPECTED.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def env():
    return {**os.environ, "PYTHONPATH": str(TOOL / "src")}


def test_every_case_says_what_the_record_says(script, expected, env, tmp_path):
    results = script.run_cases(expected["cases"], sys.executable, TOOL / "examples", tmp_path, env=env)
    failed = {r["name"]: r["why"] for r in results if r["outcome"] == "FAILED"}
    assert set(failed) == set(CORRECTED), failed
    for name, (released, now) in CORRECTED.items():
        expected_text, got = failed[name].split("got:")
        assert released in expected_text and released not in got and now in got, name
    assert sum(r["outcome"] == "ok" for r in results) + len(CORRECTED) >= 13  # the rest need a package gone


def test_there_is_a_case_of_every_kind(expected):
    assert {c["kind"] for c in expected["cases"]} == KINDS


def test_a_case_that_does_not_apply_never_reads_as_a_pass(expected):
    cases = [c for c in expected["cases"] if c["kind"] == "does not apply"]
    assert len(cases) >= 7
    for c in cases:
        assert not re.search(r"\bok$", c["stdout"], re.M), c["name"]
        assert c["exit"] == 2 or "fixed" in c["stdout"], c["name"]
        assert c["exit"] != 2 or c["stderr"], f"{c['name']}: exit 2 has to say why"


def test_a_different_answer_is_a_failure_and_is_shown(script, expected, env, tmp_path):
    case = copy.deepcopy(next(c for c in expected["cases"] if c["kind"] == "underpowered"))
    case["stdout"] = case["stdout"].replace("0", "7")
    (result,) = script.run_cases([case], sys.executable, TOOL / "examples", tmp_path, env=env)
    assert result["outcome"] == "FAILED"
    assert "expected" in result["why"] and "got" in result["why"]


def test_a_case_needing_a_package_to_be_absent_is_reported_not_run(script, expected, env, tmp_path):
    case = {"name": "x", "kind": "does not apply", "argv": ["--help"], "exit": 0, "stdout": "", "stderr": "",
            "without": ["json"]}
    (result,) = script.run_cases([case], sys.executable, TOOL / "examples", tmp_path, env=env)
    assert result["outcome"] == "NOT RUN" and "json" in result["why"]


def test_a_changed_input_file_is_caught(script, expected, tmp_path):
    for name in expected["inputs"]:
        # Git on Windows may have checked a text file out with other line endings than it stores.
        data = (TOOL / "examples" / name).read_bytes()
        stored = [d for d in (data, data.replace(b"\r\n", b"\n"))
                  if hashlib.sha256(d).hexdigest() == expected["inputs"][name]]
        assert stored, f"{name} is not the released file"
        (tmp_path / name).write_bytes(stored[0])
    assert script.changed_inputs(expected["inputs"], tmp_path) == []
    (tmp_path / "scores.csv").write_bytes(b"something else")
    (tmp_path / "predictions.json").unlink()
    assert script.changed_inputs(expected["inputs"], tmp_path) == ["scores.csv", "predictions.json"]


def test_the_record_is_about_the_released_version(expected):
    assert expected["ref"] == "benchmark-v5"
    assert re.fullmatch(r"[0-9a-f]{40}", expected["commit"])
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in expected["inputs"].values())


def test_a_wheel_that_is_not_the_clone_is_caught(script, tmp_path):
    import zipfile

    src = tmp_path / "src" / "cannotfail"
    src.mkdir(parents=True)
    (src / "a.py").write_bytes(b"x = 1\n")
    wheel = tmp_path / "w.whl"
    with zipfile.ZipFile(wheel, "w") as z:
        z.writestr("cannotfail/a.py", b"x = 1\n")
    assert script.wheel_differences(wheel, src) == []
    (src / "a.py").write_bytes(b"x = 2\n")
    (src / "b.py").write_bytes(b"")
    assert script.wheel_differences(wheel, src) == ["a.py", "b.py"]


def test_the_printed_record_digest_ignores_line_endings_and_is_the_one_the_page_quotes(script) -> None:
    text = script.EXPECTED.read_bytes().replace(b"\r\n", b"\n")
    digest = script.record_digest(text)
    assert script.record_digest(text.replace(b"\n", b"\r\n")) == digest
    assert script.record_digest(text.replace(b"0", b"1", 1)) != digest
    page = (REPO / "docs" / "REPLICATE.md").read_text(encoding="utf-8")
    assert f"Record: SHA-256 {digest}" in page
